import re
import warnings

import requests

from netguard import BlockedAddress, safe_get, safe_head

try:
    import urllib3

    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except Exception:
    pass

warnings.filterwarnings("ignore")

WALL_PHRASES = [
    "just a moment",
    "verify you are human",
    "verifying you are human",
    "checking your browser",
    "attention required",
    "are you a robot",
    "i am not a robot",
    "unusual traffic",
    "access denied",
    "captcha",
    "px-captcha",
    "ddos protection",
    "please enable javascript and cookies",
    "request blocked",
    "bot detection",
]


def _visible_text(page):
    if not page:
        return ""
    try:
        text = page
        text = re.sub(
            r"<!--.*?-->",
            " ",
            text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        text = re.sub(
            r"<(script|style|noscript)\b[^>]*>.*?</\1\s*>",
            " ",
            text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        text = re.sub(
            r"<(script|style|noscript)\b[^>]*>.*",
            " ",
            text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        text = re.sub(r"<[^>]+>", " ", text)
        return text
    except Exception:
        return page


def check_bot_wall(url):
    try:
        if url is None or not str(url).strip():
            return {
                "detected": False,
                "reason": "",
                "http_status": 0,
                "error": "empty url",
            }

        target = str(url).strip()
        if "://" not in target:
            target = "https://" + target

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        }

        try:
            warnings.filterwarnings("ignore")
            response = safe_get(
                target,
                headers=headers,
                timeout=12,
                allow_redirects=True,
                verify=False,
            )
        except BlockedAddress:
            return {
                "detected": False,
                "reason": "",
                "http_status": 0,
                "error": "blocked: private or local address",
            }
        except Exception as exc:
            message = str(exc).strip()
            if not message:
                message = type(exc).__name__
            message = message[:200]
            return {
                "detected": False,
                "reason": "",
                "http_status": 0,
                "error": message,
            }

        try:
            status = int(response.status_code)
        except Exception:
            status = 0

        try:
            page = response.text or ""
        except Exception:
            page = ""

        matched = None
        visible_text = _visible_text(page)

        if status in (403, 429, 503):
            excerpt = visible_text[:30000].lower()
            for phrase in WALL_PHRASES:
                if phrase in excerpt:
                    matched = phrase
                    break
        elif status == 200:
            if len(visible_text) < 1500:
                lowered = visible_text.lower()
                for phrase in WALL_PHRASES:
                    if phrase in lowered:
                        matched = phrase
                        break

        if matched is not None:
            return {
                "detected": True,
                "reason": 'status ' + str(status) + ' and the page says "' + matched + '"',
                "http_status": status,
                "error": None,
            }

        return {
            "detected": False,
            "reason": "",
            "http_status": status,
            "error": None,
        }
    except BlockedAddress:
        return {
            "detected": False,
            "reason": "",
            "http_status": 0,
            "error": "blocked: private or local address",
        }
    except Exception as exc:
        try:
            message = str(exc).strip()
            if not message:
                message = type(exc).__name__
            message = message[:200]
        except Exception:
            message = "unknown error"
        return {
            "detected": False,
            "reason": "",
            "http_status": 0,
            "error": message,
        }
