import asyncio
import base64
import math
import os
import threading
import time

from netguard import guard_async_context
from playwright.async_api import async_playwright

_HANDLED_CHECKS = (
    "mobile_overflow",
    "small_text",
    "small_tap_targets",
    "images_alt",
    "dead_links",
    "mobile_viewport_meta",
    "visual_glitch",
    "unnamed_controls",
)

_PLAIN_CHECKS = ("mobile_viewport_meta", "visual_glitch")

_PHONE_USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1"
)

_MARK_JS = """
(checkData) => {
  const check = checkData.check;
  const dead = checkData.dead || [];
  const candidates = [];
  const seen = new Set();
  function isVisible(el) {
    if (!el || el === document.documentElement || el === document.body) return false;
    const tag = el.tagName ? el.tagName.toLowerCase() : '';
    if (['script', 'style', 'noscript', 'template', 'head', 'html'].includes(tag)) return false;
    try {
      const style = window.getComputedStyle(el);
      if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
    } catch (e) {
      return false;
    }
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) return false;
    return true;
  }
  function add(el) {
    if (!el || seen.has(el)) return;
    seen.add(el);
    candidates.push(el);
  }
  if (check === 'images_alt') {
    const all = Array.from(document.querySelectorAll('img'));
    for (const el of all) {
      if (!isVisible(el)) continue;
      const alt = el.getAttribute('alt');
      if (alt === null || alt.trim() === '') add(el);
    }
  } else if (check === 'small_tap_targets') {
    const all = Array.from(document.querySelectorAll('a, button, input, select'));
    for (const el of all) {
      if (!isVisible(el)) continue;
      const r = el.getBoundingClientRect();
      if (r.width < 32 || r.height < 32) add(el);
    }
  } else if (check === 'dead_links') {
    const all = Array.from(document.querySelectorAll('a[href]'));
    for (const el of all) {
      if (!isVisible(el)) continue;
      const href = el.href;
      if (dead.includes(href)) add(el);
    }
  } else if (check === 'small_text') {
    const all = Array.from(document.querySelectorAll('*'));
    for (const el of all) {
      if (!isVisible(el)) continue;
      let hasText = false;
      for (const n of el.childNodes) {
        if (n.nodeType === 3 && n.textContent.trim() !== '') { hasText = true; break; }
      }
      if (!hasText) continue;
      const size = parseFloat(window.getComputedStyle(el).fontSize);
      if (!isNaN(size) && size < 12) add(el);
    }
  } else if (check === 'mobile_overflow') {
    const all = Array.from(document.querySelectorAll('*'));
    for (const el of all) {
      if (!isVisible(el)) continue;
      const r = el.getBoundingClientRect();
      if (r.left < -1 || r.right > window.innerWidth + 1) add(el);
    }
  } else if (check === 'unnamed_controls') {
    function accLabel(el) {
      const aria = el.getAttribute('aria-label');
      if (aria && aria.trim() !== '') return true;
      const labelledby = el.getAttribute('aria-labelledby');
      if (labelledby && labelledby.trim() !== '') return true;
      const title = el.getAttribute('title');
      if (title && title.trim() !== '') return true;
      return false;
    }
    function hasLabel(el) {
      try {
        const wrap = el.closest('label');
        if (wrap && wrap.textContent.trim() !== '') return true;
      } catch (e) {}
      if (el.id) {
        const labs = document.querySelectorAll('label');
        for (const lab of labs) {
          if (lab.getAttribute('for') === el.id && lab.textContent.trim() !== '') return true;
        }
      }
      return false;
    }
    const all = Array.from(document.querySelectorAll('a, button, input, select, textarea'));
    for (const el of all) {
      if (!isVisible(el)) continue;
      const tag = el.tagName ? el.tagName.toLowerCase() : '';
      if (tag === 'a') {
        if (el.textContent.trim() !== '') continue;
        if (accLabel(el)) continue;
        let described = false;
        const imgs = el.querySelectorAll('img');
        for (const im of imgs) {
          const a = im.getAttribute('alt');
          if (a && a.trim() !== '') { described = true; break; }
        }
        if (described) continue;
        add(el);
      } else if (tag === 'button') {
        if (el.textContent.trim() !== '') continue;
        if (accLabel(el)) continue;
        add(el);
      } else if (tag === 'input' || tag === 'select' || tag === 'textarea') {
        if (tag === 'input') {
          const t = (el.getAttribute('type') || 'text').toLowerCase();
          if (!['text', 'search', 'email', 'password', 'tel', 'url', ''].includes(t)) continue;
        }
        if (accLabel(el)) continue;
        if (hasLabel(el)) continue;
        const ph = el.getAttribute('placeholder');
        if (ph && ph.trim() !== '') continue;
        add(el);
      }
    }
  }
  const markedEls = candidates.slice(0, 12);
  markedEls.forEach((el, idx) => {
    try {
      el.style.setProperty('outline', '3px solid red', 'important');
      el.style.setProperty('outline-offset', '0px', 'important');
    } catch (e) {
      el.style.outline = '3px solid red';
    }
    const r = el.getBoundingClientRect();
    const label = document.createElement('div');
    label.textContent = String(idx + 1);
    label.style.cssText = 'position:absolute; left:' + (r.left + window.scrollX) + 'px; top:' + (r.top + window.scrollY) + 'px; background:red; color:white; font-weight:bold; font-size:12px; line-height:12px; padding:2px 4px; z-index:2147483647; pointer-events:none; border:1px solid white;';
    try {
      document.body.appendChild(label);
    } catch (e) {
      document.documentElement.appendChild(label);
    }
  });
  if (markedEls.length > 0) {
    try {
      markedEls[0].scrollIntoView({block: 'start', inline: 'nearest'});
      window.scrollBy(0, -10);
    } catch (e) {}
  }
  return markedEls.map((el) => {
    const r = el.getBoundingClientRect();
    return {x: r.left + window.scrollX, y: r.top + window.scrollY, width: r.width, height: r.height};
  });
}
"""

_DRAW_JS = """
(issues) => {
  const drawn = [];
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  issues.forEach((issue, idx) => {
    const box = issue.box;
    const left = box[0] / 100 * vw;
    const top = box[1] / 100 * vh;
    const width = box[2] / 100 * vw;
    const height = box[3] / 100 * vh;
    const el = document.createElement('div');
    el.style.cssText = 'position:absolute; left:' + left + 'px; top:' + top + 'px; width:' + width + 'px; height:' + height + 'px; border:3px solid red; box-sizing:border-box; z-index:2147483647; pointer-events:none;';
    try {
      document.body.appendChild(el);
    } catch (e) {
      document.documentElement.appendChild(el);
    }
    const label = document.createElement('div');
    label.textContent = String(idx + 1);
    label.style.cssText = 'position:absolute; left:' + left + 'px; top:' + top + 'px; background:red; color:white; font-weight:bold; font-size:12px; line-height:12px; padding:2px 4px; z-index:2147483647; pointer-events:none; border:1px solid white;';
    try {
      document.body.appendChild(label);
    } catch (e) {
      document.documentElement.appendChild(label);
    }
    drawn.push({x: left, y: top, width: width, height: height});
  });
  window.scrollTo(0, 0);
  return drawn;
}
"""

_DRAW_IMAGE_JS = """
(issues) => {
  const drawn = [];
  const img = document.querySelector('img');
  const iw = img ? (img.naturalWidth || img.width || window.innerWidth) : window.innerWidth;
  const ih = img ? (img.naturalHeight || img.height || window.innerHeight) : window.innerHeight;
  const ox = img ? img.offsetLeft : 0;
  const oy = img ? img.offsetTop : 0;
  issues.forEach((issue, idx) => {
    const box = issue.box;
    const left = ox + box[0] / 100 * iw;
    const top = oy + box[1] / 100 * ih;
    const width = box[2] / 100 * iw;
    const height = box[3] / 100 * ih;
    const el = document.createElement('div');
    el.style.cssText = 'position:absolute; left:' + left + 'px; top:' + top + 'px; width:' + width + 'px; height:' + height + 'px; border:3px solid red; box-sizing:border-box; z-index:2147483647; pointer-events:none;';
    try {
      document.body.appendChild(el);
    } catch (e) {
      document.documentElement.appendChild(el);
    }
    const label = document.createElement('div');
    label.textContent = String(idx + 1);
    label.style.cssText = 'position:absolute; left:' + left + 'px; top:' + top + 'px; background:red; color:white; font-weight:bold; font-size:12px; line-height:12px; padding:2px 4px; z-index:2147483647; pointer-events:none; border:1px solid white;';
    try {
      document.body.appendChild(label);
    } catch (e) {
      document.documentElement.appendChild(label);
    }
    drawn.push({x: left, y: top, width: width, height: height});
  });
  window.scrollTo(0, 0);
  return drawn;
}
"""

_IMAGE_SIZE_JS = """
() => {
  const img = document.querySelector('img');
  if (!img) return {width: 0, height: 0};
  return {width: img.naturalWidth || img.width || 0, height: img.naturalHeight || img.height || 0, x: img.offsetLeft || 0, y: img.offsetTop || 0};
}
"""

_QUOTE_JS = """
(quote) => {
  function norm(s) { return (s || '').toLowerCase().replace(/\\s+/g, ' ').trim(); }
  const target = norm(quote);
  if (!target) return null;
  function isVisible(el) {
    if (!el || el === document.documentElement || el === document.body) return false;
    const tag = el.tagName ? el.tagName.toLowerCase() : '';
    if (['script', 'style', 'noscript', 'template', 'head', 'html'].includes(tag)) return false;
    try {
      const style = window.getComputedStyle(el);
      if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
    } catch (e) { return false; }
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) return false;
    return true;
  }
  function ownText(el) {
    const parts = [];
    for (const n of el.childNodes) {
      if (n.nodeType === 3) parts.push(n.textContent);
    }
    return norm(parts.join(' '));
  }
  function depth(el) {
    let d = 0;
    let p = el;
    while (p) { d += 1; p = p.parentElement; }
    return d;
  }
  const all = Array.from(document.querySelectorAll('*'));
  let found = null;
  for (const el of all) {
    if (!isVisible(el)) continue;
    if (!ownText(el).includes(target)) continue;
    found = el;
    break;
  }
  if (!found) {
    let bestDepth = -1;
    for (const el of all) {
      if (!isVisible(el)) continue;
      if (!norm(el.textContent).includes(target)) continue;
      const d = depth(el);
      if (d > bestDepth) { bestDepth = d; found = el; }
    }
  }
  if (!found) return null;
  try {
    found.style.setProperty('outline', '3px solid red', 'important');
    found.style.setProperty('outline-offset', '0px', 'important');
  } catch (e) {
    found.style.outline = '3px solid red';
  }
  const r0 = found.getBoundingClientRect();
  const label = document.createElement('div');
  label.textContent = '1';
  label.style.cssText = 'position:absolute; left:' + (r0.left + window.scrollX) + 'px; top:' + (r0.top + window.scrollY) + 'px; background:red; color:white; font-weight:bold; font-size:12px; line-height:12px; padding:2px 4px; z-index:2147483647; pointer-events:none; border:1px solid white;';
  try {
    document.body.appendChild(label);
  } catch (e) {
    document.documentElement.appendChild(label);
  }
  try { found.scrollIntoView({block: 'center', inline: 'nearest'}); } catch (e) {}
  const r = found.getBoundingClientRect();
  return {x: r.left + window.scrollX, y: r.top + window.scrollY, width: r.width, height: r.height};
}
"""

_SIZE_JS = """
() => ({
  width: Math.max(document.documentElement.scrollWidth, document.body ? document.body.scrollWidth : 0),
  height: Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0)
})
"""


def _with_scheme(address):
    try:
        if not isinstance(address, str):
            return ""
        value = address.strip()
        if not value:
            return ""
        if "://" not in value:
            value = "https://" + value
        return value
    except Exception:
        return ""


def _collect_checks(findings):
    try:
        checks = []
        if not isinstance(findings, list):
            return checks
        for item in findings:
            try:
                if not isinstance(item, dict):
                    continue
                check = item.get("check")
                if check in _HANDLED_CHECKS and check not in checks:
                    checks.append(check)
            except Exception:
                continue
        return checks
    except Exception:
        return []


def _caption(check, marked):
    try:
        if check == "mobile_viewport_meta":
            return "How the page opens on a phone: the whole desktop layout shrunk to fit."
        if check == "visual_glitch":
            return "Phone screen screenshot showing the first screen of the page."
        noun = "elements"
        description = ""
        if check == "mobile_overflow":
            noun = "elements"
            description = "sticking out past the phone screen edge"
        elif check == "small_text":
            noun = "elements"
            description = "with text under 12 pixels"
        elif check == "small_tap_targets":
            noun = "tap targets"
            description = "smaller than 32 pixels"
        elif check == "images_alt":
            noun = "images"
            description = "with no description"
        elif check == "dead_links":
            noun = "dead links"
            description = "with broken addresses"
        elif check == "unnamed_controls":
            noun = "unnamed controls"
            description = "with no accessible name"
        else:
            return "Elements outlined in red on a phone screen."
        if marked == 1:
            singular = noun
            if noun.endswith("s") and noun != "images":
                singular = noun[:-1]
            elif noun == "images":
                singular = "image"
            elif noun == "dead links":
                singular = "dead link"
            return "%s %s %s, outlined in red on a phone screen." % (marked, singular, description)
        return "%s %s %s, outlined in red on a phone screen." % (marked, noun, description)
    except Exception:
        return "Elements outlined in red on a phone screen."


def _parse_boxes(value):
    boxes = []
    try:
        if not isinstance(value, list):
            return boxes
        for item in value:
            try:
                if isinstance(item, dict):
                    x = float(item.get("x", 0))
                    y = float(item.get("y", 0))
                    w = float(item.get("width", 0))
                    h = float(item.get("height", 0))
                elif isinstance(item, (list, tuple)) and len(item) >= 4:
                    x = float(item[0])
                    y = float(item[1])
                    w = float(item[2])
                    h = float(item[3])
                else:
                    continue
                boxes.append((x, y, w, h))
            except Exception:
                continue
        return boxes
    except Exception:
        return boxes


def _parse_visual_issues(visual_issues):
    parsed = []
    try:
        if not isinstance(visual_issues, list):
            return parsed
        for item in visual_issues:
            try:
                if not isinstance(item, dict):
                    continue
                box = item.get("box")
                if not isinstance(box, (list, tuple)) or len(box) != 4:
                    continue
                vals = []
                ok = True
                for v in box:
                    if isinstance(v, bool):
                        ok = False
                        break
                    if isinstance(v, int):
                        iv = v
                    elif isinstance(v, float) and v.is_integer():
                        iv = int(v)
                    else:
                        ok = False
                        break
                    if iv < 0 or iv > 100:
                        ok = False
                        break
                    vals.append(iv)
                if not ok:
                    continue
                what = item.get("what")
                if what is None:
                    what_text = ""
                elif isinstance(what, str):
                    what_text = what.strip()
                else:
                    what_text = str(what).strip()
                parsed.append({"what": what_text, "box": vals})
            except Exception:
                continue
        return parsed
    except Exception:
        return parsed


def _parse_quote_targets(quote_targets):
    parsed = []
    seen = set()
    try:
        if not isinstance(quote_targets, list):
            return parsed
        for item in quote_targets:
            try:
                if len(parsed) >= 8:
                    break
                if not isinstance(item, dict):
                    continue
                check = item.get("check")
                if not isinstance(check, str):
                    continue
                check = check.strip()
                if not check or check in seen:
                    continue
                quote = item.get("quote")
                if not isinstance(quote, str) or not quote.strip():
                    continue
                raw_url = item.get("url")
                url = _with_scheme(raw_url) if isinstance(raw_url, str) else ""
                if not url:
                    continue
                seen.add(check)
                parsed.append({"check": check, "url": url, "quote": quote})
            except Exception:
                continue
        return parsed
    except Exception:
        return parsed


def _existing_file(path_value):
    try:
        if path_value is None:
            return None
        try:
            candidate = os.fspath(path_value)
        except Exception:
            candidate = str(path_value)
        if isinstance(candidate, str) and candidate and os.path.isfile(candidate):
            return candidate
        return None
    except Exception:
        return None


def _image_dimensions(path_value):
    try:
        if not path_value:
            return None
        with open(path_value, "rb") as fh:
            header = fh.read(65536)
        if not header or len(header) < 10:
            return None
        if header[:8] == b"\x89PNG\r\n\x1a\n" and len(header) >= 24:
            width = int.from_bytes(header[16:20], "big")
            height = int.from_bytes(header[20:24], "big")
            if width > 0 and height > 0:
                return (int(width), int(height))
            return None
        if header[:6] in (b"GIF87a", b"GIF89a") and len(header) >= 10:
            width = int.from_bytes(header[6:8], "little")
            height = int.from_bytes(header[8:10], "little")
            if width > 0 and height > 0:
                return (int(width), int(height))
            return None
        if header[:2] == b"\xff\xd8":
            pos = 2
            while pos + 9 < len(header):
                if header[pos] != 0xFF:
                    pos += 1
                    continue
                marker = header[pos + 1]
                if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    if pos + 9 <= len(header):
                        height = int.from_bytes(header[pos + 5:pos + 7], "big")
                        width = int.from_bytes(header[pos + 7:pos + 9], "big")
                        if width > 0 and height > 0:
                            return (int(width), int(height))
                    return None
                if marker in (0xD8, 0x01) or (0xD0 <= marker <= 0xD9):
                    pos += 2
                    continue
                if pos + 4 > len(header):
                    return None
                seg_len = int.from_bytes(header[pos + 2:pos + 4], "big")
                if seg_len < 2:
                    return None
                pos += 2 + seg_len
            return None
        if header[:4] == b"RIFF" and header[8:12] == b"WEBP" and len(header) >= 30:
            if header[12:16] == b"VP8 " and len(header) >= 30:
                width = int.from_bytes(header[26:28], "little") & 0x3FFF
                height = int.from_bytes(header[28:30], "little") & 0x3FFF
                if width > 0 and height > 0:
                    return (int(width), int(height))
            if header[12:16] == b"VP8L" and len(header) >= 25:
                b0 = header[21]
                b1 = header[22]
                b2 = header[23]
                b3 = header[24]
                width = ((b1 & 0x3F) << 8) | b0
                height = (((b2 & 0x0F) << 10) | (b2 << 2) | ((b1 & 0xC0) >> 6)) + 1
                width += 1
                if width > 0 and height > 0:
                    return (int(width), int(height))
            if header[12:16] == b"VP8X" and len(header) >= 30:
                width = int.from_bytes(header[24:27], "little") + 1
                height = int.from_bytes(header[27:30], "little") + 1
                if width > 0 and height > 0:
                    return (int(width), int(height))
            return None
        return None
    except Exception:
        return None


def _compute_crop(boxes, margin, page_w, page_h, cap_height=None):
    try:
        if not boxes:
            return None
        used = list(boxes)
        if cap_height is not None:
            try:
                top0 = min(b[1] for b in used)
                bottom0 = max(b[1] + b[3] for b in used)
                if (bottom0 - top0) + 2 * margin > cap_height:
                    used = used[:3]
            except Exception:
                pass
        left = min(b[0] for b in used) - margin
        top = min(b[1] for b in used) - margin
        right = max(b[0] + b[2] for b in used) + margin
        bottom = max(b[1] + b[3] for b in used) + margin
        if right - left < 320:
            cx = (left + right) / 2.0
            left = cx - 160
            right = cx + 160
        if bottom - top < 240:
            cy = (top + bottom) / 2.0
            top = cy - 120
            bottom = cy + 120
        try:
            pw = float(page_w)
        except Exception:
            pw = 0
        try:
            ph = float(page_h)
        except Exception:
            ph = 0
        if pw <= 0:
            pw = right
        if ph <= 0:
            ph = bottom
        if left < 0:
            right -= left
            left = 0
        if right > pw:
            left -= (right - pw)
            right = pw
        if left < 0:
            left = 0
        if top < 0:
            bottom -= top
            top = 0
        if bottom > ph:
            top -= (bottom - ph)
            bottom = ph
        if top < 0:
            top = 0
        left_i = int(math.floor(left))
        top_i = int(math.floor(top))
        right_i = int(math.ceil(right))
        bottom_i = int(math.ceil(bottom))
        if left_i < 0:
            left_i = 0
        if top_i < 0:
            top_i = 0
        if right_i > pw:
            right_i = int(pw)
        if bottom_i > ph:
            bottom_i = int(ph)
        width = right_i - left_i
        height = bottom_i - top_i
        if width <= 0 or height <= 0:
            return None
        return (left_i, top_i, width, height)
    except Exception:
        return None


def _cap_crop_height(crop, boxes, page_w, page_h, cap_height):
    try:
        if crop is None or cap_height is None:
            return crop
        left, top, width, height = crop
        if height <= cap_height:
            return crop
        try:
            ph = float(page_h)
        except Exception:
            ph = 0
        cy = top + height / 2.0
        try:
            if boxes:
                cy = sum(b[1] + b[3] / 2.0 for b in boxes) / float(len(boxes))
        except Exception:
            pass
        new_top = int(round(cy - cap_height / 2.0))
        if ph > cap_height:
            if new_top < 0:
                new_top = 0
            if new_top > int(ph - cap_height):
                new_top = int(ph - cap_height)
            new_height = int(cap_height)
        elif ph > 0:
            new_top = 0
            new_height = int(ph)
        else:
            new_height = int(cap_height)
        if new_height <= 0:
            return crop
        return (left, new_top, width, new_height)
    except Exception:
        return crop


async def _page_size(page):
    try:
        size = await page.evaluate(_SIZE_JS)
        if isinstance(size, dict):
            return (size.get("width"), size.get("height"))
        if isinstance(size, (list, tuple)) and len(size) >= 2:
            return (size[0], size[1])
    except Exception:
        pass
    return (None, None)


async def _screenshot_cropped(page, path, rect):
    left, top, width, height = rect
    try:
        left = int(left)
    except Exception:
        left = 0
    try:
        top = int(top)
    except Exception:
        top = 0
    try:
        width = int(width)
    except Exception:
        width = 0
    try:
        height = int(height)
    except Exception:
        height = 0
    if left < 0:
        left = 0
    if top < 0:
        top = 0
    if width <= 0 or height <= 0:
        await page.screenshot(path=path, full_page=True)
        return
    try:
        await page.evaluate("() => { window.scrollTo(0, 0); }")
    except Exception:
        pass
    try:
        await asyncio.sleep(0.2)
    except Exception:
        pass
    try:
        await page.screenshot(path=path, full_page=True, clip={"x": left, "y": top, "width": width, "height": height})
        return
    except Exception:
        pass
    try:
        await page.screenshot(path=path, full_page=True)
        return
    except Exception:
        pass
    await page.screenshot(path=path)


async def _capture_async(url, out_dir, checks, dead_links, visual_issues=None, visual_screenshot=None, quote_targets=None, time_budget=22, _results=None):
    results = _results if isinstance(_results, dict) else {}
    try:
        _budget = float(time_budget)
    except Exception:
        _budget = 22.0
    if _budget < 0:
        _budget = 0.0
    _deadline = time.monotonic() + _budget
    drawable_issues = _parse_visual_issues(visual_issues)[:3]
    visual_shot_path = _existing_file(visual_screenshot)
    parsed_quotes = _parse_quote_targets(quote_targets)
    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=True)
            try:
                for check in checks:
                    if time.monotonic() >= _deadline:
                        break
                    page = None
                    context = None
                    try:
                        visual_size = None
                        if check == "visual_glitch" and drawable_issues and visual_shot_path:
                            visual_size = _image_dimensions(visual_shot_path)
                        if visual_size:
                            context = await browser.new_context(
                                viewport={"width": int(visual_size[0]), "height": int(visual_size[1])},
                                device_scale_factor=1,
                                ignore_https_errors=True,
                            )
                        else:
                            context = await browser.new_context(
                                viewport={"width": 390, "height": 844},
                                device_scale_factor=2,
                                has_touch=True,
                                is_mobile=True,
                                user_agent=_PHONE_USER_AGENT,
                                ignore_https_errors=True,
                            )
                        await guard_async_context(context)
                        page = await context.new_page()
                        try:
                            page.set_default_timeout(20000)
                        except Exception:
                            pass
                        use_visual_screenshot_page = False
                        if check == "visual_glitch" and drawable_issues and visual_shot_path:
                            try:
                                with open(visual_shot_path, "rb") as fh:
                                    raw_data = fh.read()
                                ext = os.path.splitext(visual_shot_path)[1].lower()
                                if ext == ".jpg" or ext == ".jpeg":
                                    mime = "image/jpeg"
                                elif ext == ".gif":
                                    mime = "image/gif"
                                elif ext == ".webp":
                                    mime = "image/webp"
                                else:
                                    mime = "image/png"
                                data_uri = "data:" + mime + ";base64," + base64.b64encode(raw_data).decode("ascii")
                                html_doc = "<!DOCTYPE html><html><head><meta charset=\"utf-8\"><style>html,body{margin:0;padding:0;background:#ffffff}img{display:block;border:0;max-width:none;max-height:none}</style></head><body><img src=\"" + data_uri + "\"></body></html>"
                                await page.goto("about:blank", wait_until="load", timeout=20000)
                                try:
                                    await page.set_content(html_doc, wait_until="load", timeout=20000)
                                except TypeError:
                                    await page.set_content(html_doc)
                                try:
                                    await page.evaluate("() => new Promise((resolve) => { const img = document.querySelector('img'); if (!img || img.complete) { resolve(); return; } img.onload = () => resolve(); img.onerror = () => resolve(); })")
                                except Exception:
                                    pass
                                use_visual_screenshot_page = True
                            except Exception:
                                use_visual_screenshot_page = False
                        if not use_visual_screenshot_page:
                            await page.goto(url, wait_until="load", timeout=20000)
                        await asyncio.sleep(1)
                        filename = "evidence_" + check + ".png"
                        path = os.path.join(out_dir, filename)
                        if check == "visual_glitch" and drawable_issues:
                            if use_visual_screenshot_page:
                                try:
                                    await page.evaluate("() => { window.scrollTo(0, 0); }")
                                except Exception:
                                    pass
                                img_w = None
                                img_h = None
                                try:
                                    size_value = await page.evaluate(_IMAGE_SIZE_JS)
                                    if isinstance(size_value, dict):
                                        img_w = size_value.get("width")
                                        img_h = size_value.get("height")
                                except Exception:
                                    pass
                                if img_w and img_h:
                                    try:
                                        await page.set_viewport_size({"width": int(img_w), "height": int(img_h)})
                                    except Exception:
                                        pass
                                drawn_value = await page.evaluate(_DRAW_IMAGE_JS, drawable_issues)
                                drawn_boxes = _parse_boxes(drawn_value)
                                if not img_w or not img_h:
                                    img_w, img_h = await _page_size(page)
                                if not drawn_boxes:
                                    drawn_boxes = []
                                    fw = 390
                                    fh = 844
                                    try:
                                        if img_w:
                                            fw = float(img_w)
                                        if img_h:
                                            fh = float(img_h)
                                    except Exception:
                                        pass
                                    for issue in drawable_issues:
                                        b = issue.get("box")
                                        drawn_boxes.append((b[0] / 100.0 * fw, b[1] / 100.0 * fh, b[2] / 100.0 * fw, b[3] / 100.0 * fh))
                                crop = _compute_crop(drawn_boxes, 40, img_w, img_h, None)
                                if crop is not None:
                                    await _screenshot_cropped(page, path, crop)
                                else:
                                    await page.screenshot(path=path, full_page=True)
                                caption = " ".join("%d. %s" % (idx + 1, issue.get("what", "")) for idx, issue in enumerate(drawable_issues))
                                results[check] = {
                                    "image": filename,
                                    "marked": len(drawable_issues),
                                    "caption": caption,
                                }
                            else:
                                try:
                                    await page.evaluate("() => { window.scrollTo(0, 0); }")
                                except Exception:
                                    pass
                                drawn_value = await page.evaluate(_DRAW_JS, drawable_issues)
                                drawn_boxes = _parse_boxes(drawn_value)
                                if not drawn_boxes:
                                    drawn_boxes = []
                                    for issue in drawable_issues:
                                        b = issue.get("box")
                                        drawn_boxes.append((b[0] / 100.0 * 390, b[1] / 100.0 * 844, b[2] / 100.0 * 390, b[3] / 100.0 * 844))
                                page_w, page_h = await _page_size(page)
                                crop = _compute_crop(drawn_boxes, 40, page_w, page_h, None)
                                if crop is not None:
                                    await _screenshot_cropped(page, path, crop)
                                else:
                                    await page.screenshot(path=path, full_page=True)
                                caption = " ".join("%d. %s" % (idx + 1, issue.get("what", "")) for idx, issue in enumerate(drawable_issues))
                                results[check] = {
                                    "image": filename,
                                    "marked": len(drawable_issues),
                                    "caption": caption,
                                }
                        elif check in _PLAIN_CHECKS:
                            await page.screenshot(path=path)
                            results[check] = {
                                "image": filename,
                                "marked": 0,
                                "caption": _caption(check, 0),
                            }
                        else:
                            marked_value = await page.evaluate(
                                _MARK_JS,
                                {"check": check, "dead": dead_links},
                            )
                            boxes = _parse_boxes(marked_value)
                            marked = 0
                            if boxes:
                                marked = len(boxes)
                            else:
                                try:
                                    marked = int(marked_value)
                                except Exception:
                                    marked = 0
                            if marked > 0:
                                if boxes:
                                    page_w, page_h = await _page_size(page)
                                    crop = _compute_crop(boxes, 50, page_w, page_h, 900)
                                    if crop is not None:
                                        await _screenshot_cropped(page, path, crop)
                                    else:
                                        await page.screenshot(path=path, full_page=True)
                                else:
                                    await page.screenshot(path=path, full_page=True)
                                results[check] = {
                                    "image": filename,
                                    "marked": marked,
                                    "caption": _caption(check, marked),
                                }
                    except Exception:
                        continue
                    finally:
                        if page is not None:
                            try:
                                await page.close()
                            except Exception:
                                pass
                        if context is not None:
                            try:
                                await context.close()
                            except Exception:
                                pass
                for target in parsed_quotes:
                    if time.monotonic() >= _deadline:
                        break
                    qcheck = target.get("check")
                    qurl = target.get("url")
                    qquote = target.get("quote")
                    if not qcheck or not qurl or not qquote:
                        continue
                    qpage = None
                    qcontext = None
                    try:
                        qcontext = await browser.new_context(
                            viewport={"width": 390, "height": 844},
                            device_scale_factor=2,
                            has_touch=True,
                            is_mobile=True,
                            user_agent=_PHONE_USER_AGENT,
                            ignore_https_errors=True,
                        )
                        await guard_async_context(qcontext)
                        qpage = await qcontext.new_page()
                        try:
                            qpage.set_default_timeout(20000)
                        except Exception:
                            pass
                        await qpage.goto(qurl, wait_until="load", timeout=20000)
                        await asyncio.sleep(1)
                        qfilename = "evidence_" + qcheck + ".png"
                        qpath = os.path.join(out_dir, qfilename)
                        qvalue = await qpage.evaluate(_QUOTE_JS, qquote)
                        if isinstance(qvalue, dict):
                            qboxes = _parse_boxes([qvalue])
                        else:
                            qboxes = _parse_boxes(qvalue)
                        if not qboxes:
                            continue
                        qpage_w, qpage_h = await _page_size(qpage)
                        qcrop = _compute_crop(qboxes, 60, qpage_w, qpage_h, 600)
                        qcrop = _cap_crop_height(qcrop, qboxes, qpage_w, qpage_h, 600)
                        if qcrop is not None:
                            await _screenshot_cropped(qpage, qpath, qcrop)
                        else:
                            await qpage.screenshot(path=qpath, full_page=True)
                        qcaption = 'The words "%s" as they appear on the page, outlined in red.' % qquote[:80]
                        results[qcheck] = {
                            "image": qfilename,
                            "marked": 1,
                            "caption": qcaption,
                        }
                    except Exception:
                        continue
                    finally:
                        if qpage is not None:
                            try:
                                await qpage.close()
                            except Exception:
                                pass
                        if qcontext is not None:
                            try:
                                await qcontext.close()
                            except Exception:
                                pass
            finally:
                try:
                    await browser.close()
                except Exception:
                    pass
    except Exception:
        return results
    return results


def _run_capture(url, out_dir, checks, dead_links, visual_issues=None, visual_screenshot=None, quote_targets=None, time_budget=22):
    try:
        try:
            _budget = float(time_budget)
        except Exception:
            _budget = 22.0
        if _budget < 0:
            _budget = 0.0
        shared = {}
        outcome = {}

        def runner():
            try:
                outcome["value"] = asyncio.run(_capture_async(url, out_dir, checks, dead_links, visual_issues, visual_screenshot, quote_targets, time_budget=_budget, _results=shared))
            except Exception:
                outcome["value"] = dict(shared)

        thread = threading.Thread(target=runner, daemon=True)
        thread.start()
        thread.join(timeout=_budget)
        if thread.is_alive():
            return dict(shared)
        value = outcome.get("value")
        if isinstance(value, dict):
            return value
        return dict(shared)
    except Exception:
        return {}


def capture_evidence(url, out_dir, findings, dead_links, visual_issues=None, visual_screenshot=None, quote_targets=None, time_budget=22):
    try:
        normalized_url = _with_scheme(url) if isinstance(url, str) else ""
        parsed_quotes = _parse_quote_targets(quote_targets)
        if not normalized_url and not parsed_quotes:
            return {}
        try:
            out_dir_str = os.fspath(out_dir)
        except Exception:
            out_dir_str = str(out_dir)
        if not isinstance(out_dir_str, str) or not out_dir_str:
            return {}
        checks = _collect_checks(findings)
        if not checks and not parsed_quotes:
            return {}
        normalized_dead = []
        if isinstance(dead_links, list):
            for item in dead_links:
                try:
                    value = _with_scheme(item)
                    if value and value not in normalized_dead:
                        normalized_dead.append(value)
                except Exception:
                    continue
        try:
            os.makedirs(out_dir_str, exist_ok=True)
        except Exception:
            return {}
        result = _run_capture(normalized_url, out_dir_str, checks, normalized_dead, visual_issues, visual_screenshot, quote_targets, time_budget=time_budget)
        if not isinstance(result, dict):
            return {}
        return result
    except Exception:
        return {}
