import json
import re
import html
import time
import warnings
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

import requests

try:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except Exception:
    pass

try:
    warnings.filterwarnings("ignore", category=UserWarning)
except Exception:
    pass

from netguard import safe_get, safe_head
from ember_client import call_ember, parse_json_reply

__all__ = ["read_extra"]

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def _short_error(value):
    try:
        text = str(value).strip()
    except Exception:
        text = "error"
    if not text:
        text = "error"
    return text[:200]


def _to_float(value):
    try:
        if value is None:
            return 0.0
        if isinstance(value, bool):
            return float(int(value))
        result = float(value)
        if result != result or result in (float("inf"), float("-inf")):
            return 0.0
        return result
    except Exception:
        return 0.0


def _response_text(response):
    try:
        if response is None:
            return ""
        if isinstance(response, str):
            return response
        if isinstance(response, (bytes, bytearray)):
            try:
                return bytes(response).decode("utf-8", "ignore")
            except Exception:
                return ""
        text = getattr(response, "text", None)
        if isinstance(text, str):
            return text
        if isinstance(text, (bytes, bytearray)):
            try:
                return bytes(text).decode("utf-8", "ignore")
            except Exception:
                return ""
        content = getattr(response, "content", None)
        if isinstance(content, (bytes, bytearray)):
            try:
                return bytes(content).decode("utf-8", "ignore")
            except Exception:
                return ""
        if isinstance(content, str):
            return content
        if text is not None:
            try:
                return str(text)
            except Exception:
                return ""
        return ""
    except Exception:
        return ""


def _extract_title(html_text):
    try:
        if not html_text:
            return ""
        match = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.IGNORECASE | re.DOTALL)
        if not match:
            return ""
        raw = match.group(1)
        raw = re.sub(r"<[^>]+>", " ", raw)
        raw = html.unescape(raw)
        return " ".join(raw.split()).strip()
    except Exception:
        return ""


class _VisibleTextParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        try:
            name = str(tag).lower()
            if name in ("script", "style", "noscript", "template", "head"):
                self._skip += 1
        except Exception:
            pass

    def handle_endtag(self, tag):
        try:
            name = str(tag).lower()
            if name in ("script", "style", "noscript", "template", "head") and self._skip > 0:
                self._skip -= 1
        except Exception:
            pass

    def handle_data(self, data):
        try:
            if self._skip == 0 and data:
                self.parts.append(data)
        except Exception:
            pass


def _visible_text(html_text):
    try:
        if not html_text:
            return ""
        parser = _VisibleTextParser()
        try:
            parser.feed(html_text)
            parts = parser.parts
        except Exception:
            parts = []
        if parts:
            text = " ".join(" ".join(parts).split())
            return text[:8000]
        stripped = re.sub(r"<script[^>]*>.*?</script>", " ", html_text, flags=re.IGNORECASE | re.DOTALL)
        stripped = re.sub(r"<style[^>]*>.*?</style>", " ", stripped, flags=re.IGNORECASE | re.DOTALL)
        stripped = re.sub(r"<[^>]+>", " ", stripped)
        stripped = html.unescape(stripped)
        return " ".join(stripped.split())[:8000]
    except Exception:
        return ""


def _fetch_title(url):
    try:
        response = safe_get(url, headers=_HEADERS, timeout=8, verify=False)
        html_text = _response_text(response)
        return _extract_title(html_text)
    except Exception:
        return ""


def _fetch_visible_text(url):
    try:
        response = safe_get(url, headers=_HEADERS, timeout=10, verify=False)
        html_text = _response_text(response)
        return _visible_text(html_text)
    except Exception:
        return ""


def _parse_model_json(text):
    try:
        if text is None:
            return None
        if not isinstance(text, str):
            text = str(text)
        if not text.strip():
            return None
        result = None
        try:
            result = parse_json_reply(text)
        except Exception:
            result = None
        if result is not None:
            if isinstance(result, tuple) and len(result) >= 1:
                result = result[0]
            if isinstance(result, (dict, list)):
                return result
            if isinstance(result, str):
                try:
                    return json.loads(result)
                except Exception:
                    pass
            elif isinstance(result, (int, float, bool)):
                return result
        stripped = text.strip()
        if stripped.startswith("```"):
            stripped = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", stripped)
            stripped = re.sub(r"\s*```$", "", stripped).strip()
        try:
            return json.loads(stripped)
        except Exception:
            pass
        start_list = stripped.find("[")
        start_obj = stripped.find("{")
        starts = [pos for pos in (start_list, start_obj) if pos != -1]
        if not starts:
            return None
        start = min(starts)
        end_list = stripped.rfind("]")
        end_obj = stripped.rfind("}")
        ends = [pos for pos in (end_list, end_obj) if pos != -1]
        if not ends:
            return None
        end = max(ends)
        if end <= start:
            return None
        try:
            return json.loads(stripped[start:end + 1])
        except Exception:
            return None
    except Exception:
        return None


def _call_model(prompt, purpose, audit_id):
    try:
        result = call_ember(prompt, purpose=purpose, effort="low", audit_id=audit_id)
    except Exception as exc:
        return None, 0.0, 0.0, _short_error(exc), False, ""
    try:
        if not isinstance(result, dict):
            return None, 0.0, 0.0, "model call failed", False, ""
        cost = _to_float(result.get("estimated_cost_usd"))
        elapsed = _to_float(result.get("elapsed_seconds"))
        if not result.get("ok"):
            err = result.get("error") or "model call failed"
            return result, cost, elapsed, _short_error(err), False, ""
        text = result.get("text") or ""
        if not isinstance(text, str):
            text = str(text)
        return result, cost, elapsed, None, True, text
    except Exception as exc:
        return None, 0.0, 0.0, _short_error(exc), False, ""


def _clean_candidates(raw):
    try:
        items = []
        if isinstance(raw, (list, tuple)):
            for item in raw:
                if isinstance(item, str):
                    value = item.strip()
                    if value:
                        items.append(value)
                elif item is not None:
                    try:
                        value = str(item).strip()
                    except Exception:
                        value = ""
                    if value:
                        items.append(value)
        elif isinstance(raw, str):
            value = raw.strip()
            if value:
                items.append(value)
        return items[:8]
    except Exception:
        return []


def _link_count(raw):
    try:
        if isinstance(raw, bool):
            return int(raw)
        if isinstance(raw, int):
            return raw
        if isinstance(raw, (list, tuple, set, dict)):
            return len(raw)
        if isinstance(raw, str):
            text = raw.strip()
            if text.isdigit():
                return int(text)
            return 0
        return 0
    except Exception:
        return 0


def _normalize_ws(text):
    try:
        return " ".join(str(text).lower().split())
    except Exception:
        return ""


def _stale_job(candidates, audit_id):
    stale = []
    try:
        if not candidates:
            return stale, 0, 0.0, 0.0, None
        titles = []
        for cand in candidates:
            titles.append(_fetch_title(cand))
        lines = []
        for index, cand in enumerate(candidates):
            number = index + 1
            title = titles[index] if index < len(titles) else ""
            lines.append(str(number) + ". " + str(cand) + " | Title: " + str(title))
        prompt = "\n".join([
            "Judge whether these pages look like stale leftovers a visitor should not find.",
            "Stale means past promotions, default or template pages, tests and drafts.",
            "Data: numbered addresses and titles:",
            "\n".join(lines),
            "Answer with only a JSON list of objects with \"number\" and \"reason\" for the pages that look like leftovers a visitor should not find.",
            "Only use numbers from the list above. Do not add any other text.",
        ])
        _result, cost, elapsed, error, ok, text = _call_model(prompt, "stale_pages", audit_id)
        if not ok:
            return stale, 1, cost, elapsed, error
        parsed = _parse_model_json(text)
        items = None
        if isinstance(parsed, list):
            items = parsed
        elif isinstance(parsed, dict):
            for key in ("stale", "items", "results", "pages", "data"):
                if isinstance(parsed.get(key), list):
                    items = parsed.get(key)
                    break
            if items is None and "number" in parsed:
                items = [parsed]
        if items is None:
            return stale, 1, cost, elapsed, "invalid stale_pages response"
        seen = set()
        for entry in items:
            try:
                if not isinstance(entry, dict):
                    continue
                num_raw = entry.get("number")
                number = None
                if isinstance(num_raw, bool):
                    continue
                if isinstance(num_raw, int):
                    number = num_raw
                elif isinstance(num_raw, float):
                    if num_raw == int(num_raw):
                        number = int(num_raw)
                elif isinstance(num_raw, str):
                    stripped_num = num_raw.strip()
                    if stripped_num.isdigit() or (stripped_num.startswith("-") and stripped_num[1:].isdigit()):
                        number = int(stripped_num)
                if number is None:
                    continue
                if number < 1 or number > len(candidates):
                    continue
                if number in seen:
                    continue
                reason_raw = entry.get("reason")
                reason = reason_raw.strip() if isinstance(reason_raw, str) else ""
                if not reason:
                    continue
                seen.add(number)
                stale.append({"url": candidates[number - 1], "reason": reason})
            except Exception:
                continue
        return stale, 1, cost, elapsed, None
    except Exception as exc:
        return stale, 0, 0.0, 0.0, _short_error(exc)


def _language_job(lang_url, lang_code, audit_id):
    language = {
        "found": bool(lang_url),
        "url": lang_url or "",
        "code": lang_code or "",
        "share_not_translated": None,
        "examples": [],
    }
    try:
        if not lang_url:
            language["found"] = False
            return language, 0, 0.0, 0.0, None
        text = _fetch_visible_text(lang_url)
        if not text:
            return language, 0, 0.0, 0.0, None
        prompt = "\n".join([
            "Judge whether this page is written in the expected language.",
            "Expected language code: " + str(lang_code),
            "Data: page text:",
            text,
            "Task: estimate the share of the text that is still in another language. Brand and product names are not counted as untranslated.",
            "Answer with only a JSON object with \"share_not_translated\" (a number from 0 to 1) and \"examples\" (at most 4 short passages copied exactly from the text that are not in the expected language).",
            "Do not add any other text.",
        ])
        _result, cost, elapsed, error, ok, model_text = _call_model(prompt, "language_edition", audit_id)
        if not ok:
            return language, 1, cost, elapsed, error
        parsed = _parse_model_json(model_text)
        if not isinstance(parsed, dict):
            return language, 1, cost, elapsed, "invalid language_edition response"
        share_raw = parsed.get("share_not_translated")
        share = None
        if isinstance(share_raw, bool):
            share = None
        elif isinstance(share_raw, (int, float)):
            value = float(share_raw)
            if 0.0 <= value <= 1.0:
                share = value
        elif isinstance(share_raw, str):
            try:
                value = float(share_raw.strip())
                if 0.0 <= value <= 1.0:
                    share = value
            except Exception:
                share = None
        language["share_not_translated"] = share
        examples_raw = parsed.get("examples")
        examples = []
        if isinstance(examples_raw, list):
            normalized_text = _normalize_ws(text)
            for item in examples_raw:
                if len(examples) >= 4:
                    break
                if not isinstance(item, str):
                    continue
                example = item.strip()
                if not example:
                    continue
                normalized_example = _normalize_ws(example)
                if not normalized_example:
                    continue
                if normalized_example in normalized_text:
                    examples.append(example)
        language["examples"] = examples[:4]
        return language, 1, cost, elapsed, None
    except Exception as exc:
        return language, 0, 0.0, 0.0, _short_error(exc)


def _not_found_job(nf_text, nf_links, nf_status, audit_id):
    result = {"judged": False, "helpful": None, "reason": ""}
    try:
        if nf_text is None or not str(nf_text).strip():
            return result, 0, 0.0, 0.0, None
        text_str = str(nf_text)
        display_text = text_str[:12000]
        count = _link_count(nf_links)
        status_part = ""
        try:
            if nf_status is not None and str(nf_status).strip() != "":
                status_part = "Status: " + str(nf_status) + "\n"
        except Exception:
            status_part = ""
        prompt = "\n".join([
            "Judge whether this not-found page is helpful.",
            status_part + "Data: number of links on the page: " + str(count),
            "Page text:",
            display_text,
            "Helpful means the page tells the visitor plainly the page is missing and offers a way on, such as navigation, search or links to the main sections.",
            "Answer with only a JSON object with \"helpful\" (true when helpful, false otherwise) and \"reason\" (one plain sentence).",
            "Do not add any other text.",
        ])
        _result, cost, elapsed, error, ok, model_text = _call_model(prompt, "not_found_page", audit_id)
        if not ok:
            return result, 1, cost, elapsed, error
        parsed = _parse_model_json(model_text)
        if not isinstance(parsed, dict):
            return result, 1, cost, elapsed, "invalid not_found_page response"
        helpful_raw = parsed.get("helpful")
        helpful = None
        if isinstance(helpful_raw, bool):
            helpful = helpful_raw
        elif isinstance(helpful_raw, int) and helpful_raw in (0, 1):
            helpful = bool(helpful_raw)
        elif isinstance(helpful_raw, str):
            lowered = helpful_raw.strip().lower()
            if lowered == "true":
                helpful = True
            elif lowered == "false":
                helpful = False
        reason_raw = parsed.get("reason")
        reason = reason_raw.strip() if isinstance(reason_raw, str) else ""
        if helpful is None:
            return result, 1, cost, elapsed, "invalid not_found_page response"
        result["judged"] = True
        result["helpful"] = helpful
        result["reason"] = reason
        return result, 1, cost, elapsed, None
    except Exception as exc:
        return result, 0, 0.0, 0.0, _short_error(exc)


def read_extra(url, sitewide, audit_id=""):
    stale = []
    language = {"found": False, "url": "", "code": "", "share_not_translated": None, "examples": []}
    not_found = {"judged": False, "helpful": None, "reason": ""}
    calls = 0
    estimated_cost_usd = 0.0
    elapsed_seconds = 0.0
    error = None
    try:
        start_time = time.monotonic()
        if not isinstance(sitewide, dict):
            sitewide = {}
        sitemap = sitewide.get("sitemap")
        if not isinstance(sitemap, dict):
            sitemap = {}
        candidates = _clean_candidates(sitemap.get("stale_candidates"))
        language_link = sitewide.get("language_link")
        if not isinstance(language_link, dict):
            language_link = {}
        lang_url_raw = language_link.get("url")
        lang_code_raw = language_link.get("code")
        lang_url = lang_url_raw.strip() if isinstance(lang_url_raw, str) else (str(lang_url_raw).strip() if lang_url_raw is not None else "")
        lang_code = lang_code_raw.strip() if isinstance(lang_code_raw, str) else (str(lang_code_raw).strip() if lang_code_raw is not None else "")
        language = {"found": bool(lang_url), "url": lang_url, "code": lang_code, "share_not_translated": None, "examples": []}
        not_found_input = sitewide.get("not_found")
        if not isinstance(not_found_input, dict):
            not_found_input = {}
        nf_text_raw = not_found_input.get("text")
        nf_text = nf_text_raw if isinstance(nf_text_raw, str) else (str(nf_text_raw) if nf_text_raw is not None else "")
        nf_links = not_found_input.get("links")
        nf_status = not_found_input.get("status")
        jobs = {}
        errors = []
        total_calls = 0
        total_cost = 0.0
        total_elapsed = 0.0
        need_stale = bool(candidates)
        need_language = bool(lang_url)
        need_not_found = bool(nf_text.strip())
        if not (need_stale or need_language or need_not_found):
            return {
                "stale": [],
                "language": language,
                "not_found": not_found,
                "calls": 0,
                "estimated_cost_usd": 0.0,
                "elapsed_seconds": 0.0,
                "error": None,
            }
        try:
            with ThreadPoolExecutor(max_workers=3) as executor:
                futures = {}
                if need_stale:
                    futures["stale"] = executor.submit(_stale_job, candidates, audit_id)
                if need_language:
                    futures["language"] = executor.submit(_language_job, lang_url, lang_code, audit_id)
                if need_not_found:
                    futures["not_found"] = executor.submit(_not_found_job, nf_text, nf_links, nf_status, audit_id)
                for name, future in futures.items():
                    try:
                        outcome = future.result()
                    except Exception as exc:
                        errors.append(_short_error(exc))
                        continue
                    try:
                        if name == "stale":
                            stale_value, c_value, cost_value, elapsed_value, err_value = outcome
                            stale = stale_value if isinstance(stale_value, list) else []
                        elif name == "language":
                            lang_value, c_value, cost_value, elapsed_value, err_value = outcome
                            if isinstance(lang_value, dict):
                                language = lang_value
                        elif name == "not_found":
                            nf_value, c_value, cost_value, elapsed_value, err_value = outcome
                            if isinstance(nf_value, dict):
                                not_found = nf_value
                        total_calls += int(c_value) if isinstance(c_value, int) else 0
                        total_cost += _to_float(cost_value)
                        total_elapsed += _to_float(elapsed_value)
                        if err_value:
                            errors.append(_short_error(err_value))
                    except Exception as exc:
                        errors.append(_short_error(exc))
        except Exception as exc:
            errors.append(_short_error(exc))
        calls = int(total_calls)
        estimated_cost_usd = float(total_cost)
        elapsed_seconds = float(total_elapsed)
        if errors:
            error = _short_error(errors[0])
        else:
            error = None
        if not isinstance(stale, list):
            stale = []
        if not isinstance(language, dict):
            language = {"found": False, "url": lang_url, "code": lang_code, "share_not_translated": None, "examples": []}
        if not isinstance(not_found, dict):
            not_found = {"judged": False, "helpful": None, "reason": ""}
        return {
            "stale": stale,
            "language": language,
            "not_found": not_found,
            "calls": calls,
            "estimated_cost_usd": float(estimated_cost_usd),
            "elapsed_seconds": float(elapsed_seconds),
            "error": error,
        }
    except Exception as exc:
        try:
            return {
                "stale": stale if isinstance(stale, list) else [],
                "language": language if isinstance(language, dict) else {"found": False, "url": "", "code": "", "share_not_translated": None, "examples": []},
                "not_found": not_found if isinstance(not_found, dict) else {"judged": False, "helpful": None, "reason": ""},
                "calls": int(calls) if isinstance(calls, int) else 0,
                "estimated_cost_usd": float(estimated_cost_usd) if isinstance(estimated_cost_usd, (int, float)) else 0.0,
                "elapsed_seconds": float(elapsed_seconds) if isinstance(elapsed_seconds, (int, float)) else 0.0,
                "error": _short_error(exc),
            }
        except Exception:
            return {
                "stale": [],
                "language": {"found": False, "url": "", "code": "", "share_not_translated": None, "examples": []},
                "not_found": {"judged": False, "helpful": None, "reason": ""},
                "calls": 0,
                "estimated_cost_usd": 0.0,
                "elapsed_seconds": 0.0,
                "error": "error",
            }
