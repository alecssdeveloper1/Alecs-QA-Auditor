import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

from netguard import guard_async_context

VIEWPORTS = [
    {"name": "phone_360x800", "kind": "phone", "width": 360, "height": 800},
    {"name": "phone_390x844", "kind": "phone", "width": 390, "height": 844},
    {"name": "phone_414x896", "kind": "phone", "width": 414, "height": 896},
    {"name": "desktop_1366x768", "kind": "desktop", "width": 1366, "height": 768},
    {"name": "desktop_1536x864", "kind": "desktop", "width": 1536, "height": 864},
    {"name": "desktop_1920x1080", "kind": "desktop", "width": 1920, "height": 1080},
]

_IPHONE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1"
)

_EVAL_JS = """() => {
  const vw = window.innerWidth;
  let wide = 0;
  if (document.body) {
    document.body.querySelectorAll('*').forEach((el) => {
      const r = el.getBoundingClientRect();
      if (r.width > 0 && (r.right > vw + 1 || r.left < -1)) {
        wide++;
      }
    });
  }
  let smallText = 0;
  document.querySelectorAll('*').forEach((el) => {
    let hasText = false;
    el.childNodes.forEach((n) => {
      if (n.nodeType === 3 && n.textContent.trim().length > 0) {
        hasText = true;
      }
    });
    if (hasText) {
      const fs = parseFloat(window.getComputedStyle(el).fontSize);
      if (!isNaN(fs) && fs < 12) {
        smallText++;
      }
    }
  });
  let smallTap = 0;
  document.querySelectorAll('a, button, input, select').forEach((el) => {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && (r.width < 32 || r.height < 32)) {
      smallTap++;
    }
  });
  const imgs = document.querySelectorAll('img');
  let withoutAlt = 0;
  imgs.forEach((img) => {
    const alt = img.getAttribute('alt');
    if (alt === null || alt === '') {
      withoutAlt++;
    }
  });
  let bodyFont = 0;
  if (document.body) {
    bodyFont = parseFloat(window.getComputedStyle(document.body).fontSize);
  }
  if (isNaN(bodyFont)) {
    bodyFont = 0;
  }
  return {
    horizontal_overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
    wide_elements: wide,
    small_text_elements: smallText,
    small_tap_targets: smallTap,
    viewport_meta: document.querySelector('meta[name="viewport"]') !== null,
    base_font_px: bodyFont,
    images_total: imgs.length,
    images_without_alt: withoutAlt,
    h1_count: document.querySelectorAll('h1').length,
    page_height: document.documentElement.scrollHeight,
    title: document.title
  };
}"""


def _short_error(exc):
    try:
        text = str(exc).strip()
        if not text:
            text = type(exc).__name__
        text = text.replace("\n", " ").replace("\r", " ")
        return text[:200]
    except Exception:
        return "error"


def _failure_result(viewport, error):
    return {
        "name": viewport["name"],
        "kind": viewport["kind"],
        "width": viewport["width"],
        "height": viewport["height"],
        "screenshot": None,
        "horizontal_overflow": False,
        "wide_elements": 0,
        "small_text_elements": 0,
        "small_tap_targets": 0,
        "page_height": 0,
        "error": error,
    }


def _default_result():
    return {
        "viewports": [_failure_result(vp, "browser could not start") for vp in VIEWPORTS],
        "viewport_meta": False,
        "base_font_px": 0.0,
        "images_total": 0,
        "images_without_alt": 0,
        "h1_count": 0,
        "title": "",
        "error": "browser could not start",
    }


async def _check_one(browser, viewport, url, out_dir_path):
    name = viewport["name"]
    kind = viewport["kind"]
    width = viewport["width"]
    height = viewport["height"]
    context = None
    try:
        if kind == "phone":
            context_kwargs = {
                "viewport": {"width": width, "height": height},
                "device_scale_factor": 2,
                "is_mobile": True,
                "has_touch": True,
                "user_agent": _IPHONE_UA,
                "ignore_https_errors": True,
            }
        else:
            context_kwargs = {
                "viewport": {"width": width, "height": height},
                "device_scale_factor": 1,
                "ignore_https_errors": True,
            }
        context = await browser.new_context(**context_kwargs)
        await guard_async_context(context)
        page = await context.new_page()
        await page.goto(url, wait_until="load", timeout=25000)
        await page.wait_for_timeout(1500)
        screenshot_path = out_dir_path / (name + ".png")
        await page.screenshot(path=str(screenshot_path), full_page=False)
        data = await page.evaluate(_EVAL_JS)
        if not isinstance(data, dict):
            data = {}
        result = {
            "name": name,
            "kind": kind,
            "width": width,
            "height": height,
            "screenshot": str(screenshot_path.resolve()),
            "horizontal_overflow": bool(data.get("horizontal_overflow", False)),
            "wide_elements": int(data.get("wide_elements", 0) or 0),
            "small_text_elements": int(data.get("small_text_elements", 0) or 0),
            "small_tap_targets": int(data.get("small_tap_targets", 0) or 0),
            "page_height": int(data.get("page_height", 0) or 0),
            "error": None,
        }
        return result, data
    except Exception as exc:
        return _failure_result(viewport, _short_error(exc)), None
    finally:
        if context is not None:
            try:
                await context.close()
            except Exception:
                pass


async def _run_all(url, out_dir_path):
    browser = None
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            try:
                results = await asyncio.gather(
                    *[_check_one(browser, vp, url, out_dir_path) for vp in VIEWPORTS]
                )
            finally:
                try:
                    await browser.close()
                except Exception:
                    pass
    except Exception as exc:
        viewports = [_failure_result(vp, _short_error(exc)) for vp in VIEWPORTS]
        return {
            "viewports": viewports,
            "viewport_meta": False,
            "base_font_px": 0.0,
            "images_total": 0,
            "images_without_alt": 0,
            "h1_count": 0,
            "title": "",
            "error": _short_error(exc),
        }
    viewports = [item[0] for item in results]
    evals = [item[1] for item in results]
    chosen = None
    for vp, data in zip(VIEWPORTS, evals):
        if vp["name"] == "phone_390x844" and data is not None:
            chosen = data
            break
    if chosen is None:
        for data in evals:
            if data is not None:
                chosen = data
                break
    if chosen is None:
        first_error = None
        for vp_result in viewports:
            if vp_result.get("error"):
                first_error = vp_result["error"]
                break
        return {
            "viewports": viewports,
            "viewport_meta": False,
            "base_font_px": 0.0,
            "images_total": 0,
            "images_without_alt": 0,
            "h1_count": 0,
            "title": "",
            "error": first_error if first_error else "all viewports failed",
        }
    try:
        base_font = float(chosen.get("base_font_px", 0.0) or 0.0)
    except Exception:
        base_font = 0.0
    return {
        "viewports": viewports,
        "viewport_meta": bool(chosen.get("viewport_meta", False)),
        "base_font_px": base_font,
        "images_total": int(chosen.get("images_total", 0) or 0),
        "images_without_alt": int(chosen.get("images_without_alt", 0) or 0),
        "h1_count": int(chosen.get("h1_count", 0) or 0),
        "title": str(chosen.get("title", "") or ""),
        "error": None,
    }


def run_render_checks(url, out_dir):
    try:
        url_str = str(url).strip() if url is not None else ""
        if url_str and "://" not in url_str:
            url_str = "https://" + url_str
        out_dir_path = Path(out_dir)
        try:
            out_dir_path.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        try:
            out_dir_path = out_dir_path.resolve()
        except Exception:
            pass
        result = asyncio.run(_run_all(url_str, out_dir_path))
        if not isinstance(result, dict):
            return _default_result()
        return result
    except Exception as exc:
        try:
            fallback = _default_result()
            fallback["error"] = _short_error(exc)
            return fallback
        except Exception:
            return {
                "viewports": [],
                "viewport_meta": False,
                "base_font_px": 0.0,
                "images_total": 0,
                "images_without_alt": 0,
                "h1_count": 0,
                "title": "",
                "error": "browser could not start",
            }
