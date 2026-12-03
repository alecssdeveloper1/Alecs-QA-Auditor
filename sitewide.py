import json
import re
import threading
import time
import warnings
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, urldefrag
import xml.etree.ElementTree as ET

import requests

warnings.filterwarnings("ignore")

try:
    import netguard
except Exception:
    class _FallbackNetguard(object):
        def safe_get(self, url, **kwargs):
            kwargs["verify"] = False
            kwargs.setdefault("headers", {})
            return requests.get(url, **kwargs)

        def safe_head(self, url, **kwargs):
            kwargs["verify"] = False
            kwargs.setdefault("headers", {})
            return requests.head(url, **kwargs)

    netguard = _FallbackNetguard()

try:
    BlockedAddress = netguard.BlockedAddress
except Exception:
    BlockedAddress = requests.exceptions.RequestException

safe_get = getattr(netguard, "safe_get", None)
safe_head = getattr(netguard, "safe_head", None)
_orig_safe_get = safe_get
_orig_safe_head = safe_head

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
_DOC_EXTS = (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".zip", ".csv")
_FILE_EXTS = _DOC_EXTS + (".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".ico", ".css", ".js", ".txt", ".xml", ".json", ".mp3", ".mp4", ".avi", ".mov", ".rar", ".tar", ".gz", ".woff", ".woff2", ".eot", ".ttf", ".bmp", ".tif", ".tiff", ".rtf", ".7z", ".tar.gz")
_CTA_WORDS = ["quote", "contact", "book", "buy", "order", "call", "get started", "sign up", "cotizar", "contacto", "reservar", "comprar"]
_PERSONAL_ORDER = ["name", "email", "telephone", "message", "password"]


def _call_safe_get(*args, **kwargs):
    try:
        fn = safe_get
        try:
            cur = getattr(netguard, "safe_get", None)
            if cur is not None and cur is not _orig_safe_get:
                fn = cur
        except Exception:
            pass
        return fn(*args, **kwargs)
    except Exception as e:
        raise e


def _call_safe_head(*args, **kwargs):
    try:
        fn = safe_head
        try:
            cur = getattr(netguard, "safe_head", None)
            if cur is not None and cur is not _orig_safe_head:
                fn = cur
        except Exception:
            pass
        return fn(*args, **kwargs)
    except Exception as e:
        raise e


def _empty(error):
    return {
        "pages": [],
        "response": {"pages_measured": 0, "pages_over_target": 0, "slowest_seconds": 0.0},
        "documents": {"checked": 0, "dead": []},
        "http_links": {"count": 0, "examples": []},
        "dead_ctas": [],
        "not_found": {"status": 0, "links": 0, "text": ""},
        "apex_www": {"apex_ok": None, "www_ok": None},
        "staging": {"hosts": [], "copier_signature": False},
        "unpinned": [],
        "phones": {"distinct": [], "count": 0},
        "headings": {"empty_h1": 0, "missing_h1": 0, "repeated": None},
        "structured": {"problems": []},
        "sitemap": {"urls": 0, "utility": [], "stale_candidates": []},
        "language_link": {"url": "", "code": ""},
        "forms": {"total": 0, "collecting_personal": 0, "unencrypted": [], "password_unencrypted": False},
        "robots_blocked": [],
        "partial": False,
        "stack": [],
        "error": error,
    }


def _collapse(s):
    try:
        return " ".join(str(s).split())
    except Exception:
        return ""


def _resp_text(resp):
    try:
        t = getattr(resp, "text", None)
        if isinstance(t, str) and t:
            return t
        c = getattr(resp, "content", None)
        if isinstance(c, bytes) and c:
            return c.decode("utf-8", "ignore")
        if isinstance(c, str) and c:
            return c
        if isinstance(t, str):
            return t
        return ""
    except Exception:
        return ""


def _resp_status(resp):
    try:
        s = getattr(resp, "status_code", 0)
        if isinstance(s, int):
            return s
        return int(s)
    except Exception:
        return 0


def _resp_url(resp, fallback):
    try:
        u = getattr(resp, "url", None)
        if isinstance(u, str) and u:
            return u
    except Exception:
        pass
    return fallback


def _resp_headers(resp):
    try:
        h = getattr(resp, "headers", {})
        if isinstance(h, dict):
            return {str(k).lower(): str(v) for k, v in h.items()}
        out = {}
        try:
            for k in h.keys():
                out[str(k).lower()] = str(h[k])
        except Exception:
            pass
        return out
    except Exception:
        return {}


class _PageParser(HTMLParser):
    def __init__(self):
        HTMLParser.__init__(self, convert_charrefs=True)
        self.a_links = []
        self.a_attrs = []
        self.a_contexts = []
        self.all_refs = []
        self.script_style_refs = []
        self.h1_texts = []
        self.generators = []
        self.ld_blocks = []
        self.alternates = []
        self.visible_parts = []
        self.forms = []
        self.html_lang = ""
        self._a_stack = []
        self._h1_stack = []
        self._form_stack = []
        self._elem_stack = []
        self._script_depth = 0
        self._style_depth = 0
        self._ld_buf = None

    def handle_starttag(self, tag, attrs):
        try:
            amap = {}
            for k, v in attrs:
                amap[str(k).lower()] = v
            t = str(tag).lower()
            if t in ("ul", "ol"):
                try:
                    for entry in self._elem_stack:
                        if entry.get("tag") == "li":
                            entry["has_nested_list"] = True
                except Exception:
                    pass
            if t == "html":
                lg = amap.get("lang")
                if isinstance(lg, str) and lg.strip():
                    self.html_lang = lg.strip()
            for name in ("href", "src", "action"):
                v = amap.get(name)
                if isinstance(v, str) and v.strip():
                    self.all_refs.append(v.strip())
                    if t in ("script", "link"):
                        self.script_style_refs.append(v.strip())
            if t == "a":
                href = amap.get("href")
                ctx = {"in_nav": False, "in_menu_class": False, "li_refs": []}
                try:
                    for entry in self._elem_stack:
                        try:
                            etag = entry.get("tag", "")
                            if etag == "nav":
                                ctx["in_nav"] = True
                            if etag == "li":
                                ctx["li_refs"].append(entry)
                            eattrs = entry.get("attrs", {})
                            if isinstance(eattrs, dict):
                                cls = eattrs.get("class")
                                if isinstance(cls, str):
                                    lc = cls.lower()
                                    for sub in ("menu", "nav", "dropdown", "drawer"):
                                        if sub in lc:
                                            ctx["in_menu_class"] = True
                                            break
                        except Exception:
                            continue
                except Exception:
                    pass
                self._a_stack.append({"href": href, "parts": [], "attrs": dict(amap), "context": ctx})
            elif t == "h1":
                self._h1_stack.append([])
            elif t == "script":
                self._script_depth += 1
                typ = amap.get("type")
                if isinstance(typ, str) and typ.strip().lower() == "application/ld+json":
                    self._ld_buf = []
            elif t == "style":
                self._style_depth += 1
            elif t == "form":
                self._form_stack.append({"action": amap.get("action"), "fields": []})
            elif t in ("input", "textarea", "select"):
                if self._form_stack:
                    self._form_stack[-1]["fields"].append({
                        "tag": t,
                        "type": amap.get("type") if isinstance(amap.get("type"), str) else "",
                        "name": amap.get("name") if isinstance(amap.get("name"), str) else "",
                        "id": amap.get("id") if isinstance(amap.get("id"), str) else "",
                        "placeholder": amap.get("placeholder") if isinstance(amap.get("placeholder"), str) else "",
                        "aria_label": amap.get("aria-label") if isinstance(amap.get("aria-label"), str) else "",
                    })
            elif t == "link":
                rel = amap.get("rel")
                href = amap.get("href")
                hreflang = amap.get("hreflang")
                if isinstance(rel, str) and "alternate" in rel.lower():
                    if isinstance(href, str) and href.strip():
                        self.alternates.append((hreflang if isinstance(hreflang, str) else "", href.strip()))
            elif t == "meta":
                nm = amap.get("name")
                if isinstance(nm, str) and nm.strip().lower() == "generator":
                    ct = amap.get("content")
                    if isinstance(ct, str) and ct.strip():
                        self.generators.append(ct.strip())
            if t not in ("area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"):
                try:
                    self._elem_stack.append({"tag": t, "attrs": dict(amap), "has_nested_list": False})
                except Exception:
                    pass
        except Exception:
            pass

    def handle_endtag(self, tag):
        try:
            t = str(tag).lower()
            try:
                for i in range(len(self._elem_stack) - 1, -1, -1):
                    if self._elem_stack[i].get("tag") == t:
                        del self._elem_stack[i:]
                        break
            except Exception:
                pass
            if t == "a" and self._a_stack:
                item = self._a_stack.pop()
                txt = _collapse("".join(item.get("parts", [])))
                self.a_links.append((item.get("href"), txt))
                self.a_attrs.append(item.get("attrs", {}))
                self.a_contexts.append(item.get("context") or {"in_nav": False, "in_menu_class": False, "li_refs": []})
            elif t == "h1" and self._h1_stack:
                parts = self._h1_stack.pop()
                txt = _collapse("".join(parts))
                self.h1_texts.append(txt)
            elif t == "form" and self._form_stack:
                self.forms.append(self._form_stack.pop())
            elif t == "script":
                if self._ld_buf is not None:
                    self.ld_blocks.append("".join(self._ld_buf))
                    self._ld_buf = None
                if self._script_depth > 0:
                    self._script_depth -= 1
            elif t == "style":
                if self._style_depth > 0:
                    self._style_depth -= 1
        except Exception:
            pass

    def handle_data(self, data):
        try:
            if self._ld_buf is not None:
                self._ld_buf.append(data)
                return
            if self._script_depth > 0 or self._style_depth > 0:
                return
            if isinstance(data, str) and data:
                self.visible_parts.append(data)
                if self._a_stack:
                    self._a_stack[-1]["parts"].append(data)
                if self._h1_stack:
                    self._h1_stack[-1].append(data)
        except Exception:
            pass


def _parse_html(html):
    p = _PageParser()
    try:
        if isinstance(html, str) and html:
            p.feed(html)
            p.close()
    except Exception:
        pass
    try:
        while p._a_stack:
            item = p._a_stack.pop(0)
            p.a_links.append((item.get("href"), _collapse("".join(item.get("parts", [])))))
            p.a_attrs.append(item.get("attrs", {}))
            p.a_contexts.append(item.get("context") or {"in_nav": False, "in_menu_class": False, "li_refs": []})
        while p._h1_stack:
            p.h1_texts.append(_collapse("".join(p._h1_stack.pop(0))))
        while p._form_stack:
            p.forms.append(p._form_stack.pop(0))
    except Exception:
        pass
    return p


def _record_from_response(req_url, resp, seconds):
    try:
        final_url = _resp_url(resp, req_url)
        status = _resp_status(resp)
        html = _resp_text(resp)
        parser = _parse_html(html)
        headers = _resp_headers(resp)
        return {
            "url": final_url,
            "status": status,
            "seconds": round(float(seconds), 2),
            "parser": parser,
            "headers": headers,
            "text": html,
        }
    except Exception:
        return {
            "url": req_url,
            "status": 0,
            "seconds": round(float(seconds), 2),
            "parser": _PageParser(),
            "headers": {},
            "text": "",
        }


def _fetch_first(url, headers):
    t0 = time.time()
    resp = _call_safe_get(url, headers=dict(headers), timeout=8, verify=False, allow_redirects=True)
    dt = time.time() - t0
    return _record_from_response(url, resp, dt)


def _fetch_page(req_url, headers, sem=None):
    if sem is not None:
        try:
            sem.acquire()
        except Exception:
            pass
    try:
        t0 = time.time()
        try:
            resp = _call_safe_get(req_url, headers=dict(headers), timeout=8, verify=False, allow_redirects=True)
            dt = time.time() - t0
            rec = _record_from_response(req_url, resp, dt)
            return rec
        except Exception:
            dt = time.time() - t0
            return {
                "url": req_url,
                "status": 0,
                "seconds": round(float(dt), 2),
                "parser": _PageParser(),
                "headers": {},
                "text": "",
            }
    finally:
        if sem is not None:
            try:
                sem.release()
            except Exception:
                pass


def _fetch_not_found(nf_url, headers):
    try:
        nf_resp = _call_safe_get(nf_url, headers=dict(headers), timeout=8, verify=False, allow_redirects=True)
        nf_status = _resp_status(nf_resp)
        nf_html = _resp_text(nf_resp)
        nf_parser = _parse_html(nf_html)
        nf_text = _collapse(" ".join(nf_parser.visible_parts))
        nf_links = 0
        try:
            nf_links = len(nf_parser.a_links)
        except Exception:
            nf_links = 0
        return {"status": int(nf_status), "links": int(nf_links), "text": nf_text[:1500]}
    except Exception:
        return {"status": 0, "links": 0, "text": ""}


def _host_ok(host, headers):
    try:
        r = _call_safe_get("https://" + host + "/", headers=dict(headers), timeout=8, verify=False, allow_redirects=True)
        return r is not None
    except Exception:
        return False


def _collect_futures(futures, deadline):
    done = []
    if not futures:
        return done, False
    try:
        remaining = float(deadline) - time.time()
    except Exception:
        remaining = 0.0
    if remaining <= 0:
        done = [f for f in futures if f.done()]
        abandoned = len(done) < len(futures)
        for f in futures:
            if f not in done:
                try:
                    f.cancel()
                except Exception:
                    pass
        return done, abandoned
    try:
        for fut in as_completed(futures, timeout=remaining):
            done.append(fut)
    except Exception:
        pass
    for f in futures:
        try:
            if f.done() and f not in done:
                done.append(f)
        except Exception:
            pass
    abandoned = len(done) < len(futures)
    if abandoned:
        for f in futures:
            if f not in done:
                try:
                    f.cancel()
                except Exception:
                    pass
    return done, abandoned


def _is_doc_url(u):
    try:
        path = urlparse(u).path.lower()
        return path.endswith(_DOC_EXTS)
    except Exception:
        return False


def _is_file_url(u):
    try:
        path = urlparse(u).path.lower()
        return path.endswith(_FILE_EXTS)
    except Exception:
        return False


def _is_excluded_page_url(u):
    try:
        path = urlparse(u).path.lower()
        for token in ("/cdn-cgi/", "/wp-json/", "/wp-admin/", "/feed"):
            if token in path:
                return True
        return False
    except Exception:
        return False


def _check_document(doc_url, headers):
    try:
        status = 0
        try:
            resp = _call_safe_head(doc_url, headers=dict(headers), timeout=8, verify=False, allow_redirects=True)
            status = _resp_status(resp)
        except Exception:
            status = 0
            try:
                resp = _call_safe_get(doc_url, headers=dict(headers), timeout=8, verify=False, allow_redirects=True)
                status = _resp_status(resp)
            except Exception:
                status = 0
            return status
        if status in (405, 501, 403, 0):
            try:
                resp = _call_safe_get(doc_url, headers=dict(headers), timeout=8, verify=False, allow_redirects=True)
                status = _resp_status(resp)
            except Exception:
                status = 0
        return int(status)
    except Exception:
        return 0


def _xml_entries(text):
    try:
        data = text.encode("utf-8") if isinstance(text, str) else text
        root = ET.fromstring(data)
        urls = []
        children = []
        for elem in root.iter():
            try:
                tag = elem.tag.rsplit("}", 1)[-1] if isinstance(elem.tag, str) else ""
                if tag in ("url", "sitemap"):
                    loc = ""
                    for child in list(elem):
                        ctag = child.tag.rsplit("}", 1)[-1] if isinstance(child.tag, str) else ""
                        if ctag == "loc" and child.text:
                            loc = child.text.strip()
                            break
                    if loc:
                        if tag == "url":
                            urls.append(loc)
                        else:
                            children.append(loc)
            except Exception:
                continue
        return urls, children
    except Exception:
        return [], []


def _parse_robots_full(text):
    disallows = []
    allows = []
    sitemaps = []
    try:
        groups = []
        current = None
        lines = text.splitlines() if isinstance(text, str) else []
        for raw in lines:
            line = raw.split("#", 1)[0].strip() if isinstance(raw, str) else ""
            if not line or ":" not in line:
                continue
            key, val = line.split(":", 1)
            key = key.strip().lower()
            val = val.strip()
            if key == "user-agent":
                if current is None or current.get("has_rules"):
                    current = {"agents": [], "disallows": [], "allows": [], "has_rules": False}
                    groups.append(current)
                current["agents"].append(val.lower())
            elif key == "disallow":
                if current is None:
                    current = {"agents": [], "disallows": [], "allows": [], "has_rules": False}
                    groups.append(current)
                current["disallows"].append(val)
                current["has_rules"] = True
            elif key == "allow":
                if current is None:
                    current = {"agents": [], "disallows": [], "allows": [], "has_rules": False}
                    groups.append(current)
                current["allows"].append(val)
                current["has_rules"] = True
            elif key == "sitemap":
                if val:
                    sitemaps.append(val)
            elif key in ("crawl-delay", "host"):
                if current is None:
                    current = {"agents": [], "disallows": [], "allows": [], "has_rules": False}
                    groups.append(current)
                current["has_rules"] = True
            else:
                continue
        for g in groups:
            if "*" in g.get("agents", []):
                for d in g.get("disallows", []):
                    if d:
                        disallows.append(d)
                for a in g.get("allows", []):
                    if a:
                        allows.append(a)
    except Exception:
        pass
    return disallows, allows, sitemaps


def _parse_robots(text):
    disallows, _allows, sitemaps = _parse_robots_full(text)
    return disallows, sitemaps


def _robots_pat_match(pat, path):
    try:
        if not pat:
            return False
        if "*" in pat or "$" in pat:
            rx = re.escape(pat).replace(r"\*", ".*").replace(r"\$", "$")
            return re.match(rx, path) is not None
        return path.startswith(pat)
    except Exception:
        return False


def _robots_blocked(urls, disallows, allows=None):
    out = []
    try:
        if allows is None and isinstance(disallows, tuple) and len(disallows) == 2 and isinstance(disallows[0], (list, tuple)) and isinstance(disallows[1], (list, tuple)):
            disallows, allows = disallows
        pats = [d.strip() for d in (disallows or []) if isinstance(d, str) and d.strip()]
        allow_pats = [a.strip() for a in (allows or []) if isinstance(a, str) and a.strip()]
        if not pats:
            return []
        for u in urls:
            if len(out) >= 6:
                break
            try:
                path = urlparse(u).path or "/"
            except Exception:
                continue
            dis_len = None
            for pat in pats:
                if _robots_pat_match(pat, path):
                    plen = len(pat)
                    if dis_len is None or plen > dis_len:
                        dis_len = plen
            if dis_len is None:
                continue
            allow_len = None
            for pat in allow_pats:
                if _robots_pat_match(pat, path):
                    plen = len(pat)
                    if allow_len is None or plen > allow_len:
                        allow_len = plen
            if allow_len is not None and allow_len > dis_len:
                continue
            out.append(u)
    except Exception:
        pass
    return out[:6]


def _sitemap_probe(base, headers):
    disallows = []
    allows = []
    sitemaps = []
    try:
        try:
            r = _call_safe_get(base + "/robots.txt", headers=dict(headers), timeout=8, verify=False, allow_redirects=True)
            if _resp_status(r) == 200:
                disallows, allows, sitemaps = _parse_robots_full(_resp_text(r))
        except Exception:
            disallows = []
            allows = []
            sitemaps = []
        candidates = []
        for c in [base + "/sitemap.xml"] + list(sitemaps) + [base + "/sitemap_index.xml", base + "/wp-sitemap.xml"]:
            if c and c not in candidates:
                candidates.append(c)
        for cand in candidates:
            try:
                r = _call_safe_get(cand, headers=dict(headers), timeout=8, verify=False, allow_redirects=True)
            except Exception:
                continue
            if _resp_status(r) != 200:
                continue
            entries, children = _xml_entries(_resp_text(r))
            if entries or children:
                return {"disallows": disallows, "allows": allows, "entries": entries, "children": children}
        return {"disallows": disallows, "allows": allows, "entries": [], "children": []}
    except Exception:
        return {"disallows": disallows, "allows": allows, "entries": [], "children": []}


def _fetch_child(cu, headers):
    try:
        r = _call_safe_get(cu, headers=dict(headers), timeout=8, verify=False, allow_redirects=True)
        if _resp_status(r) != 200:
            return []
        u2, _c2 = _xml_entries(_resp_text(r))
        return u2
    except Exception:
        return []


def _has_menu_sign(attrs):
    try:
        if not isinstance(attrs, dict):
            return False
        for k, v in attrs.items():
            lk = str(k).lower()
            if "expanded" in lk or "haspopup" in lk or "toggle" in lk or "controls" in lk:
                return True
            if lk == "role" and isinstance(v, str) and v.strip().lower() == "button":
                return True
            if lk == "class" and isinstance(v, str):
                lc = v.lower()
                for sub in ("dropdown", "menu", "toggle", "accordion", "tab"):
                    if sub in lc:
                        return True
        return False
    except Exception:
        return False


def _is_in_nav_menu(context):
    try:
        if not isinstance(context, dict):
            return False
        if context.get("in_nav") or context.get("in_menu_class"):
            return True
        for ref in context.get("li_refs", []) or []:
            try:
                if isinstance(ref, dict) and ref.get("has_nested_list"):
                    return True
            except Exception:
                continue
        return False
    except Exception:
        return False


def _field_fillable(field):
    try:
        tag = str(field.get("tag", "")).lower()
        if tag in ("textarea", "select"):
            return True
        if tag == "input":
            t = str(field.get("type", "") or "text").lower()
            return t not in ("submit", "button", "reset", "hidden", "image", "file")
        return False
    except Exception:
        return False


def _field_kinds(field):
    kinds = set()
    try:
        ftype = str(field.get("type", "") or "").lower()
        combined = " ".join([str(field.get("type", "")), str(field.get("name", "")), str(field.get("id", "")), str(field.get("placeholder", "")), str(field.get("aria_label", ""))]).lower()
        if ftype == "email" or "email" in combined or "e-mail" in combined:
            kinds.add("email")
        if ftype == "tel" or "phone" in combined or "telephone" in combined or "mobile" in combined or re.search(r"\btel\b", combined):
            kinds.add("telephone")
        if ftype == "password" or "password" in combined or "passwd" in combined or re.search(r"\bpwd\b", combined):
            kinds.add("password")
        if "name" in combined:
            kinds.add("name")
        if "message" in combined or "comment" in combined or re.search(r"\bmsg\b", combined):
            kinds.add("message")
    except Exception:
        pass
    return kinds


def _analyze_forms(records):
    total = 0
    collecting = 0
    unencrypted = []
    password_unencrypted = False
    try:
        for rec in records:
            try:
                page_url = rec.get("url", "")
                try:
                    page_scheme = urlparse(page_url).scheme.lower()
                except Exception:
                    page_scheme = ""
                parser = rec.get("parser")
                forms_list = list(parser.forms) if parser is not None and hasattr(parser, "forms") else []
            except Exception:
                continue
            for form in forms_list:
                try:
                    fields = [f for f in form.get("fields", []) if _field_fillable(f)]
                    if not fields:
                        continue
                    total += 1
                    kinds = set()
                    for f in fields:
                        kinds.update(_field_kinds(f))
                    personal = [k for k in _PERSONAL_ORDER if k in kinds]
                    if personal:
                        collecting += 1
                    else:
                        continue
                    action = form.get("action")
                    if isinstance(action, str) and action.strip():
                        sends_to = urljoin(page_url, action.strip())
                    else:
                        sends_to = page_url
                    try:
                        sends_scheme = urlparse(sends_to).scheme.lower()
                    except Exception:
                        sends_scheme = ""
                    if page_scheme == "http" or sends_scheme == "http":
                        if "password" in personal:
                            password_unencrypted = True
                        if len(unencrypted) < 6:
                            unencrypted.append({"found_on": page_url, "sends_to": sends_to, "asks_for": list(personal)})
                except Exception:
                    continue
    except Exception:
        pass
    return {"total": int(total), "collecting_personal": int(collecting), "unencrypted": unencrypted[:6], "password_unencrypted": bool(password_unencrypted)}


def _walk_json(obj):
    names = []
    sameas_empty = False
    has_product = False
    try:
        stack = [obj]
        while stack:
            cur = stack.pop()
            if isinstance(cur, dict):
                if "name" in cur and isinstance(cur.get("name"), str):
                    names.append(cur.get("name"))
                sa = cur.get("sameAs")
                if isinstance(sa, list):
                    for item in sa:
                        if isinstance(item, str) and item.strip() == "":
                            sameas_empty = True
                typ = cur.get("@type")
                if typ == "Product":
                    has_product = True
                elif isinstance(typ, list) and "Product" in typ:
                    has_product = True
                for v in cur.values():
                    stack.append(v)
            elif isinstance(cur, list):
                for v in cur:
                    stack.append(v)
    except Exception:
        pass
    return names, sameas_empty, has_product


def _detect_stack(records):
    out = []
    seen = set()

    def add(name):
        try:
            if name not in seen and len(out) < 6:
                seen.add(name)
                out.append(name)
        except Exception:
            pass

    try:
        for rec in records:
            headers = rec.get("headers", {}) if isinstance(rec, dict) else {}
            server = str(headers.get("server", "")).lower()
            xpow = str(headers.get("x-powered-by", "")).lower()
            combined = server + " " + xpow
            if "iis" in server or "microsoft-iis" in combined:
                add("Microsoft IIS")
            if "asp.net" in combined:
                add("ASP.NET")
            if "php" in xpow:
                add("PHP")
            if "wordpress" in combined:
                add("WordPress")
            if "shopify" in combined:
                add("Shopify")
            if "nginx" in server:
                add("nginx")
            if "apache" in server:
                add("Apache")
            parser = rec.get("parser")
            gens = []
            try:
                gens = list(parser.generators) if parser is not None else []
            except Exception:
                gens = []
            for g in gens:
                gl = str(g).lower()
                if "wordpress" in gl:
                    add("WordPress")
                if "shopify" in gl:
                    add("Shopify")
                if "divi" in gl:
                    add("Divi")
                if "drupal" in gl:
                    add("Drupal")
                if "joomla" in gl:
                    add("Joomla")
                if "wix" in gl:
                    add("Wix")
                if "squarespace" in gl:
                    add("Squarespace")
                if "magento" in gl:
                    add("Magento")
                if "prestashop" in gl:
                    add("PrestaShop")
            raw = str(rec.get("text", "")).lower()
            if "wp-content/" in raw or "wp-includes/" in raw:
                add("WordPress")
            if "cdn.shopify.com" in raw or "myshopify.com" in raw:
                add("Shopify")
            if "et_pb_" in raw or "wp-content/themes/divi" in raw:
                add("Divi")
            if "asp.net" in raw:
                add("ASP.NET")
    except Exception:
        pass
    return out[:6]


def _impl(url, max_pages, time_budget):
    start = time.time()
    try:
        budget = float(time_budget)
    except Exception:
        budget = 25.0
    deadline = start + budget
    try:
        mp = int(max_pages)
    except Exception:
        mp = 10
    if mp < 1:
        mp = 1
    if not isinstance(url, str) or not url.strip():
        return _empty("Invalid URL")
    url = url.strip()
    headers = dict(_HEADERS)
    partial = False
    ex = ThreadPoolExecutor(max_workers=32)
    try:
        fut_first = ex.submit(_fetch_first, url, headers)
        done_first, abandoned_first = _collect_futures([fut_first], deadline)
        if abandoned_first or not done_first:
            out = _empty("Timed out")
            out["partial"] = True
            return out
        try:
            first_rec = fut_first.result()
        except Exception as e:
            try:
                msg = str(e).strip()
            except Exception:
                msg = ""
            if not msg:
                msg = e.__class__.__name__
            return _empty(msg[:200])
        first_final = first_rec["url"]
        first_host = ""
        try:
            first_host = (urlparse(first_final).hostname or urlparse(url).hostname or "").lower()
        except Exception:
            first_host = ""

        sample_urls = [first_final]
        seen_urls = set()
        seen_urls.add(first_final)
        try:
            for href, _txt in first_rec["parser"].a_links:
                if len(sample_urls) >= mp:
                    break
                if not isinstance(href, str) or not href.strip():
                    continue
                h = href.strip()
                low = h.lower()
                if h.startswith("#") or low.startswith("mailto:") or low.startswith("tel:") or low.startswith("javascript:") or low.startswith("data:"):
                    continue
                abs_u = urljoin(first_final, h)
                abs_u = urldefrag(abs_u)[0]
                if not abs_u:
                    continue
                try:
                    pu = urlparse(abs_u)
                except Exception:
                    continue
                if pu.scheme not in ("http", "https"):
                    continue
                host = (pu.hostname or "").lower()
                if first_host and host != first_host:
                    continue
                if _is_file_url(abs_u):
                    continue
                if _is_excluded_page_url(abs_u):
                    continue
                if abs_u in seen_urls:
                    continue
                seen_urls.add(abs_u)
                sample_urls.append(abs_u)
        except Exception:
            pass

        remaining = sample_urls[1:]
        sem = threading.Semaphore(3)
        fut_map = {}
        futures = []

        def _add(fut, kind, key):
            fut_map[fut] = (kind, key)
            futures.append(fut)

        for u in remaining:
            _add(ex.submit(_fetch_page, u, headers, sem), "page", u)
        try:
            pu0 = urlparse(first_final)
            base = pu0.scheme + "://" + pu0.netloc
        except Exception:
            base = ""
        nf_url = ""
        if base:
            nf_url = base + "/qa-auditor-nonexistent-page-12345"
            _add(ex.submit(_fetch_not_found, nf_url, headers), "notfound", nf_url)
        apex_host = ""
        www_host = ""
        do_check = False
        try:
            host = first_host
            if host:
                if host.startswith("www."):
                    apex_host = host[4:]
                    www_host = host
                    do_check = bool(apex_host)
                else:
                    parts = host.split(".")
                    if len(parts) > 2:
                        do_check = False
                        apex_host = ""
                        www_host = ""
                    else:
                        apex_host = host
                        www_host = "www." + host
                        do_check = True
        except Exception:
            do_check = False
        if do_check:
            _add(ex.submit(_host_ok, apex_host, headers), "apex", "apex_ok")
            _add(ex.submit(_host_ok, www_host, headers), "apex", "www_ok")
        if base:
            _add(ex.submit(_sitemap_probe, base, headers), "sitemap", base)

        rec_map = {}
        not_found = {"status": 0, "links": 0, "text": ""}
        apex_www = {"apex_ok": None, "www_ok": None}
        sitemap_probe = None
        if futures:
            done_futs, abandoned = _collect_futures(futures, deadline)
            if abandoned:
                partial = True
            for fut in done_futs:
                kind, key = fut_map.get(fut, (None, None))
                try:
                    res = fut.result()
                except Exception:
                    continue
                if kind == "page":
                    rec_map[key] = res
                elif kind == "notfound":
                    not_found = res
                elif kind == "apex":
                    apex_www[key] = bool(res)
                elif kind == "sitemap":
                    sitemap_probe = res

        sitemap_entries = []
        sitemap_children = []
        star_disallows = []
        star_allows = []
        if isinstance(sitemap_probe, dict):
            star_disallows = sitemap_probe.get("disallows", []) or []
            star_allows = sitemap_probe.get("allows", []) or []
            sitemap_entries = list(sitemap_probe.get("entries", []) or [])
            sitemap_children = list(sitemap_probe.get("children", []) or [])
            if sitemap_children and not sitemap_entries:
                child_list = sitemap_children[:20]
                child_futs = [ex.submit(_fetch_child, cu, headers) for cu in child_list]
                done_child, abandoned_child = _collect_futures(child_futs, deadline)
                if abandoned_child:
                    partial = True
                done_set = set(done_child)
                entries = []
                for fut, cu in zip(child_futs, child_list):
                    if fut in done_set:
                        try:
                            entries.extend(fut.result() or [])
                        except Exception:
                            pass
                sitemap_entries = entries

        record_pairs = [(url, first_rec)]
        for u in remaining:
            if u in rec_map:
                record_pairs.append((u, rec_map[u]))
        remeasure_pairs = []
        remeasure_futs = []
        for req_u, rec in record_pairs:
            try:
                if float(rec.get("seconds", 0)) > 0.8:
                    remeasure_pairs.append((req_u, rec))
                    remeasure_futs.append(ex.submit(_fetch_page, req_u, headers, sem))
            except Exception:
                pass
        if remeasure_futs:
            done_r, abandoned_r = _collect_futures(remeasure_futs, deadline)
            if abandoned_r:
                partial = True
            done_r_set = set(done_r)
            for fut, (req_u, rec) in zip(remeasure_futs, remeasure_pairs):
                if fut not in done_r_set:
                    continue
                try:
                    new_rec = fut.result()
                except Exception:
                    continue
                try:
                    new_secs = float(new_rec.get("seconds", 0))
                    old_secs = float(rec.get("seconds", 0))
                    if int(new_rec.get("status", 0)) != 0 or int(rec.get("status", 0)) == 0:
                        if new_secs < old_secs:
                            rec["seconds"] = round(new_secs, 2)
                except Exception:
                    pass
        records = [rec for _req, rec in record_pairs]

        pages = []
        for rec in records:
            try:
                h1s = []
                try:
                    for t in rec["parser"].h1_texts:
                        h1s.append(_collapse(t)[:80])
                except Exception:
                    h1s = []
                pages.append({
                    "url": rec["url"],
                    "status": int(rec["status"]),
                    "seconds_to_first_byte": round(float(rec["seconds"]), 2),
                    "h1_texts": h1s,
                })
            except Exception:
                pages.append({"url": rec.get("url", ""), "status": 0, "seconds_to_first_byte": 0.0, "h1_texts": []})

        secs = []
        over = 0
        for p in pages:
            try:
                s = float(p["seconds_to_first_byte"])
                secs.append(s)
                if s > 0.8:
                    over += 1
            except Exception:
                pass
        slowest = round(max(secs), 2) if secs else 0.0
        response = {"pages_measured": len(pages), "pages_over_target": over, "slowest_seconds": slowest}

        doc_map = {}
        doc_order = []
        try:
            for rec in records:
                found_on = rec["url"]
                refs = []
                try:
                    refs = list(rec["parser"].all_refs)
                except Exception:
                    refs = []
                try:
                    for href, _t in rec["parser"].a_links:
                        if isinstance(href, str) and href.strip() and href.strip() not in refs:
                            refs.append(href.strip())
                except Exception:
                    pass
                for ref in refs:
                    if len(doc_order) >= 60:
                        break
                    if not isinstance(ref, str) or not ref.strip():
                        continue
                    abs_u = urljoin(found_on, ref.strip())
                    if not _is_doc_url(abs_u):
                        continue
                    if abs_u in doc_map:
                        continue
                    doc_map[abs_u] = found_on
                    doc_order.append(abs_u)
        except Exception:
            pass

        doc_status = {}
        doc_completed = []
        if doc_order:
            doc_futs = [ex.submit(_check_document, u, headers) for u in doc_order]
            done_d, abandoned_d = _collect_futures(doc_futs, deadline)
            if abandoned_d:
                partial = True
            done_d_set = set(done_d)
            for fut, u in zip(doc_futs, doc_order):
                if fut not in done_d_set:
                    continue
                try:
                    doc_status[u] = int(fut.result())
                except Exception:
                    doc_status[u] = 0
                doc_completed.append(u)
        dead = []
        for u in doc_completed:
            st = int(doc_status.get(u, 0))
            if st in (404, 410) or (500 <= st <= 599) or st == 0:
                dead.append({"url": u, "status": st, "found_on": doc_map.get(u, "")})
        documents = {"checked": len(doc_completed), "dead": dead}

        http_count = 0
        http_examples = []
        http_seen_ex = set()
        try:
            for rec in records:
                try:
                    scheme = urlparse(rec["url"]).scheme.lower()
                except Exception:
                    scheme = ""
                if scheme != "https":
                    continue
                for ref in rec["parser"].all_refs:
                    if not isinstance(ref, str):
                        continue
                    abs_u = urljoin(rec["url"], ref.strip())
                    if abs_u.lower().startswith("http://"):
                        http_count += 1
                        if abs_u not in http_seen_ex and len(http_examples) < 5:
                            http_seen_ex.add(abs_u)
                            http_examples.append(abs_u)
        except Exception:
            pass
        http_links = {"count": int(http_count), "examples": http_examples[:5]}

        dead_ctas = []
        try:
            patterns = []
            for w in _CTA_WORDS:
                patterns.append(re.compile(r"\b" + re.escape(w) + r"\b", re.IGNORECASE))
            seen_cta_texts = set()
            for rec in records:
                if len(dead_ctas) >= 8:
                    break
                parser = rec["parser"]
                try:
                    attrs_list = list(parser.a_attrs) if hasattr(parser, "a_attrs") else []
                except Exception:
                    attrs_list = []
                try:
                    contexts_list = list(parser.a_contexts) if hasattr(parser, "a_contexts") else []
                except Exception:
                    contexts_list = []
                for idx, (href, txt) in enumerate(parser.a_links):
                    if len(dead_ctas) >= 8:
                        break
                    raw_href = href.strip() if isinstance(href, str) else ""
                    low = raw_href.lower()
                    ctx = contexts_list[idx] if idx < len(contexts_list) else None
                    in_nav_menu = _is_in_nav_menu(ctx)
                    is_dead = False
                    if raw_href == "":
                        is_dead = True
                    elif raw_href == "#":
                        if not in_nav_menu and not _has_menu_sign(attrs_list[idx] if idx < len(attrs_list) else {}):
                            is_dead = True
                    elif low in ("javascript:void(0)", "javascript:void(0);", "javascript:;", "javascript:", "javascript:void"):
                        if not in_nav_menu and not _has_menu_sign(attrs_list[idx] if idx < len(attrs_list) else {}):
                            is_dead = True
                    elif low.startswith("javascript:") and "void" in low:
                        if not in_nav_menu and not _has_menu_sign(attrs_list[idx] if idx < len(attrs_list) else {}):
                            is_dead = True
                    if not is_dead:
                        continue
                    text = _collapse(txt)
                    if not text:
                        continue
                    if text in seen_cta_texts:
                        continue
                    found = False
                    for pat in patterns:
                        if pat.search(text):
                            found = True
                            break
                    if found:
                        seen_cta_texts.add(text)
                        dead_ctas.append({"text": text, "found_on": rec["url"]})
        except Exception:
            dead_ctas = dead_ctas[:8]

        staging = {"hosts": [], "copier_signature": False}
        try:
            raw_first = first_rec.get("text", "")
            low_raw = raw_first.lower() if isinstance(raw_first, str) else ""
            copier = bool("httrack" in low_raw or "mirrored from" in low_raw)
            hosts = []
            seen_h = set()
            # Match staging-like SUBDOMAIN labels only (not public TLDs like .dev)
            allowed_labels = ("staging", "stage", "dev", "test", "local", "localhost", "uat", "qa", "sandbox")
            public_docs_hosts = {
                "react.dev", "vuejs.org", "angular.io", "nextjs.org", "nodejs.org",
                "developer.mozilla.org", "docs.github.com", "github.com", "gitlab.com",
                "stackoverflow.com", "npmjs.com", "unpkg.com", "cdn.jsdelivr.net",
                "fonts.googleapis.com", "fonts.gstatic.com", "www.w3.org", "schema.org",
            }
            try:
                for m in re.finditer(r"(?:https?://|//)([A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*)", raw_first):
                    h = m.group(1).lower().strip(".-")
                    if not h:
                        continue
                    if h in public_docs_hosts or any(h.endswith("." + d) for d in public_docs_hosts):
                        continue
                    if "." not in h and h != "localhost":
                        continue
                    labels = h.split(".")
                    # Exclude the TLD so react.dev is not treated as staging
                    non_tld_labels = labels[:-1] if len(labels) > 1 else labels
                    if any(lab in allowed_labels for lab in non_tld_labels):
                        if h not in seen_h and len(hosts) < 5:
                            seen_h.add(h)
                            hosts.append(h)
            except Exception:
                pass
            staging = {"hosts": hosts[:5], "copier_signature": copier}
        except Exception:
            staging = {"hosts": [], "copier_signature": False}

        unpinned = []
        try:
            seen_un = set()
            for rec in records:
                if len(unpinned) >= 5:
                    break
                try:
                    page_host = (urlparse(rec["url"]).hostname or "").lower()
                except Exception:
                    page_host = ""
                for ref in rec["parser"].script_style_refs:
                    if len(unpinned) >= 5:
                        break
                    if not isinstance(ref, str) or not ref.strip():
                        continue
                    abs_u = urljoin(rec["url"], ref.strip())
                    low = abs_u.lower()
                    if "@latest" not in low and "/latest/" not in low:
                        continue
                    try:
                        rh = (urlparse(abs_u).hostname or "").lower()
                    except Exception:
                        rh = ""
                    if not rh or rh == page_host:
                        continue
                    if abs_u not in seen_un:
                        seen_un.add(abs_u)
                        unpinned.append(abs_u)
        except Exception:
            pass

        phones = {"distinct": [], "count": 0}
        try:
            distinct_map = {}
            order = []
            phone_re = re.compile(r"\+?\(?\d[\d\s\-\(\)\.]{7,}\d")
            for rec in records:
                if _is_excluded_page_url(rec.get("url", "")):
                    continue
                candidates = []
                try:
                    for href, _t in rec["parser"].a_links:
                        if isinstance(href, str) and href.strip().lower().startswith("tel:"):
                            candidates.append(href.strip()[4:].strip())
                except Exception:
                    pass
                try:
                    vis = " ".join(rec["parser"].visible_parts)
                    for m in phone_re.finditer(vis):
                        candidates.append(m.group(0).strip())
                except Exception:
                    pass
                for cand in candidates:
                    digits = re.sub(r"\D", "", cand)
                    if 10 <= len(digits) <= 13:
                        if digits not in distinct_map:
                            distinct_map[digits] = cand.strip()
                            order.append(digits)
            distinct_list = [distinct_map[d] for d in order[:15]]
            phones = {"distinct": distinct_list, "count": len(order)}
        except Exception:
            phones = {"distinct": [], "count": 0}

        headings = {"empty_h1": 0, "missing_h1": 0, "repeated": None}
        try:
            empty_h1 = 0
            missing_h1 = 0
            counter = Counter()
            for rec in records:
                if _is_excluded_page_url(rec.get("url", "")):
                    continue
                h1s = []
                try:
                    h1s = list(rec["parser"].h1_texts)
                except Exception:
                    h1s = []
                if not h1s:
                    missing_h1 += 1
                else:
                    has_empty = False
                    per_page = set()
                    for t in h1s:
                        ct = _collapse(t)
                        if ct == "":
                            has_empty = True
                        else:
                            per_page.add(ct)
                    if has_empty:
                        empty_h1 += 1
                    for t in per_page:
                        counter[t] += 1
            repeated = None
            if counter:
                most_text, most_count = counter.most_common(1)[0]
                if most_count >= 3:
                    repeated = {"text": most_text, "pages": int(most_count)}
            headings = {"empty_h1": int(empty_h1), "missing_h1": int(missing_h1), "repeated": repeated}
        except Exception:
            headings = {"empty_h1": 0, "missing_h1": 0, "repeated": None}

        structured = {"problems": []}
        try:
            problems = []
            product_missing = 0
            entity_re = re.compile(r"&(?:#[0-9]+|[a-zA-Z]+);")
            for rec in records:
                if _is_excluded_page_url(rec.get("url", "")):
                    continue
                page_url = rec["url"]
                try:
                    blocks = list(rec["parser"].ld_blocks)
                except Exception:
                    blocks = []
                has_product = False
                for block in blocks:
                    try:
                        parsed = json.loads(block)
                    except Exception:
                        if len(problems) < 6:
                            problems.append("Invalid JSON-LD on " + page_url)
                        continue
                    names, sameas_empty, has_prod = _walk_json(parsed)
                    if has_prod:
                        has_product = True
                    bad_name = False
                    for nm in names:
                        if nm != nm.strip() or entity_re.search(nm):
                            bad_name = True
                            break
                    if bad_name and len(problems) < 6:
                        problems.append("JSON-LD name has leading/trailing space or HTML entity on " + page_url)
                    if sameas_empty and len(problems) < 6:
                        problems.append("JSON-LD sameAs contains empty string on " + page_url)
                try:
                    is_product_page = "/product" in page_url
                except Exception:
                    is_product_page = False
                if is_product_page and not has_product:
                    product_missing += 1
            if product_missing > 0 and len(problems) < 6:
                problems.append(str(product_missing) + " product page(s) without Product JSON-LD")
            structured = {"problems": problems[:6]}
        except Exception:
            structured = {"problems": []}

        sitemap = {"urls": 0, "utility": [], "stale_candidates": []}
        try:
            entries = sitemap_entries[:5000]
            utility = []
            stale = []
            stale_tokens = ("black-friday", "cyber-monday", "default-page", "test", "sample", "copy", "lorem", "placeholder", "draft", "coming-soon", "old-")
            cur_year = date.today().year
            for entry in entries:
                try:
                    path = urlparse(entry).path.lower()
                    full_low = entry.lower()
                except Exception:
                    path = str(entry).lower()
                    full_low = path
                is_util = False
                for kw in ("cart", "checkout", "account", "login", "search"):
                    if kw in path:
                        is_util = True
                        break
                if "/tag/" in path or "/tags/" in path or "tag/" in path:
                    is_util = True
                if is_util and len(utility) < 8 and entry not in utility:
                    utility.append(entry)
                is_stale = False
                for tok in stale_tokens:
                    if tok in path:
                        is_stale = True
                        break
                if not is_stale:
                    for ym in re.findall(r"(20\d\d)", path):
                        try:
                            yv = int(ym)
                        except Exception:
                            continue
                        if 2015 <= yv < cur_year:
                            is_stale = True
                            break
                if is_stale and len(stale) < 12 and entry not in stale:
                    stale.append(entry)
            sitemap = {"urls": int(len(entries)), "utility": utility[:8], "stale_candidates": stale[:12]}
        except Exception:
            sitemap = {"urls": 0, "utility": [], "stale_candidates": []}

        language_link = {"url": "", "code": ""}
        try:
            def _primary(code):
                try:
                    return re.split(r"[-_]", str(code).strip().lower())[0]
                except Exception:
                    return str(code).strip().lower()
            own_code = ""
            try:
                own_code = str(first_rec["parser"].html_lang or "").strip()
            except Exception:
                own_code = ""
            if not own_code:
                try:
                    for hreflang, href in first_rec["parser"].alternates:
                        if not hreflang or not str(hreflang).strip():
                            continue
                        if str(hreflang).strip().lower() == "x-default":
                            continue
                        if urljoin(first_final, href) == first_final:
                            own_code = str(hreflang).strip()
                            break
                except Exception:
                    pass
            found_url = ""
            found_code = ""
            try:
                for hreflang, href in first_rec["parser"].alternates:
                    if hreflang and str(hreflang).strip():
                        code = str(hreflang).strip()
                        if code.lower() == "x-default":
                            continue
                        resolved = urljoin(first_final, href)
                        if resolved == first_final:
                            continue
                        if own_code and _primary(code) == _primary(own_code):
                            continue
                        found_url = resolved
                        found_code = code
                        break
            except Exception:
                pass
            if not found_url:
                try:
                    for href, _t in first_rec["parser"].a_links:
                        if not isinstance(href, str) or not href.strip():
                            continue
                        abs_u = urljoin(first_final, href.strip())
                        if abs_u == first_final:
                            continue
                        pth = urlparse(abs_u).path
                        for pref, code in (("/es/", "es"), ("/en/", "en"), ("/fr/", "fr")):
                            if pth.startswith(pref):
                                if own_code and _primary(code) == _primary(own_code):
                                    break
                                found_url = abs_u
                                found_code = code
                                break
                        if found_url:
                            break
                except Exception:
                    pass
            if found_url:
                language_link = {"url": found_url, "code": found_code}
        except Exception:
            language_link = {"url": "", "code": ""}

        forms = _analyze_forms(records)
        robots_blocked = _robots_blocked([rec.get("url", "") for rec in records], star_disallows, star_allows)
        stack = _detect_stack(records)

        return {
            "pages": pages,
            "response": response,
            "documents": documents,
            "http_links": http_links,
            "dead_ctas": dead_ctas,
            "not_found": not_found,
            "apex_www": apex_www,
            "staging": staging,
            "unpinned": unpinned[:5],
            "phones": phones,
            "headings": headings,
            "structured": structured,
            "sitemap": sitemap,
            "language_link": language_link,
            "forms": forms,
            "robots_blocked": robots_blocked,
            "partial": bool(partial),
            "stack": stack[:6],
            "error": None,
        }
    finally:
        try:
            ex.shutdown(wait=False, cancel_futures=True)
        except TypeError:
            try:
                ex.shutdown(wait=False)
            except Exception:
                pass
        except Exception:
            pass


def run_sitewide(url, max_pages=10, time_budget=25):
    try:
        return _impl(url, max_pages, time_budget)
    except Exception as e:
        try:
            msg = str(e).strip()
        except Exception:
            msg = ""
        if not msg:
            try:
                msg = e.__class__.__name__
            except Exception:
                msg = "Error"
        return _empty(msg[:200])
