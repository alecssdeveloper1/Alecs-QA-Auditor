"""Alecs QA Auditor - software checks."""

import re
import warnings
from datetime import date
from urllib.parse import urljoin

try:
    import inspect
except Exception:
    inspect = None

try:
    import netguard
except Exception:
    netguard = None

try:
    from netguard import safe_get
    from netguard import safe_head
except Exception:
    safe_get = None
    safe_head = None

_ORIGINAL_SAFE_GET = safe_get
_ORIGINAL_SAFE_HEAD = safe_head

__all__ = ["check_software"]

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

_PHP_END_DATES = {
    "5.6": date(2018, 12, 31),
    "7.0": date(2019, 1, 10),
    "7.1": date(2019, 12, 1),
    "7.2": date(2020, 11, 30),
    "7.3": date(2021, 12, 6),
    "7.4": date(2022, 11, 28),
    "8.0": date(2023, 11, 26),
    "8.1": date(2025, 12, 31),
    "8.2": date(2026, 12, 31),
    "8.3": date(2027, 12, 31),
    "8.4": date(2028, 12, 31),
}


def _invoke_get(func, request_url, timeout_value):
    options = {
        "headers": dict(_HEADERS),
        "timeout": timeout_value,
        "verify": False,
    }
    if inspect is None:
        return func(request_url, **options)
    try:
        signature = inspect.signature(func)
    except Exception:
        return func(request_url, **options)
    try:
        parameters = signature.parameters
    except Exception:
        return func(request_url, **options)
    try:
        for parameter in parameters.values():
            if parameter.kind == inspect.Parameter.VAR_KEYWORD:
                return func(request_url, **options)
        filtered = {}
        for key in options:
            if key in parameters:
                filtered[key] = options[key]
        return func(request_url, **filtered)
    except Exception:
        raise


def _do_get(request_url, timeout_value):
    func = None
    netguard_func = None
    if netguard is not None:
        try:
            netguard_func = getattr(netguard, "safe_get", None)
        except Exception:
            netguard_func = None
    global_func = globals().get("safe_get")
    if netguard_func is not None and netguard_func is not _ORIGINAL_SAFE_GET:
        func = netguard_func
    elif global_func is not None:
        func = global_func
    elif netguard_func is not None:
        func = netguard_func
    if func is None:
        raise RuntimeError("safe_get is not available")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return _invoke_get(func, request_url, timeout_value)


def _get_header(headers, name):
    try:
        if headers is None:
            return ""
        try:
            value = headers.get(name)
        except Exception:
            value = None
        if value is not None:
            return str(value)
        lower_name = name.lower()
        try:
            items = headers.items()
        except Exception:
            return ""
        for key in items:
            try:
                header_key = str(key[0])
            except Exception:
                continue
            if header_key.lower() == lower_name:
                return str(key[1])
        return ""
    except Exception:
        return ""


def _header_values(headers):
    values = []
    try:
        if headers is None:
            return values
        try:
            items = list(headers.items())
        except Exception:
            return values
        for item in items:
            try:
                values.append(str(item[1]))
            except Exception:
                continue
    except Exception:
        pass
    return values


def _extract_php_version(headers):
    try:
        pattern = re.compile(r"PHP/(\d+(?:\.\d+){1,2})", re.IGNORECASE)
        powered = _get_header(headers, "X-Powered-By")
        if powered:
            match = pattern.search(powered)
            if match:
                return match.group(1).strip()
        for value in _header_values(headers):
            match = pattern.search(value)
            if match:
                return match.group(1).strip()
        return ""
    except Exception:
        return ""


def _php_end_of_life(php_version):
    try:
        if not php_version:
            return False, ""
        parts = re.findall(r"\d+", str(php_version))
        if not parts:
            return False, ""
        major = int(parts[0])
        minor = int(parts[1]) if len(parts) > 1 else 0
        if (major, minor) < (5, 6):
            return True, ""
        branch = str(major) + "." + str(minor)
        if branch in _PHP_END_DATES:
            end_date = _PHP_END_DATES[branch]
            try:
                today = date.today()
            except Exception:
                today = end_date
            return (today > end_date), end_date.isoformat()
        return False, ""
    except Exception:
        return False, ""


def _extract_server_version(headers):
    try:
        server = _get_header(headers, "Server")
        if not server:
            return ""
        server = server.strip()
        if not server:
            return ""
        match = re.search(r"([A-Za-z][A-Za-z0-9._\-]*/\d+(?:\.\d+)*(?:[^\s,;]*)?)", server)
        if match:
            return match.group(1).strip()
        return ""
    except Exception:
        return ""


def _version_tuple(version_text):
    try:
        parts = re.findall(r"\d+", str(version_text))
        if not parts:
            return ()
        numbers = []
        for part in parts:
            try:
                numbers.append(int(part))
            except Exception:
                continue
        while len(numbers) < 3:
            numbers.append(0)
        return tuple(numbers)
    except Exception:
        return ()


def _is_old_jquery(jquery_version):
    try:
        if not jquery_version:
            return False
        return _version_tuple(jquery_version) < (3, 5, 0)
    except Exception:
        return False


def _jquery_from_url(url_text):
    try:
        if not url_text:
            return ""
        text = str(url_text)
        patterns = [
            r"jquery[-._](\d+\.\d+(?:\.\d+)?)",
            r"jquery/(\d+\.\d+(?:\.\d+)?)/",
            r"jquery[@-](\d+\.\d+(?:\.\d+)?)",
            r"jquery.*?(\d+\.\d+\.\d+)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return ""
    except Exception:
        return ""


def _jquery_from_code(code_text):
    try:
        if not code_text:
            return ""
        text = str(code_text)
        patterns = [
            r"jQuery\s+v(\d+\.\d+(?:\.\d+)?)",
            r"jQuery\s+JavaScript\s+Library\s+v?(\d+\.\d+(?:\.\d+)?)",
            r"jquery\s+version\s*[:=]\s*['\"]?(\d+\.\d+(?:\.\d+)?)",
            r"jQuery\s+version\s*[:=]\s*['\"]?(\d+\.\d+(?:\.\d+)?)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return ""
    except Exception:
        return ""


def _response_text(response):
    try:
        text = getattr(response, "text", "")
        if text is None:
            return ""
        if isinstance(text, str):
            return text
        try:
            return str(text)
        except Exception:
            return ""
    except Exception:
        return ""


def _response_status(response):
    try:
        status = getattr(response, "status_code", None)
        if status is None:
            status = getattr(response, "status", None)
        if status is None:
            return None
        return int(status)
    except Exception:
        return None


def _find_jquery(page_text, base_url):
    try:
        script_sources = []
        try:
            found = re.findall(r"<script[^>]+?\bsrc\s*=\s*(?:\"([^\"]+)\"|'([^']+)'|([^\s>]+))", page_text, re.IGNORECASE)
            for entry in found:
                try:
                    for group in entry:
                        if group:
                            script_sources.append(str(group).strip())
                            break
                except Exception:
                    continue
        except Exception:
            script_sources = []
        for source in script_sources:
            version = _jquery_from_url(source)
            if version:
                return version
        for source in script_sources:
            try:
                script_url = urljoin(base_url, source)
            except Exception:
                script_url = source
            try:
                script_response = _do_get(script_url, 8)
            except Exception:
                continue
            try:
                script_text = _response_text(script_response)
            except Exception:
                continue
            version = _jquery_from_code(script_text)
            if version:
                return version
            version = _jquery_from_url(script_url)
            if version:
                return version
        version = _jquery_from_code(page_text)
        if version:
            return version
        return ""
    except Exception:
        return ""


def check_software(url):
    result = {
        "php_version": "",
        "php_end_of_life": False,
        "php_end_date": "",
        "server_version": "",
        "jquery_version": "",
        "jquery_old": False,
        "default_pages": [],
        "xmlrpc_enabled": False,
        "error": None,
    }
    try:
        if url is None or not isinstance(url, str) or not url.strip():
            result["error"] = "Invalid URL"
            return result
        request_url = url.strip()
        if "://" not in request_url:
            request_url = "https://" + request_url
        try:
            response = _do_get(request_url, 10)
        except Exception as exc:
            try:
                message = str(exc).strip()
            except Exception:
                message = ""
            if not message:
                try:
                    message = exc.__class__.__name__
                except Exception:
                    message = "Fetch failed"
            result["error"] = message[:200]
            return result
        if response is None:
            result["error"] = "No response"
            return result
        headers = {}
        try:
            headers = getattr(response, "headers", {}) or {}
        except Exception:
            headers = {}
        php_version = _extract_php_version(headers)
        result["php_version"] = php_version
        php_eol, php_eol_date = _php_end_of_life(php_version)
        result["php_end_of_life"] = bool(php_eol)
        result["php_end_date"] = php_eol_date
        result["server_version"] = _extract_server_version(headers)
        page_text = _response_text(response)
        base_url = request_url
        try:
            response_url = getattr(response, "url", None)
            if response_url and isinstance(response_url, str):
                base_url = response_url
        except Exception:
            base_url = request_url
        jquery_version = _find_jquery(page_text, base_url)
        result["jquery_version"] = jquery_version
        result["jquery_old"] = bool(_is_old_jquery(jquery_version))
        default_pages = []
        for path in ("/hello-world/", "/sample-page/"):
            try:
                candidate = urljoin(request_url, path)
            except Exception:
                continue
            try:
                candidate_response = _do_get(candidate, 8)
            except Exception:
                continue
            try:
                if _response_status(candidate_response) == 200:
                    default_pages.append(candidate)
            except Exception:
                continue
        result["default_pages"] = default_pages
        xmlrpc_enabled = False
        try:
            xmlrpc_url = urljoin(request_url, "/xmlrpc.php")
            xmlrpc_response = _do_get(xmlrpc_url, 8)
            xmlrpc_text = _response_text(xmlrpc_response)
            if xmlrpc_text and "accepts post requests only" in xmlrpc_text.lower():
                xmlrpc_enabled = True
        except Exception:
            xmlrpc_enabled = False
        result["xmlrpc_enabled"] = bool(xmlrpc_enabled)
        result["error"] = None
        return result
    except Exception as exc:
        try:
            message = str(exc).strip()
        except Exception:
            message = ""
        if not message:
            try:
                message = exc.__class__.__name__
            except Exception:
                message = "Error"
        result["error"] = message[:200]
        return result
