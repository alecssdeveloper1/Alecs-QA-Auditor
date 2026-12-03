import asyncio
import threading
import time
from urllib.parse import urlparse

from playwright.async_api import async_playwright

from netguard import guard_async_context

__all__ = ["run_browser_checks"]

_TRACKERS = [
    ("Google Tag Manager", ["googletagmanager.com", "tagmanager.google.com"], ["googletagmanager.com"]),
    ("Google Analytics", ["google-analytics.com", "google-analytics.net", "analytics.google.com"], ["google-analytics.com", "/collect", "gtag/js"]),
    ("Google Ads and DoubleClick", ["doubleclick.net", "googleadservices.com", "googlesyndication.com", "ads.google.com"], ["doubleclick.net", "googleadservices.com", "googlesyndication.com", "google.com/pagead", "/pagead/"]),
    ("Meta Pixel", ["connect.facebook.net", "facebook.net"], ["connect.facebook.net", "facebook.net/tr"]),
    ("TikTok Pixel", ["analytics.tiktok.com", "business-api.tiktok.com"], ["analytics.tiktok.com"]),
    ("Hotjar", ["hotjar.com"], ["hotjar.com"]),
    ("Microsoft Clarity", ["clarity.ms", "c.clarity.ms", "www.clarity.ms", "a.clarity.ms"], ["clarity.ms"]),
    ("Microsoft Advertising", ["bat.bing.com", "c.bing.com"], ["bat.bing.com"]),
    ("LinkedIn Insight", ["snap.licdn.com"], ["snap.licdn.com"]),
    ("X Ads", ["ads-twitter.com", "analytics.twitter.com", "static.ads-twitter.com", "ads.twitter.com"], ["ads-twitter.com", "analytics.twitter.com"]),
    ("Pinterest Tag", ["s.pinimg.com", "analytics.pinterest.com"], ["s.pinimg.com", "pinterest.com/tr"]),
    ("Snapchat Pixel", ["sc-static.net", "snapchat.com"], ["sc-static.net"]),
    ("Klaviyo", ["klaviyo.com"], ["klaviyo.com"]),
]

_METRICS_JS = r"""
() => {
  function isVisible(el) {
    if (!el || !el.getBoundingClientRect) return false;
    var rect = el.getBoundingClientRect();
    if (rect.width === 0 || rect.height === 0) return false;
    var style = window.getComputedStyle(el);
    if (!style) return false;
    if (style.display === "none") return false;
    if (style.visibility === "hidden" || style.visibility === "collapse") return false;
    if (parseFloat(style.opacity) === 0) return false;
    return true;
  }
  function ownText(el) {
    return ((el.innerText || el.textContent || "") + "").trim();
  }
  var consentBannerFound = false;
  try {
    var consentWords = /cookie|consent|galletas|consentimiento|cookies|consimtamant|consimțământ|confidentialitate|confidențialitate|gdpr|preferinte|preferințe/;
    var controlWords = /accept|reject|decline|agree|aceptar|rechazar|permitir|allow|denegar|guardar|save|continue|continuar|accepta|acceptă|refuz|resping|dezacord|permite|salveaza|salvează|continua|continuă|sunt de acord|de acord/;
    var all = document.querySelectorAll("body *");
    for (var i = 0; i < all.length; i++) {
      var el = all[i];
      if (!isVisible(el)) continue;
      var txt = ownText(el);
      if (!txt) continue;
      if (txt.length > 3000) continue;
      if (!consentWords.test(txt.toLowerCase())) continue;
      var controls = el.querySelectorAll('button, a, input[type="button"], input[type="submit"], input[type="reset"], [role="button"]');
      var hasControl = false;
      for (var j = 0; j < controls.length; j++) {
        var c = controls[j];
        if (!isVisible(c)) continue;
        var ct = (ownText(c) + " " + (c.getAttribute("aria-label") || "") + " " + (c.getAttribute("value") || "") + " " + (c.getAttribute("title") || "")).toLowerCase();
        if (controlWords.test(ct)) { hasControl = true; break; }
      }
      if (hasControl) { consentBannerFound = true; break; }
    }
  } catch (e) {}
  var unnamedLinks = 0;
  try {
    document.querySelectorAll("a").forEach(function(el) {
      if (!isVisible(el)) return;
      var txt = ownText(el);
      var aria = (el.getAttribute("aria-label") || "").trim();
      var labelledby = (el.getAttribute("aria-labelledby") || "").trim();
      var title = (el.getAttribute("title") || "").trim();
      var imgDesc = "";
      el.querySelectorAll("img").forEach(function(img) {
        var alt = (img.getAttribute("alt") || "").trim();
        var carica = (img.getAttribute("aria-label") || "").trim();
        var ititle = (img.getAttribute("title") || "").trim();
        if (alt || carica || ititle) imgDesc = "x";
      });
      el.querySelectorAll("input[type='image']").forEach(function(inp) {
        var alt2 = (inp.getAttribute("alt") || "").trim();
        if (alt2) imgDesc = "x";
      });
      if (!txt && !aria && !labelledby && !title && !imgDesc) unnamedLinks++;
    });
  } catch (e) {}
  var unnamedButtons = 0;
  try {
    document.querySelectorAll('button, input[type="button"], input[type="submit"], input[type="reset"], [role="button"]').forEach(function(el) {
      if (!isVisible(el)) return;
      var txt = ownText(el);
      var val = (el.getAttribute("value") || "").trim();
      var aria = (el.getAttribute("aria-label") || "").trim();
      var labelledby = (el.getAttribute("aria-labelledby") || "").trim();
      var title = (el.getAttribute("title") || "").trim();
      var imgDesc = "";
      if (el.querySelectorAll) {
        el.querySelectorAll("img").forEach(function(img) {
          var alt = (img.getAttribute("alt") || "").trim();
          var carica = (img.getAttribute("aria-label") || "").trim();
          if (alt || carica) imgDesc = "x";
        });
      }
      if (!txt && !val && !aria && !labelledby && !title && !imgDesc) unnamedButtons++;
    });
  } catch (e) {}
  var inputsWithoutLabel = 0;
  try {
    var labelFors = {};
    document.querySelectorAll("label[for]").forEach(function(l) {
      var f = l.getAttribute("for");
      if (f) labelFors[f] = true;
    });
    var textTypes = {text: true, search: true, email: true, password: true, tel: true, url: true, number: true, "": true};
    document.querySelectorAll("input, select, textarea").forEach(function(el) {
      if (!isVisible(el)) return;
      if (el.tagName === "INPUT") {
        var t = (el.getAttribute("type") || "text").toLowerCase();
        if (!textTypes.hasOwnProperty(t)) return;
      }
      var has = false;
      var id = el.getAttribute("id") || "";
      if (id && labelFors[id]) has = true;
      try { if (el.closest && el.closest("label")) has = true; } catch (e2) {}
      if ((el.getAttribute("aria-label") || "").trim()) has = true;
      if ((el.getAttribute("aria-labelledby") || "").trim()) has = true;
      if ((el.getAttribute("placeholder") || "").trim()) has = true;
      if (!has) inputsWithoutLabel++;
    });
  } catch (e) {}
  var duplicateIds = 0;
  try {
    var counts = {};
    document.querySelectorAll("[id]").forEach(function(el) {
      var id = el.getAttribute("id") || "";
      if (!id) return;
      counts[id] = (counts[id] || 0) + 1;
    });
    Object.keys(counts).forEach(function(k) { if (counts[k] > 1) duplicateIds++; });
  } catch (e) {}
  var pageText = "";
  try {
    if (document.body) {
      pageText = (document.body.innerText || "").trim();
      if (!pageText) {
        var clone = document.body.cloneNode(true);
        clone.querySelectorAll("script,style,noscript").forEach(function(n) { n.remove(); });
        pageText = (clone.textContent || "").replace(/\s+/g, " ").trim();
      }
    }
  } catch (e) {}
  var privacyLink = "";
  var contactSignals = [];
  try {
    var privacyRe = /privacy|privacidad|confidentialitate|confidențialitate|confidential|gdpr|politica de confidentialitate|politica de confidențialitate|politica\-confidentialitate|politica\-confidențialitate|data\-protection|protectia datelor|protecția datelor/;
    var contactTextRe = /contact|contacto|contacto|contacteaza|contactează|contactati|contactați|whatsapp|telefon|email|e\-mail|scrie\-ne|suna\-ne|sună\-ne|suport|support|helpdesk|ajutor/;
    var links = document.querySelectorAll("a[href]");
    for (var k = 0; k < links.length; k++) {
      var a = links[k];
      var atxt = ownText(a).toLowerCase();
      var ahref = (a.href || "").toLowerCase();
      var alabel = ((a.getAttribute("aria-label") || "") + " " + (a.getAttribute("title") || "")).toLowerCase();
      var combined = atxt + " " + ahref + " " + alabel;
      if (!privacyLink && privacyRe.test(combined)) {
        privacyLink = a.href || "";
      }
      if (ahref.indexOf("tel:") === 0) {
        if (contactSignals.indexOf("phone link") === -1) contactSignals.push("phone link");
      }
      if (ahref.indexOf("mailto:") === 0) {
        if (contactSignals.indexOf("email link") === -1) contactSignals.push("email link");
      }
      if (ahref.indexOf("wa.me") !== -1 || ahref.indexOf("api.whatsapp.com") !== -1 || ahref.indexOf("whatsapp") !== -1 || atxt.indexOf("whatsapp") !== -1) {
        if (contactSignals.indexOf("whatsapp link") === -1) contactSignals.push("whatsapp link");
      }
      if (contactTextRe.test(combined)) {
        var signal = "contact link";
        if (contactSignals.indexOf(signal) === -1) contactSignals.push(signal);
      }
    }
    var buttons = document.querySelectorAll("button, [role='button'], input[type='button'], input[type='submit']");
    for (var b = 0; b < buttons.length; b++) {
      var btn = buttons[b];
      var btxt = (ownText(btn) + " " + (btn.getAttribute("aria-label") || "") + " " + (btn.getAttribute("title") || "") + " " + (btn.getAttribute("onclick") || "")).toLowerCase();
      if (btxt.indexOf("whatsapp") !== -1 || btxt.indexOf("wa.me") !== -1) {
        if (contactSignals.indexOf("whatsapp link") === -1) contactSignals.push("whatsapp link");
      }
      if (contactTextRe.test(btxt)) {
        if (contactSignals.indexOf("contact control") === -1) contactSignals.push("contact control");
      }
    }
  } catch (e) {}
  var zoomDisabled = false;
  try {
    var viewportMetas = document.querySelectorAll('meta[name="viewport"]');
    for (var v = 0; v < viewportMetas.length; v++) {
      var vpContent = (viewportMetas[v].getAttribute("content") || "").toLowerCase();
      if (!vpContent) continue;
      var vpParts = vpContent.split(",");
      for (var vp = 0; vp < vpParts.length; vp++) {
        var vpKv = vpParts[vp].split("=");
        if (vpKv.length < 2) continue;
        var vpKey = (vpKv[0] || "").trim();
        var vpVal = (vpKv[1] || "").trim();
        if (vpKey === "user-scalable" && (vpVal === "no" || vpVal === "0")) zoomDisabled = true;
        if (vpKey === "maximum-scale") {
          var vpMs = parseFloat(vpVal);
          if (!isNaN(vpMs) && vpMs < 2) zoomDisabled = true;
        }
      }
    }
  } catch (e) {}
  var phonesNotTappable = 0;
  try {
    var telDigitsList = [];
    var telDigitsMap = {};
    document.querySelectorAll("a[href]").forEach(function(a) {
      var hrefTel = (a.getAttribute("href") || "").toLowerCase();
      if (hrefTel.indexOf("tel:") === -1) return;
      var telDigits = hrefTel.replace(/\D/g, "");
      if (telDigits && !telDigitsMap[telDigits]) {
        telDigitsMap[telDigits] = true;
        telDigitsList.push(telDigits);
      }
    });
    function isTappableDigits(digitsOnly) {
      if (telDigitsMap[digitsOnly]) return true;
      for (var td = 0; td < telDigitsList.length; td++) {
        var tdDigits = telDigitsList[td];
        if (tdDigits.length >= 10 && digitsOnly.length >= 10) {
          if (tdDigits.slice(-digitsOnly.length) === digitsOnly) return true;
          if (digitsOnly.slice(-tdDigits.length) === tdDigits) return true;
        }
      }
      return false;
    }
    var phoneText = pageText || "";
    if (phoneText) {
      var phoneRe = /\+?\(?\d(?:[\d \t\-().]*\d)?/g;
      var phoneMatch = null;
      while ((phoneMatch = phoneRe.exec(phoneText)) !== null) {
        var rawPhone = (phoneMatch[0] || "").trim();
        if (!rawPhone) continue;
        var digitsOnly = rawPhone.replace(/\D/g, "");
        if (digitsOnly.length > 13) {
          var pieces = rawPhone.split(/\s+/);
          if (pieces.length > 1) {
            for (var pi = 0; pi < pieces.length; pi++) {
              var pieceDigits = (pieces[pi] || "").replace(/\D/g, "");
              if (pieceDigits.length < 10 || pieceDigits.length > 13) continue;
              if (!isTappableDigits(pieceDigits)) phonesNotTappable++;
            }
          }
          continue;
        }
        if (digitsOnly.length < 10) continue;
        if (!isTappableDigits(digitsOnly)) phonesNotTappable++;
      }
    }
  } catch (e) {}
  var lowContrastTexts = 0;
  try {
    function parseColorValue(str) {
      if (!str) return null;
      var s = String(str).trim().toLowerCase();
      if (!s || s === "transparent") return null;
      if (s.charAt(0) === "#") {
        var hex = s.slice(1);
        if (hex.length === 3) {
          hex = hex.charAt(0) + hex.charAt(0) + hex.charAt(1) + hex.charAt(1) + hex.charAt(2) + hex.charAt(2);
        }
        if (hex.length === 6 || hex.length === 8) {
          var hr = parseInt(hex.slice(0, 2), 16);
          var hg = parseInt(hex.slice(2, 4), 16);
          var hb = parseInt(hex.slice(4, 6), 16);
          var ha = hex.length === 8 ? parseInt(hex.slice(6, 8), 16) / 255 : 1;
          if (!isNaN(hr) && !isNaN(hg) && !isNaN(hb)) return {r: hr, g: hg, b: hb, a: ha};
        }
        return null;
      }
      var nums = s.match(/[\d.]+/g);
      if (!nums || nums.length < 3) return null;
      var cr = parseFloat(nums[0]);
      var cg = parseFloat(nums[1]);
      var cb = parseFloat(nums[2]);
      var ca = nums.length > 3 ? parseFloat(nums[3]) : 1;
      if (isNaN(cr) || isNaN(cg) || isNaN(cb)) return null;
      return {r: cr, g: cg, b: cb, a: ca};
    }
    function channelLum(v) {
      var c = v / 255;
      if (c <= 0.03928) return c / 12.92;
      return Math.pow((c + 0.055) / 1.055, 2.4);
    }
    function luminanceOf(col) {
      return 0.2126 * channelLum(col.r) + 0.7152 * channelLum(col.g) + 0.0722 * channelLum(col.b);
    }
    var evaluatedContrast = 0;
    var allContrastEls = document.querySelectorAll("body *");
    for (var ci = 0; ci < allContrastEls.length; ci++) {
      if (evaluatedContrast >= 200) break;
      var cel = allContrastEls[ci];
      if (!isVisible(cel)) continue;
      var ctag = (cel.tagName || "").toLowerCase();
      if (ctag === "script" || ctag === "style" || ctag === "noscript" || ctag === "svg" || ctag === "path" || ctag === "circle" || ctag === "rect" || ctag === "head" || ctag === "title") continue;
      var hasDirectText = false;
      try {
        for (var cn = 0; cn < cel.childNodes.length; cn++) {
          var cnode = cel.childNodes[cn];
          if (cnode && cnode.nodeType === 3 && (cnode.textContent || "").trim()) { hasDirectText = true; break; }
        }
      } catch (e) {}
      if (!hasDirectText) continue;
      evaluatedContrast++;
      var cstyle = null;
      try { cstyle = window.getComputedStyle(cel); } catch (e) {}
      if (!cstyle) continue;
      var cfg = parseColorValue(cstyle.color);
      if (!cfg) continue;
      if (cfg.a === 0) continue;
      var cbg = null;
      var cnodeEl = cel;
      while (cnodeEl && cnodeEl !== document) {
        try {
          var ccs = window.getComputedStyle(cnodeEl);
          var cbgCol = ccs ? parseColorValue(ccs.backgroundColor) : null;
          if (cbgCol && cbgCol.a > 0) { cbg = cbgCol; break; }
        } catch (e) {}
        cnodeEl = cnodeEl.parentElement;
      }
      if (!cbg) cbg = {r: 255, g: 255, b: 255, a: 1};
      var cfgEff = cfg;
      if (cfg.a < 1) {
        cfgEff = {
          r: cfg.r * cfg.a + cbg.r * (1 - cfg.a),
          g: cfg.g * cfg.a + cbg.g * (1 - cfg.a),
          b: cfg.b * cfg.a + cbg.b * (1 - cfg.a),
          a: 1
        };
      }
      var cl1 = luminanceOf(cfgEff);
      var cl2 = luminanceOf(cbg);
      var clighter = Math.max(cl1, cl2);
      var cdarker = Math.min(cl1, cl2);
      var cratio = (clighter + 0.05) / (cdarker + 0.05);
      if (cratio < 4.5) lowContrastTexts++;
    }
  } catch (e) {}
  var lcpSeconds = null;
  try {
    if (typeof window.__lcpMs === "number" && window.__lcpMs > 0) {
      lcpSeconds = Math.round((window.__lcpMs / 1000) * 100) / 100;
    } else if (typeof window.__lcpSeconds === "number" && window.__lcpSeconds > 0) {
      lcpSeconds = Math.round(window.__lcpSeconds * 100) / 100;
    } else {
      var lcpEntries = [];
      try { lcpEntries = performance.getEntriesByType("largest-contentful-paint") || []; } catch (e3) {}
      if (lcpEntries && lcpEntries.length) {
        var maxMs = 0;
        for (var m = 0; m < lcpEntries.length; m++) {
          if (lcpEntries[m].startTime > maxMs) maxMs = lcpEntries[m].startTime;
        }
        if (maxMs > 0) lcpSeconds = Math.round((maxMs / 1000) * 100) / 100;
      }
    }
  } catch (e) {}
  var domNodes = 0;
  try { domNodes = document.querySelectorAll("*").length; } catch (e) {}
  var pageTextOut = pageText;
  var pageTextCut = false;
  if (pageText.length > 12000) {
    pageTextCut = true;
    var cutText = pageText.slice(0, 12000);
    var lastSentenceIdx = -1;
    for (var cs = cutText.length - 1; cs >= 0; cs--) {
      var cch = cutText.charAt(cs);
      if (cch === "." || cch === "!" || cch === "?") { lastSentenceIdx = cs; break; }
    }
    if (lastSentenceIdx >= 0) {
      pageTextOut = cutText.slice(0, lastSentenceIdx + 1);
    } else {
      pageTextOut = cutText;
    }
  }
  return {
    consent_banner_found: consentBannerFound,
    unnamed_links: unnamedLinks,
    unnamed_buttons: unnamedButtons,
    inputs_without_label: inputsWithoutLabel,
    duplicate_ids: duplicateIds,
    page_text: pageTextOut,
    page_text_cut: pageTextCut,
    privacy_link: privacyLink,
    contact_signals: contactSignals,
    zoom_disabled: zoomDisabled,
    phones_not_tappable: phonesNotTappable,
    low_contrast_texts: lowContrastTexts,
    lcp_seconds: lcpSeconds,
    dom_nodes: domNodes
  };
}
"""

_INIT_JS = r"""
window.__layoutShift = 0;
try {
  var __observer = new PerformanceObserver(function(list) {
    var entries = list.getEntries();
    for (var i = 0; i < entries.length; i++) {
      if (!entries[i].hadRecentInput) {
        window.__layoutShift += entries[i].value;
      }
    }
  });
  __observer.observe({type: "layout-shift", buffered: true});
  window.__layoutShiftObserver = __observer;
} catch (e) {}
window.__lcpMs = 0;
window.__lcpSeconds = null;
try {
  var __lcpObserver = new PerformanceObserver(function(list) {
    var entries = list.getEntries();
    for (var i = 0; i < entries.length; i++) {
      if (entries[i].startTime > window.__lcpMs) {
        window.__lcpMs = entries[i].startTime;
      }
    }
    if (window.__lcpMs > 0) window.__lcpSeconds = window.__lcpMs / 1000;
  });
  __lcpObserver.observe({type: "largest-contentful-paint", buffered: true});
  window.__lcpObserver = __lcpObserver;
} catch (e) {}
"""


def _empty_result(message):
    try:
        return {
            "requests_total": 0,
            "transfer_kb": 0,
            "third_party_hosts": 0,
            "trackers_before_consent": [],
            "consent_banner_found": False,
            "console_errors": [],
            "failed_requests": [],
            "mixed_content": 0,
            "layout_shift": 0.0,
            "unnamed_links": 0,
            "unnamed_buttons": 0,
            "inputs_without_label": 0,
            "duplicate_ids": 0,
            "page_text": "",
            "page_text_cut": False,
            "privacy_link": "",
            "contact_signals": [],
            "zoom_disabled": False,
            "phones_not_tappable": 0,
            "low_contrast_texts": 0,
            "mobile_lcp_seconds": None,
            "mobile_load_seconds": None,
            "mobile_timed_out": False,
            "load_seconds": 0.0,
            "lcp_seconds": None,
            "dom_nodes": 0,
            "error": str(message)[:200] if message else "Page could not be opened",
        }
    except Exception:
        return {
            "requests_total": 0,
            "transfer_kb": 0,
            "third_party_hosts": 0,
            "trackers_before_consent": [],
            "consent_banner_found": False,
            "console_errors": [],
            "failed_requests": [],
            "mixed_content": 0,
            "layout_shift": 0.0,
            "unnamed_links": 0,
            "unnamed_buttons": 0,
            "inputs_without_label": 0,
            "duplicate_ids": 0,
            "page_text": "",
            "page_text_cut": False,
            "privacy_link": "",
            "contact_signals": [],
            "zoom_disabled": False,
            "phones_not_tappable": 0,
            "low_contrast_texts": 0,
            "mobile_lcp_seconds": None,
            "mobile_load_seconds": None,
            "mobile_timed_out": False,
            "load_seconds": 0.0,
            "lcp_seconds": None,
            "dom_nodes": 0,
            "error": "Page could not be opened",
        }


def _normalize_url(url):
    try:
        text = str(url).strip() if url is not None else ""
        if not text:
            return ""
        lower = text.lower()
        if lower.startswith("http://") or lower.startswith("https://"):
            return text
        return "https://" + text
    except Exception:
        return ""


def _tracker_name(host, url_lower):
    try:
        h = (host or "").lower()
        if not h:
            return None
        try:
            parsed_url = urlparse(url_lower or "")
            path = (parsed_url.path or "").lower()
            if not path and url_lower and str(url_lower).startswith("/"):
                path = str(url_lower).lower()
        except Exception:
            path = ""
        for name, hosts, substrings in _TRACKERS:
            for suffix in hosts:
                s = str(suffix).lower()
                if not s:
                    continue
                if h == s or h.endswith("." + s):
                    return name
        if path:
            def _registrable(x):
                try:
                    parts = [p for p in str(x).lower().split(".") if p]
                    if len(parts) >= 2:
                        return parts[-2] + "." + parts[-1]
                    return str(x).lower()
                except Exception:
                    return ""
            for name, hosts, substrings in _TRACKERS:
                belongs = False
                for suffix in hosts:
                    s = str(suffix).lower()
                    if not s:
                        continue
                    if h == s or h.endswith("." + s):
                        belongs = True
                        break
                    if "." in h and s.endswith("." + h):
                        belongs = True
                        break
                    hr = _registrable(h)
                    sr = _registrable(s)
                    if hr and sr and hr == sr:
                        belongs = True
                        break
                if not belongs:
                    continue
                for frag_raw in substrings:
                    try:
                        frag = str(frag_raw).lower()
                    except Exception:
                        continue
                    if not frag:
                        continue
                    if frag in path:
                        return name
                    if "/" in frag:
                        path_part = frag[frag.find("/"):]
                        if path_part and path_part in path:
                            return name
        if h == "facebook.com" or h.endswith(".facebook.com"):
            try:
                path2 = urlparse(url_lower or "").path or ""
            except Exception:
                path2 = ""
            if str(path2).lower().startswith("/tr"):
                return "Meta Pixel"
        return None
    except Exception:
        return None


async def _collect_desktop(normalized_url):
    try:
        parsed = urlparse(normalized_url)
        page_host = (parsed.hostname or "").lower()
        if not page_host:
            return _empty_result("Invalid URL")
        requests_total = 0
        transfer_bytes = 0
        third_hosts = set()
        trackers = []
        tracker_seen = set()
        console_errors = []
        failed_requests = []
        request_schemes = []

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(
                headless=True,
                args=["--ignore-certificate-errors", "--disable-dev-shm-usage", "--no-sandbox"],
            )
            try:
                context = await browser.new_context(
                    viewport={"width": 1366, "height": 768},
                    ignore_https_errors=True,
                    locale="en-US",
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
                )
                await guard_async_context(context)
                page = await context.new_page()

                def _on_request(req):
                    nonlocal requests_total
                    try:
                        requests_total += 1
                        u = req.url or ""
                        p = urlparse(u)
                        host = (p.hostname or "").lower()
                        scheme = (p.scheme or "").lower()
                        request_schemes.append(scheme)
                        if host and host != page_host:
                            third_hosts.add(host)
                        if host:
                            tname = _tracker_name(host, u.lower())
                            if tname:
                                if tname not in tracker_seen:
                                    tracker_seen.add(tname)
                                    trackers.append({"name": tname, "host": host})
                    except Exception:
                        pass

                def _on_response(resp):
                    nonlocal transfer_bytes
                    try:
                        headers = {}
                        try:
                            headers = resp.headers or {}
                        except Exception:
                            headers = {}
                        length = None
                        for key, value in headers.items():
                            if str(key).lower() == "content-length":
                                length = value
                                break
                        if length is not None:
                            try:
                                transfer_bytes += int(str(length).strip())
                            except Exception:
                                pass
                        try:
                            status = int(resp.status)
                        except Exception:
                            status = 0
                        if status >= 400:
                            u2 = resp.url or ""
                            host2 = (urlparse(u2).hostname or "").lower()
                            if host2 == page_host and len(failed_requests) < 5:
                                failed_requests.append(u2)
                    except Exception:
                        pass

                def _on_console(msg):
                    try:
                        if getattr(msg, "type", "") == "error":
                            if len(console_errors) < 5:
                                text = getattr(msg, "text", "") or ""
                                console_errors.append(str(text)[:200])
                    except Exception:
                        pass

                def _on_pageerror(err):
                    try:
                        if len(console_errors) < 5:
                            console_errors.append(str(err)[:200])
                    except Exception:
                        pass

                try:
                    page.on("request", _on_request)
                except Exception:
                    pass
                try:
                    page.on("response", _on_response)
                except Exception:
                    pass
                try:
                    page.on("console", _on_console)
                except Exception:
                    pass
                try:
                    page.on("pageerror", _on_pageerror)
                except Exception:
                    pass
                try:
                    await asyncio.wait_for(page.add_init_script(_INIT_JS), timeout=10)
                except Exception:
                    pass

                load_seconds = 0.0
                try:
                    _nav_start = time.perf_counter()
                    await page.goto(normalized_url, timeout=25000, wait_until="load")
                    load_seconds = round(time.perf_counter() - _nav_start, 2)
                except Exception as exc:
                    return _empty_result(str(exc)[:200] or "Page could not be opened")

                try:
                    await page.wait_for_timeout(3000)
                except Exception:
                    pass

                layout_shift = 0.0
                try:
                    value = await asyncio.wait_for(page.evaluate("() => window.__layoutShift || 0"), timeout=10)
                    layout_shift = round(float(value), 3)
                except Exception:
                    layout_shift = 0.0

                data = {}
                try:
                    result = await asyncio.wait_for(page.evaluate(_METRICS_JS), timeout=10)
                    if isinstance(result, dict):
                        data = result
                except Exception:
                    data = {}

                lcp_seconds = None
                try:
                    _lcp_raw = data.get("lcp_seconds")
                    if _lcp_raw is not None and not isinstance(_lcp_raw, bool):
                        lcp_seconds = round(float(_lcp_raw), 2)
                except Exception:
                    lcp_seconds = None
                dom_nodes = 0
                try:
                    dom_nodes = int(data.get("dom_nodes") or 0)
                except Exception:
                    dom_nodes = 0

                if lcp_seconds is None or not dom_nodes:
                    try:
                        _extra = await asyncio.wait_for(
                            page.evaluate(
                                "() => { var lcp = null; try { if (typeof window.__lcpMs === 'number' && window.__lcpMs > 0) { lcp = Math.round((window.__lcpMs / 1000) * 100) / 100; } else { var entries = []; try { entries = performance.getEntriesByType('largest-contentful-paint') || []; } catch (e) {} if (entries && entries.length) { var maxMs = 0; for (var i = 0; i < entries.length; i++) { if (entries[i].startTime > maxMs) maxMs = entries[i].startTime; } if (maxMs > 0) lcp = Math.round((maxMs / 1000) * 100) / 100; } } } catch (e) {} var dom = 0; try { dom = document.querySelectorAll('*').length; } catch (e) {} return {lcp_seconds: lcp, dom_nodes: dom}; }"
                            ),
                            timeout=10,
                        )
                        if isinstance(_extra, dict):
                            if lcp_seconds is None and _extra.get("lcp_seconds") is not None:
                                try:
                                    lcp_seconds = round(float(_extra.get("lcp_seconds")), 2)
                                except Exception:
                                    pass
                            if not dom_nodes and _extra.get("dom_nodes"):
                                try:
                                    dom_nodes = int(_extra.get("dom_nodes"))
                                except Exception:
                                    pass
                    except Exception:
                        pass

                final_scheme = ""
                try:
                    final_scheme = (urlparse(page.url or "").scheme or "").lower()
                except Exception:
                    final_scheme = ""
                if not final_scheme:
                    final_scheme = (parsed.scheme or "").lower()
                mixed_content = 0
                if final_scheme == "https":
                    mixed_content = 0
                    for scheme in request_schemes:
                        if scheme == "http":
                            mixed_content += 1

                try:
                    consent_value = bool(data.get("consent_banner_found"))
                except Exception:
                    consent_value = False
                try:
                    _raw_page_text = str(data.get("page_text") or "")
                    page_text_cut = bool(data.get("page_text_cut"))
                    if len(_raw_page_text) > 12000:
                        page_text_cut = True
                        _cut_text = _raw_page_text[:12000]
                        _last_sentence_end = -1
                        for _idx in range(len(_cut_text) - 1, -1, -1):
                            if _cut_text[_idx] in ".!?":
                                _last_sentence_end = _idx
                                break
                        if _last_sentence_end >= 0:
                            page_text = _cut_text[:_last_sentence_end + 1]
                        else:
                            page_text = _cut_text
                    else:
                        page_text = _raw_page_text
                except Exception:
                    page_text = ""
                    page_text_cut = False
                try:
                    privacy_link = str(data.get("privacy_link") or "")
                except Exception:
                    privacy_link = ""
                contact_signals = []
                try:
                    raw_signals = data.get("contact_signals")
                    if isinstance(raw_signals, list):
                        for item in raw_signals:
                            text = str(item or "").strip()
                            if text and text not in contact_signals:
                                contact_signals.append(text)
                except Exception:
                    contact_signals = []
                try:
                    zoom_value = bool(data.get("zoom_disabled"))
                except Exception:
                    zoom_value = False

                def _as_int(key):
                    try:
                        return int(data.get(key) or 0)
                    except Exception:
                        return 0

                return {
                    "requests_total": int(requests_total),
                    "transfer_kb": int(transfer_bytes // 1024),
                    "third_party_hosts": int(len(third_hosts)),
                    "trackers_before_consent": list(trackers),
                    "consent_banner_found": consent_value,
                    "console_errors": list(console_errors[:5]),
                    "failed_requests": list(failed_requests[:5]),
                    "mixed_content": int(mixed_content),
                    "layout_shift": float(round(float(layout_shift), 3)),
                    "unnamed_links": _as_int("unnamed_links"),
                    "unnamed_buttons": _as_int("unnamed_buttons"),
                    "inputs_without_label": _as_int("inputs_without_label"),
                    "duplicate_ids": _as_int("duplicate_ids"),
                    "page_text": page_text,
                    "page_text_cut": bool(page_text_cut),
                    "privacy_link": privacy_link,
                    "contact_signals": contact_signals,
                    "zoom_disabled": zoom_value,
                    "phones_not_tappable": _as_int("phones_not_tappable"),
                    "low_contrast_texts": _as_int("low_contrast_texts"),
                    "mobile_lcp_seconds": None,
                    "mobile_load_seconds": None,
                    "mobile_timed_out": False,
                    "load_seconds": float(round(float(load_seconds), 2)),
                    "lcp_seconds": lcp_seconds,
                    "dom_nodes": int(dom_nodes),
                    "error": None,
                }
            finally:
                try:
                    await browser.close()
                except Exception:
                    pass
    except Exception as exc:
        return _empty_result(str(exc)[:200] or "Page could not be opened")


async def _collect_mobile(normalized_url):
    try:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(
                headless=True,
                args=["--ignore-certificate-errors", "--disable-dev-shm-usage", "--no-sandbox"],
            )
            try:
                context = await browser.new_context(
                    viewport={"width": 390, "height": 844},
                    is_mobile=True,
                    has_touch=True,
                    ignore_https_errors=True,
                    locale="en-US",
                    user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
                )
                await guard_async_context(context)
                page = await context.new_page()
                try:
                    await asyncio.wait_for(page.add_init_script(_INIT_JS), timeout=10)
                except Exception:
                    pass
                cdp_session = None
                try:
                    cdp_session = await context.new_cdp_session(page)
                except Exception:
                    cdp_session = None
                if cdp_session is not None:
                    try:
                        await cdp_session.send("Network.enable")
                    except Exception:
                        pass
                    try:
                        await cdp_session.send(
                            "Network.emulateNetworkConditions",
                            {
                                "offline": False,
                                "latency": 150,
                                "downloadThroughput": int(1.6 * 1024 * 1024 / 8),
                                "uploadThroughput": int(750 * 1024 / 8),
                            },
                        )
                    except Exception:
                        pass
                    try:
                        await cdp_session.send("Emulation.setCPUThrottlingRate", {"rate": 4})
                    except Exception:
                        pass
                mobile_load_seconds = None
                mobile_timed_out = False
                try:
                    _mobile_start = time.perf_counter()
                    await page.goto(normalized_url, timeout=15000, wait_until="load")
                    mobile_load_seconds = round(time.perf_counter() - _mobile_start, 2)
                except Exception as _mobile_exc:
                    try:
                        _mobile_elapsed = time.perf_counter() - _mobile_start
                    except Exception:
                        _mobile_elapsed = 0.0
                    _mobile_exc_text = (type(_mobile_exc).__name__ + " " + str(_mobile_exc)).lower()
                    if "timeout" in _mobile_exc_text or "timed out" in _mobile_exc_text or _mobile_elapsed >= 14:
                        mobile_timed_out = True
                    else:
                        return {"mobile_lcp_seconds": None, "mobile_load_seconds": None, "mobile_timed_out": False}
                try:
                    await page.wait_for_timeout(2000)
                except Exception:
                    pass
                mobile_lcp_seconds = None
                try:
                    _mobile_data = await asyncio.wait_for(page.evaluate(_METRICS_JS), timeout=10)
                    if isinstance(_mobile_data, dict):
                        _mobile_raw = _mobile_data.get("lcp_seconds")
                        if _mobile_raw is not None and not isinstance(_mobile_raw, bool):
                            mobile_lcp_seconds = round(float(_mobile_raw), 2)
                except Exception:
                    mobile_lcp_seconds = None
                if mobile_lcp_seconds is None:
                    try:
                        _extra_mobile = await asyncio.wait_for(
                            page.evaluate(
                                "() => { var lcp = null; try { if (typeof window.__lcpMs === 'number' && window.__lcpMs > 0) { lcp = Math.round((window.__lcpMs / 1000) * 100) / 100; } else { var entries = []; try { entries = performance.getEntriesByType('largest-contentful-paint') || []; } catch (e) {} if (entries && entries.length) { var maxMs = 0; for (var i = 0; i < entries.length; i++) { if (entries[i].startTime > maxMs) maxMs = entries[i].startTime; } if (maxMs > 0) lcp = Math.round((maxMs / 1000) * 100) / 100; } } } catch (e) {} return lcp; }"
                            ),
                            timeout=10,
                        )
                        if _extra_mobile is not None and not isinstance(_extra_mobile, bool):
                            mobile_lcp_seconds = round(float(_extra_mobile), 2)
                    except Exception:
                        pass
                return {"mobile_lcp_seconds": mobile_lcp_seconds, "mobile_load_seconds": mobile_load_seconds, "mobile_timed_out": bool(mobile_timed_out)}
            finally:
                try:
                    await browser.close()
                except Exception:
                    pass
    except Exception:
        return {"mobile_lcp_seconds": None, "mobile_load_seconds": None, "mobile_timed_out": False}


async def _collect(normalized_url):
    desktop_task = asyncio.create_task(_collect_desktop(normalized_url))
    mobile_task = asyncio.create_task(_collect_mobile(normalized_url))
    try:
        done, pending = await asyncio.wait(
            {desktop_task, mobile_task},
            timeout=45,
            return_when=asyncio.ALL_COMPLETED,
        )
    except Exception:
        done = set()
        pending = {desktop_task, mobile_task}
    if pending:
        for _task in list(pending):
            try:
                _task.cancel()
            except Exception:
                pass
        try:
            await asyncio.wait(set(pending), timeout=2)
        except Exception:
            pass
    desktop_result = None
    mobile_result = None
    try:
        if desktop_task.done() and not desktop_task.cancelled():
            desktop_result = desktop_task.result()
    except Exception as exc:
        desktop_result = _empty_result(str(exc)[:200] or "Page could not be opened")
    try:
        if mobile_task.done() and not mobile_task.cancelled():
            mobile_result = mobile_task.result()
    except Exception:
        mobile_result = None
    if not isinstance(desktop_result, dict):
        if isinstance(desktop_result, Exception):
            desktop_result = _empty_result(str(desktop_result)[:200] or "Page could not be opened")
        else:
            desktop_result = _empty_result("browser check timed out")
    mobile_lcp_value = None
    mobile_load_value = None
    mobile_timed_out_value = False
    if isinstance(mobile_result, dict):
        mobile_lcp_value = mobile_result.get("mobile_lcp_seconds")
        mobile_load_value = mobile_result.get("mobile_load_seconds")
        mobile_timed_out_value = mobile_result.get("mobile_timed_out", False)
    desktop_result["mobile_lcp_seconds"] = mobile_lcp_value
    desktop_result["mobile_load_seconds"] = mobile_load_value
    desktop_result["mobile_timed_out"] = bool(mobile_timed_out_value)
    if "zoom_disabled" not in desktop_result:
        desktop_result["zoom_disabled"] = False
    if "phones_not_tappable" not in desktop_result:
        desktop_result["phones_not_tappable"] = 0
    if "low_contrast_texts" not in desktop_result:
        desktop_result["low_contrast_texts"] = 0
    if "page_text_cut" not in desktop_result:
        desktop_result["page_text_cut"] = False
    if "contact_signals" not in desktop_result or not isinstance(desktop_result.get("contact_signals"), list):
        desktop_result["contact_signals"] = []
    if "privacy_link" not in desktop_result:
        desktop_result["privacy_link"] = ""
    return desktop_result


def run_browser_checks(url):
    try:
        normalized = _normalize_url(url)
        if not normalized:
            return _empty_result("Invalid URL")
        try:
            result = asyncio.run(_collect(normalized))
            if isinstance(result, dict):
                return result
            return _empty_result("Page could not be opened")
        except RuntimeError:
            holder = {}

            def _target():
                try:
                    holder["result"] = asyncio.run(_collect(normalized))
                except Exception as exc:
                    holder["error"] = exc

            worker = threading.Thread(target=_target, daemon=True)
            worker.start()
            worker.join(timeout=45)
            if worker.is_alive():
                return _empty_result("browser check timed out")
            if "result" in holder and isinstance(holder["result"], dict):
                return holder["result"]
            if "error" in holder:
                return _empty_result(str(holder["error"])[:200] or "Page could not be opened")
            return _empty_result("Page could not be opened")
    except Exception as exc:
        return _empty_result(str(exc)[:200] or "Page could not be opened")
