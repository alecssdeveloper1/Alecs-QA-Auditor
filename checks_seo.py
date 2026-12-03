import json
import re
import warnings
from html.parser import HTMLParser
from urllib.parse import urlparse

import requests
from netguard import BlockedAddress, safe_get, safe_head

warnings.filterwarnings("ignore")
try:
    requests.packages.urllib3.disable_warnings()
except Exception:
    warnings.filterwarnings("ignore")

__all__ = ["run_seo_checks"]

_SOCIAL_DOMAINS = (
    "facebook.com",
    "instagram.com",
    "x.com",
    "twitter.com",
    "tiktok.com",
    "youtube.com",
    "linkedin.com",
)


def _empty_result(error):
    try:
        return {
            "title": {"text": "", "length": 0},
            "meta_description": {"present": False, "length": 0},
            "h1_count": 0,
            "lang_attr": "",
            "canonical": False,
            "open_graph": False,
            "structured_data": {"blocks": 0, "invalid_blocks": 0, "types": []},
            "robots_txt": {
                "present": False,
                "blocks_all": False,
                "has_sitemap_line": False,
            },
            "sitemap": {"present": False, "url_count": 0},
            "favicon": False,
            "social_links": {"total": 0, "to_home_page": []},
            "error": error,
        }
    except Exception:
        return {
            "title": {"text": "", "length": 0},
            "meta_description": {"present": False, "length": 0},
            "h1_count": 0,
            "lang_attr": "",
            "canonical": False,
            "open_graph": False,
            "structured_data": {"blocks": 0, "invalid_blocks": 0, "types": []},
            "robots_txt": {
                "present": False,
                "blocks_all": False,
                "has_sitemap_line": False,
            },
            "sitemap": {"present": False, "url_count": 0},
            "favicon": False,
            "social_links": {"total": 0, "to_home_page": []},
            "error": "Could not fetch page",
        }


class _SEOParser(HTMLParser):
    def __init__(self):
        try:
            super().__init__(convert_charrefs=True)
        except Exception:
            pass
        self.title_parts = []
        self.meta_description_present = False
        self.meta_description_length = 0
        self.h1_count = 0
        self.lang_attr = ""
        self.canonical = False
        self.open_graph = False
        self.jsonld_blocks = []
        self.favicon_declared = False
        self.social_total = 0
        self.social_home = []
        self._in_title = False
        self._meta_description_seen = False
        self._lang_seen = False
        self._in_jsonld = False
        self._jsonld_parts = []

    def finalize(self):
        try:
            if self._in_jsonld:
                self.jsonld_blocks.append("".join(self._jsonld_parts))
                self._in_jsonld = False
                self._jsonld_parts = []
        except Exception:
            pass

    def _check_social(self, href):
        try:
            if not isinstance(href, str):
                return
            value = href.strip()
            if not value:
                return
            if value.startswith("//"):
                parsed = urlparse("https:" + value)
            elif "://" not in value and value.lower().startswith("www."):
                parsed = urlparse("https://" + value)
            else:
                parsed = urlparse(value)
            host = (parsed.hostname or "").lower()
            if not host:
                return
            matched = False
            for domain in _SOCIAL_DOMAINS:
                if host == domain or host.endswith("." + domain):
                    matched = True
                    break
            if not matched:
                return
            self.social_total += 1
            path = parsed.path or ""
            if path == "" or path == "/":
                self.social_home.append(value)
        except Exception:
            return

    def handle_starttag(self, tag, attrs):
        try:
            tag_name = tag.lower() if isinstance(tag, str) else ""
            attr_dict = {}
            try:
                for key, value in attrs:
                    attr_dict[key.lower()] = value if value is not None else ""
            except Exception:
                attr_dict = {}
            if tag_name == "html" and not self._lang_seen:
                self._lang_seen = True
                lang_value = attr_dict.get("lang", "")
                self.lang_attr = lang_value if isinstance(lang_value, str) else ""
            elif tag_name == "title":
                self._in_title = True
            elif tag_name == "h1":
                self.h1_count += 1
            elif tag_name == "meta":
                name_value = attr_dict.get("name", "")
                prop_value = attr_dict.get("property", "")
                name_text = name_value.strip().lower() if isinstance(name_value, str) else ""
                prop_text = prop_value.strip().lower() if isinstance(prop_value, str) else ""
                if prop_text.startswith("og:"):
                    self.open_graph = True
                if name_text == "description" and not self._meta_description_seen:
                    self._meta_description_seen = True
                    self.meta_description_present = True
                    content_value = attr_dict.get("content", "")
                    content_text = content_value if isinstance(content_value, str) else ""
                    self.meta_description_length = len(content_text.strip())
            elif tag_name == "link":
                rel_value = attr_dict.get("rel", "")
                rel_text = rel_value.lower() if isinstance(rel_value, str) else ""
                tokens = rel_text.split()
                if "canonical" in tokens:
                    self.canonical = True
                if "icon" in tokens:
                    self.favicon_declared = True
            elif tag_name == "script":
                type_value = attr_dict.get("type", "")
                type_text = type_value.strip().lower() if isinstance(type_value, str) else ""
                if type_text == "application/ld+json":
                    self._in_jsonld = True
                    self._jsonld_parts = []
            elif tag_name == "a":
                href_value = attr_dict.get("href", "")
                if isinstance(href_value, str) and href_value.strip():
                    self._check_social(href_value)
        except Exception:
            return

    def handle_endtag(self, tag):
        try:
            tag_name = tag.lower() if isinstance(tag, str) else ""
            if tag_name == "title":
                self._in_title = False
            elif tag_name == "script" and self._in_jsonld:
                self.jsonld_blocks.append("".join(self._jsonld_parts))
                self._in_jsonld = False
                self._jsonld_parts = []
        except Exception:
            return

    def handle_data(self, data):
        try:
            if not isinstance(data, str):
                return
            if self._in_title:
                self.title_parts.append(data)
            if self._in_jsonld:
                self._jsonld_parts.append(data)
        except Exception:
            return


def _response_text(response):
    try:
        text = getattr(response, "text", "")
        if isinstance(text, str):
            return text
        if isinstance(text, bytes):
            return text.decode("utf-8", "ignore")
        if text is None:
            return ""
        return str(text)
    except Exception:
        return ""


def _fetch_aux(url, headers):
    try:
        warnings.filterwarnings("ignore")
        response = safe_get(
            url,
            headers=headers,
            timeout=8,
            allow_redirects=True,
            verify=False,
        )
        if response is None:
            return None
        status = getattr(response, "status_code", None)
        if isinstance(status, int) and status != 200:
            return None
        return response
    except BlockedAddress:
        return None
    except Exception:
        return None


def _parse_robots(text):
    try:
        groups = []
        current = None
        has_sitemap_line = False
        for raw_line in (text or "").splitlines():
            line = raw_line.split("#", 1)[0].strip()
            if not line or ":" not in line:
                continue
            key, value = line.split(":", 1)
            key_low = key.strip().lower()
            val = value.strip()
            if key_low == "user-agent":
                if current is None or current["has_rules"]:
                    current = {
                        "agents": [],
                        "disallows": [],
                        "allows": [],
                        "has_rules": False,
                    }
                    groups.append(current)
                current["agents"].append(val.lower())
            elif key_low == "disallow":
                if current is None:
                    current = {
                        "agents": [],
                        "disallows": [],
                        "allows": [],
                        "has_rules": False,
                    }
                    groups.append(current)
                current["disallows"].append(val)
                current["has_rules"] = True
            elif key_low == "allow":
                if current is None:
                    current = {
                        "agents": [],
                        "disallows": [],
                        "allows": [],
                        "has_rules": False,
                    }
                    groups.append(current)
                current["allows"].append(val)
                current["has_rules"] = True
            elif key_low == "sitemap":
                has_sitemap_line = True
        blocks_all = False
        for group in groups:
            try:
                if (
                    "*" in group["agents"]
                    and "/" in group["disallows"]
                    and "/" not in group["allows"]
                ):
                    blocks_all = True
                    break
            except Exception:
                continue
        return blocks_all, has_sitemap_line
    except Exception:
        return False, False


def _parse_sitemap(text):
    try:
        if not isinstance(text, str) or not text.strip():
            return False, 0
        lower = text.lower()
        markers = (
            "<urlset",
            "<sitemapindex",
            "<sitemap",
            "<url>",
            "<url ",
            "<loc",
        )
        looks_like = False
        for marker in markers:
            if marker in lower:
                looks_like = True
                break
        if not looks_like:
            return False, 0
        count = len(re.findall(r"<loc(?:\s[^>]*)?>", text, flags=re.I))
        if count > 5000:
            count = 5000
        return True, count
    except Exception:
        return False, 0


def _collect_types(node, types, seen):
    try:
        if isinstance(node, dict):
            value = node.get("@type")
            candidates = []
            if isinstance(value, str):
                candidates = [value]
            elif isinstance(value, (list, tuple)):
                candidates = [item for item in value if isinstance(item, str)]
            for candidate in candidates:
                name = candidate.strip()
                if name and name not in seen:
                    seen.add(name)
                    if len(types) < 10:
                        types.append(name)
            for child in list(node.values()):
                _collect_types(child, types, seen)
        elif isinstance(node, (list, tuple)):
            for child in node:
                _collect_types(child, types, seen)
    except Exception:
        return


def run_seo_checks(url):
    try:
        if not isinstance(url, str) or not url.strip():
            return _empty_result("Invalid URL")
        raw_url = url.strip()
        if raw_url.startswith("//"):
            normalized_url = "https:" + raw_url
        elif "://" not in raw_url:
            normalized_url = "https://" + raw_url
        else:
            normalized_url = raw_url
        try:
            warnings.filterwarnings("ignore")
        except Exception:
            pass
        try:
            requests.packages.urllib3.disable_warnings()
        except Exception:
            warnings.filterwarnings("ignore")
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        try:
            response = safe_get(
                normalized_url,
                headers=headers,
                timeout=15,
                allow_redirects=True,
                verify=False,
            )
        except BlockedAddress:
            return _empty_result("blocked: private or local address")
        except Exception:
            return _empty_result("Could not fetch page")
        if response is None:
            return _empty_result("Could not fetch page")
        status = getattr(response, "status_code", None)
        if isinstance(status, int) and (status < 200 or status >= 300):
            return _empty_result("HTTP " + str(status))
        html_text = _response_text(response)
        final_url = getattr(response, "url", None)
        if not isinstance(final_url, str) or not final_url.strip():
            final_url = normalized_url
        parsed_final = urlparse(final_url)
        if not parsed_final.netloc:
            parsed_final = urlparse(normalized_url)
        scheme = parsed_final.scheme or "https"
        netloc = parsed_final.netloc or ""
        if netloc:
            base_url = scheme + "://" + netloc
        else:
            base_url = normalized_url.rstrip("/")
        parser = _SEOParser()
        try:
            parser.feed(html_text)
        except Exception:
            pass
        try:
            parser.close()
        except Exception:
            pass
        try:
            parser.finalize()
        except Exception:
            pass
        title_text = "".join(parser.title_parts).strip()
        blocks = len(parser.jsonld_blocks)
        invalid_blocks = 0
        types = []
        seen_types = set()
        for block in parser.jsonld_blocks:
            try:
                block_text = block.strip() if isinstance(block, str) else ""
                try:
                    data = json.loads(block_text)
                except Exception:
                    invalid_blocks += 1
                    continue
                _collect_types(data, types, seen_types)
            except Exception:
                invalid_blocks += 1
                continue
        if len(types) > 10:
            types = types[:10]
        robots_present = False
        robots_blocks_all = False
        robots_has_sitemap = False
        robots_response = _fetch_aux(base_url + "/robots.txt", headers)
        if robots_response is not None:
            robots_present = True
            robots_blocks_all, robots_has_sitemap = _parse_robots(
                _response_text(robots_response)
            )
        sitemap_present = False
        sitemap_url_count = 0
        sitemap_response = _fetch_aux(base_url + "/sitemap.xml", headers)
        if sitemap_response is not None:
            sitemap_present, sitemap_url_count = _parse_sitemap(
                _response_text(sitemap_response)
            )
        favicon = False
        if parser.favicon_declared:
            favicon = True
        else:
            favicon_response = _fetch_aux(base_url + "/favicon.ico", headers)
            if favicon_response is not None:
                favicon = True
        return {
            "title": {"text": title_text, "length": len(title_text)},
            "meta_description": {
                "present": bool(parser.meta_description_present),
                "length": int(parser.meta_description_length),
            },
            "h1_count": int(parser.h1_count),
            "lang_attr": parser.lang_attr if isinstance(parser.lang_attr, str) else "",
            "canonical": bool(parser.canonical),
            "open_graph": bool(parser.open_graph),
            "structured_data": {
                "blocks": int(blocks),
                "invalid_blocks": int(invalid_blocks),
                "types": list(types),
            },
            "robots_txt": {
                "present": bool(robots_present),
                "blocks_all": bool(robots_blocks_all),
                "has_sitemap_line": bool(robots_has_sitemap),
            },
            "sitemap": {
                "present": bool(sitemap_present),
                "url_count": int(sitemap_url_count),
            },
            "favicon": bool(favicon),
            "social_links": {
                "total": int(parser.social_total),
                "to_home_page": list(parser.social_home),
            },
            "error": None,
        }
    except BlockedAddress:
        return _empty_result("blocked: private or local address")
    except Exception:
        return _empty_result("Could not fetch page")
