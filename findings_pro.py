"""Deterministic pro findings for Alecs QA Auditor."""

RULE_DEFS = [
    ("form_unencrypted", "Security", "SUPER_HIGH", 100, 400, "Forms send information encrypted"),
    ("secure_address", "Security", "SUPER_HIGH", 30, 200, "The secure (https) address works"),
    ("dead_call_to_action", "Getting in touch", "SUPER_HIGH", 30, 100, "Main buttons lead somewhere"),
    ("documents_dead", "Links", "MEDIUM", 50, 300, "Downloadable documents open"),
    ("catalog_payment_requests", "Catalog", "MEDIUM", 100, 400, "Catalog holds only goods for sale"),
    ("catalog_personal_data", "Catalog", "MEDIUM", 50, 200, "No customer or order details in listings"),
    ("catalog_serial_numbers", "Catalog", "MEDIUM", 50, 200, "No full serial numbers published"),
    ("catalog_unbuyable", "Catalog", "MEDIUM", 100, 500, "Listed products can be bought"),
    ("language_edition", "Content", "MEDIUM", 200, 1000, "Second-language pages are translated"),
    ("server_response", "Speed", "MEDIUM", 300, 1500, "Server answers within 0.8 seconds"),
    ("bare_domain_https", "Security", "MEDIUM", 30, 150, "Works with and without www"),
    ("mobile_first_view", "Speed", "MEDIUM", 300, 1200, "Main content appears within 4 seconds on a slow phone"),
    ("robots_blocks_pages", "Search", "MEDIUM", 20, 80, "Important pages are open to search engines"),
    ("php_end_of_life", "Security", "MEDIUM", 100, 500, "Server software is still supported"),
    ("old_script_library", "Security", "LOW", 100, 400, "Script libraries are current"),
    ("default_content", "Content", "LOW", 20, 60, "No untouched starter pages"),
    ("xmlrpc_enabled", "Security", "LOW", 20, 80, "Unused remote access is switched off"),
    ("zoom_disabled", "Accessibility", "LOW", 20, 60, "Visitors can zoom"),
    ("tap_to_call", "Getting in touch", "LOW", 20, 60, "Phone numbers can be tapped to call"),
    ("low_contrast", "Accessibility", "LOW", 50, 250, "Text has enough contrast"),
    ("staging_references", "Reliability", "MEDIUM", 100, 500, "No test-server leftovers in the live site"),
    ("wordpress_core", "Security", "MEDIUM", 50, 200, "WordPress is on the current release"),
    ("wordpress_plugins", "Security", "LOW", 50, 300, "Plugins are on current releases"),
    ("catalog_test_items", "Catalog", "LOW", 30, 100, "No test or leftover listings"),
    ("catalog_thin", "Catalog", "LOW", 200, 1000, "Listings have photos and real descriptions"),
    ("catalog_duplicates", "Catalog", "LOW", 100, 400, "Product titles are distinct"),
    ("catalog_hygiene", "Catalog", "LOW", 100, 400, "Catalog data is tidy"),
    ("not_found_page", "Links", "LOW", 50, 200, "A missing page helps the visitor on"),
    ("insecure_links", "Security", "LOW", 30, 150, "No plain http links"),
    ("unpinned_dependencies", "Security", "LOW", 30, 100, "Outside scripts are pinned to a version"),
    ("third_party_load", "Speed", "LOW", 100, 400, "Few outside services on each page"),
    ("phone_numbers", "Getting in touch", "LOW", 30, 100, "One clear phone number"),
    ("heading_repeated", "Search", "LOW", 50, 200, "Each page has its own main heading"),
    ("structured_data_quality", "Search", "LOW", 50, 250, "Machine-readable data is correct"),
    ("sitemap_hygiene", "Search", "LOW", 30, 120, "Sitemap lists only real pages"),
    ("stale_pages", "Content", "LOW", 30, 150, "No leftover pages"),
    ("tech_stack", "Reliability", "LOW", 300, 1500, "One simple technology stack"),
    ("spf_policy", "Trust", "LOW", 30, 120, "Mail sender list is strict"),
    ("dmarc_reporting", "Trust", "LOW", 30, 120, "Mail abuse reports are collected"),
    ("robots_rules", "Search", "LOW", 20, 80, "Crawler rules are clean"),
]

CATALOG_CHECKS = {
    "catalog_payment_requests",
    "catalog_personal_data",
    "catalog_serial_numbers",
    "catalog_unbuyable",
    "catalog_test_items",
    "catalog_thin",
    "catalog_duplicates",
    "catalog_hygiene",
}

WP_CHECKS = {"wordpress_core", "wordpress_plugins"}


def _clean(value, limit=120):
    try:
        text = str(value)
    except Exception:
        return ""
    text = " ".join(text.replace("\r", " ").replace("\n", " ").split())
    if len(text) > limit:
        text = text[:limit].rstrip()
    return text


def _num(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    return None


def _int_or_none(value):
    num = _num(value)
    if num is None:
        return None
    try:
        return int(num)
    except Exception:
        return None


def _fmt(value):
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value == int(value):
            return str(int(value))
        return str(value)
    return _clean(value, 80)


def _pct_of(part, total):
    if not total:
        return "0%"
    val = part * 100.0 / total
    if abs(val - round(val)) < 0.05:
        return str(int(round(val))) + "%"
    return format(val, ".1f") + "%"


def _pct_share(share):
    val = share * 100.0
    if abs(val - round(val)) < 0.05:
        return str(int(round(val))) + "%"
    return format(val, ".1f") + "%"


def _phrase(value, limit=100):
    text = _clean(value, limit)
    text = text.replace("_", " ")
    text = " ".join(text.split())
    return text


_MONTHS = ["", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def _date_phrase(value):
    text = _clean(value, 40)
    parts = text.split("-")
    if len(parts) == 3:
        try:
            year = int(parts[0])
            month = int(parts[1])
            day = int(parts[2])
        except Exception:
            return _phrase(text, 40)
        if 1 <= month <= 12 and 1 <= day <= 31:
            return str(day) + " " + _MONTHS[month] + " " + str(year)
    return _phrase(text, 40)


def _days_text(value):
    num = _num(value)
    if num is None:
        return _phrase(value, 40)
    if isinstance(num, float) and num == int(num):
        return str(int(num))
    return _fmt(num)


def _asks_list(item):
    raw = item.get("asks_for") if isinstance(item, dict) else None
    out = []
    if isinstance(raw, list):
        for entry in raw:
            text = _phrase(entry, 60)
            if text:
                out.append(text)
    elif raw is not None:
        text = _phrase(raw, 60)
        if text:
            out.append(text)
    return out


def _asks_text(items):
    if not items:
        return "personal information"
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return items[0] + " and " + items[1]
    return ", ".join(items[:-1]) + " and " + items[-1]


def _section(facts, key):
    if not isinstance(facts, dict):
        return None
    val = facts.get(key)
    if not isinstance(val, dict):
        return None
    if val.get("error"):
        return None
    return val


def _raw_section(facts, key):
    if not isinstance(facts, dict):
        return None
    val = facts.get(key)
    if not isinstance(val, dict):
        return None
    return val


def _subdict(parent, key):
    if not isinstance(parent, dict):
        return None
    val = parent.get(key)
    if not isinstance(val, dict):
        return None
    if val.get("error"):
        return None
    return val


def _ok(measured, sev=None):
    return ("pass", measured, "", [], sev, "")


def _bad(measured, fact, proof, sev=None):
    return ("fail", measured, fact, list(proof)[:6], sev, "")


def _nc(reason="the measurement needed for this requirement was not available", sev=None):
    return ("not_checked", reason, "", [], sev, reason)


def _section_error(facts, key, subkey=None):
    raw = _raw_section(facts, key)
    if raw is None:
        return ""
    if raw.get("error"):
        return _clean(raw.get("error"), 80)
    if subkey:
        sub = raw.get(subkey)
        if isinstance(sub, dict) and sub.get("error"):
            return _clean(sub.get("error"), 80)
    return ""


def _nc_for(facts, key, phrase, subkey=None):
    err = _section_error(facts, key, subkey)
    if err:
        phrase = phrase + ": " + err
    return _nc(phrase)


def _catalog(facts):
    cat = _section(facts, "catalog")
    if cat is None:
        return None
    if cat.get("found") is not True:
        return None
    return cat


def _flag_count(cat, kind):
    counts = cat.get("flag_counts")
    if isinstance(counts, dict) and not counts.get("error"):
        val = _int_or_none(counts.get(kind))
        if val is not None:
            return val
    flags = cat.get("flags")
    if isinstance(flags, list):
        total = 0
        for item in flags:
            if isinstance(item, dict) and item.get("kind") == kind:
                total += 1
        return total
    return None


def _flag_flags(cat, kind):
    flags = cat.get("flags")
    if not isinstance(flags, list):
        return []
    out = []
    for item in flags:
        if isinstance(item, dict) and item.get("kind") == kind:
            out.append(item)
    return out


def _eval_form_unencrypted(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the scan of the site's forms for encryption was not available")
    forms = _subdict(sw, "forms")
    if forms is None:
        return _nc_for(facts, "sitewide", "the list of forms on the site and whether they send information encrypted was not available", "forms")
    unenc = forms.get("unencrypted")
    if not isinstance(unenc, list):
        return _nc_for(facts, "sitewide", "the list of forms that send information without encryption was not available", "forms")
    total = _int_or_none(forms.get("total"))
    n = len(unenc)
    if n == 0:
        if total is not None:
            return _ok("all " + str(total) + " forms send information encrypted")
        return _ok("all forms send information encrypted")
    if total is not None:
        measured = str(n) + " of " + str(total) + " forms send information without encryption"
    else:
        measured = str(n) + " forms send information without encryption"
    all_asks = []
    password = False
    proof = []
    for item in unenc:
        if isinstance(item, dict):
            asks = _asks_list(item)
            all_asks.extend(asks)
            for ask in asks:
                if "password" in ask.lower():
                    password = True
            found = _phrase(item.get("found_on", ""), 100)
            sends = _phrase(item.get("sends_to", ""), 100)
            asks_text = _asks_text(asks)
            if found and sends:
                proof.append("a form on " + found + " asks for " + asks_text + " and sends it to " + sends + " without encryption")
            elif found:
                proof.append("a form on " + found + " asks for " + asks_text + " and sends it without encryption")
            elif sends:
                proof.append("a form asks for " + asks_text + " and sends it to " + sends + " without encryption")
            else:
                proof.append("a form asks for " + asks_text + " and sends it without encryption")
        else:
            text = _phrase(item, 100)
            if text:
                all_asks.append(text)
                proof.append("a form asks for " + text + " and sends it without encryption")
    if forms.get("password_unencrypted") is True:
        password = True
    if all_asks:
        uniq = []
        for ask in all_asks:
            if ask not in uniq:
                uniq.append(ask)
        fact = "A form asks for " + _asks_text(uniq) + " and sends it unencrypted, so it travels without encryption."
    else:
        fact = "A form sends information unencrypted, so it travels without encryption."
    if password:
        fact = fact + " A password is among the information sent without encryption."
    return _bad(measured, fact, proof)


def _eval_secure_address(facts):
    tls = _section(facts, "tls")
    if tls is None:
        return _nc_for(facts, "tls", "the check of the secure address and its certificate was not available")
    reachable = tls.get("reachable")
    valid = tls.get("valid")
    days = _num(tls.get("days_left"))
    if not isinstance(reachable, bool) and not isinstance(valid, bool) and days is None:
        return _nc_for(facts, "tls", "the result of the secure address and its certificate check was not available")
    failed = (reachable is False) or (valid is False) or (days is not None and days < 30)
    if not failed:
        if days is not None:
            return _ok("the secure address works and its certificate has " + _days_text(days) + " days left")
        return _ok("the secure address works")
    sev = "SUPER_HIGH" if (reachable is False or valid is False) else "MEDIUM"
    if reachable is False:
        measured = "the secure address did not answer"
    elif valid is False:
        measured = "the secure address has a certificate problem"
    else:
        measured = "the secure address certificate has " + _days_text(days) + " days left"
    proof = []
    host = _phrase(tls.get("host", ""), 80)
    if host:
        proof.append("the secure address is for the host called " + host)
    if reachable is False:
        proof.append("the secure address did not answer")
    if valid is False:
        proof.append("the secure address certificate has a problem")
    if days is not None:
        proof.append("the certificate has " + _days_text(days) + " days left")
    if tls.get("expires_on"):
        proof.append("the certificate is paid until " + _date_phrase(tls.get("expires_on")))
    if tls.get("problem"):
        proof.append("the certificate problem is " + _phrase(tls.get("problem"), 80))
    if not proof:
        proof.append(measured)
    detail = tls.get("detail")
    if isinstance(detail, str) and _clean(detail, 300):
        fact = _clean(detail, 300)
    elif reachable is False:
        fact = "The secure address did not answer."
    elif valid is False:
        fact = "The secure address has a certificate problem."
    else:
        fact = "The secure address certificate has " + _days_text(days) + " days left."
    return _bad(measured, fact, proof, sev)


def _eval_dead_cta(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the scan of the site's main buttons was not available")
    dead = sw.get("dead_ctas")
    if not isinstance(dead, list):
        return _nc_for(facts, "sitewide", "the list of main buttons that lead nowhere was not available")
    n = len(dead)
    if n == 0:
        return _ok("all main buttons lead somewhere")
    measured = str(n) + " main buttons lead nowhere"
    keywords = (
        "quote", "contact", "book", "call", "cotizar", "contacto", "reservar",
        "contacteaza", "contactează", "contactati", "contactați", "whatsapp",
        "telefon", "programare", "suport",
    )
    high = False
    for item in dead:
        if isinstance(item, dict):
            text = _phrase(item.get("text", ""), 80)
        else:
            text = _phrase(item, 80)
        lowered = text.lower()
        for keyword in keywords:
            if keyword in lowered:
                high = True
                break
    sev = "SUPER_HIGH" if high else "MEDIUM"
    proof = []
    for item in dead[:6]:
        if isinstance(item, dict):
            text = _phrase(item.get("text", ""), 80)
        else:
            text = _phrase(item, 80)
        if text:
            proof.append("a main button with the words '" + text + "' leads nowhere")
        else:
            proof.append("a main button leads nowhere")
    fact = str(n) + " main button(s) did not lead anywhere."
    return _bad(measured, fact, proof, sev)


def _eval_documents(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the scan of the site's downloadable documents was not available")
    docs = _subdict(sw, "documents")
    if docs is None:
        return _nc_for(facts, "sitewide", "the list of downloadable documents on the site was not available", "documents")
    dead = docs.get("dead")
    if not isinstance(dead, list):
        return _nc_for(facts, "sitewide", "the list of downloadable documents that do not open was not available", "documents")
    n = len(dead)
    checked = _int_or_none(docs.get("checked"))
    sev = "SUPER_HIGH" if n >= 5 else "MEDIUM"
    if n == 0:
        if checked is not None:
            return _ok("all " + str(checked) + " downloadable documents open", sev)
        return _ok("all downloadable documents open", sev)
    if checked is not None:
        measured = str(n) + " of " + str(checked) + " downloadable documents do not open"
    else:
        measured = str(n) + " downloadable documents do not open"
    proof = []
    for item in dead:
        if len(proof) >= 6:
            break
        if isinstance(item, dict):
            url = _phrase(item.get("url", ""), 100)
            status = item.get("status")
            if url and status is not None and not isinstance(status, bool):
                proof.append("a downloadable document at " + url + " returned " + _fmt(status) + " and did not open")
            elif url:
                proof.append("a downloadable document at " + url + " did not open")
        else:
            proof.append("a downloadable document at " + _phrase(item, 100) + " did not open")
    if not proof:
        proof.append(measured)
    fact = str(n) + " downloadable document(s) did not open."
    return _bad(measured, fact, proof, sev)


def _eval_payment(facts):
    cat = _catalog(facts)
    if cat is None:
        return _nc_for(facts, "catalog", "the scan of the public product catalog for payment requests was not available")
    count = _flag_count(cat, "payment_request")
    if count is None:
        return _nc_for(facts, "catalog", "the count of listings that are payment requests was not available")
    if count < 1:
        return _ok("no listings in the public catalog are payment requests")
    measured = str(count) + " listings in the public catalog are payment requests, not goods"
    items = _flag_flags(cat, "payment_request")
    purchasable = 0
    for item in items:
        if item.get("purchasable") is True:
            purchasable += 1
    proof = []
    for item in items[:4]:
        title = _phrase(item.get("title", ""), 80)
        price_raw = None
        for key in ("price", "price_display", "price_text", "formatted_price", "display_price", "amount"):
            if item.get(key) is not None and not isinstance(item.get(key), bool):
                price_raw = item.get(key)
                break
        price_text = ""
        if isinstance(price_raw, (int, float)) and not isinstance(price_raw, bool):
            if isinstance(price_raw, float) and price_raw != int(price_raw):
                price_text = "$" + format(price_raw, ",.2f")
            else:
                price_text = "$" + format(int(price_raw), ",d")
        elif price_raw is not None:
            raw = _clean(price_raw, 40)
            if raw:
                digits = raw.replace("$", "").replace(",", "").strip()
                try:
                    num = float(digits)
                    if num == int(num):
                        price_text = "$" + format(int(num), ",d")
                    else:
                        price_text = "$" + format(num, ",.2f")
                except Exception:
                    price_text = raw
        if title and price_text:
            proof.append('listing "' + title + '" is a payment request, priced ' + price_text)
        elif title:
            proof.append('listing "' + title + '" is a payment request')
        elif price_text:
            proof.append("a listing is a payment request, priced " + price_text)
    if not proof:
        proof.append(measured)
    fact = measured + ", and " + str(purchasable) + " of them can still be bought by anyone."
    return _bad(measured, fact, proof)


def _eval_personal(facts):
    cat = _catalog(facts)
    if cat is None:
        return _nc_for(facts, "catalog", "the scan of the public product catalog for customer or order details was not available")
    count = _flag_count(cat, "personal_or_order_data")
    if count is None:
        return _nc_for(facts, "catalog", "the count of listings containing customer or order details was not available")
    if count < 1:
        return _ok("no listings contain customer or order details")
    measured = str(count) + " listings contain customer or order details"
    fact = str(count) + " listing(s) contain customer or order details."
    proof = [measured]
    return _bad(measured, fact, proof)


def _eval_serial(facts):
    cat = _catalog(facts)
    if cat is None:
        return _nc_for(facts, "catalog", "the scan of the public product catalog for serial numbers was not available")
    count = _flag_count(cat, "serial_number")
    if count is None:
        return _nc_for(facts, "catalog", "the count of listings containing full serial numbers was not available")
    if count < 1:
        return _ok("no listings contain full serial numbers")
    measured = str(count) + " listings contain full serial numbers"
    fact = str(count) + " listing(s) contain full serial numbers."
    proof = [measured]
    return _bad(measured, fact, proof)


def _eval_unbuyable(facts):
    cat = _catalog(facts)
    if cat is None:
        return _nc_for(facts, "catalog", "the scan of the public product catalog for products that cannot be bought was not available")
    stats = _subdict(cat, "stats")
    if stats is None:
        return _nc_for(facts, "catalog", "the count of products that cannot be bought was not available", "stats")
    products = _int_or_none(cat.get("products_read"))
    not_purch = _int_or_none(stats.get("not_purchasable"))
    if products is None or not_purch is None:
        return _nc_for(facts, "catalog", "the numbers of listed products and products that cannot be bought were not available", "stats")
    measured = str(not_purch) + " of " + str(products) + " products cannot be bought"
    failed = products >= 20 and products > 0 and (not_purch / products) > 0.20
    if not failed:
        return _ok(measured)
    fact = str(not_purch) + " of " + str(products) + " listed products cannot be bought."
    proof = [measured, "that is " + _pct_of(not_purch, products) + " of the listed products"]
    return _bad(measured, fact, proof)


def _eval_language(facts):
    reading = _section(facts, "reading")
    if reading is None:
        return _nc_for(facts, "reading", "the scan of the site's second-language pages was not available")
    lang = _subdict(reading, "language")
    if lang is None:
        return _nc_for(facts, "reading", "the translation check of the second-language pages was not available", "language")
    found = lang.get("found")
    share = _num(lang.get("share_not_translated"))
    if not isinstance(found, bool) or share is None:
        return _nc_for(facts, "reading", "the share of second-language pages that are not translated was not available", "language")
    pct = _pct_share(share)
    measured = pct + " of second-language pages are not translated"
    failed = found is True and share >= 0.2
    if not failed:
        return _ok(measured)
    fact = pct + " of second-language pages are not translated."
    proof = []
    if lang.get("code") is not None:
        proof.append("the other language is " + _phrase(lang.get("code"), 40))
    if lang.get("url") is not None:
        proof.append("an example page is " + _phrase(lang.get("url"), 100))
    proof.append(measured)
    examples = lang.get("examples")
    if isinstance(examples, list):
        for item in examples:
            if len(proof) >= 6:
                break
            proof.append("an example page is " + _phrase(item, 80))
    return _bad(measured, fact, proof)


def _eval_server(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the scan of the site's page response times was not available")
    resp = _subdict(sw, "response")
    if resp is None:
        return _nc_for(facts, "sitewide", "the page response time measurements for the site were not available", "response")
    measured_n = _int_or_none(resp.get("pages_measured"))
    over = _int_or_none(resp.get("pages_over_target"))
    if measured_n is None or over is None:
        return _nc_for(facts, "sitewide", "the numbers of pages measured and pages over 0.8 seconds were not available", "response")
    measured = str(over) + " of " + str(measured_n) + " pages took over 0.8 seconds to answer"
    failed = measured_n >= 3 and over * 2 >= measured_n
    if not failed:
        return _ok(measured)
    slowest = _num(resp.get("slowest_seconds"))
    if slowest is not None:
        fact = str(over) + " of " + str(measured_n) + " pages took over 0.8 seconds to answer and the slowest took " + _fmt(slowest) + " seconds."
    else:
        fact = str(over) + " of " + str(measured_n) + " pages took over 0.8 seconds to answer."
    proof = [measured]
    if slowest is not None:
        proof.append("the slowest page took " + _fmt(slowest) + " seconds")
    return _bad(measured, fact, proof)


def _eval_bare(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the check of the site address with and without www was not available")
    apex = _subdict(sw, "apex_www")
    if apex is None:
        return _nc_for(facts, "sitewide", "the check of the address with and without www over the secure address was not available", "apex_www")
    apex_ok = apex.get("apex_ok")
    www_ok = apex.get("www_ok")
    if not isinstance(apex_ok, bool) or not isinstance(www_ok, bool):
        return _nc_for(facts, "sitewide", "the results for the address with and without www over the secure address were not available", "apex_www")
    if apex_ok and www_ok:
        measured = "both the address with and without www load over the secure address"
    elif not apex_ok and not www_ok:
        measured = "neither the address with nor without www loads over the secure address"
    elif apex_ok:
        measured = "only the address without www loads over the secure address"
    else:
        measured = "only the address with www loads over the secure address"
    if apex_ok and www_ok:
        return _ok(measured)
    both_bad = apex_ok is False and www_ok is False
    if both_bad:
        fact = "Neither form of the address answers over a secure connection."
        sev = "SUPER_HIGH"
    else:
        fact = "Only one of the apex and www addresses loads over HTTPS."
        sev = "MEDIUM"
    proof = []
    if apex_ok is False:
        proof.append("the address without www does not load over the secure address")
    if www_ok is False:
        proof.append("the address with www does not load over the secure address")
    return _bad(measured, fact, proof, sev)


def _eval_mobile_first_view(facts):
    browser = _section(facts, "browser")
    if browser is None:
        return _nc_for(facts, "browser", "the phone browser check of the site's main content time was not available")
    val = _num(browser.get("mobile_lcp_seconds"))
    if val is None:
        return _nc_for(facts, "browser", "the time for main content to appear on a slow phone was not available")
    measured = "main content appeared after " + _fmt(val) + " seconds"
    if val <= 4.0:
        return _ok(measured)
    fact = "Main content appeared after " + _fmt(val) + " seconds on a simulated ordinary phone on a slow mobile connection."
    proof = ["main content appeared after " + _fmt(val) + " seconds on a simulated ordinary phone on a slow mobile connection"]
    return _bad(measured, fact, proof)


def _eval_robots_blocks_pages(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the scan of the site's important pages for search engine blocking was not available")
    blocked = sw.get("robots_blocked")
    if not isinstance(blocked, list):
        return _nc_for(facts, "sitewide", "the list of important pages blocked for search engines was not available")
    n = len(blocked)
    if n == 0:
        return _ok("important pages are open to search engines")
    measured = str(n) + " important pages are blocked for search engines"
    fact = str(n) + " important pages are blocked for search engines."
    proof = []
    for item in blocked[:6]:
        proof.append("an important page blocked for search engines is " + _phrase(item, 100))
    return _bad(measured, fact, proof)


def _eval_php_end_of_life(facts):
    soft = _section(facts, "software")
    if soft is None:
        return _nc_for(facts, "software", "the check of the server software version was not available")
    flag = soft.get("php_end_of_life")
    if not isinstance(flag, bool):
        return _nc_for(facts, "software", "whether the server software version is still supported was not available")
    version = _phrase(soft.get("php_version", ""), 40) if soft.get("php_version") is not None else ""
    end_raw = soft.get("php_end_date")
    end_phrase = _date_phrase(end_raw) if end_raw else ""
    end_clean = _clean(end_raw, 40) if end_raw else ""
    if not flag:
        if version:
            return _ok("server software version " + version + " is still supported")
        return _ok("server software is still supported")
    if version and end_phrase:
        measured = "server software version " + version + " stopped being supported on " + end_phrase
        fact = "The server software version " + version + " stopped being supported on " + end_clean + "."
    elif version:
        measured = "server software version " + version + " stopped being supported"
        fact = "The server software version " + version + " stopped being supported."
    elif end_phrase:
        measured = "server software stopped being supported on " + end_phrase
        fact = "The server software stopped being supported on " + end_clean + "."
    else:
        measured = "server software is no longer supported"
        fact = "The server software is no longer supported."
    proof = []
    if version:
        proof.append("the server software version is " + version)
    if end_phrase:
        proof.append("support for the server software ended on " + end_phrase)
    if not proof:
        proof.append(measured)
    return _bad(measured, fact, proof)


def _eval_old_script_library(facts):
    soft = _section(facts, "software")
    if soft is None:
        return _nc_for(facts, "software", "the check of the site's script library versions was not available")
    flag = soft.get("jquery_old")
    if not isinstance(flag, bool):
        return _nc_for(facts, "software", "whether a script library version is old was not available")
    version = _phrase(soft.get("jquery_version", ""), 40) if soft.get("jquery_version") is not None else ""
    if not flag:
        return _ok("script libraries are current")
    if version:
        measured = "a script library version " + version + " is old"
        fact = "A script library version " + version + " is old."
    else:
        measured = "a script library is old"
        fact = "A script library is old."
    proof = [measured]
    if version:
        proof.append("the script library version is " + version)
    return _bad(measured, fact, proof)


def _eval_default_content(facts):
    soft = _section(facts, "software")
    if soft is None:
        return _nc_for(facts, "software", "the scan of the site for untouched starter pages was not available")
    pages = soft.get("default_pages")
    if not isinstance(pages, list):
        return _nc_for(facts, "software", "the list of untouched starter pages on the site was not available")
    n = len(pages)
    if n == 0:
        return _ok("no untouched starter pages were found")
    measured = str(n) + " untouched starter pages were found"
    fact = str(n) + " untouched starter page(s) were found."
    proof = []
    for item in pages[:6]:
        proof.append("an untouched starter page is " + _phrase(item, 100))
    return _bad(measured, fact, proof)


def _eval_xmlrpc_enabled(facts):
    soft = _section(facts, "software")
    if soft is None:
        return _nc_for(facts, "software", "the check of unused remote access on the server was not available")
    flag = soft.get("xmlrpc_enabled")
    if not isinstance(flag, bool):
        return _nc_for(facts, "software", "whether unused remote access is switched on was not available")
    if not flag:
        return _ok("unused remote access is switched off")
    measured = "unused remote access is switched on"
    fact = "Unused remote access is switched on."
    return _bad(measured, fact, [measured])


def _eval_zoom_disabled(facts):
    browser = _section(facts, "browser")
    if browser is None:
        return _nc_for(facts, "browser", "the phone browser check of zoom on the site's pages was not available")
    flag = browser.get("zoom_disabled")
    if not isinstance(flag, bool):
        return _nc_for(facts, "browser", "whether visitors can zoom on the pages was not available")
    if not flag:
        return _ok("visitors can zoom in on the pages")
    measured = "visitors cannot zoom in on the pages"
    fact = "Visitors cannot zoom in on the pages."
    return _bad(measured, fact, [measured])


def _eval_tap_to_call(facts):
    browser = _section(facts, "browser")
    if browser is None:
        return _nc_for(facts, "browser", "the phone browser check of phone numbers that can be tapped to call was not available")
    n = _int_or_none(browser.get("phones_not_tappable"))
    if n is None:
        return _nc_for(facts, "browser", "the count of phone numbers that cannot be tapped to call was not available")
    if n <= 0:
        return _ok("all phone numbers can be tapped to call")
    measured = str(n) + " phone numbers cannot be tapped to call"
    fact = str(n) + " phone numbers cannot be tapped to call."
    return _bad(measured, fact, [measured])


def _eval_low_contrast(facts):
    browser = _section(facts, "browser")
    if browser is None:
        return _nc_for(facts, "browser", "the phone browser check of text contrast on the site was not available")
    n = _int_or_none(browser.get("low_contrast_texts"))
    if n is None:
        return _nc_for(facts, "browser", "the count of texts with too little contrast was not available")
    if n <= 10:
        return _ok("text has enough contrast")
    measured = str(n) + " texts have too little contrast"
    fact = str(n) + " texts have too little contrast."
    return _bad(measured, fact, [measured])


def _eval_staging(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the scan of the site for test-server references was not available")
    staging = _subdict(sw, "staging")
    if staging is None:
        return _nc_for(facts, "sitewide", "the list of test-server hosts mentioned on the site was not available", "staging")
    hosts = staging.get("hosts")
    copier = staging.get("copier_signature")
    if hosts is None and copier is None:
        return _nc_for(facts, "sitewide", "the test-server hosts and copier signature check was not available", "staging")
    if hosts is None:
        hosts = []
    if not isinstance(hosts, list):
        return _nc_for(facts, "sitewide", "the list of test-server hosts mentioned on the site was not available", "staging")
    if copier is None:
        copier = False
    if not isinstance(copier, bool):
        return _nc_for(facts, "sitewide", "whether the site shows a copier signature was not available", "staging")
    n = len(hosts)
    failed = n > 0 or copier is True
    if not failed:
        return _ok("no references to a test server were found")
    measured = str(n) + " references to a test server were found"
    if copier:
        fact = "The live site references " + str(n) + " staging host(s) and shows a copier signature."
    else:
        fact = "The live site references " + str(n) + " staging host(s)."
    proof = []
    for host in hosts[:5]:
        proof.append("a test server host mentioned on the live site is " + _phrase(host, 100))
    if copier:
        proof.append("the live site shows signs it was copied from somewhere else")
    return _bad(measured, fact, proof)


def _wp_section(facts):
    wp = _section(facts, "wordpress")
    if wp is None:
        return None
    if wp.get("is_wordpress") is not True:
        return None
    return wp


def _eval_wp_core(facts):
    wp = _wp_section(facts)
    if wp is None:
        return _nc_for(facts, "wordpress", "the check of the WordPress version on the site was not available")
    behind = wp.get("core_behind")
    if not isinstance(behind, bool):
        return _nc_for(facts, "wordpress", "whether the site uses the latest WordPress release was not available")
    core = wp.get("core_version")
    latest = wp.get("latest_core")
    if core is not None and latest is not None:
        measured = "the site uses WordPress " + _phrase(core, 40) + " and the latest is " + _phrase(latest, 40)
    elif behind:
        measured = "the site does not use the latest WordPress release"
    else:
        measured = "the site uses the latest WordPress release"
    if not behind:
        return _ok(measured)
    if core is not None and latest is not None:
        fact = "The site runs WordPress " + _clean(core, 40) + " instead of the latest " + _clean(latest, 40) + "."
    else:
        fact = "The WordPress core is not on the latest release."
    proof = []
    if core is not None:
        proof.append("the site uses WordPress " + _phrase(core, 40))
    if latest is not None:
        proof.append("the latest WordPress release is " + _phrase(latest, 40))
    proof.append("the site is not on the latest WordPress release")
    return _bad(measured, fact, proof)


def _eval_wp_plugins(facts):
    wp = _wp_section(facts)
    if wp is None:
        return _nc_for(facts, "wordpress", "the check of the site's plugin versions was not available")
    behind_n = _int_or_none(wp.get("plugins_behind"))
    if behind_n is None:
        return _nc_for(facts, "wordpress", "the count of plugins that are not on the latest release was not available")
    seen = _int_or_none(wp.get("plugins_seen"))
    if behind_n < 1:
        return _ok("all plugins are on the latest release")
    if seen is not None:
        measured = str(behind_n) + " of " + str(seen) + " plugins are not on the latest release"
    else:
        measured = str(behind_n) + " plugins are not on the latest release"
    fact = str(behind_n) + " plugin(s) are not on the latest release."
    proof = [measured]
    plugins = wp.get("plugins")
    if isinstance(plugins, list):
        for item in plugins:
            if len(proof) >= 6:
                break
            if isinstance(item, dict):
                slug = _phrase(item.get("slug", ""), 60)
                version = item.get("version")
                latest = item.get("latest")
                if slug:
                    if version is not None and latest is not None:
                        proof.append("a plugin called " + slug + " is on version " + _phrase(version, 40) + " and the latest is " + _phrase(latest, 40))
                    elif version is not None:
                        proof.append("a plugin called " + slug + " is on version " + _phrase(version, 40))
                    else:
                        proof.append("a plugin called " + slug + " is not on the latest release")
    return _bad(measured, fact, proof)


def _eval_test_items(facts):
    cat = _catalog(facts)
    if cat is None:
        return _nc_for(facts, "catalog", "the scan of the public product catalog for test or leftover listings was not available")
    count = _flag_count(cat, "test_or_placeholder")
    if count is None:
        return _nc_for(facts, "catalog", "the count of listings that look like test or placeholder items was not available")
    if count < 1:
        return _ok("no listings look like test or placeholder items")
    measured = str(count) + " listings look like test or placeholder items"
    fact = str(count) + " listing(s) look like test or placeholder items."
    proof = [measured]
    return _bad(measured, fact, proof)


def _eval_thin(facts):
    cat = _catalog(facts)
    if cat is None:
        return _nc_for(facts, "catalog", "the scan of the public product catalog for listings with photos and descriptions was not available")
    stats = _subdict(cat, "stats")
    if stats is None:
        return _nc_for(facts, "catalog", "the counts of listings with empty or short descriptions and listings with no image were not available", "stats")
    products = _int_or_none(cat.get("products_read"))
    if products is None:
        return _nc_for(facts, "catalog", "the number of listings read in the public catalog was not available", "stats")
    empty = _int_or_none(stats.get("empty_description")) or 0
    short = _int_or_none(stats.get("short_description")) or 0
    no_image = _int_or_none(stats.get("no_image")) or 0
    thin = empty + short
    measured = str(thin) + " of " + str(products) + " listings have an empty or short description and " + str(no_image) + " have no image"
    failed = (products > 0 and (thin / products) > 0.30) or no_image > 0
    if not failed:
        return _ok(measured)
    fact = str(thin) + " of " + str(products) + " listings have an empty or short description and " + str(no_image) + " have no image."
    proof = [measured, "that is " + _pct_of(thin, products) + " of the listings"]
    return _bad(measured, fact, proof)


def _eval_duplicates(facts):
    cat = _catalog(facts)
    if cat is None:
        return _nc_for(facts, "catalog", "the scan of the public product catalog for duplicate product titles was not available")
    stats = _subdict(cat, "stats")
    if stats is None:
        return _nc_for(facts, "catalog", "the count of products that share a title was not available", "stats")
    products = _int_or_none(cat.get("products_read"))
    dup = _int_or_none(stats.get("duplicate_titles"))
    if products is None or dup is None:
        return _nc_for(facts, "catalog", "the numbers of products and products that share a title were not available", "stats")
    measured = str(dup) + " of " + str(products) + " products share a title"
    failed = products > 0 and (dup / products) > 0.10
    if not failed:
        return _ok(measured)
    fact = str(dup) + " of " + str(products) + " products share a title with another product."
    proof = [measured, "that is " + _pct_of(dup, products) + " of the listed products"]
    return _bad(measured, fact, proof)


def _eval_hygiene(facts):
    cat = _catalog(facts)
    if cat is None:
        return _nc_for(facts, "catalog", "the scan of the public product catalog for tidy catalog data was not available")
    stats = _subdict(cat, "stats")
    if stats is None:
        return _nc_for(facts, "catalog", "the catalog hygiene counts for product versions, vendor spellings and prices were not available", "stats")
    variants = _int_or_none(stats.get("variants")) or 0
    missing = _int_or_none(stats.get("missing_sku_variants")) or 0
    vendor = stats.get("vendor_spellings")
    if vendor is None:
        vendor = []
    if not isinstance(vendor, list):
        return _nc_for(facts, "catalog", "the list of vendor spellings in the catalog was not available", "stats")
    outlier = stats.get("price_outlier")
    if outlier is None:
        outlier = False
    if not isinstance(outlier, bool):
        return _nc_for(facts, "catalog", "whether a catalog price stands out far from the others was not available", "stats")
    measured = str(missing) + " of " + str(variants) + " product versions are missing a product code"
    failed = (variants > 0 and (missing / variants) > 0.30) or len(vendor) > 0 or outlier is True
    if not failed:
        return _ok(measured)
    flag_text = "set" if outlier else "not set"
    fact = str(missing) + " of " + str(variants) + " variants lack a SKU, " + str(len(vendor)) + " vendor spelling variant(s) exist and the price outlier flag is " + flag_text + "."
    proof = [measured]
    if len(vendor) > 0:
        proof.append(str(len(vendor)) + " vendor spellings differ")
    if outlier:
        proof.append("one price stands out far from the others")
    if stats.get("price_max") is not None and not isinstance(stats.get("price_max"), bool):
        proof.append("the highest price is " + _fmt(stats.get("price_max")))
    if stats.get("price_second") is not None and not isinstance(stats.get("price_second"), bool):
        proof.append("the second highest price is " + _fmt(stats.get("price_second")))
    return _bad(measured, fact, proof)


def _eval_not_found(facts):
    sw = _section(facts, "sitewide")
    sw_nf = _subdict(sw, "not_found") if sw is not None else None
    reading = _section(facts, "reading")
    rd_nf = _subdict(reading, "not_found") if reading is not None else None
    status = None
    if sw_nf is not None:
        status = _int_or_none(sw_nf.get("status"))
    judged = None
    helpful = None
    if rd_nf is not None:
        judged = rd_nf.get("judged")
        helpful = rd_nf.get("helpful")
    has_status = status is not None
    has_helpful = judged is True and isinstance(helpful, bool)
    if not has_status and not has_helpful:
        err = _section_error(facts, "sitewide", "not_found") or _section_error(facts, "reading", "not_found")
        phrase = "the check of a made-up missing page and whether it helps the visitor was not available"
        if err:
            phrase = phrase + ": " + err
        return _nc(phrase)
    failed_status = has_status and status != 404
    failed_helpful = has_helpful and helpful is False
    if has_status and has_helpful:
        if helpful:
            measured = "a missing page answered with " + str(status) + " and helped the visitor"
        else:
            measured = "a missing page answered with " + str(status) + " and did not help the visitor"
    elif has_status:
        measured = "a missing page answered with " + str(status)
    else:
        if helpful:
            measured = "a missing page helped the visitor"
        else:
            measured = "a missing page did not help the visitor"
    if not failed_status and not failed_helpful:
        return _ok(measured)
    if failed_status and failed_helpful:
        fact = "A made-up page answered with status " + str(status) + " instead of 404 and was not judged helpful for visitors."
    elif failed_status:
        fact = "A made-up page answered with status " + str(status) + " instead of 404."
    else:
        fact = "A made-up page was not judged helpful for visitors."
    proof = []
    if has_status:
        proof.append("a missing page answered with " + str(status))
    if sw_nf is not None and sw_nf.get("links") is not None and not isinstance(sw_nf.get("links"), bool):
        proof.append("the missing page offered " + _fmt(sw_nf.get("links")) + " links to the visitor")
    if has_helpful:
        if helpful:
            proof.append("the missing page helped the visitor")
        else:
            proof.append("the missing page did not help the visitor")
    if rd_nf is not None and rd_nf.get("reason"):
        proof.append("a note about the missing page says " + _phrase(rd_nf.get("reason"), 80))
    return _bad(measured, fact, proof)


def _eval_insecure(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the scan of the site for plain http links was not available")
    links = _subdict(sw, "http_links")
    if links is None:
        return _nc_for(facts, "sitewide", "the count of links that use the plain address was not available", "http_links")
    count = _int_or_none(links.get("count"))
    examples = links.get("examples")
    if count is None and isinstance(examples, list):
        count = len(examples)
    if count is None:
        return _nc_for(facts, "sitewide", "the count of links that use the plain address instead of the secure one was not available", "http_links")
    if count < 1:
        return _ok("no links use the plain address instead of the secure one")
    measured = str(count) + " links use the plain address instead of the secure one"
    fact = str(count) + " plain http link(s) appear on the site."
    proof = [measured]
    if isinstance(examples, list):
        for item in examples:
            if len(proof) >= 6:
                break
            proof.append("a link uses the plain address at " + _phrase(item, 100))
    return _bad(measured, fact, proof)


def _eval_unpinned(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the scan of the site for outside scripts pinned to a version was not available")
    unpinned = sw.get("unpinned")
    if not isinstance(unpinned, list):
        return _nc_for(facts, "sitewide", "the list of outside scripts that are not locked to a version was not available")
    n = len(unpinned)
    if n == 0:
        return _ok("all outside scripts are locked to a version")
    measured = str(n) + " outside scripts are not locked to a version"
    fact = str(n) + " outside script(s) are not pinned to a version."
    proof = []
    for item in unpinned[:6]:
        proof.append("an outside script at " + _phrase(item, 100) + " is not locked to a version")
    return _bad(measured, fact, proof)


def _eval_third_party(facts):
    browser = _section(facts, "browser")
    if browser is None:
        return _nc_for(facts, "browser", "the phone browser check of outside services loaded on each page was not available")
    val = browser.get("third_party_hosts")
    hosts = []
    count = None
    if isinstance(val, list):
        count = len(val)
        hosts = val
    elif _num(val) is not None:
        count = int(val)
    elif isinstance(val, dict) and not val.get("error"):
        c = _int_or_none(val.get("count"))
        if c is not None:
            count = c
        elif isinstance(val.get("hosts"), list):
            hosts = val.get("hosts")
            count = len(hosts)
    if count is None:
        return _nc_for(facts, "browser", "the count of outside services loaded on each page was not available")
    measured = str(count) + " outside services are loaded on each page"
    if count <= 15:
        return _ok(measured)
    fact = "The site uses " + str(count) + " outside service host(s)."
    proof = [measured]
    for host in hosts:
        if len(proof) >= 6:
            break
        proof.append("an outside service is loaded from " + _phrase(host, 100))
    return _bad(measured, fact, proof)


def _eval_phones(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the scan of the site for phone numbers was not available")
    phones = _subdict(sw, "phones")
    if phones is None:
        return _nc_for(facts, "sitewide", "the count of phone numbers on the site was not available", "phones")
    count = _int_or_none(phones.get("count"))
    distinct = _int_or_none(phones.get("distinct"))
    if count is None:
        count = distinct
    if count is None:
        return _nc_for(facts, "sitewide", "the count of phone numbers that appear on the site was not available", "phones")
    measured = str(count) + " phone numbers appear on the site"
    if count <= 3:
        return _ok(measured)
    fact = str(count) + " phone number(s) appear on the site."
    proof = [measured]
    if distinct is not None:
        proof.append(str(distinct) + " different phone numbers appear on the site")
    return _bad(measured, fact, proof)


def _eval_headings(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the scan of the site's pages for main headings was not available")
    headings = _subdict(sw, "headings")
    if headings is None:
        return _nc_for(facts, "sitewide", "the main heading counts for the site's pages were not available", "headings")
    empty = _int_or_none(headings.get("empty_h1")) or 0
    missing = _int_or_none(headings.get("missing_h1"))
    missing_count = missing if missing is not None else 0
    repeated = headings.get("repeated")
    rep_text = ""
    rep_pages = None
    if isinstance(repeated, dict):
        rep_text = _phrase(repeated.get("text", ""), 60)
        rep_pages = _int_or_none(repeated.get("pages"))
    elif isinstance(repeated, str):
        rep_text = _phrase(repeated, 60)
    failed = repeated is not None or empty > 0 or missing_count > 0
    if rep_pages is not None and missing_count > 0:
        measured = "the same main heading repeats on " + str(rep_pages) + " pages and " + str(missing_count) + " pages have no main heading"
    elif rep_pages is not None:
        measured = "the same main heading repeats on " + str(rep_pages) + " pages"
    elif missing_count > 0 and empty > 0:
        measured = str(missing_count) + " pages have no main heading and " + str(empty) + " pages have an empty main heading"
    elif missing_count > 0:
        measured = str(missing_count) + " pages have no main heading"
    elif empty > 0:
        measured = str(empty) + " pages have an empty main heading"
    else:
        measured = "each page has its own heading"
    if not failed:
        return _ok(measured)
    if repeated is not None and empty > 0 and missing_count > 0:
        fact = "The heading '" + rep_text + "' repeats across pages and " + str(empty) + " page(s) have an empty main heading and " + str(missing_count) + " page(s) have no main heading."
    elif repeated is not None and missing_count > 0:
        fact = "The heading '" + rep_text + "' repeats across pages and " + str(missing_count) + " page(s) have no main heading."
    elif repeated is not None and empty > 0:
        fact = "The heading '" + rep_text + "' repeats across pages and " + str(empty) + " page(s) have an empty main heading."
    elif repeated is not None:
        fact = "The heading '" + rep_text + "' repeats across pages."
    elif missing_count > 0 and empty > 0:
        fact = str(empty) + " page(s) have an empty main heading and " + str(missing_count) + " page(s) have no main heading."
    elif missing_count > 0:
        fact = str(missing_count) + " page(s) have no main heading."
    else:
        fact = str(empty) + " page(s) have an empty main heading."
    proof = []
    if empty > 0:
        proof.append(str(empty) + " pages have an empty main heading")
    if missing is not None:
        proof.append(str(missing) + " pages have no main heading")
    if repeated is not None:
        proof.append("the heading '" + rep_text + "' repeats across pages")
    if rep_pages is not None:
        proof.append("that heading repeats on " + str(rep_pages) + " pages")
    if not proof:
        proof.append(measured)
    return _bad(measured, fact, proof)


def _eval_structured(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the scan of the site for machine-readable data problems was not available")
    structured = _subdict(sw, "structured")
    if structured is None:
        return _nc_for(facts, "sitewide", "the list of problems with machine-readable data was not available", "structured")
    problems = structured.get("problems")
    if not isinstance(problems, list):
        return _nc_for(facts, "sitewide", "the list of problems with machine-readable data on the site was not available", "structured")
    n = len(problems)
    if n == 0:
        return _ok("no problems with machine-readable data were found")
    measured = str(n) + " problems with machine-readable data were found"
    fact = str(n) + " structured data problem(s) were found."
    proof = []
    for item in problems[:6]:
        proof.append("machine-readable data has a problem involving " + _phrase(item, 100))
    return _bad(measured, fact, proof)


def _eval_sitemap(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the scan of the site map for utility pages was not available")
    sitemap = _subdict(sw, "sitemap")
    if sitemap is None:
        return _nc_for(facts, "sitewide", "the list of utility pages in the site map was not available", "sitemap")
    utility = sitemap.get("utility")
    if not isinstance(utility, list):
        return _nc_for(facts, "sitewide", "the list of utility pages listed in the site map was not available", "sitemap")
    n = len(utility)
    if n == 0:
        return _ok("no utility pages are listed in the site map")
    measured = str(n) + " utility pages are listed in the site map"
    fact = str(n) + " utility page(s) appear in the sitemap."
    proof = []
    urls = sitemap.get("urls")
    if isinstance(urls, list):
        proof.append("the site map lists " + str(len(urls)) + " pages")
    elif urls is not None and not isinstance(urls, bool):
        proof.append("the site map lists " + _fmt(urls) + " pages")
    for item in utility:
        if len(proof) >= 6:
            break
        proof.append("a utility page called " + _phrase(item, 100) + " is listed in the site map")
    return _bad(measured, fact, proof)


def _eval_stale(facts):
    reading = _section(facts, "reading")
    if reading is None:
        return _nc_for(facts, "reading", "the scan of the site's other pages for leftover pages was not available")
    stale = reading.get("stale")
    if not isinstance(stale, list):
        return _nc_for(facts, "reading", "the list of leftover pages on the site was not available")
    n = len(stale)
    if n == 0:
        return _ok("no leftover pages were found")
    measured = str(n) + " leftover pages were found"
    fact = str(n) + " leftover stale page(s) were found."
    proof = []
    for item in stale[:6]:
        if isinstance(item, dict):
            url = _phrase(item.get("url", ""), 100)
            reason = _phrase(item.get("reason", ""), 60)
            if url and reason:
                proof.append("a leftover page at " + url + " was found because " + reason)
            elif url:
                proof.append("a leftover page at " + url + " was found")
        else:
            proof.append("a leftover page at " + _phrase(item, 100) + " was found")
    return _bad(measured, fact, proof)


def _eval_stack(facts):
    sw = _section(facts, "sitewide")
    if sw is None:
        return _nc_for(facts, "sitewide", "the scan of the site for the technologies it uses was not available")
    stack = sw.get("stack")
    if not isinstance(stack, list):
        return _nc_for(facts, "sitewide", "the list of technologies the site uses was not available")
    n = len(stack)
    measured = "the site uses " + str(n) + " technologies"
    if n < 4:
        return _ok(measured)
    fact = "The site uses " + str(n) + " technologies."
    proof = []
    for item in stack[:6]:
        proof.append("the site uses the technology called " + _phrase(item, 80))
    return _bad(measured, fact, proof)


def _email_auth(facts):
    trust = _section(facts, "trust")
    if trust is None:
        return None
    return _subdict(trust, "email_auth")


def _eval_spf(facts):
    ea = _email_auth(facts)
    if ea is None:
        return _nc_for(facts, "trust", "the check of the mail sender list was not available", "email_auth")
    spf = ea.get("spf")
    if not isinstance(spf, bool):
        return _nc_for(facts, "trust", "whether the mail sender list is strict was not available", "email_auth")
    if "spf_all" not in ea and "spf_lookups" not in ea:
        return _nc_for(facts, "trust", "the mail sender list result and its lookup count were not available", "email_auth")
    spf_all_raw = ea.get("spf_all")
    if spf_all_raw is None:
        spf_all = ""
    else:
        spf_all = _clean(spf_all_raw, 40)
    lookups = _int_or_none(ea.get("spf_lookups")) or 0
    if spf_all in ("+all", "?all", ""):
        sender = "the mail sender list lets any sender send mail"
    else:
        sender = "the mail sender list only lets named senders send mail"
    measured = sender + " and uses " + str(lookups) + " lookups"
    failed = spf is True and (spf_all in ("+all", "?all", "") or lookups > 10)
    if not failed:
        return _ok(measured)
    fact = "The mail sender list ends with " + spf_all + " and uses " + str(lookups) + " lookups."
    proof = [sender, "the mail sender list uses " + str(lookups) + " lookups"]
    if ea.get("checked_domain"):
        proof.append("the mail sender list was checked for " + _phrase(ea.get("checked_domain"), 80))
    return _bad(measured, fact, proof)


def _eval_dmarc(facts):
    ea = _email_auth(facts)
    if ea is None:
        return _nc_for(facts, "trust", "the check of mail abuse report collection was not available", "email_auth")
    dmarc = ea.get("dmarc")
    reports = ea.get("dmarc_reports")
    if not isinstance(dmarc, str) or not isinstance(reports, bool):
        return _nc_for(facts, "trust", "the DMARC policy and whether mail abuse reports are collected were not available", "email_auth")
    if dmarc == "none":
        dmarc_part = "DMARC lets anything through"
    else:
        dmarc_part = "DMARC is set to " + _phrase(dmarc, 40)
    if reports:
        reports_part = "mail abuse reports are collected"
    else:
        reports_part = "mail abuse reports are not collected"
    measured = dmarc_part + " and " + reports_part
    failed = dmarc == "none" and reports is False
    if not failed:
        return _ok(measured)
    fact = "The DMARC policy is none and abuse reports are not collected."
    proof = [dmarc_part, reports_part]
    if ea.get("checked_domain"):
        proof.append("DMARC was checked for " + _phrase(ea.get("checked_domain"), 80))
    return _bad(measured, fact, proof)


def _eval_robots(facts):
    wp = _section(facts, "wordpress")
    source = wp
    if source is None:
        source = _section(facts, "robots")
    if source is None:
        err = _section_error(facts, "wordpress") or _section_error(facts, "robots")
        phrase = "the check of the crawler rules for the site was not available"
        if err:
            phrase = phrase + ": " + err
        return _nc(phrase)
    if "robots_crawl_delay" not in source and "robots_duplicate_groups" not in source:
        err = _section_error(facts, "wordpress") or _section_error(facts, "robots")
        phrase = "the crawler delay and duplicate group results were not available"
        if err:
            phrase = phrase + ": " + err
        return _nc(phrase)
    delay = source.get("robots_crawl_delay")
    dup = source.get("robots_duplicate_groups")
    if delay is None:
        delay = False
    if dup is None:
        dup = False
    if not isinstance(delay, bool) or not isinstance(dup, bool):
        err = _section_error(facts, "wordpress") or _section_error(facts, "robots")
        phrase = "whether crawler rules set a delay or contain duplicate groups was not available"
        if err:
            phrase = phrase + ": " + err
        return _nc(phrase)
    if delay and dup:
        measured = "crawler rules set a delay and contain duplicate groups"
    elif delay:
        measured = "crawler rules set a delay"
    elif dup:
        measured = "crawler rules contain duplicate groups"
    else:
        measured = "crawler rules are clean"
    failed = delay is True or dup is True
    if not failed:
        return _ok(measured)
    if delay and dup:
        fact = "Crawler rules set a crawl delay and contain duplicate groups."
    elif delay:
        fact = "Crawler rules set a crawl delay."
    else:
        fact = "Crawler rules contain duplicate groups."
    proof = []
    if delay:
        proof.append("crawler rules set a delay")
    if dup:
        proof.append("crawler rules contain duplicate groups")
    return _bad(measured, fact, proof)


EVALUATORS = {
    "form_unencrypted": _eval_form_unencrypted,
    "secure_address": _eval_secure_address,
    "dead_call_to_action": _eval_dead_cta,
    "documents_dead": _eval_documents,
    "catalog_payment_requests": _eval_payment,
    "catalog_personal_data": _eval_personal,
    "catalog_serial_numbers": _eval_serial,
    "catalog_unbuyable": _eval_unbuyable,
    "language_edition": _eval_language,
    "server_response": _eval_server,
    "bare_domain_https": _eval_bare,
    "mobile_first_view": _eval_mobile_first_view,
    "robots_blocks_pages": _eval_robots_blocks_pages,
    "php_end_of_life": _eval_php_end_of_life,
    "old_script_library": _eval_old_script_library,
    "default_content": _eval_default_content,
    "xmlrpc_enabled": _eval_xmlrpc_enabled,
    "zoom_disabled": _eval_zoom_disabled,
    "tap_to_call": _eval_tap_to_call,
    "low_contrast": _eval_low_contrast,
    "staging_references": _eval_staging,
    "wordpress_core": _eval_wp_core,
    "wordpress_plugins": _eval_wp_plugins,
    "catalog_test_items": _eval_test_items,
    "catalog_thin": _eval_thin,
    "catalog_duplicates": _eval_duplicates,
    "catalog_hygiene": _eval_hygiene,
    "not_found_page": _eval_not_found,
    "insecure_links": _eval_insecure,
    "unpinned_dependencies": _eval_unpinned,
    "third_party_load": _eval_third_party,
    "phone_numbers": _eval_phones,
    "heading_repeated": _eval_headings,
    "structured_data_quality": _eval_structured,
    "sitemap_hygiene": _eval_sitemap,
    "stale_pages": _eval_stale,
    "tech_stack": _eval_stack,
    "spf_policy": _eval_spf,
    "dmarc_reporting": _eval_dmarc,
    "robots_rules": _eval_robots,
}

_CHECK_NC_PHRASES = {
    "form_unencrypted": "the scan of the site's forms for encryption was not available",
    "secure_address": "the check of the secure address and its certificate was not available",
    "dead_call_to_action": "the scan of the site's main buttons was not available",
    "documents_dead": "the scan of the site's downloadable documents was not available",
    "catalog_payment_requests": "the scan of the public product catalog for payment requests was not available",
    "catalog_personal_data": "the scan of the public product catalog for customer or order details was not available",
    "catalog_serial_numbers": "the scan of the public product catalog for serial numbers was not available",
    "catalog_unbuyable": "the scan of the public product catalog for products that cannot be bought was not available",
    "language_edition": "the scan of the site's second-language pages was not available",
    "server_response": "the scan of the site's page response times was not available",
    "bare_domain_https": "the check of the site address with and without www was not available",
    "mobile_first_view": "the phone browser check of the site's main content time was not available",
    "robots_blocks_pages": "the scan of the site's important pages for search engine blocking was not available",
    "php_end_of_life": "the check of the server software version was not available",
    "old_script_library": "the check of the site's script library versions was not available",
    "default_content": "the scan of the site for untouched starter pages was not available",
    "xmlrpc_enabled": "the check of unused remote access on the server was not available",
    "zoom_disabled": "the phone browser check of zoom on the site's pages was not available",
    "tap_to_call": "the phone browser check of phone numbers that can be tapped to call was not available",
    "low_contrast": "the phone browser check of text contrast on the site was not available",
    "staging_references": "the scan of the site for test-server references was not available",
    "wordpress_core": "the check of the WordPress version on the site was not available",
    "wordpress_plugins": "the check of the site's plugin versions was not available",
    "catalog_test_items": "the scan of the public product catalog for test or leftover listings was not available",
    "catalog_thin": "the scan of the public product catalog for listings with photos and descriptions was not available",
    "catalog_duplicates": "the scan of the public product catalog for duplicate product titles was not available",
    "catalog_hygiene": "the scan of the public product catalog for tidy catalog data was not available",
    "not_found_page": "the check of a made-up missing page and whether it helps the visitor was not available",
    "insecure_links": "the scan of the site for plain http links was not available",
    "unpinned_dependencies": "the scan of the site for outside scripts pinned to a version was not available",
    "third_party_load": "the phone browser check of outside services loaded on each page was not available",
    "phone_numbers": "the scan of the site for phone numbers was not available",
    "heading_repeated": "the scan of the site's pages for main headings was not available",
    "structured_data_quality": "the scan of the site for machine-readable data problems was not available",
    "sitemap_hygiene": "the scan of the site map for utility pages was not available",
    "stale_pages": "the scan of the site's other pages for leftover pages was not available",
    "tech_stack": "the scan of the site for the technologies it uses was not available",
    "spf_policy": "the check of the mail sender list was not available",
    "dmarc_reporting": "the check of mail abuse report collection was not available",
    "robots_rules": "the check of the crawler rules for the site was not available",
}


def _check_nc_phrase(check):
    return _CHECK_NC_PHRASES.get(check, "the measurement needed for this requirement was not available")


def _empty_result():
    checklist = []
    not_checked = []
    for check, category, severity, low, high, label in RULE_DEFS:
        reason = _check_nc_phrase(check)
        checklist.append({"label": label, "status": "not_checked", "measured": reason, "severity": severity, "category": category})
        not_checked.append({"check": check, "reason": reason})
    checklist.append({"label": "Mail is signed (DKIM)", "status": "not_checked", "measured": "no signing key under the common names; cannot be confirmed from outside", "severity": "LOW", "category": "Trust"})
    return {"findings": [], "checklist": checklist, "passed": [], "not_checked": not_checked}


def build_pro_findings(facts):
    try:
        if not isinstance(facts, dict):
            facts = {}
        findings = []
        checklist = []
        passed = []
        not_checked = []
        cat_raw = _raw_section(facts, "catalog")
        catalog_missing = cat_raw is not None and cat_raw.get("found") is False
        wp_raw = _raw_section(facts, "wordpress")
        wp_missing = wp_raw is not None and wp_raw.get("is_wordpress") is False
        for check, category, severity, low, high, label in RULE_DEFS:
            status = "not_checked"
            measured = _check_nc_phrase(check)
            reason = _check_nc_phrase(check)
            fact = ""
            proof = []
            sev = severity
            try:
                if check in CATALOG_CHECKS and catalog_missing:
                    reason = "no public product catalog found"
                    measured = reason
                elif check in WP_CHECKS and wp_missing:
                    reason = "the site is not built on WordPress"
                    measured = reason
                else:
                    func = EVALUATORS.get(check)
                    if func is None:
                        reason = _check_nc_phrase(check)
                    else:
                        result = func(facts)
                        status = result[0]
                        measured = result[1]
                        fact = result[2]
                        proof = result[3]
                        if result[4] is not None:
                            sev = result[4]
                        reason = result[5] if result[5] else _check_nc_phrase(check)
                        if status == "not_checked":
                            measured = reason
            except Exception:
                status = "not_checked"
                reason = _check_nc_phrase(check)
                measured = reason
                fact = ""
                proof = []
                sev = severity
            if status == "fail":
                findings.append({
                    "check": check,
                    "severity": sev,
                    "fact": fact,
                    "cost_low_usd": low,
                    "cost_high_usd": high,
                    "category": category,
                    "proof": list(proof)[:6],
                })
            elif status == "pass":
                passed.append(label)
            else:
                status = "not_checked"
                if not reason:
                    reason = _check_nc_phrase(check)
                not_checked.append({"check": check, "reason": reason})
                measured = reason
            checklist.append({"label": label, "status": status, "measured": measured, "severity": sev, "category": category})
        dkim_status = "not_checked"
        dkim_measured = "no signing key under the common names; cannot be confirmed from outside"
        try:
            ea = _email_auth(facts)
            if ea is not None:
                selectors = ea.get("dkim_selectors_found")
                names = []
                if isinstance(selectors, list):
                    for item in selectors:
                        text = _phrase(item, 60)
                        if text:
                            names.append(text)
                elif isinstance(selectors, str) and _phrase(selectors, 60):
                    names.append(_phrase(selectors, 60))
                if names:
                    dkim_status = "pass"
                    dkim_measured = "mail signing keys were found for " + " and ".join(names)
        except Exception:
            dkim_status = "not_checked"
            dkim_measured = "no signing key under the common names; cannot be confirmed from outside"
        checklist.append({"label": "Mail is signed (DKIM)", "status": dkim_status, "measured": dkim_measured, "severity": "LOW", "category": "Trust"})
        return {"findings": findings, "checklist": checklist, "passed": passed, "not_checked": not_checked}
    except Exception:
        try:
            return _empty_result()
        except Exception:
            return {"findings": [], "checklist": [], "passed": [], "not_checked": []}
