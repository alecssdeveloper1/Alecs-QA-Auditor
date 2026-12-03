import datetime
import html
import re
import warnings
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import unquote, urlparse

import requests
from netguard import BlockedAddress, safe_get

__all__ = ["run_trust_checks"]

_CHECKED_HEADERS = [
    "strict-transport-security",
    "content-security-policy",
    "x-frame-options",
    "x-content-type-options",
    "referrer-policy",
]

_CONSUMER_DOMAINS = {
    "gmail.com",
    "yahoo.com",
    "hotmail.com",
    "outlook.com",
    "aol.com",
    "icloud.com",
    "live.com",
}

_FILE_ENDINGS = {
    "png",
    "jpg",
    "jpeg",
    "gif",
    "webp",
    "svg",
    "css",
    "js",
}

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![A-Za-z0-9])")

_DKIM_SELECTORS = [
    "google",
    "default",
    "selector1",
    "selector2",
    "k1",
    "k2",
    "s1",
    "s2",
    "dkim",
    "mail",
    "smtp",
    "shopify",
    "mandrill",
    "mailjet",
    "sendgrid",
    "zoho",
]


def _default_result(error):
    try:
        return {
            "security_headers": {
                "present": [],
                "missing": list(_CHECKED_HEADERS),
            },
            "cms": {"name": "", "version_disclosed": ""},
            "wordpress_users_exposed": False,
            "emails": {
                "addresses": [],
                "consumer_mailbox": [],
                "domains_without_mail": [],
            },
            "email_auth": {
                "spf": False,
                "dmarc": "missing",
                "checked_domain": "",
                "spf_record": "",
                "spf_all": "",
                "spf_lookups": 0,
                "dmarc_record": "",
                "dmarc_reports": False,
                "dkim_selectors_found": [],
                "mx_hosts": [],
                "mail_provider": "",
            },
            "domain": {"expires_on": "", "days_left": None, "name": ""},
            "error": error,
        }
    except Exception:
        return {
            "security_headers": {"present": [], "missing": []},
            "cms": {"name": "", "version_disclosed": ""},
            "wordpress_users_exposed": False,
            "emails": {
                "addresses": [],
                "consumer_mailbox": [],
                "domains_without_mail": [],
            },
            "email_auth": {
                "spf": False,
                "dmarc": "missing",
                "checked_domain": "",
                "spf_record": "",
                "spf_all": "",
                "spf_lookups": 0,
                "dmarc_record": "",
                "dmarc_reports": False,
                "dkim_selectors_found": [],
                "mx_hosts": [],
                "mail_provider": "",
            },
            "domain": {"expires_on": "", "days_left": None, "name": ""},
            "error": "error",
        }


def _is_ok_status(response):
    try:
        status = getattr(response, "status_code", None)
        if isinstance(status, bool):
            return False
        if isinstance(status, int):
            return status == 200
        return False
    except Exception:
        return False


def _site_domain(value):
    try:
        if not isinstance(value, str) or not value.strip():
            return ""
        host = urlparse(value.strip()).hostname or ""
        host = host.strip().lower().rstrip(".")
        if host.startswith("www."):
            host = host[4:]
        return host
    except Exception:
        return ""


def _response_text(response):
    try:
        raw = getattr(response, "text", "")
        if isinstance(raw, bytes):
            return raw.decode("utf-8", "ignore")
        if isinstance(raw, str):
            return raw
        return ""
    except Exception:
        return ""


def _cms_from_generator(content):
    try:
        lower = content.lower()
        name = ""
        if "wordpress" in lower:
            name = "WordPress"
        elif "shopify" in lower:
            name = "Shopify"
        elif "wix" in lower:
            name = "Wix"
        elif "squarespace" in lower:
            name = "Squarespace"
        elif "joomla" in lower:
            name = "Joomla"
        elif "drupal" in lower:
            name = "Drupal"
        elif "typo3" in lower:
            name = "TYPO3"
        elif "ghost" in lower:
            name = "Ghost"
        elif "webflow" in lower:
            name = "Webflow"
        else:
            token = re.match(r"[A-Za-z][A-Za-z0-9_-]*", content.strip())
            if token:
                name = token.group(0)
        version = ""
        if name:
            match = re.search(r"\d+(?:\.\d+)*", content)
            if match:
                version = match.group(0)
        return (name, version)
    except Exception:
        return ("", "")


def _cms_from_markers(text):
    try:
        lower = text.lower()
        definitions = [
            (
                "WordPress",
                ["wp-content/", "wp-includes/", "wp-json", "wp-admin/", "wordpress"],
            ),
            ("Shopify", ["cdn.shopify.com", "myshopify.com", "shopify"]),
            ("Wix", ["wixstatic.com", "_wix", "wix.com", "wix-"]),
            (
                "Squarespace",
                ["static1.squarespace.com", "squarespace.com", "squarespace"],
            ),
        ]
        candidates = []
        for name, markers in definitions:
            positions = []
            for marker in markers:
                pos = lower.find(marker)
                if pos != -1:
                    positions.append(pos)
            if positions:
                candidates.append((min(positions), name))
        if not candidates:
            return ("", "")
        candidates.sort(key=lambda item: item[0])
        return (candidates[0][1], "")
    except Exception:
        return ("", "")


def _detect_cms(text):
    try:
        if not text:
            return ("", "")
        generator = None
        match = re.search(
            r"<meta[^>]+name\s*=\s*[\"']generator[\"'][^>]*content\s*=\s*[\"']([^\"']*)[\"']",
            text,
            re.IGNORECASE,
        )
        if match:
            generator = match.group(1)
        else:
            match = re.search(
                r"<meta[^>]+content\s*=\s*[\"']([^\"']*)[\"'][^>]*name\s*=\s*[\"']generator[\"']",
                text,
                re.IGNORECASE,
            )
            if match:
                generator = match.group(1)
        if generator is not None and generator.strip():
            name, version = _cms_from_generator(generator)
            if name:
                return (name, version)
        return _cms_from_markers(text)
    except Exception:
        return ("", "")


def _dns_lookup(name, record_type):
    try:
        if not name:
            return []
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            response = requests.get(
                "https://dns.google/resolve",
                params={"name": name, "type": record_type},
                timeout=6,
            )
        if response is None:
            return []
        if not _is_ok_status(response):
            return []
        data = response.json()
        if not isinstance(data, dict):
            return []
        answers = data.get("Answer")
        if not isinstance(answers, list):
            return []
        result = []
        for entry in answers:
            if isinstance(entry, dict):
                value = entry.get("data")
                if isinstance(value, str) and value:
                    result.append(value)
        return result
    except Exception:
        return []


def _candidate_domains(domain):
    try:
        if not isinstance(domain, str) or not domain.strip():
            return []
        host = domain.strip().lower().rstrip(".")
        if host.startswith("www."):
            host = host[4:]
        labels = [label for label in host.split(".") if label]
        if not labels:
            return []
        if len(labels) <= 2:
            return [".".join(labels)]
        candidates = []
        while len(labels) > 2:
            candidates.append(".".join(labels))
            labels = labels[1:]
        candidates.append(".".join(labels))
        return candidates
    except Exception:
        return []


def _wordpress_users_exposed(final_url):
    try:
        if not isinstance(final_url, str) or not final_url:
            return False
        parsed = urlparse(final_url)
        if not parsed.hostname:
            return False
        scheme = parsed.scheme or "https"
        users_url = scheme + "://" + parsed.netloc + "/wp-json/wp/v2/users"
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            response = safe_get(
                users_url,
                headers={"User-Agent": _USER_AGENT},
                timeout=8,
                allow_redirects=True,
                verify=False,
            )
        if response is None:
            return False
        if not _is_ok_status(response):
            return False
        data = response.json()
        if not isinstance(data, list) or not data:
            return False
        for entry in data:
            if isinstance(entry, dict) and entry.get("slug"):
                return True
        return False
    except Exception:
        return False


def _extract_emails(text):
    try:
        if not text:
            return []
        cleaned = html.unescape(text)
        try:
            cleaned = unquote(cleaned)
        except Exception:
            pass
        addresses = []
        seen = set()
        for match in _EMAIL_RE.finditer(cleaned):
            email = match.group(0).strip().lower().rstrip(".")
            email = email.strip(".,;:!?()[]{}<>\"'")
            if not email or "@" not in email:
                continue
            if email in seen:
                continue
            local_part, _, domain_part = email.partition("@")
            if not local_part or not domain_part:
                continue
            tld = domain_part.rsplit(".", 1)[-1] if "." in domain_part else ""
            if len(tld) < 2 or not tld.isalpha():
                continue
            if tld in _FILE_ENDINGS:
                continue
            if re.search(r"[0-9]x$", local_part):
                continue
            if (
                domain_part == "example.com"
                or domain_part.endswith(".example.com")
                or "sentry" in domain_part
                or "wixpress" in domain_part
            ):
                continue
            seen.add(email)
            addresses.append(email)
            if len(addresses) >= 10:
                break
        return addresses
    except Exception:
        return []


def _emails_info(text):
    try:
        addresses = _extract_emails(text)
        consumer_mailbox = []
        other_domains = []
        seen_domains = set()
        for email in addresses:
            domain = email.rsplit("@", 1)[-1] if "@" in email else ""
            if domain in _CONSUMER_DOMAINS:
                consumer_mailbox.append(email)
            else:
                if domain and domain not in seen_domains:
                    seen_domains.add(domain)
                    other_domains.append(domain)
        domains_without_mail = []
        for domain in other_domains:
            if not _dns_lookup(domain, "MX"):
                domains_without_mail.append(domain)
        return {
            "addresses": addresses,
            "consumer_mailbox": consumer_mailbox,
            "domains_without_mail": domains_without_mail,
        }
    except Exception:
        return {
            "addresses": [],
            "consumer_mailbox": [],
            "domains_without_mail": [],
        }


def _spf_all_value(record):
    try:
        if not record:
            return ""
        allowed = ("-all", "~all", "?all", "+all")
        tokens = str(record).split()
        for token in reversed(tokens):
            cleaned = token.strip().lower().strip(";,")
            if cleaned in allowed:
                return cleaned
        return ""
    except Exception:
        return ""


def _spf_lookups_count(record):
    try:
        if not record:
            return 0
        count = 0
        for token in str(record).split():
            text = token.strip().lower()
            base = text.lstrip("-+?~")
            if base.startswith("include:") or base == "include":
                count += 1
            elif base.startswith("exists:") or base == "exists":
                count += 1
            elif base.startswith("redirect=") or base == "redirect":
                count += 1
            elif base == "ptr" or base.startswith("ptr:") or base.startswith("ptr/"):
                count += 1
            elif base == "a" or base.startswith("a:") or base.startswith("a/"):
                count += 1
            elif base == "mx" or base.startswith("mx:") or base.startswith("mx/"):
                count += 1
        return count
    except Exception:
        return 0


def _mx_hosts_from_records(records):
    try:
        hosts = []
        seen = set()
        for record in records or []:
            if not isinstance(record, str):
                continue
            parts = record.strip().split()
            if not parts:
                continue
            host = parts[-1].strip().lower().rstrip(".")
            if not host or host in seen:
                continue
            seen.add(host)
            hosts.append(host)
            if len(hosts) >= 5:
                break
        return hosts
    except Exception:
        return []


def _mail_provider(hosts):
    try:
        if not hosts:
            return ""
        for host in hosts:
            text = str(host).lower()
            if "google" in text:
                return "Google"
            if "outlook" in text or "office365" in text or "microsoft" in text:
                return "Microsoft"
            if "zoho" in text:
                return "Zoho"
            if "proton" in text:
                return "Proton"
        return "other"
    except Exception:
        return ""


def _empty_email_auth(checked_domain):
    return {
        "spf": False,
        "dmarc": "missing",
        "checked_domain": checked_domain or "",
        "spf_record": "",
        "spf_all": "",
        "spf_lookups": 0,
        "dmarc_record": "",
        "dmarc_reports": False,
        "dkim_selectors_found": [],
        "mx_hosts": [],
        "mail_provider": "",
    }


def _email_auth(domain):
    try:
        candidates = _candidate_domains(domain)
        if not candidates:
            return _empty_email_auth("")
        shortest = candidates[-1]
        spf_by = {}
        dmarc_by = {}
        try:
            with ThreadPoolExecutor(max_workers=10) as executor:
                futures = {}
                for candidate in candidates:
                    futures[executor.submit(_dns_lookup, candidate, "TXT")] = (
                        "spf",
                        candidate,
                    )
                    futures[
                        executor.submit(_dns_lookup, "_dmarc." + candidate, "TXT")
                    ] = ("dmarc", candidate)
                for future, meta in list(futures.items()):
                    kind, candidate = meta
                    try:
                        values = future.result()
                    except Exception:
                        values = []
                    if not isinstance(values, list):
                        values = []
                    if kind == "spf":
                        spf_by[candidate] = values
                    else:
                        dmarc_by[candidate] = values
        except Exception:
            for candidate in candidates:
                spf_by[candidate] = _dns_lookup(candidate, "TXT")
                dmarc_by[candidate] = _dns_lookup("_dmarc." + candidate, "TXT")
        spf = False
        spf_domain = None
        spf_record = ""
        for candidate in candidates:
            txt_records = spf_by.get(candidate) or []
            found_spf = False
            for record in txt_records:
                if not isinstance(record, str):
                    continue
                cleaned = record.replace('"', "").strip()
                if cleaned.lower().startswith("v=spf1"):
                    found_spf = True
                    spf_record = cleaned
                    break
            if found_spf:
                spf = True
                spf_domain = candidate
                break
        dmarc = "missing"
        dmarc_domain = None
        dmarc_record = ""
        dmarc_reports = False
        for candidate in candidates:
            dmarc_records = dmarc_by.get(candidate) or []
            if not dmarc_records:
                continue
            combined = " ".join(
                str(item).replace('"', "").strip()
                for item in dmarc_records
                if isinstance(item, str)
            ).lower()
            match = re.search(r"p\s*=\s*(none|quarantine|reject)", combined)
            if match:
                dmarc = match.group(1)
            else:
                dmarc = "missing"
            for item in dmarc_records:
                if isinstance(item, str) and item.strip():
                    dmarc_record = item.replace('"', "").strip()
                    break
            dmarc_reports = bool(
                re.search(r"rua\s*=\s*mailto:", combined, re.IGNORECASE)
            )
            dmarc_domain = candidate
            break
        found_domains = []
        if spf_domain:
            found_domains.append(spf_domain)
        if dmarc_domain:
            found_domains.append(dmarc_domain)
        if found_domains:
            checked_domain = shortest
            for candidate in candidates:
                if candidate in found_domains:
                    checked_domain = candidate
        else:
            checked_domain = shortest
        dkim_by = {}
        mx_records = []
        if checked_domain:
            try:
                with ThreadPoolExecutor(max_workers=10) as executor:
                    futures = {}
                    for selector in _DKIM_SELECTORS:
                        futures[
                            executor.submit(
                                _dns_lookup,
                                selector + "._domainkey." + checked_domain,
                                "TXT",
                            )
                        ] = ("dkim", selector)
                    futures[
                        executor.submit(_dns_lookup, checked_domain, "MX")
                    ] = ("mx", None)
                    for future, meta in list(futures.items()):
                        kind, selector = meta
                        try:
                            values = future.result()
                        except Exception:
                            values = []
                        if not isinstance(values, list):
                            values = []
                        if kind == "dkim":
                            dkim_by[selector] = values
                        else:
                            mx_records = values
            except Exception:
                for selector in _DKIM_SELECTORS:
                    dkim_by[selector] = _dns_lookup(
                        selector + "._domainkey." + checked_domain, "TXT"
                    )
                mx_records = _dns_lookup(checked_domain, "MX")
        dkim_selectors_found = [
            selector
            for selector in _DKIM_SELECTORS
            if dkim_by.get(selector)
        ]
        mx_hosts = _mx_hosts_from_records(mx_records)
        return {
            "spf": spf,
            "dmarc": dmarc,
            "checked_domain": checked_domain,
            "spf_record": spf_record,
            "spf_all": _spf_all_value(spf_record),
            "spf_lookups": _spf_lookups_count(spf_record),
            "dmarc_record": dmarc_record,
            "dmarc_reports": bool(dmarc_reports),
            "dkim_selectors_found": dkim_selectors_found,
            "mx_hosts": mx_hosts,
            "mail_provider": _mail_provider(mx_hosts),
        }
    except Exception:
        try:
            fallback = _candidate_domains(domain)
            checked = fallback[-1] if fallback else ""
        except Exception:
            checked = ""
        return _empty_email_auth(checked)


def _domain_expiry(domain):
    try:
        candidates = _candidate_domains(domain)
        if not candidates:
            return {"expires_on": "", "days_left": None, "name": ""}
        shortest = candidates[-1]
        empty = {"expires_on": "", "days_left": None, "name": shortest}
        for candidate in candidates:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                response = requests.get(
                    "https://rdap.org/domain/" + candidate,
                    timeout=8,
                    allow_redirects=True,
                )
            if response is None:
                continue
            if not _is_ok_status(response):
                continue
            data = response.json()
            if not isinstance(data, dict):
                continue
            events = data.get("events")
            if not isinstance(events, list):
                continue
            for event in events:
                if not isinstance(event, dict):
                    continue
                action = str(event.get("eventAction", "")).strip().lower()
                if action != "expiration":
                    continue
                raw_date = str(event.get("eventDate", "")).strip()
                if not raw_date:
                    continue
                parsed_date = None
                try:
                    parsed_date = datetime.date.fromisoformat(raw_date[:10])
                except Exception:
                    try:
                        cleaned = raw_date.replace("Z", "+00:00")
                        parsed_date = datetime.datetime.fromisoformat(cleaned).date()
                    except Exception:
                        parsed_date = None
                if parsed_date is None:
                    continue
                return {
                    "expires_on": parsed_date.isoformat(),
                    "days_left": (parsed_date - datetime.date.today()).days,
                    "name": candidate,
                }
        return dict(empty)
    except Exception:
        try:
            fallback = _candidate_domains(domain)
            checked = fallback[-1] if fallback else ""
        except Exception:
            checked = ""
        return {"expires_on": "", "days_left": None, "name": checked}


def run_trust_checks(url):
    try:
        if not isinstance(url, str) or not url.strip():
            return _default_result("invalid URL")
        normalized = url.strip()
        if normalized.startswith("//"):
            normalized = "https:" + normalized
        elif "://" not in normalized:
            normalized = "https://" + normalized
        headers = {
            "User-Agent": _USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                response = safe_get(
                    normalized,
                    headers=headers,
                    timeout=15,
                    allow_redirects=True,
                    verify=False,
                )
        except BlockedAddress:
            return _default_result("blocked: private or local address")
        except Exception as exc:
            message = ""
            try:
                message = str(exc).strip()
            except Exception:
                message = ""
            if not message:
                message = exc.__class__.__name__
            return _default_result(message[:200])
        if response is None:
            return _default_result("empty response")
        final_url = getattr(response, "url", None)
        if not isinstance(final_url, str) or not final_url:
            final_url = normalized
        site_domain = _site_domain(final_url) or _site_domain(normalized)
        present = []
        missing = []
        try:
            resp_headers = getattr(response, "headers", None) or {}
            try:
                header_names = [str(key).lower() for key in resp_headers.keys()]
            except Exception:
                header_names = []
            for header_name in _CHECKED_HEADERS:
                if header_name in header_names:
                    present.append(header_name)
                else:
                    missing.append(header_name)
        except Exception:
            present = []
            missing = list(_CHECKED_HEADERS)
        text = _response_text(response)
        cms_name, cms_version = _detect_cms(text)
        wordpress_users_exposed = _wordpress_users_exposed(final_url)
        emails = _emails_info(text)
        email_auth = _email_auth(site_domain)
        domain_info = _domain_expiry(site_domain)
        return {
            "security_headers": {"present": present, "missing": missing},
            "cms": {"name": cms_name, "version_disclosed": cms_version},
            "wordpress_users_exposed": wordpress_users_exposed,
            "emails": emails,
            "email_auth": email_auth,
            "domain": domain_info,
            "error": None,
        }
    except BlockedAddress:
        return _default_result("blocked: private or local address")
    except Exception as exc:
        try:
            message = str(exc).strip() or exc.__class__.__name__
        except Exception:
            message = "error"
        return _default_result(message[:200])
