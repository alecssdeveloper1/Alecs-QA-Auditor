import json
import secrets
import sys
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as _FuturesTimeoutError
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from checks_http import run_http_checks
from checks_render import run_render_checks
from checks_seo import run_seo_checks
from checks_trust import run_trust_checks
from checks_browser import run_browser_checks
from content_review import review_content, review_privacy_policy
from shopper import run_shopper
from pagespeed import run_pagespeed
from vision import judge_viewports
from findings import build_findings
from findings_extra import build_extra_findings, merge_findings
from report import write_report
from fixes import write_fix_patches
from verify import verify_report
from botwall import check_bot_wall
from evidence import capture_evidence
from evidence_cards import draw_cards
from crawl import crawl_site
from catalog import read_catalog
from sitewide import run_sitewide
from reading_extra import read_extra
from wordpress import check_wordpress
from findings_pro import build_pro_findings
from tls_check import check_tls
from software import check_software
from grade import compute_grade
from priority import pick_top_takes
from site_profile import classify_site, apply_site_type
from explorer import explore_site
from translate import translate_strings, collect_strings
from attribution import attribute_findings, count_sources


RUNS_DIR = Path(__file__).resolve().parent / "runs"
STEP_TIMEOUT_SECONDS = 300


def run_audit(url, pagespeed_timeout=20):
    _start_perf = time.perf_counter()
    _stage_a_start_perf = _start_perf
    _stage_b_start_perf = _start_perf
    _audit_id = ""
    _url = ""
    _run_dir = RUNS_DIR
    _facts = {}
    _reports = {"en": {"error": "not available"}, "ro": {"error": "not available"}}
    _step_seconds = {"measure": 0.0, "vision": 0.0, "report": 0.0, "verify": 0.0, "quiet_measure": 0.0, "translate": 0.0}
    _visual = []
    _fix_code = {}
    _evidence = {}
    _cards = {}
    _cards_result = {"cards": {}, "calls": 0, "estimated_cost_usd": 0.0}
    _cards_ro = {}
    _cards_ro_result = {"cards": {}, "calls": 0, "estimated_cost_usd": 0.0}
    _translate_result = {"map": {}, "calls": 0, "estimated_cost_usd": 0.0}
    _translations = {"ro": {}}
    _more_pages = {"links_found": 0, "pages": [], "calls": 0, "estimated_cost_usd": 0.0, "error": "not available"}
    _verify_default = {"ok": False, "faithful": False, "checked_claims": 0, "violations": [], "estimated_cost_usd": 0.0, "seconds": 0.0, "elapsed_seconds": 0.0}
    _verification = {"en": dict(_verify_default), "ro": dict(_verify_default)}
    _shopper_result = {"ran": False, "error": "not available"}
    _content_result = {}
    _privacy_result = {}
    _fut_shopper = None
    _shopper_executor = None
    _shopper_still_running = False
    _fut_crawl_early = None
    _crawl_executor = None
    _crawl_still_running = False
    _crawl_result = {"links_found": 0, "pages": [], "calls": 0, "estimated_cost_usd": 0.0, "error": "not available"}
    _catalog_result = {"error": "not available"}
    _sitewide_result = {"error": "not available"}
    _reading_result = {"error": "not available"}
    _wordpress_result = {"error": "not available"}
    _fut_catalog = None
    _catalog_executor = None
    _fut_wordpress = None
    _wordpress_executor = None
    _fut_sitewide_chain = None
    _sitewide_executor = None
    _takes_result = {"en": [], "ro": []}
    _pick_en_result = {}
    _pick_es_result = {}
    _site_profile = {"type": "business", "what_it_is": "", "visitor_goal": "Find out what the business offers and how to contact them.", "estimated_cost_usd": 0.0}
    _site_type = "business"
    _site_what = ""
    _site_goal = "Find out what the business offers and how to contact them."
    _sources = {"ember": 0, "code": 0}
    _explore_result = {}
    _exploration = {"ledger": [], "withdrawn": [], "home": {}, "pages_opened": 0}
    _fut_explore = None
    _explore_executor = None
    _explore_still_running = False
    try:
        try:
            _url = str(url).strip() if url is not None else ""
        except Exception:
            _url = ""
        if "://" not in _url:
            _url = "https://" + _url
        url = _url
        _audit_id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
        audit_id = _audit_id
        _run_dir = RUNS_DIR / audit_id
        run_dir = _run_dir
        try:
            run_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        _measure_start = time.perf_counter()
        _stage_a_start_perf = _measure_start
        _stage_b_start_perf = _measure_start
        _host = ""
        try:
            _host = urlparse(url).hostname or ""
            _host = str(_host).lower()
        except Exception:
            _host = ""
        _is_local = _host in ("127.0.0.1", "localhost")
        _http_result = {"error": "not available"}
        _render_result = {"error": "not available"}
        _pagespeed_result = {"error": "not available"}
        _bot_wall_result = {"error": "not available"}
        _seo_result = {"error": "not available"}
        _trust_result = {"error": "not available"}
        _browser_result = {"error": "not available"}
        _tls_result = {"error": "not available"}
        _software_result = {"error": "not available"}
        _is_demo = False
        try:
            _is_demo = "demo" in _host
        except Exception:
            _is_demo = False
        _shopper_executor = ThreadPoolExecutor(max_workers=1)
        _crawl_executor = ThreadPoolExecutor(max_workers=1)
        _explore_executor = ThreadPoolExecutor(max_workers=1)
        _executor = ThreadPoolExecutor(max_workers=9)
        try:
            _fut_http = _executor.submit(run_http_checks, url)
            _fut_render = None
            _fut_bot = _executor.submit(check_bot_wall, url)
            _fut_seo = _executor.submit(run_seo_checks, url)
            _fut_trust = _executor.submit(run_trust_checks, url)
            _fut_browser = _executor.submit(run_browser_checks, url)
            _fut_tls = _executor.submit(check_tls, url)
            _fut_software = None
            if not _is_demo:
                _fut_software = _executor.submit(check_software, url)
            _is_demo = False
            try:
                _is_demo = "demo" in _host
            except Exception:
                _is_demo = False
            def _run_catalog_guarded():
                try:
                    _bot_res = _fut_bot.result(timeout=STEP_TIMEOUT_SECONDS)
                except (_FuturesTimeoutError, TimeoutError):
                    _bot_res = {"detected": False, "reason": "", "http_status": 0, "error": "stopped after 300 seconds"}
                except Exception as _exc:
                    _bot_res = {"detected": False, "reason": "", "http_status": 0, "error": str(_exc)}
                try:
                    _bot_det = isinstance(_bot_res, dict) and _bot_res.get("detected") is True
                except Exception:
                    _bot_det = False
                if _bot_det:
                    return {"error": "bot wall detected"}
                if _is_demo:
                    return {"error": "demo host"}
                return read_catalog(url, audit_id, time_budget=STEP_TIMEOUT_SECONDS)
            def _run_wordpress_guarded():
                try:
                    _bot_res = _fut_bot.result(timeout=STEP_TIMEOUT_SECONDS)
                except (_FuturesTimeoutError, TimeoutError):
                    _bot_res = {"detected": False, "reason": "", "http_status": 0, "error": "stopped after 300 seconds"}
                except Exception as _exc:
                    _bot_res = {"detected": False, "reason": "", "http_status": 0, "error": str(_exc)}
                try:
                    _bot_det = isinstance(_bot_res, dict) and _bot_res.get("detected") is True
                except Exception:
                    _bot_det = False
                if _bot_det:
                    return {"error": "bot wall detected"}
                return check_wordpress(url)
            def _run_sitewide_chain_guarded():
                try:
                    _bot_res = _fut_bot.result(timeout=STEP_TIMEOUT_SECONDS)
                except (_FuturesTimeoutError, TimeoutError):
                    _bot_res = {"detected": False, "reason": "", "http_status": 0, "error": "stopped after 300 seconds"}
                except Exception as _exc:
                    _bot_res = {"detected": False, "reason": "", "http_status": 0, "error": str(_exc)}
                try:
                    _bot_det = isinstance(_bot_res, dict) and _bot_res.get("detected") is True
                except Exception:
                    _bot_det = False
                if _bot_det:
                    return {"sitewide": {"error": "bot wall detected"}, "reading": {"error": "bot wall detected"}}
                if _is_demo:
                    return {"sitewide": {"error": "demo host"}, "reading": {"error": "demo host"}}
                _sw_res = run_sitewide(url, time_budget=STEP_TIMEOUT_SECONDS)
                _rd_res = read_extra(url, _sw_res, audit_id)
                return {"sitewide": _sw_res, "reading": _rd_res}
            _catalog_executor = ThreadPoolExecutor(max_workers=1)
            _wordpress_executor = ThreadPoolExecutor(max_workers=1)
            _sitewide_executor = ThreadPoolExecutor(max_workers=1)
            _fut_catalog = _catalog_executor.submit(_run_catalog_guarded)
            _fut_wordpress = _wordpress_executor.submit(_run_wordpress_guarded)
            _fut_sitewide_chain = _sitewide_executor.submit(_run_sitewide_chain_guarded)
            _fut_ps = None
            if not _is_local:
                _fut_ps = _executor.submit(run_pagespeed, url, pagespeed_timeout)
            _browser_gate_done = False
            try:
                _browser_gate_result = _fut_browser.result(timeout=STEP_TIMEOUT_SECONDS)
                _browser_gate_done = True
            except Exception:
                pass
            _site_profile = {"type": "business", "what_it_is": "", "visitor_goal": "Find out what the business offers and how to contact them.", "estimated_cost_usd": 0.0}
            _site_type = "business"
            _site_what = ""
            _site_goal = _site_profile["visitor_goal"]
            try:
                _profile_browser = _fut_browser.result(timeout=STEP_TIMEOUT_SECONDS)
                _profile_seo = None
                try:
                    _profile_seo = _fut_seo.result(timeout=STEP_TIMEOUT_SECONDS)
                except Exception:
                    _profile_seo = None
                def _profile_find(_src, _keys):
                    try:
                        _stack = [_src]
                        _seen = set()
                        while _stack:
                            _obj = _stack.pop()
                            if id(_obj) in _seen:
                                continue
                            if isinstance(_obj, (dict, list)):
                                _seen.add(id(_obj))
                            if isinstance(_obj, dict):
                                for _k in _keys:
                                    _v = _obj.get(_k)
                                    if isinstance(_v, str) and _v.strip():
                                        return _v.strip()
                                for _v in _obj.values():
                                    if isinstance(_v, (dict, list)):
                                        _stack.append(_v)
                            elif isinstance(_obj, list):
                                for _v in _obj:
                                    if isinstance(_v, (dict, list)):
                                        _stack.append(_v)
                    except Exception:
                        pass
                    return ""
                _profile_title = _profile_find(_profile_seo, ("title", "page_title", "meta_title", "og_title"))
                if not _profile_title:
                    _profile_title = _profile_find(_profile_browser, ("title", "page_title", "meta_title", "og_title"))
                _profile_desc = _profile_find(_profile_seo, ("description", "meta_description", "search_description", "desc", "og_description"))
                if not _profile_desc:
                    _profile_desc = _profile_find(_profile_browser, ("description", "meta_description", "search_description", "og_description"))
                _profile_text = ""
                if isinstance(_profile_browser, dict):
                    _pv = _profile_browser.get("page_text")
                    if isinstance(_pv, str):
                        _profile_text = _pv
                    elif _pv is not None:
                        _profile_text = str(_pv)
                if not _profile_text:
                    _profile_text = _profile_find(_profile_browser, ("visible_text", "visible_page_text"))
                _profile_executor = ThreadPoolExecutor(max_workers=1)
                try:
                    _fut_profile = _profile_executor.submit(classify_site, url, _profile_title, _profile_desc, _profile_text, audit_id)
                    _profile_result = _fut_profile.result(timeout=STEP_TIMEOUT_SECONDS)
                finally:
                    try:
                        _profile_executor.shutdown(wait=False)
                    except Exception:
                        pass
                if not isinstance(_profile_result, dict):
                    raise TypeError("site profile unavailable")
                _site_profile = {
                    "type": _profile_result.get("type") or "business",
                    "what_it_is": _profile_result.get("what_it_is") or "",
                    "visitor_goal": _profile_result.get("visitor_goal") or "Find out what the business offers and how to contact them.",
                    "estimated_cost_usd": _profile_result.get("estimated_cost_usd") if _profile_result.get("estimated_cost_usd") is not None else 0.0,
                }
                _site_type = _site_profile["type"]
                _site_what = _site_profile["what_it_is"]
                _site_goal = _site_profile["visitor_goal"]
            except Exception:
                _site_profile = {"type": "business", "what_it_is": "", "visitor_goal": "Find out what the business offers and how to contact them.", "estimated_cost_usd": 0.0}
                _site_type = "business"
                _site_what = ""
                _site_goal = _site_profile["visitor_goal"]
            _stage_b_start_perf = time.perf_counter()
            _step_seconds["quiet_measure"] = float(_stage_b_start_perf - _stage_a_start_perf)
            _fut_render = _executor.submit(run_render_checks, url, run_dir)
            def _run_explore_guarded():
                try:
                    _bot_res = _fut_bot.result(timeout=STEP_TIMEOUT_SECONDS)
                except (_FuturesTimeoutError, TimeoutError):
                    _bot_res = {"detected": False, "reason": "", "http_status": 0, "error": "stopped after 300 seconds"}
                except Exception as _exc:
                    _bot_res = {"detected": False, "reason": "", "http_status": 0, "error": str(_exc)}
                try:
                    _bot_det = isinstance(_bot_res, dict) and _bot_res.get("detected") is True
                except Exception:
                    _bot_det = False
                if _bot_det:
                    return {"shopper": {"ran": False, "error": "bot wall detected"}, "more_pages": {"links_found": 0, "pages": [], "calls": 0, "estimated_cost_usd": 0.0, "error": "bot wall detected"}, "home": {}, "ledger": [], "withdrawn": [], "pages_opened": 0, "calls": 0, "estimated_cost_usd": 0.0}
                return explore_site(url, run_dir, audit_id, _site_type, _site_what, _site_goal, time_budget=STEP_TIMEOUT_SECONDS)
            _fut_explore = _explore_executor.submit(_run_explore_guarded)
            _site_brief = ""
            try:
                _brief_title = ""
                _brief_desc = ""
                _brief_text = ""
                _brief_browser_src = None
                try:
                    _brief_browser_src = _browser_gate_result
                except Exception:
                    _brief_browser_src = None
                if _brief_browser_src is None:
                    try:
                        if _fut_browser.done():
                            _brief_browser_src = _fut_browser.result(timeout=0)
                    except Exception:
                        _brief_browser_src = None
                _brief_seo_src = None
                try:
                    _brief_seo_src = _fut_seo.result(timeout=STEP_TIMEOUT_SECONDS)
                except Exception:
                    _brief_seo_src = None
                def _brief_find(_src, _keys):
                    try:
                        _stack = [_src]
                        _seen = set()
                        while _stack:
                            _obj = _stack.pop()
                            if id(_obj) in _seen:
                                continue
                            if isinstance(_obj, (dict, list)):
                                _seen.add(id(_obj))
                            if isinstance(_obj, dict):
                                for _k in _keys:
                                    _v = _obj.get(_k)
                                    if isinstance(_v, str) and _v.strip():
                                        return _v.strip()
                                for _v in _obj.values():
                                    if isinstance(_v, (dict, list)):
                                        _stack.append(_v)
                            elif isinstance(_obj, list):
                                for _v in _obj:
                                    if isinstance(_v, (dict, list)):
                                        _stack.append(_v)
                    except Exception:
                        pass
                    return ""
                _brief_title = _brief_find(_brief_seo_src, ("title", "page_title", "meta_title", "og_title"))
                if not _brief_title:
                    _brief_title = _brief_find(_brief_browser_src, ("title", "page_title", "meta_title", "og_title"))
                _brief_desc = _brief_find(_brief_seo_src, ("description", "meta_description", "search_description", "desc", "og_description"))
                if not _brief_desc:
                    _brief_desc = _brief_find(_brief_browser_src, ("description", "meta_description", "search_description", "og_description"))
                if isinstance(_brief_browser_src, dict):
                    _bv = _brief_browser_src.get("page_text")
                    if isinstance(_bv, str):
                        _brief_text = _bv
                    elif _bv is not None:
                        _brief_text = str(_bv)
                if not _brief_text:
                    _brief_text = _brief_find(_brief_browser_src, ("visible_text", "visible_page_text"))
                try:
                    _brief_text = _brief_text[:500]
                except Exception:
                    _brief_text = ""
                _brief_lines = []
                if _brief_title:
                    _brief_lines.append(str(_brief_title))
                if _brief_desc:
                    _brief_lines.append(str(_brief_desc))
                if _brief_text:
                    _brief_lines.append(str(_brief_text))
                if _site_what:
                    _brief_lines.append(str(_site_what))
                if _site_goal:
                    _brief_lines.append(str(_site_goal))
                _site_brief = "\n".join(_brief_lines)
            except Exception:
                _site_brief = ""
            _fut_crawl_early = None
            try:
                _http_result = _fut_http.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _http_result = {"error": "stopped after 300 seconds"}
            except Exception as _exc:
                _http_result = {"error": str(_exc)}
            try:
                _render_result = _fut_render.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _render_result = {"error": "stopped after 300 seconds"}
            except Exception as _exc:
                _render_result = {"error": str(_exc)}
            try:
                _bot_wall_result = _fut_bot.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _bot_wall_result = {"detected": False, "reason": "", "http_status": 0, "error": "stopped after 300 seconds"}
            except Exception as _exc:
                _bot_wall_result = {"detected": False, "reason": "", "http_status": 0, "error": str(_exc)}
            try:
                _seo_result = _fut_seo.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _seo_result = {"error": "stopped after 300 seconds"}
            except Exception as _exc:
                _seo_result = {"error": str(_exc)}
            try:
                _trust_result = _fut_trust.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _trust_result = {"error": "stopped after 300 seconds"}
            except Exception as _exc:
                _trust_result = {"error": str(_exc)}
            try:
                _browser_result = _fut_browser.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _browser_result = {"error": "stopped after 300 seconds"}
            except Exception as _exc:
                _browser_result = {"error": str(_exc)}
            try:
                _tls_result = _fut_tls.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _tls_result = {"error": "stopped after 300 seconds"}
            except Exception as _exc:
                _tls_result = {"error": str(_exc)}
            if _is_demo:
                _software_result = {"error": "demo host"}
            else:
                try:
                    _software_result = _fut_software.result(timeout=STEP_TIMEOUT_SECONDS)
                except (_FuturesTimeoutError, TimeoutError):
                    _software_result = {"error": "stopped after 300 seconds"}
                except Exception as _exc:
                    _software_result = {"error": str(_exc)}
            if _is_local:
                _pagespeed_result = {"score": None, "top_issues": [], "error": "not reachable from the public internet"}
            else:
                try:
                    _pagespeed_result = _fut_ps.result(timeout=STEP_TIMEOUT_SECONDS)
                except (_FuturesTimeoutError, TimeoutError):
                    _pagespeed_result = {"error": "stopped after 300 seconds"}
                except Exception as _exc:
                    _pagespeed_result = {"error": str(_exc)}
        finally:
            try:
                _executor.shutdown(wait=False)
            except Exception:
                pass
        _step_seconds["measure"] = float(time.perf_counter() - _measure_start)
        if not isinstance(_http_result, dict):
            _http_result = {"error": "not available"}
        if not isinstance(_render_result, dict):
            _render_result = {"error": "not available"}
        if not isinstance(_pagespeed_result, dict):
            _pagespeed_result = {"error": "not available"}
        if not isinstance(_bot_wall_result, dict):
            _bot_wall_result = {"error": "not available"}
        if not isinstance(_seo_result, dict):
            _seo_result = {"error": "not available"}
        if not isinstance(_trust_result, dict):
            _trust_result = {"error": "not available"}
        if not isinstance(_browser_result, dict):
            _browser_result = {"error": "not available"}
        if not isinstance(_tls_result, dict):
            _tls_result = {"error": "not available"}
        if not isinstance(_software_result, dict):
            _software_result = {"error": "not available"}
        _ssl = _http_result.get("ssl")
        if _ssl is None:
            _ssl = {"error": "not available"}
        _links = _http_result.get("links")
        if _links is None:
            _links = {"error": "not available"}
        _quote_path = _http_result.get("quote_path")
        if _quote_path is None:
            _quote_path = {"error": "not available"}
        # Enrich contact detection from the rendered page (needed for JS footers / Romanian sites)
        try:
            if isinstance(_quote_path, dict) and _quote_path.get("error") is None and isinstance(_browser_result, dict):
                _signals = _quote_path.get("signals")
                if not isinstance(_signals, list):
                    _signals = []
                _browser_signals = _browser_result.get("contact_signals")
                if isinstance(_browser_signals, list):
                    for _sig in _browser_signals:
                        _sig_text = str(_sig or "").strip()
                        if _sig_text and _sig_text not in _signals:
                            _signals.append(_sig_text)
                _plink = str(_browser_result.get("privacy_link") or "").strip()
                if _plink and "privacy link" not in _signals:
                    # privacy is separate; contact only
                    pass
                _quote_path = {
                    "found": bool(_signals),
                    "signals": _signals,
                    "error": _quote_path.get("error"),
                }
        except Exception:
            pass
        try:
            _checked_at = datetime.now().astimezone().isoformat()
        except Exception:
            _checked_at = ""
        _facts = {
            "url": url,
            "final_url": _http_result.get("final_url") or url,
            "checked_at": _checked_at,
            "ssl": _ssl,
            "links": _links,
            "quote_path": _quote_path,
            "pagespeed_mobile": _pagespeed_result,
            "render": _render_result,
            "bot_wall": _bot_wall_result,
            "seo": _seo_result,
            "trust": _trust_result,
            "browser": _browser_result,
            "tls": _tls_result,
            "software": _software_result,
            "site_profile": _site_profile,
        }
        facts = _facts
        _vision_start = time.perf_counter()
        _viewports = []
        try:
            _vp = _render_result.get("viewports")
            if isinstance(_vp, list):
                _viewports = _vp
        except Exception:
            _viewports = []
        _bot_detected = False
        try:
            _bot_detected = isinstance(_bot_wall_result, dict) and _bot_wall_result.get("detected") is True
        except Exception:
            _bot_detected = False
        _page_text_value = ""
        _privacy_link_value = None
        try:
            if isinstance(_browser_result, dict):
                _page_text_value = _browser_result.get("page_text")
                if _page_text_value is None:
                    _page_text_value = ""
                _privacy_link_value = _browser_result.get("privacy_link")
        except Exception:
            _page_text_value = ""
            _privacy_link_value = None
        _content_result = {"error": "not available"}
        _privacy_result = {"error": "not available"}
        _visual = []
        _executor_v = ThreadPoolExecutor(max_workers=3)
        try:
            _fut_visual = None
            if not _bot_detected:
                _fut_visual = _executor_v.submit(judge_viewports, _viewports, audit_id)
            _fut_content = _executor_v.submit(review_content, _page_text_value, url, audit_id)
            _fut_privacy = _executor_v.submit(review_privacy_policy, _privacy_link_value, audit_id)
            if _fut_visual is not None:
                try:
                    _visual = _fut_visual.result(timeout=STEP_TIMEOUT_SECONDS)
                except (_FuturesTimeoutError, TimeoutError):
                    _visual = []
                except Exception:
                    _visual = []
            try:
                _content_result = _fut_content.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _content_result = {"error": "stopped after 300 seconds"}
            except Exception as _exc:
                _content_result = {"error": str(_exc)}
            try:
                _privacy_result = _fut_privacy.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _privacy_result = {"error": "stopped after 300 seconds"}
            except Exception as _exc:
                _privacy_result = {"error": str(_exc)}
        finally:
            try:
                _executor_v.shutdown(wait=False)
            except Exception:
                pass
        if _bot_detected:
            _visual = []
        if _visual is None:
            _visual = []
        if not isinstance(_content_result, dict):
            _content_result = {"error": "not available"}
        if not isinstance(_privacy_result, dict):
            _privacy_result = {"error": "not available"}
        facts["content"] = _content_result
        facts["privacy"] = _privacy_result
        try:
            _browser_obj = facts.get("browser") if isinstance(facts, dict) else None
            if isinstance(_browser_obj, dict):
                _pt = _browser_obj.pop("page_text", "")
                try:
                    _pt_len = len(_pt) if _pt is not None else 0
                except Exception:
                    _pt_len = 0
                _browser_obj["page_text_chars"] = _pt_len
                facts["page_text_chars"] = _pt_len
            else:
                facts["page_text_chars"] = 0
        except Exception:
            pass
        facts["visual"] = _visual
        _explore_result = {}
        _exploration = {"ledger": [], "withdrawn": [], "home": {}, "pages_opened": 0}
        if _fut_explore is not None:
            try:
                _wait_explore = STEP_TIMEOUT_SECONDS
                _explore_result = _fut_explore.result(timeout=_wait_explore)
            except Exception as _exc:
                if _fut_explore.done():
                    _shopper_result = {"ran": False, "error": str(_exc)}
                    _crawl_result = {"links_found": 0, "pages": [], "calls": 0, "estimated_cost_usd": 0.0, "error": str(_exc)}
                else:
                    _shopper_result = {"ran": False, "error": "stopped after 300 seconds"}
                    _crawl_result = {"links_found": 0, "pages": [], "calls": 0, "estimated_cost_usd": 0.0, "error": "stopped after 300 seconds"}
                    _explore_still_running = True
        if not isinstance(_explore_result, dict):
            _explore_result = {}
        if _explore_result:
            _exp_shopper = _explore_result.get("shopper")
            _shopper_result = _exp_shopper if isinstance(_exp_shopper, dict) else {"error": "not available"}
            _exp_more = _explore_result.get("more_pages")
            _crawl_result = _exp_more if isinstance(_exp_more, dict) else {"links_found": 0, "pages": [], "calls": 0, "estimated_cost_usd": 0.0, "error": "not available"}
            _exploration = {
                "ledger": _explore_result.get("ledger") if _explore_result.get("ledger") is not None else [],
                "withdrawn": _explore_result.get("withdrawn") if _explore_result.get("withdrawn") is not None else [],
                "home": _explore_result.get("home") if _explore_result.get("home") is not None else {},
                "pages_opened": _explore_result.get("pages_opened") if _explore_result.get("pages_opened") is not None else 0,
            }
        if not isinstance(_shopper_result, dict):
            _shopper_result = {"error": "not available"}
        facts["shopper"] = _shopper_result
        if not isinstance(_crawl_result, dict):
            _crawl_result = {"links_found": 0, "pages": [], "calls": 0, "estimated_cost_usd": 0.0, "error": "not available"}
        facts["more_pages"] = _crawl_result
        _more_pages = _crawl_result
        if _fut_catalog is not None:
            try:
                _wait_catalog = STEP_TIMEOUT_SECONDS
                _catalog_result = _fut_catalog.result(timeout=_wait_catalog)
            except Exception as _exc:
                if _fut_catalog.done():
                    _catalog_result = {"error": str(_exc)}
                else:
                    _catalog_result = {"error": "stopped after 300 seconds"}
        if not isinstance(_catalog_result, dict):
            _catalog_result = {"error": "not available"}
        facts["catalog"] = _catalog_result
        if _fut_wordpress is not None:
            try:
                _wait_wordpress = STEP_TIMEOUT_SECONDS
                _wordpress_result = _fut_wordpress.result(timeout=_wait_wordpress)
            except Exception as _exc:
                if _fut_wordpress.done():
                    _wordpress_result = {"error": str(_exc)}
                else:
                    _wordpress_result = {"error": "stopped after 300 seconds"}
        if not isinstance(_wordpress_result, dict):
            _wordpress_result = {"error": "not available"}
        facts["wordpress"] = _wordpress_result
        if _fut_sitewide_chain is not None:
            try:
                _wait_chain = STEP_TIMEOUT_SECONDS
                _chain_result = _fut_sitewide_chain.result(timeout=_wait_chain)
                if isinstance(_chain_result, dict):
                    _sw_val = _chain_result.get("sitewide")
                    if _sw_val is None:
                        _sw_val = _chain_result.get("sitewide_result")
                    _rd_val = _chain_result.get("reading")
                    if _rd_val is None:
                        _rd_val = _chain_result.get("reading_result")
                    if _rd_val is None:
                        _rd_val = _chain_result.get("extra")
                    _sitewide_result = _sw_val if isinstance(_sw_val, dict) else {"error": "not available"}
                    _reading_result = _rd_val if isinstance(_rd_val, dict) else {"error": "not available"}
                else:
                    _sitewide_result = {"error": "not available"}
                    _reading_result = {"error": "not available"}
            except Exception as _exc:
                if _fut_sitewide_chain.done():
                    _sitewide_result = {"error": str(_exc)}
                    _reading_result = {"error": str(_exc)}
                else:
                    _sitewide_result = {"error": "stopped after 300 seconds"}
                    _reading_result = {"error": "stopped after 300 seconds"}
        if not isinstance(_sitewide_result, dict):
            _sitewide_result = {"error": "not available"}
        if not isinstance(_reading_result, dict):
            _reading_result = {"error": "not available"}
        facts["sitewide"] = _sitewide_result
        facts["reading"] = _reading_result
        try:
            _first_findings = build_findings(facts)
            _second_findings = build_extra_findings(facts)
            _merged_findings = merge_findings(_first_findings, _second_findings)
            _third_findings = build_pro_findings(facts)
            _merged_findings = merge_findings(_merged_findings, _third_findings)
            if isinstance(_merged_findings, dict):
                facts.update(_merged_findings)
        except Exception:
            pass
        try:
            _merged_typed = apply_site_type(_merged_findings, _site_type)
            if isinstance(_merged_typed, dict):
                facts.update(_merged_typed)
                _merged_findings = _merged_typed
        except Exception:
            pass
        try:
            facts["findings"] = attribute_findings(facts["findings"])
        except Exception:
            pass
        try:
            facts["grade"] = compute_grade(facts)
        except Exception:
            pass
        try:
            _grade_val = facts.get("grade") if isinstance(facts, dict) else None
            _grade_str = ""
            if isinstance(_grade_val, str):
                _grade_str = _grade_val.strip().upper()
            elif isinstance(_grade_val, dict):
                for _gk in ("grade", "level", "overall", "label", "rating", "score_label", "value"):
                    _gv = _grade_val.get(_gk)
                    if isinstance(_gv, str) and _gv.strip():
                        _grade_str = _gv.strip().upper()
                        break
                if not _grade_str:
                    for _gv in _grade_val.values():
                        if isinstance(_gv, str) and _gv.strip().upper() in ("GOOD", "EXCELLENT"):
                            _grade_str = _gv.strip().upper()
                            break
            if _grade_str in ("GOOD", "EXCELLENT"):
                facts["recommendation"] = "keep"
                _findings_count_rec = 0
                try:
                    _fl_rec = facts.get("findings")
                    if isinstance(_fl_rec, (list, dict)):
                        _findings_count_rec = len(_fl_rec)
                    elif isinstance(_fl_rec, int) and not isinstance(_fl_rec, bool):
                        _findings_count_rec = int(_fl_rec)
                    elif isinstance(_fl_rec, str) and _fl_rec.strip().isdigit():
                        _findings_count_rec = int(_fl_rec.strip())
                    if _findings_count_rec < 0:
                        _findings_count_rec = 0
                except Exception:
                    _findings_count_rec = 0
                if _findings_count_rec == 0:
                    facts["recommendation_reason"] = "The site is in good shape and nothing needs fixing."
                else:
                    _low_rec = 20 * _findings_count_rec + 20
                    _high_rec = 100 * _findings_count_rec + 100
                    _item_word = "item" if _findings_count_rec == 1 else "items"
                    facts["recommendation_reason"] = f"The site is in good shape; the {_findings_count_rec} minor {_item_word} would cost about ${_low_rec} to ${_high_rec} to tidy up."
        except Exception:
            pass
        _step_seconds["vision"] = float(time.perf_counter() - _vision_start)
        _report_start = time.perf_counter()
        _rep_en = {"error": "not available"}
        _rep_ro = {"error": "not available"}
        _fix_result = {}
        _evidence_result = {}
        _findings_list = []
        try:
            _fl = facts.get("findings")
            if isinstance(_fl, list):
                _findings_list = _fl
        except Exception:
            _findings_list = []
        _dead_links = []
        try:
            _links_obj = facts.get("links") if isinstance(facts, dict) else None
            _dead_entries = []
            if isinstance(_links_obj, dict):
                for _lk in ("dead", "dead_links", "broken", "broken_links", "dead_urls", "broken_urls"):
                    _lv = _links_obj.get(_lk)
                    if isinstance(_lv, list) and _lv:
                        _dead_entries = _lv
                        break
                if not _dead_entries:
                    _lv = _links_obj.get("links")
                    if isinstance(_lv, list):
                        for _e in _lv:
                            if isinstance(_e, dict) and (_e.get("dead") is True or _e.get("broken") is True or (isinstance(_e.get("status"), int) and not isinstance(_e.get("status"), bool) and _e.get("status") >= 400) or (isinstance(_e.get("status_code"), int) and not isinstance(_e.get("status_code"), bool) and _e.get("status_code") >= 400)):
                                _dead_entries.append(_e)
            elif isinstance(_links_obj, list):
                _dead_entries = _links_obj
            for _entry in _dead_entries:
                if isinstance(_entry, dict):
                    _u = _entry.get("url")
                    if _u:
                        _dead_links.append(_u)
                elif isinstance(_entry, str) and _entry:
                    _dead_links.append(_entry)
        except Exception:
            _dead_links = []
        _visual_issues = []
        try:
            if isinstance(_visual, list):
                for _item in _visual:
                    if isinstance(_item, dict) and _item.get("name") == "phone_390x844":
                        _iss = _item.get("issues")
                        if isinstance(_iss, list):
                            _visual_issues = _iss
                        break
        except Exception:
            _visual_issues = []
        _visual_screenshot = None
        _quote_targets = []
        def _qt_quote(_obj):
            if isinstance(_obj, str):
                return _obj
            if isinstance(_obj, dict):
                for _k in ("quote", "quoted_text", "snippet", "excerpt", "text", "sample", "example", "evidence", "context", "content", "description", "detail", "message"):
                    _v = _obj.get(_k)
                    if isinstance(_v, str) and _v:
                        return _v
            return None
        def _qt_kind(_obj):
            if isinstance(_obj, dict):
                for _k in ("kind", "type", "category", "issue_kind", "issue_type"):
                    _v = _obj.get(_k)
                    if isinstance(_v, str) and _v.strip():
                        return _v.strip().lower()
            return ""
        def _qt_issue_list(_obj):
            if isinstance(_obj, list):
                return _obj
            if isinstance(_obj, dict):
                for _k in ("issues", "problems", "content_issues", "findings", "items", "content_problems", "results", "errors"):
                    _v = _obj.get(_k)
                    if isinstance(_v, list) and _v:
                        return _v
                _c = _obj.get("content")
                if isinstance(_c, (dict, list)):
                    return _qt_issue_list(_c)
            return []
        def _qt_clean_url(_val):
            if isinstance(_val, str) and _val:
                return _val.split("#", 1)[0]
            return None
        try:
            _screenshot_sources = []
            if isinstance(_visual, list):
                _screenshot_sources.append(_visual)
            if isinstance(_viewports, list):
                _screenshot_sources.append(_viewports)
            try:
                _rv = _render_result.get("viewports") if isinstance(_render_result, dict) else None
                if isinstance(_rv, list):
                    _screenshot_sources.append(_rv)
            except Exception:
                pass
            for _src in _screenshot_sources:
                if _visual_screenshot:
                    break
                for _vp_item in _src:
                    if isinstance(_vp_item, dict):
                        _nm = _vp_item.get("name") or _vp_item.get("viewport") or _vp_item.get("viewport_name")
                        if _nm == "phone_390x844":
                            for _k in ("screenshot_path", "screenshot", "path", "image_path", "screenshot_file", "file_path", "image", "file", "png_path", "screenshot_png"):
                                _v = _vp_item.get(_k)
                                if isinstance(_v, str) and _v:
                                    _visual_screenshot = _v
                                    break
                                if isinstance(_v, dict):
                                    for _nk in ("path", "screenshot_path", "file_path", "file", "image_path", "image"):
                                        _nv = _v.get(_nk)
                                        if isinstance(_nv, str) and _nv:
                                            _visual_screenshot = _nv
                                            break
                                    if _visual_screenshot:
                                        break
                            if _visual_screenshot:
                                break
        except Exception:
            _visual_screenshot = None
        try:
            _content_issues = _qt_issue_list(facts.get("content") if isinstance(facts, dict) else None)
            if not _content_issues:
                _content_issues = _qt_issue_list(_content_result)
            _content_map = [
                ("content_typos", {"typo"}),
                ("content_placeholders", {"placeholder", "template_leftover"}),
                ("content_untranslated", {"untranslated"}),
                ("content_outdated", {"outdated"}),
            ]
            for _check_name, _kinds in _content_map:
                for _iss in _content_issues:
                    if _qt_kind(_iss) in _kinds:
                        _q = _qt_quote(_iss)
                        if isinstance(_q, str) and len(_q) >= 4:
                            _quote_targets.append({"check": _check_name, "url": url, "quote": _q})
                            break
        except Exception:
            pass
        try:
            _privacy_url = None
            _privacy_sources = []
            if isinstance(_privacy_result, dict):
                _privacy_sources.append(_privacy_result)
            _pf = facts.get("privacy") if isinstance(facts, dict) else None
            if isinstance(_pf, dict):
                _privacy_sources.append(_pf)
            _bf = facts.get("browser") if isinstance(facts, dict) else None
            if isinstance(_bf, dict):
                _privacy_sources.append(_bf)
            if isinstance(_browser_result, dict):
                _privacy_sources.append(_browser_result)
            for _src in _privacy_sources:
                for _k in ("privacy_link", "privacy_url", "policy_link", "policy_url", "link", "url", "address", "href"):
                    _privacy_url = _qt_clean_url(_src.get(_k))
                    if _privacy_url:
                        break
                if _privacy_url:
                    break
            if not _privacy_url:
                _privacy_url = _qt_clean_url(_privacy_link_value)
            if _privacy_url:
                _privacy_problems = _qt_issue_list(_privacy_result)
                if not _privacy_problems:
                    _privacy_problems = _qt_issue_list(_pf)
                for _prob in _privacy_problems:
                    _q = _qt_quote(_prob)
                    if isinstance(_q, str) and len(_q) >= 4:
                        _quote_targets.append({"check": "privacy_policy_unfinished", "url": _privacy_url, "quote": _q})
                        break
        except Exception:
            pass
        try:
            _more_obj = facts.get("more_pages") if isinstance(facts, dict) else None
            _pages_list = []
            if isinstance(_more_obj, dict):
                for _k in ("pages", "inner_pages", "crawled_pages", "results", "items"):
                    _v = _more_obj.get(_k)
                    if isinstance(_v, list) and _v:
                        _pages_list = _v
                        break
            elif isinstance(_more_obj, list):
                _pages_list = _more_obj
            _inner_done = False
            for _page in _pages_list:
                if _inner_done:
                    break
                if not isinstance(_page, dict):
                    continue
                _page_url = None
                for _k in ("url", "final_url", "address", "link", "href", "page_url"):
                    _cand = _page.get(_k)
                    if isinstance(_cand, str) and _cand:
                        _page_url = _cand
                        break
                if not _page_url:
                    continue
                _inner_issues = _qt_issue_list(_page)
                if not _inner_issues:
                    _inner_issues = _qt_issue_list(_page.get("content"))
                for _iss in _inner_issues:
                    if _qt_kind(_iss) in ("placeholder", "template_leftover", "typo"):
                        _q = _qt_quote(_iss)
                        if isinstance(_q, str) and len(_q) >= 4:
                            _quote_targets.append({"check": "inner_pages_content", "url": _page_url, "quote": _q})
                            _inner_done = True
                            break
        except Exception:
            pass
        _pick_en_result = {}
        _pick_es_result = {}
        _takes_en = []
        _takes_ro = []
        _cards_result = {"cards": {}, "calls": 0, "estimated_cost_usd": 0.0}
        _cards_ro_result = {"cards": {}, "calls": 0, "estimated_cost_usd": 0.0}
        _cards = {}
        _cards_ro = {}
        _cards_findings = []
        _skip_checks = ["mobile_viewport_meta", "visual_glitch", "mobile_overflow", "small_text", "small_tap_targets", "images_alt", "dead_links", "unnamed_controls"]
        try:
            for _qt in _quote_targets:
                _qn = None
                if isinstance(_qt, dict):
                    _qn = _qt.get("check") or _qt.get("check_name") or _qt.get("rule")
                elif isinstance(_qt, str):
                    _qn = _qt
                if isinstance(_qn, str) and _qn and _qn not in _skip_checks:
                    _skip_checks.append(_qn)
        except Exception:
            pass
        _checklist_map = {}
        try:
            _cl_sources = []
            if isinstance(facts, dict):
                for _ck in ("checklist", "checklist_items", "check_list", "checks", "check_catalog"):
                    if _ck in facts:
                        _cl_sources.append(facts.get(_ck))
                _stack = [(facts, 0)]
                _seen_ids = set()
                while _stack:
                    _obj, _depth = _stack.pop()
                    if _depth > 3:
                        continue
                    if id(_obj) in _seen_ids:
                        continue
                    if isinstance(_obj, (dict, list)):
                        _seen_ids.add(id(_obj))
                    if isinstance(_obj, dict):
                        for _k, _v in _obj.items():
                            if isinstance(_k, str) and "checklist" in _k.lower():
                                try:
                                    if _v not in _cl_sources:
                                        _cl_sources.append(_v)
                                except Exception:
                                    pass
                            if isinstance(_v, (dict, list)):
                                _stack.append((_v, _depth + 1))
                    elif isinstance(_obj, list):
                        for _v in _obj:
                            if isinstance(_v, (dict, list)):
                                _stack.append((_v, _depth + 1))
            def _cl_add(_src):
                if isinstance(_src, dict):
                    for _rk, _rv in _src.items():
                        if not isinstance(_rk, str) or not _rk:
                            continue
                        if isinstance(_rv, str) and _rv.strip() and _rk not in _checklist_map:
                            _checklist_map[_rk] = _rv
                        elif isinstance(_rv, dict):
                            for _lk in ("label", "plain_label", "plain", "title", "name", "text", "display_name", "checklist_label"):
                                _lv = _rv.get(_lk)
                                if isinstance(_lv, str) and _lv.strip() and _rk not in _checklist_map:
                                    _checklist_map[_rk] = _lv
                                    break
                            _er2 = _rv.get("rule") or _rv.get("check") or _rv.get("id")
                            if isinstance(_er2, str) and _er2 and _er2 not in _checklist_map:
                                for _lk in ("label", "plain_label", "plain", "title", "name", "text", "display_name", "checklist_label"):
                                    _lv = _rv.get(_lk)
                                    if isinstance(_lv, str) and _lv.strip() and _lv.strip() != _er2:
                                        _checklist_map[_er2] = _lv
                                        break
                elif isinstance(_src, list):
                    for _entry in _src:
                        if not isinstance(_entry, dict):
                            continue
                        _er = None
                        for _rk in ("rule", "check", "check_name", "id", "key", "slug"):
                            _ev = _entry.get(_rk)
                            if isinstance(_ev, str) and _ev.strip():
                                _er = _ev.strip()
                                break
                        if not _er or _er in _checklist_map:
                            continue
                        for _lk in ("label", "plain_label", "plain", "title", "name", "text", "display_name", "checklist_label"):
                            _lv = _entry.get(_lk)
                            if isinstance(_lv, str) and _lv.strip() and _lv.strip() != _er:
                                _checklist_map[_er] = _lv
                                break
            for _src in _cl_sources:
                _cl_add(_src)
            if not _checklist_map and isinstance(facts, dict):
                _stack2 = [(facts, 0)]
                _seen2 = set()
                while _stack2:
                    _obj, _depth = _stack2.pop()
                    if _depth > 4 or id(_obj) in _seen2:
                        continue
                    if isinstance(_obj, (dict, list)):
                        _seen2.add(id(_obj))
                    if isinstance(_obj, dict):
                        _er = None
                        for _rk in ("rule", "check", "check_name", "id", "key", "slug"):
                            _ev = _obj.get(_rk)
                            if isinstance(_ev, str) and _ev.strip():
                                _er = _ev.strip()
                                break
                        if _er and _er not in _checklist_map:
                            for _lk in ("label", "plain_label", "plain", "title", "name", "text", "display_name", "checklist_label"):
                                _lv = _obj.get(_lk)
                                if isinstance(_lv, str) and _lv.strip() and _lv.strip() != _er:
                                    _checklist_map[_er] = _lv
                                    break
                        for _v in _obj.values():
                            if isinstance(_v, (dict, list)):
                                _stack2.append((_v, _depth + 1))
                    elif isinstance(_obj, list):
                        for _v in _obj:
                            if isinstance(_v, (dict, list)):
                                _stack2.append((_v, _depth + 1))
        except Exception:
            _checklist_map = {}
        try:
            for _f in _findings_list:
                if not isinstance(_f, dict):
                    _cards_findings.append(_f)
                    continue
                _copy = dict(_f)
                _rule = ""
                for _rk in ("rule", "check", "check_name", "id", "key", "slug", "name", "kind", "type"):
                    _rv = _copy.get(_rk)
                    if isinstance(_rv, str) and _rv.strip():
                        _rule = _rv.strip()
                        break
                _title = None
                for _ck in ("checklist_entry", "checklist", "check_entry"):
                    _cv = _copy.get(_ck)
                    if isinstance(_cv, dict):
                        for _lk in ("label", "plain_label", "title", "name", "text", "display_name"):
                            _lv = _cv.get(_lk)
                            if isinstance(_lv, str) and _lv.strip():
                                _title = _lv
                                break
                    elif isinstance(_cv, str) and _cv.strip():
                        _title = _cv
                    if _title:
                        break
                if not _title and _rule and _rule in _checklist_map:
                    _title = _checklist_map[_rule]
                if not _title:
                    for _lk in ("plain_label", "label", "checklist_label"):
                        _lv = _copy.get(_lk)
                        if isinstance(_lv, str) and _lv.strip():
                            _title = _lv
                            break
                if not _title and _rule:
                    _title = _rule.replace("_", " ")
                if not _title:
                    _title = ""
                _copy["title"] = _title
                _cards_findings.append(_copy)
        except Exception:
            _cards_findings = _findings_list
        _executor2 = ThreadPoolExecutor(max_workers=8)
        try:
            _fut_en = _executor2.submit(write_report, facts, "en", audit_id)
            _fut_ro = _executor2.submit(write_report, facts, "ro", audit_id)
            _fut_fix = _executor2.submit(write_fix_patches, _findings_list, url, audit_id)
            _fut_evidence = _executor2.submit(capture_evidence, url, run_dir, _findings_list, _dead_links, visual_issues=_visual_issues, visual_screenshot=_visual_screenshot, quote_targets=_quote_targets, time_budget=STEP_TIMEOUT_SECONDS)
            _fut_cards = _executor2.submit(draw_cards, _cards_findings, run_dir, audit_id, _skip_checks)
            _fut_cards_ro = _executor2.submit(draw_cards, _cards_findings, run_dir, audit_id, _skip_checks, language="ro")
            _fut_pick_en = _executor2.submit(pick_top_takes, _findings_list, [], url, "en", audit_id)
            _fut_pick_ro = _executor2.submit(pick_top_takes, _findings_list, [], url, "ro", audit_id)
            try:
                _rep_en = _fut_en.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _rep_en = {"error": "stopped after 300 seconds"}
            except Exception as _exc:
                _rep_en = {"error": str(_exc)}
            try:
                _rep_ro = _fut_ro.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _rep_ro = {"error": "stopped after 300 seconds"}
            except Exception as _exc:
                _rep_ro = {"error": str(_exc)}
            try:
                _fix_result = _fut_fix.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _fix_result = {}
            except Exception:
                _fix_result = {}
            try:
                _evidence_result = _fut_evidence.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _evidence_result = {}
            except Exception:
                _evidence_result = {}
            try:
                _cards_result = _fut_cards.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _cards_result = {"cards": {}, "calls": 0, "estimated_cost_usd": 0.0}
            except Exception:
                _cards_result = {"cards": {}, "calls": 0, "estimated_cost_usd": 0.0}
            try:
                _cards_ro_result = _fut_cards_ro.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _cards_ro_result = {"cards": {}, "calls": 0, "estimated_cost_usd": 0.0}
            except Exception:
                _cards_ro_result = {"cards": {}, "calls": 0, "estimated_cost_usd": 0.0}
            try:
                _pick_en_result = _fut_pick_en.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _pick_en_result = {}
            except Exception:
                _pick_en_result = {}
            try:
                _pick_es_result = _fut_pick_ro.result(timeout=STEP_TIMEOUT_SECONDS)
            except (_FuturesTimeoutError, TimeoutError):
                _pick_es_result = {}
            except Exception:
                _pick_es_result = {}
        finally:
            try:
                _executor2.shutdown(wait=False)
            except Exception:
                pass
        if not isinstance(_cards_result, dict):
            _cards_result = {"cards": {}, "calls": 0, "estimated_cost_usd": 0.0}
        _cards = _cards_result.get("cards") if isinstance(_cards_result, dict) else {}
        if not isinstance(_cards, dict):
            _cards = {}
        try:
            _cards_result["cards"] = _cards
        except Exception:
            pass
        if not isinstance(_cards_ro_result, dict):
            _cards_ro_result = {"cards": {}, "calls": 0, "estimated_cost_usd": 0.0}
        _cards_ro = _cards_ro_result.get("cards") if isinstance(_cards_ro_result, dict) else {}
        if not isinstance(_cards_ro, dict):
            _cards_ro = {}
        try:
            _cards_ro_result["cards"] = _cards_ro
        except Exception:
            pass
        try:
            _cards_result["cards_ro"] = _cards_ro
        except Exception:
            pass
        if not isinstance(_pick_en_result, dict):
            _pick_en_result = {}
        if not isinstance(_pick_es_result, dict):
            _pick_es_result = {}
        _takes_en = []
        _takes_ro = []
        try:
            _tv_en = _pick_en_result.get("takes")
            if isinstance(_tv_en, list):
                _takes_en = _tv_en
            _tv_es = _pick_es_result.get("takes")
            if isinstance(_tv_es, list):
                _takes_ro = _tv_es
        except Exception:
            _takes_en = []
            _takes_ro = []
        _takes_result = {"en": _takes_en, "ro": _takes_ro}
        if not isinstance(_crawl_result, dict):
            _crawl_result = {"links_found": 0, "pages": [], "calls": 0, "estimated_cost_usd": 0.0, "error": "not available"}
        _more_pages = _crawl_result
        if not isinstance(_fix_result, dict):
            _fix_result = {}
        if not isinstance(_evidence_result, dict):
            _evidence_result = {}
        _fix_code = _fix_result
        _evidence = _evidence_result
        _reports = {"en": _rep_en, "ro": _rep_ro}
        reports = _reports
        _step_seconds["report"] = float(time.perf_counter() - _report_start)
        _verify_start = time.perf_counter()
        _ver_en = dict(_verify_default)
        _ver_ro = dict(_verify_default)
        _executor3 = ThreadPoolExecutor(max_workers=2)
        _fut_ver_en = None
        _fut_ver_ro = None
        try:
            _fut_ver_en = _executor3.submit(verify_report, facts, _rep_en, audit_id)
            _fut_ver_ro = _executor3.submit(verify_report, facts, _rep_ro, audit_id)
        except Exception:
            pass
        if _explore_still_running and _fut_explore is not None:
            try:
                _late_explore_result = _fut_explore.result(timeout=0)
                _explore_still_running = False
                if isinstance(_late_explore_result, dict) and _late_explore_result:
                    _explore_result = dict(_late_explore_result)
                    _exp_shopper = _explore_result.get("shopper")
                    if isinstance(_exp_shopper, dict):
                        _shopper_result = dict(_exp_shopper)
                        _shopper_result["late"] = True
                    _exp_more = _explore_result.get("more_pages")
                    if isinstance(_exp_more, dict):
                        _crawl_result = dict(_exp_more)
                        _crawl_result["late"] = True
                        _more_pages = _crawl_result
                    _exploration = {
                        "ledger": _explore_result.get("ledger") if _explore_result.get("ledger") is not None else [],
                        "withdrawn": _explore_result.get("withdrawn") if _explore_result.get("withdrawn") is not None else [],
                        "home": _explore_result.get("home") if _explore_result.get("home") is not None else {},
                        "pages_opened": _explore_result.get("pages_opened") if _explore_result.get("pages_opened") is not None else 0,
                    }
            except Exception as _exc:
                if _fut_explore.done():
                    _shopper_result = {"ran": False, "error": str(_exc)}
                    _crawl_result = {"links_found": 0, "pages": [], "calls": 0, "estimated_cost_usd": 0.0, "error": str(_exc)}
                    _more_pages = _crawl_result
                    _explore_still_running = False
        _translate_start = time.perf_counter()
        _translate_result = {"map": {}, "calls": 0, "estimated_cost_usd": 0.0}
        _translate_map = {}
        _translations = {"ro": {}}
        try:
            _sources = count_sources(facts.get("findings") if isinstance(facts, dict) else [])
        except Exception:
            pass
        result = {
            "audit_id": audit_id,
            "url": url,
            "run_dir": str(run_dir),
            "elapsed_seconds": round(float(time.perf_counter() - _start_perf), 1),
            "step_seconds": {
                "measure": float(_step_seconds["measure"]),
                "vision": float(_step_seconds["vision"]),
                "report": float(_step_seconds["report"]),
                "verify": float(_step_seconds.get("verify", 0.0)),
                "quiet_measure": float(_step_seconds.get("quiet_measure", 0.0)),
                "translate": 0.0,
            },
            "ember_calls": 0,
            "ember_cost_usd": 0.0,
            "model": "muse-ember-1.0",
            "facts": facts,
            "reports": reports,
            "fix_code": _fix_code,
            "evidence": _evidence,
            "cards": _cards,
            "cards_ro": _cards_ro,
            "more_pages": _more_pages,
            "verification": _verification,
            "shopper": _shopper_result,
            "catalog": _catalog_result,
            "takes": _takes_result,
            "grade": facts.get("grade") if isinstance(facts, dict) else None,
            "site_profile": _site_profile,
            "exploration": _exploration,
            "translations": _translations,
            "sources": _sources,
        }
        _translate_executor = ThreadPoolExecutor(max_workers=1)
        try:
            def _run_translate_guarded():
                _strings = collect_strings(result)
                return translate_strings(_strings, audit_id, time_budget=STEP_TIMEOUT_SECONDS)
            _fut_translate = _translate_executor.submit(_run_translate_guarded)
            try:
                _wait_translate = STEP_TIMEOUT_SECONDS
                _translate_result = _fut_translate.result(timeout=_wait_translate)
            except Exception:
                _translate_result = {"map": {}, "calls": 0, "estimated_cost_usd": 0.0}
        except Exception:
            _translate_result = {"map": {}, "calls": 0, "estimated_cost_usd": 0.0}
        finally:
            try:
                _translate_executor.shutdown(wait=False)
            except Exception:
                pass
        if not isinstance(_translate_result, dict):
            _translate_result = {"map": {}, "calls": 0, "estimated_cost_usd": 0.0}
        _translate_map = _translate_result.get("map") if isinstance(_translate_result, dict) else {}
        if not isinstance(_translate_map, dict):
            _translate_map = {}
        _translations = {"ro": _translate_map}
        _step_seconds["translate"] = float(time.perf_counter() - _translate_start)
        try:
            if _fut_ver_en is not None:
                try:
                    _ver_en = _fut_ver_en.result(timeout=STEP_TIMEOUT_SECONDS)
                except (_FuturesTimeoutError, TimeoutError):
                    _ver_en = dict(_verify_default)
                except Exception:
                    _ver_en = dict(_verify_default)
            if _fut_ver_ro is not None:
                try:
                    _ver_ro = _fut_ver_ro.result(timeout=STEP_TIMEOUT_SECONDS)
                except (_FuturesTimeoutError, TimeoutError):
                    _ver_ro = dict(_verify_default)
                except Exception:
                    _ver_ro = dict(_verify_default)
        finally:
            try:
                _executor3.shutdown(wait=False)
            except Exception:
                pass
        if not isinstance(_ver_en, dict):
            _ver_en = dict(_verify_default)
        if not isinstance(_ver_ro, dict):
            _ver_ro = dict(_verify_default)
        _verification = {"en": _ver_en, "ro": _ver_ro}
        _step_seconds["verify"] = float(time.perf_counter() - _verify_start)
        _cards_calls = 0
        try:
            if isinstance(_cards_result, dict):
                _ccards = _cards_result.get("calls")
                if _ccards is not None and not isinstance(_ccards, bool):
                    try:
                        _cards_calls = int(_ccards)
                    except Exception:
                        _cards_calls = 0
        except Exception:
            _cards_calls = 0
        _cards_ro_calls = 0
        try:
            if isinstance(_cards_ro_result, dict):
                _ccards_ro = _cards_ro_result.get("calls")
                if _ccards_ro is not None and not isinstance(_ccards_ro, bool):
                    try:
                        _cards_ro_calls = int(_ccards_ro)
                    except Exception:
                        _cards_ro_calls = 0
        except Exception:
            _cards_ro_calls = 0
        _translate_calls = 0
        try:
            if isinstance(_translate_result, dict):
                _tcc = _translate_result.get("calls")
                if _tcc is not None and not isinstance(_tcc, bool):
                    try:
                        _translate_calls = int(_tcc)
                    except Exception:
                        _translate_calls = 0
        except Exception:
            _translate_calls = 0
        _ember_calls = 4
        _cost_total = 0.0
        _crawl_calls = 0
        try:
            _ok_count = 0
            if isinstance(_visual, list):
                for _item in _visual:
                    if isinstance(_item, dict) and isinstance(_item.get("ok"), bool):
                        _ok_count += 1
                    if isinstance(_item, dict):
                        _v = _item.get("estimated_cost_usd")
                        if _v is not None and not isinstance(_v, bool):
                            try:
                                _cost_total += float(_v)
                            except Exception:
                                pass
            _fix_count = int(len(_fix_code)) if isinstance(_fix_code, dict) else 0
            _explore_calls = 0
            try:
                if isinstance(_explore_result, dict):
                    _ec = _explore_result.get("calls")
                    if _ec is not None and not isinstance(_ec, bool):
                        _explore_calls = int(_ec)
            except Exception:
                _explore_calls = 0
            _crawl_calls = _explore_calls
            _privacy_calls = 1 if isinstance(_privacy_result, dict) and _privacy_result.get("found") is True else 0
            _shopper_calls = 0
            _catalog_calls = 0
            _reading_calls = 0
            try:
                if isinstance(_catalog_result, dict):
                    _ccat = _catalog_result.get("calls")
                    if _ccat is not None and not isinstance(_ccat, bool):
                        _catalog_calls = int(_ccat)
                if isinstance(_reading_result, dict):
                    _crd = _reading_result.get("calls")
                    if _crd is not None and not isinstance(_crd, bool):
                        _reading_calls = int(_crd)
            except Exception:
                _catalog_calls = 0
                _reading_calls = 0
            _report_calls = 0
            try:
                for _rep in (_rep_en, _rep_ro):
                    _rc = None
                    if isinstance(_rep, dict):
                        _rc = _rep.get("calls")
                    if _rc is not None and not isinstance(_rc, bool):
                        try:
                            _report_calls += int(_rc)
                        except Exception:
                            _report_calls += 1
                    else:
                        _report_calls += 1
            except Exception:
                _report_calls = 2
            _ember_calls = int(_ok_count + _report_calls + _fix_count + 2 + _explore_calls + 1 + _privacy_calls + _catalog_calls + _reading_calls + 2 + _cards_calls + _cards_ro_calls + _translate_calls + 1)
        except Exception:
            _ember_calls = 4
            _fix_count = int(len(_fix_code)) if isinstance(_fix_code, dict) else 0
        try:
            for _rep in (_rep_en, _rep_ro):
                if isinstance(_rep, dict):
                    _v = _rep.get("estimated_cost_usd")
                    if _v is not None and not isinstance(_v, bool):
                        try:
                            _cost_total += float(_v)
                        except Exception:
                            pass
        except Exception:
            pass
        try:
            if isinstance(_fix_code, dict):
                for _entry in _fix_code.values():
                    if isinstance(_entry, dict):
                        _v = _entry.get("estimated_cost_usd")
                        if _v is not None and not isinstance(_v, bool):
                            try:
                                _cost_total += float(_v)
                            except Exception:
                                pass
        except Exception:
            pass
        try:
            for _ver in (_ver_en, _ver_ro):
                if isinstance(_ver, dict):
                    _v = _ver.get("estimated_cost_usd")
                    if _v is not None and not isinstance(_v, bool):
                        try:
                            _cost_total += float(_v)
                        except Exception:
                            pass
        except Exception:
            pass
        try:
            if isinstance(_explore_result, dict):
                _v = _explore_result.get("estimated_cost_usd")
                if _v is not None and not isinstance(_v, bool):
                    try:
                        _cost_total += float(_v)
                    except Exception:
                        pass
        except Exception:
            pass
        try:
            if isinstance(_site_profile, dict):
                _v = _site_profile.get("estimated_cost_usd")
                if _v is not None and not isinstance(_v, bool):
                    try:
                        _cost_total += float(_v)
                    except Exception:
                        pass
        except Exception:
            pass
        try:
            for _extra_res in (_content_result, _privacy_result):
                if isinstance(_extra_res, dict):
                    _v = _extra_res.get("estimated_cost_usd")
                    if _v is not None and not isinstance(_v, bool):
                        try:
                            _cost_total += float(_v)
                        except Exception:
                            pass
        except Exception:
            pass
        try:
            for _extra_res in (_catalog_result, _reading_result):
                if isinstance(_extra_res, dict):
                    _v = _extra_res.get("estimated_cost_usd")
                    if _v is not None and not isinstance(_v, bool):
                        try:
                            _cost_total += float(_v)
                        except Exception:
                            pass
        except Exception:
            pass
        try:
            for _pick_res in (_pick_en_result, _pick_es_result):
                if isinstance(_pick_res, dict):
                    _v = _pick_res.get("estimated_cost_usd")
                    if _v is not None and not isinstance(_v, bool):
                        try:
                            _cost_total += float(_v)
                        except Exception:
                            pass
        except Exception:
            pass
        try:
            if isinstance(_cards_result, dict):
                _v = _cards_result.get("estimated_cost_usd")
                if _v is not None and not isinstance(_v, bool):
                    try:
                        _cost_total += float(_v)
                    except Exception:
                        pass
        except Exception:
            pass
        try:
            if isinstance(_cards_ro_result, dict):
                _v = _cards_ro_result.get("estimated_cost_usd")
                if _v is not None and not isinstance(_v, bool):
                    try:
                        _cost_total += float(_v)
                    except Exception:
                        pass
        except Exception:
            pass
        try:
            if isinstance(_translate_result, dict):
                _v = _translate_result.get("estimated_cost_usd")
                if _v is not None and not isinstance(_v, bool):
                    try:
                        _cost_total += float(_v)
                    except Exception:
                        pass
        except Exception:
            pass
        _elapsed = round(float(time.perf_counter() - _start_perf), 1)
        if not isinstance(_elapsed, float):
            _elapsed = float(_elapsed)
        try:
            result["elapsed_seconds"] = _elapsed
            result["step_seconds"] = {
                "measure": float(_step_seconds["measure"]),
                "vision": float(_step_seconds["vision"]),
                "report": float(_step_seconds["report"]),
                "verify": float(_step_seconds.get("verify", 0.0)),
                "quiet_measure": float(_step_seconds.get("quiet_measure", 0.0)),
                "translate": float(_step_seconds.get("translate", 0.0)),
            }
            result["ember_calls"] = int(_ember_calls)
            result["ember_cost_usd"] = round(float(_cost_total), 6)
            result["verification"] = _verification
            result["translations"] = _translations
            result["cards"] = _cards
            result["cards_ro"] = _cards_ro
            result["more_pages"] = _more_pages
            result["shopper"] = _shopper_result
            result["exploration"] = _exploration
            result["grade"] = facts.get("grade") if isinstance(facts, dict) else None
            result["facts"] = facts
            result["reports"] = reports
            result["fix_code"] = _fix_code
            result["evidence"] = _evidence
            result["catalog"] = _catalog_result
            result["takes"] = _takes_result
            result["site_profile"] = _site_profile
            result["audit_id"] = audit_id
            result["url"] = url
            result["run_dir"] = str(run_dir)
            result["model"] = "muse-ember-1.0"
        except Exception:
            result = {
                "audit_id": audit_id,
                "url": url,
                "run_dir": str(run_dir),
                "elapsed_seconds": _elapsed,
                "step_seconds": {
                    "measure": float(_step_seconds["measure"]),
                    "vision": float(_step_seconds["vision"]),
                    "report": float(_step_seconds["report"]),
                    "verify": float(_step_seconds.get("verify", 0.0)),
                    "quiet_measure": float(_step_seconds.get("quiet_measure", 0.0)),
                    "translate": float(_step_seconds.get("translate", 0.0)),
                },
                "ember_calls": int(_ember_calls),
                "ember_cost_usd": round(float(_cost_total), 6),
                "model": "muse-ember-1.0",
                "facts": facts,
                "reports": reports,
                "fix_code": _fix_code,
                "evidence": _evidence,
                "cards": _cards,
                "cards_ro": _cards_ro,
                "more_pages": _more_pages,
                "verification": _verification,
                "shopper": _shopper_result,
                "catalog": _catalog_result,
                "takes": _takes_result,
                "grade": facts.get("grade") if isinstance(facts, dict) else None,
                "site_profile": _site_profile,
                "exploration": _exploration,
                "translations": _translations,
                "sources": _sources,
            }
        try:
            run_dir.mkdir(parents=True, exist_ok=True)
            with open(run_dir / "measured_facts.json", "w", encoding="utf-8") as _f:
                json.dump(facts, _f, ensure_ascii=False, indent=2, default=str)
        except Exception:
            pass
        try:
            run_dir.mkdir(parents=True, exist_ok=True)
            with open(run_dir / "result.json", "w", encoding="utf-8") as _f:
                json.dump(result, _f, ensure_ascii=False, indent=2, default=str)
        except Exception:
            pass
        return result
    except Exception as _exc:
        try:
            _elapsed = round(float(time.perf_counter() - _start_perf), 1)
        except Exception:
            _elapsed = 0.0
        try:
            if not isinstance(_facts, dict):
                _facts = {}
            if not isinstance(_reports, dict) or "en" not in _reports or "ro" not in _reports:
                _reports = {"en": {"error": str(_exc)}, "ro": {"error": str(_exc)}}
            if not isinstance(_fix_code, dict):
                _fix_code = {}
            if not isinstance(_evidence, dict):
                _evidence = {}
            if not isinstance(_more_pages, dict):
                _more_pages = {"links_found": 0, "pages": [], "calls": 0, "estimated_cost_usd": 0.0, "error": "not available"}
            if not isinstance(_verification, dict) or "en" not in _verification or "ro" not in _verification:
                _verification = {"en": dict(_verify_default), "ro": dict(_verify_default)}
            _ok_count = 0
            _cost_total = 0.0
            if isinstance(_visual, list):
                for _item in _visual:
                    if isinstance(_item, dict) and isinstance(_item.get("ok"), bool):
                        _ok_count += 1
                    if isinstance(_item, dict):
                        _v = _item.get("estimated_cost_usd")
                        if _v is not None and not isinstance(_v, bool):
                            try:
                                _cost_total += float(_v)
                            except Exception:
                                pass
            for _rep in (_reports.get("en"), _reports.get("ro")):
                if isinstance(_rep, dict):
                    _v = _rep.get("estimated_cost_usd")
                    if _v is not None and not isinstance(_v, bool):
                        try:
                            _cost_total += float(_v)
                        except Exception:
                            pass
            try:
                for _entry in _fix_code.values():
                    if isinstance(_entry, dict):
                        _v = _entry.get("estimated_cost_usd")
                        if _v is not None and not isinstance(_v, bool):
                            try:
                                _cost_total += float(_v)
                            except Exception:
                                pass
            except Exception:
                pass
            try:
                for _ver in (_verification.get("en"), _verification.get("ro")):
                    if isinstance(_ver, dict):
                        _v = _ver.get("estimated_cost_usd")
                        if _v is not None and not isinstance(_v, bool):
                            try:
                                _cost_total += float(_v)
                            except Exception:
                                pass
            except Exception:
                pass
            _explore_calls = 0
            try:
                if isinstance(_explore_result, dict):
                    _ec = _explore_result.get("calls")
                    if _ec is not None and not isinstance(_ec, bool):
                        _explore_calls = int(_ec)
                    _v = _explore_result.get("estimated_cost_usd")
                    if _v is not None and not isinstance(_v, bool):
                        try:
                            _cost_total += float(_v)
                        except Exception:
                            pass
            except Exception:
                pass
            try:
                if isinstance(_site_profile, dict):
                    _v = _site_profile.get("estimated_cost_usd")
                    if _v is not None and not isinstance(_v, bool):
                        try:
                            _cost_total += float(_v)
                        except Exception:
                            pass
            except Exception:
                pass
            try:
                for _extra_res in (_content_result, _privacy_result, _catalog_result, _reading_result):
                    if isinstance(_extra_res, dict):
                        _v = _extra_res.get("estimated_cost_usd")
                        if _v is not None and not isinstance(_v, bool):
                            try:
                                _cost_total += float(_v)
                            except Exception:
                                pass
            except Exception:
                pass
            try:
                for _pick_res in (_pick_en_result, _pick_es_result):
                    if isinstance(_pick_res, dict):
                        _v = _pick_res.get("estimated_cost_usd")
                        if _v is not None and not isinstance(_v, bool):
                            try:
                                _cost_total += float(_v)
                            except Exception:
                                pass
            except Exception:
                pass
            _cards_calls = 0
            try:
                if isinstance(_cards_result, dict):
                    _ccards = _cards_result.get("calls")
                    if _ccards is not None and not isinstance(_ccards, bool):
                        _cards_calls = int(_ccards)
                    _v = _cards_result.get("estimated_cost_usd")
                    if _v is not None and not isinstance(_v, bool):
                        try:
                            _cost_total += float(_v)
                        except Exception:
                            pass
            except Exception:
                pass
            _cards_ro_calls = 0
            try:
                if isinstance(_cards_ro_result, dict):
                    _ccards_ro = _cards_ro_result.get("calls")
                    if _ccards_ro is not None and not isinstance(_ccards_ro, bool):
                        _cards_ro_calls = int(_ccards_ro)
                    _v = _cards_ro_result.get("estimated_cost_usd")
                    if _v is not None and not isinstance(_v, bool):
                        try:
                            _cost_total += float(_v)
                        except Exception:
                            pass
            except Exception:
                pass
            _translate_calls = 0
            try:
                if isinstance(_translate_result, dict):
                    _tcc = _translate_result.get("calls")
                    if _tcc is not None and not isinstance(_tcc, bool):
                        _translate_calls = int(_tcc)
                    _v = _translate_result.get("estimated_cost_usd")
                    if _v is not None and not isinstance(_v, bool):
                        try:
                            _cost_total += float(_v)
                        except Exception:
                            pass
            except Exception:
                pass
            _cards = _cards_result.get("cards") if isinstance(_cards_result, dict) else {}
            if not isinstance(_cards, dict):
                _cards = {}
            if not isinstance(_cards_ro, dict):
                _cards_ro = {}
            if not isinstance(_translations, dict) or "ro" not in _translations:
                _translations = {"ro": {}}
            _privacy_calls = 0
            try:
                if isinstance(_privacy_result, dict) and _privacy_result.get("found") is True:
                    _privacy_calls = 1
            except Exception:
                pass
            _catalog_calls = 0
            _reading_calls = 0
            try:
                if isinstance(_catalog_result, dict):
                    _ccat = _catalog_result.get("calls")
                    if _ccat is not None and not isinstance(_ccat, bool):
                        _catalog_calls = int(_ccat)
                if isinstance(_reading_result, dict):
                    _crd = _reading_result.get("calls")
                    if _crd is not None and not isinstance(_crd, bool):
                        _reading_calls = int(_crd)
            except Exception:
                pass
            _report_calls = 0
            try:
                for _rep in (_reports.get("en"), _reports.get("ro")):
                    _rc = None
                    if isinstance(_rep, dict):
                        _rc = _rep.get("calls")
                    if _rc is not None and not isinstance(_rc, bool):
                        try:
                            _report_calls += int(_rc)
                        except Exception:
                            _report_calls += 1
                    else:
                        _report_calls += 1
            except Exception:
                _report_calls = 2
            _result = {
                "audit_id": _audit_id,
                "url": _url,
                "run_dir": str(_run_dir),
                "elapsed_seconds": float(_elapsed),
                "step_seconds": {
                    "measure": float(_step_seconds.get("measure", 0.0)),
                    "vision": float(_step_seconds.get("vision", 0.0)),
                    "report": float(_step_seconds.get("report", 0.0)),
                    "verify": float(_step_seconds.get("verify", 0.0)),
                    "quiet_measure": float(_step_seconds.get("quiet_measure", 0.0)),
                    "translate": float(_step_seconds.get("translate", 0.0)),
                },
                "ember_calls": int(_ok_count + _report_calls + len(_fix_code) + 2 + _explore_calls + 1 + _privacy_calls + _catalog_calls + _reading_calls + 2 + _cards_calls + _cards_ro_calls + _translate_calls + 1),
                "ember_cost_usd": round(float(_cost_total), 6),
                "model": "muse-ember-1.0",
                "facts": _facts,
                "reports": _reports,
                "fix_code": _fix_code,
                "evidence": _evidence,
                "cards": _cards,
                "cards_ro": _cards_ro,
                "more_pages": _more_pages,
                "verification": _verification,
                "shopper": _shopper_result if isinstance(_shopper_result, dict) else {"ran": False, "error": "not available"},
                "catalog": _catalog_result if isinstance(_catalog_result, dict) else {"error": "not available"},
                "takes": _takes_result if isinstance(_takes_result, dict) else {"en": [], "ro": []},
                "grade": _facts.get("grade") if isinstance(_facts, dict) else None,
                "site_profile": _site_profile if isinstance(_site_profile, dict) else {"type": "business", "what_it_is": "", "visitor_goal": "Find out what the business offers and how to contact them.", "estimated_cost_usd": 0.0},
                "exploration": _exploration if isinstance(_exploration, dict) else {"ledger": [], "withdrawn": [], "home": {}, "pages_opened": 0},
                "translations": _translations,
                "sources": _sources,
            }
            try:
                _run_dir.mkdir(parents=True, exist_ok=True)
                with open(_run_dir / "measured_facts.json", "w", encoding="utf-8") as _f:
                    json.dump(_facts, _f, ensure_ascii=False, indent=2, default=str)
                with open(_run_dir / "result.json", "w", encoding="utf-8") as _f:
                    json.dump(_result, _f, ensure_ascii=False, indent=2, default=str)
            except Exception:
                pass
            return _result
        except Exception:
            return {
                "audit_id": "",
                "url": "",
                "run_dir": str(RUNS_DIR),
                "elapsed_seconds": 0.0,
                "step_seconds": {"measure": 0.0, "vision": 0.0, "report": 0.0, "verify": 0.0, "quiet_measure": 0.0, "translate": 0.0},
                "ember_calls": 4,
                "ember_cost_usd": 0.0,
                "model": "muse-ember-1.0",
                "facts": {},
                "reports": {"en": {"error": "not available"}, "ro": {"error": "not available"}},
                "fix_code": {},
                "evidence": _evidence if isinstance(_evidence, dict) else {},
                "cards": _cards if isinstance(_cards, dict) else {},
                "cards_ro": _cards_ro if isinstance(_cards_ro, dict) else {},
                "more_pages": {"links_found": 0, "pages": [], "calls": 0, "estimated_cost_usd": 0.0, "error": "not available"},
                "verification": {"en": {"ok": False, "faithful": False, "checked_claims": 0, "violations": [], "estimated_cost_usd": 0.0, "seconds": 0.0, "elapsed_seconds": 0.0}, "ro": {"ok": False, "faithful": False, "checked_claims": 0, "violations": [], "estimated_cost_usd": 0.0, "seconds": 0.0, "elapsed_seconds": 0.0}},
                "shopper": {"ran": False, "error": "not available"},
                "catalog": _catalog_result if isinstance(_catalog_result, dict) else {"error": "not available"},
                "takes": {"en": [], "ro": []},
                "grade": {},
                "site_profile": _site_profile if isinstance(_site_profile, dict) else {"type": "business", "what_it_is": "", "visitor_goal": "Find out what the business offers and how to contact them.", "estimated_cost_usd": 0.0},
                "exploration": _exploration if isinstance(_exploration, dict) else {"ledger": [], "withdrawn": [], "home": {}, "pages_opened": 0},
                "translations": _translations if isinstance(_translations, dict) else {"ro": {}},
                "sources": _sources,
            }
    finally:
        try:
            if _shopper_executor is not None:
                _shopper_executor.shutdown(wait=False)
        except Exception:
            pass
        try:
            if _crawl_executor is not None:
                _crawl_executor.shutdown(wait=False)
        except Exception:
            pass
        try:
            if _explore_executor is not None:
                _explore_executor.shutdown(wait=False)
        except Exception:
            pass
        try:
            if _catalog_executor is not None:
                _catalog_executor.shutdown(wait=False)
        except Exception:
            pass
        try:
            if _wordpress_executor is not None:
                _wordpress_executor.shutdown(wait=False)
        except Exception:
            pass
        try:
            if _sitewide_executor is not None:
                _sitewide_executor.shutdown(wait=False)
        except Exception:
            pass


if __name__ == "__main__":
    try:
        if len(sys.argv) < 2:
            print("Usage: python pipeline.py <url>")
        else:
            _result = run_audit(sys.argv[1])
            _facts = _result.get("facts") if isinstance(_result, dict) else {}
            _findings = _facts.get("findings") if isinstance(_facts, dict) else None
            if isinstance(_findings, (list, dict)):
                _findings_count = len(_findings)
            elif isinstance(_findings, int) and not isinstance(_findings, bool):
                _findings_count = int(_findings)
            else:
                _findings_count = 0
            _reports = _result.get("reports") if isinstance(_result, dict) else {}
            _en = _reports.get("en") if isinstance(_reports, dict) else None
            _verdict = ""
            if isinstance(_en, dict):
                _found = False
                for _key in ("verdict", "summary", "conclusion", "headline", "text", "report"):
                    if _key in _en and _en[_key]:
                        _verdict = str(_en[_key])
                        _found = True
                        break
                if not _found:
                    _verdict = str(_en)
            elif _en is not None:
                _verdict = str(_en)
            print(f"audit_id: {_result.get('audit_id', '') if isinstance(_result, dict) else ''}")
            print(f"elapsed_seconds: {_result.get('elapsed_seconds', 0) if isinstance(_result, dict) else 0}")
            print(f"ember_calls: {_result.get('ember_calls', 0) if isinstance(_result, dict) else 0}")
            print(f"ember_cost_usd: {_result.get('ember_cost_usd', 0) if isinstance(_result, dict) else 0}")
            print(f"findings: {_findings_count}")
            print(f"verdict: {_verdict}")
    except Exception as _exc:
        print(f"error: {_exc}")
