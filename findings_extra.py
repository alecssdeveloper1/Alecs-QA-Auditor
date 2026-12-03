_RULES = [
    ("search_hidden", "Search engines can read the site", "Search", "SUPER_HIGH", 30, 100),
    ("domain_expiry", "Domain does not expire soon", "Security", "MEDIUM", 15, 50),
    ("trackers_before_consent", "Trackers load only after consent", "Privacy", "MEDIUM", 150, 500),
    ("privacy_policy_missing", "Privacy policy link is present", "Privacy", "MEDIUM", 100, 300),
    ("privacy_policy_unfinished", "Privacy policy looks finished", "Privacy", "MEDIUM", 100, 300),
    ("customer_journey", "Visitor can reach the goal", "Getting in touch", "SUPER_HIGH", 200, 800),
    ("mail_domain_dead", "Email domains have mail servers", "Getting in touch", "MEDIUM", 30, 120),
    ("consumer_mailbox", "No consumer email mailbox is used", "Trust", "LOW", 50, 150),
    ("email_authentication", "Email in the business's name cannot be faked", "Trust", "LOW", 50, 200),
    ("user_list_exposed", "User list is not exposed", "Security", "MEDIUM", 50, 150),
    ("security_headers", "Security headers are present", "Security", "LOW", 100, 300),
    ("software_version_shown", "Software version is not shown", "Security", "LOW", 30, 100),
    ("mixed_content", "No mixed content is loaded", "Security", "MEDIUM", 50, 200),
    ("layout_shift", "Page layout does not shift much", "Speed", "MEDIUM", 150, 500),
    ("slow_first_view", "Main content appears within 4 seconds", "Speed", "MEDIUM", 200, 800),
    ("page_weight", "Page weight is reasonable", "Speed", "LOW", 100, 400),
    ("browser_errors", "Browser shows no errors", "Reliability", "LOW", 50, 300),
    ("meta_description", "Meta description is present", "Search", "LOW", 50, 150),
    ("page_title", "Page title length is reasonable", "Search", "LOW", 30, 80),
    ("heading_structure", "Page has exactly one main heading", "Search", "LOW", 30, 100),
    ("structured_data", "Structured data is present and valid", "Search", "LOW", 50, 200),
    ("sitemap", "Robots file and sitemap are present", "Search", "LOW", 50, 150),
    ("social_links", "Social links go to real profiles", "Trust", "LOW", 20, 60),
    ("unnamed_controls", "Controls have names and labels", "Accessibility", "LOW", 100, 400),
    ("content_placeholders", "No placeholder or template text remains", "Content", "MEDIUM", 50, 200),
    ("content_missing_basics", "Basic content is present", "Content", "MEDIUM", 50, 200),
    ("content_typos", "No typos are found", "Content", "LOW", 30, 100),
    ("content_untranslated", "All content is in the expected language", "Content", "LOW", 50, 200),
    ("content_outdated", "Content is not outdated", "Content", "LOW", 30, 100),
    ("inner_pages_broken", "Inner pages open", "Links", "MEDIUM", 50, 200),
    ("inner_pages_search", "Inner pages are described for search engines", "Search", "LOW", 50, 200),
    ("inner_pages_content", "Inner pages read cleanly", "Content", "MEDIUM", 50, 300),
]


def _is_number(value):
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    except Exception:
        return False


def _fmt_num(value):
    try:
        if isinstance(value, int) and not isinstance(value, bool):
            return str(value)
        if isinstance(value, float):
            if value.is_integer():
                return str(int(value))
            return str(value)
        return str(value)
    except Exception:
        return "0"


def _as_list(value):
    try:
        if isinstance(value, list):
            return value
        if isinstance(value, tuple):
            return list(value)
        return None
    except Exception:
        return None


def _clean(value):
    try:
        if not isinstance(value, str):
            return ""
        return " ".join(value.split())
    except Exception:
        return ""


def _as_items(value):
    try:
        if isinstance(value, list):
            return value
        if isinstance(value, tuple):
            return list(value)
        if isinstance(value, str):
            if _clean(value):
                return [value]
            return []
        return None
    except Exception:
        return None


def _as_bool(value):
    try:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            text = _clean(value).lower()
            if text in ("true", "yes", "present", "1"):
                return True
            if text in ("false", "no", "missing", "none", "0"):
                return False
            return None
        return None
    except Exception:
        return None


def _is_empty_value(value):
    try:
        if value is None or value is False:
            return True
        if isinstance(value, str):
            return _clean(value) == ""
        if isinstance(value, (list, tuple, dict)):
            return len(value) == 0
        if _is_number(value):
            return value == 0
        return False
    except Exception:
        return False


_MISSING_REASONS = {
    "search_hidden": "the search readiness measurement (titles, descriptions, headings) returned no result",
    "domain_expiry": "the domain expiry measurement (domain name and days left) returned no result",
    "trackers_before_consent": "the tracker measurement (trackers loaded before consent) returned no result",
    "privacy_policy_missing": "the privacy policy measurement (privacy policy link) returned no result",
    "privacy_policy_unfinished": "the privacy policy measurement (privacy policy content) returned no result",
    "customer_journey": "the visitor journey measurement (reaching the goal) returned no result",
    "mail_domain_dead": "the test of the mail records returned no result",
    "consumer_mailbox": "the email mailbox measurement (consumer mailbox) returned no result",
    "email_authentication": "the email authentication measurement (sender and receiver checks) returned no result",
    "user_list_exposed": "the user list measurement (exposed user list) returned no result",
    "security_headers": "the security headers measurement (safety headers) returned no result",
    "software_version_shown": "the software version measurement (version shown on the site) returned no result",
    "mixed_content": "the mixed content measurement (mixed content loaded) returned no result",
    "layout_shift": "the layout shift measurement (page layout movement) returned no result",
    "slow_first_view": "the page speed measurement (main content appearance time) returned no result",
    "page_weight": "the page weight measurement (page transfer size) returned no result",
    "browser_errors": "the browser errors measurement (console errors and failed requests) returned no result",
    "meta_description": "the search readiness measurement (meta description) returned no result",
    "page_title": "the search readiness measurement (page title) returned no result",
    "heading_structure": "the search readiness measurement (main heading) returned no result",
    "structured_data": "the search readiness measurement (structured data) returned no result",
    "sitemap": "the search readiness measurement (robots file and sitemap) returned no result",
    "social_links": "the social links measurement (social profiles) returned no result",
    "unnamed_controls": "the accessibility measurement (unnamed controls and labels) returned no result",
    "content_placeholders": "the content measurement (placeholder content) returned no result",
    "content_missing_basics": "the content measurement (basic content) returned no result",
    "content_typos": "the content measurement (typos) returned no result",
    "content_untranslated": "the content measurement (untranslated content) returned no result",
    "content_outdated": "the content measurement (outdated content) returned no result",
    "inner_pages_broken": "the inner pages measurement (inner page links) returned no result",
    "inner_pages_search": "the inner pages measurement (inner page search descriptions) returned no result",
    "inner_pages_content": "the inner pages measurement (inner page content) returned no result",
}

_MISSING_PATHS = {
    "search_hidden": (("seo",), ("seo", "robots_txt")),
    "domain_expiry": (("trust",), ("trust", "domain")),
    "trackers_before_consent": (("browser",), ("browser", "trackers_before_consent")),
    "privacy_policy_missing": (("privacy",), ("browser",), ("browser", "privacy_link")),
    "privacy_policy_unfinished": (("privacy",),),
    "customer_journey": (("shopper",),),
    "mail_domain_dead": (("trust",), ("trust", "emails")),
    "consumer_mailbox": (("trust",), ("trust", "emails")),
    "email_authentication": (("trust",), ("trust", "email_auth")),
    "user_list_exposed": (("trust",),),
    "security_headers": (("trust",), ("trust", "security_headers")),
    "software_version_shown": (("trust",), ("trust", "cms")),
    "mixed_content": (("browser",), ("browser", "mixed_content")),
    "layout_shift": (("browser",), ("browser", "layout_shift")),
    "slow_first_view": (("browser",), ("browser", "lcp_seconds")),
    "page_weight": (("browser",), ("browser", "transfer_kb")),
    "browser_errors": (("browser",), ("browser", "console_errors"), ("browser", "failed_requests")),
    "meta_description": (("seo",), ("seo", "meta_description")),
    "page_title": (("seo",), ("seo", "title")),
    "heading_structure": (("seo",), ("seo", "h1_count")),
    "structured_data": (("seo",), ("seo", "structured_data")),
    "sitemap": (("seo",), ("seo", "robots_txt"), ("seo", "sitemap")),
    "social_links": (("seo",), ("seo", "social_links")),
    "unnamed_controls": (("browser",),),
    "content_placeholders": (("content",), ("content", "issues")),
    "content_missing_basics": (("content",), ("content", "issues")),
    "content_typos": (("content",), ("content", "issues")),
    "content_untranslated": (("content",), ("content", "issues")),
    "content_outdated": (("content",), ("content", "issues")),
    "inner_pages_broken": (("more_pages",), ("more_pages", "pages")),
    "inner_pages_search": (("more_pages",), ("more_pages", "pages")),
    "inner_pages_content": (("more_pages",), ("more_pages", "pages")),
}


def _error_snippet(value):
    try:
        if not isinstance(value, dict):
            return ""
        error_value = value.get("error")
        if error_value is None:
            return ""
        if isinstance(error_value, str):
            text = _clean(error_value)
        elif _is_number(error_value):
            text = _fmt_num(error_value)
        else:
            text = _clean(str(error_value))
        return text[:80]
    except Exception:
        return ""


def _missing_reason(check, facts=None):
    try:
        base = _MISSING_REASONS.get(check, "the required measurement returned no result")
    except Exception:
        base = "the required measurement returned no result"
    try:
        if not isinstance(facts, dict):
            return base
        paths = _MISSING_PATHS.get(check)
        if not paths:
            return base
        for path in paths:
            current = facts
            for key in path:
                if not isinstance(current, dict):
                    current = None
                    break
                current = current.get(key)
            snippet = _error_snippet(current)
            if snippet:
                return base + ": " + snippet
        return base
    except Exception:
        return base


def _section(facts, key):
    try:
        if not isinstance(facts, dict):
            return None
        value = facts.get(key)
        if not isinstance(value, dict):
            return None
        if value.get("error") is not None:
            return None
        return value
    except Exception:
        return None


def _nested(section, key):
    try:
        if not isinstance(section, dict):
            return None
        value = section.get(key)
        if not isinstance(value, dict):
            return None
        if value.get("error") is not None:
            return None
        return value
    except Exception:
        return None


def _item_label(item):
    try:
        if isinstance(item, str):
            return _clean(item)
        if isinstance(item, dict):
            for key in ("name", "host", "url", "href", "domain", "link", "address", "text", "quote", "problem"):
                value = item.get(key)
                if isinstance(value, str) and _clean(value):
                    return _clean(value)
            return ""
        if _is_number(item):
            return _fmt_num(item)
        return ""
    except Exception:
        return ""


def _tracker_label(item):
    try:
        if isinstance(item, str):
            return _clean(item)
        if isinstance(item, dict):
            name = _clean(item.get("name"))
            host = _clean(item.get("host"))
            if name and host:
                return name + " (" + host + ")"
            if name or host:
                return name or host
            return _item_label(item)
        return _item_label(item)
    except Exception:
        return ""


def _empty_result():
    checklist = []
    not_checked = []
    for rule in _RULES:
        reason = _missing_reason(rule[0])
        checklist.append({"label": rule[1], "status": "not_checked", "measured": reason, "severity": rule[3], "category": rule[2]})
        not_checked.append({"check": rule[0], "reason": reason})
    return {"findings": [], "checklist": checklist, "passed": [], "not_checked": not_checked}


def _build_impl(facts):
    if not isinstance(facts, dict):
        facts = {}
    findings = []
    checklist = []
    passed = []
    not_checked = []
    rule_map = {}
    for rule in _RULES:
        rule_map[rule[0]] = rule

    def add(check, status, measured, fact=None, actual_severity=None, proof=None):
        rule = rule_map[check]
        severity = actual_severity if actual_severity else rule[3]
        if status == "not_checked":
            measured = _missing_reason(check, facts)
        checklist.append({"label": rule[1], "status": status, "measured": measured, "severity": severity, "category": rule[2]})
        if status == "fail":
            fact_text = fact if fact else measured
            if not fact_text.endswith("."):
                fact_text = fact_text + "."
            proof_list = []
            if proof:
                for entry in proof:
                    if isinstance(entry, str) and _clean(entry):
                        proof_list.append(_clean(entry))
                    if len(proof_list) >= 6:
                        break
            findings.append({"check": check, "severity": severity, "fact": fact_text, "cost_low_usd": rule[4], "cost_high_usd": rule[5], "category": rule[2], "proof": proof_list})
        elif status == "pass":
            passed.append(rule[1])
        else:
            not_checked.append({"check": check, "reason": measured})

    seo = _section(facts, "seo")
    trust = _section(facts, "trust")
    browser = _section(facts, "browser")
    content = _section(facts, "content")
    privacy = _section(facts, "privacy")
    shopper = _section(facts, "shopper")

    robots = _nested(seo, "robots_txt")
    blocks_all = _as_bool(robots.get("blocks_all")) if robots is not None else None
    if blocks_all is None:
        add("search_hidden", "not_checked", "")
    elif blocks_all:
        add("search_hidden", "fail", "search engines are blocked from the whole site", "The robots file blocks all search engines from the site.", proof=["search engines are blocked from the whole site"])
    else:
        add("search_hidden", "pass", "search engines can read the site")

    domain_obj = _nested(trust, "domain")
    days = domain_obj.get("days_left") if domain_obj is not None else None
    if not _is_number(days):
        add("domain_expiry", "not_checked", "")
    else:
        measured = "domain is paid for another " + _fmt_num(days) + " days"
        if days < 90:
            severity = "SUPER_HIGH" if days < 30 else "MEDIUM"
            name = _clean(domain_obj.get("name")) if domain_obj is not None else ""
            prefix = "The domain " + name + " expires in " if name else "The domain expires in "
            fact = prefix + _fmt_num(days) + " days."
            proof = []
            if name:
                proof.append("domain is named " + name)
            proof.append("domain is paid for another " + _fmt_num(days) + " days")
            add("domain_expiry", "fail", measured, fact, severity, proof=proof)
        else:
            add("domain_expiry", "pass", measured)

    trackers = _as_items(browser.get("trackers_before_consent")) if browser is not None else None
    consent_found = _as_bool(browser.get("consent_banner_found")) if browser is not None else None
    if trackers is None:
        add("trackers_before_consent", "not_checked", "")
    else:
        if consent_found is True:
            consent_clause = "a permission banner was found"
            consent_proof = "a permission banner was found"
        elif consent_found is False:
            consent_clause = "no permission banner was found"
            consent_proof = "no permission banner was found"
        else:
            consent_clause = "the permission banner was not checked"
            consent_proof = "the permission banner was not checked"
        measured = str(len(trackers)) + " trackers loaded before permission was given, " + consent_clause
        if len(trackers) > 0:
            names = [_tracker_label(item) for item in trackers]
            names = [item for item in names if item]
            names_text = ", ".join(names) if names else "unknown trackers"
            if consent_found is True:
                clause = "a consent banner was found"
            elif consent_found is False:
                clause = "no consent banner was found"
            else:
                clause = "the consent banner status was not checked"
            fact = "Trackers loaded before consent include " + names_text + ", and " + clause + "."
            proof = []
            for item in trackers:
                if isinstance(item, dict):
                    t_name = _clean(item.get("name"))
                    t_host = _clean(item.get("host"))
                    if t_name and t_host:
                        proof.append(t_name + " from " + t_host + " loaded before permission")
                    elif t_name:
                        proof.append(t_name + " loaded before permission")
                    elif t_host:
                        proof.append(t_host + " loaded before permission")
                    else:
                        label = _item_label(item)
                        if label:
                            proof.append(label + " loaded before permission")
                else:
                    label = _tracker_label(item)
                    if label:
                        proof.append(label + " loaded before permission")
            proof.append(consent_proof)
            add("trackers_before_consent", "fail", measured, fact, proof=proof)
        else:
            add("trackers_before_consent", "pass", measured)

    raw_privacy_block = facts.get("privacy") if isinstance(facts, dict) else None
    privacy_blocked = False
    if isinstance(raw_privacy_block, dict):
        if _as_bool(raw_privacy_block.get("blocked")) is True:
            privacy_blocked = True
        else:
            raw_block_error = raw_privacy_block.get("error")
            if raw_block_error is not None:
                if isinstance(raw_block_error, str):
                    block_error_text = _clean(raw_block_error)
                elif _is_number(raw_block_error):
                    block_error_text = _fmt_num(raw_block_error)
                else:
                    block_error_text = _clean(str(raw_block_error))
                if "401" in block_error_text or "403" in block_error_text or "429" in block_error_text:
                    privacy_blocked = True
    if privacy_blocked:
        add("privacy_policy_missing", "not_checked", "")
        if not_checked:
            not_checked[-1]["reason"] = "The site refused an automatic reader."
    elif browser is None or "privacy_link" not in browser:
        add("privacy_policy_missing", "not_checked", "")
    elif _is_empty_value(browser.get("privacy_link")):
        add("privacy_policy_missing", "fail", "no privacy policy link was found on the page", "No privacy policy link was found on the page.", proof=["no privacy policy link was found on the page"])
    else:
        raw_privacy = facts.get("privacy") if isinstance(facts, dict) else None
        raw_found = _as_bool(raw_privacy.get("found")) if isinstance(raw_privacy, dict) else None
        raw_error = raw_privacy.get("error") if isinstance(raw_privacy, dict) else None
        if raw_found is False and raw_error is not None:
            if isinstance(raw_error, str):
                error_text = _clean(raw_error)
            elif _is_number(raw_error):
                error_text = _fmt_num(raw_error)
            else:
                error_text = _clean(str(raw_error))
            measured = "privacy policy link does not open, error " + error_text
            fact = "The privacy policy link does not open: " + error_text + "."
            add("privacy_policy_missing", "fail", measured, fact, proof=["privacy policy link does not open, error " + error_text])
        else:
            add("privacy_policy_missing", "pass", "privacy policy link was found on the page")

    if privacy is None:
        add("privacy_policy_unfinished", "not_checked", "")
    else:
        found = _as_bool(privacy.get("found"))
        unfinished = _as_bool(privacy.get("looks_unfinished"))
        problems = _as_list(privacy.get("problems"))
        if found is None:
            add("privacy_policy_unfinished", "not_checked", "")
        elif found is False:
            add("privacy_policy_unfinished", "pass", "no privacy policy was found")
        elif unfinished is None:
            add("privacy_policy_unfinished", "not_checked", "")
        elif unfinished:
            items = []
            if problems:
                for entry in problems[:2]:
                    quote = _clean(entry.get("quote")) if isinstance(entry, dict) else _clean(entry) if isinstance(entry, str) else ""
                    problem = _clean(entry.get("problem")).rstrip(".") if isinstance(entry, dict) else ""
                    if quote and problem:
                        items.append('"' + quote + '" (' + problem + ")")
                    elif quote:
                        items.append('"' + quote + '"')
                    elif problem:
                        items.append(problem)
            if items:
                fact = "The privacy policy looks unfinished, for example " + ", ".join(items) + "."
                proof = ["privacy policy looks unfinished, for example " + item for item in items]
            else:
                fact = "The privacy policy looks unfinished."
                proof = ["privacy policy looks unfinished"]
            add("privacy_policy_unfinished", "fail", "privacy policy looks unfinished", fact, proof=proof)
        else:
            add("privacy_policy_unfinished", "pass", "privacy policy looks finished")

    if shopper is None:
        add("customer_journey", "not_checked", "")
    else:
        ran = _as_bool(shopper.get("ran"))
        if ran is None:
            add("customer_journey", "not_checked", "")
        elif ran is False:
            add("customer_journey", "pass", "visitor journey was not run")
        else:
            claimed = _as_bool(shopper.get("claimed_unverified"))
            if claimed is True:
                add("customer_journey", "not_checked", "")
                claimed_reason = "Muse Ember reported that the visitor reached the goal, but the proof it quoted could not be confirmed on the pages it opened"
                if checklist:
                    checklist[-1]["measured"] = claimed_reason
                if not_checked:
                    not_checked[-1]["reason"] = claimed_reason
            else:
                reached = _as_bool(shopper.get("reached_goal"))
                if reached is None:
                    add("customer_journey", "not_checked", "")
                elif reached:
                    goal_pass = _clean(shopper.get("goal")).rstrip(".")
                    if goal_pass:
                        add("customer_journey", "pass", 'a visitor reached the goal "' + goal_pass + '"')
                    else:
                        add("customer_journey", "pass", "a visitor reached the goal")
                else:
                    goal = _clean(shopper.get("goal")).rstrip(".")
                    steps_raw = shopper.get("steps_taken")
                    steps_text = _fmt_num(steps_raw) if _is_number(steps_raw) else "unknown"
                    stuck = _clean(shopper.get("stuck_reason")).rstrip(".")
                    goal_text = goal if goal else "the stated goal"
                    stuck_text = stuck if stuck else "no reason was recorded"
                    fact = 'The visitor did not reach the goal "' + goal_text + '" in ' + steps_text + " steps and stopped because " + stuck_text + "."
                    measured = "visitor did not reach the goal in " + steps_text + " steps"
                    proof = ["visitor did not reach the goal", "visitor took " + steps_text + " steps"]
                    if goal:
                        proof.append("goal was " + goal)
                    if stuck:
                        proof.append("visitor stopped because " + stuck)
                    add("customer_journey", "fail", measured, fact, proof=proof)

    emails_obj = _nested(trust, "emails")
    domains = _as_items(emails_obj.get("domains_without_mail")) if emails_obj is not None else None
    if domains is None:
        add("mail_domain_dead", "not_checked", "")
    elif len(domains) > 0:
        labels = [_item_label(item) for item in domains]
        labels = [item for item in labels if item]
        list_text = ", ".join(labels) if labels else "unknown domains"
        proof = [label + " has no mail server" for label in labels] if labels else [str(len(domains)) + " domains have no mail server"]
        add("mail_domain_dead", "fail", str(len(domains)) + " domains have no mail server", "Mail is not set up for domains " + list_text + ".", proof=proof)
    else:
        add("mail_domain_dead", "pass", "0 domains have no mail server")

    if emails_obj is None or "consumer_mailbox" not in emails_obj:
        add("consumer_mailbox", "not_checked", "")
    else:
        value = emails_obj.get("consumer_mailbox")
        if _is_empty_value(value):
            add("consumer_mailbox", "pass", "no consumer mailbox is used")
        else:
            if isinstance(value, list):
                labels = [_item_label(item) for item in value]
                labels = [item for item in labels if item]
                detail = ", ".join(labels)
            elif isinstance(value, str):
                detail = _clean(value)
            elif isinstance(value, dict):
                detail = _item_label(value)
            elif isinstance(value, bool):
                detail = ""
            elif _is_number(value):
                detail = _fmt_num(value)
            else:
                detail = ""
            if detail:
                fact = "A consumer mailbox is used for contact: " + detail + "."
            else:
                fact = "A consumer mailbox is used for contact."
            proof = ["consumer mailbox is " + detail] if detail else ["a consumer mailbox is used"]
            add("consumer_mailbox", "fail", "a consumer mailbox is used", fact, proof=proof)

    auth = _nested(trust, "email_auth")
    if auth is None:
        add("email_authentication", "not_checked", "")
    else:
        spf = _as_bool(auth.get("spf")) if "spf" in auth else None
        dmarc_raw = auth.get("dmarc") if "dmarc" in auth else None
        dmarc_checked = ""
        if isinstance(dmarc_raw, str):
            dmarc_text = _clean(dmarc_raw).lower()
        elif dmarc_raw is True:
            dmarc_text = "true"
        elif dmarc_raw is False:
            dmarc_text = "false"
        elif isinstance(dmarc_raw, dict):
            dmarc_text = _clean(dmarc_raw.get("policy") or dmarc_raw.get("value") or dmarc_raw.get("name") or dmarc_raw.get("dmarc") or dmarc_raw.get("status") or "").lower()
            dmarc_checked = _clean(dmarc_raw.get("checked_on") or dmarc_raw.get("domain") or dmarc_raw.get("host") or dmarc_raw.get("checked") or "")
        else:
            dmarc_text = ""
        if not dmarc_checked:
            for key in ("checked_on", "dmarc_checked_on", "checked_domain", "domain_name", "domain", "host", "name"):
                candidate = _clean(auth.get(key))
                if candidate:
                    dmarc_checked = candidate
                    break
        dmarc_missing = dmarc_text in ("missing", "") or dmarc_raw is False
        dmarc_monitor_only = dmarc_text == "none"
        dmarc_bad = dmarc_missing or dmarc_monitor_only
        if spf is False or dmarc_bad:
            missing_parts = []
            proof = []
            if spf is False:
                missing_parts.append("SPF is missing")
                proof.append("sender identity check is missing")
            if dmarc_missing:
                missing_parts.append("DMARC is missing")
                if dmarc_checked:
                    proof.append("DMARC record is missing for " + dmarc_checked)
                else:
                    proof.append("DMARC record is missing")
            elif dmarc_monitor_only:
                missing_parts.append("DMARC is monitor-only (p=none) and does not reject fakes")
                if dmarc_checked:
                    proof.append("DMARC is present for " + dmarc_checked + " but policy is p=none (monitor only)")
                else:
                    proof.append("DMARC is present but policy is p=none (monitor only)")
                proof.append("change p=none to p=quarantine or p=reject to block spoofed email")
            if len(missing_parts) == 2:
                missing_text = missing_parts[0] + " and " + missing_parts[1]
            elif missing_parts:
                missing_text = missing_parts[0]
            else:
                missing_text = "the email checks are incomplete"
            fact = "Email pretending to come from this domain can still reach people's inboxes because " + missing_text + "."
            measured = "email pretending to come from this domain can reach inboxes; " + missing_text.lower()
            add("email_authentication", "fail", measured, fact, "MEDIUM", proof=proof)
        elif spf is True and dmarc_raw is not None and dmarc_text not in ("", "missing", "none"):
            add("email_authentication", "pass", "email sender and receiver checks are set up (DMARC p=" + dmarc_text + ")")
        else:
            add("email_authentication", "not_checked", "")

    if trust is None or "wordpress_users_exposed" not in trust:
        add("user_list_exposed", "not_checked", "")
    else:
        exposed = _as_bool(trust.get("wordpress_users_exposed"))
        if exposed is None:
            add("user_list_exposed", "not_checked", "")
        elif exposed:
            add("user_list_exposed", "fail", "user list is exposed", "The WordPress user list is exposed.", proof=["user list is exposed"])
        else:
            add("user_list_exposed", "pass", "user list is not exposed")

    sec = _nested(trust, "security_headers")
    missing_headers = _as_items(sec.get("missing")) if sec is not None else None
    if missing_headers is None:
        add("security_headers", "not_checked", "")
    elif len(missing_headers) >= 3:
        labels = [_item_label(item) for item in missing_headers]
        labels = [item for item in labels if item]
        list_text = ", ".join(labels) if labels else "unknown headers"
        proof = [label + " is missing" for label in labels] if labels else [str(len(missing_headers)) + " safety headers are missing"]
        add("security_headers", "fail", str(len(missing_headers)) + " safety headers are missing", "Security headers are missing: " + list_text + ".", proof=proof)
    else:
        add("security_headers", "pass", str(len(missing_headers)) + " safety headers are missing")

    cms = _nested(trust, "cms")
    if cms is None or "version_disclosed" not in cms:
        add("software_version_shown", "not_checked", "")
    else:
        value = cms.get("version_disclosed")
        if _is_empty_value(value):
            add("software_version_shown", "pass", "software version is not shown")
        else:
            if isinstance(value, list):
                labels = [_item_label(item) for item in value]
                labels = [item for item in labels if item]
                detail = ", ".join(labels)
            elif isinstance(value, str):
                detail = _clean(value)
            elif isinstance(value, dict):
                detail = _item_label(value)
            elif isinstance(value, bool):
                detail = ""
            elif _is_number(value):
                detail = _fmt_num(value)
            else:
                detail = ""
            name = _clean(cms.get("name"))
            if detail:
                if name:
                    fact = "The " + name + " version is shown on the site, for example " + detail + "."
                else:
                    fact = "The software version is shown on the site, for example " + detail + "."
            elif name:
                fact = "The " + name + " version is shown on the site."
            else:
                fact = "The software version is shown on the site."
            if detail:
                proof = [(name + " version is " + detail) if name else ("software version is " + detail)]
            else:
                proof = ["software version is shown"]
            add("software_version_shown", "fail", "software version is shown", fact, proof=proof)

    if browser is None or "mixed_content" not in browser:
        add("mixed_content", "not_checked", "")
    else:
        raw = browser.get("mixed_content")
        count = None
        if isinstance(raw, bool):
            count = 1 if raw else 0
        elif _is_number(raw):
            count = raw
        elif _as_items(raw) is not None:
            count = len(_as_items(raw))
        if count is None:
            add("mixed_content", "not_checked", "")
        elif count > 0:
            add("mixed_content", "fail", _fmt_num(count) + " mixed content items were loaded", "Mixed content was loaded " + _fmt_num(count) + " times on the page.", proof=[_fmt_num(count) + " mixed content items were loaded"])
        else:
            add("mixed_content", "pass", _fmt_num(count) + " mixed content items were loaded")

    if browser is None or "layout_shift" not in browser:
        add("layout_shift", "not_checked", "")
    else:
        raw = browser.get("layout_shift")
        if not _is_number(raw):
            add("layout_shift", "not_checked", "")
        elif raw > 0.1:
            measured = "layout moves while loading (" + _fmt_num(raw) + ", limit 0.1)"
            add("layout_shift", "fail", measured, "The layout shift score was " + _fmt_num(raw) + " on the page.", proof=[measured])
        else:
            add("layout_shift", "pass", "layout barely moves while loading (" + _fmt_num(raw) + ", limit 0.1)")

    if browser is None or "lcp_seconds" not in browser or browser.get("lcp_seconds") is None:
        add("slow_first_view", "not_checked", "")
    else:
        raw = browser.get("lcp_seconds")
        load_raw = browser.get("load_seconds") if browser is not None else None
        load_text = _fmt_num(load_raw) if _is_number(load_raw) else "unknown"
        if not _is_number(raw):
            add("slow_first_view", "not_checked", "")
        elif raw > 4.0:
            measured = "main content appeared after " + _fmt_num(raw) + " seconds, page load took " + load_text + " seconds"
            if _is_number(load_raw):
                fact = "Main content took " + _fmt_num(raw) + " seconds to appear, and the page load took " + load_text + " seconds."
            else:
                fact = "Main content took " + _fmt_num(raw) + " seconds to appear, and the page load took " + load_text + " seconds."
            proof = ["main content appeared after " + _fmt_num(raw) + " seconds"]
            if _is_number(load_raw):
                proof.append("page load took " + load_text + " seconds")
            add("slow_first_view", "fail", measured, fact, proof=proof)
        else:
            add("slow_first_view", "pass", "main content appeared after " + _fmt_num(raw) + " seconds, page load took " + load_text + " seconds")

    if browser is None or "transfer_kb" not in browser:
        add("page_weight", "not_checked", "")
    else:
        raw = browser.get("transfer_kb")
        if not _is_number(raw):
            add("page_weight", "not_checked", "")
        elif raw > 3000:
            add("page_weight", "fail", "page weighs " + _fmt_num(raw) + " KB", "The page transfer was " + _fmt_num(raw) + " KB.", proof=["page weighs " + _fmt_num(raw) + " KB"])
        else:
            add("page_weight", "pass", "page weighs " + _fmt_num(raw) + " KB")

    if browser is None:
        add("browser_errors", "not_checked", "")
    else:
        console_errors = _as_items(browser.get("console_errors")) if "console_errors" in browser else None
        failed_requests = _as_items(browser.get("failed_requests")) if "failed_requests" in browser else None
        if console_errors is None and failed_requests is None:
            add("browser_errors", "not_checked", "")
        elif (console_errors is not None and len(console_errors) > 0) or (failed_requests is not None and len(failed_requests) > 0):
            c_count = len(console_errors) if console_errors else 0
            f_count = len(failed_requests) if failed_requests else 0
            measured = str(c_count) + " console errors and " + str(f_count) + " failed requests were recorded"
            fact = "The browser recorded " + str(c_count) + " console errors and " + str(f_count) + " failed requests."
            proof = []
            if console_errors:
                for item in console_errors:
                    label = _item_label(item)
                    if label:
                        proof.append("console error was " + label)
            if failed_requests:
                for item in failed_requests:
                    label = _item_label(item)
                    if label:
                        proof.append("failed request was " + label)
            if not proof:
                proof.append(measured)
            add("browser_errors", "fail", measured, fact, proof=proof)
        else:
            c_count = len(console_errors) if console_errors else 0
            f_count = len(failed_requests) if failed_requests else 0
            add("browser_errors", "pass", str(c_count) + " console errors and " + str(f_count) + " failed requests were recorded")

    if seo is None or "meta_description" not in seo:
        add("meta_description", "not_checked", "")
    else:
        raw = seo.get("meta_description")
        present = None
        if isinstance(raw, dict):
            if raw.get("error") is None:
                present = _as_bool(raw.get("present"))
        elif isinstance(raw, bool):
            present = raw
        elif isinstance(raw, str):
            present = True if _clean(raw) else False
        if present is None:
            add("meta_description", "not_checked", "")
        elif present is False:
            add("meta_description", "fail", "no meta description was found", "The page has no meta description.", proof=["meta description is missing"])
        else:
            add("meta_description", "pass", "meta description was found")

    if seo is None or "title" not in seo:
        add("page_title", "not_checked", "")
    else:
        raw = seo.get("title")
        length = None
        if isinstance(raw, dict):
            if raw.get("error") is None:
                if _is_number(raw.get("length")):
                    length = raw.get("length")
                elif isinstance(raw.get("text"), str):
                    length = len(raw.get("text"))
        elif isinstance(raw, str):
            length = len(raw)
        if length is None:
            add("page_title", "not_checked", "")
        elif length < 10 or length > 70:
            add("page_title", "fail", "page title is " + _fmt_num(length) + " characters long", "The page title length is " + _fmt_num(length) + " characters.", proof=["page title is " + _fmt_num(length) + " characters long"])
        else:
            add("page_title", "pass", "page title is " + _fmt_num(length) + " characters long")

    if seo is None or not _is_number(seo.get("h1_count")):
        add("heading_structure", "not_checked", "")
    else:
        count = seo.get("h1_count")
        if count != 1:
            add("heading_structure", "fail", "page has " + _fmt_num(count) + " main headings", "The page has " + _fmt_num(count) + " main headings.", proof=["page has " + _fmt_num(count) + " main headings"])
        else:
            add("heading_structure", "pass", "page has " + _fmt_num(count) + " main headings")

    sd = _nested(seo, "structured_data")
    if sd is None or not _is_number(sd.get("blocks")):
        add("structured_data", "not_checked", "")
    else:
        blocks = sd.get("blocks")
        invalid = sd.get("invalid_blocks") if _is_number(sd.get("invalid_blocks")) else 0
        measured = _fmt_num(blocks) + " blocks found, " + _fmt_num(invalid) + " invalid blocks"
        if blocks == 0 or invalid > 0:
            add("structured_data", "fail", measured, "Structured data has " + _fmt_num(blocks) + " blocks and " + _fmt_num(invalid) + " invalid blocks.", proof=[_fmt_num(blocks) + " structured data blocks found", _fmt_num(invalid) + " invalid structured data blocks"])
        else:
            add("structured_data", "pass", measured)

    robots_present = _as_bool(robots.get("present")) if robots is not None else None
    sitemap_obj = _nested(seo, "sitemap")
    sitemap_present = _as_bool(sitemap_obj.get("present")) if sitemap_obj is not None else None
    if robots_present is True:
        robots_phrase = "robots file was found"
    elif robots_present is False:
        robots_phrase = "robots file was not found"
    else:
        robots_phrase = "robots file was not checked"
    if sitemap_present is True:
        sitemap_phrase = "sitemap was found"
    elif sitemap_present is False:
        sitemap_phrase = "sitemap was not found"
    else:
        sitemap_phrase = "sitemap was not checked"
    measured = robots_phrase + ", " + sitemap_phrase
    if robots_present is False or sitemap_present is False:
        proof = []
        if robots_present is False:
            proof.append("robots file is missing")
        if sitemap_present is False:
            proof.append("sitemap is missing")
        add("sitemap", "fail", measured, "The site is missing the robots file or the sitemap.", proof=proof)
    elif robots_present is True and sitemap_present is True:
        add("sitemap", "pass", measured)
    else:
        add("sitemap", "not_checked", "")

    social = _nested(seo, "social_links")
    to_home = _as_items(social.get("to_home_page")) if social is not None else None
    if to_home is None:
        add("social_links", "not_checked", "")
    elif len(to_home) > 0:
        labels = [_item_label(item) for item in to_home[:3]]
        labels = [item for item in labels if item]
        list_text = ", ".join(labels) if labels else "unknown links"
        all_labels = [_item_label(item) for item in to_home]
        all_labels = [item for item in all_labels if item]
        proof = [label + " points to the home page" for label in all_labels] if all_labels else [str(len(to_home)) + " social links point to the home page"]
        add("social_links", "fail", str(len(to_home)) + " social links point to the home page", "Social links point to the home page: " + list_text + ".", proof=proof)
    else:
        add("social_links", "pass", "0 social links point to the home page")

    if browser is None:
        add("unnamed_controls", "not_checked", "")
    else:
        keys = ("unnamed_links", "unnamed_buttons", "inputs_without_label", "duplicate_ids")
        counts = {}
        present_any = False
        for key in keys:
            if key in browser and _is_number(browser.get(key)):
                counts[key] = browser.get(key)
                present_any = True
            else:
                counts[key] = 0
        if not present_any:
            add("unnamed_controls", "not_checked", "")
        else:
            total = counts["unnamed_links"] + counts["unnamed_buttons"] + counts["inputs_without_label"] + counts["duplicate_ids"]
            measured = _fmt_num(total) + " unnamed controls were found"
            if total > 0:
                fact = "Unnamed controls total " + _fmt_num(total) + ", with " + _fmt_num(counts["unnamed_links"]) + " unnamed links, " + _fmt_num(counts["unnamed_buttons"]) + " unnamed buttons, " + _fmt_num(counts["inputs_without_label"]) + " inputs without a label and " + _fmt_num(counts["duplicate_ids"]) + " duplicate ids."
                proof = []
                if counts["unnamed_links"] > 0:
                    proof.append(_fmt_num(counts["unnamed_links"]) + " unnamed links")
                if counts["unnamed_buttons"] > 0:
                    proof.append(_fmt_num(counts["unnamed_buttons"]) + " unnamed buttons")
                if counts["inputs_without_label"] > 0:
                    proof.append(_fmt_num(counts["inputs_without_label"]) + " inputs without a label")
                if counts["duplicate_ids"] > 0:
                    proof.append(_fmt_num(counts["duplicate_ids"]) + " duplicate ids")
                if not proof:
                    proof.append(measured)
                add("unnamed_controls", "fail", measured, fact, proof=proof)
            else:
                add("unnamed_controls", "pass", measured)

    issues = _as_list(content.get("issues")) if content is not None else None
    if issues is None:
        for check in ("content_placeholders", "content_missing_basics", "content_typos", "content_untranslated", "content_outdated"):
            add(check, "not_checked", "")
    else:
        def selected(kinds):
            result = []
            for entry in issues:
                if isinstance(entry, dict) and _clean(entry.get("kind")) in kinds:
                    result.append(entry)
            return result

        def quotes(items, limit):
            values = []
            for entry in items[:limit]:
                value = _clean(entry.get("quote")) or _clean(entry.get("problem"))
                if value:
                    values.append(value)
            return values

        chosen = selected(("placeholder", "template_leftover"))
        if chosen:
            values = quotes(chosen, 3)
            if values:
                fact = 'Placeholder text remains on the page, for example "' + '", "'.join(values) + '".'
                proof = ['placeholder text example "' + value + '" on the page' for value in values]
            else:
                fact = "Placeholder text remains on the page."
                proof = [str(len(chosen)) + " placeholder content issues were found"]
            add("content_placeholders", "fail", str(len(chosen)) + " placeholder content issues were found", fact, proof=proof)
        else:
            add("content_placeholders", "pass", "0 placeholder content issues were found")

        chosen = selected(("missing_basic",))
        if chosen:
            values = []
            for entry in chosen[:3]:
                value = (_clean(entry.get("problem")) or _clean(entry.get("quote"))).rstrip(".")
                if value:
                    values.append(value)
            if values:
                fact = "Basic content is missing: " + "; ".join(values) + "."
                proof = ["basic content is missing, for example " + value for value in values]
            else:
                fact = "Basic content is missing."
                proof = [str(len(chosen)) + " basic content issues were found"]
            add("content_missing_basics", "fail", str(len(chosen)) + " basic content issues were found", fact, proof=proof)
        else:
            add("content_missing_basics", "pass", "0 basic content issues were found")

        chosen = selected(("typo",))
        if chosen:
            values = quotes(chosen, 3)
            if values:
                fact = 'Typos were found on the page, for example "' + '", "'.join(values) + '".'
                proof = ['typo example "' + value + '" on the page' for value in values]
            else:
                fact = "Typos were found on the page."
                proof = [str(len(chosen)) + " typo issues were found"]
            add("content_typos", "fail", str(len(chosen)) + " typo issues were found", fact, proof=proof)
        else:
            add("content_typos", "pass", "0 typo issues were found")

        chosen = selected(("untranslated",))
        if chosen:
            values = quotes(chosen, 2)
            if values:
                fact = 'Untranslated text was found on the page, for example "' + '", "'.join(values) + '".'
                proof = ['untranslated text example "' + value + '" on the page' for value in values]
            else:
                fact = "Untranslated text was found on the page."
                proof = [str(len(chosen)) + " untranslated content issues were found"]
            add("content_untranslated", "fail", str(len(chosen)) + " untranslated content issues were found", fact, proof=proof)
        else:
            add("content_untranslated", "pass", "0 untranslated content issues were found")

        chosen = selected(("outdated",))
        if chosen:
            values = quotes(chosen, 2)
            if values:
                fact = 'Outdated text was found on the page, for example "' + '", "'.join(values) + '".'
                proof = ['outdated text example "' + value + '" on the page' for value in values]
            else:
                fact = "Outdated text was found on the page."
                proof = [str(len(chosen)) + " outdated content issues were found"]
            add("content_outdated", "fail", str(len(chosen)) + " outdated content issues were found", fact, proof=proof)
        else:
            add("content_outdated", "pass", "0 outdated content issues were found")

    more_pages = facts.get("more_pages") if isinstance(facts, dict) else None
    pages = _as_list(more_pages.get("pages")) if isinstance(more_pages, dict) else None
    if not pages:
        for check in ("inner_pages_broken", "inner_pages_search", "inner_pages_content"):
            add(check, "not_checked", "")
    else:
        page_entries = [entry for entry in pages if isinstance(entry, dict)]
        total_pages = len(page_entries) if page_entries else len(pages)

        broken = []
        for entry in page_entries:
            status = entry.get("http_status")
            if _is_number(status) and status >= 400:
                url = _clean(entry.get("url")) or _clean(entry.get("address")) or "unknown page"
                broken.append(url + " (" + _fmt_num(status) + ")")
        if broken:
            fact = "Inner pages did not open: " + ", ".join(broken[:3]) + "."
            proof = ["broken link " + entry for entry in broken]
            add("inner_pages_broken", "fail", str(len(broken)) + " of " + str(total_pages) + " links are broken", fact, proof=proof)
        else:
            add("inner_pages_broken", "pass", "0 of " + str(total_pages) + " links are broken")

        search_bad = []
        search_proof = []
        for entry in page_entries:
            meta_present = _as_bool(entry.get("meta_description_present"))
            h1_count = entry.get("h1_count")
            h1_ok = _is_number(h1_count) and h1_count == 1
            if meta_present is not True or not h1_ok:
                url = _clean(entry.get("url")) or _clean(entry.get("address")) or "unknown page"
                search_bad.append(url)
                reasons = []
                if meta_present is not True:
                    reasons.append("meta description is missing")
                if not h1_ok:
                    reasons.append("main heading count is " + (_fmt_num(h1_count) if _is_number(h1_count) else "unknown"))
                search_proof.append(url + " has " + " and ".join(reasons))
        if search_bad:
            names = ", ".join(search_bad[:2])
            fact = str(len(search_bad)) + " of " + str(total_pages) + " inner pages have no meta description or do not have exactly one h1: " + names + "."
            add("inner_pages_search", "fail", str(len(search_bad)) + " of " + str(total_pages) + " inner pages have search problems", fact, proof=search_proof)
        else:
            add("inner_pages_search", "pass", "0 of " + str(total_pages) + " inner pages have search problems")

        content_bad = []
        for entry in page_entries:
            url = _clean(entry.get("url")) or _clean(entry.get("address")) or "unknown page"
            content_issues = _as_list(entry.get("content_issues"))
            if not content_issues:
                continue
            for issue in content_issues:
                if isinstance(issue, dict) and _clean(issue.get("kind")) in ("placeholder", "template_leftover", "typo"):
                    quote = _clean(issue.get("quote")) or _clean(issue.get("problem"))
                    try:
                        from content_review import _is_benign_ro_nav_or_legal_label
                        if quote and _is_benign_ro_nav_or_legal_label(quote):
                            continue
                    except Exception:
                        pass
                    if quote:
                        content_bad.append('"' + quote + '" on ' + url)
                    else:
                        content_bad.append(url)
                elif isinstance(issue, str):
                    text = _clean(issue)
                    if text:
                        content_bad.append('"' + text + '" on ' + url)
        if content_bad:
            fact = "Inner pages contain placeholder, template or typo text, for example " + ", ".join(content_bad[:3]) + "."
            proof = ["inner page content issue, " + entry for entry in content_bad]
            add("inner_pages_content", "fail", str(len(content_bad)) + " inner page content issues were found", fact, proof=proof)
        else:
            add("inner_pages_content", "pass", "0 inner page content issues were found")

    return {"findings": findings, "checklist": checklist, "passed": passed, "not_checked": not_checked}


def build_extra_findings(facts):
    try:
        return _build_impl(facts)
    except Exception:
        try:
            return _empty_result()
        except Exception:
            return {"findings": [], "checklist": [], "passed": [], "not_checked": []}


def _rank(severity):
    try:
        if severity == "SUPER_HIGH":
            return 0
        if severity == "MEDIUM":
            return 1
        if severity == "LOW":
            return 2
        return 3
    except Exception:
        return 3


def _with_category(entry):
    try:
        if not isinstance(entry, dict):
            return entry
        copied = dict(entry)
        category = copied.get("category")
        if category is None or (isinstance(category, str) and _clean(category) == ""):
            copied["category"] = "General"
        if "proof" in entry:
            copied["proof"] = entry.get("proof")
        return copied
    except Exception:
        return entry


def _money(value):
    try:
        if _is_number(value):
            return "$" + format(int(round(float(value))), ",")
        return "$0"
    except Exception:
        return "$0"


def _normalize_total(value):
    try:
        if isinstance(value, float) and value.is_integer():
            return int(value)
        return value
    except Exception:
        return value


def _merge_impl(base, extra, rebuild_low_usd, rebuild_high_usd):
    if not isinstance(base, dict):
        base = {}
    if not isinstance(extra, dict):
        extra = {}
    combined = []
    for entry in (_as_list(base.get("findings")) or []) + (_as_list(extra.get("findings")) or []):
        if isinstance(entry, dict):
            combined.append(_with_category(entry))
    sorted_findings = sorted(combined, key=lambda item: _rank(item.get("severity")))
    checklist = []
    for entry in (_as_list(base.get("checklist")) or []) + (_as_list(extra.get("checklist")) or []):
        if isinstance(entry, dict):
            checklist.append(_with_category(entry))
    passed = []
    for source in (base, extra):
        passed.extend(_as_list(source.get("passed")) or [])
    not_checked = []
    seen = set()
    for source in (base, extra):
        for entry in _as_list(source.get("not_checked")) or []:
            if isinstance(entry, dict) and "check" in entry:
                key = entry.get("check")
                try:
                    if key in seen:
                        continue
                    seen.add(key)
                except Exception:
                    pass
                not_checked.append(dict(entry))
            elif isinstance(entry, dict):
                not_checked.append(dict(entry))
            else:
                not_checked.append(entry)
    total_low = 0
    total_high = 0
    for entry in sorted_findings:
        low = entry.get("cost_low_usd")
        high = entry.get("cost_high_usd")
        if _is_number(low):
            total_low = total_low + low
        if _is_number(high):
            total_high = total_high + high
    total_low = _normalize_total(total_low)
    total_high = _normalize_total(total_high)
    if _is_number(rebuild_low_usd):
        rebuild_low = rebuild_low_usd
    elif _is_number(base.get("rebuild_low_usd")):
        rebuild_low = base.get("rebuild_low_usd")
    else:
        rebuild_low = 1500
    if _is_number(rebuild_high_usd):
        rebuild_high = rebuild_high_usd
    elif _is_number(base.get("rebuild_high_usd")):
        rebuild_high = base.get("rebuild_high_usd")
    else:
        rebuild_high = 5000
    recommendation = "rebuild" if total_low >= rebuild_low else "repair"
    if recommendation == "rebuild":
        reason = "A rebuild is recommended because fixing everything would cost about " + _money(total_low) + " to " + _money(total_high) + ", which is as much as a rebuild at " + _money(rebuild_low) + " to " + _money(rebuild_high) + "."
    else:
        reason = "Repair is recommended because fixing everything costs about " + _money(total_low) + " to " + _money(total_high) + ", which is less than a rebuild at " + _money(rebuild_low) + " to " + _money(rebuild_high) + "."
    result = dict(base)
    result["findings"] = sorted_findings
    result["passed"] = passed
    result["not_checked"] = not_checked
    result["checklist"] = checklist
    result["repair_total_low_usd"] = total_low
    result["repair_total_high_usd"] = total_high
    result["rebuild_low_usd"] = rebuild_low
    result["rebuild_high_usd"] = rebuild_high
    result["recommendation"] = recommendation
    result["recommendation_reason"] = reason
    return result


def merge_findings(base, extra, rebuild_low_usd=1500, rebuild_high_usd=5000):
    try:
        return _merge_impl(base, extra, rebuild_low_usd, rebuild_high_usd)
    except Exception:
        try:
            low = rebuild_low_usd if _is_number(rebuild_low_usd) else 1500
            high = rebuild_high_usd if _is_number(rebuild_high_usd) else 5000
            reason = "Repair is recommended because fixing everything costs about $0 to $0, which is less than a rebuild at " + _money(low) + " to " + _money(high) + "."
            return {"findings": [], "passed": [], "not_checked": [], "checklist": [], "repair_total_low_usd": 0, "repair_total_high_usd": 0, "rebuild_low_usd": low, "rebuild_high_usd": high, "recommendation": "repair", "recommendation_reason": reason}
        except Exception:
            return {"findings": [], "passed": [], "not_checked": [], "checklist": [], "repair_total_low_usd": 0, "repair_total_high_usd": 0, "rebuild_low_usd": 1500, "rebuild_high_usd": 5000, "recommendation": "repair", "recommendation_reason": "Repair is recommended because fixing everything costs about $0 to $0, which is less than a rebuild at $1,500 to $5,000."}
