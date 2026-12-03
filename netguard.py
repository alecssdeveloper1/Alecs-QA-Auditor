import asyncio
import inspect
import threading
import time
import urllib.parse

import requests
from url_guard import check_url


class BlockedAddress(requests.exceptions.RequestException):
    pass


_cache = {}
_cache_lock = threading.Lock()
_blocked_total = 0
_blocked_lock = threading.Lock()

_REDIRECT_STATUSES = (301, 302, 303, 307, 308)
_ALLOWED_SCHEMES = ("data", "blob", "about")


def _increment_blocked():
    global _blocked_total
    try:
        with _blocked_lock:
            _blocked_total += 1
    except Exception:
        pass


def _extract_url(route, request):
    try:
        candidates = []
        if request is not None:
            candidates.append(request)
        if route is not None:
            try:
                candidates.append(getattr(route, "request", None))
            except Exception:
                pass
            candidates.append(route)
        for cand in candidates:
            if cand is None:
                continue
            if isinstance(cand, str):
                return cand
            try:
                url_value = getattr(cand, "url", None)
            except Exception:
                continue
            if isinstance(url_value, str) and url_value:
                return url_value
            if callable(url_value):
                try:
                    produced = url_value()
                except Exception:
                    produced = None
                if isinstance(produced, str) and produced:
                    return produced
        return ""
    except Exception:
        return ""


async def _route_continue_async(route):
    method = None
    try:
        method = getattr(route, "continue_", None)
    except Exception:
        method = None
    if not callable(method):
        try:
            method = getattr(route, "continue", None)
        except Exception:
            method = None
    if callable(method):
        result = method()
        if inspect.isawaitable(result):
            await result


async def _route_abort_async(route):
    method = None
    try:
        method = getattr(route, "abort", None)
    except Exception:
        method = None
    if callable(method):
        result = method()
        if inspect.isawaitable(result):
            await result


def _route_continue_sync(route):
    method = None
    try:
        method = getattr(route, "continue_", None)
    except Exception:
        method = None
    if not callable(method):
        try:
            method = getattr(route, "continue", None)
        except Exception:
            method = None
    if callable(method):
        result = method()
        if inspect.isawaitable(result):
            try:
                result.close()
            except Exception:
                pass


def _route_abort_sync(route):
    method = None
    try:
        method = getattr(route, "abort", None)
    except Exception:
        method = None
    if callable(method):
        result = method()
        if inspect.isawaitable(result):
            try:
                result.close()
            except Exception:
                pass


def is_allowed(url):
    try:
        if not isinstance(url, str):
            return False
        try:
            parsed = urllib.parse.urlparse(url)
        except Exception:
            return False
        try:
            scheme = (parsed.scheme or "").lower()
        except Exception:
            return False
        if scheme in _ALLOWED_SCHEMES:
            return True
        if scheme not in ("http", "https"):
            return False
        try:
            host = parsed.hostname
        except Exception:
            host = None
        host_key = ""
        is_local = False
        if host is not None:
            try:
                host_key = str(host).lower()
            except Exception:
                host_key = ""
            if host_key == "localhost" or host_key.startswith("127."):
                is_local = True
        if not is_local and host is not None:
            try:
                now = time.monotonic()
                with _cache_lock:
                    entry = _cache.get(host_key)
                    if entry is not None:
                        expiry, cached = entry
                        if now < expiry:
                            return bool(cached)
                        _cache.pop(host_key, None)
            except Exception:
                pass
        try:
            result = check_url(url)
        except Exception:
            return False
        try:
            if isinstance(result, (tuple, list)):
                allowed = bool(result[0]) if len(result) > 0 else False
            else:
                allowed = bool(result)
        except Exception:
            return False
        if not is_local and host is not None:
            try:
                expiry = time.monotonic() + 300
                with _cache_lock:
                    _cache[host_key] = (expiry, bool(allowed))
            except Exception:
                pass
        return bool(allowed)
    except Exception:
        return False


def safe_request(method, url, max_redirects=5, **options):
    try:
        options.pop("allow_redirects", None)
    except Exception:
        pass
    try:
        if options.get("timeout") is None:
            options["timeout"] = 15
    except Exception:
        try:
            options["timeout"] = 15
        except Exception:
            pass
    try:
        max_redirects = int(max_redirects)
    except Exception:
        max_redirects = 5
    if max_redirects < 0:
        max_redirects = 0
    current_method = method
    current_url = url
    redirects_done = 0
    response = None
    while True:
        try:
            allowed = is_allowed(current_url)
        except BlockedAddress:
            raise
        except Exception:
            allowed = False
        if not allowed:
            raise BlockedAddress("blocked: private or local address")
        response = requests.request(
            current_method, current_url, allow_redirects=False, **options
        )
        try:
            status = int(getattr(response, "status_code", 0))
        except Exception:
            status = 0
        location = None
        if status in _REDIRECT_STATUSES:
            try:
                headers = getattr(response, "headers", None)
                if headers is not None:
                    location = headers.get("Location")
                    if location is None:
                        location = headers.get("location")
            except Exception:
                location = None
        if status in _REDIRECT_STATUSES and location and redirects_done < max_redirects:
            redirects_done += 1
            try:
                method_upper = str(current_method).upper()
            except Exception:
                method_upper = ""
            if status == 303 or (
                status in (301, 302) and method_upper not in ("GET", "HEAD")
            ):
                current_method = "GET"
            try:
                current_url = urllib.parse.urljoin(str(current_url), str(location))
            except Exception:
                current_url = location
            continue
        break
    try:
        response.guard_redirects = int(redirects_done)
    except Exception:
        pass
    return response


def safe_get(url, **options):
    return safe_request("GET", url, **options)


def safe_head(url, **options):
    return safe_request("HEAD", url, **options)


async def guard_async_context(context):
    try:

        async def _handler(route, request=None):
            try:
                target_url = _extract_url(route, request)
                try:
                    allowed = await asyncio.to_thread(is_allowed, target_url)
                except BaseException:
                    _increment_blocked()
                    try:
                        await _route_abort_async(route)
                    except BaseException:
                        pass
                    return
                if allowed:
                    try:
                        await _route_continue_async(route)
                    except BaseException:
                        _increment_blocked()
                        try:
                            await _route_abort_async(route)
                        except BaseException:
                            pass
                else:
                    _increment_blocked()
                    try:
                        await _route_abort_async(route)
                    except BaseException:
                        pass
            except BaseException:
                try:
                    await _route_abort_async(route)
                except BaseException:
                    pass

        try:
            result = context.route("**/*", _handler)
            if inspect.isawaitable(result):
                await result
        except BaseException:
            pass
    except BaseException:
        pass
    return None


def guard_sync_context(context):
    try:

        def _handler(route, request=None):
            try:
                target_url = _extract_url(route, request)
                try:
                    allowed = is_allowed(target_url)
                except BaseException:
                    _increment_blocked()
                    try:
                        _route_abort_sync(route)
                    except BaseException:
                        pass
                    return
                if allowed:
                    try:
                        _route_continue_sync(route)
                    except BaseException:
                        _increment_blocked()
                        try:
                            _route_abort_sync(route)
                        except BaseException:
                            pass
                else:
                    _increment_blocked()
                    try:
                        _route_abort_sync(route)
                    except BaseException:
                        pass
            except BaseException:
                try:
                    _route_abort_sync(route)
                except BaseException:
                    pass

        try:
            context.route("**/*", _handler)
        except BaseException:
            pass
    except BaseException:
        pass
    return None


def blocked_count():
    try:
        with _blocked_lock:
            return int(_blocked_total)
    except Exception:
        return 0


def reset_blocked_count():
    global _blocked_total
    try:
        with _blocked_lock:
            _blocked_total = 0
    except Exception:
        pass
    return None
