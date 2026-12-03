import concurrent.futures
import html.parser
import urllib.parse

import requests
import urllib3

from netguard import BlockedAddress, safe_get, safe_head

_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
_CONTACT_WORDS = [
    "quote", "book", "appointment", "contact", "schedule", "estimate",
    "cotizacion", "reserva", "contacto", "cita", "presupuesto",
    "contacteaza", "contactează", "contactati", "contactați", "contacte",
    "whatsapp", "telefon", "email", "e-mail", "suport", "support",
    "scrie-ne", "suna-ne", "sună-ne", "ajutor", "helpdesk", "programare",
]


class _PageParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.anchors = []
        self.has_form_with_field = False
        self._current_href = None
        self._current_parts = []
        self._in_anchor = False
        self._form_depth = 0

    def handle_starttag(self, tag, attrs):
        try:
            tag_name = str(tag).lower()
            if tag_name == "a":
                if not self._in_anchor:
                    self._in_anchor = True
                    self._current_parts = []
                    href = None
                    for key, value in attrs:
                        if str(key).lower() == "href":
                            href = value
                            break
                    self._current_href = href
            elif tag_name == "form":
                self._form_depth += 1
            elif tag_name in ("input", "textarea"):
                if self._form_depth > 0:
                    self.has_form_with_field = True
        except Exception:
            pass

    def handle_endtag(self, tag):
        try:
            tag_name = str(tag).lower()
            if tag_name == "a" and self._in_anchor:
                self.anchors.append((self._current_href, "".join(self._current_parts)))
                self._in_anchor = False
                self._current_href = None
                self._current_parts = []
            elif tag_name == "form":
                if self._form_depth > 0:
                    self._form_depth -= 1
        except Exception:
            pass

    def handle_data(self, data):
        try:
            if self._in_anchor:
                self._current_parts.append(str(data))
        except Exception:
            pass


def _failure_result(attempted_url, error):
    try:
        if isinstance(error, BlockedAddress):
            error_text = "blocked: private or local address"
        else:
            error_text = str(error)[:200] if error else ""
    except Exception:
        error_text = ""
    if not error_text:
        error_text = "failed to fetch page"
    return {
        "final_url": str(attempted_url) if attempted_url else "",
        "ssl": {"https": False, "cert_valid": False, "redirects": 0, "error": error_text},
        "links": {"checked": 0, "dead": [], "error": "page not fetched"},
        "quote_path": {"found": False, "signals": [], "error": "page not fetched"},
    }


def _is_dead_status(status):
    try:
        return status == 404 or status == 410 or (status >= 500 and status != 999)
    except Exception:
        return False


def _check_link(link_url):
    try:
        headers = {"User-Agent": _USER_AGENT}
        try:
            head_response = safe_head(link_url, headers=headers, timeout=6, allow_redirects=True)
            try:
                head_status = head_response.status_code
            except Exception:
                head_status = None
            if isinstance(head_status, int) and head_status < 400:
                return None
        except BlockedAddress:
            pass
        except Exception:
            pass
        try:
            get_response = safe_get(link_url, headers=headers, timeout=8, allow_redirects=True, stream=True)
            try:
                status = get_response.status_code
            except Exception:
                status = None
            try:
                close = getattr(get_response, "close", None)
                if callable(close):
                    close()
            except Exception:
                pass
        except BlockedAddress:
            return None
        except requests.exceptions.ConnectionError:
            return {"url": link_url, "reason": "connection failed"}
        except requests.exceptions.Timeout:
            return None
        except Exception:
            return None
        if isinstance(status, int) and _is_dead_status(status):
            return {"url": link_url, "reason": str(status)}
        return None
    except Exception:
        return None


def run_http_checks(url):
    attempted_url = ""
    try:
        if url is None:
            attempted_url = ""
        else:
            attempted_url = str(url)
        if not attempted_url:
            return _failure_result(attempted_url, "failed to fetch page")
        lowered = attempted_url.lower()
        if not (lowered.startswith("http://") or lowered.startswith("https://")):
            attempted_url = "https://" + attempted_url
        headers = {"User-Agent": _USER_AGENT}
        ssl_error_happened = False
        response = None
        fetch_error = None
        try:
            response = safe_get(attempted_url, headers=headers, timeout=25, allow_redirects=True)
        except BlockedAddress as exc:
            fetch_error = exc
            response = None
        except requests.exceptions.SSLError as exc:
            ssl_error_happened = True
            fetch_error = exc
            try:
                try:
                    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
                except Exception:
                    pass
                response = safe_get(attempted_url, headers=headers, timeout=25, allow_redirects=True, verify=False)
                fetch_error = None
            except Exception as exc2:
                fetch_error = exc2
                response = None
        except requests.exceptions.ConnectionError as exc:
            fetch_error = exc
            if attempted_url.lower().startswith("https://"):
                http_url = "http://" + attempted_url[8:]
                try:
                    response = safe_get(http_url, headers=headers, timeout=25, allow_redirects=True)
                    attempted_url = http_url
                    fetch_error = None
                except Exception as exc2:
                    fetch_error = exc2
                    response = None
        except Exception as exc:
            fetch_error = exc
            response = None
        if response is None:
            return _failure_result(attempted_url, fetch_error if fetch_error else "failed to fetch page")
        try:
            final_url = response.url if response.url else attempted_url
        except Exception:
            final_url = attempted_url
        final_url = str(final_url)
        try:
            redirects = response.guard_redirects
        except Exception:
            redirects = 0
        https_flag = final_url.lower().startswith("https://")
        cert_valid = bool(https_flag and not ssl_error_happened)
        try:
            html_text = response.text if response.text else ""
        except Exception:
            html_text = ""
        if not isinstance(html_text, str):
            try:
                html_text = str(html_text)
            except Exception:
                html_text = ""
        parser = _PageParser()
        try:
            parser.feed(html_text)
            parser.close()
        except Exception:
            pass
        anchors = []
        try:
            anchors = list(parser.anchors)
        except Exception:
            anchors = []
        signals = []
        try:
            hrefs = []
            for href, text in anchors:
                if href is not None:
                    hrefs.append(str(href))
            if any(h.startswith("tel:") or h.lower().startswith("tel:") for h in hrefs):
                signals.append("phone link")
            if any(h.startswith("mailto:") or h.lower().startswith("mailto:") for h in hrefs):
                signals.append("email link")
            if any("/cdn-cgi/l/email-protection" in h for h in hrefs):
                signals.append("email link (hidden from robots by a protection service)")
            if any(
                ("wa.me" in h.lower())
                or ("api.whatsapp.com" in h.lower())
                or ("whatsapp" in h.lower())
                for h in hrefs
            ):
                signals.append("whatsapp link")
            if parser.has_form_with_field:
                signals.append("form")
            for href, text in anchors:
                href_text = str(href) if href is not None else ""
                visible = str(text) if text is not None else ""
                combined = (visible + " " + href_text).lower()
                # Normalize Romanian diacritics for matching
                combined_ascii = (
                    combined.replace("ă", "a").replace("â", "a").replace("î", "i")
                    .replace("ș", "s").replace("ş", "s").replace("ț", "t").replace("ţ", "t")
                )
                for word in _CONTACT_WORDS:
                    word_l = str(word).lower()
                    word_ascii = (
                        word_l.replace("ă", "a").replace("â", "a").replace("î", "i")
                        .replace("ș", "s").replace("ş", "s").replace("ț", "t").replace("ţ", "t")
                    )
                    if word_l in combined or word_ascii in combined_ascii:
                        signal = "contact link: " + word
                        if signal not in signals:
                            signals.append(signal)
        except Exception:
            pass
        deduped_signals = []
        for item in signals:
            if item not in deduped_signals:
                deduped_signals.append(item)
        quote_path = {"found": bool(deduped_signals), "signals": deduped_signals}
        links_list = []
        seen = set()
        try:
            for href, text in anchors:
                if href is None:
                    continue
                href_str = str(href).strip()
                if not href_str:
                    continue
                try:
                    resolved = urllib.parse.urljoin(final_url, href_str)
                except Exception:
                    continue
                try:
                    resolved = urllib.parse.urldefrag(resolved)[0]
                except Exception:
                    resolved = resolved.split("#", 1)[0]
                try:
                    scheme = urllib.parse.urlparse(resolved).scheme.lower()
                except Exception:
                    continue
                if scheme not in ("http", "https"):
                    continue
                if "/cdn-cgi/l/email-protection" in href_str or "/cdn-cgi/l/email-protection" in resolved:
                    continue
                if resolved in seen:
                    continue
                seen.add(resolved)
                links_list.append(resolved)
                if len(links_list) >= 40:
                    break
        except Exception:
            links_list = links_list[:40]
        dead = []
        checked = len(links_list)
        if links_list:
            try:
                with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
                    results = list(executor.map(_check_link, links_list))
                for item in results:
                    if item is not None:
                        dead.append(item)
            except Exception:
                dead = []
                for item in links_list:
                    try:
                        result = _check_link(item)
                        if result is not None:
                            dead.append(result)
                    except Exception:
                        pass
        links = {"checked": int(checked), "dead": dead, "error": None}
        ssl = {"https": bool(https_flag), "cert_valid": bool(cert_valid), "redirects": int(redirects), "error": None}
        return {"final_url": final_url, "ssl": ssl, "links": links, "quote_path": quote_path}
    except Exception as exc:
        return _failure_result(attempted_url, exc)
