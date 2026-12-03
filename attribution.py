import re

EMBER_CHECKS = {
    "visual_glitch": "Ember looked at the screenshots",
    "visual_quality": "Ember looked at the screenshots",
    "customer_journey": "Ember used the site like a visitor",
    "content_typos": "Ember read the page",
    "content_placeholders": "Ember read the page",
    "content_missing_basics": "Ember read the page",
    "content_untranslated": "Ember read the page",
    "content_outdated": "Ember read the page",
    "privacy_policy_unfinished": "Ember read the privacy policy",
    "inner_pages_content": "Ember read the inner pages",
    "language_edition": "Ember read the second-language edition",
    "stale_pages": "Ember judged which pages are leftovers",
    "catalog_payment_requests": "Ember read every listing in the catalog",
    "catalog_personal_data": "Ember read every listing in the catalog",
    "catalog_serial_numbers": "Ember read every listing in the catalog",
    "catalog_test_items": "Ember read every listing in the catalog",
}

_NOT_FOUND_PHRASE = "Ember judged the missing-page screen"
_CODE_PHRASE = "Code measured it"


def _get_check_name(finding):
    try:
        if not isinstance(finding, dict):
            return ""
        keys = (
            "check",
            "check_name",
            "checkname",
            "check_id",
            "check_type",
            "rule",
            "rule_name",
            "rule_id",
            "name",
            "id",
            "type",
            "kind",
            "category",
        )
        for key in keys:
            if key in finding:
                value = finding[key]
                if isinstance(value, dict):
                    for sub_key in ("name", "check", "check_name", "rule", "id", "type"):
                        if sub_key in value and value[sub_key] is not None:
                            value = value[sub_key]
                            break
                if value is not None:
                    text = str(value).strip()
                    if text:
                        return text
        return ""
    except Exception:
        return ""


def _get_fact_text(finding):
    try:
        if not isinstance(finding, dict):
            return ""
        keys = (
            "fact",
            "facts",
            "detail",
            "details",
            "evidence",
            "message",
            "description",
            "text",
            "summary",
            "reason",
            "note",
            "notes",
            "value",
            "finding",
            "judgement",
            "judgment",
            "assessment",
            "observation",
            "result",
            "helpful",
            "helpfulness",
            "judged",
        )
        parts = []
        for key in keys:
            if key in finding and finding[key] is not None:
                parts.append(str(finding[key]))
        if parts:
            return " ".join(parts)
        excluded = {
            "check",
            "check_name",
            "checkname",
            "check_id",
            "check_type",
            "rule",
            "rule_name",
            "rule_id",
            "name",
            "id",
            "type",
            "kind",
            "category",
            "found_by",
            "found_how",
            "severity",
            "location",
            "url",
            "page",
            "path",
        }
        other = []
        for key, value in finding.items():
            if key not in excluded and value is not None:
                other.append(str(value))
        return " ".join(other)
    except Exception:
        return ""


def _is_judged_not_helpful(finding, fact_text):
    try:
        try:
            if isinstance(finding, dict):
                if finding.get("not_helpful") is True:
                    return True
                if finding.get("is_not_helpful") is True:
                    return True
                for key in ("helpful", "is_helpful", "page_helpful"):
                    if key in finding:
                        value = finding[key]
                        if value is False:
                            return True
                        if isinstance(value, str):
                            lowered_value = value.strip().lower()
                            if lowered_value in ("false", "no", "not helpful", "unhelpful", "not_helpful", "not-helpful"):
                                return True
        except Exception:
            pass
        text = str(fact_text).lower() if fact_text is not None else ""
        normalized = text.replace("_", " ").replace("-", " ")
        normalized = re.sub(r"\s+", " ", normalized)
        if "unhelpful" in normalized:
            return True
        if "not helpful" in normalized:
            return True
        if re.search(r"\bnot\b(?:\s+\w+){0,3}\s+helpful\b", normalized):
            return True
        if re.search(r"helpful[^a-z]{0,5}(false|no)\b", normalized):
            return True
        return False
    except Exception:
        return False


def _classify_finding(finding):
    try:
        check = _get_check_name(finding)
        if check in EMBER_CHECKS:
            return ("ember", EMBER_CHECKS[check])
        lowered = check.lower() if isinstance(check, str) else ""
        if lowered in EMBER_CHECKS:
            return ("ember", EMBER_CHECKS[lowered])
        if lowered == "not_found_page":
            fact_text = _get_fact_text(finding)
            if _is_judged_not_helpful(finding, fact_text):
                return ("ember", _NOT_FOUND_PHRASE)
        return ("code", _CODE_PHRASE)
    except Exception:
        return ("code", _CODE_PHRASE)


def attribute_findings(findings):
    try:
        if findings is None:
            return []
        if isinstance(findings, dict):
            items = [findings]
        elif isinstance(findings, (str, bytes)):
            return []
        else:
            items = list(findings)
        result = []
        for item in items:
            try:
                if isinstance(item, dict):
                    new_item = dict(item)
                    found_by, found_how = _classify_finding(new_item)
                    new_item["found_by"] = found_by
                    new_item["found_how"] = found_how
                    result.append(new_item)
                else:
                    result.append(item)
            except Exception:
                try:
                    result.append(item)
                except Exception:
                    pass
        return result
    except Exception:
        return []


def count_sources(findings):
    try:
        counts = {"ember": 0, "code": 0}
        if findings is None:
            return counts
        if isinstance(findings, dict):
            items = [findings]
        elif isinstance(findings, (str, bytes)):
            return counts
        else:
            items = list(findings)
        for item in items:
            try:
                if isinstance(item, dict):
                    found_by = item.get("found_by") if "found_by" in item else None
                    if isinstance(found_by, str):
                        normalized = found_by.strip().lower()
                        if normalized == "ember":
                            counts["ember"] += 1
                            continue
                        if normalized == "code":
                            counts["code"] += 1
                            continue
                        if "ember" in normalized:
                            counts["ember"] += 1
                            continue
                        if "code" in normalized:
                            counts["code"] += 1
                            continue
                    computed, _phrase = _classify_finding(item)
                    if computed == "ember":
                        counts["ember"] += 1
                    else:
                        counts["code"] += 1
                else:
                    continue
            except Exception:
                continue
        return counts
    except Exception:
        return {"ember": 0, "code": 0}
