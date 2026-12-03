import concurrent.futures
import html
import json
import re
import warnings
from urllib.parse import parse_qs, quote, urlparse

import requests

import netguard

try:
    from netguard import safe_get
except Exception:
    safe_get = getattr(netguard, "safe_get", None)

try:
    from netguard import safe_head
except Exception:
    safe_head = getattr(netguard, "safe_head", None)

warnings.filterwarnings("ignore")

try:
    warnings.simplefilter("ignore")
except Exception:
    pass

_ORIGINAL_SAFE_GET = safe_get
_ORIGINAL_SAFE_HEAD = safe_head

__all__ = ["check_wordpress"]

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)
_HEADERS = {
    "User-Agent": _USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
_LATEST_CORE_URL = "https://api.wordpress.org/core/version-check/1.7/"
_PLUGIN_URL_TEMPLATE = "https://api.wordpress.org/plugins/info/1.0/{slug}.json"
_VERSION_RE = re.compile(r"^\d+(?:\.\d+)*(?:-[0-9A-Za-z.-]+)?$")
_PLUGIN_RE = re.compile(r"/wp-content/plugins/([A-Za-z0-9._-]+)/[^\s\"'<>]*")
_META_RE = re.compile(r"<meta\b[^>]*>", re.IGNORECASE)
_GENERATOR_NAME_RE = re.compile(r"\bname\s*=\s*(\"generator\"|'generator'|generator\b)", re.IGNORECASE)
_CONTENT_RE = re.compile(r"\bcontent\s*=\s*\"([^\"]*)\"|\bcontent\s*=\s*'([^']*)'|\bcontent\s*=\s*([^\s>]+)", re.IGNORECASE)
_WP_VERSION_RE = re.compile(r"WordPress\s+(\d+(?:\.\d+)*)", re.IGNORECASE)
_NUMBER_VERSION_RE = re.compile(r"\d+(?:\.\d+)+")
_GENERATOR_FEED_RE = re.compile(r"<generator[^>]*>(.*?)</generator>", re.IGNORECASE | re.DOTALL)


def _short_error(exc):
    try:
        name = type(exc).__name__
        msg = str(exc).strip()
        if msg:
            text = name + ": " + msg
        else:
            text = name
        text = " ".join(text.split())
        if len(text) > 200:
            text = text[:200]
        return text or "error"
    except Exception:
        return "error"


def _resolve_safe_get():
    try:
        current_global = globals().get("safe_get")
        if current_global is not None and current_global is not _ORIGINAL_SAFE_GET:
            return current_global
        module_func = getattr(netguard, "safe_get", None)
        if module_func is not None and module_func is not _ORIGINAL_SAFE_GET:
            return module_func
        if module_func is not None:
            return module_func
        return current_global
    except Exception:
        return safe_get


def _call_safe_get(url, timeout):
    try:
        func = _resolve_safe_get()
        if func is None:
            raise RuntimeError("safe_get unavailable")
        return func(url, timeout=timeout, headers=dict(_HEADERS), verify=False, allow_redirects=True)
    except TypeError:
        try:
            func = _resolve_safe_get()
            return func(url, timeout=timeout, headers=dict(_HEADERS), verify=False)
        except Exception:
            raise
    except Exception:
        raise


def _response_text(resp):
    try:
        if resp is None:
            return ""
        text = getattr(resp, "text", None)
        if isinstance(text, str):
            return text
        if isinstance(text, (bytes, bytearray)):
            return bytes(text).decode("utf-8", "ignore")
        content = getattr(resp, "content", None)
        if isinstance(content, str):
            return content
        if isinstance(content, (bytes, bytearray)):
            return bytes(content).decode("utf-8", "ignore")
        if isinstance(text, str):
            return text
        return ""
    except Exception:
        return ""


def _status_code(resp):
    try:
        code = getattr(resp, "status_code", None)
        if type(code) is int:
            return code
        return None
    except Exception:
        return None


def _looks_like_version(value):
    try:
        if not isinstance(value, str):
            return False
        value = value.strip()
        return bool(_VERSION_RE.match(value))
    except Exception:
        return False


def _version_tuple(value):
    try:
        if not isinstance(value, str):
            return None
        value = value.strip()
        if not value:
            return None
        if value[:1] in ("v", "V") and len(value) > 1 and value[1].isdigit():
            value = value[1:]
        value = value.split("-")[0].split("+")[0]
        parts = value.split(".")
        if not parts:
            return None
        out = []
        for part in parts:
            m = re.match(r"\d+", part)
            if not m:
                return None
            out.append(int(m.group(0)))
        return tuple(out)
    except Exception:
        return None


def _is_before(site_version, latest_version):
    try:
        a = _version_tuple(site_version)
        b = _version_tuple(latest_version)
        if a is None or b is None:
            return False
        length = max(len(a), len(b))
        a = a + (0,) * (length - len(a))
        b = b + (0,) * (length - len(b))
        return a < b
    except Exception:
        return False


def _generator_tag_info(text):
    version = ""
    is_wp = False
    try:
        if not text:
            return version, is_wp
        for tag in _META_RE.findall(text):
            try:
                if not _GENERATOR_NAME_RE.search(tag):
                    continue
                content = ""
                m = _CONTENT_RE.search(tag)
                if m:
                    for group in m.groups():
                        if group:
                            content = group
                            break
                content = html.unescape(content or "")
                if "wordpress" not in content.lower():
                    continue
                is_wp = True
                m2 = _WP_VERSION_RE.search(content)
                if m2:
                    version = m2.group(1)
                    break
                m3 = _NUMBER_VERSION_RE.search(content)
                if m3:
                    version = m3.group(0)
                    break
            except Exception:
                continue
        return version, is_wp
    except Exception:
        return "", False


def _feed_generator_version(text):
    try:
        if not text:
            return ""
        m = _GENERATOR_FEED_RE.search(text)
        if not m:
            return ""
        inner = html.unescape(m.group(1).strip())
        if not inner:
            return ""
        m2 = _WP_VERSION_RE.search(inner)
        if m2:
            return m2.group(1)
        m3 = re.search(r"[?&]v=(\d+(?:\.\d+)*)", inner)
        if m3:
            return m3.group(1)
        m4 = _NUMBER_VERSION_RE.search(inner)
        if m4:
            return m4.group(0)
        m5 = re.search(r"(\d+)", inner)
        if m5:
            return m5.group(1)
        return ""
    except Exception:
        return ""


def _origin(url):
    try:
        parsed = urlparse(url)
        scheme = parsed.scheme or "https"
        netloc = parsed.netloc or ""
        if not netloc and parsed.path:
            netloc = parsed.path.split("/")[0]
        return scheme + "://" + netloc
    except Exception:
        return ""


def _fetch_latest_core():
    try:
        resp = requests.get(
            _LATEST_CORE_URL,
            timeout=8,
            headers=dict(_HEADERS),
            verify=False,
            allow_redirects=True,
        )
        code = _status_code(resp)
        if code is not None and code >= 400:
            return ""
        data = None
        try:
            data = resp.json()
        except Exception:
            try:
                data = json.loads(_response_text(resp))
            except Exception:
                return ""
        if not isinstance(data, dict):
            return ""
        offers = data.get("offers")
        if not isinstance(offers, list) or not offers:
            return ""
        first = offers[0]
        if not isinstance(first, dict):
            return ""
        version = first.get("version")
        if isinstance(version, str):
            return version.strip()
        if isinstance(version, (int, float)):
            return str(version)
        return ""
    except Exception:
        return ""


def _fetch_plugin_latest(slug):
    try:
        url = _PLUGIN_URL_TEMPLATE.format(slug=slug)
        resp = requests.get(
            url,
            timeout=6,
            headers=dict(_HEADERS),
            verify=False,
            allow_redirects=True,
        )
        code = _status_code(resp)
        if code is not None and code >= 400:
            return ""
        data = None
        try:
            data = resp.json()
        except Exception:
            try:
                data = json.loads(_response_text(resp))
            except Exception:
                return ""
        if not isinstance(data, dict):
            return ""
        version = data.get("version")
        if isinstance(version, str):
            return version.strip()
        if isinstance(version, (int, float)):
            return str(version)
        return ""
    except Exception:
        return ""


def _extract_plugins(text, core_version):
    order = []
    versions = {}
    try:
        if not text:
            return order, versions
        unescaped = html.unescape(text)
        candidates = [text]
        if unescaped != text:
            candidates.append(unescaped)
        seen_matches = set()
        for source in candidates:
            for match in _PLUGIN_RE.finditer(source):
                try:
                    full = match.group(0)
                    slug = match.group(1)
                    if not slug:
                        continue
                    if full in seen_matches:
                        continue
                    seen_matches.add(full)
                    if slug not in versions:
                        versions[slug] = ""
                        order.append(slug)
                    if versions.get(slug):
                        continue
                    query = ""
                    if "?" in full:
                        query = full.split("?", 1)[1].split("#", 1)[0]
                    if not query:
                        continue
                    params = parse_qs(query)
                    raw_values = params.get("ver") or []
                    for raw in raw_values:
                        value = (raw or "").strip()
                        if not value:
                            continue
                        if core_version and value == core_version:
                            continue
                        if not _looks_like_version(value):
                            continue
                        versions[slug] = value
                        break
                except Exception:
                    continue
            if candidates and len(candidates) > 1 and order:
                break
        return order, versions
    except Exception:
        return order, versions


def _parse_robots(text):
    crawl_delay = False
    duplicate = False
    try:
        groups = []
        current = None
        has_rule = False
        for raw_line in (text or "").splitlines():
            try:
                line = raw_line.split("#", 1)[0].strip()
                if not line or ":" not in line:
                    continue
                key, value = line.split(":", 1)
                key = key.strip().lower()
                value = value.strip()
                if key == "user-agent":
                    agent = value.strip().lower()
                    if current is None or has_rule:
                        current = {"agents": [agent]}
                        groups.append(current)
                        has_rule = False
                    else:
                        current["agents"].append(agent)
                elif key in ("allow", "disallow", "crawl-delay"):
                    if current is None:
                        current = {"agents": []}
                        groups.append(current)
                    has_rule = True
                    if key == "crawl-delay" and value:
                        if "*" in current.get("agents", []):
                            crawl_delay = True
                elif key == "sitemap":
                    continue
                else:
                    continue
            except Exception:
                continue
        count = 0
        for group in groups:
            try:
                if "*" in group.get("agents", []):
                    count += 1
            except Exception:
                continue
        duplicate = count > 1
        return bool(crawl_delay), bool(duplicate)
    except Exception:
        return False, False


def check_wordpress(url):
    result = {
        "is_wordpress": False,
        "core_version": "",
        "latest_core": "",
        "core_behind": False,
        "plugins": [],
        "plugins_seen": 0,
        "plugins_behind": 0,
        "robots_crawl_delay": False,
        "robots_duplicate_groups": False,
        "error": None,
    }
    try:
        if not isinstance(url, str) or not url.strip():
            result["error"] = "invalid url"
            return result

        target_url = url.strip()
        if "://" not in target_url:
            target_url = "https://" + target_url

        homepage_text = ""
        homepage_ok = False
        try:
            resp = _call_safe_get(target_url, timeout=10)
            code = _status_code(resp)
            if code is not None and code >= 400:
                result["error"] = "HTTP " + str(code)
            homepage_text = _response_text(resp)
            homepage_ok = True
        except Exception as exc:
            result["error"] = _short_error(exc)
            homepage_text = ""
            homepage_ok = False

        is_wp = False
        generator_version = ""
        try:
            generator_version, generator_wp = _generator_tag_info(homepage_text)
            lowered = homepage_text.lower() if homepage_text else ""
            is_wp = bool(generator_wp or "/wp-content/" in lowered or "/wp-includes/" in lowered)
        except Exception:
            is_wp = False
            generator_version = ""

        result["is_wordpress"] = bool(is_wp)

        if is_wp:
            core_version = generator_version or ""
            if not core_version:
                try:
                    feed_url = _origin(target_url) + "/feed/"
                    feed_resp = _call_safe_get(feed_url, timeout=8)
                    feed_code = _status_code(feed_resp)
                    if feed_code is None or feed_code < 400:
                        core_version = _feed_generator_version(_response_text(feed_resp))
                except Exception:
                    core_version = core_version or ""
            result["core_version"] = core_version or ""

            latest_core = ""
            try:
                latest_core = _fetch_latest_core()
            except Exception:
                latest_core = ""
            result["latest_core"] = latest_core or ""
            try:
                result["core_behind"] = bool(_is_before(result["core_version"], result["latest_core"]))
            except Exception:
                result["core_behind"] = False

            slugs = []
            shown = {}
            try:
                slugs, shown = _extract_plugins(homepage_text, result["core_version"])
            except Exception:
                slugs = []
                shown = {}
            slugs = slugs[:15]

            latest_by_slug = {}
            if slugs:
                try:
                    with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(slugs), 15)) as executor:
                        futures = {}
                        for slug in slugs:
                            try:
                                futures[executor.submit(_fetch_plugin_latest, slug)] = slug
                            except Exception:
                                latest_by_slug[slug] = ""
                        for future, slug in futures.items():
                            try:
                                latest_by_slug[slug] = future.result() or ""
                            except Exception:
                                latest_by_slug[slug] = ""
                except Exception:
                    for slug in slugs:
                        try:
                            latest_by_slug[slug] = _fetch_plugin_latest(slug)
                        except Exception:
                            latest_by_slug[slug] = ""

            plugins = []
            behind_count = 0
            for slug in slugs:
                try:
                    shown_version = shown.get(slug, "") or ""
                    latest_version = latest_by_slug.get(slug, "") or ""
                    behind = bool(_is_before(shown_version, latest_version))
                    if behind:
                        behind_count += 1
                    plugins.append(
                        {
                            "slug": slug,
                            "version": shown_version,
                            "latest": latest_version,
                            "behind": behind,
                        }
                    )
                except Exception:
                    continue
            result["plugins"] = plugins
            result["plugins_seen"] = int(len(plugins))
            result["plugins_behind"] = int(behind_count)
        else:
            result["core_version"] = ""
            result["latest_core"] = ""
            result["core_behind"] = False
            result["plugins"] = []
            result["plugins_seen"] = 0
            result["plugins_behind"] = 0

        try:
            robots_url = _origin(target_url) + "/robots.txt"
            robots_resp = _call_safe_get(robots_url, timeout=8)
            robots_code = _status_code(robots_resp)
            if robots_code is None or robots_code < 400:
                crawl_delay, duplicate = _parse_robots(_response_text(robots_resp))
                result["robots_crawl_delay"] = bool(crawl_delay)
                result["robots_duplicate_groups"] = bool(duplicate)
        except Exception:
            try:
                result["robots_crawl_delay"] = bool(result["robots_crawl_delay"])
                result["robots_duplicate_groups"] = bool(result["robots_duplicate_groups"])
            except Exception:
                pass

        return result
    except Exception as exc:
        try:
            if result.get("error") is None:
                result["error"] = _short_error(exc)
        except Exception:
            pass
        return result
