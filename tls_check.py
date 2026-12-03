import datetime
import os
import socket
import ssl
import tempfile

from url_guard import check_url

_MONTHS_SHORT = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}

_MONTHS_FULL = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]

_DEMO_HOSTS = {
    "example.com",
    "www.example.com",
    "example.org",
    "www.example.org",
    "example.net",
    "www.example.net",
}


def _result(host, reachable, valid, problem, detail, expires_on, days_left, error):
    return {
        "host": host,
        "reachable": reachable,
        "valid": valid,
        "problem": problem,
        "detail": detail,
        "expires_on": expires_on,
        "days_left": days_left,
        "error": error,
    }


def _parse_host(address):
    try:
        if not isinstance(address, str):
            return ""
        text = address.strip()
        if not text:
            return ""
        if "://" in text:
            text = text.split("://", 1)[1]
        for sep in ("/", "?", "#"):
            if sep in text:
                text = text.split(sep, 1)[0]
        if "@" in text:
            text = text.rsplit("@", 1)[1]
        if text.startswith("["):
            closing = text.find("]")
            if closing != -1:
                return text[1:closing].strip().lower()
            return text.strip("[]").lower()
        if ":" in text:
            text = text.split(":", 1)[0]
        return text.strip().rstrip(".").lower()
    except Exception:
        return ""


def _is_demo_host(host):
    try:
        if not isinstance(host, str):
            return False
        value = host.lower()
        if value in _DEMO_HOSTS:
            return True
        for label in value.split("."):
            if "demo" in label:
                return True
        return False
    except Exception:
        return False


def _short_error(exc):
    try:
        text = str(exc).strip()
        if not text:
            text = exc.__class__.__name__
        return text[:120]
    except Exception:
        return "error"


def _format_date(value):
    try:
        return str(value.day) + " " + _MONTHS_FULL[value.month - 1] + " " + str(value.year)
    except Exception:
        return ""


def _parse_expiry(cert):
    try:
        if not isinstance(cert, dict):
            return None
        value = cert.get("notAfter")
        if value is None:
            value = cert.get("not_after")
        if value is None:
            value = cert.get("expires")
        if isinstance(value, datetime.datetime):
            if value.tzinfo is None:
                return value.replace(tzinfo=datetime.timezone.utc)
            return value
        if isinstance(value, datetime.date):
            return datetime.datetime(value.year, value.month, value.day, tzinfo=datetime.timezone.utc)
        if not isinstance(value, str):
            return None
        text = value.strip()
        if len(text) >= 10 and len(text) > 4 and text[4] == "-" and text[7] == "-":
            try:
                return datetime.datetime(
                    int(text[0:4]),
                    int(text[5:7]),
                    int(text[8:10]),
                    tzinfo=datetime.timezone.utc,
                )
            except Exception:
                pass
        parts = text.split()
        if len(parts) < 4:
            return None
        key = parts[0][:3]
        if key:
            key = key[0].upper() + key[1:].lower()
        month = _MONTHS_SHORT.get(key)
        if month is None:
            return None
        day = int(parts[1])
        year = int(parts[3])
        hour = 0
        minute = 0
        second = 0
        if ":" in parts[2]:
            bits = parts[2].split(":")
            hour = int(bits[0])
            if len(bits) > 1:
                minute = int(bits[1])
            if len(bits) > 2:
                second = int(bits[2])
        return datetime.datetime(year, month, day, hour, minute, second, tzinfo=datetime.timezone.utc)
    except Exception:
        return None


def _expiry_info(cert):
    try:
        expiry = _parse_expiry(cert)
        if expiry is None:
            return (None, "", None)
        expires_on = "%04d-%02d-%02d" % (expiry.year, expiry.month, expiry.day)
        today = datetime.datetime.now(datetime.timezone.utc).date()
        days_left = (expiry.date() - today).days
        return (expiry, expires_on, days_left)
    except Exception:
        return (None, "", None)


def _cert_names(cert):
    names = []
    try:
        if not isinstance(cert, dict):
            return names
        san = cert.get("subjectAltName")
        if san:
            for entry in san:
                try:
                    value = entry[1]
                except Exception:
                    continue
                if isinstance(value, str) and value.strip():
                    names.append(value.strip())
            if names:
                return names
        subject = cert.get("subject")
        if subject:
            stack = [subject]
            while stack:
                item = stack.pop()
                if isinstance(item, (list, tuple)):
                    if (
                        len(item) == 2
                        and isinstance(item[0], str)
                        and item[0].lower() in ("commonname", "cn")
                        and isinstance(item[1], str)
                        and item[1].strip()
                    ):
                        names.append(item[1].strip())
                    else:
                        for part in item:
                            stack.append(part)
        return names
    except Exception:
        return names


def _is_self_signed(cert):
    try:
        if not isinstance(cert, dict):
            return False
        issuer = cert.get("issuer")
        subject = cert.get("subject")
        if issuer is None or subject is None:
            return False
        if issuer == subject and issuer not in ("", (), ((),)):
            return True
        return False
    except Exception:
        return False


def _host_matches(host, pattern):
    try:
        if not isinstance(host, str) or not isinstance(pattern, str):
            return False
        name = host.lower().rstrip(".")
        pat = pattern.lower().rstrip(".")
        if not name or not pat:
            return False
        if name == pat:
            return True
        if pat.startswith("*."):
            suffix = pat[2:]
            if not suffix:
                return False
            suffix_labels = suffix.split(".")
            if len(suffix_labels) < 2:
                return False
            for label in suffix_labels:
                if not label or "*" in label:
                    return False
            if name.endswith("." + suffix):
                prefix = name[: -(len(suffix) + 1)]
                if prefix and "." not in prefix and "*" not in prefix:
                    return True
            return False
        return False
    except Exception:
        return False


def _problem_from_error(exc):
    try:
        text = str(exc).lower()
    except Exception:
        text = ""
    try:
        if "expir" in text:
            return "expired"
        if "self-signed" in text or "self signed" in text or "selfsign" in text:
            return "self-signed"
        if (
            "hostname mismatch" in text
            or "host name mismatch" in text
            or "doesn't match" in text
            or "does not match" in text
            or "certificate is not valid for" in text
            or "not valid for" in text
            or ("hostname" in text and "match" in text)
            or "name mismatch" in text
            or "wrong name" in text
        ):
            return "wrong name"
        is_cert_error = False
        try:
            if isinstance(exc, ssl.SSLCertVerificationError):
                is_cert_error = True
        except Exception:
            pass
        try:
            if isinstance(exc, ssl.CertificateError):
                is_cert_error = True
        except Exception:
            pass
        if (
            "certificate verify failed" in text
            or "certificate verification" in text
            or "certificate verify" in text
            or "unable to get local issuer" in text
            or "not trusted" in text
            or "untrusted" in text
            or "verify failed" in text
            or "self-signed" in text
        ):
            is_cert_error = True
        if is_cert_error:
            return "not trusted"
        return None
    except Exception:
        return None


def _decode_der(der):
    filename = None
    try:
        pem = ssl.DER_cert_to_PEM_cert(der)
        handle = tempfile.NamedTemporaryFile(
            mode="w", suffix=".pem", delete=False
        )
        filename = handle.name
        try:
            if isinstance(pem, (bytes, bytearray)):
                handle.write(bytes(pem).decode("ascii"))
            else:
                handle.write(str(pem))
        finally:
            handle.close()
        decoded = None
        try:
            decoded = ssl._ssl._test_decode_cert(filename)
        except Exception:
            decoded = None
        return decoded
    except Exception:
        return None
    finally:
        if filename:
            try:
                os.remove(filename)
            except Exception:
                pass


def _fetch_certificate(host, context):
    raw = None
    wrapped = None
    try:
        raw = socket.create_connection((host, 443), timeout=10)
        wrapped = context.wrap_socket(raw, server_hostname=host)
        cert = wrapped.getpeercert()
        if cert is None or (isinstance(cert, dict) and not cert):
            try:
                der = wrapped.getpeercert(binary_form=True)
                if isinstance(der, (bytes, bytearray)) and der:
                    decoded = _decode_der(bytes(der))
                    if isinstance(decoded, dict) and decoded:
                        cert = decoded
            except Exception:
                pass
        return cert
    finally:
        try:
            if wrapped is not None:
                wrapped.close()
        except Exception:
            pass
        try:
            if raw is not None and raw is not wrapped:
                raw.close()
        except Exception:
            pass


def check_tls(url):
    host = ""
    try:
        host = _parse_host(url)
        if not host:
            return _result(
                "",
                False,
                False,
                "other",
                "the address could not be read",
                "",
                None,
                "invalid address",
            )
        try:
            result = check_url(url)
            allowed = result[0]
        except Exception as exc:
            return _result(
                host,
                False,
                False,
                "other",
                "the address could not be checked",
                "",
                None,
                _short_error(exc),
            )
        if not allowed:
            if _is_demo_host(host):
                return _result(
                    host,
                    False,
                    False,
                    "no secure address",
                    "the demo page has no secure address",
                    "",
                    None,
                    None,
                )
            return _result(
                host,
                False,
                False,
                "other",
                "the address is blocked because it is private or local",
                "",
                None,
                "blocked: private or local address",
            )
        try:
            context = ssl.create_default_context()
            cert = _fetch_certificate(host, context)
        except Exception as first_error:
            problem_from_msg = _problem_from_error(first_error)
            try:
                try:
                    context2 = ssl._create_unverified_context()
                except Exception:
                    context2 = ssl.create_default_context()
                    try:
                        context2.check_hostname = False
                    except Exception:
                        pass
                    try:
                        context2.verify_mode = ssl.CERT_NONE
                    except Exception:
                        pass
                cert2 = _fetch_certificate(host, context2)
            except Exception as second_error:
                if problem_from_msg is not None:
                    if problem_from_msg == "expired":
                        detail = "the certificate has expired"
                    elif problem_from_msg == "self-signed":
                        detail = "the certificate is self-signed"
                    elif problem_from_msg == "wrong name":
                        detail = "the certificate is for another name"
                    else:
                        detail = "the certificate is not trusted"
                    return _result(
                        host,
                        True,
                        False,
                        problem_from_msg,
                        detail,
                        "",
                        None,
                        None,
                    )
                return _result(
                    host,
                    False,
                    False,
                    "no secure address",
                    "nothing answered on port 443",
                    "",
                    None,
                    _short_error(second_error),
                )
            if not isinstance(cert2, dict) or not cert2:
                if problem_from_msg is not None:
                    if problem_from_msg == "expired":
                        detail = "the certificate has expired"
                    elif problem_from_msg == "self-signed":
                        detail = "the certificate is self-signed"
                    elif problem_from_msg == "wrong name":
                        detail = "the certificate is for another name"
                    else:
                        detail = "the certificate is not trusted"
                    return _result(
                        host,
                        True,
                        False,
                        problem_from_msg,
                        detail,
                        "",
                        None,
                        None,
                    )
                return _result(
                    host,
                    True,
                    False,
                    "other",
                    "no certificate was presented",
                    "",
                    None,
                    _short_error(first_error),
                )
            expiry, expires_on, days_left = _expiry_info(cert2)
            if problem_from_msg is not None:
                if problem_from_msg == "expired":
                    if expiry is not None:
                        detail = "the certificate expired on " + _format_date(expiry)
                    else:
                        detail = "the certificate has expired"
                    return _result(
                        host,
                        True,
                        False,
                        "expired",
                        detail,
                        expires_on,
                        days_left,
                        None,
                    )
                if problem_from_msg == "self-signed":
                    return _result(
                        host,
                        True,
                        False,
                        "self-signed",
                        "the certificate is self-signed",
                        expires_on,
                        days_left,
                        None,
                    )
                if problem_from_msg == "wrong name":
                    names = _cert_names(cert2)
                    if names:
                        detail = "the certificate is for another name: " + ", ".join(names)
                    else:
                        detail = "the certificate is for another name"
                    return _result(
                        host,
                        True,
                        False,
                        "wrong name",
                        detail,
                        expires_on,
                        days_left,
                        None,
                    )
                return _result(
                    host,
                    True,
                    False,
                    "not trusted",
                    "the certificate is not trusted",
                    expires_on,
                    days_left,
                    None,
                )
            if expiry is not None and days_left is not None and days_left < 0:
                return _result(
                    host,
                    True,
                    False,
                    "expired",
                    "the certificate expired on " + _format_date(expiry),
                    expires_on,
                    days_left,
                    None,
                )
            if _is_self_signed(cert2):
                return _result(
                    host,
                    True,
                    False,
                    "self-signed",
                    "the certificate is self-signed",
                    expires_on,
                    days_left,
                    None,
                )
            names = _cert_names(cert2)
            matched = False
            for name in names:
                if _host_matches(host, name):
                    matched = True
                    break
            if not matched:
                if names:
                    detail = "the certificate is for another name: " + ", ".join(names)
                else:
                    detail = "the certificate is for another name"
                return _result(
                    host,
                    True,
                    False,
                    "wrong name",
                    detail,
                    expires_on,
                    days_left,
                    None,
                )
            return _result(
                host,
                True,
                False,
                "not trusted",
                "the certificate is not trusted",
                expires_on,
                days_left,
                None,
            )
        expiry, expires_on, days_left = _expiry_info(cert if isinstance(cert, dict) else {})
        if expiry is not None:
            detail = "the certificate is valid until " + _format_date(expiry)
        else:
            detail = "the secure connection was accepted; the certificate dates could not be read"
        return _result(host, True, True, "", detail, expires_on, days_left, None)
    except Exception as exc:
        return _result(
            host,
            False,
            False,
            "other",
            "the secure address could not be checked",
            "",
            None,
            _short_error(exc),
        )
