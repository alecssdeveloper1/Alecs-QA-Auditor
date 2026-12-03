import math
import re

COST_TABLE = {
    "ssl_https": (50, 200),
    "ssl_cert": (50, 200),
    "mobile_viewport_meta": (100, 300),
    "mobile_overflow": (150, 600),
    "visual_glitch": (150, 600),
    "visual_quality": (300, 1200),
    "pagespeed_mobile": (200, 800),
    "quote_path": (100, 400),
    "dead_links": (50, 150),
    "small_text": (50, 200),
    "small_tap_targets": (50, 200),
    "images_alt": (30, 100),
}

REBUILD_LOW_USD = 1500
REBUILD_HIGH_USD = 5000

_PASSED_LABELS = {
    "ssl_https": "Secure connection (HTTPS)",
    "ssl_cert": "Valid SSL certificate",
    "mobile_viewport_meta": "Mobile viewport meta tag present",
    "mobile_overflow": "No horizontal overflow on phone screens",
    "visual_glitch": "No visual glitches on screen sizes",
    "visual_quality": "Visual quality is acceptable",
    "pagespeed_mobile": "Mobile PageSpeed score at least 90",
    "quote_path": "Quote path found",
    "dead_links": "No dead links",
    "small_text": "Text size is readable on phone screens",
    "small_tap_targets": "Tap targets are large enough on phone screens",
    "images_alt": "All images have alt text",
}

_CATEGORIES = {
    "ssl_https": "Security",
    "ssl_cert": "Security",
    "mobile_viewport_meta": "Mobile",
    "mobile_overflow": "Mobile",
    "visual_glitch": "Look and feel",
    "visual_quality": "Look and feel",
    "pagespeed_mobile": "Speed",
    "quote_path": "Getting in touch",
    "dead_links": "Links",
    "small_text": "Accessibility",
    "small_tap_targets": "Accessibility",
    "images_alt": "Accessibility",
}

_SEVERITY_ORDER = {"SUPER_HIGH": 0, "MEDIUM": 1, "LOW": 2}

_CHECKLIST_DEFS = [
    ("ssl_https", "Uses a secure connection (HTTPS)", "SUPER_HIGH"),
    ("ssl_cert", "Security certificate is valid", "SUPER_HIGH"),
    ("mobile_viewport_meta", "Tells phones how to scale the page", "SUPER_HIGH"),
    ("mobile_overflow", "No sideways scrolling on phones", "SUPER_HIGH"),
    ("visual_glitch", "Looks right at all six screen sizes", "SUPER_HIGH"),
    ("visual_quality", "Design quality is professional", "MEDIUM"),
    ("pagespeed_mobile", "Fast on phones (speed score 90 or more)", "MEDIUM"),
    ("quote_path", "Has a clear way to get in touch", "MEDIUM"),
    ("dead_links", "No dead links", "LOW"),
    ("small_text", "Text is large enough on phones", "LOW"),
    ("small_tap_targets", "Buttons and links are large enough to tap", "LOW"),
    ("images_alt", "Images have descriptions", "LOW"),
]


def build_findings(facts):
    try:
        return _build_findings_impl(facts)
    except Exception:
        try:
            return {
                "findings": [],
                "passed": [],
                "not_checked": [
                    {"check": "ssl", "reason": "the secure connection test returned no result"},
                    {"check": "links", "reason": "the link test returned no result"},
                    {"check": "pagespeed_mobile", "reason": "no speed measurement was available: Google PageSpeed did not answer and the local browser measurement returned no result"},
                    {"check": "render", "reason": "the page could not be opened in the test browser, so the phone screen was not measured"},
                    {"check": "visual", "reason": "the screenshots could not be judged"},
                ],
                "checklist": _fallback_checklist(),
                "repair_total_low_usd": 0,
                "repair_total_high_usd": 0,
                "rebuild_low_usd": REBUILD_LOW_USD,
                "rebuild_high_usd": REBUILD_HIGH_USD,
                "recommendation": "repair",
                "recommendation_reason": "Nothing needs repair, so repair is recommended.",
            }
        except Exception:
            return {
                "findings": [],
                "passed": [],
                "not_checked": [],
                "checklist": _fallback_checklist(),
                "repair_total_low_usd": 0,
                "repair_total_high_usd": 0,
                "rebuild_low_usd": 1500,
                "rebuild_high_usd": 5000,
                "recommendation": "repair",
                "recommendation_reason": "Nothing needs repair, so repair is recommended.",
            }


def _is_number(value):
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(float(value))
    except Exception:
        return False


def _as_int(value, default=0):
    try:
        if isinstance(value, bool):
            return int(value)
        if isinstance(value, (int, float)) and math.isfinite(float(value)):
            return int(value)
        return default
    except Exception:
        return default


def _format_money(value):
    try:
        return "$" + format(_as_int(value, 0), ",d")
    except Exception:
        return "$0"


def _clean_screen_names(text):
    try:
        result = str(text)

        def _kind_label(kind_raw, width):
            kind = str(kind_raw).lower()
            mapping = {
                "mobile": "phone",
                "iphone": "phone",
                "android": "phone",
                "laptop": "desktop",
                "computer": "desktop",
                "ipad": "tablet",
            }
            kind = mapping.get(kind, kind)
            return "the " + str(width) + " pixel " + kind

        result = re.sub(
            r"\b([A-Za-z]+)[_\- ](\d+)\s*x\s*\d+\b",
            lambda m: _kind_label(m.group(1), m.group(2)),
            result,
        )
        result = re.sub(
            r"\b(\d+)\s*x\s*\d+[_\- ]([A-Za-z]+)\b",
            lambda m: _kind_label(m.group(2), m.group(1)),
            result,
        )
        result = re.sub(
            r"\b(phone|mobile|desktop|tablet|laptop)(\d+)\s*x\s*\d+\b",
            lambda m: _kind_label(m.group(1), m.group(2)),
            result,
        )
        result = re.sub(
            r"\b(\d+)\s*x\s*\d+\b",
            lambda m: "the " + m.group(1) + " pixel screen",
            result,
        )
        result = result.replace("_", " ")
        result = re.sub(r"\btrue\b", "yes", result, flags=re.IGNORECASE)
        result = re.sub(r"\bfalse\b", "no", result, flags=re.IGNORECASE)
        result = re.sub(r"\bnone\b", "nothing", result, flags=re.IGNORECASE)
        result = re.sub(r"\bnull\b", "nothing", result, flags=re.IGNORECASE)
        result = result.replace(":", " ")
        result = re.sub(r"\s+", " ", result)
        result = result.strip()
        return result
    except Exception:
        return str(text)


def _plain_screen_label(raw):
    try:
        cleaned = _clean_screen_names(str(raw))
        if "_" in cleaned:
            cleaned = cleaned.replace("_", " ")
        return cleaned
    except Exception:
        return "a screen size"


def _bot_wall_reason(data):
    try:
        if not isinstance(data, dict):
            return None
        bot_wall = data.get("bot_wall")
        if not isinstance(bot_wall, dict):
            return None
        if bot_wall.get("detected") is not True:
            return None
        return "could not be checked because a human check blocked the page"
    except Exception:
        return None


def _with_error(base, section):
    try:
        if isinstance(section, dict) and section.get("error") is not None:
            error_text = str(section.get("error"))[:80]
            if error_text:
                return base + ": " + error_text
    except Exception:
        pass
    return base


def _phone_visual_state(item):
    try:
        if not isinstance(item, dict):
            return None
        for key in ("kind", "device", "device_kind", "type", "screen_kind", "screen", "category"):
            try:
                value = item.get(key)
                if isinstance(value, str):
                    lowered = value.strip().lower()
                    if lowered in ("phone", "mobile", "iphone", "android", "smartphone"):
                        return True
                    if lowered in ("desktop", "laptop", "computer", "tablet", "ipad"):
                        return False
            except Exception:
                continue
        for key in ("viewport_width", "width", "w"):
            try:
                value = item.get(key)
                if _is_number(value):
                    if float(value) <= 480:
                        return True
                    if float(value) >= 768:
                        return False
            except Exception:
                continue
        name = item.get("name")
        if isinstance(name, str):
            lowered = name.lower()
            if "phone" in lowered or "iphone" in lowered or "android" in lowered or "mobile" in lowered or "smartphone" in lowered:
                return True
            if "desktop" in lowered or "laptop" in lowered or "computer" in lowered or "tablet" in lowered or "ipad" in lowered:
                return False
            numbers = re.findall(r"\d+", lowered)
            if numbers:
                try:
                    first = int(numbers[0])
                    if first <= 480:
                        return True
                    if first >= 768:
                        return False
                except Exception:
                    pass
        return None
    except Exception:
        return None


def _visual_glitch_severity(visual_ok):
    try:
        items = []
        if isinstance(visual_ok, list):
            for item in visual_ok:
                try:
                    if isinstance(item, dict):
                        items.append(item)
                except Exception:
                    continue
        explicit_phone = []
        unknown_items = []
        for item in items:
            state = _phone_visual_state(item)
            if state is True:
                explicit_phone.append(item)
            elif state is None:
                unknown_items.append(item)
        if explicit_phone:
            phone_items = explicit_phone
        else:
            phone_items = unknown_items
        broken_phone = 0
        scores = []
        for item in phone_items:
            try:
                if item.get("looks_broken") is True:
                    broken_phone += 1
                score = item.get("quality_score")
                if _is_number(score):
                    scores.append(float(score))
            except Exception:
                continue
        if broken_phone >= 2 and scores:
            ordered = sorted(scores)
            count = len(ordered)
            middle = count // 2
            if count % 2 == 1:
                median = ordered[middle]
            else:
                median = (ordered[middle - 1] + ordered[middle]) / 2.0
            if median <= 4:
                return "SUPER_HIGH"
        return "MEDIUM"
    except Exception:
        return "MEDIUM"


def _fallback_checklist():
    reasons = {
        "ssl_https": "the secure connection test returned no result",
        "ssl_cert": "the secure connection test returned no result",
        "mobile_viewport_meta": "the page could not be opened in the test browser, so the phone screen was not measured",
        "mobile_overflow": "the page could not be opened in the test browser, so the phone screen was not measured",
        "visual_glitch": "the screenshots could not be judged",
        "visual_quality": "the screenshots could not be judged",
        "pagespeed_mobile": "no speed measurement was available: Google PageSpeed did not answer and the local browser measurement returned no result",
        "quote_path": "the search for a way to contact the business returned no result",
        "dead_links": "the link test returned no result",
        "small_text": "the page could not be opened in the test browser, so the phone screen was not measured",
        "small_tap_targets": "the page could not be opened in the test browser, so the phone screen was not measured",
        "images_alt": "the page could not be opened in the test browser, so the phone screen was not measured",
    }
    entries = []
    for check, label, severity in _CHECKLIST_DEFS:
        entries.append(
            {
                "label": label,
                "status": "not_checked",
                "measured": reasons.get(check, "could not be checked."),
                "severity": severity,
                "category": _CATEGORIES.get(check, "Accessibility"),
            }
        )
    return entries


def _build_checklist(data, findings, passed, not_checked):
    try:
        data_safe = data if isinstance(data, dict) else {}
        finding_checks = set()
        try:
            for finding in findings:
                if isinstance(finding, dict):
                    finding_checks.add(finding.get("check"))
        except Exception:
            pass
        passed_checks = set()
        try:
            for check, label in _PASSED_LABELS.items():
                if label in passed:
                    passed_checks.add(check)
        except Exception:
            pass
        nc_reasons = {}
        try:
            for item in not_checked:
                if isinstance(item, dict) and item.get("check") not in nc_reasons:
                    nc_reasons[item.get("check")] = str(item.get("reason"))
        except Exception:
            pass

        def nc_reason(name, fallback):
            try:
                value = nc_reasons.get(name)
                if value:
                    return value
            except Exception:
                pass
            return fallback

        bot_reason = _bot_wall_reason(data_safe)
        measured_map = {}
        for check, label, severity in _CHECKLIST_DEFS:
            measured_map[check] = "could not be checked."

        # SSL measured.
        try:
            ssl = data_safe.get("ssl")
            if isinstance(ssl, dict) and ssl.get("error") is None and isinstance(ssl.get("https"), bool):
                https = ssl.get("https")
                redirects = _as_int(ssl.get("redirects"), 0)
                if https:
                    measured_map["ssl_https"] = "the page uses a secure connection"
                else:
                    measured_map["ssl_https"] = "the page does not use a secure connection"
                if https is False:
                    measured_map["ssl_cert"] = "could not be checked because the page does not use a secure connection."
                elif isinstance(ssl.get("cert_valid"), bool):
                    if ssl.get("cert_valid"):
                        measured_map["ssl_cert"] = "the page has a good security certificate"
                    else:
                        measured_map["ssl_cert"] = "the page does not have a good security certificate"
                else:
                    measured_map["ssl_cert"] = nc_reason("ssl", _with_error("the secure connection test returned no result", ssl))
            else:
                reason = nc_reason("ssl", _with_error("the secure connection test returned no result", ssl))
                measured_map["ssl_https"] = reason
                measured_map["ssl_cert"] = reason
        except Exception:
            reason = nc_reason("ssl", _with_error("the secure connection test returned no result", data_safe.get("ssl")))
            measured_map["ssl_https"] = reason
            measured_map["ssl_cert"] = reason

        # Links measured.
        try:
            links = data_safe.get("links")
            if isinstance(links, dict) and links.get("error") is None and isinstance(links.get("dead"), list):
                measured_map["dead_links"] = str(len(links.get("dead"))) + " of " + str(_as_int(links.get("checked"), 0)) + " links are broken"
            else:
                measured_map["dead_links"] = nc_reason("links", _with_error("the link test returned no result", links))
        except Exception:
            measured_map["dead_links"] = nc_reason("links", _with_error("the link test returned no result", data_safe.get("links")))

        # PageSpeed measured.
        try:
            pagespeed = data_safe.get("pagespeed_mobile")
            if isinstance(pagespeed, dict) and pagespeed.get("error") is None and _is_number(pagespeed.get("score")):
                score = pagespeed.get("score")
                score_text = str(int(score)) if float(score).is_integer() else str(score)
                measured_map["pagespeed_mobile"] = "the speed on phones is " + score_text + " out of 100"
            else:
                measured_map["pagespeed_mobile"] = nc_reason("pagespeed_mobile", _with_error("no speed measurement was available: Google PageSpeed did not answer and the local browser measurement returned no result", pagespeed))
        except Exception:
            measured_map["pagespeed_mobile"] = nc_reason("pagespeed_mobile", _with_error("no speed measurement was available: Google PageSpeed did not answer and the local browser measurement returned no result", data_safe.get("pagespeed_mobile")))

        # Render measured.
        try:
            render = data_safe.get("render")
            if isinstance(render, dict) and render.get("error") is None:
                viewport_meta = render.get("viewport_meta")
                if isinstance(viewport_meta, bool):
                    if viewport_meta is False:
                        base_font = render.get("base_font_px")
                        if _is_number(base_font):
                            base_text = str(int(base_font)) if float(base_font).is_integer() else str(base_font)
                        else:
                            base_text = "0"
                        measured_map["mobile_viewport_meta"] = "the page does not tell phones how to scale and the text is " + base_text + " pixels on phones"
                    else:
                        base_font = render.get("base_font_px")
                        if _is_number(base_font):
                            base_text = str(int(base_font)) if float(base_font).is_integer() else str(base_font)
                            measured_map["mobile_viewport_meta"] = "the page tells phones how to scale and the text is " + base_text + " pixels on phones"
                        else:
                            measured_map["mobile_viewport_meta"] = "the page tells phones how to scale"
                else:
                    measured_map["mobile_viewport_meta"] = nc_reason("render", _with_error("the page could not be opened in the test browser, so the phone screen was not measured", render))
                phone_viewports = []
                viewports = render.get("viewports")
                if isinstance(viewports, list):
                    for viewport in viewports:
                        try:
                            if not isinstance(viewport, dict):
                                continue
                            if viewport.get("error") is not None:
                                continue
                            if viewport.get("kind") == "phone":
                                phone_viewports.append(viewport)
                        except Exception:
                            continue
                if phone_viewports:
                    overflow_count = 0
                    max_wide = 0
                    max_small_text = 0
                    max_small_tap = 0
                    small_text_count = 0
                    small_tap_count = 0
                    for viewport in phone_viewports:
                        try:
                            if viewport.get("horizontal_overflow") is True:
                                overflow_count += 1
                            wide = _as_int(viewport.get("wide_elements"), 0)
                            if wide > max_wide:
                                max_wide = wide
                            small_text = _as_int(viewport.get("small_text_elements"), 0)
                            if small_text > 5:
                                small_text_count += 1
                            if small_text > max_small_text:
                                max_small_text = small_text
                            small_tap = _as_int(viewport.get("small_tap_targets"), 0)
                            if small_tap > 5:
                                small_tap_count += 1
                            if small_tap > max_small_tap:
                                max_small_tap = small_tap
                        except Exception:
                            continue
                    measured_map["mobile_overflow"] = str(overflow_count) + " of " + str(len(phone_viewports)) + " phone sizes scroll sideways"
                    measured_map["small_text"] = str(small_text_count) + " of " + str(len(phone_viewports)) + " phone sizes have text that is too small, with up to " + str(max_small_text) + " pieces of small text"
                    measured_map["small_tap_targets"] = str(small_tap_count) + " of " + str(len(phone_viewports)) + " phone sizes have pieces that are too small to tap, with up to " + str(max_small_tap) + " pieces that are too small to tap"
                else:
                    reason = nc_reason("render", _with_error("the page could not be opened in the test browser, so the phone screen was not measured", render))
                    measured_map["mobile_overflow"] = reason
                    measured_map["small_text"] = reason
                    measured_map["small_tap_targets"] = reason
                images_without_alt = render.get("images_without_alt")
                if _is_number(images_without_alt):
                    measured_map["images_alt"] = str(_as_int(images_without_alt, 0)) + " of " + str(_as_int(render.get("images_total"), 0)) + " images have no description"
                else:
                    measured_map["images_alt"] = nc_reason("render", _with_error("the page could not be opened in the test browser, so the phone screen was not measured", render))
            else:
                reason = nc_reason("render", _with_error("the page could not be opened in the test browser, so the phone screen was not measured", render))
                measured_map["mobile_viewport_meta"] = reason
                measured_map["mobile_overflow"] = reason
                measured_map["small_text"] = reason
                measured_map["small_tap_targets"] = reason
                measured_map["images_alt"] = reason
        except Exception:
            reason = nc_reason("render", _with_error("the page could not be opened in the test browser, so the phone screen was not measured", data_safe.get("render")))
            measured_map["mobile_viewport_meta"] = reason
            measured_map["mobile_overflow"] = reason
            measured_map["small_text"] = reason
            measured_map["small_tap_targets"] = reason
            measured_map["images_alt"] = reason

        # Visual measured.
        visual_glitch_severity = "MEDIUM"
        try:
            if bot_reason is not None:
                measured_map["visual_glitch"] = bot_reason
                measured_map["visual_quality"] = bot_reason
            else:
                visual = data_safe.get("visual")
                visual_ok = []
                if isinstance(visual, list):
                    for item in visual:
                        try:
                            if isinstance(item, dict) and item.get("ok") is True:
                                visual_ok.append(item)
                        except Exception:
                            continue
                if not visual_ok:
                    reason = nc_reason("visual", "the screenshots could not be judged")
                    measured_map["visual_glitch"] = reason
                    measured_map["visual_quality"] = reason
                else:
                    visual_glitch_severity = _visual_glitch_severity(visual_ok)
                    broken = []
                    for item in visual_ok:
                        try:
                            if item.get("looks_broken") is True:
                                broken.append(item)
                        except Exception:
                            continue
                    measured_map["visual_glitch"] = str(len(broken)) + " of " + str(len(visual_ok)) + " screen sizes look broken"
                    if broken:
                        measured_map["visual_quality"] = "could not be checked because some screen sizes look broken."
                    else:
                        scores = []
                        for item in visual_ok:
                            try:
                                score = item.get("quality_score")
                                if _is_number(score):
                                    scores.append(float(score))
                            except Exception:
                                continue
                        if scores:
                            average = sum(scores) / float(len(scores))
                            measured_map["visual_quality"] = "the look is " + format(round(average, 1), ".1f") + " out of 10 on average across " + str(len(visual_ok)) + " screen sizes"
                        else:
                            measured_map["visual_quality"] = "the look could not be measured"
        except Exception:
            reason = nc_reason("visual", "the screenshots could not be judged")
            measured_map["visual_glitch"] = reason
            measured_map["visual_quality"] = reason

        # Quote path measured.
        try:
            quote_path = data_safe.get("quote_path")
            if isinstance(quote_path, dict) and quote_path.get("error") is None and isinstance(quote_path.get("found"), bool):
                if quote_path.get("found") is False:
                    signals = quote_path.get("signals")
                    signals_count = len(signals) if isinstance(signals, list) else 0
                    measured_map["quote_path"] = "0 ways to get in touch were found after checking " + str(signals_count) + " places"
                else:
                    measured_map["quote_path"] = "a way to get in touch was found"
            else:
                measured_map["quote_path"] = nc_reason("quote_path", _with_error("the search for a way to contact the business returned no result", quote_path))
        except Exception:
            measured_map["quote_path"] = nc_reason("quote_path", _with_error("the search for a way to contact the business returned no result", data_safe.get("quote_path")))

        entries = []
        for check, label, severity in _CHECKLIST_DEFS:
            if check in finding_checks:
                status = "fail"
            elif check in passed_checks:
                status = "pass"
            else:
                status = "not_checked"
            if bot_reason is not None and check in ("visual_glitch", "visual_quality"):
                status = "not_checked"
            effective_severity = severity
            if check == "visual_glitch" and check in finding_checks:
                effective_severity = visual_glitch_severity
            raw_measured = str(measured_map.get(check, "could not be checked."))
            if raw_measured.startswith(("the secure connection test returned no result", "the link test returned no result", "no speed measurement was available", "the page could not be opened in the test browser", "the screenshots could not be judged", "the search for a way to contact the business returned no result")):
                measured_value = raw_measured
            else:
                measured_value = _clean_screen_names(raw_measured)
            entries.append(
                {
                    "label": label,
                    "status": status,
                    "measured": measured_value,
                    "severity": effective_severity,
                    "category": _CATEGORIES.get(check, "Accessibility"),
                }
            )
        return entries
    except Exception:
        return _fallback_checklist()


def _build_findings_impl(facts):
    findings = []
    passed = []
    not_checked = []

    def _proof_value(item):
        try:
            if isinstance(item, dict):
                for key in ("name", "title", "what", "signal", "value", "url", "issue", "text"):
                    if item.get(key) is not None:
                        return str(item.get(key))
            return str(item)
        except Exception:
            return ""

    def add_finding(check, severity, fact, proof=None):
        try:
            low, high = COST_TABLE[check]
            clean_fact = str(fact)
            clean_fact = clean_fact.replace("SUPER_HIGH", "critical")
            clean_fact = clean_fact.replace("MEDIUM", "important")
            clean_fact = clean_fact.replace("LOW", "minor")
            clean_fact = _clean_screen_names(clean_fact)
            proof_list = []
            try:
                if isinstance(proof, list):
                    for item in proof:
                        if len(proof_list) >= 6:
                            break
                        try:
                            text = _clean_screen_names(str(item).replace("\n", " ").replace("\r", " ").strip())
                            if text:
                                proof_list.append(text[:200])
                        except Exception:
                            continue
            except Exception:
                proof_list = []
            findings.append(
                {
                    "check": check,
                    "severity": severity,
                    "fact": clean_fact,
                    "cost_low_usd": int(low),
                    "cost_high_usd": int(high),
                    "category": _CATEGORIES.get(check, "Accessibility"),
                    "proof": proof_list,
                }
            )
        except Exception:
            pass

    def add_passed(check):
        try:
            label = _PASSED_LABELS.get(check)
            if label is not None and label not in passed:
                passed.append(label)
        except Exception:
            pass

    def add_not_checked(check, reason):
        try:
            for item in not_checked:
                if item.get("check") == check:
                    return
            not_checked.append({"check": check, "reason": reason})
        except Exception:
            pass

    try:
        data = facts if isinstance(facts, dict) else {}
    except Exception:
        data = {}

    # SSL section.
    try:
        ssl = data.get("ssl")
        if not isinstance(ssl, dict):
            add_not_checked("ssl", "the secure connection test returned no result")
        elif ssl.get("error") is not None:
            add_not_checked("ssl", _with_error("the secure connection test returned no result", ssl))
        else:
            https = ssl.get("https")
            if not isinstance(https, bool):
                add_not_checked("ssl", "the secure connection test returned no result")
            else:
                redirects = _as_int(ssl.get("redirects"), 0)
                if https is False:
                    add_finding(
                        "ssl_https",
                        "SUPER_HIGH",
                        "the page does not use a secure connection.",
                        proof=["the page does not use a secure connection", "the page was sent to a secure address " + str(redirects) + " times"],
                    )
                else:
                    add_passed("ssl_https")
                    cert_valid = ssl.get("cert_valid")
                    if isinstance(cert_valid, bool):
                        if cert_valid is False:
                            add_finding(
                                "ssl_cert",
                                "SUPER_HIGH",
                                "the page does not have a good security certificate.",
                                proof=["the page does not have a good security certificate", "the page was sent to a secure address " + str(redirects) + " times"],
                            )
                        else:
                            add_passed("ssl_cert")
    except Exception:
        add_not_checked("ssl", _with_error("the secure connection test returned no result", data.get("ssl") if isinstance(data, dict) else None))

    # Links section.
    try:
        links = data.get("links")
        if not isinstance(links, dict):
            add_not_checked("links", "the link test returned no result")
        elif links.get("error") is not None:
            add_not_checked("links", _with_error("the link test returned no result", links))
        else:
            dead = links.get("dead")
            if not isinstance(dead, list):
                add_not_checked("links", "the link test returned no result")
            else:
                checked = _as_int(links.get("checked"), 0)
                if len(dead) >= 1:
                    urls = []
                    for item in dead[:3]:
                        try:
                            if isinstance(item, dict):
                                url = item.get("url")
                                if url is not None:
                                    urls.append(str(url))
                            elif item is not None:
                                urls.append(str(item))
                        except Exception:
                            pass
                    urls_text = ", ".join(urls) if urls else "nothing listed"
                    proof = [str(checked) + " links were checked"]
                    try:
                        for item in dead:
                            if len(proof) >= 6:
                                break
                            try:
                                if isinstance(item, dict):
                                    url = item.get("url")
                                    if url is None:
                                        url = item.get("href")
                                    if url is None:
                                        url = item.get("link")
                                    if url is None:
                                        continue
                                    status = None
                                    for key in ("status", "status_code", "code", "http_status", "statusCode"):
                                        if item.get(key) is not None:
                                            status = item.get(key)
                                            break
                                    text = "a broken link is " + str(url)
                                    if status is not None:
                                        text = text + " and the number was " + str(status)
                                    proof.append(text)
                                elif item is not None:
                                    proof.append("a broken link is " + str(item))
                            except Exception:
                                continue
                    except Exception:
                        pass
                    fact_text = str(len(dead)) + " of " + str(checked) + " links are broken"
                    if urls:
                        fact_text = fact_text + ", such as " + urls_text
                    fact_text = fact_text + "."
                    add_finding(
                        "dead_links",
                        "LOW",
                        fact_text,
                        proof=proof,
                    )
                else:
                    add_passed("dead_links")
    except Exception:
        add_not_checked("links", _with_error("the link test returned no result", data.get("links") if isinstance(data, dict) else None))

    # PageSpeed section.
    try:
        pagespeed = data.get("pagespeed_mobile")
        if not isinstance(pagespeed, dict):
            add_not_checked("pagespeed_mobile", "no speed measurement was available: Google PageSpeed did not answer and the local browser measurement returned no result")
        elif pagespeed.get("error") is not None:
            add_not_checked("pagespeed_mobile", _with_error("no speed measurement was available: Google PageSpeed did not answer and the local browser measurement returned no result", pagespeed))
        else:
            score = pagespeed.get("score")
            if not _is_number(score):
                add_not_checked("pagespeed_mobile", "no speed measurement was available: Google PageSpeed did not answer and the local browser measurement returned no result")
            elif float(score) < 90:
                score_text = str(int(score)) if float(score).is_integer() else str(score)
                proof = ["the speed on phones is " + score_text + " out of 100"]
                add_finding(
                    "pagespeed_mobile",
                    "MEDIUM",
                    "the speed on phones is " + score_text + " out of 100, so the page is slow on phones.",
                    proof=proof,
                )
            else:
                add_passed("pagespeed_mobile")
    except Exception:
        add_not_checked("pagespeed_mobile", _with_error("no speed measurement was available: Google PageSpeed did not answer and the local browser measurement returned no result", data.get("pagespeed_mobile") if isinstance(data, dict) else None))

    # Render section.
    phone_viewports = []
    try:
        render = data.get("render")
        if not isinstance(render, dict):
            add_not_checked("render", "the page could not be opened in the test browser, so the phone screen was not measured")
        elif render.get("error") is not None:
            add_not_checked("render", _with_error("the page could not be opened in the test browser, so the phone screen was not measured", render))
        else:
            viewport_meta = render.get("viewport_meta")
            if isinstance(viewport_meta, bool):
                if viewport_meta is False:
                    base_font = render.get("base_font_px")
                    if _is_number(base_font):
                        base_text = str(int(base_font)) if float(base_font).is_integer() else str(base_font)
                    else:
                        base_text = "0"
                    add_finding(
                        "mobile_viewport_meta",
                        "SUPER_HIGH",
                        "the page does not tell phones how to scale and the text is " + base_text + " pixels on phones.",
                        proof=["the page does not tell phones how to scale", "the text is " + base_text + " pixels on phones"],
                    )
                else:
                    add_passed("mobile_viewport_meta")

            viewports = render.get("viewports")
            if isinstance(viewports, list):
                for viewport in viewports:
                    try:
                        if not isinstance(viewport, dict):
                            continue
                        if viewport.get("error") is not None:
                            continue
                        if viewport.get("kind") == "phone":
                            phone_viewports.append(viewport)
                    except Exception:
                        continue

            if phone_viewports:
                overflow_viewports = []
                max_wide = 0
                max_small_text = 0
                max_small_tap = 0
                small_text_count = 0
                small_tap_count = 0
                for viewport in phone_viewports:
                    try:
                        if viewport.get("horizontal_overflow") is True:
                            overflow_viewports.append(viewport)
                        wide = _as_int(viewport.get("wide_elements"), 0)
                        if wide > max_wide:
                            max_wide = wide
                        small_text = _as_int(viewport.get("small_text_elements"), 0)
                        if small_text > 5:
                            small_text_count += 1
                        if small_text > max_small_text:
                            max_small_text = small_text
                        small_tap = _as_int(viewport.get("small_tap_targets"), 0)
                        if small_tap > 5:
                            small_tap_count += 1
                        if small_tap > max_small_tap:
                            max_small_tap = small_tap
                    except Exception:
                        continue

                if overflow_viewports:
                    proof = [
                        str(len(overflow_viewports)) + " of " + str(len(phone_viewports)) + " phone sizes scroll sideways",
                        "up to " + str(max_wide) + " pieces are too wide",
                    ]
                    try:
                        for viewport in overflow_viewports:
                            if len(proof) >= 6:
                                break
                            try:
                                name = viewport.get("name")
                                if name is not None:
                                    proof.append("a phone size that scrolls sideways is " + _plain_screen_label(str(name)))
                            except Exception:
                                continue
                    except Exception:
                        pass
                    add_finding(
                        "mobile_overflow",
                        "SUPER_HIGH",
                        str(len(overflow_viewports)) + " of " + str(len(phone_viewports)) + " phone sizes scroll sideways, with up to " + str(max_wide) + " pieces that are too wide.",
                        proof=proof,
                    )
                else:
                    add_passed("mobile_overflow")

                if small_text_count >= 1:
                    add_finding(
                        "small_text",
                        "LOW",
                        str(small_text_count) + " of " + str(len(phone_viewports)) + " phone sizes have text that is too small, with up to " + str(max_small_text) + " pieces of small text.",
                        proof=[
                            str(small_text_count) + " of " + str(len(phone_viewports)) + " phone sizes have text that is too small",
                            "up to " + str(max_small_text) + " pieces of small text",
                            "more than 5 pieces counts as too small",
                        ],
                    )
                else:
                    add_passed("small_text")

                if small_tap_count >= 1:
                    add_finding(
                        "small_tap_targets",
                        "LOW",
                        str(small_tap_count) + " of " + str(len(phone_viewports)) + " phone sizes have pieces that are too small to tap, with up to " + str(max_small_tap) + " pieces that are too small to tap.",
                        proof=[
                            str(small_tap_count) + " of " + str(len(phone_viewports)) + " phone sizes have pieces that are too small to tap",
                            "up to " + str(max_small_tap) + " pieces that are too small to tap",
                            "more than 5 pieces counts as too small",
                        ],
                    )
                else:
                    add_passed("small_tap_targets")

            images_without_alt = render.get("images_without_alt")
            if _is_number(images_without_alt):
                if float(images_without_alt) > 0:
                    images_total = _as_int(render.get("images_total"), 0)
                    add_finding(
                        "images_alt",
                        "LOW",
                        str(_as_int(images_without_alt, 0)) + " of " + str(images_total) + " images have no description.",
                        proof=[str(_as_int(images_without_alt, 0)) + " of " + str(images_total) + " images have no description"],
                    )
                else:
                    add_passed("images_alt")
    except Exception:
        add_not_checked("render", _with_error("the page could not be opened in the test browser, so the phone screen was not measured", data.get("render") if isinstance(data, dict) else None))

    # Visual section.
    try:
        visual = data.get("visual")
        visual_ok = []
        if isinstance(visual, list):
            for item in visual:
                try:
                    if isinstance(item, dict) and item.get("ok") is True:
                        visual_ok.append(item)
                except Exception:
                    continue
        bot_reason_visual = _bot_wall_reason(data)
        if bot_reason_visual is not None:
            add_not_checked("visual", bot_reason_visual)
        elif not visual_ok:
            add_not_checked("visual", "the screenshots could not be judged")
        else:
            broken = []
            for item in visual_ok:
                try:
                    if item.get("looks_broken") is True:
                        broken.append(item)
                except Exception:
                    continue
            has_glitch = False
            if broken:
                has_glitch = True
                names = []
                for item in broken:
                    try:
                        name = item.get("name")
                        if name is not None:
                            names.append(_plain_screen_label(str(name)))
                    except Exception:
                        continue
                names_text = ", ".join(names) if names else "an unknown screen size"
                proof = [str(len(broken)) + " of " + str(len(visual_ok)) + " screen sizes look broken"]
                try:
                    for item in broken:
                        if len(proof) >= 6:
                            break
                        try:
                            name = item.get("name")
                            if name is not None:
                                proof.append("a screen size that looks broken is " + _plain_screen_label(str(name)))
                        except Exception:
                            continue
                except Exception:
                    pass
                add_finding(
                    "visual_glitch",
                    _visual_glitch_severity(visual_ok),
                    str(len(broken)) + " of " + str(len(visual_ok)) + " screen sizes look broken, such as " + names_text + ".",
                    proof=proof,
                )
            else:
                add_passed("visual_glitch")

            if not has_glitch:
                scores = []
                for item in visual_ok:
                    try:
                        score = item.get("quality_score")
                        if _is_number(score):
                            scores.append(float(score))
                    except Exception:
                        continue
                if scores:
                    average = sum(scores) / float(len(scores))
                    if average < 6:
                        proof = [
                            "the look is " + format(round(average, 1), ".1f") + " out of 10 on average",
                            str(len(visual_ok)) + " screen sizes were checked",
                        ]
                        try:
                            for value in scores:
                                if len(proof) >= 6:
                                    break
                                text = str(int(value)) if float(value).is_integer() else str(value)
                                proof.append("the look is " + text + " out of 10 on a screen size")
                        except Exception:
                            pass
                        add_finding(
                            "visual_quality",
                            "MEDIUM",
                            "the look is " + format(round(average, 1), ".1f") + " out of 10 on average across " + str(len(visual_ok)) + " screen sizes.",
                            proof=proof,
                        )
                    else:
                        add_passed("visual_quality")
    except Exception:
        add_not_checked("visual", "the screenshots could not be judged")

    # Quote path section.
    try:
        quote_path = data.get("quote_path")
        if not isinstance(quote_path, dict):
            add_not_checked("quote_path", "the search for a way to contact the business returned no result")
        elif quote_path.get("error") is not None:
            add_not_checked("quote_path", _with_error("the search for a way to contact the business returned no result", quote_path))
        else:
            found = quote_path.get("found")
            if isinstance(found, bool):
                if found is False:
                    signals = quote_path.get("signals")
                    signals_count = len(signals) if isinstance(signals, list) else 0
                    proof = ["0 ways to get in touch were found", str(signals_count) + " places were checked"]
                    add_finding(
                        "quote_path",
                        "MEDIUM",
                        "no way to get in touch was found after checking " + str(signals_count) + " places.",
                        proof=proof,
                    )
                else:
                    add_passed("quote_path")
    except Exception:
        pass

    try:
        findings.sort(key=lambda item: _SEVERITY_ORDER.get(item.get("severity"), 99))
    except Exception:
        pass

    repair_total_low_usd = 0
    repair_total_high_usd = 0
    super_high_count = 0
    try:
        for finding in findings:
            repair_total_low_usd += _as_int(finding.get("cost_low_usd"), 0)
            repair_total_high_usd += _as_int(finding.get("cost_high_usd"), 0)
            if finding.get("severity") == "SUPER_HIGH":
                super_high_count += 1
    except Exception:
        pass

    try:
        if repair_total_low_usd >= REBUILD_LOW_USD:
            recommendation = "rebuild"
        else:
            recommendation = "repair"
    except Exception:
        recommendation = "repair"

    try:
        if not findings:
            if not_checked:
                check_suffix = "s" if len(not_checked) != 1 else ""
                recommendation_reason = (
                    "No problems were found in what could be checked, but "
                    + str(len(not_checked))
                    + " check"
                    + check_suffix
                    + " could not be run, so repair is recommended."
                )
            else:
                recommendation_reason = "Nothing needs repair, so repair is recommended."
        elif recommendation == "rebuild":
            recommendation_reason = (
                "Rebuild is recommended because fixing everything costs about "
                + _format_money(repair_total_low_usd)
                + " to "
                + _format_money(repair_total_high_usd)
                + ", which is more than a rebuild at "
                + _format_money(REBUILD_LOW_USD)
                + " to "
                + _format_money(REBUILD_HIGH_USD)
                + "."
            )
        else:
            recommendation_reason = (
                "Repair is recommended because fixing everything costs about "
                + _format_money(repair_total_low_usd)
                + " to "
                + _format_money(repair_total_high_usd)
                + ", which is less than a rebuild at "
                + _format_money(REBUILD_LOW_USD)
                + " to "
                + _format_money(REBUILD_HIGH_USD)
                + "."
            )
    except Exception:
        recommendation_reason = "Nothing needs repair, so repair is recommended."
    try:
        recommendation_reason = _clean_screen_names(recommendation_reason)
    except Exception:
        pass

    try:
        bot_reason = _bot_wall_reason(data)
        if bot_reason is not None:
            replaced = False
            for item in not_checked:
                try:
                    if item.get("check") == "visual":
                        item["reason"] = bot_reason
                        replaced = True
                        break
                except Exception:
                    continue
            if not replaced:
                not_checked.append({"check": "visual", "reason": bot_reason})
    except Exception:
        pass

    try:
        checklist = _build_checklist(data, findings, passed, not_checked)
    except Exception:
        checklist = _fallback_checklist()

    return {
        "findings": findings,
        "passed": passed,
        "not_checked": not_checked,
        "checklist": checklist,
        "repair_total_low_usd": int(repair_total_low_usd),
        "repair_total_high_usd": int(repair_total_high_usd),
        "rebuild_low_usd": REBUILD_LOW_USD,
        "rebuild_high_usd": REBUILD_HIGH_USD,
        "recommendation": recommendation,
        "recommendation_reason": recommendation_reason,
    }
