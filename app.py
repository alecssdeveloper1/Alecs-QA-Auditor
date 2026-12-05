import json
import os
import re
from pathlib import Path

import flask
from flask import Flask, make_response, render_template_string, request, send_from_directory

from export_report import (
    build_export_html,
    export_filename,
    generate_docx_bytes,
    generate_pdf_bytes,
)
from pipeline import RUNS_DIR, run_audit
from url_guard import check_url

app = Flask(__name__)


def _first_sentence(text):
    try:
        value = str(text or "").strip()
    except Exception:
        return ""
    if value == "":
        return ""
    protected = re.sub(r"(\d)\.(\d)", r"\1<#DOT#>\2", value)
    part = protected.split(".", 1)[0].replace("<#DOT#>", ".").strip()
    if part == "":
        return value
    if not part.endswith("."):
        part = part + "."
    return part


def _fix_ro_pixel_shoes(text):
    try:
        value = str(text or "")
    except Exception:
        return text
    if value == "":
        return value
    value = re.sub(r"\b[Pp]antofii\b(?=\s+(?:Google|TikTok|Meta|Facebook|Snapchat))", "Pixeli", value)
    value = re.sub(r"\b[Pp]antofi\b(?=\s+(?:Google|TikTok|Meta|Facebook|Snapchat))", "Pixeli", value)
    value = re.sub(r"\b[Pp]antoful\b(?=\s+(?:Google|TikTok|Meta|Facebook|Snapchat))", "Pixelul", value)
    return value


def _ro_lookup(text, translations_ro, site_profile=None):
    try:
        source = str(text or "")
    except Exception:
        return text
    if source == "":
        return source
    out = source
    try:
        if isinstance(translations_ro, dict) and source in translations_ro:
            candidate = translations_ro.get(source)
            if isinstance(candidate, str) and candidate.strip() != "":
                out = candidate
    except Exception:
        out = source
    profile = site_profile if isinstance(site_profile, dict) else {}
    for key in ("visitor_goal", "what_it_is", "type_plain"):
        en_val = str(profile.get(key, "") or "")
        if not en_val:
            continue
        ro_val = ""
        try:
            if isinstance(translations_ro, dict):
                ro_val = str(translations_ro.get(en_val, "") or "")
        except Exception:
            ro_val = ""
        if ro_val and ro_val != en_val and en_val in out:
            out = out.replace(en_val, ro_val)
    return _fix_ro_pixel_shoes(out)


def _ro_or_blank(text, translations_ro):
    try:
        source = str(text or "")
    except Exception:
        return ""
    if source == "":
        return ""
    if not isinstance(translations_ro, dict):
        return ""
    candidate = translations_ro.get(source)
    if not isinstance(candidate, str):
        return ""
    candidate = candidate.strip()
    if candidate == "" or candidate == source:
        return ""
    return candidate


def _friendly_not_checked_reason(text, lang="en"):
    try:
        value = str(text or "").strip()
    except Exception:
        return ""
    if value == "":
        return value
    low = value.lower()
    if "httpsconnectionpool" in low or "read timed out" in low or "max retries exceeded" in low:
        if lang == "ro":
            return "Conexiunea la site a expirat (timeout). Rulează din nou auditul; pe site-uri lente unele verificări pot rămâne neverificate."
        return "The site connection timed out. Re-run the audit; on slow sites some checks may stay unverified."
    if "http 429" in low or ("429" in low and "pagespeed" in low):
        if lang == "ro":
            return "Google PageSpeed a refuzat cererea (HTTP 429 — prea multe solicitări). Încearcă din nou mai târziu."
        return "Google PageSpeed refused the request (HTTP 429 — too many requests). Try again later."
    if len(value) > 180:
        value = value[:177].rstrip() + "..."
    return value


@app.before_request
def _check_host_and_origin():
    try:
        host = request.host
    except Exception:
        host = ""
    if host not in ("127.0.0.1:5055", "localhost:5055"):
        return flask.abort(403)
    try:
        method = request.method
        has_origin = "Origin" in request.headers
        origin = request.headers.get("Origin", "")
    except Exception:
        return None
    if method == "POST" and has_origin:
        if origin not in ("http://127.0.0.1:5055", "http://localhost:5055"):
            return flask.abort(403)
    return None


CSS = """
* { box-sizing: border-box; }
html { scroll-behavior: smooth; overflow-x: hidden; }
body { font-family: Georgia, "Times New Roman", Times, serif; background: #f7f2e7; color: #171713; margin: 0; padding: 0; line-height: 1.6; font-size: 17px; overflow-x: hidden; }
.container { max-width: 1180px; margin: 0 auto; padding: 0 32px 72px; }
a { color: #171713; }
a:hover { color: #b91c1c; }
.mono, input, code, pre { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "Courier New", monospace; }
img { max-width: 100%; }
pre { max-width: 100%; }
p, li { max-width: 75ch; }
.site-header { border-top: 1px solid #171713; margin-top: 18px; padding-top: 12px; display: flex; align-items: baseline; justify-content: space-between; gap: 20px; }
.nameplate { font-family: Georgia, "Times New Roman", Times, serif; font-size: 34px; font-weight: 700; letter-spacing: -0.5px; line-height: 1; }
.inspector { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 1.5px; text-transform: uppercase; white-space: nowrap; }
.double-rule { border-top: 1px solid #171713; border-bottom: 1px solid #171713; height: 4px; margin-top: 12px; }
.hero-grid { display: grid; grid-template-columns: repeat(12, 1fr); gap: 32px; margin-top: 56px; }
.hero-main { grid-column: span 7; }
.hero-side { grid-column: span 5; padding-top: 10px; }
.hero-title { font-family: Georgia, "Times New Roman", Times, serif; font-size: 56px; font-weight: 700; line-height: 1.05; letter-spacing: -1px; margin: 0 0 20px; }
.hero-sub { font-size: 19px; line-height: 1.55; margin: 0 0 36px; max-width: 560px; }
.error { color: #b91c1c; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 14px; border-top: 1px solid #b91c1c; border-bottom: 1px solid #b91c1c; padding: 10px 0; margin: 0 0 28px; }
.audit-form { max-width: 620px; }
.input-row { display: flex; gap: 20px; align-items: flex-end; }
.input-row input[type="text"] { flex: 1; min-width: 0; height: 44px; padding: 0 4px; border: 0; border-bottom: 1px solid #171713; border-radius: 0; background: transparent; color: #171713; font-size: 16px; }
.input-row input[type="text"]::placeholder { color: #6b675c; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.input-row input[type="text"]:focus { outline: none; border-bottom: 2px solid #b91c1c; }
.btn-primary { height: 44px; padding: 0 26px; border: 1px solid #171713; border-radius: 0; background: #171713; color: #f7f2e7; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; font-weight: 700; letter-spacing: 1px; text-transform: uppercase; cursor: pointer; flex: none; }
.btn-primary:hover { background: #b91c1c; border-color: #b91c1c; color: #f7f2e7; }
.btn-primary:disabled { background: #8a8578; border-color: #8a8578; cursor: not-allowed; }
.demo-wrap { margin-top: 22px; }
.btn-secondary { display: inline-block; background: transparent; border: 0; border-radius: 0; padding: 0; color: #171713; font-family: Georgia, "Times New Roman", Times, serif; font-size: 16px; text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
.btn-secondary:hover { color: #b91c1c; }
.demo-note { color: #57534a; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; margin: 14px 0 0; }
.method-list { list-style: none; margin: 0; padding: 0; border-top: 1px solid #171713; }
.method-list li { display: flex; align-items: baseline; gap: 12px; padding: 13px 0; border-bottom: 1px solid #d8d0bf; }
.method-num { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; }
.method-title { font-size: 17px; }
.method-list li::after { content: ""; flex: 1; border-bottom: 1px dotted #8a8578; margin: 0 4px; }
.progress-panel { max-width: 620px; margin: 28px 0 0; padding-top: 8px; }
.seconds-big { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 88px; line-height: 1; font-weight: 700; }
.seconds-label { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; letter-spacing: 1.5px; text-transform: uppercase; margin: 10px 0 28px; }
.progress-step { font-family: Georgia, "Times New Roman", Times, serif; font-style: italic; font-size: 20px; color: #8a8578; padding: 8px 0; border-top: 1px solid #d8d0bf; }
.progress-step.active { color: #171713; }
.section-label { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2.5px; text-transform: uppercase; margin: 48px 0 14px; }
.section-title { font-family: Georgia, "Times New Roman", Times, serif; font-size: 30px; font-weight: 700; line-height: 1.15; margin: 0 0 18px; letter-spacing: -0.3px; }
.report-head { margin-top: 40px; }
.report-title { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 34px; line-height: 1.2; word-break: break-all; margin: 0 0 10px; font-weight: 700; }
.report-meta { display: flex; align-items: baseline; justify-content: space-between; gap: 20px; flex-wrap: wrap; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; }
.new-audit { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; letter-spacing: 1.5px; text-transform: uppercase; text-decoration: underline; text-underline-offset: 3px; }
.lang-switch { display: flex; gap: 28px; margin: 26px 0 0; }
.lang-switch button { background: transparent; border: 0; border-radius: 0; padding: 0 0 4px; color: #6b675c; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; letter-spacing: 2px; text-transform: uppercase; cursor: pointer; }
.lang-switch button:hover { color: #b91c1c; }
.lang-switch button.active { color: #171713; border-bottom: 2px solid #b91c1c; }
.export-bar { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin: 18px 0 0; padding: 14px 0; border-top: 1px solid #d9d4c8; border-bottom: 1px solid #d9d4c8; }
.export-bar a, a.export-btn { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; letter-spacing: 1.5px; text-transform: uppercase; text-decoration: none; color: #171713; border: 1.5px solid #171713; padding: 10px 14px; min-height: 44px; display: inline-flex; align-items: center; box-sizing: border-box; }
.export-bar a:hover, a.export-btn:hover { color: #fff; background: #b91c1c; border-color: #b91c1c; }
.export-bar .export-note { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; color: #6b675c; letter-spacing: 0.5px; width: 100%; }
.report-actions { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }
body.export-mode .export-hide { display: none !important; }
.source-switch { display: flex; gap: 28px; margin: 18px 0 8px; flex-wrap: wrap; }
.source-switch button { background: transparent; border: 0; border-radius: 0; padding: 0 0 4px; color: #6b675c; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; letter-spacing: 2px; text-transform: uppercase; cursor: pointer; white-space: nowrap; min-height: 40px; display: inline-flex; align-items: center; }
.source-switch button span { white-space: nowrap; }
.source-switch button:hover { color: #b91c1c; }
.source-switch button.active { color: #171713; border-bottom: 2px solid #b91c1c; }
@media (max-width: 899px) {
.source-switch { flex-direction: column; align-items: stretch; gap: 0; flex-wrap: nowrap; }
.source-switch button { width: 100%; min-height: 44px; display: flex; align-items: center; white-space: nowrap; }
}
@media (max-width: 699px) {
.source-switch button { font-size: 11px; letter-spacing: 1px; }
}
.sources-line { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; margin: 16px 0 0; color: #171713; }
.found-by { display: inline-flex; align-items: center; gap: 6px; margin-left: 6px; }
.found-by-ember { color: #b91c1c; }
.found-by-code { color: #171713; }
.found-dot { width: 8px; height: 8px; border-radius: 50%; background: #b91c1c; display: inline-block; flex: none; }
.found-square { width: 8px; height: 8px; background: #171713; display: inline-block; flex: none; }
.found-how { color: #57534a; text-transform: none; letter-spacing: 0; }
.stats-grid { display: grid; grid-template-columns: repeat(4, 1fr); border-top: 1px solid #171713; border-bottom: 1px solid #171713; margin-top: 28px; }
.stat-tile { padding: 22px 20px 18px; border-left: 1px solid #171713; }
.stat-tile:first-child { border-left: 0; padding-left: 0; }
.stat-num { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 44px; line-height: 1; word-break: break-all; }
.stat-num-model { font-size: 20px; padding-top: 8px; }
.stat-label { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 10px; letter-spacing: 2px; text-transform: uppercase; margin-top: 10px; color: #57534a; }
.step-labels { display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; padding: 10px 0; border-bottom: 1px solid #d8d0bf; }
.verdict-band { border-top: 3px solid #171713; border-bottom: 3px solid #171713; padding: 34px 0 30px; margin-top: 6px; }
.verdict-text { font-family: Georgia, "Times New Roman", Times, serif; font-size: 32px; font-weight: 700; line-height: 1.2; letter-spacing: -0.5px; margin: 0; }
.verify-banner { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; margin-top: 14px; }
.verify-line { color: #171713; }
.verify-green { color: #166534; }
.verify-amber { color: #b91c1c; }
.verify-details { margin: 8px 0 0; }
.verify-details ul { margin: 8px 0 0; padding-left: 20px; }
.rec-layout { display: flex; gap: 56px; align-items: flex-start; }
.rec-badge { display: inline-block; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 28px; font-weight: 700; letter-spacing: 3px; text-transform: uppercase; padding: 10px 20px; border: 3px solid #b91c1c; color: #b91c1c; transform: rotate(-3deg); flex: none; }
.rec-badge.rec-keep { border-color: #166534; color: #166534; }
.estimate-ledger { flex: 1; border-top: 1px solid #171713; }
.estimate-row { display: flex; justify-content: space-between; gap: 24px; align-items: baseline; padding: 12px 0; border-bottom: 1px solid #d8d0bf; }
.estimate-label { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2px; text-transform: uppercase; }
.estimate-value { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 22px; }
.rec-explain { font-size: 18px; max-width: 72ch; margin: 22px 0 0; }
.finding-item { display: flex; flex-wrap: wrap; gap: 16px; border-top: 1px solid #171713; padding: 26px 0; container-type: inline-size; box-sizing: border-box; max-width: 100%; }
.finding-item > div:not(.finding-num):not(.evidence-box) { flex: 1 0 60%; min-width: 420px; max-width: 100%; box-sizing: border-box; }
.evidence-box { flex: 0 1 340px; width: 340px; max-width: 340px; min-width: 0; align-self: flex-start; border: 1px solid #171713; padding: 0; box-sizing: border-box; background: #f7f2e7; }
.evidence-label { display: block; width: 100%; max-width: 100%; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2px; text-transform: uppercase; margin-bottom: 8px; padding: 10px 10px 0; box-sizing: border-box; }
.evidence-img { width: auto; height: auto; max-width: 100%; max-height: 100%; display: block; object-fit: contain; object-position: top center; border: 0; cursor: zoom-in; background: #efe8d8; box-sizing: border-box; }
.img-frame { border: 1px solid #171713; background: #efe8d8; display: flex; align-items: flex-start; justify-content: center; overflow: hidden; box-sizing: border-box; margin: 0 auto; }
.img-frame img { width: auto; height: auto; max-width: 100%; max-height: 100%; object-fit: contain; object-position: top center; display: block; }
.evidence-frame { width: 340px; height: 260px; max-width: 100%; }
.proof-slip { background: #efe8d8; }
.proof-lines { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; line-height: 1.5; padding: 0 10px 10px; }
.proof-line { display: block; overflow-wrap: break-word; }
.proof-label { display: block; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2px; text-transform: uppercase; margin: 0 0 8px; }
.proof-detail { margin-top: 16px; }
.evidence-caption { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; line-height: 1.4; margin: 8px 0 0; padding: 0 10px 10px; overflow-wrap: break-word; word-break: normal; width: 100%; max-width: 100%; box-sizing: border-box; display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden; text-overflow: ellipsis; max-height: 67px; cursor: zoom-in; }
.finding-num { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 34px; line-height: 1; flex: 0 0 48px; min-width: 0; box-sizing: border-box; }
.sev-line { display: block; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2px; text-transform: uppercase; margin-bottom: 10px; }
.sev-line-main { display: inline-flex; align-items: center; gap: 9px; white-space: nowrap; }
.sev-line-found { display: flex; align-items: center; gap: 6px; white-space: nowrap; margin-top: 2px; flex-wrap: nowrap; }
.sev-line-found .found-by { margin-left: 0; white-space: nowrap; }
.sev-line-found .found-how { white-space: nowrap; }
.sev-word { white-space: nowrap; }
.sev-square { width: 10px; height: 10px; display: inline-block; flex: none; }
.sev-critical .sev-square { background: #b91c1c; }
.sev-important .sev-square { background: #171713; }
.sev-minor .sev-square { border: 1px solid #171713; background: transparent; }
.finding-category { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2px; text-transform: uppercase; color: #57534a; white-space: nowrap; }
.finding-title { font-family: Georgia, "Times New Roman", Times, serif; font-size: 25px; font-weight: 700; line-height: 1.25; margin: 0 0 10px; word-break: normal; overflow-wrap: normal; hyphens: none; width: 100%; min-width: 100%; box-sizing: border-box; }
.finding-item h3 { word-break: normal; overflow-wrap: normal; hyphens: none; }
.finding-plain { font-size: 17px; margin: 0 0 18px; max-width: 72ch; }
.fix-panel { border-left: 1px solid #171713; padding-left: 18px; margin: 0 0 16px; max-width: 720px; }
.fix-panel strong { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2px; text-transform: uppercase; font-weight: 700; }
.finding-foot { text-align: right; }
.cost-chip { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; }
details { margin: 16px 0 0; }
.details-anim { overflow: hidden; transition: height 200ms ease, opacity 200ms ease; }
summary { cursor: pointer; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2px; text-transform: uppercase; text-decoration: underline; text-underline-offset: 4px; list-style: none; display: inline-block; }
summary:hover { color: #b91c1c; }
summary::before { content: "+"; margin-right: 8px; font-weight: 700; text-decoration: none; display: inline-block; }
details[open] > summary::before { content: "-"; margin-right: 8px; font-weight: 700; text-decoration: none; }
summary::-webkit-details-marker { display: none; }
.mono-fact { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; background: #efe8d8; border: 1px solid #d8d0bf; padding: 12px; overflow-wrap: break-word; }
.fix-code-wrap { margin: 18px 0 8px; }
.fix-code-label { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 1.5px; text-transform: uppercase; }
.review-note { color: #57534a; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 1px; margin-left: 10px; }
.fix-lang-tag { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; margin-left: 10px; color: #57534a; }
.fix-where { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; margin: 8px 0 10px; }
.fix-code-block { background: #efe8d8; color: #171713; padding: 16px; border: 1px solid #171713; border-radius: 0; overflow: hidden; white-space: pre-wrap; overflow-wrap: anywhere; word-break: break-word; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; line-height: 1.5; margin: 0; max-width: 100%; }
.fix-code-block-wrap { max-width: 100%; }
.copy-btn { margin-top: 10px; background: transparent; border: 0; border-radius: 0; padding: 0; color: #171713; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2px; text-transform: uppercase; text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
.copy-btn:hover { color: #b91c1c; }
.first-fix { border-top: 3px solid #b91c1c; padding-top: 18px; }
.first-fix h3 { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2.5px; text-transform: uppercase; color: #b91c1c; margin: 0 0 12px; }
.first-fix p { font-size: 20px; margin: 0; max-width: 72ch; }
.fine-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0 32px; }
.fine-chip { display: block; padding: 11px 0; border-top: 1px solid #d8d0bf; font-size: 16px; }
.fine-check { color: #166534; font-weight: 700; margin-right: 9px; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.row-title { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2.5px; text-transform: uppercase; margin: 32px 0 14px; }
.shot-grid-phones { display: grid; grid-template-columns: repeat(3, 1fr); gap: 28px; }
.shot-grid-desktops { display: grid; grid-template-columns: repeat(3, 1fr); gap: 28px; }
.shot { border-top: 1px solid #171713; padding-top: 14px; }
.shot-img { width: auto; height: auto; max-width: 100%; max-height: 100%; display: block; object-fit: contain; object-position: top center; border: 0; border-radius: 0; cursor: zoom-in; background: #efe8d8; }
.exhibit-frame-phone { width: 220px; height: 380px; max-width: 100%; }
.exhibit-frame-desktop { width: 620px; height: 380px; max-width: 100%; }
.other-exhibit-frame { width: 100%; height: 240px; }
.shot-phone { width: 220px; max-width: 100%; }
.shot-desktop { width: 620px; max-width: 100%; }
.shot-caption { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; letter-spacing: 1px; text-transform: uppercase; margin-top: 12px; }
.shot-meta { display: flex; align-items: baseline; gap: 14px; flex-wrap: wrap; margin-top: 6px; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.shot-score { font-size: 15px; font-weight: 700; }
.votes-line { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; margin: 6px 0 0; }
.broken-badge { color: #b91c1c; font-size: 11px; font-weight: 700; letter-spacing: 2px; text-transform: uppercase; }
.first-impression { font-family: Georgia, "Times New Roman", Times, serif; font-style: italic; font-size: 16px; margin: 10px 0 4px; max-width: 72ch; }
.issue-list { list-style: none; margin: 10px 0 0; padding: 0; }
.issue-item { display: flex; gap: 10px; padding: 9px 0; border-top: 1px solid #d8d0bf; font-size: 15px; }
.sev-dot { width: 8px; height: 8px; flex: none; margin-top: 7px; }
.dot-critical { background: #b91c1c; }
.dot-important { background: #171713; }
.dot-minor { border: 1px solid #171713; }
.issue-sev { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 1.5px; text-transform: uppercase; }
.issue-where { display: block; color: #57534a; font-size: 13px; }
.not-checked-list { display: block; }
.not-checked-group { padding: 10px 0; border-top: 1px solid #d8d0bf; }
.not-checked-reason { font-weight: 700; margin: 0 0 6px; max-width: 72ch; }
.not-checked-label { display: block; padding: 2px 0; max-width: 72ch; }
.muted-chip { display: block; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; padding: 10px 0; border-top: 1px solid #d8d0bf; }
.raw-panel pre { background: #efe8d8; color: #171713; padding: 18px; border: 1px solid #171713; border-radius: 0; overflow: hidden; white-space: pre-wrap; overflow-wrap: anywhere; word-break: break-word; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; line-height: 1.5; max-width: 100%; }
.raw-panel a { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; }
.run-details { border-top: 1px solid #171713; margin-top: 48px; padding-top: 14px; }
.run-details > summary { font-size: 13px; }
.bot-wall { border-top: 4px solid #b91c1c; margin-top: 24px; padding-top: 14px; }
.bot-wall-label { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2.5px; text-transform: uppercase; color: #b91c1c; font-weight: 700; margin: 0 0 8px; }
.bot-wall-text { font-size: 17px; margin: 0 0 6px; max-width: 72ch; }
.bot-wall-reason { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; margin: 0; overflow-wrap: break-word; }
.checklist-summary { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; margin: 0 0 12px; }
.checklist-group-head { display: flex; justify-content: space-between; align-items: baseline; gap: 16px; flex-wrap: wrap; margin: 26px 0 0; }
.checklist-group-name { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2.5px; text-transform: uppercase; }
.checklist-group-count { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; }
.checklist-table { border-top: 1px solid #171713; }
.checklist-row { display: grid; grid-template-columns: 180px 1fr auto; gap: 24px; align-items: baseline; padding: 12px 0; border-bottom: 1px solid #d8d0bf; }
.checklist-status { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 1.5px; text-transform: uppercase; }
.checklist-pass { color: #166534; }
.checklist-fail { color: #b91c1c; }
.checklist-not-checked { color: #57534a; }
.checklist-label { font-family: Georgia, "Times New Roman", Times, serif; font-size: 17px; }
.checklist-measured { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; text-align: right; }
.exhibits-grid { display: flex; flex-wrap: wrap; gap: 28px; }
.exhibits-grid .shot { flex: 0 1 auto; max-width: 100%; }
.other-exhibits { margin-top: 28px; }
.other-exhibits-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 28px; margin-top: 18px; }
.more-pages-meta { font-size: 13px; margin: 0 0 18px; }
.more-page-row { display: grid; grid-template-columns: 260px 1fr; gap: 24px; border-top: 1px solid #171713; padding: 24px 0; align-items: start; }
.more-page-img { width: auto; height: auto; max-width: 100%; max-height: 100%; display: block; object-fit: contain; object-position: top center; border: 0; cursor: zoom-in; background: #efe8d8; }
.more-page-frame { width: 220px; height: 380px; max-width: 100%; }
.muted-frame { opacity: 0.55; filter: grayscale(100%); background: #ddd6c4; }
.muted { opacity: 0.55; filter: grayscale(100%); background: #ddd6c4; }
.muted-frame img { opacity: 0.55; filter: grayscale(100%); }
.not-judged-note { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 2px; text-transform: uppercase; color: #57534a; }
.more-page-url { font-size: 14px; overflow-wrap: break-word; margin: 0 0 8px; }
.more-page-why { margin: 0 0 8px; max-width: 72ch; }
.more-page-meta { display: flex; align-items: baseline; gap: 14px; flex-wrap: wrap; margin-top: 6px; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; }
.more-page-score { font-size: 15px; font-weight: 700; }
.catalog-batches { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; margin: 14px 0 0; }
.catalog-flag-row { border-top: 1px solid #171713; padding: 16px 0; }
.catalog-kind { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; letter-spacing: 1.5px; text-transform: uppercase; white-space: nowrap; }
.catalog-title { font-family: Georgia, "Times New Roman", Times, serif; font-size: 17px; }
.catalog-price { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 14px; }
.catalog-can-buy { color: #b91c1c; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 11px; font-weight: 700; letter-spacing: 1.5px; text-transform: uppercase; }
.catalog-reason { font-family: Georgia, "Times New Roman", Times, serif; font-style: italic; font-size: 14px; max-width: 72ch; }
.catalog-withheld { color: #57534a; font-family: Georgia, "Times New Roman", Times, serif; font-style: italic; font-size: 15px; }
footer { margin-top: 52px; padding: 16px 0; border-top: 1px solid #171713; border-bottom: 1px solid #171713; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; }
footer p { margin: 0; max-width: 75ch; }
#lightbox { position: fixed; inset: 0; z-index: 100; display: none; overflow: hidden; background: #f7f2e7; padding: 14px 20px; box-sizing: border-box; }
#lightbox.open { display: flex; }
.lightbox-inner { max-width: none; width: 100%; height: 100%; margin: 0 auto; text-align: center; display: flex; flex-direction: column; align-items: center; justify-content: center; box-sizing: border-box; min-height: 0; }
.lightbox-img { width: auto; max-width: 92vw; height: auto; max-height: 86vh; display: block; margin: 0 auto; object-fit: contain; object-position: center center; border: 1px solid #171713; border-radius: 0; background: #efe8d8; box-sizing: border-box; flex: none; min-height: 0; min-width: 0; }
.lightbox-error { text-align: center; font-size: 17px; margin: 24px auto; max-width: 72ch; flex: none; }
.lightbox-hint { flex: none; text-align: center; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; letter-spacing: 1.5px; text-transform: uppercase; margin: 12px 0 0; }
.minor-toggle { border-top: 1px solid #171713; padding-top: 14px; margin-top: 8px; }
.shopper-section { max-width: 100%; box-sizing: border-box; }
.shopper-layout { display: flex; gap: 32px; align-items: flex-start; flex-wrap: wrap; }
.shopper-badge { display: inline-block; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 28px; font-weight: 700; letter-spacing: 3px; text-transform: uppercase; padding: 10px 20px; border: 3px solid #b91c1c; color: #b91c1c; transform: rotate(-3deg); flex: none; }
.shopper-badge.reached { border-color: #166534; color: #166534; }
.shopper-badge.stuck { border-color: #b91c1c; color: #b91c1c; }
.shopper-badge.unconfirmed { border-color: #171713; color: #171713; }
.shopper-main { flex: 1; min-width: 0; }
.shopper-sentence { font-size: 18px; margin: 0; max-width: 72ch; }
.shopper-evidence { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; background: #efe8d8; border: 1px solid #d8d0bf; padding: 8px 10px; overflow-wrap: break-word; }
.shopper-proof { display: block; margin-top: 8px; overflow-wrap: break-word; word-break: break-word; white-space: normal; }
.shopper-swipe-hint { display: none; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; margin: 16px 0 0; }
.shopper-note { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; color: #57534a; margin: 10px 0 0; }
.shopper-steps { display: flex; gap: 20px; overflow-x: auto; overflow-y: hidden; width: fit-content; max-width: 100%; padding: 14px; border: 1px solid #171713; margin-top: 18px; margin-left: 0; margin-right: auto; box-sizing: border-box; }
.shopper-step { flex: 0 0 150px; width: 150px; min-width: 0; }
.shopper-step-img { width: auto; height: auto; max-width: 100%; max-height: 100%; display: block; object-fit: contain; object-position: top center; border: 0; cursor: zoom-in; background: #efe8d8; box-sizing: border-box; }
.shopper-frame { width: 150px; height: 270px; max-width: 100%; }
.shopper-step-empty { height: 270px; }
.shopper-step-caption { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; margin: 8px 0 0; overflow-wrap: break-word; }
.grade-block { display: flex; gap: 48px; align-items: flex-start; border-top: 3px solid #171713; border-bottom: 3px solid #171713; padding: 34px 0 30px; margin-top: 6px; }
.grade-main { flex: 1; min-width: 0; }
.grade-stamp { display: inline-block; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 56px; font-weight: 700; letter-spacing: 2px; text-transform: uppercase; padding: 10px 22px; border: 4px solid #171713; color: #171713; transform: rotate(-3deg); line-height: 1; margin-bottom: 26px; }
.grade-stamp.tone-bad { border-color: #b91c1c; color: #b91c1c; }
.grade-stamp.tone-warn { border-color: #171713; color: #171713; }
.grade-stamp.tone-good { border-color: #166534; color: #166534; }
.grade-headline { font-family: Georgia, "Times New Roman", Times, serif; font-size: 34px; font-weight: 700; line-height: 1.2; letter-spacing: -0.5px; margin: 0 0 28px; max-width: 72ch; }
.grade-figures { display: flex; gap: 36px; flex-wrap: wrap; border-top: 1px solid #171713; padding-top: 20px; }
.grade-figure { min-width: 100px; }
.grade-figure-num { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 44px; line-height: 1; white-space: nowrap; }
.grade-figure-num.grade-critical-num { color: #b91c1c; }
.grade-figure-label { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 10px; letter-spacing: 2px; text-transform: uppercase; margin-top: 10px; color: #57534a; }
.grade-phone { flex: none; width: 260px; }
.grade-phone-frame { width: 220px; height: 380px; max-width: 100%; }
.grade-phone .shot-score { text-align: center; display: block; margin-top: 12px; }
.chosen-line { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; margin: 0 0 20px; }
.take-row { display: flex; gap: 28px; align-items: flex-start; border-top: 1px solid #171713; padding: 28px 0; }
.take-num { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 44px; line-height: 1; flex: 0 0 64px; }
.take-main { flex: 1; min-width: 0; }
.take-title { font-family: Georgia, "Times New Roman", Times, serif; font-size: 28px; font-weight: 700; line-height: 1.2; margin: 0 0 12px; max-width: 72ch; }
.take-why { font-family: Georgia, "Times New Roman", Times, serif; font-size: 19px; margin: 0 0 16px; max-width: 72ch; }
.take-frame { width: 420px; height: 320px; max-width: 100%; flex: none; }
.take-proof-frame { width: 420px; height: auto; max-width: 100%; flex: none; }
.take-frame img { cursor: zoom-in; }
.full-detail-link { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; letter-spacing: 1.5px; text-transform: uppercase; text-decoration: underline; text-underline-offset: 3px; }
.finding-compact { border-top: 1px solid #171713; margin: 0; }
.compact-row { display: flex; align-items: baseline; gap: 18px; width: 100%; padding: 18px 0; text-decoration: none; text-transform: none; font-family: Georgia, "Times New Roman", Times, serif; font-size: 17px; letter-spacing: 0; }
.compact-num { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 20px; flex: none; }
.compact-title { font-weight: 700; flex: 0 1 auto; }
.compact-plain { color: #57534a; flex: 1; min-width: 0; max-width: 72ch; }
.compact-cost { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; white-space: nowrap; margin-left: auto; }
.tested-details { border-top: 1px solid #171713; padding-top: 14px; }
.tested-summary { display: block; text-decoration: none; text-transform: none; font-family: Georgia, "Times New Roman", Times, serif; font-size: 17px; letter-spacing: 0; }
.tested-summary-title { display: block; font-weight: 700; font-size: 20px; }
.tested-summary-text { display: block; color: #57534a; font-size: 15px; max-width: 72ch; }
.checklist-cat { border-top: 1px solid #171713; margin: 0; }
.checklist-cat-row { display: flex; align-items: center; gap: 20px; width: 100%; padding: 16px 0; text-decoration: none; text-transform: none; font-family: Georgia, "Times New Roman", Times, serif; font-size: 18px; letter-spacing: 0; }
.checklist-cat-name { font-weight: 700; min-width: 180px; }
.checklist-strip { display: flex; gap: 6px; flex-wrap: wrap; flex: 1; }
.sq { width: 14px; height: 14px; display: inline-block; flex: none; border: 1px solid #171713; }
.sq-pass { background: #171713; }
.sq-fail { background: #b91c1c; border-color: #b91c1c; }
.sq-notchecked { background: transparent; }
.checklist-cat-count { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; white-space: nowrap; }
.checklist-key { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; display: flex; gap: 18px; flex-wrap: wrap; margin: 0 0 18px; }
.checklist-key span { display: inline-flex; align-items: center; gap: 8px; }
.req-row { padding: 12px 0; border-bottom: 1px solid #d8d0bf; }
.req-main { display: flex; gap: 12px; align-items: baseline; }
.req-mark { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 14px; flex: none; }
.req-mark-pass { color: #166534; }
.req-mark-fail { color: #b91c1c; }
.req-mark-notchecked { color: #57534a; }
.req-label { font-family: Georgia, "Times New Roman", Times, serif; font-size: 17px; max-width: 72ch; }
.req-measured { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; color: #57534a; margin: 4px 0 0 30px; overflow-wrap: break-word; }
.whatworks-list { list-style: none; margin: 0; padding: 0; }
.whatworks-item { padding: 11px 0; border-top: 1px solid #d8d0bf; font-size: 17px; max-width: 72ch; }
.show-all-btn { margin-top: 14px; background: transparent; border: 0; padding: 6px 0; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; letter-spacing: 2px; text-transform: uppercase; text-decoration: underline; cursor: pointer; }
.show-all-btn:hover { color: #b91c1c; }
.inspected-line { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; margin: 0 0 28px; max-width: 72ch; }
.inspected-what { font-family: Georgia, "Times New Roman", Times, serif; font-style: italic; font-size: 14px; }
.explored-line { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 13px; margin: 0 0 18px; }
.learned-block { margin: 0 0 18px; }
.ledger-list { margin: 0 0 0 20px; padding: 0; }
.ledger-list li { margin: 6px 0; max-width: 72ch; }
.withdrawn-block { border-left: 2px solid #166534; padding-left: 16px; margin: 0 0 18px; }
.withdrawn-line { margin: 8px 0; font-size: 16px; }
.withdrawn-remark { font-family: Georgia, "Times New Roman", Times, serif; text-decoration: line-through; }
@media (max-width: 1000px) {
.grade-block { flex-direction: column; gap: 28px; }
.grade-phone { display: none; }
.take-row { flex-direction: column; }
.take-frame { width: 100%; }
.take-proof-frame { width: 100%; }
}
@media (max-width: 800px) {
.container { padding: 0 20px 56px; }
.site-header { flex-direction: column; align-items: flex-start; gap: 8px; }
.hero-grid, .stats-grid, .fine-grid, .shot-grid-phones, .shot-grid-desktops, .exhibits-grid, .other-exhibits-grid, .more-page-row { grid-template-columns: 1fr; }
.hero-main, .hero-side { grid-column: span 12; }
.hero-title { font-size: 38px; }
.verdict-text { font-size: 28px; }
.report-title { font-size: 24px; }
.input-row { flex-direction: column; align-items: stretch; }
.btn-primary { width: 100%; }
.stat-tile { border-left: 0; border-top: 1px solid #171713; padding-left: 0; }
.stat-tile:first-child { border-top: 0; }
.rec-layout { flex-direction: column; gap: 28px; }
.finding-item { grid-template-columns: 1fr; gap: 10px; }
.finding-item.has-evidence { grid-template-columns: 1fr; }
.rec-badge { transform: rotate(-2deg); }
.checklist-row { grid-template-columns: 1fr; gap: 4px; }
.checklist-measured { text-align: left; }
.grade-stamp { font-size: 38px; }
.grade-headline { font-size: 26px; }
.compact-row { flex-wrap: wrap; }
}
@media (max-width: 699px) {
.container { padding: 0 18px 56px; max-width: 100%; }
body { font-size: 16px; }
.hero-title { font-size: 28px; }
.verdict-text { font-size: 22px; }
.section-title { font-size: 22px; }
.finding-title { font-size: 20px; }
.report-title { font-size: 20px; word-break: break-word; overflow-wrap: anywhere; }
.nameplate { font-size: 26px; }
.rec-explain { font-size: 16px; }
.finding-plain { font-size: 16px; }
.first-fix p { font-size: 16px; }
.bot-wall-text { font-size: 16px; }
.hero-sub { font-size: 16px; }
.stats-grid { grid-template-columns: 1fr; }
.stat-tile { border-left: 0; border-top: 1px solid #171713; padding-left: 0; }
.stat-tile:first-child { border-top: 0; }
.estimate-row { flex-direction: column; align-items: flex-start; gap: 4px; }
.step-labels { flex-direction: column; gap: 4px; }
.shot-grid-phones { grid-template-columns: 1fr; }
.shot-grid-desktops { grid-template-columns: 1fr; }
.fine-grid { grid-template-columns: 1fr; }
.finding-item { grid-template-columns: auto 1fr; gap: 10px 12px; }
.finding-item.has-evidence { grid-template-columns: auto 1fr; }
.finding-item.has-evidence .evidence-box { grid-column: 1 / -1; width: 100%; max-width: 100%; }
.finding-num { font-size: 20px; }
.finding-foot { text-align: left; margin-top: 8px; }
.evidence-box { width: 100%; max-width: 100%; }
.evidence-frame, .exhibit-frame-phone, .exhibit-frame-desktop, .other-exhibit-frame, .shopper-frame, .more-page-frame, .take-frame, .take-proof-frame { width: 100%; max-width: 100%; }
.exhibits-grid .shot, .shot-phone, .shot-desktop { width: 100%; max-width: 100%; flex: 1 1 100%; }
.shopper-step { flex: 0 0 100%; width: 100%; }
.evidence-img { width: auto; max-width: 100%; height: auto; max-height: 100%; }
.checklist-row { grid-template-columns: auto 1fr; grid-template-areas: "status label" "measured measured"; gap: 4px 12px; }
.checklist-status { grid-area: status; }
.checklist-label { grid-area: label; }
.checklist-measured { grid-area: measured; text-align: left; }
.checklist-cat-row { flex-wrap: wrap; }
.checklist-cat-name { min-width: 0; width: 100%; }
summary { min-height: 44px; display: flex; align-items: center; padding: 10px 0; box-sizing: border-box; }
.copy-btn { min-height: 44px; padding: 12px 0; }
.lang-switch button { min-height: 44px; padding: 12px 0; }
.source-switch button { min-height: 44px; padding: 12px 0; }
.btn-primary { min-height: 44px; }
.btn-secondary { min-height: 44px; display: inline-flex; align-items: center; }
.new-audit { min-height: 44px; display: inline-flex; align-items: center; }
button { min-height: 44px; }
.report-meta a { min-height: 44px; display: inline-flex; align-items: center; }
.raw-panel a { min-height: 44px; display: inline-flex; align-items: center; }
.fix-code-block { white-space: pre-wrap; overflow-wrap: anywhere; word-break: break-word; overflow: hidden; }
.raw-panel pre { white-space: pre-wrap; overflow-wrap: anywhere; word-break: break-word; overflow: hidden; }
.input-row input[type="text"] { height: 48px; min-height: 48px; font-size: 16px; }
a { min-height: 40px; display: inline-flex; align-items: center; }
.full-detail-link { min-height: 40px; display: inline-flex; align-items: center; }
.show-all-btn { min-height: 40px; }
.stat-label { font-size: 11px; }
.grade-figure-label { font-size: 11px; }
.proof-lines, .evidence-caption, .shopper-note, .shopper-step-caption, .votes-line, .demo-note, .sources-line, .verify-banner, .lightbox-hint, footer, .chosen-line, .catalog-batches, .checklist-summary, .checklist-key, .req-measured, .step-labels, .report-meta, .inspected-line, .explored-line, .mono-fact, .shopper-evidence, .catalog-reason, .catalog-withheld, .first-impression, .issue-where, .more-page-url, .more-page-why, .withdrawn-line, .shot-caption, .checklist-cat-count, .cost-chip, .fix-where, .catalog-title, .catalog-price { font-size: 13px; }
.grade-figure-num, .checklist-cat-count, .stat-num { white-space: nowrap; }
.grade-figure { white-space: nowrap; }
.take-row { width: 100%; max-width: 100%; box-sizing: border-box; flex-direction: column; align-items: stretch; overflow-wrap: anywhere; word-break: break-word; }
.take-main { width: 100%; max-width: 100%; min-width: 0; flex: 1 1 auto; box-sizing: border-box; overflow-wrap: anywhere; word-break: break-word; }
.take-evidence { width: 100%; max-width: 100%; min-width: 0; box-sizing: border-box; }
.take-num { flex: 0 0 auto; width: auto; max-width: 100%; }
.take-frame, .take-proof-frame, .take-evidence .img-frame, .take-evidence .evidence-box { width: 100%; max-width: 100%; flex: none; box-sizing: border-box; }
.grade-block, .rec-layout, .estimate-ledger, .estimate-row, .finding-item, .finding-compact, .compact-row, .checklist-cat, .checklist-cat-row, .checklist-table, .checklist-row, .req-row, .req-main, .more-page-row, .shopper-section, .shopper-layout, .shopper-main, .shopper-steps, .stats-grid, .stat-tile, .exhibits-grid, .other-exhibits, .other-exhibits-grid, .shot, .catalog-flag-row, .issue-item, .issue-list, .fix-panel, .fix-code-wrap, .fix-code-block-wrap, .evidence-box, .proof-slip, .grade-main, .grade-figures, .grade-phone, .hero-grid, .hero-main, .hero-side, .fine-grid, .whatworks-list, .whatworks-item, .withdrawn-block, .learned-block, .ledger-list, .tested-details, .run-details, .bot-wall, .raw-panel, .showall-wrap, .minor-toggle, .source-switch, .lang-switch, .report-head, .report-meta, .grade-section, .matters-section, .wrong-section, .cost-section, .priority-section, .tested-section, .checklist-section, .what-works, .first-fix { width: 100%; max-width: 100%; min-width: 0; box-sizing: border-box; }
.section-label, .section-title, .row-title, .take-title, .take-why, .finding-title, .finding-plain, .grade-headline, .rec-explain, .shopper-sentence, .catalog-reason, .catalog-title, .more-page-why, .first-impression, .whatworks-item, .req-label, .checklist-label, .compact-title, .compact-plain, .inspected-line, .withdrawn-line, .chosen-line { max-width: 100%; min-width: 0; overflow-wrap: anywhere; word-break: break-word; }
p, li, h1, h2, h3, span, a, code, pre, summary, div { overflow-wrap: anywhere; word-break: break-word; }
.sev-line-main, .sev-word, .finding-category, .grade-figure-num, .grade-figure, .compact-cost, .catalog-kind, .compact-num, .stat-num, .checklist-cat-count, .grade-stamp, .rec-badge, .shopper-badge { white-space: normal; overflow-wrap: anywhere; word-break: break-word; max-width: 100%; }
.finding-item > div:not(.finding-num):not(.evidence-box) { flex: 1 1 100%; width: 100%; min-width: 0; max-width: 100%; box-sizing: border-box; overflow-wrap: anywhere; word-break: break-word; }
.estimate-label, .estimate-value, .stat-num, .grade-figure-num, .sources-line, .report-title, .more-page-url, .demo-note, .catalog-price { overflow-wrap: anywhere; word-break: break-word; white-space: normal; max-width: 100%; }
img, .img-frame, .evidence-img, .shot-img, .more-page-img, .shopper-step-img { max-width: 100%; box-sizing: border-box; }
.sev-line-found { flex-wrap: wrap; white-space: normal; width: 100%; max-width: 100%; min-width: 0; box-sizing: border-box; row-gap: 2px; }
.sev-line-found .found-by { white-space: normal; overflow-wrap: anywhere; word-break: break-word; max-width: 100%; min-width: 0; box-sizing: border-box; }
.sev-line-found .found-how { white-space: normal; overflow-wrap: anywhere; word-break: break-word; max-width: 100%; min-width: 0; flex: 1 1 100%; box-sizing: border-box; }
}
@media (max-width: 699px) {
.container ul, .container ol { width: auto; max-width: 100%; min-width: 0; box-sizing: border-box; overflow-wrap: anywhere; word-break: break-word; }
.container ul li, .container ol li { width: auto; max-width: 100%; min-width: 0; box-sizing: border-box; overflow-wrap: anywhere; word-break: break-word; white-space: normal; }
.container ol li::marker, .container ul li::marker { overflow-wrap: anywhere; word-break: break-word; }
.container ol.ledger-list, .container .ledger-list { width: auto; max-width: calc(100% - 20px); margin-left: 20px; margin-right: 0; padding-left: 0; padding-right: 0; list-style-position: outside; overflow-wrap: anywhere; word-break: break-word; }
.container ol li a, .container ul li a, .container ol li span, .container ul li span, .container ol li code, .container ul li code { overflow-wrap: anywhere; word-break: break-word; white-space: normal; max-width: 100%; }
.container .withdrawn-block { width: auto; max-width: 100%; min-width: 0; box-sizing: border-box; overflow-wrap: anywhere; word-break: break-word; }
.container .withdrawn-block .withdrawn-line, .container .withdrawn-block p, .container .withdrawn-block span, .container .withdrawn-block .mono, .container .withdrawn-block a { width: auto; max-width: 100%; min-width: 0; box-sizing: border-box; overflow-wrap: anywhere; word-break: break-word; white-space: normal; }
.container .withdrawn-block .mono, .container .withdrawn-block a { word-break: break-all; }
.container .learned-block, .container .showall-wrap { width: auto; max-width: 100%; min-width: 0; box-sizing: border-box; overflow-wrap: anywhere; word-break: break-word; }
}
@container (max-width: 819.98px) {
.finding-item > div:not(.finding-num):not(.evidence-box) { flex: 0 0 100%; width: 100%; min-width: 0; max-width: 100%; }
.finding-item .evidence-box { flex: 0 0 100%; width: 100%; max-width: 100%; }
.finding-item .evidence-img { max-width: 100%; }
.finding-item .evidence-label { max-width: 100%; }
.finding-item .evidence-caption { max-width: 100%; }
}
@media (max-width: 883px) {
.finding-item > div:not(.finding-num):not(.evidence-box) { flex: 0 0 100%; width: 100%; min-width: 0; max-width: 100%; }
.finding-item .evidence-box { flex: 0 0 100%; width: 100%; max-width: 100%; }
.finding-item .evidence-img { max-width: 100%; }
.finding-item .evidence-label { max-width: 100%; }
.finding-item .evidence-caption { max-width: 100%; }
}
.finding-compact { min-width: 0; max-width: 100%; box-sizing: border-box; }
.finding-compact .compact-row { display: grid; grid-template-columns: auto auto minmax(0, 38%) minmax(240px, 1fr) auto; column-gap: 12px; row-gap: 4px; align-items: start; width: 100%; max-width: 100%; min-width: 0; box-sizing: border-box; padding-left: 0; padding-right: 0; }
.finding-compact .compact-row::before { grid-column: 1; grid-row: 1; margin-right: 0; }
.finding-compact .compact-row .compact-num { grid-column: 2; grid-row: 1; min-width: 0; }
.finding-compact .compact-row .compact-title-wrap { grid-column: 3; grid-row: 1; min-width: 0; max-width: 100%; display: flex; flex-direction: column; align-items: stretch; gap: 6px; align-self: start; box-sizing: border-box; }
.finding-compact .compact-row .compact-title { min-width: 0; max-width: 100%; flex: none; }
.finding-compact .compact-row .compact-found { min-width: 0; max-width: 100%; display: block; align-self: flex-start; white-space: nowrap; }
.finding-compact .compact-row .compact-plain { grid-column: 4; grid-row: 1; min-width: 240px; max-width: 100%; flex: none; }
.finding-compact .compact-row .compact-cost { grid-column: 5; grid-row: 1; min-width: 0; margin-left: 0; justify-self: end; white-space: nowrap; }
.finding-compact .compact-row, .finding-compact .compact-row * { word-break: normal; overflow-wrap: normal; hyphens: none; }
.finding-compact .compact-row .compact-title, .finding-compact .compact-row .compact-plain, .finding-compact .compact-row .compact-found { white-space: normal; overflow-wrap: normal; word-break: normal; }
.finding-compact .compact-row .compact-found { margin-left: 0; padding-left: 0; word-break: normal; overflow-wrap: normal; hyphens: none; white-space: nowrap; }
.finding-compact .compact-row .compact-found .found-by { display: inline-flex; align-items: center; gap: 6px; margin-left: 0; white-space: nowrap; font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "Courier New", monospace; font-size: 11px; letter-spacing: 2px; text-transform: uppercase; line-height: 1; max-width: none; overflow-wrap: normal; word-break: normal; hyphens: none; vertical-align: middle; }
.finding-compact .compact-row .compact-found .found-how { display: none; }
.finding-compact .compact-row .compact-found .found-by .lang-en, .finding-compact .compact-row .compact-found .found-by .lang-ro { white-space: nowrap; overflow-wrap: normal; word-break: normal; hyphens: none; }
.finding-compact .compact-row .compact-found .found-by .found-dot, .finding-compact .compact-row .compact-found .found-by .found-square { flex: none; align-self: center; }
@media (max-width: 1099.98px) {
.finding-compact .compact-row { grid-template-columns: auto auto minmax(0, 1fr); column-gap: 10px; row-gap: 4px; }
.finding-compact .compact-row::before { grid-column: 1; grid-row: 1; }
.finding-compact .compact-row .compact-num { grid-column: 2; grid-row: 1; }
.finding-compact .compact-row .compact-title-wrap { grid-column: 3; grid-row: 1; gap: 4px; }
.finding-compact .compact-row .compact-title { grid-column: auto; grid-row: auto; }
.finding-compact .compact-row .compact-found { grid-column: auto; grid-row: auto; margin-left: 0; padding-left: 0; }
.finding-compact .compact-row .compact-plain { grid-column: 3; grid-row: 2; width: 100%; min-width: 0; }
.finding-compact .compact-row .compact-cost { grid-column: 3; grid-row: 3; justify-self: start; }
}
@media (max-width: 449.98px) {
.finding-compact .compact-row .compact-found .found-by { font-size: 10px; letter-spacing: 0.5px; gap: 4px; }
.finding-compact .compact-row .compact-found { white-space: nowrap; }
.source-switch button { font-size: 10px; letter-spacing: 0.5px; }
}
@media (min-width: 1501px) { .container, #lightbox { zoom: 1.07; } }
@media (min-width: 1600px) { .container, #lightbox { zoom: 1.15; } }
@media (min-width: 1700px) { .container, #lightbox { zoom: 1.22; } }
@media (min-width: 1800px) { .container, #lightbox { zoom: 1.30; } }
@media (min-width: 1900px) { .container, #lightbox { zoom: 1.40; } }
@media (min-width: 2000px) { .container, #lightbox { zoom: 1.48; } }
@media (min-width: 2100px) { .container, #lightbox { zoom: 1.56; } }
@media (min-width: 2200px) { .container, #lightbox { zoom: 1.63; } }
@media (min-width: 2300px) { .container, #lightbox { zoom: 1.70; } }
@media (min-width: 2400px) { .container, #lightbox { zoom: 1.75; } }
@media (min-width: 2500px) { .container, #lightbox { zoom: 1.80; } }
@media (min-width: 1501px) { #lightbox { width: calc(100vw / 1.07); height: calc(100vh / 1.07); padding: calc(14px / 1.07) calc(20px / 1.07); } .lightbox-img { max-width: calc(92vw / 1.07); max-height: calc(86vh / 1.07); } }
@media (min-width: 1600px) { #lightbox { width: calc(100vw / 1.15); height: calc(100vh / 1.15); padding: calc(14px / 1.15) calc(20px / 1.15); } .lightbox-img { max-width: calc(92vw / 1.15); max-height: calc(86vh / 1.15); } }
@media (min-width: 1700px) { #lightbox { width: calc(100vw / 1.22); height: calc(100vh / 1.22); padding: calc(14px / 1.22) calc(20px / 1.22); } .lightbox-img { max-width: calc(92vw / 1.22); max-height: calc(86vh / 1.22); } }
@media (min-width: 1800px) { #lightbox { width: calc(100vw / 1.30); height: calc(100vh / 1.30); padding: calc(14px / 1.30) calc(20px / 1.30); } .lightbox-img { max-width: calc(92vw / 1.30); max-height: calc(86vh / 1.30); } }
@media (min-width: 1900px) { #lightbox { width: calc(100vw / 1.40); height: calc(100vh / 1.40); padding: calc(14px / 1.40) calc(20px / 1.40); } .lightbox-img { max-width: calc(92vw / 1.40); max-height: calc(86vh / 1.40); } }
@media (min-width: 2000px) { #lightbox { width: calc(100vw / 1.48); height: calc(100vh / 1.48); padding: calc(14px / 1.48) calc(20px / 1.48); } .lightbox-img { max-width: calc(92vw / 1.48); max-height: calc(86vh / 1.48); } }
@media (min-width: 2100px) { #lightbox { width: calc(100vw / 1.56); height: calc(100vh / 1.56); padding: calc(14px / 1.56) calc(20px / 1.56); } .lightbox-img { max-width: calc(92vw / 1.56); max-height: calc(86vh / 1.56); } }
@media (min-width: 2200px) { #lightbox { width: calc(100vw / 1.63); height: calc(100vh / 1.63); padding: calc(14px / 1.63) calc(20px / 1.63); } .lightbox-img { max-width: calc(92vw / 1.63); max-height: calc(86vh / 1.63); } }
@media (min-width: 2300px) { #lightbox { width: calc(100vw / 1.70); height: calc(100vh / 1.70); padding: calc(14px / 1.70) calc(20px / 1.70); } .lightbox-img { max-width: calc(92vw / 1.70); max-height: calc(86vh / 1.70); } }
@media (min-width: 2400px) { #lightbox { width: calc(100vw / 1.75); height: calc(100vh / 1.75); padding: calc(14px / 1.75) calc(20px / 1.75); } .lightbox-img { max-width: calc(92vw / 1.75); max-height: calc(86vh / 1.75); } }
@media (min-width: 2500px) { #lightbox { width: calc(100vw / 1.80); height: calc(100vh / 1.80); padding: calc(14px / 1.80) calc(20px / 1.80); } .lightbox-img { max-width: calc(92vw / 1.80); max-height: calc(86vh / 1.80); } }
@media (max-width: 699px) {
.shopper-layout { flex-direction: column; align-items: flex-start; width: 100%; max-width: 100%; }
.shopper-badge { align-self: flex-start; }
.shopper-main { width: 100%; max-width: 100%; flex: none; min-width: 0; }
.shopper-sentence { width: 100%; max-width: 100%; min-width: 0; overflow-wrap: break-word; word-break: break-word; white-space: normal; }
.shopper-evidence { display: block; width: 100%; max-width: 100%; background: transparent; border: 0; padding: 0; overflow-wrap: break-word; word-break: break-word; white-space: normal; }
.shopper-proof { display: block; width: 100%; max-width: 100%; overflow-wrap: break-word; word-break: break-word; white-space: normal; }
.shopper-swipe-hint { display: block; width: 100%; max-width: 100%; overflow-wrap: break-word; word-break: break-word; white-space: normal; }
.shopper-steps { width: 100%; max-width: 100%; }
}
"""

START_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Alecs QA Auditor</title>
<style>""" + CSS + """</style>
</head>
<body>
<div class="container">
<header class="site-header"><div class="nameplate">Alecs QA Auditor</div><div class="inspector"><span class="lang-en">Inspection by Muse Ember &middot; by Alecs</span><span class="lang-ro" style="display:none;">Inspec&#355;ie de Muse Ember &middot; de Alecs</span></div></header><div class="lang-switch" style="margin-top:18px;"><button type="button" id="btn-en" class="active" onclick="showLang('en')">English</button><button type="button" id="btn-ro" onclick="showLang('ro')">Rom&#226;n&#259;</button></div>
<div class="double-rule"></div>
<section class="hero-grid">
<div class="hero-main">
<h1 class="hero-title"><span class="lang-en">What is your website costing you?</span><span class="lang-ro" style="display:none;">C&#226;t te cost&#259; site-ul t&#259;u?</span></h1>
<p class="hero-sub"><span class="lang-en">Code measures. Muse Ember judges and summarizes. Ember never invents findings.</span><span class="lang-ro" style="display:none;">Codul m&#259;soar&#259;. Muse Ember judec&#259; &#351;i rezum&#259;. Ember nu inventeaz&#259; constat&#259;ri.</span></p>
{% if error %}<p class="error">{{ error }}</p>{% endif %}
<form method="post" action="/audit" id="audit-form" class="audit-form">
<div class="input-row">
<input type="text" id="url" name="url" placeholder="https://example.com" required>
<button type="submit" id="run-btn" class="btn-primary"><span class="lang-en">Run inspection</span><span class="lang-ro" style="display:none;">Porne&#351;te inspec&#355;ia</span></button>
</div>
</form>
<div id="status" class="progress-panel" style="display:none;">
<div class="seconds-big"><span id="seconds">0</span></div>
<p class="seconds-label"><span class="lang-en">seconds &rarr; report on the way</span><span class="lang-ro" style="display:none;">secunde &rarr; raportul vine</span></p>
<div class="progress-step" id="prog-step-1"><span class="lang-en">Measuring the site in a real browser</span><span class="lang-ro" style="display:none;">M&#259;surarea site-ului &#238;ntr-un browser real</span></div>
<div class="progress-step" id="prog-step-2"><span class="lang-en">Ember is using the site like a customer</span><span class="lang-ro" style="display:none;">Ember folose&#351;te site-ul ca un client</span></div>
<div class="progress-step" id="prog-step-3"><span class="lang-en">Ember is looking at it on phone and computer screens</span><span class="lang-ro" style="display:none;">Ember &#238;l prive&#351;te pe telefon &#351;i pe computer</span></div>
<div class="progress-step" id="prog-step-4"><span class="lang-en">Ember is reading every word</span><span class="lang-ro" style="display:none;">Ember cite&#351;te fiecare cuv&#226;nt</span></div>
<div class="progress-step" id="prog-step-5"><span class="lang-en">Ember is reading the catalog</span><span class="lang-ro" style="display:none;">Ember cite&#351;te catalogul</span></div>
<div class="progress-step" id="prog-step-6"><span class="lang-en">Ember is writing the report and the fixes</span><span class="lang-ro" style="display:none;">Ember scrie raportul &#351;i remedierile</span></div>
<div class="progress-step" id="prog-step-7"><span class="lang-en">Ember is fact-checking itself</span><span class="lang-ro" style="display:none;">Ember &#238;&#351;i verific&#259; faptele</span></div>
</div>
<div class="demo-wrap">
<form method="post" action="/audit">
<input type="hidden" name="url" value="http://127.0.0.1:5055/demo-broken/">
<button type="submit" class="btn-secondary"><span class="lang-en">Try the built-in broken demo site</span><span class="lang-ro" style="display:none;">&#206;ncearc&#259; site-ul demo defect</span></button>
</form>
<p class="demo-note">Built-in demo: <a href="http://127.0.0.1:5055/demo-broken/">http://127.0.0.1:5055/demo-broken/</a></p>
</div>
</div>
<div class="hero-side">
<div class="section-label"><span class="lang-en">Method</span><span class="lang-ro" style="display:none;">Metod&#259;</span></div>
<ol class="method-list">
<li><span class="method-num">01</span><span class="method-title"><span class="lang-en">Code measures in a real browser</span><span class="lang-ro" style="display:none;">Codul m&#259;soar&#259; &#238;ntr-un browser real</span></span></li>
<li><span class="method-num">02</span><span class="method-title"><span class="lang-en">Ember uses the site like a customer</span><span class="lang-ro" style="display:none;">Ember folose&#351;te site-ul ca un client</span></span></li>
<li><span class="method-num">03</span><span class="method-title"><span class="lang-en">Ember reads the whole catalog of a store</span><span class="lang-ro" style="display:none;">Ember cite&#351;te tot catalogul unui magazin</span></span></li>
<li><span class="method-num">04</span><span class="method-title"><span class="lang-en">Ember looks and reads like a designer and an editor</span><span class="lang-ro" style="display:none;">Ember prive&#351;te &#351;i cite&#351;te ca un designer &#351;i un editor</span></span></li>
<li><span class="method-num">05</span><span class="method-title"><span class="lang-en">Ember writes each fix</span><span class="lang-ro" style="display:none;">Ember scrie fiecare remediere</span></span></li>
<li><span class="method-num">06</span><span class="method-title"><span class="lang-en">Ember checks itself</span><span class="lang-ro" style="display:none;">Ember se verific&#259; singur</span></span></li>
<li><span class="method-num">07</span><span class="method-title">Owner report in English and Romanian</span></li>
</ol>
</div>
</section>
</div>
<script>
function showLang(lang) {
  document.documentElement.setAttribute("lang", lang);
  var enEls = document.querySelectorAll(".lang-en");
  for (var i = 0; i < enEls.length; i++) { enEls[i].style.display = lang === "en" ? (enEls[i].tagName === "SPAN" ? "inline" : "block") : "none"; }
  var roEls = document.querySelectorAll(".lang-ro");
  for (var j = 0; j < roEls.length; j++) { roEls[j].style.display = lang === "ro" ? (roEls[j].tagName === "SPAN" ? "inline" : "block") : "none"; }
  var btnEn = document.getElementById("btn-en");
  var btnRo = document.getElementById("btn-ro");
  if (btnEn) btnEn.className = lang === "en" ? "active" : "";
  if (btnRo) btnRo.className = lang === "ro" ? "active" : "";
}
document.getElementById("audit-form").addEventListener("submit", function() {
  var form = document.getElementById("audit-form");
  var btn = document.getElementById("run-btn");
  btn.disabled = true;
  form.style.display = "none";
  var status = document.getElementById("status");
  status.style.display = "block";
  var start = Date.now();
  var el = document.getElementById("seconds");
  setInterval(function() { el.textContent = Math.floor((Date.now() - start) / 1000); }, 1000);
  var steps = document.querySelectorAll(".progress-step");
  for (var i = 0; i < steps.length; i++) {
    setTimeout(function(step) { step.className = "progress-step active"; }, i * 6000, steps[i]);
  }
});
</script>
</body>
</html>"""

REPORT_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Alecs QA Auditor</title>
<style>""" + CSS + """</style>
</head>
<body>
<div class="container">
{% macro found_label(f) %}{% if f and f.get("found_by") == "ember" %}<span class="found-by found-by-ember"><span class="found-dot"></span><span class="lang-en">Found dynamically by Muse Ember</span><span class="lang-ro" style="display:none;">G&#259;sit dinamic de Muse Ember</span></span>{% elif f and f.get("found_by") == "code" %}<span class="found-by found-by-code"><span class="found-square"></span><span class="lang-en">Found statically by the tool</span><span class="lang-ro" style="display:none;">G&#259;sit static de instrument</span></span>{% endif %}{% if f and f.get("found_by") == "ember" and f.get("found_how") %}<span class="found-how"><span class="lang-en">{{ f.get("found_how") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(f.get("found_how"), f.get("found_how")) if translations_ro else f.get("found_how") }}</span></span>{% endif %}{% endmacro %}
<header class="site-header"><div class="nameplate">Alecs QA Auditor</div><div class="inspector"><span class="lang-en">Inspec&#355;ie de Muse Ember &middot; de Alecs</span><span class="lang-ro" style="display:none;">Inspec&#355;ie realizat&#259; de Muse Ember</span></div></header>
<div class="double-rule"></div>
<div class="report-head">
<div class="section-label"><span class="lang-en">Inspection report</span><span class="lang-ro" style="display:none;">Raport de inspec&#355;ie</span></div>
<h1 class="report-title">{{ url }}</h1>
<div class="report-meta"><span><span class="lang-en">Date:</span><span class="lang-ro" style="display:none;">Data:</span> <span id="report-date"></span></span>
<div class="report-actions export-hide">
{% if audit_id %}
<a class="export-btn" id="export-pdf-btn" href="/export/{{ audit_id }}.pdf?lang=ro"><span class="lang-en">Download PDF</span><span class="lang-ro" style="display:none;">Descarcă PDF</span></a>
<a class="export-btn" id="export-docx-btn" href="/export/{{ audit_id }}.docx?lang=ro"><span class="lang-en">Download Word</span><span class="lang-ro" style="display:none;">Descarcă Word</span></a>
{% endif %}
<a class="new-audit" href="/"><span class="lang-en">New audit</span><span class="lang-ro" style="display:none;">Audit nou</span></a>
</div>
</div>
</div>
{% set bot_wall_info = (facts.get("bot_wall") if (facts is defined and facts and facts.get("bot_wall")) else (bot_wall if (bot_wall is defined and bot_wall) else {"detected": False, "reason": ""})) %}
{% if bot_wall_info and bot_wall_info.get("detected") %}
<div class="bot-wall">
<p class="bot-wall-label"><span class="lang-en">Bot wall detected</span><span class="lang-ro" style="display:none;">Zid anti-bot detectat</span></p>
<p class="bot-wall-text"><span class="lang-en">This site answered with a bot wall or human check, so Ember did not judge the screenshots.</span><span class="lang-ro" style="display:none;">Acest site a r&#259;spuns cu un zid anti-bot sau o verificare uman&#259;, deci Ember nu a evaluat capturile de ecran.</span></p>
{% if bot_wall_info.get("reason") %}<p class="bot-wall-reason"><span class="lang-en">{{ bot_wall_info.get("reason") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(bot_wall_info.get("reason"), bot_wall_info.get("reason")) if translations_ro else bot_wall_info.get("reason") }}</span></p>{% endif %}
</div>
{% endif %}
<div class="lang-switch export-hide">
<button type="button" id="btn-en" class="active" onclick="showLang('en')">English</button>
<button type="button" id="btn-ro" onclick="showLang('ro')">Rom&#226;n&#259;</button>
</div>
{% if audit_id %}
<div class="export-bar export-hide" id="export-bar">
<a id="export-pdf-ro" href="/export/{{ audit_id }}.pdf?lang=ro"><span class="lang-en">PDF Romanian</span><span class="lang-ro" style="display:none;">PDF română</span></a>
<a id="export-pdf-en" href="/export/{{ audit_id }}.pdf?lang=en"><span class="lang-en">PDF English</span><span class="lang-ro" style="display:none;">PDF engleză</span></a>
<a id="export-docx-ro" href="/export/{{ audit_id }}.docx?lang=ro"><span class="lang-en">Word Romanian</span><span class="lang-ro" style="display:none;">Word română</span></a>
<a id="export-docx-en" href="/export/{{ audit_id }}.docx?lang=en"><span class="lang-en">Word English</span><span class="lang-ro" style="display:none;">Word engleză</span></a>
<span class="export-note"><span class="lang-en">Full report with all findings, evidence and technical details</span><span class="lang-ro" style="display:none;">Raport complet: constatări, dovezi și detalii tehnice</span></span>
</div>
{% endif %}
<section class="grade-section">
<div class="section-label"><span class="lang-en">At a glance</span><span class="lang-ro" style="display:none;">Pe scurt</span></div>
<div class="grade-block tone-{{ grade.tone }}">
<div class="grade-main">
{% set stamp_en = grade.grade %}{% set stamp_ro = stamp_en %}{% if stamp_en|upper == "FAILING" %}{% set stamp_ro = "RESPINS" %}{% elif stamp_en|upper == "AT RISK" %}{% set stamp_ro = "ÎN RISC" %}{% elif stamp_en|upper == "NEEDS WORK" %}{% set stamp_ro = "NECESITĂ LUCRU" %}{% elif stamp_en|upper == "GOOD" %}{% set stamp_ro = "BINE" %}{% elif stamp_en|upper == "EXCELLENT" %}{% set stamp_ro = "EXCELENT" %}{% elif stamp_en|upper == "REPAIR" %}{% set stamp_ro = "REPARĂ" %}{% elif stamp_en|upper == "REBUILD" %}{% set stamp_ro = "REFĂ" %}{% elif stamp_en|upper == "KEEP AS IS" or stamp_en|upper == "KEEP" %}{% set stamp_ro = "PĂSTREAZĂ" %}{% elif stamp_en|upper == "REACHED" %}{% set stamp_ro = "ATINS" %}{% elif stamp_en|upper == "STUCK" %}{% set stamp_ro = "BLOCAT" %}{% endif %}
{% if grade.grade %}<span class="grade-stamp tone-{{ grade.tone }}"><span class="lang-en">{{ stamp_en }}</span><span class="lang-ro" style="display:none;">{{ stamp_ro }}</span></span>{% endif %}
<div class="lang-en"><h2 class="grade-headline">{{ reports.en.verdict }}</h2></div>
<div class="lang-ro" style="display:none;"><h2 class="grade-headline">{{ reports.ro.verdict }}</h2></div>
{% if site_profile and (site_profile.get("type_plain") or site_profile.get("what_it_is")) %}{% set type_en = site_profile.get("type_plain") or "" %}{% set type_ro = translations_ro.get(type_en, type_en) if (translations_ro and type_en) else type_en %}{% set what_en = site_profile.get("what_it_is") or "" %}{% set what_ro = ro_or_blank(what_en, translations_ro) %}
<p class="inspected-line"><span class="lang-en">Inspected as:</span><span class="lang-ro" style="display:none;">Inspectat ca:</span>{% if type_en %} <span class="lang-en">{{ type_en }}</span><span class="lang-ro" style="display:none;">{{ type_ro }}</span>{% endif %}{% if what_en %} <span class="inspected-what"><span class="lang-en">{{ what_en }}</span>{% if what_ro %}<span class="lang-ro" style="display:none;">{{ what_ro }}</span>{% endif %}</span>{% endif %}</p>{% endif %}
<div class="grade-figures">
<div class="grade-figure"><div class="grade-figure-num{% if grade.critical > 0 %} grade-critical-num{% endif %}">{{ grade.critical }}</div><div class="grade-figure-label"><span class="lang-en">{{ "critical problem" if grade.critical == 1 else "critical problems" }}</span><span class="lang-ro" style="display:none;">{% if grade.critical == 1 %}problem&#259; critic&#259;{% else %}probleme critice{% endif %}</span></div></div>
<div class="grade-figure"><div class="grade-figure-num">{{ grade.important }}</div><div class="grade-figure-label"><span class="lang-en">{{ "important problem" if grade.important == 1 else "important problems" }}</span><span class="lang-ro" style="display:none;">{% if grade.important == 1 %}problem&#259; important&#259;{% else %}probleme importante{% endif %}</span></div></div>
<div class="grade-figure"><div class="grade-figure-num">{{ grade.minor }}</div><div class="grade-figure-label"><span class="lang-en">{{ "minor item" if grade.minor == 1 else "minor items" }}</span><span class="lang-ro" style="display:none;">{% if grade.minor == 1 %}element minor{% else %}elemente minore{% endif %}</span></div></div>
<div class="grade-figure"><div class="grade-figure-num"><span class="lang-en">{{ grade.met }} of {{ grade.checked }}</span><span class="lang-ro" style="display:none;">{{ grade.met }} de {{ grade.checked }}</span></div><div class="grade-figure-label"><span class="lang-en">Requirements met</span><span class="lang-ro" style="display:none;">Cerin&#355;e &#238;ndeplinite</span></div></div>
</div>
<p class="sources-line"><span class="lang-en">{{ sources_ember }} found dynamically by Muse Ember, {{ sources_code }} found statically by the tool</span><span class="lang-ro" style="display:none;">{{ sources_ember }} g&#259;site dinamic de Muse Ember, {{ sources_code }} g&#259;site static de instrument</span></p>
</div>
{% set phone_ns = namespace(found=False, item=none) %}
{% for item in facts.visual %}
{% if not phone_ns.found and ("390" in (item.name or "") or item.width == 390 or item.width == "390") %}
{% set phone_ns.found = True %}
{% set phone_ns.item = item %}
{% endif %}
{% endfor %}
{% if phone_ns.found and phone_ns.item and phone_ns.item.name and phone_ns.item.quality_score is defined and phone_ns.item.quality_score is not none and phone_ns.item.quality_score != "" %}
<div class="grade-phone">
<div class="img-frame grade-phone-frame"><img class="shot-img" src="/shots/{{ audit_id }}/{{ phone_ns.item.name }}.png" alt="Phone screenshot" data-alt-en="Phone screenshot" data-alt-ro="Captur&#259; de ecran pe telefon" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>
<span class="shot-score">{{ phone_ns.item.quality_score }}/10</span>
</div>
{% endif %}
</div>
</section>
{% if grade.tone == "good" %}
<section class="what-works">
<div class="section-label"><span class="lang-en">What works</span><span class="lang-ro" style="display:none;">Ce func&#355;ioneaz&#259;</span></div>
<h2 class="section-title"><span class="lang-en">This site is in good shape</span><span class="lang-ro" style="display:none;">Acest site este &#238;n stare bun&#259;</span></h2>
<div class="showall-wrap">
<ul class="whatworks-list">
{% for item_text in what_works[:5] %}<li class="whatworks-item"><span class="fine-check">&#10003;</span><span class="lang-en">{{ item_text }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(item_text, item_text) if translations_ro else item_text }}</span></li>{% endfor %}
{% if not what_works %}{% for item_text in reports.en.whats_fine[:5] %}{% set ro_text = reports.ro.whats_fine[loop.index-1] if reports.ro.whats_fine|length >= loop.index else item_text %}<li class="whatworks-item"><span class="fine-check">&#10003;</span><span class="lang-en">{{ item_text }}</span><span class="lang-ro" style="display:none;">{{ ro_text }}</span></li>{% endfor %}{% endif %}
</ul>
{% if what_works|length > 5 %}<div class="showall-extra" style="display:none;"><ul class="whatworks-list">{% for item_text in what_works[5:10] %}<li class="whatworks-item"><span class="fine-check">&#10003;</span><span class="lang-en">{{ item_text }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(item_text, item_text) if translations_ro else item_text }}</span></li>{% endfor %}</ul></div><button type="button" class="show-all-btn" onclick="toggleShowAll(this)"><span class="lang-en">Show all</span><span class="lang-ro" style="display:none;">Arat&#259; tot</span></button>{% endif %}
{% if what_works|length <= 5 and reports.en.whats_fine|length > 5 %}<div class="showall-extra" style="display:none;"><ul class="whatworks-list">{% for item_text in reports.en.whats_fine[5:10] %}{% set ro_text = reports.ro.whats_fine[loop.index+4] if reports.ro.whats_fine|length >= loop.index+5 else item_text %}<li class="whatworks-item"><span class="fine-check">&#10003;</span><span class="lang-en">{{ item_text }}</span><span class="lang-ro" style="display:none;">{{ ro_text }}</span></li>{% endfor %}</ul></div><button type="button" class="show-all-btn" onclick="toggleShowAll(this)"><span class="lang-en">Show all</span><span class="lang-ro" style="display:none;">Arat&#259; tot</span></button>{% endif %}
</div>
{% if shopper and shopper.get("ran") and (shopper.get("reached_goal") or shopper.get("claimed_unverified")) %}
<div class="shopper-section">
<div class="shopper-layout">
{% if shopper.get("claimed_unverified") %}<span class="shopper-badge unconfirmed"><span class="lang-en">NOT CONFIRMED</span><span class="lang-ro" style="display:none;">NECONFIRMAT</span></span>{% else %}<span class="shopper-badge reached"><span class="lang-en">REACHED</span><span class="lang-ro" style="display:none;">ATINS</span></span>{% endif %}
<div class="shopper-main">
<p class="shopper-sentence">{% if shopper.get("claimed_unverified") %}<span class="lang-en">Muse Ember reported that the visitor reached the goal, but the proof it quoted could not be confirmed on the pages it opened, so this is not counted as a problem.</span><span class="lang-ro" style="display:none;">Muse Ember a raportat c&#259; vizitatorul a atins obiectivul, dar dovada citat&#259; nu a putut fi confirmat&#259; pe paginile deschise, deci nu se num&#259;r&#259; ca problem&#259;.</span>{% else %}{% set goal_text = shopper.get("goal") or (site_profile.get("visitor_goal") if site_profile else "") %}{% set goal_ro = translations_ro.get(goal_text, goal_text) if (translations_ro and goal_text) else goal_text %}{% set ev_text = shopper.get("evidence", "") %}{% set ev_ro_text = translations_ro.get(ev_text, ev_text) if (translations_ro and ev_text) else ev_text %}{% set ev_disp = (ev_text[:160] ~ "...") if ev_text|length > 160 else ev_text %}{% set ev_disp_ro = (ev_ro_text[:160] ~ "...") if ev_ro_text|length > 160 else ev_ro_text %}<span class="lang-en">{% if goal_text %}Muse Ember reached the goal "{{ goal_text }}" in {{ shopper.get("steps_taken") }} steps.{% else %}Muse Ember reached the visitor's goal in {{ shopper.get("steps_taken") }} steps.{% endif %}</span><span class="lang-ro" style="display:none;">{% if goal_text %}Muse Ember a atins obiectivul "{{ goal_ro }}" &#238;n {{ shopper.get("steps_taken") }} pa&#351;i.{% else %}Muse Ember a atins obiectivul vizitatorului &#238;n {{ shopper.get("steps_taken") }} pa&#351;i.{% endif %}</span>{% if ev_text %}<br><span class="shopper-evidence shopper-proof"><span class="lang-en">Proof found on the page: "{{ ev_disp }}"</span><span class="lang-ro" style="display:none;">Dovad&#259; g&#259;sit&#259; pe pagin&#259;: "{{ ev_disp_ro }}"</span></span>{% endif %}{% endif %}</p>
{% if shopper.get("evidence_verified") and not shopper.get("claimed_unverified") %}<p class="shopper-note"><span class="lang-en">confirmed on the page by code</span><span class="lang-ro" style="display:none;">confirmat pe pagin&#259; de c&#259;tre cod</span></p>{% endif %}
</div>
</div>
{% if shopper.get("steps") %}
<p class="shopper-swipe-hint"><span class="lang-en">Swipe sideways to see every step</span><span class="lang-ro" style="display:none;">Gliseaz&#259; lateral pentru a vedea fiecare pas</span></p>
<div class="shopper-steps">
{% for step in shopper.get("steps") %}
<div class="shopper-step">
{% if step.get("image") %}<div class="img-frame shopper-frame"><img class="shopper-step-img" src="/shots/{{ audit_id }}/{{ step.get("image") }}" alt="Step {{ step.get("n", loop.index) }}" data-alt-en="Step {{ step.get("n", loop.index) }}" data-alt-ro="Pasul {{ step.get("n", loop.index) }}" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>{% else %}<div class="img-frame shopper-frame shopper-step-empty"></div>{% endif %}
<p class="shopper-step-caption"><span class="shopper-step-n"><span class="lang-en">{{ step.get("n", loop.index) }} of {{ shopper.get("steps")|length }}</span><span class="lang-ro" style="display:none;">{{ step.get("n", loop.index) }} din {{ shopper.get("steps")|length }}</span></span> <span class="lang-en">{{ step.get("action", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(step.get("action", ""), step.get("action", "")) if translations_ro else step.get("action", "") }}</span></p>
</div>
{% endfor %}
</div>
{% endif %}
</div>
{% endif %}
</section>
{% endif %}
{% if takes and (takes.get("en") or takes.get("ro")) %}
<section class="matters-section">
<div class="section-label"><span class="lang-en">What matters most</span><span class="lang-ro" style="display:none;">Ce conteaz&#259; cel mai mult</span></div>
<h2 class="section-title"><span class="lang-en">The findings that carry the most weight</span><span class="lang-ro" style="display:none;">Constatațiile cu cea mai mare greutate</span></h2>
<div class="lang-en">
<p class="chosen-line">Chosen by Muse Ember from {{ reports.en.findings|length }} findings</p>
{% for take in takes.en %}
{% set take_ns = namespace(finding=none, ev=none, card=none, proof=[]) %}
{% for finding in reports.en.findings %}{% if take.check and finding.check == take.check %}{% set take_ns.finding = finding %}{% set take_ns.ev = evidence.get(take.check) if evidence and take.check else none %}{% set take_ns.card = cards.get(take.check) if (cards is defined and cards and take.check) else none %}{% set take_ns.proof = proof_by_check.get(take.check, []) if proof_by_check and take.check else [] %}{% endif %}{% endfor %}
{% if take_ns.finding %}
{% if take_ns.finding.severity == "SUPER_HIGH" %}{% set take_sev = "Critical" %}{% set take_sev_class = "critical" %}{% elif take_ns.finding.severity == "MEDIUM" %}{% set take_sev = "Important" %}{% set take_sev_class = "important" %}{% else %}{% set take_sev = "Minor" %}{% set take_sev_class = "minor" %}{% endif %}
<div class="take-row sev-{{ take_sev_class }}">
<div class="take-num">{{ loop.index }}</div>
<div class="take-main">
<div class="sev-line"><span class="sev-line-main"><span class="sev-square"></span><span class="sev-word">{{ take_sev }}</span>{% if take_ns.finding.category %}<span class="finding-category">{{ take_ns.finding.category }}</span>{% endif %}</span><span class="sev-line-found">{{ found_label(take_ns.finding) }}</span></div>
<h3 class="take-title">{{ take_ns.finding.title }}</h3>
<p class="take-why">{{ take.why }}</p>
<a class="full-detail-link" href="#finding-{{ take_ns.finding.check if take_ns.finding.check else take_ns.finding.num }}" onclick="return openFinding(this)">Full detail</a>
</div>
<div class="take-evidence">
{% if take_ns.ev and take_ns.ev.get("image") %}
<div class="img-frame take-frame"><img class="evidence-img" src="/shots/{{ audit_id }}/{{ take_ns.ev.get("image") }}" alt="Evidence" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>
{% elif take_ns.card and take_ns.card.get("image") %}
<span class="evidence-label">Evidence</span><div class="img-frame take-frame"><img class="evidence-img" src="/shots/{{ audit_id }}/{{ take_ns.card.get("image") }}" alt="Evidence" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>{% if take_ns.card.get("caption") %}<p class="evidence-caption" onclick="openLightbox(this.previousElementSibling.firstElementChild.src)">{{ take_ns.card.get("caption") }}</p>{% endif %}
{% else %}
<div class="evidence-box proof-slip take-proof-frame"><span class="evidence-label">Measured by the tool</span><div class="proof-lines">{% if take_ns.proof %}{% for proof_line in take_ns.proof[:5] %}<span class="proof-line">{{ proof_line }}</span>{% endfor %}{% endif %}</div></div>
{% endif %}
</div>
</div>
{% endif %}
{% endfor %}
</div>
<div class="lang-ro" style="display:none;">
<p class="chosen-line">Alese de Muse Ember dintre {{ reports.ro.findings|length }} constat&#259;ri</p>
{% for take in takes.ro %}
{% set take_ns = namespace(finding=none, ev=none, card=none, proof=[]) %}
{% for finding in reports.ro.findings %}{% if take.check and finding.check == take.check %}{% set take_ns.finding = finding %}{% set take_ns.ev = evidence.get(take.check) if evidence and take.check else none %}{% set take_ns.card = (cards_ro.get(take.check) if (cards_ro is defined and cards_ro and take.check and cards_ro.get(take.check) and cards_ro.get(take.check).get("image")) else (cards.get(take.check) if (cards is defined and cards and take.check) else none)) %}{% set take_ns.proof = proof_by_check.get(take.check, []) if proof_by_check and take.check else [] %}{% endif %}{% endfor %}
{% if take_ns.finding %}
{% if take_ns.finding.severity == "SUPER_HIGH" %}{% set take_sev = "Critic" %}{% set take_sev_class = "critical" %}{% elif take_ns.finding.severity == "MEDIUM" %}{% set take_sev = "Important" %}{% set take_sev_class = "important" %}{% else %}{% set take_sev = "Minor" %}{% set take_sev_class = "minor" %}{% endif %}
<div class="take-row sev-{{ take_sev_class }}">
<div class="take-num">{{ loop.index }}</div>
<div class="take-main">
<div class="sev-line"><span class="sev-line-main"><span class="sev-square"></span><span class="sev-word">{{ take_sev }}</span>{% if take_ns.finding.category %}<span class="finding-category">{{ translations_ro.get(take_ns.finding.category, take_ns.finding.category) if translations_ro else take_ns.finding.category }}</span>{% endif %}</span><span class="sev-line-found">{{ found_label(take_ns.finding) }}</span></div>
<h3 class="take-title">{{ take_ns.finding.title }}</h3>
<p class="take-why">{{ take.why }}</p>
<a class="full-detail-link" href="#finding-ro-{{ take_ns.finding.check if take_ns.finding.check else take_ns.finding.num }}" onclick="return openFinding(this)">Detaliu complet</a>
</div>
<div class="take-evidence">
{% if take_ns.ev and take_ns.ev.get("image") %}
<div class="img-frame take-frame"><img class="evidence-img" src="/shots/{{ audit_id }}/{{ take_ns.ev.get("image") }}" alt="Dovad&#259;" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>
{% elif take_ns.card and take_ns.card.get("image") %}
<span class="evidence-label">Dovad&#259;</span><div class="img-frame take-frame"><img class="evidence-img" src="/shots/{{ audit_id }}/{{ take_ns.card.get("image") }}" alt="Dovad&#259;" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>{% if take_ns.card.get("caption") %}<p class="evidence-caption" onclick="openLightbox(this.previousElementSibling.firstElementChild.src)">{{ translations_ro.get(take_ns.card.get("caption"), take_ns.card.get("caption")) if translations_ro else take_ns.card.get("caption") }}</p>{% endif %}
{% else %}
<div class="evidence-box proof-slip take-proof-frame"><span class="evidence-label">M&#259;surat de instrument</span><div class="proof-lines">{% if take_ns.proof %}{% for proof_line in take_ns.proof[:5] %}<span class="proof-line">{{ translations_ro.get(proof_line, proof_line) if translations_ro else proof_line }}</span>{% endfor %}{% endif %}</div></div>
{% endif %}
</div>
</div>
{% endif %}
{% endfor %}
</div>
</section>
{% endif %}
<section class="wrong-section">
<div class="section-label"><span class="lang-en">Everything that is wrong</span><span class="lang-ro" style="display:none;">Tot ce e gre&#351;it</span></div>
<h2 class="section-title"><span class="lang-en">What needs fixing</span><span class="lang-ro" style="display:none;">Ce trebuie remediat</span></h2>
<div class="source-switch">
<button type="button" class="source-btn active" data-source="all" onclick="showSource('all')"><span class="lang-en">All {{ sources_total }}</span><span class="lang-ro" style="display:none;">Toate {{ sources_total }}</span></button>
<button type="button" class="source-btn" data-source="ember" onclick="showSource('ember')"><span class="lang-en">Found dynamically by Muse Ember {{ sources_ember }}</span><span class="lang-ro" style="display:none;">G&#259;sit dinamic de Muse Ember {{ sources_ember }}</span></button>
<button type="button" class="source-btn" data-source="code" onclick="showSource('code')"><span class="lang-en">Found statically by the tool {{ sources_code }}</span><span class="lang-ro" style="display:none;">G&#259;sit static de instrument {{ sources_code }}</span></button>
</div>
<div class="lang-en">
{% for finding in reports.en.findings %}
{% if finding.severity == "SUPER_HIGH" %}{% set sev_label = "Critical" %}{% set sev_class = "critical" %}{% elif finding.severity == "MEDIUM" %}{% set sev_label = "Important" %}{% set sev_class = "important" %}{% else %}{% set sev_label = "Minor" %}{% set sev_class = "minor" %}{% endif %}
{% if sev_class == "critical" %}
{% set check_name = finding.check if finding.check is defined and finding.check else "" %}
{% set fix_entry = fix_code.get(check_name) if fix_code is defined and fix_code and check_name else none %}
{% set ev_entry = evidence.get(check_name) if evidence is defined and evidence and check_name and evidence.get(check_name) else none %}
{% set card_entry = cards.get(check_name) if cards is defined and cards and check_name and cards.get(check_name) else none %}
{% set disp_entry = ev_entry if (ev_entry and ev_entry.get("image")) else (card_entry if (card_entry and card_entry.get("image")) else none) %}
{% set proof_ns = namespace(lines=[]) %}
{% if proof_by_check is defined and proof_by_check and check_name and proof_by_check.get(check_name) %}{% set proof_ns.lines = proof_by_check.get(check_name) %}{% elif finding.proof is defined and finding.proof %}{% set proof_ns.lines = finding.proof %}{% elif facts is defined and facts and facts.get("findings") and facts.get("findings") is iterable and facts.get("findings") is not string %}{% for fact_item in facts.get("findings") %}{% if fact_item is mapping and fact_item.get("proof") and (fact_item.get("check") == check_name or fact_item.get("check_name") == check_name or fact_item.get("name") == check_name) %}{% set proof_ns.lines = fact_item.get("proof") %}{% endif %}{% endfor %}{% endif %}
{% if proof_ns.lines is string %}{% set proof_ns.lines = [proof_ns.lines] %}{% endif %}
<div class="finding-item sev-{{ sev_class }}{% if disp_entry or proof_ns.lines %} has-evidence{% endif %}" data-found-by="{{ finding.found_by or '' }}" id="finding-{{ check_name if check_name else finding.num }}">
<div class="finding-num">{{ finding.num if finding.num is defined and finding.num else loop.index }}</div>
<div>
<div class="sev-line"><span class="sev-line-main"><span class="sev-square"></span><span class="sev-word">{{ sev_label }}</span>{% if finding.category %}<span class="finding-category">{{ finding.category }}</span>{% endif %}</span><span class="sev-line-found">{{ found_label(finding) }}</span></div>
<h3 class="finding-title">{{ finding.title }}</h3>
<p class="finding-plain">{{ finding.plain }}</p>
<div class="fix-panel"><strong>How to fix:</strong> {{ finding.fix_simple }}</div>
<div class="finding-foot"><span class="cost-chip">Rough cost ${{ "%.2f"|format(finding.cost_low_usd) }} - ${{ "%.2f"|format(finding.cost_high_usd) }}</span></div>
<details><summary>Technical detail</summary><p>{{ finding.fix_technical }}</p><p class="mono-fact">{{ finding.fact }}</p>{% if fix_entry and fix_entry.get("ok") %}<div class="fix-code-wrap"><span class="fix-code-label">Ready-to-paste fix written by Ember</span><span class="review-note">Review before use.</span><span class="fix-lang-tag">{{ fix_entry.get("language", "") }}</span><p class="fix-where">{{ fix_entry.get("where", "") }}</p><div class="fix-code-block-wrap"><pre class="fix-code-block">{{ fix_entry.get("code", "") }}</pre><button type="button" class="copy-btn" onclick="copyFixCode(this)"><span class="lang-en">Copy</span><span class="lang-ro" style="display:none;">Copiaz&#259;</span></button></div></div>{% endif %}{% if disp_entry and proof_ns.lines %}<div class="proof-detail"><span class="proof-label">Measured by the tool</span><div class="proof-lines">{% for proof_line in proof_ns.lines %}<span class="proof-line">{{ proof_line }}</span>{% endfor %}</div></div>{% endif %}</details>
</div>
{% if disp_entry %}
<div class="evidence-box"><span class="evidence-label">Evidence</span><div class="img-frame evidence-frame"><img class="evidence-img" src="/shots/{{ audit_id }}/{{ disp_entry.get("image") }}" alt="Evidence" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>{% if disp_entry.get("caption") %}<p class="evidence-caption" onclick="openLightbox(this.previousElementSibling.firstElementChild.src)">{{ disp_entry.get("caption") }}</p>{% endif %}</div>
{% elif proof_ns.lines %}
<div class="evidence-box proof-slip"><span class="evidence-label">Measured by the tool</span><div class="proof-lines">{% for proof_line in proof_ns.lines %}<span class="proof-line">{{ proof_line }}</span>{% endfor %}</div></div>
{% endif %}
</div>
{% endif %}
{% endfor %}
{% for finding in reports.en.findings %}
{% if finding.severity == "SUPER_HIGH" %}{% set sev_label = "Critical" %}{% set sev_class = "critical" %}{% elif finding.severity == "MEDIUM" %}{% set sev_label = "Important" %}{% set sev_class = "important" %}{% else %}{% set sev_label = "Minor" %}{% set sev_class = "minor" %}{% endif %}
{% if sev_class == "important" %}
{% set check_name = finding.check if finding.check is defined and finding.check else "" %}
{% set fix_entry = fix_code.get(check_name) if fix_code is defined and fix_code and check_name else none %}
{% set ev_entry = evidence.get(check_name) if evidence is defined and evidence and check_name and evidence.get(check_name) else none %}
{% set card_entry = cards.get(check_name) if cards is defined and cards and check_name and cards.get(check_name) else none %}
{% set disp_entry = ev_entry if (ev_entry and ev_entry.get("image")) else (card_entry if (card_entry and card_entry.get("image")) else none) %}
{% set proof_ns = namespace(lines=[]) %}
{% if proof_by_check is defined and proof_by_check and check_name and proof_by_check.get(check_name) %}{% set proof_ns.lines = proof_by_check.get(check_name) %}{% elif finding.proof is defined and finding.proof %}{% set proof_ns.lines = finding.proof %}{% elif facts is defined and facts and facts.get("findings") and facts.get("findings") is iterable and facts.get("findings") is not string %}{% for fact_item in facts.get("findings") %}{% if fact_item is mapping and fact_item.get("proof") and (fact_item.get("check") == check_name or fact_item.get("check_name") == check_name or fact_item.get("name") == check_name) %}{% set proof_ns.lines = fact_item.get("proof") %}{% endif %}{% endfor %}{% endif %}
{% if proof_ns.lines is string %}{% set proof_ns.lines = [proof_ns.lines] %}{% endif %}
<details class="finding-compact" data-found-by="{{ finding.found_by or '' }}" id="finding-{{ check_name if check_name else finding.num }}">
<summary class="compact-row"><span class="compact-num">{{ finding.num }}</span><span class="compact-title-wrap"><span class="compact-title">{{ finding.title }}</span><span class="compact-found">{{ found_label(finding) }}</span></span><span class="compact-plain">{{ first_sentence(finding.plain) }}</span><span class="cost-chip compact-cost">Rough cost ${{ "%.2f"|format(finding.cost_low_usd) }} - ${{ "%.2f"|format(finding.cost_high_usd) }}</span></summary>
<div class="finding-item sev-{{ sev_class }}{% if disp_entry or proof_ns.lines %} has-evidence{% endif %}">
<div class="finding-num">{{ finding.num }}</div>
<div>
<div class="sev-line"><span class="sev-line-main"><span class="sev-square"></span><span class="sev-word">{{ sev_label }}</span>{% if finding.category %}<span class="finding-category">{{ finding.category }}</span>{% endif %}</span><span class="sev-line-found">{{ found_label(finding) }}</span></div>
<h3 class="finding-title">{{ finding.title }}</h3>
<p class="finding-plain">{{ finding.plain }}</p>
<div class="fix-panel"><strong>How to fix:</strong> {{ finding.fix_simple }}</div>
<div class="finding-foot"><span class="cost-chip">Rough cost ${{ "%.2f"|format(finding.cost_low_usd) }} - ${{ "%.2f"|format(finding.cost_high_usd) }}</span></div>
<details><summary>Technical detail</summary><p>{{ finding.fix_technical }}</p><p class="mono-fact">{{ finding.fact }}</p>{% if fix_entry and fix_entry.get("ok") %}<div class="fix-code-wrap"><span class="fix-code-label">Ready-to-paste fix written by Ember</span><span class="review-note">Review before use.</span><span class="fix-lang-tag">{{ fix_entry.get("language", "") }}</span><p class="fix-where">{{ fix_entry.get("where", "") }}</p><div class="fix-code-block-wrap"><pre class="fix-code-block">{{ fix_entry.get("code", "") }}</pre><button type="button" class="copy-btn" onclick="copyFixCode(this)"><span class="lang-en">Copy</span><span class="lang-ro" style="display:none;">Copiaz&#259;</span></button></div></div>{% endif %}{% if disp_entry and proof_ns.lines %}<div class="proof-detail"><span class="proof-label">Measured by the tool</span><div class="proof-lines">{% for proof_line in proof_ns.lines %}<span class="proof-line">{{ proof_line }}</span>{% endfor %}</div></div>{% endif %}</details>
</div>
{% if disp_entry %}
<div class="evidence-box"><span class="evidence-label">Evidence</span><div class="img-frame evidence-frame"><img class="evidence-img" src="/shots/{{ audit_id }}/{{ disp_entry.get("image") }}" alt="Evidence" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>{% if disp_entry.get("caption") %}<p class="evidence-caption" onclick="openLightbox(this.previousElementSibling.firstElementChild.src)">{{ disp_entry.get("caption") }}</p>{% endif %}</div>
{% elif proof_ns.lines %}
<div class="evidence-box proof-slip"><span class="evidence-label">Measured by the tool</span><div class="proof-lines">{% for proof_line in proof_ns.lines %}<span class="proof-line">{{ proof_line }}</span>{% endfor %}</div></div>
{% endif %}
</div>
</details>
{% endif %}
{% endfor %}
{% set minor_en = namespace(count=0) %}
{% for finding in reports.en.findings %}{% if finding.severity != "SUPER_HIGH" and finding.severity != "MEDIUM" %}{% set minor_en.count = minor_en.count + 1 %}{% endif %}{% endfor %}
{% if minor_en.count > 0 %}
<details class="minor-toggle"><summary>{{ minor_en.count }} minor items</summary>
{% for finding in reports.en.findings %}
{% if finding.severity == "SUPER_HIGH" %}{% set sev_label = "Critical" %}{% set sev_class = "critical" %}{% elif finding.severity == "MEDIUM" %}{% set sev_label = "Important" %}{% set sev_class = "important" %}{% else %}{% set sev_label = "Minor" %}{% set sev_class = "minor" %}{% endif %}
{% if sev_class == "minor" %}
{% set check_name = finding.check if finding.check is defined and finding.check else "" %}
{% set fix_entry = fix_code.get(check_name) if fix_code is defined and fix_code and check_name else none %}
{% set ev_entry = evidence.get(check_name) if evidence is defined and evidence and check_name and evidence.get(check_name) else none %}
{% set card_entry = cards.get(check_name) if cards is defined and cards and check_name and cards.get(check_name) else none %}
{% set disp_entry = ev_entry if (ev_entry and ev_entry.get("image")) else (card_entry if (card_entry and card_entry.get("image")) else none) %}
{% set proof_ns = namespace(lines=[]) %}
{% if proof_by_check is defined and proof_by_check and check_name and proof_by_check.get(check_name) %}{% set proof_ns.lines = proof_by_check.get(check_name) %}{% elif finding.proof is defined and finding.proof %}{% set proof_ns.lines = finding.proof %}{% elif facts is defined and facts and facts.get("findings") and facts.get("findings") is iterable and facts.get("findings") is not string %}{% for fact_item in facts.get("findings") %}{% if fact_item is mapping and fact_item.get("proof") and (fact_item.get("check") == check_name or fact_item.get("check_name") == check_name or fact_item.get("name") == check_name) %}{% set proof_ns.lines = fact_item.get("proof") %}{% endif %}{% endfor %}{% endif %}
{% if proof_ns.lines is string %}{% set proof_ns.lines = [proof_ns.lines] %}{% endif %}
<details class="finding-compact" data-found-by="{{ finding.found_by or '' }}" id="finding-{{ check_name if check_name else finding.num }}">
<summary class="compact-row"><span class="compact-num">{{ finding.num }}</span><span class="compact-title-wrap"><span class="compact-title">{{ finding.title }}</span><span class="compact-found">{{ found_label(finding) }}</span></span><span class="compact-plain">{{ first_sentence(finding.plain) }}</span><span class="cost-chip compact-cost">Rough cost ${{ "%.2f"|format(finding.cost_low_usd) }} - ${{ "%.2f"|format(finding.cost_high_usd) }}</span></summary>
<div class="finding-item sev-{{ sev_class }}{% if disp_entry or proof_ns.lines %} has-evidence{% endif %}">
<div class="finding-num">{{ finding.num }}</div>
<div>
<div class="sev-line"><span class="sev-line-main"><span class="sev-square"></span><span class="sev-word">{{ sev_label }}</span>{% if finding.category %}<span class="finding-category">{{ finding.category }}</span>{% endif %}</span><span class="sev-line-found">{{ found_label(finding) }}</span></div>
<h3 class="finding-title">{{ finding.title }}</h3>
<p class="finding-plain">{{ finding.plain }}</p>
<div class="fix-panel"><strong>How to fix:</strong> {{ finding.fix_simple }}</div>
<div class="finding-foot"><span class="cost-chip">Rough cost ${{ "%.2f"|format(finding.cost_low_usd) }} - ${{ "%.2f"|format(finding.cost_high_usd) }}</span></div>
<details><summary>Technical detail</summary><p>{{ finding.fix_technical }}</p><p class="mono-fact">{{ finding.fact }}</p>{% if fix_entry and fix_entry.get("ok") %}<div class="fix-code-wrap"><span class="fix-code-label">Ready-to-paste fix written by Ember</span><span class="review-note">Review before use.</span><span class="fix-lang-tag">{{ fix_entry.get("language", "") }}</span><p class="fix-where">{{ fix_entry.get("where", "") }}</p><div class="fix-code-block-wrap"><pre class="fix-code-block">{{ fix_entry.get("code", "") }}</pre><button type="button" class="copy-btn" onclick="copyFixCode(this)"><span class="lang-en">Copy</span><span class="lang-ro" style="display:none;">Copiaz&#259;</span></button></div></div>{% endif %}{% if disp_entry and proof_ns.lines %}<div class="proof-detail"><span class="proof-label">Measured by the tool</span><div class="proof-lines">{% for proof_line in proof_ns.lines %}<span class="proof-line">{{ proof_line }}</span>{% endfor %}</div></div>{% endif %}</details>
</div>
{% if disp_entry %}
<div class="evidence-box"><span class="evidence-label">Evidence</span><div class="img-frame evidence-frame"><img class="evidence-img" src="/shots/{{ audit_id }}/{{ disp_entry.get("image") }}" alt="Evidence" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>{% if disp_entry.get("caption") %}<p class="evidence-caption" onclick="openLightbox(this.previousElementSibling.firstElementChild.src)">{{ disp_entry.get("caption") }}</p>{% endif %}</div>
{% elif proof_ns.lines %}
<div class="evidence-box proof-slip"><span class="evidence-label">Measured by the tool</span><div class="proof-lines">{% for proof_line in proof_ns.lines %}<span class="proof-line">{{ proof_line }}</span>{% endfor %}</div></div>
{% endif %}
</div>
</details>
{% endif %}
{% endfor %}
</details>
{% endif %}
</div>
<div class="lang-ro" style="display:none;">
{% for finding in reports.ro.findings %}
{% if finding.severity == "SUPER_HIGH" %}{% set sev_label = "Critic" %}{% set sev_class = "critical" %}{% elif finding.severity == "MEDIUM" %}{% set sev_label = "Important" %}{% set sev_class = "important" %}{% else %}{% set sev_label = "Minor" %}{% set sev_class = "minor" %}{% endif %}
{% if sev_class == "critical" %}
{% set check_name = finding.check if finding.check is defined and finding.check else "" %}
{% set fix_entry = fix_code.get(check_name) if fix_code is defined and fix_code and check_name else none %}
{% set ev_entry = evidence.get(check_name) if evidence is defined and evidence and check_name and evidence.get(check_name) else none %}
{% set card_entry = cards_ro.get(check_name) if cards_ro is defined and cards_ro and check_name and cards_ro.get(check_name) and cards_ro.get(check_name).get("image") else (cards.get(check_name) if cards is defined and cards and check_name and cards.get(check_name) else none) %}
{% set disp_entry = ev_entry if (ev_entry and ev_entry.get("image")) else (card_entry if (card_entry and card_entry.get("image")) else none) %}
{% set proof_ns = namespace(lines=[]) %}
{% if proof_by_check is defined and proof_by_check and check_name and proof_by_check.get(check_name) %}{% set proof_ns.lines = proof_by_check.get(check_name) %}{% elif finding.proof is defined and finding.proof %}{% set proof_ns.lines = finding.proof %}{% elif facts is defined and facts and facts.get("findings") and facts.get("findings") is iterable and facts.get("findings") is not string %}{% for fact_item in facts.get("findings") %}{% if fact_item is mapping and fact_item.get("proof") and (fact_item.get("check") == check_name or fact_item.get("check_name") == check_name or fact_item.get("name") == check_name) %}{% set proof_ns.lines = fact_item.get("proof") %}{% endif %}{% endfor %}{% endif %}
{% if proof_ns.lines is string %}{% set proof_ns.lines = [proof_ns.lines] %}{% endif %}
<div class="finding-item sev-{{ sev_class }}{% if disp_entry or proof_ns.lines %} has-evidence{% endif %}" data-found-by="{{ finding.found_by or '' }}" id="finding-ro-{{ check_name if check_name else finding.num }}">
<div class="finding-num">{{ finding.num if finding.num is defined and finding.num else loop.index }}</div>
<div>
<div class="sev-line"><span class="sev-line-main"><span class="sev-square"></span><span class="sev-word">{{ sev_label }}</span>{% if finding.category %}<span class="finding-category">{{ translations_ro.get(finding.category, finding.category) if translations_ro else finding.category }}</span>{% endif %}</span><span class="sev-line-found">{{ found_label(finding) }}</span></div>
<h3 class="finding-title">{{ finding.title }}</h3>
<p class="finding-plain">{{ finding.plain }}</p>
<div class="fix-panel"><strong>Cum se remediaz&#259;:</strong> {{ finding.fix_simple }}</div>
<div class="finding-foot"><span class="cost-chip">Cost aproximativ ${{ "%.2f"|format(finding.cost_low_usd) }} - ${{ "%.2f"|format(finding.cost_high_usd) }}</span></div>
<details><summary>Detaliu tehnic</summary><p>{{ finding.fix_technical }}</p><p class="mono-fact">{{ translations_ro.get(finding.fact, finding.fact) if translations_ro else finding.fact }}</p>{% if fix_entry and fix_entry.get("ok") %}<div class="fix-code-wrap"><span class="fix-code-label">Remediere gata de lipit, scris&#259; de Ember</span><span class="review-note">Revizuie&#351;te-l &#238;nainte de a-l folosi.</span><span class="fix-lang-tag">{{ translations_ro.get(fix_entry.get("language", ""), fix_entry.get("language", "")) if translations_ro else fix_entry.get("language", "") }}</span><p class="fix-where">{{ translations_ro.get(fix_entry.get("where", ""), fix_entry.get("where", "")) if translations_ro else fix_entry.get("where", "") }}</p><div class="fix-code-block-wrap"><pre class="fix-code-block">{{ fix_entry.get("code", "") }}</pre><button type="button" class="copy-btn" onclick="copyFixCode(this)"><span class="lang-en">Copy</span><span class="lang-ro" style="display:none;">Copiaz&#259;</span></button></div></div>{% endif %}{% if disp_entry and proof_ns.lines %}<div class="proof-detail"><span class="proof-label">M&#259;surat de instrument</span><div class="proof-lines">{% for proof_line in proof_ns.lines %}<span class="proof-line">{{ translations_ro.get(proof_line, proof_line) if translations_ro else proof_line }}</span>{% endfor %}</div></div>{% endif %}</details>
</div>
{% if disp_entry %}
<div class="evidence-box"><span class="evidence-label">Dovad&#259;</span><div class="img-frame evidence-frame"><img class="evidence-img" src="/shots/{{ audit_id }}/{{ disp_entry.get("image") }}" alt="Dovad&#259;" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>{% if disp_entry.get("caption") %}<p class="evidence-caption" onclick="openLightbox(this.previousElementSibling.firstElementChild.src)">{{ translations_ro.get(disp_entry.get("caption"), disp_entry.get("caption")) if translations_ro else disp_entry.get("caption") }}</p>{% endif %}</div>
{% elif proof_ns.lines %}
<div class="evidence-box proof-slip"><span class="evidence-label">M&#259;surat de instrument</span><div class="proof-lines">{% for proof_line in proof_ns.lines %}<span class="proof-line">{{ translations_ro.get(proof_line, proof_line) if translations_ro else proof_line }}</span>{% endfor %}</div></div>
{% endif %}
</div>
{% endif %}
{% endfor %}
{% for finding in reports.ro.findings %}
{% if finding.severity == "SUPER_HIGH" %}{% set sev_label = "Critic" %}{% set sev_class = "critical" %}{% elif finding.severity == "MEDIUM" %}{% set sev_label = "Important" %}{% set sev_class = "important" %}{% else %}{% set sev_label = "Minor" %}{% set sev_class = "minor" %}{% endif %}
{% if sev_class == "important" %}
{% set check_name = finding.check if finding.check is defined and finding.check else "" %}
{% set fix_entry = fix_code.get(check_name) if fix_code is defined and fix_code and check_name else none %}
{% set ev_entry = evidence.get(check_name) if evidence is defined and evidence and check_name and evidence.get(check_name) else none %}
{% set card_entry = cards_ro.get(check_name) if cards_ro is defined and cards_ro and check_name and cards_ro.get(check_name) and cards_ro.get(check_name).get("image") else (cards.get(check_name) if cards is defined and cards and check_name and cards.get(check_name) else none) %}
{% set disp_entry = ev_entry if (ev_entry and ev_entry.get("image")) else (card_entry if (card_entry and card_entry.get("image")) else none) %}
{% set proof_ns = namespace(lines=[]) %}
{% if proof_by_check is defined and proof_by_check and check_name and proof_by_check.get(check_name) %}{% set proof_ns.lines = proof_by_check.get(check_name) %}{% elif finding.proof is defined and finding.proof %}{% set proof_ns.lines = finding.proof %}{% elif facts is defined and facts and facts.get("findings") and facts.get("findings") is iterable and facts.get("findings") is not string %}{% for fact_item in facts.get("findings") %}{% if fact_item is mapping and fact_item.get("proof") and (fact_item.get("check") == check_name or fact_item.get("check_name") == check_name or fact_item.get("name") == check_name) %}{% set proof_ns.lines = fact_item.get("proof") %}{% endif %}{% endfor %}{% endif %}
{% if proof_ns.lines is string %}{% set proof_ns.lines = [proof_ns.lines] %}{% endif %}
<details class="finding-compact" data-found-by="{{ finding.found_by or '' }}" id="finding-ro-{{ check_name if check_name else finding.num }}">
<summary class="compact-row"><span class="compact-num">{{ finding.num }}</span><span class="compact-title-wrap"><span class="compact-title">{{ finding.title }}</span><span class="compact-found">{{ found_label(finding) }}</span></span><span class="compact-plain">{{ first_sentence(finding.plain) }}</span><span class="cost-chip compact-cost">Cost aproximativ ${{ "%.2f"|format(finding.cost_low_usd) }} - ${{ "%.2f"|format(finding.cost_high_usd) }}</span></summary>
<div class="finding-item sev-{{ sev_class }}{% if disp_entry or proof_ns.lines %} has-evidence{% endif %}">
<div class="finding-num">{{ finding.num }}</div>
<div>
<div class="sev-line"><span class="sev-line-main"><span class="sev-square"></span><span class="sev-word">{{ sev_label }}</span>{% if finding.category %}<span class="finding-category">{{ translations_ro.get(finding.category, finding.category) if translations_ro else finding.category }}</span>{% endif %}</span><span class="sev-line-found">{{ found_label(finding) }}</span></div>
<h3 class="finding-title">{{ finding.title }}</h3>
<p class="finding-plain">{{ finding.plain }}</p>
<div class="fix-panel"><strong>Cum se remediaz&#259;:</strong> {{ finding.fix_simple }}</div>
<div class="finding-foot"><span class="cost-chip">Cost aproximativ ${{ "%.2f"|format(finding.cost_low_usd) }} - ${{ "%.2f"|format(finding.cost_high_usd) }}</span></div>
<details><summary>Detaliu tehnic</summary><p>{{ finding.fix_technical }}</p><p class="mono-fact">{{ translations_ro.get(finding.fact, finding.fact) if translations_ro else finding.fact }}</p>{% if fix_entry and fix_entry.get("ok") %}<div class="fix-code-wrap"><span class="fix-code-label">Remediere gata de lipit, scris&#259; de Ember</span><span class="review-note">Revizuie&#351;te-l &#238;nainte de a-l folosi.</span><span class="fix-lang-tag">{{ translations_ro.get(fix_entry.get("language", ""), fix_entry.get("language", "")) if translations_ro else fix_entry.get("language", "") }}</span><p class="fix-where">{{ translations_ro.get(fix_entry.get("where", ""), fix_entry.get("where", "")) if translations_ro else fix_entry.get("where", "") }}</p><div class="fix-code-block-wrap"><pre class="fix-code-block">{{ fix_entry.get("code", "") }}</pre><button type="button" class="copy-btn" onclick="copyFixCode(this)"><span class="lang-en">Copy</span><span class="lang-ro" style="display:none;">Copiaz&#259;</span></button></div></div>{% endif %}{% if disp_entry and proof_ns.lines %}<div class="proof-detail"><span class="proof-label">M&#259;surat de instrument</span><div class="proof-lines">{% for proof_line in proof_ns.lines %}<span class="proof-line">{{ translations_ro.get(proof_line, proof_line) if translations_ro else proof_line }}</span>{% endfor %}</div></div>{% endif %}</details>
</div>
{% if disp_entry %}
<div class="evidence-box"><span class="evidence-label">Dovad&#259;</span><div class="img-frame evidence-frame"><img class="evidence-img" src="/shots/{{ audit_id }}/{{ disp_entry.get("image") }}" alt="Dovad&#259;" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>{% if disp_entry.get("caption") %}<p class="evidence-caption" onclick="openLightbox(this.previousElementSibling.firstElementChild.src)">{{ translations_ro.get(disp_entry.get("caption"), disp_entry.get("caption")) if translations_ro else disp_entry.get("caption") }}</p>{% endif %}</div>
{% elif proof_ns.lines %}
<div class="evidence-box proof-slip"><span class="evidence-label">M&#259;surat de instrument</span><div class="proof-lines">{% for proof_line in proof_ns.lines %}<span class="proof-line">{{ translations_ro.get(proof_line, proof_line) if translations_ro else proof_line }}</span>{% endfor %}</div></div>
{% endif %}
</div>
</details>
{% endif %}
{% endfor %}
{% set minor_ro = namespace(count=0) %}
{% for finding in reports.ro.findings %}{% if finding.severity != "SUPER_HIGH" and finding.severity != "MEDIUM" %}{% set minor_ro.count = minor_ro.count + 1 %}{% endif %}{% endfor %}
{% if minor_ro.count > 0 %}
<details class="minor-toggle"><summary>{{ minor_ro.count }} elemente minore</summary>
{% for finding in reports.ro.findings %}
{% if finding.severity == "SUPER_HIGH" %}{% set sev_label = "Critic" %}{% set sev_class = "critical" %}{% elif finding.severity == "MEDIUM" %}{% set sev_label = "Important" %}{% set sev_class = "important" %}{% else %}{% set sev_label = "Minor" %}{% set sev_class = "minor" %}{% endif %}
{% if sev_class == "minor" %}
{% set check_name = finding.check if finding.check is defined and finding.check else "" %}
{% set fix_entry = fix_code.get(check_name) if fix_code is defined and fix_code and check_name else none %}
{% set ev_entry = evidence.get(check_name) if evidence is defined and evidence and check_name and evidence.get(check_name) else none %}
{% set card_entry = cards_ro.get(check_name) if cards_ro is defined and cards_ro and check_name and cards_ro.get(check_name) and cards_ro.get(check_name).get("image") else (cards.get(check_name) if cards is defined and cards and check_name and cards.get(check_name) else none) %}
{% set disp_entry = ev_entry if (ev_entry and ev_entry.get("image")) else (card_entry if (card_entry and card_entry.get("image")) else none) %}
{% set proof_ns = namespace(lines=[]) %}
{% if proof_by_check is defined and proof_by_check and check_name and proof_by_check.get(check_name) %}{% set proof_ns.lines = proof_by_check.get(check_name) %}{% elif finding.proof is defined and finding.proof %}{% set proof_ns.lines = finding.proof %}{% elif facts is defined and facts and facts.get("findings") and facts.get("findings") is iterable and facts.get("findings") is not string %}{% for fact_item in facts.get("findings") %}{% if fact_item is mapping and fact_item.get("proof") and (fact_item.get("check") == check_name or fact_item.get("check_name") == check_name or fact_item.get("name") == check_name) %}{% set proof_ns.lines = fact_item.get("proof") %}{% endif %}{% endfor %}{% endif %}
{% if proof_ns.lines is string %}{% set proof_ns.lines = [proof_ns.lines] %}{% endif %}
<details class="finding-compact" data-found-by="{{ finding.found_by or '' }}" id="finding-ro-{{ check_name if check_name else finding.num }}">
<summary class="compact-row"><span class="compact-num">{{ finding.num }}</span><span class="compact-title-wrap"><span class="compact-title">{{ finding.title }}</span><span class="compact-found">{{ found_label(finding) }}</span></span><span class="compact-plain">{{ first_sentence(finding.plain) }}</span><span class="cost-chip compact-cost">Cost aproximativ ${{ "%.2f"|format(finding.cost_low_usd) }} - ${{ "%.2f"|format(finding.cost_high_usd) }}</span></summary>
<div class="finding-item sev-{{ sev_class }}{% if disp_entry or proof_ns.lines %} has-evidence{% endif %}">
<div class="finding-num">{{ finding.num }}</div>
<div>
<div class="sev-line"><span class="sev-line-main"><span class="sev-square"></span><span class="sev-word">{{ sev_label }}</span>{% if finding.category %}<span class="finding-category">{{ translations_ro.get(finding.category, finding.category) if translations_ro else finding.category }}</span>{% endif %}</span><span class="sev-line-found">{{ found_label(finding) }}</span></div>
<h3 class="finding-title">{{ finding.title }}</h3>
<p class="finding-plain">{{ finding.plain }}</p>
<div class="fix-panel"><strong>Cum se remediaz&#259;:</strong> {{ finding.fix_simple }}</div>
<div class="finding-foot"><span class="cost-chip">Cost aproximativ ${{ "%.2f"|format(finding.cost_low_usd) }} - ${{ "%.2f"|format(finding.cost_high_usd) }}</span></div>
<details><summary>Detaliu tehnic</summary><p>{{ finding.fix_technical }}</p><p class="mono-fact">{{ translations_ro.get(finding.fact, finding.fact) if translations_ro else finding.fact }}</p>{% if fix_entry and fix_entry.get("ok") %}<div class="fix-code-wrap"><span class="fix-code-label">Remediere gata de lipit, scris&#259; de Ember</span><span class="review-note">Revizuie&#351;te-l &#238;nainte de a-l folosi.</span><span class="fix-lang-tag">{{ translations_ro.get(fix_entry.get("language", ""), fix_entry.get("language", "")) if translations_ro else fix_entry.get("language", "") }}</span><p class="fix-where">{{ translations_ro.get(fix_entry.get("where", ""), fix_entry.get("where", "")) if translations_ro else fix_entry.get("where", "") }}</p><div class="fix-code-block-wrap"><pre class="fix-code-block">{{ fix_entry.get("code", "") }}</pre><button type="button" class="copy-btn" onclick="copyFixCode(this)"><span class="lang-en">Copy</span><span class="lang-ro" style="display:none;">Copiaz&#259;</span></button></div></div>{% endif %}{% if disp_entry and proof_ns.lines %}<div class="proof-detail"><span class="proof-label">M&#259;surat de instrument</span><div class="proof-lines">{% for proof_line in proof_ns.lines %}<span class="proof-line">{{ translations_ro.get(proof_line, proof_line) if translations_ro else proof_line }}</span>{% endfor %}</div></div>{% endif %}</details>
</div>
{% if disp_entry %}
<div class="evidence-box"><span class="evidence-label">Dovad&#259;</span><div class="img-frame evidence-frame"><img class="evidence-img" src="/shots/{{ audit_id }}/{{ disp_entry.get("image") }}" alt="Dovad&#259;" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>{% if disp_entry.get("caption") %}<p class="evidence-caption" onclick="openLightbox(this.previousElementSibling.firstElementChild.src)">{{ translations_ro.get(disp_entry.get("caption"), disp_entry.get("caption")) if translations_ro else disp_entry.get("caption") }}</p>{% endif %}</div>
{% elif proof_ns.lines %}
<div class="evidence-box proof-slip"><span class="evidence-label">M&#259;surat de instrument</span><div class="proof-lines">{% for proof_line in proof_ns.lines %}<span class="proof-line">{{ translations_ro.get(proof_line, proof_line) if translations_ro else proof_line }}</span>{% endfor %}</div></div>
{% endif %}
</div>
</details>
{% endif %}
{% endfor %}
</details>
{% endif %}
</div>
</section>
<section class="cost-section">
<div class="section-label"><span class="lang-en">What it would cost</span><span class="lang-ro" style="display:none;">C&#226;t ar costa</span></div>
<h2 class="section-title"><span class="lang-en">Keep, repair or rebuild</span><span class="lang-ro" style="display:none;">P&#259;streaz&#259;, repar&#259; sau reface</span></h2>
<div class="lang-en">
<div class="rec-layout">
{% set rec_en = facts.recommendation | string | upper %}
{% if rec_en == "KEEP" %}<span class="rec-badge rec-keep">KEEP AS IS</span>{% elif rec_en == "REBUILD" %}<span class="rec-badge rec-rebuild">{{ rec_en }}</span>{% elif rec_en == "REPAIR" %}<span class="rec-badge rec-repair">{{ rec_en }}</span>{% else %}<span class="rec-badge rec-repair">{{ rec_en }}</span>{% endif %}
<div class="estimate-ledger">
<div class="estimate-row"><span class="estimate-label">{% if rec_en == "KEEP" %}Tidying up the minor items{% else %}Repair estimate{% endif %}</span><span class="estimate-value">${{ "%.2f"|format(facts.repair_total_low_usd) }} - ${{ "%.2f"|format(facts.repair_total_high_usd) }}</span></div>
<div class="estimate-row"><span class="estimate-label">Rebuild estimate</span><span class="estimate-value">${{ "%.2f"|format(facts.rebuild_low_usd) }} - ${{ "%.2f"|format(facts.rebuild_high_usd) }}</span></div>
</div>
</div>
<p class="rec-explain">{{ reports.en.repair_or_rebuild }}</p>
</div>
<div class="lang-ro" style="display:none;">
<div class="rec-layout">
{% set rec_ro = facts.recommendation | string | upper %}
{% if rec_ro == "KEEP" %}<span class="rec-badge rec-keep">P&#258;STREAZ&#258;</span>{% elif rec_ro == "REBUILD" %}<span class="rec-badge rec-rebuild">REF&#258;</span>{% elif rec_ro == "REPAIR" %}<span class="rec-badge rec-repair">REPAR&#258;</span>{% else %}<span class="rec-badge rec-repair">{{ rec_ro }}</span>{% endif %}
<div class="estimate-ledger">
<div class="estimate-row"><span class="estimate-label">{% if rec_ro == "KEEP" %}Aranjeaz&#259; elementele minore{% else %}Estimare de repara&#355;ie{% endif %}</span><span class="estimate-value">${{ "%.2f"|format(facts.repair_total_low_usd) }} - ${{ "%.2f"|format(facts.repair_total_high_usd) }}</span></div>
<div class="estimate-row"><span class="estimate-label">Estimare de reconstruc&#355;ie</span><span class="estimate-value">${{ "%.2f"|format(facts.rebuild_low_usd) }} - ${{ "%.2f"|format(facts.rebuild_high_usd) }}</span></div>
</div>
</div>
<p class="rec-explain">{{ reports.ro.repair_or_rebuild }}</p>
</div>
</section>
<section class="priority-section">
<div class="section-label"><span class="lang-en">Priority</span><span class="lang-ro" style="display:none;">Prioritate</span></div>
<h2 class="section-title"><span class="lang-en">Fix this first</span><span class="lang-ro" style="display:none;">Remediaz&#259; asta mai &#238;nt&#226;i</span></h2>
<div class="lang-en"><div class="first-fix"><p>{{ reports.en.first_fix }}</p></div></div>
<div class="lang-ro" style="display:none;"><div class="first-fix"><p>{{ reports.ro.first_fix }}</p></div></div>
</section>
<section class="tested-section">
<div class="section-label"><span class="lang-en">How Ember tested this site</span><span class="lang-ro" style="display:none;">Cum a testat Ember acest site</span></div>
<h2 class="section-title"><span class="lang-en">How Ember tested this site</span><span class="lang-ro" style="display:none;">Cum a testat Ember acest site</span></h2>
{% if more_pages and more_pages.get("pages") %}
<details class="tested-details"><summary class="tested-summary"><span class="tested-summary-title"><span class="lang-en">Inner pages</span><span class="lang-ro" style="display:none;">Pagini interne</span></span><span class="tested-summary-text"><span class="lang-en">{{ more_pages.get("links_found", 0) }} links found, {{ more_pages.get("pages") | length }} pages chosen to inspect. Ember chose them and read them like a customer.</span><span class="lang-ro" style="display:none;">{{ more_pages.get("links_found", 0) }} linkuri g&#259;site, {{ more_pages.get("pages") | length }} pagini alese pentru inspec&#355;ie. Ember le-a ales &#351;i le-a citit ca un client.</span></span></summary>
<div class="section-label"><span class="lang-en">One continuous session</span><span class="lang-ro" style="display:none;">O sesiune continu&#259;</span></div>
<h2 class="section-title"><span class="lang-en">Ember explored the site, remembering what it saw</span><span class="lang-ro" style="display:none;">Ember a explorat site-ul &#355;in&#226;nd minte ce a v&#259;zut</span></h2>
<p class="mono explored-line"><span class="lang-en">{{ exploration.get("pages_opened") if exploration and exploration.get("pages_opened") else more_pages.get("pages")|length }} pages opened, with the goal:</span><span class="lang-ro" style="display:none;">{{ exploration.get("pages_opened") if exploration and exploration.get("pages_opened") else more_pages.get("pages")|length }} pagini deschise, cu obiectivul:</span> <span class="lang-en">{{ site_profile.get("visitor_goal", "") if site_profile else "" }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(site_profile.get("visitor_goal", ""), site_profile.get("visitor_goal", "")) if (translations_ro and site_profile) else (site_profile.get("visitor_goal", "") if site_profile else "") }}</span></p>
{% if exploration and exploration.get("ledger") %}
<div class="learned-block">
<div class="row-title"><span class="lang-en">What Ember learned as it went</span><span class="lang-ro" style="display:none;">Ce a &#238;nv&#259;&#355;at Ember &#238;n timpul turului</span></div>
<div class="showall-wrap">
<ol class="ledger-list">
{% for sentence in exploration.get("ledger")[:6] %}<li><span class="lang-en">{{ sentence }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(sentence, sentence) if translations_ro else sentence }}</span></li>{% endfor %}
</ol>
{% if exploration.get("ledger")|length > 6 %}<div class="showall-extra" style="display:none;"><ol class="ledger-list" start="7">{% for sentence in exploration.get("ledger")[6:] %}<li><span class="lang-en">{{ sentence }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(sentence, sentence) if translations_ro else sentence }}</span></li>{% endfor %}</ol></div><button type="button" class="show-all-btn" onclick="toggleShowAll(this)"><span class="lang-en">Show all</span><span class="lang-ro" style="display:none;">Arat&#259; tot</span></button>{% endif %}
</div>
</div>
{% endif %}
{% if exploration and exploration.get("withdrawn") %}
<div class="withdrawn-block">
<div class="row-title"><span class="lang-en">Remarks Ember withdrew</span><span class="lang-ro" style="display:none;">Comentarii pe care Ember le-a retras</span></div>
{% for withdrawn_item in exploration.get("withdrawn") %}
<p class="withdrawn-line"><span class="withdrawn-remark"><span class="lang-en">{{ withdrawn_item.get("remark", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(withdrawn_item.get("remark", ""), withdrawn_item.get("remark", "")) if translations_ro else withdrawn_item.get("remark", "") }}</span></span> <span class="lang-en">answered by</span><span class="lang-ro" style="display:none;">r&#259;spuns de</span> <span class="mono"><span class="lang-en">{{ withdrawn_item.get("answered_by", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(withdrawn_item.get("answered_by", ""), withdrawn_item.get("answered_by", "")) if translations_ro else withdrawn_item.get("answered_by", "") }}</span></span></p>
{% endfor %}
</div>
{% endif %}
{% for page in more_pages.get("pages") %}
{% set not_judged = (page.get("judged", True) == False) %}
<div class="more-page-row">
{% if page.get("image") %}<div class="img-frame more-page-frame{% if not_judged %} muted-frame muted{% endif %}"><img class="more-page-img" src="/shots/{{ audit_id }}/{{ page.get("image") }}" alt="Inner page screenshot" data-alt-en="Inner page screenshot" data-alt-ro="Captur&#259; de ecran pagin&#259; intern&#259;" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>{% endif %}
<div>
<div class="mono more-page-url">{{ page.get("url", "") }}</div>
<p class="more-page-why"><span class="lang-en">Why Ember chose it:</span><span class="lang-ro" style="display:none;">De ce a ales-o Ember:</span> <em><span class="lang-en">{{ page.get("reason", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(page.get("reason", ""), page.get("reason", "")) if translations_ro else page.get("reason", "") }}</span></em></p>
{% if not_judged %}
<div class="more-page-meta"><span class="not-judged-note"><span class="lang-en">Could not be opened{{ (" " ~ page.get("not_judged_reason", "")) if page.get("not_judged_reason") else "" }}</span><span class="lang-ro" style="display:none;">No se pudo abrir{{ (" " ~ (translations_ro.get(page.get("not_judged_reason", ""), page.get("not_judged_reason", "")) if translations_ro else page.get("not_judged_reason", ""))) if page.get("not_judged_reason") else "" }}</span></span></div>
{% else %}
<div class="more-page-meta"><span class="mono more-page-score">{{ page.get("quality_score", 0) }}/10</span>{% if page.get("looks_broken") %}<span class="broken-badge"><span class="lang-en">LOOKS BROKEN</span><span class="lang-ro" style="display:none;">ARAT&#258; STRICAT</span></span>{% endif %}{% if page.get("http_status", 0) >= 400 %}<span class="broken-badge"><span class="lang-en">HTTP {{ page.get("http_status", 0) }} ERROR</span><span class="lang-ro" style="display:none;">ERROR HTTP {{ page.get("http_status", 0) }}</span></span>{% endif %}{% if page.get("horizontal_overflow") %}<span class="broken-badge"><span class="lang-en">HORIZONTAL OVERFLOW - PAGE SCROLLS SIDEWAYS</span><span class="lang-ro" style="display:none;">DEP&#258;&#350;IRE ORIZONTAL&#258; - PAGINA SE DERULEAZ&#258; LATERAL</span></span>{% endif %}</div>
{% endif %}
<p class="first-impression"><span class="lang-en">{{ page.get("first_impression", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(page.get("first_impression", ""), page.get("first_impression", "")) if translations_ro else page.get("first_impression", "") }}</span></p>
{% if page.get("search_description_present") is not none %}<p class="mono more-page-meta"><span class="lang-en">Search description: {{ "yes" if page.get("search_description_present") else "missing" }}</span><span class="lang-ro" style="display:none;">Descriere pentru căutare: {{ "da" if page.get("search_description_present") else "lipsește" }}</span></p>{% endif %}
{% if page.get("main_headings_count") is not none %}<p class="mono more-page-meta"><span class="lang-en">Main headings: {{ page.get("main_headings_count") }}</span><span class="lang-ro" style="display:none;">Titluri principale: {{ page.get("main_headings_count") }}</span></p>{% endif %}
{% if page.get("content_issues") %}<ul class="issue-list content-issues-list">{% for content_issue in page.get("content_issues") %}<li class="issue-item content-issue-item">{% if content_issue.get("quote", "") | trim %}<code class="mono">"<span class="lang-en">{{ content_issue.get("quote", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(content_issue.get("quote", ""), content_issue.get("quote", "")) if translations_ro else content_issue.get("quote", "") }}</span>"</code> {% endif %}<span class="content-issue-problem"><span class="lang-en">{{ content_issue.get("problem", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(content_issue.get("problem", ""), content_issue.get("problem", "")) if translations_ro else content_issue.get("problem", "") }}</span></span></li>{% endfor %}</ul>{% endif %}
<details class="issues-details"><summary><span class="lang-en">{{ page.get("issues") | length }} issues Ember saw</span><span class="lang-ro" style="display:none;">{{ page.get("issues") | length }} probleme v&#259;zute de Ember</span></summary>
<ul class="issue-list">{% for issue in page.get("issues") %}{% set issue_blob = (((issue.what or "") ~ " " ~ (issue.where or "")) | lower) %}{% if issue.severity == "SUPER_HIGH" %}{% set issue_label = "Critical" %}{% if "missing" in issue_blob or "no contact" in issue_blob or "lack" in issue_blob or "absent" in issue_blob or "without" in issue_blob or "not present" in issue_blob or "not found" in issue_blob or "no " in issue_blob %}{% set issue_class = "minor" %}{% else %}{% set issue_class = "important" %}{% endif %}{% elif issue.severity == "MEDIUM" %}{% set issue_label = "Important" %}{% if "missing" in issue_blob or "no contact" in issue_blob or "lack" in issue_blob or "absent" in issue_blob or "without" in issue_blob or "not present" in issue_blob or "not found" in issue_blob or "no " in issue_blob %}{% set issue_class = "minor" %}{% else %}{% set issue_class = "important" %}{% endif %}{% else %}{% set issue_label = "Minor" %}{% set issue_class = "minor" %}{% endif %}{% set issue_label_ro = "Critic" if issue_label == "Critical" else ("Important" if issue_label == "Important" else "Minor") %}<li class="issue-item"><span class="sev-dot dot-{{ issue_class }}"></span><span><span class="issue-sev"><span class="lang-en">{{ issue_label }}</span><span class="lang-ro" style="display:none;">{{ issue_label_ro }}</span></span> <span class="lang-en">{{ issue.what }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(issue.what, issue.what) if translations_ro else issue.what }}</span><span class="issue-where"><span class="lang-en">{{ issue.where }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(issue.where, issue.where) if translations_ro else issue.where }}</span></span></span></li>{% endfor %}</ul>
</details>
</div>
</div>
{% endfor %}
</details>
{% endif %}
{% if catalog and catalog.get("found") %}
<details class="tested-details"><summary class="tested-summary"><span class="tested-summary-title"><span class="lang-en">The whole catalog</span><span class="lang-ro" style="display:none;">Tot catalogul</span></span><span class="tested-summary-text"><span class="lang-en">{{ catalog.get("products_read", 0) }} listings read. Every listing was read by Ember in parallel.</span><span class="lang-ro" style="display:none;">{{ catalog.get("products_read", 0) }} anun&#355;uri citite. Ember a citit fiecare anun&#355; &#238;n paralel.</span></span></summary>
<div class="section-label"><span class="lang-en">The whole catalog</span><span class="lang-ro" style="display:none;">Tot catalogul</span></div>
<h2 class="section-title"><span class="lang-en">Ember read every listing</span><span class="lang-ro" style="display:none;">Ember a citit fiecare anun&#355;</span></h2>
<div class="stats-grid">
<div class="stat-tile"><div class="stat-num">{{ catalog.get("products_read", 0) }}</div><div class="stat-label"><span class="lang-en">Listings read</span><span class="lang-ro" style="display:none;">Anun&#355;uri citite</span></div></div>
<div class="stat-tile"><div class="stat-num">{{ catalog.get("not_goods_for_sale", 0) }}</div><div class="stat-label"><span class="lang-en">Listings that are not goods for sale</span><span class="lang-ro" style="display:none;">Anun&#355;uri care nu sunt produse de v&#226;nzare</span></div></div>
<div class="stat-tile"><div class="stat-num">{{ catalog.get("not_purchasable", 0) }}</div><div class="stat-label"><span class="lang-en">Listings that cannot be bought</span><span class="lang-ro" style="display:none;">Anun&#355;uri care nu pot fi cump&#259;rate</span></div></div>
<div class="stat-tile"><div class="stat-num">{{ catalog.get("thin_or_empty", 0) }}</div><div class="stat-label"><span class="lang-en">Listings with thin or empty descriptions</span><span class="lang-ro" style="display:none;">Anun&#355;uri cu descrieri scurte sau goale</span></div></div>
</div>
<p class="catalog-batches mono"><span class="lang-en">Read in {{ catalog.get("batches", 0) }} parallel batches by Muse Ember{% if catalog.get("truncated") %} (reading stopped early){% endif %}</span><span class="lang-ro" style="display:none;">Citit &#238;n {{ catalog.get("batches", 0) }} loturi &#238;n paralel de Muse Ember{% if catalog.get("truncated") %} (citirea s-a oprit mai devreme){% endif %}</span></p>
{% if catalog.get("flags") %}
<div class="showall-wrap">
<div>
{% for flag in catalog.get("flags")[:5] %}
<div class="catalog-flag-row">
<span class="catalog-kind"><span class="lang-en">{{ flag.get("kind_label", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(flag.get("kind_label", ""), flag.get("kind_label", "")) if translations_ro else flag.get("kind_label", "") }}</span></span>
<p>{% if flag.get("sensitive") %}<span class="catalog-withheld"><span class="lang-en">withheld</span><span class="lang-ro" style="display:none;">omise</span></span>{% else %}<span class="catalog-title"><span class="lang-en">{{ flag.get("title", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(flag.get("title", ""), flag.get("title", "")) if translations_ro else flag.get("title", "") }}</span></span>{% endif %} <span class="catalog-price mono">{{ flag.get("price", "") }}</span> {% if flag.get("purchasable") %}<span class="catalog-can-buy"><span class="lang-en">can be bought</span><span class="lang-ro" style="display:none;">se poate cump&#259;ra</span></span>{% endif %}</p>
<p>{% if flag.get("sensitive") %}<span class="catalog-withheld"><span class="lang-en">withheld</span><span class="lang-ro" style="display:none;">omise</span></span>{% else %}<span class="catalog-reason"><span class="lang-en">{{ flag.get("reason", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(flag.get("reason", ""), flag.get("reason", "")) if translations_ro else flag.get("reason", "") }}</span></span>{% endif %}</p>
</div>
{% endfor %}
</div>
{% if catalog.get("flags")|length > 5 %}<div class="showall-extra" style="display:none;">{% for flag in catalog.get("flags")[5:] %}<div class="catalog-flag-row"><span class="catalog-kind"><span class="lang-en">{{ flag.get("kind_label", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(flag.get("kind_label", ""), flag.get("kind_label", "")) if translations_ro else flag.get("kind_label", "") }}</span></span><p>{% if flag.get("sensitive") %}<span class="catalog-withheld"><span class="lang-en">withheld</span><span class="lang-ro" style="display:none;">omise</span></span>{% else %}<span class="catalog-title"><span class="lang-en">{{ flag.get("title", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(flag.get("title", ""), flag.get("title", "")) if translations_ro else flag.get("title", "") }}</span></span>{% endif %} <span class="catalog-price mono">{{ flag.get("price", "") }}</span> {% if flag.get("purchasable") %}<span class="catalog-can-buy"><span class="lang-en">can be bought</span><span class="lang-ro" style="display:none;">se poate cump&#259;ra</span></span>{% endif %}</p><p>{% if flag.get("sensitive") %}<span class="catalog-withheld"><span class="lang-en">withheld</span><span class="lang-ro" style="display:none;">omise</span></span>{% else %}<span class="catalog-reason"><span class="lang-en">{{ flag.get("reason", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(flag.get("reason", ""), flag.get("reason", "")) if translations_ro else flag.get("reason", "") }}</span></span>{% endif %}</p></div>{% endfor %}</div><button type="button" class="show-all-btn" onclick="toggleShowAll(this)"><span class="lang-en">Show all</span><span class="lang-ro" style="display:none;">Arat&#259; tot</span></button>{% endif %}
</div>
{% endif %}
</details>
{% endif %}
{% if facts.visual %}
<details class="tested-details"><summary class="tested-summary"><span class="tested-summary-title"><span class="lang-en">How it looks to a customer</span><span class="lang-ro" style="display:none;">Cum arat&#259; pentru un client</span></span><span class="tested-summary-text"><span class="lang-en">Phone and computer screenshots with scores. Ember looked at each screen as a customer would.</span><span class="lang-ro" style="display:none;">Capturi de ecran pe telefon &#351;i computer, cu scoruri. Ember a privit fiecare ecran a&#351;a cum ar face un client.</span></span></summary>
<div class="section-label"><span class="lang-en">Visual review</span><span class="lang-ro" style="display:none;">Revizuire vizual&#259;</span></div>
<h2 class="section-title"><span class="lang-en">How it looks to a customer</span><span class="lang-ro" style="display:none;">Cum arat&#259; pentru un client</span></h2>
<div class="exhibits-grid">
{% for item in facts.visual %}
{% if "390" in item.name or "1366" in item.name or item.width == 390 or item.width == 1366 or item.width == "390" or item.width == "1366" %}
{% set is_phone = ("390" in item.name or item.width == 390 or item.width == "390") %}
{% set is_desktop = ("1366" in item.name or item.width == 1366 or item.width == "1366") %}
<div class="shot{% if is_phone %} shot-phone{% endif %}{% if is_desktop %} shot-desktop{% endif %}">
<div class="img-frame{% if is_phone %} exhibit-frame-phone{% endif %}{% if is_desktop %} exhibit-frame-desktop{% endif %}"><img class="shot-img" src="/shots/{{ audit_id }}/{{ item.name }}.png" alt="{{ item.name }}" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>
{% if "390" in item.name or item.width == 390 or item.width == "390" %}<div class="shot-caption"><span class="lang-en">On a phone</span><span class="lang-ro" style="display:none;">Pe un telefon</span></div>{% elif "1366" in item.name or item.width == 1366 or item.width == "1366" %}<div class="shot-caption"><span class="lang-en">On a computer</span><span class="lang-ro" style="display:none;">Pe un computer</span></div>{% else %}<div class="shot-caption">{{ item.name | replace("_", " ") | replace("x", " x ") | capitalize }}</div>{% endif %}
<div class="shot-meta"><span class="shot-score">{{ item.quality_score }}/10</span>{% if item.looks_broken %}<span class="broken-badge"><span class="lang-en">LOOKS BROKEN</span><span class="lang-ro" style="display:none;">ARAT&#258; STRICAT</span></span>{% endif %}</div>
{% if item.votes %}<p class="votes-line mono"><span class="lang-en">{{ item.votes | length }} independent looks by Ember: {{ item.votes | join(", ") }} (median shown)</span><span class="lang-ro" style="display:none;">{{ item.votes | length }} evalu&#259;ri independente Ember: {{ item.votes | join(", ") }} (se afi&#351;eaz&#259; mediana)</span></p>{% endif %}
<p class="first-impression"><span class="lang-en">{{ item.first_impression }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(item.first_impression, item.first_impression) if translations_ro else item.first_impression }}</span></p>
<details class="issues-details"><summary><span class="lang-en">{{ item.issues | length }} issues Ember saw</span><span class="lang-ro" style="display:none;">{{ item.issues | length }} probleme v&#259;zute de Ember</span></summary>
<ul class="issue-list">{% for issue in item.issues %}{% if issue.severity == "SUPER_HIGH" %}{% set issue_label = "Critical" %}{% set issue_class = "critical" %}{% elif issue.severity == "MEDIUM" %}{% set issue_label = "Important" %}{% set issue_class = "important" %}{% else %}{% set issue_label = "Minor" %}{% set issue_class = "minor" %}{% endif %}{% set issue_label_ro = "Critic" if issue_label == "Critical" else ("Important" if issue_label == "Important" else "Minor") %}<li class="issue-item"><span class="sev-dot dot-{{ issue_class }}"></span><span><span class="issue-sev"><span class="lang-en">{{ issue_label }}</span><span class="lang-ro" style="display:none;">{{ issue_label_ro }}</span></span> <span class="lang-en">{{ issue.what }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(issue.what, issue.what) if translations_ro else issue.what }}</span><span class="issue-where"><span class="lang-en">{{ issue.where }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(issue.where, issue.where) if translations_ro else issue.where }}</span></span></span></li>{% endfor %}</ul>
</details>
</div>
{% endif %}
{% endfor %}
</div>
<details class="other-exhibits"><summary><span class="lang-en">Other screen sizes checked (4)</span><span class="lang-ro" style="display:none;">Alte dimensiuni de ecran verificate (4)</span></summary>
<div class="other-exhibits-grid">
{% for item in facts.visual %}
{% if not ("390" in item.name or "1366" in item.name or item.width == 390 or item.width == 1366 or item.width == "390" or item.width == "1366") %}
{% set friendly = item.name | replace("_", " ") | replace("x", " x ") | capitalize %}
<div class="shot">
<div class="img-frame other-exhibit-frame"><img class="shot-img" src="/shots/{{ audit_id }}/{{ item.name }}.png" alt="{{ friendly }}" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>
<div class="shot-caption">{{ friendly }}</div>
<div class="shot-meta"><span class="shot-score">{{ item.quality_score }}/10</span>{% if item.looks_broken %}<span class="broken-badge"><span class="lang-en">LOOKS BROKEN</span><span class="lang-ro" style="display:none;">ARAT&#258; STRICAT</span></span>{% endif %}</div>
{% if item.votes %}<p class="votes-line mono"><span class="lang-en">{{ item.votes | length }} independent looks by Ember: {{ item.votes | join(", ") }} (median shown)</span><span class="lang-ro" style="display:none;">{{ item.votes | length }} evalu&#259;ri independente Ember: {{ item.votes | join(", ") }} (se afi&#351;eaz&#259; mediana)</span></p>{% endif %}
<p class="first-impression"><span class="lang-en">{{ item.first_impression }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(item.first_impression, item.first_impression) if translations_ro else item.first_impression }}</span></p>
<details class="issues-details"><summary><span class="lang-en">{{ item.issues | length }} issues Ember saw</span><span class="lang-ro" style="display:none;">{{ item.issues | length }} probleme v&#259;zute de Ember</span></summary>
<ul class="issue-list">{% for issue in item.issues %}{% if issue.severity == "SUPER_HIGH" %}{% set issue_label = "Critical" %}{% set issue_class = "critical" %}{% elif issue.severity == "MEDIUM" %}{% set issue_label = "Important" %}{% set issue_class = "important" %}{% else %}{% set issue_label = "Minor" %}{% set issue_class = "minor" %}{% endif %}{% set issue_label_ro = "Critic" if issue_label == "Critical" else ("Important" if issue_label == "Important" else "Minor") %}<li class="issue-item"><span class="sev-dot dot-{{ issue_class }}"></span><span><span class="issue-sev"><span class="lang-en">{{ issue_label }}</span><span class="lang-ro" style="display:none;">{{ issue_label_ro }}</span></span> <span class="lang-en">{{ issue.what }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(issue.what, issue.what) if translations_ro else issue.what }}</span><span class="issue-where"><span class="lang-en">{{ issue.where }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(issue.where, issue.where) if translations_ro else issue.where }}</span></span></span></li>{% endfor %}</ul>
</details>
</div>
{% endif %}
{% endfor %}
</div>
</details>
</details>
{% endif %}
{% if shopper and shopper.get("ran") and not shopper.get("reached_goal") %}
<details class="tested-details"><summary class="tested-summary"><span class="tested-summary-title"><span class="lang-en">Mystery shopper</span><span class="lang-ro" style="display:none;">Cump&#259;r&#259;tor misterios</span></span><span class="tested-summary-text">{% if shopper.get("claimed_unverified") %}<span class="lang-en">Muse Ember reported that the visitor reached the goal, but the proof it quoted could not be confirmed on the pages it opened, so this is not counted as a problem.</span><span class="lang-ro" style="display:none;">Muse Ember a raportat c&#259; vizitatorul a atins obiectivul, dar dovada citat&#259; nu a putut fi confirmat&#259; pe paginile deschise, deci nu se num&#259;r&#259; ca problem&#259;.</span>{% else %}<span class="lang-en">{{ shopper.get("stuck_reason") if shopper.get("stuck_reason") else "Ember got stuck." }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(shopper.get("stuck_reason"), shopper.get("stuck_reason")) if (translations_ro and shopper.get("stuck_reason")) else ("Ember se atasc\u00f3." if not shopper.get("stuck_reason") else shopper.get("stuck_reason")) }}</span>{% endif %}</span></summary>
<div class="shopper-section">
<div class="section-label"><span class="lang-en">Mystery shopper</span><span class="lang-ro" style="display:none;">Cump&#259;r&#259;tor misterios</span></div>
<h2 class="section-title"><span class="lang-en">{% if site_profile and site_profile.get("visitor_goal") %}Ember tried to {{ site_profile.get("visitor_goal") }}, like a visitor on a phone{% else %}Ember tried to get in touch, like a customer on a phone{% endif %}</span><span class="lang-ro" style="display:none;">{% if site_profile and site_profile.get("visitor_goal") %}Ember a &#238;ncercat s&#259; {{ translations_ro.get(site_profile.get("visitor_goal"), site_profile.get("visitor_goal")) if translations_ro else site_profile.get("visitor_goal") }}, ca un vizitator pe telefon{% else %}Ember a &#238;ncercat s&#259; ia leg&#259;tura, ca un client pe telefon{% endif %}</span></h2>
<div class="shopper-layout">
{% if shopper.get("claimed_unverified") %}<span class="shopper-badge unconfirmed"><span class="lang-en">NOT CONFIRMED</span><span class="lang-ro" style="display:none;">NECONFIRMAT</span></span>{% else %}<span class="shopper-badge stuck"><span class="lang-en">STUCK</span><span class="lang-ro" style="display:none;">BLOCAT</span></span>{% endif %}
<div class="shopper-main">
<p class="shopper-sentence">{% if shopper.get("claimed_unverified") %}<span class="lang-en">Muse Ember reported that the visitor reached the goal, but the proof it quoted could not be confirmed on the pages it opened, so this is not counted as a problem.</span><span class="lang-ro" style="display:none;">Muse Ember a raportat c&#259; vizitatorul a atins obiectivul, dar dovada citat&#259; nu a putut fi confirmat&#259; pe paginile deschise, deci nu se num&#259;r&#259; ca problem&#259;.</span>{% else %}{% set goal_text = shopper.get("goal") or (site_profile.get("visitor_goal") if site_profile else "") %}{% set goal_ro = translations_ro.get(goal_text, goal_text) if (translations_ro and goal_text) else goal_text %}<span class="lang-en">{% if goal_text %}Muse Ember did not reach the goal "{{ goal_text }}": {{ shopper.get("stuck_reason") if shopper.get("stuck_reason") else "Ember got stuck." }}{% else %}{{ shopper.get("stuck_reason") if shopper.get("stuck_reason") else "Ember got stuck." }}{% endif %}</span><span class="lang-ro" style="display:none;">{% if goal_text %}Muse Ember no a atins obiectivul "{{ goal_ro }}": {{ translations_ro.get(shopper.get("stuck_reason"), shopper.get("stuck_reason")) if (translations_ro and shopper.get("stuck_reason")) else ("Ember se atasc\u00f3." if not shopper.get("stuck_reason") else shopper.get("stuck_reason")) }}{% else %}{{ translations_ro.get(shopper.get("stuck_reason"), shopper.get("stuck_reason")) if (translations_ro and shopper.get("stuck_reason")) else ("Ember se atasc\u00f3." if not shopper.get("stuck_reason") else shopper.get("stuck_reason")) }}{% endif %}</span>{% endif %}</p>
</div>
</div>
{% if shopper.get("steps") %}
<p class="shopper-swipe-hint"><span class="lang-en">Swipe sideways to see every step</span><span class="lang-ro" style="display:none;">Gliseaz&#259; lateral pentru a vedea fiecare pas</span></p>
<div class="shopper-steps">
{% for step in shopper.get("steps") %}
<div class="shopper-step">
{% if step.get("image") %}<div class="img-frame shopper-frame"><img class="shopper-step-img" src="/shots/{{ audit_id }}/{{ step.get("image") }}" alt="Step {{ step.get("n", loop.index) }}" data-alt-en="Step {{ step.get("n", loop.index) }}" data-alt-ro="Pasul {{ step.get("n", loop.index) }}" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>{% else %}<div class="img-frame shopper-frame shopper-step-empty"></div>{% endif %}
<p class="shopper-step-caption"><span class="shopper-step-n"><span class="lang-en">{{ step.get("n", loop.index) }} of {{ shopper.get("steps")|length }}</span><span class="lang-ro" style="display:none;">{{ step.get("n", loop.index) }} din {{ shopper.get("steps")|length }}</span></span> <span class="lang-en">{{ step.get("action", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(step.get("action", ""), step.get("action", "")) if translations_ro else step.get("action", "") }}</span></p>
</div>
{% endfor %}
</div>
{% endif %}
</div>
</details>
{% endif %}
</section>
{% set checklist_items = (facts.get("checklist") if (facts is defined and facts and facts.get("checklist")) else (checklist if (checklist is defined and checklist) else [])) %}
<section class="checklist-section">
<div class="section-label"><span class="lang-en">The full checklist</span><span class="lang-ro" style="display:none;">Lista complet&#259; de verificare</span></div>
<h2 class="section-title"><span class="lang-en">What a sound website needs</span><span class="lang-ro" style="display:none;">Ce are nevoie un site solid</span></h2>
{% if checklist_items %}
<p class="checklist-summary"><span class="lang-en">{{ checklist_pass }} of {{ checklist_checked }} requirements met</span><span class="lang-ro" style="display:none;">{{ checklist_pass }} de {{ checklist_checked }} cerin&#355;e &#238;ndeplinite</span></p>
<p class="checklist-key"><span><span class="sq sq-pass"></span><span class="lang-en">Met</span><span class="lang-ro" style="display:none;">&#206;ndeplinit</span></span><span><span class="sq sq-fail"></span><span class="lang-en">Not met</span><span class="lang-ro" style="display:none;">Ne&#238;ndeplinit</span></span><span><span class="sq sq-notchecked"></span><span class="lang-en">Not checked</span><span class="lang-ro" style="display:none;">Neverificat</span></span></p>
{% for group in checklist_groups %}
<details class="checklist-cat">
<summary class="checklist-cat-row"><span class="checklist-cat-name"><span class="lang-en">{{ group.category }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(group.category, group.category) if translations_ro else group.category }}</span></span><span class="checklist-strip">{% for checklist_entry in group.entries %}{% if checklist_entry.get("status") == "pass" %}<span class="sq sq-pass"></span>{% elif checklist_entry.get("status") == "fail" %}<span class="sq sq-fail"></span>{% else %}<span class="sq sq-notchecked"></span>{% endif %}{% endfor %}</span><span class="checklist-cat-count"><span class="lang-en">{{ group.passed }} of {{ group.checked }}</span><span class="lang-ro" style="display:none;">{{ group.passed }} de {{ group.checked }}</span></span></summary>
<div class="checklist-cat-body">
{% for checklist_entry in group.entries %}
<div class="req-row"><div class="req-main">{% if checklist_entry.get("status") == "pass" %}<span class="req-mark req-mark-pass">&#10003;</span>{% elif checklist_entry.get("status") == "fail" %}<span class="req-mark req-mark-fail">&#10007;</span>{% else %}<span class="req-mark req-mark-notchecked">&#9675;</span>{% endif %}<span class="req-label"><span class="lang-en">{{ checklist_entry.get("label", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(checklist_entry.get("label", ""), checklist_entry.get("label", "")) if translations_ro else checklist_entry.get("label", "") }}</span></span></div>{% if checklist_entry.get("measured") %}<p class="req-measured"><span class="lang-en">{{ friendly_not_checked_reason(checklist_entry.get("measured", ""), "en") }}</span><span class="lang-ro" style="display:none;">{{ friendly_not_checked_reason(ro_lookup(checklist_entry.get("measured", ""), translations_ro, site_profile), "ro") }}</span></p>{% endif %}</div>
{% endfor %}
</div>
</details>
{% endfor %}
{% endif %}
</section>
{% if grade.tone == "bad" or grade.tone == "warn" %}
<section class="what-works">
<div class="section-label"><span class="lang-en">What works</span><span class="lang-ro" style="display:none;">Ce func&#355;ioneaz&#259;</span></div>
<h2 class="section-title"><span class="lang-en">What works</span><span class="lang-ro" style="display:none;">Ce func&#355;ioneaz&#259;</span></h2>
<div class="showall-wrap">
<ul class="whatworks-list">
{% for item_text in what_works[:5] %}<li class="whatworks-item"><span class="fine-check">&#10003;</span><span class="lang-en">{{ item_text }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(item_text, item_text) if translations_ro else item_text }}</span></li>{% endfor %}
{% if not what_works %}{% for item_text in reports.en.whats_fine[:5] %}{% set ro_text = reports.ro.whats_fine[loop.index-1] if reports.ro.whats_fine|length >= loop.index else item_text %}<li class="whatworks-item"><span class="fine-check">&#10003;</span><span class="lang-en">{{ item_text }}</span><span class="lang-ro" style="display:none;">{{ ro_text }}</span></li>{% endfor %}{% endif %}
</ul>
{% if what_works|length > 5 %}<div class="showall-extra" style="display:none;"><ul class="whatworks-list">{% for item_text in what_works[5:10] %}<li class="whatworks-item"><span class="fine-check">&#10003;</span><span class="lang-en">{{ item_text }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(item_text, item_text) if translations_ro else item_text }}</span></li>{% endfor %}</ul></div><button type="button" class="show-all-btn" onclick="toggleShowAll(this)"><span class="lang-en">Show all</span><span class="lang-ro" style="display:none;">Arat&#259; tot</span></button>{% endif %}
{% if what_works|length <= 5 and reports.en.whats_fine|length > 5 %}<div class="showall-extra" style="display:none;"><ul class="whatworks-list">{% for item_text in reports.en.whats_fine[5:10] %}{% set ro_text = reports.ro.whats_fine[loop.index+4] if reports.ro.whats_fine|length >= loop.index+5 else item_text %}<li class="whatworks-item"><span class="fine-check">&#10003;</span><span class="lang-en">{{ item_text }}</span><span class="lang-ro" style="display:none;">{{ ro_text }}</span></li>{% endfor %}</ul></div><button type="button" class="show-all-btn" onclick="toggleShowAll(this)"><span class="lang-en">Show all</span><span class="lang-ro" style="display:none;">Arat&#259; tot</span></button>{% endif %}
</div>
{% if shopper and shopper.get("ran") and (shopper.get("reached_goal") or shopper.get("claimed_unverified")) %}
<div class="shopper-section">
<div class="shopper-layout">
{% if shopper.get("claimed_unverified") %}<span class="shopper-badge unconfirmed"><span class="lang-en">NOT CONFIRMED</span><span class="lang-ro" style="display:none;">NECONFIRMAT</span></span>{% else %}<span class="shopper-badge reached"><span class="lang-en">REACHED</span><span class="lang-ro" style="display:none;">ATINS</span></span>{% endif %}
<div class="shopper-main">
<p class="shopper-sentence">{% if shopper.get("claimed_unverified") %}<span class="lang-en">Muse Ember reported that the visitor reached the goal, but the proof it quoted could not be confirmed on the pages it opened, so this is not counted as a problem.</span><span class="lang-ro" style="display:none;">Muse Ember a raportat c&#259; vizitatorul a atins obiectivul, dar dovada citat&#259; nu a putut fi confirmat&#259; pe paginile deschise, deci nu se num&#259;r&#259; ca problem&#259;.</span>{% else %}{% set goal_text = shopper.get("goal") or (site_profile.get("visitor_goal") if site_profile else "") %}{% set goal_ro = translations_ro.get(goal_text, goal_text) if (translations_ro and goal_text) else goal_text %}{% set ev_text = shopper.get("evidence", "") %}{% set ev_ro_text = translations_ro.get(ev_text, ev_text) if (translations_ro and ev_text) else ev_text %}{% set ev_disp = (ev_text[:160] ~ "...") if ev_text|length > 160 else ev_text %}{% set ev_disp_ro = (ev_ro_text[:160] ~ "...") if ev_ro_text|length > 160 else ev_ro_text %}<span class="lang-en">{% if goal_text %}Muse Ember reached the goal "{{ goal_text }}" in {{ shopper.get("steps_taken") }} steps.{% else %}Muse Ember reached the visitor's goal in {{ shopper.get("steps_taken") }} steps.{% endif %}</span><span class="lang-ro" style="display:none;">{% if goal_text %}Muse Ember a atins obiectivul "{{ goal_ro }}" &#238;n {{ shopper.get("steps_taken") }} pa&#351;i.{% else %}Muse Ember a atins obiectivul vizitatorului &#238;n {{ shopper.get("steps_taken") }} pa&#351;i.{% endif %}</span>{% if ev_text %}<br><span class="shopper-evidence shopper-proof"><span class="lang-en">Proof found on the page: "{{ ev_disp }}"</span><span class="lang-ro" style="display:none;">Dovad&#259; g&#259;sit&#259; pe pagin&#259;: "{{ ev_disp_ro }}"</span></span>{% endif %}{% endif %}</p>
{% if shopper.get("evidence_verified") and not shopper.get("claimed_unverified") %}<p class="shopper-note"><span class="lang-en">confirmed on the page by code</span><span class="lang-ro" style="display:none;">confirmat pe pagin&#259; de c&#259;tre cod</span></p>{% endif %}
</div>
</div>
{% if shopper.get("steps") %}
<p class="shopper-swipe-hint"><span class="lang-en">Swipe sideways to see every step</span><span class="lang-ro" style="display:none;">Gliseaz&#259; lateral pentru a vedea fiecare pas</span></p>
<div class="shopper-steps">
{% for step in shopper.get("steps") %}
<div class="shopper-step">
{% if step.get("image") %}<div class="img-frame shopper-frame"><img class="shopper-step-img" src="/shots/{{ audit_id }}/{{ step.get("image") }}" alt="Step {{ step.get("n", loop.index) }}" data-alt-en="Step {{ step.get("n", loop.index) }}" data-alt-ro="Pasul {{ step.get("n", loop.index) }}" onerror="var f=this.closest?this.closest('.img-frame'):null;if(f){f.style.display='none';}else{this.style.display='none';}" onclick="openLightbox(this.src)"></div>{% else %}<div class="img-frame shopper-frame shopper-step-empty"></div>{% endif %}
<p class="shopper-step-caption"><span class="shopper-step-n"><span class="lang-en">{{ step.get("n", loop.index) }} of {{ shopper.get("steps")|length }}</span><span class="lang-ro" style="display:none;">{{ step.get("n", loop.index) }} din {{ shopper.get("steps")|length }}</span></span> <span class="lang-en">{{ step.get("action", "") }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(step.get("action", ""), step.get("action", "")) if translations_ro else step.get("action", "") }}</span></p>
</div>
{% endfor %}
</div>
{% endif %}
</div>
{% endif %}
</section>
{% endif %}
<details class="run-details"><summary><span class="lang-en">How this inspection was run</span><span class="lang-ro" style="display:none;">Cum s-a f&#259;cut aceast&#259; inspec&#355;ie</span></summary>
<div class="section-label"><span class="lang-en">How this inspection was run</span><span class="lang-ro" style="display:none;">Cum s-a f&#259;cut aceast&#259; inspec&#355;ie</span></div>
<h2 class="section-title"><span class="lang-en">How this inspection was run</span><span class="lang-ro" style="display:none;">Cum s-a f&#259;cut aceast&#259; inspec&#355;ie</span></h2>
<div class="stats-grid">
<div class="stat-tile"><div class="stat-num">{{ "%.2f"|format(elapsed_seconds) }}</div><div class="stat-label"><span class="lang-en">Total seconds</span><span class="lang-ro" style="display:none;">Secunde totale</span></div></div>
<div class="stat-tile"><div class="stat-num">${{ "%.4f"|format(ember_cost_usd) }}</div><div class="stat-label"><span class="lang-en">Ember cost in USD</span><span class="lang-ro" style="display:none;">Cost Ember &#238;n USD</span></div></div>
<div class="stat-tile"><div class="stat-num">{{ ember_calls }}</div><div class="stat-label"><span class="lang-en">Ember calls</span><span class="lang-ro" style="display:none;">Apeluri Ember</span></div></div>
<div class="stat-tile"><div class="stat-num stat-num-model">{{ model }}</div><div class="stat-label"><span class="lang-en">Model</span><span class="lang-ro" style="display:none;">Model</span></div></div>
</div>
{% if browser_facts %}<p class="mono mono-fact"><span class="lang-en">Measured in a real browser: first view in {{ browser_facts.get("lcp_seconds", "") }} s, fully loaded in {{ browser_facts.get("load_seconds", "") }} s, {{ browser_facts.get("requests_total", "") }} requests, {{ browser_facts.get("transfer_kb", "") }} KB</span><span class="lang-ro" style="display:none;">M&#259;surat en un navegador real: primera vista en {{ browser_facts.get("lcp_seconds", "") }} s, carga completa en {{ browser_facts.get("load_seconds", "") }} s, {{ browser_facts.get("requests_total", "") }} solicitudes, {{ browser_facts.get("transfer_kb", "") }} KB</span></p>{% endif %}
<div class="step-labels"><span><span class="lang-en">Measure: {{ "%.2f"|format(step_measure) }} seconds</span><span class="lang-ro" style="display:none;">M&#259;surare: {{ "%.2f"|format(step_measure) }} secunde</span></span><span><span class="lang-en">Vision: {{ "%.2f"|format(step_vision) }} seconds</span><span class="lang-ro" style="display:none;">Viziune: {{ "%.2f"|format(step_vision) }} secunde</span></span><span><span class="lang-en">Report: {{ "%.2f"|format(step_report) }} seconds</span><span class="lang-ro" style="display:none;">Raport: {{ "%.2f"|format(step_report) }} secunde</span></span>{% if has_step_verify %}<span><span class="lang-en">Verify: {{ "%.2f"|format(step_verify) }} seconds</span><span class="lang-ro" style="display:none;">Verificare: {{ "%.2f"|format(step_verify) }} secunde</span></span>{% endif %}</div>
{% set ver_en_run = verification.get("en") if verification is defined and verification else none %}
{% set ver_ro_run = verification.get("ro") if verification is defined and verification else none %}
{% if (ver_en_run and ver_en_run.get("ok")) or (ver_ro_run and ver_ro_run.get("ok")) %}
{% set ver_en_eff = ver_en_run if (ver_en_run and ver_en_run.get("ok")) else ver_ro_run %}
{% set ver_ro_eff = ver_ro_run if (ver_ro_run and ver_ro_run.get("ok")) else ver_en_run %}
<div class="verify-banner">
{% if ver_en_eff and ver_en_eff.get("faithful") and (not ver_ro_eff or ver_ro_eff.get("faithful")) %}
<span class="verify-line verify-green"><span class="lang-en">&#10003; Fact-checked by Ember: {{ ver_en_eff.get("checked_claims", 0) }} claims checked, 0 unsupported</span><span class="lang-ro" style="display:none;">&#10003; Verificat de Ember: {{ ver_ro_eff.get("checked_claims", 0) }} afirma&#355;ii verificate, 0 f&#259;r&#259; suport</span></span>
{% else %}
<span class="verify-line verify-amber"><span class="lang-en">&#10003; Fact-check by Ember: {{ ((ver_en_eff.get("violations") or []) | length) if ver_en_eff else 0 }} claims flagged</span><span class="lang-ro" style="display:none;">&#10003; Verificare Ember: {{ ((ver_ro_eff.get("violations") or []) | length) if ver_ro_eff else 0 }} afirma&#355;ii marcate</span></span>
<details class="verify-details"><summary><span class="lang-en">Violations</span><span class="lang-ro" style="display:none;">&#206;nc&#259;lc&#259;ri</span></summary><ul>{% for violation in ((ver_en_eff.get("violations") or []) if ver_en_eff else []) %}<li><span class="lang-en">{{ violation }}</span><span class="lang-ro" style="display:none;">{{ translations_ro.get(violation, violation) if translations_ro else violation }}</span></li>{% endfor %}</ul></details>
{% endif %}
</div>
{% endif %}
{% if not_checked_groups %}
<div class="section-label"><span class="lang-en">Not checked this time ({{ not_checked_total }} {{ "requirement" if not_checked_total == 1 else "requirements" }})</span><span class="lang-ro" style="display:none;">Neverificat de data aceasta ({{ not_checked_total }} {{ "cerință" if not_checked_total == 1 else "cerințe" }})</span></div>
<div class="not-checked-list">{% for not_checked_group in not_checked_groups %}<div class="not-checked-group"><p class="not-checked-reason"><span class="lang-en">{{ not_checked_group.reason_display }} ({{ not_checked_group.count }} {{ "requirement" if not_checked_group.count == 1 else "requirements" }})</span><span class="lang-ro" style="display:none;">{{ not_checked_group.reason_ro }} ({{ not_checked_group.count }} {{ "cerință" if not_checked_group.count == 1 else "cerințe" }})</span></p>{% for not_checked_label in not_checked_group.labels %}<div class="not-checked-label"><span class="lang-en">{{ not_checked_label.label }}</span><span class="lang-ro" style="display:none;">{{ not_checked_label.label_ro }}</span></div>{% endfor %}</div>{% endfor %}</div>
{% endif %}
<div class="section-label"><span class="lang-en">Measured facts</span><span class="lang-ro" style="display:none;">Date m&#259;surate</span></div>
<details class="raw-panel"><summary><span class="lang-en">Measured facts file</span><span class="lang-ro" style="display:none;">Fi&#351;ier cu date m&#259;surate</span></summary><p><a href="/facts/{{ audit_id }}"><span class="lang-en">Measured facts JSON</span><span class="lang-ro" style="display:none;">Date m&#259;surate &#238;n JSON</span></a></p></details>
</details>
<footer><p><span class="lang-en">Repair costs are rough market estimates, not a quote. Every measurement in this report was taken by code; Muse Ember judged what it saw and wrote the explanations.</span><span class="lang-ro" style="display:none;">Costurile de repara&#355;ie sunt estim&#259;ri aproximative de pia&#355;&#259;, nu o ofert&#259;. Fiecare m&#259;sur&#259;toare din acest raport a fost f&#259;cut&#259; de cod; Muse Ember a judecat ce a v&#259;zut &#351;i a scris explica&#355;iile.</span></p></footer>
</div>
<div id="lightbox" onclick="closeLightbox()">
<div class="lightbox-inner">
<img id="lightbox-img" class="lightbox-img" src="" alt="Screenshot" data-alt-en="Screenshot" data-alt-ro="Captur&#259; de ecran">
<p id="lightbox-error" class="lightbox-error" style="display:none;"><span class="lang-en">This picture could not be opened</span><span class="lang-ro" style="display:none;">Aceast&#259; imagine nu a putut fi deschis&#259;</span></p>
<p class="lightbox-hint"><span class="lang-en">Click or press Escape to close &times;</span><span class="lang-ro" style="display:none;">Apas&#259; sau Escape pentru a &#238;nchide &times;</span></p>
</div>
</div>
<script>
var currentLang = "en";
function renderDate() {
  var dateEl = document.getElementById("report-date");
  if (!dateEl) { return; }
  var monthsEn = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var monthsRo = ["Ian", "Feb", "Mar", "Apr", "Mai", "Iun", "Iul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var months = currentLang === "ro" ? monthsRo : monthsEn;
  var now = new Date();
  dateEl.textContent = now.getDate() + " " + months[now.getMonth()] + " " + now.getFullYear();
}
function hideBrokenFrame(img) {
  if (!img) { return; }
  if (img.id === "lightbox-img") {
    img.style.display = "none";
    var err = document.getElementById("lightbox-error");
    if (err) { err.style.display = "block"; }
    return;
  }
  var frame = img.closest ? img.closest(".img-frame") : null;
  if (frame) { frame.style.display = "none"; } else { img.style.display = "none"; }
}
document.addEventListener("error", function(e) {
  var target = e.target;
  if (target && target.tagName === "IMG") { hideBrokenFrame(target); }
}, true);
function prepareFullExport(lang) {
  try {
    if (lang === "ro" || lang === "en") { showLang(lang); }
    if (typeof showSource === "function") { showSource("all"); }
    var details = document.querySelectorAll("details");
    for (var i = 0; i < details.length; i++) { details[i].setAttribute("open", ""); }
    var extras = document.querySelectorAll(".showall-extra");
    for (var j = 0; j < extras.length; j++) { extras[j].style.display = "block"; }
    var btns = document.querySelectorAll(".show-all-btn");
    for (var b = 0; b < btns.length; b++) { try { setShowAllText(btns[b], true); } catch (e1) {} }
    document.body.classList.add("export-mode");
  } catch (e2) {}
}
window.addEventListener("load", function() {
  var imgs = document.querySelectorAll("img");
  for (var k = 0; k < imgs.length; k++) {
    if (imgs[k].id !== "lightbox-img" && imgs[k].complete && imgs[k].naturalWidth === 0 && imgs[k].src) { hideBrokenFrame(imgs[k]); }
  }
  renderDate();
  try {
    var params = new URLSearchParams(window.location.search || "");
    if (params.get("export") === "1") {
      prepareFullExport(params.get("lang") || "ro");
    }
  } catch (e3) {}
});
function showLang(lang) {
  currentLang = lang;
  document.documentElement.setAttribute("lang", lang);
  var enEls = document.querySelectorAll(".lang-en");
  for (var i = 0; i < enEls.length; i++) { enEls[i].style.display = lang === "en" ? (enEls[i].tagName === "SPAN" ? "inline" : "block") : "none"; }
  var roEls = document.querySelectorAll(".lang-ro");
  for (var j = 0; j < roEls.length; j++) { roEls[j].style.display = lang === "ro" ? (roEls[j].tagName === "SPAN" ? "inline" : "block") : "none"; }
  var enOld = document.getElementById("report-en");
  if (enOld) { enOld.style.display = lang === "en" ? "block" : "none"; }
  var roOld = document.getElementById("report-ro");
  if (roOld) { roOld.style.display = lang === "ro" ? "block" : "none"; }
  document.getElementById("btn-en").className = lang === "en" ? "active" : "";
  document.getElementById("btn-ro").className = lang === "ro" ? "active" : "";
  var pdfBtn = document.getElementById("export-pdf-btn");
  var docxBtn = document.getElementById("export-docx-btn");
  if (pdfBtn) {
    pdfBtn.href = pdfBtn.href.replace(/([?&]lang=)(ro|en)/, "$1" + lang);
  }
  if (docxBtn) {
    docxBtn.href = docxBtn.href.replace(/([?&]lang=)(ro|en)/, "$1" + lang);
  }
  var imgs = document.querySelectorAll("img[data-alt-en]");
  for (var m = 0; m < imgs.length; m++) {
    var altRo = imgs[m].getAttribute("data-alt-ro");
    var altEn = imgs[m].getAttribute("data-alt-en");
    if (lang === "ro" && altRo) { imgs[m].setAttribute("alt", altRo); } else if (altEn) { imgs[m].setAttribute("alt", altEn); }
  }
  renderDate();
}
function showSource(src) {
  var btns = document.querySelectorAll(".source-switch button");
  for (var i = 0; i < btns.length; i++) {
    var btnSrc = btns[i].getAttribute("data-source") || "";
    if (btnSrc === src) { btns[i].className = "source-btn active"; } else { btns[i].className = "source-btn"; }
  }
  var els = document.querySelectorAll("[data-found-by]");
  for (var j = 0; j < els.length; j++) {
    var val = els[j].getAttribute("data-found-by") || "";
    els[j].style.display = (src === "all" || val === src) ? "" : "none";
  }
}
function setShowAllText(btn, showing) {
  var enSpan = btn.querySelector(".lang-en");
  var esSpan = btn.querySelector(".lang-ro");
  if (enSpan) { enSpan.textContent = showing ? "Show less" : "Show all"; }
  if (esSpan) { esSpan.textContent = showing ? "Arat&#259; mai pu&#355;in" : "Arat&#259; tot"; }
  if (!enSpan && !esSpan) { btn.textContent = showing ? (currentLang === "ro" ? "Arat&#259; mai pu&#355;in" : "Show less") : (currentLang === "ro" ? "Arat&#259; tot" : "Show all"); }
}
function toggleShowAll(btn) {
  var wrap = btn.closest(".showall-wrap");
  if (!wrap) { return; }
  var extra = wrap.querySelector(".showall-extra");
  if (!extra) { return; }
  var isHidden = extra.style.display === "none" || extra.style.display === "";
  if (isHidden) { extra.style.display = "block"; setShowAllText(btn, true); } else { extra.style.display = "none"; setShowAllText(btn, false); }
}
function openFinding(link) {
  var href = link.getAttribute("href") || "";
  if (href.charAt(0) !== "#") { return false; }
  var rawId = href.slice(1);
  var checkId = rawId.replace(/^finding-ro-/, "").replace(/^finding-/, "");
  var el = null;
  if (currentLang === "ro") {
    el = document.getElementById("finding-ro-" + checkId) || document.getElementById("finding-" + checkId);
  } else {
    el = document.getElementById("finding-" + checkId) || document.getElementById("finding-ro-" + checkId);
  }
  if (!el) { el = document.getElementById(rawId); }
  if (!el) { return false; }
  var node = el;
  while (node) {
    if (node.tagName === "DETAILS") { node.setAttribute("open", ""); }
    node = node.parentElement;
  }
  if (el.tagName !== "DETAILS") {
    var det = el.closest ? el.closest("details") : null;
    if (det) { det.setAttribute("open", ""); }
  }
  setTimeout(function() { el.scrollIntoView({behavior: "smooth", block: "start"}); }, 50);
  return false;
}
function toggleDetails(d, body) {
  if (d.dataset.animating) { return; }
  d.dataset.animating = "1";
  if (d.open) {
    var h = body.offsetHeight;
    body.style.transition = "height 200ms ease, opacity 200ms ease";
    body.style.height = h + "px";
    body.style.opacity = "1";
    body.getBoundingClientRect();
    body.style.height = "0px";
    body.style.opacity = "0";
    setTimeout(function() { d.removeAttribute("open"); body.style.height = ""; body.style.opacity = ""; body.style.transition = ""; delete d.dataset.animating; }, 200);
  } else {
    d.setAttribute("open", "");
    body.style.transition = "none";
    body.style.height = "0px";
    body.style.opacity = "0";
    body.getBoundingClientRect();
    var target = body.scrollHeight;
    body.style.transition = "height 200ms ease, opacity 200ms ease";
    body.style.height = target + "px";
    body.style.opacity = "1";
    setTimeout(function() { body.style.height = ""; body.style.opacity = ""; body.style.transition = ""; delete d.dataset.animating; }, 200);
  }
}
function setupDetails() {
  var all = document.querySelectorAll("details");
  for (var i = 0; i < all.length; i++) {
    (function(d) {
      var summary = null;
      for (var j = 0; j < d.children.length; j++) { if (d.children[j].tagName === "SUMMARY") { summary = d.children[j]; break; } }
      if (!summary) { return; }
      var body = document.createElement("div");
      body.className = "details-anim";
      var node = summary.nextSibling;
      while (node) { var nxt = node.nextSibling; body.appendChild(node); node = nxt; }
      d.appendChild(body);
      summary.addEventListener("click", function(e) { e.preventDefault(); toggleDetails(d, body); });
    })(all[i]);
  }
}
setupDetails();
function fallbackCopy(text) {
  var ta = document.createElement("textarea");
  ta.value = text;
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand("copy"); } catch (e) {}
  document.body.removeChild(ta);
}
function setCopyText(btn, copied) {
  var enSpan = btn.querySelector(".lang-en");
  var esSpan = btn.querySelector(".lang-ro");
  if (enSpan) { enSpan.textContent = copied ? "Copied" : "Copy"; }
  if (esSpan) { esSpan.textContent = copied ? "Copiat" : "Copiaz&#259;"; }
  if (!enSpan && !esSpan) { btn.textContent = copied ? (currentLang === "ro" ? "Copiat" : "Copied") : (currentLang === "ro" ? "Copiaz&#259;" : "Copy"); }
}
function copyFixCode(btn) {
  var block = btn.parentElement;
  var pre = block ? block.querySelector("pre") : null;
  var text = pre ? pre.textContent : "";
  function done() {
    setCopyText(btn, true);
    setTimeout(function() { setCopyText(btn, false); }, 1500);
  }
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(function() { fallbackCopy(text); done(); });
  } else {
    fallbackCopy(text);
    done();
  }
}
function lightboxZoom() {
  var w = window.innerWidth || document.documentElement.clientWidth || 0;
  if (w >= 2500) { return 1.80; }
  if (w >= 2400) { return 1.75; }
  if (w >= 2300) { return 1.70; }
  if (w >= 2200) { return 1.63; }
  if (w >= 2100) { return 1.56; }
  if (w >= 2000) { return 1.48; }
  if (w >= 1900) { return 1.40; }
  if (w >= 1800) { return 1.30; }
  if (w >= 1700) { return 1.22; }
  if (w >= 1600) { return 1.15; }
  if (w >= 1501) { return 1.07; }
  return 1;
}
function fitLightboxImage() {
  var img = document.getElementById("lightbox-img");
  if (!img) { return; }
  var nw = img.naturalWidth || 0;
  var nh = img.naturalHeight || 0;
  if (!nw || !nh) { return; }
  var zoom = lightboxZoom();
  var vw = window.innerWidth || document.documentElement.clientWidth || 0;
  var vh = window.innerHeight || document.documentElement.clientHeight || 0;
  if (!vw || !vh) { return; }
  var maxCssW = (0.92 * vw / zoom) - 2;
  var maxCssH = (0.86 * vh / zoom) - 2;
  if (maxCssW <= 0 || maxCssH <= 0) { return; }
  var scale = Math.min(maxCssW / nw, maxCssH / nh, 3 / zoom);
  if (scale > 0 && isFinite(scale)) {
    img.style.width = (nw * scale) + "px";
    img.style.height = (nh * scale) + "px";
    img.style.maxWidth = "none";
    img.style.maxHeight = "none";
  }
}
window.addEventListener("resize", function() {
  var lb = document.getElementById("lightbox");
  if (lb && lb.className === "open") { fitLightboxImage(); }
});
function openLightbox(src) {
  var lb = document.getElementById("lightbox");
  var img = document.getElementById("lightbox-img");
  var err = document.getElementById("lightbox-error");
  if (err) { err.style.display = "none"; }
  img.style.display = "block";
  img.style.width = "";
  img.style.height = "";
  img.style.maxWidth = "";
  img.style.maxHeight = "";
  img.onload = function() { img.style.display = "block"; if (err) { err.style.display = "none"; } fitLightboxImage(); };
  img.onerror = function() { img.style.display = "none"; if (err) { err.style.display = "block"; } };
  img.src = src;
  lb.className = "open";
  lb.style.display = "flex";
  if (img.complete && img.naturalWidth) { fitLightboxImage(); }
}
function closeLightbox() {
  var lb = document.getElementById("lightbox");
  lb.className = "";
  lb.style.display = "none";
}
document.addEventListener("keydown", function(e) { if (e.key === "Escape") { closeLightbox(); } });
</script>
</body>
</html>"""


def _safe_float(value):
    try:
        return float(value)
    except Exception:
        return 0.0


def _safe_int(value):
    try:
        return int(value)
    except Exception:
        return 0


def _build_context(result):
    try:
        if not isinstance(result, dict):
            result = {}
        facts = result.get("facts")
        if not isinstance(facts, dict):
            facts = {}
        reports = result.get("reports")
        if not isinstance(reports, dict):
            reports = {}
        en = reports.get("en")
        if not isinstance(en, dict):
            en = {}
        ro = reports.get("ro")
        if not isinstance(ro, dict):
            ro = {}
        step = result.get("step_seconds")
        if not isinstance(step, dict):
            step = {}
        has_step_verify = "verify" in step and step.get("verify") is not None
        step_verify = _safe_float(step.get("verify", 0.0)) if has_step_verify else 0.0
        facts.setdefault("visual", [])
        if not isinstance(facts.get("visual"), list):
            facts["visual"] = []
        for visual_item in facts["visual"]:
            if isinstance(visual_item, dict):
                if not isinstance(visual_item.get("issues"), list):
                    visual_item["issues"] = []
        facts.setdefault("not_checked", [])
        if not isinstance(facts.get("not_checked"), list):
            facts["not_checked"] = []
        checklist_raw = facts.get("checklist", result.get("checklist", []))
        if checklist_raw is None:
            checklist_raw = []
        if not isinstance(checklist_raw, list):
            checklist_raw = []
        checklist = []
        for entry in checklist_raw:
            if isinstance(entry, dict):
                status_value = str(entry.get("status", "") or "").strip().lower().replace(" ", "_").replace("-", "_")
                checklist.append({"label": str(entry.get("label", "") or ""), "status": status_value, "measured": str(entry.get("measured", "") or ""), "severity": str(entry.get("severity", "") or ""), "category": str(entry.get("category", "") or ""), "check": str(entry.get("check") or entry.get("check_name") or entry.get("name") or entry.get("id") or "")})
            else:
                checklist.append({"label": str(entry), "status": "not_checked", "measured": "", "severity": "", "category": "", "check": ""})
        facts["checklist"] = checklist
        bot_wall_raw = facts.get("bot_wall", result.get("bot_wall", {}))
        if not isinstance(bot_wall_raw, dict):
            bot_wall_raw = {}
        bot_wall = {"detected": bool(bot_wall_raw.get("detected", False)), "reason": str(bot_wall_raw.get("reason", "") or "")}
        facts["bot_wall"] = bot_wall
        more_pages_raw = result.get("more_pages")
        more_pages = {"links_found": 0, "pages": []}
        if isinstance(more_pages_raw, dict):
            more_pages["links_found"] = _safe_int(more_pages_raw.get("links_found", 0))
            pages_raw = more_pages_raw.get("pages", [])
            if not isinstance(pages_raw, list):
                pages_raw = []
            pages_list = []
            for page_entry in pages_raw:
                if isinstance(page_entry, dict):
                    issues_raw = page_entry.get("issues", [])
                    if issues_raw is None:
                        issues_raw = []
                    if isinstance(issues_raw, str):
                        issues_raw = [issues_raw]
                    if not isinstance(issues_raw, list):
                        issues_raw = [issues_raw]
                    normalized_issues = []
                    for issue_entry in issues_raw:
                        if isinstance(issue_entry, dict):
                            normalized_issues.append({"severity": str(issue_entry.get("severity", "") or ""), "what": str(issue_entry.get("what", "") or ""), "where": str(issue_entry.get("where", "") or "")})
                        else:
                            normalized_issues.append({"severity": "", "what": str(issue_entry), "where": ""})
                    try:
                        quality_score_value = int(float(page_entry.get("quality_score", 0)))
                    except Exception:
                        quality_score_value = 0
                    search_desc_value = None
                    desc_candidates = ("has_search_description", "search_description_present", "has_meta_description", "meta_description_present", "has_description", "description_present", "has_search_desc", "search_description", "meta_description", "description", "has_meta_desc")
                    desc_found = False
                    for cand in desc_candidates:
                        if cand in page_entry:
                            desc_found = True
                            raw_desc = page_entry.get(cand)
                            if isinstance(raw_desc, bool):
                                search_desc_value = raw_desc
                            elif isinstance(raw_desc, (int, float)):
                                search_desc_value = bool(raw_desc)
                            elif isinstance(raw_desc, str):
                                low_desc = raw_desc.strip().lower()
                                if low_desc in ("yes", "true", "present", "found", "1", "y"):
                                    search_desc_value = True
                                elif low_desc in ("missing", "no", "false", "absent", "0", "n", ""):
                                    search_desc_value = False
                                else:
                                    search_desc_value = bool(raw_desc.strip())
                            else:
                                search_desc_value = bool(raw_desc)
                            break
                    if not desc_found:
                        for key_name, key_value in page_entry.items():
                            if "description" in str(key_name).lower():
                                desc_found = True
                                if isinstance(key_value, bool):
                                    search_desc_value = key_value
                                elif isinstance(key_value, str):
                                    search_desc_value = bool(key_value.strip())
                                else:
                                    search_desc_value = bool(key_value)
                                break
                    main_headings_value = None
                    headings_candidates = ("main_headings", "main_headings_count", "main_heading_count", "num_main_headings", "h1_count", "heading_count", "headings_count", "main_headings_num", "h1s_count", "main_headings_number")
                    headings_found = False
                    for cand in headings_candidates:
                        if cand in page_entry:
                            headings_found = True
                            raw_head = page_entry.get(cand)
                            if isinstance(raw_head, bool):
                                main_headings_value = int(raw_head)
                            elif isinstance(raw_head, (list, tuple, dict)):
                                main_headings_value = len(raw_head)
                            elif isinstance(raw_head, (int, float)):
                                main_headings_value = int(raw_head)
                            elif isinstance(raw_head, str):
                                try:
                                    main_headings_value = int(float(raw_head.strip()))
                                except Exception:
                                    main_headings_value = None
                            else:
                                main_headings_value = None
                            break
                    if not headings_found:
                        for key_name, key_value in page_entry.items():
                            if "heading" in str(key_name).lower() or str(key_name).lower() in ("h1", "h1s", "headings"):
                                headings_found = True
                                if isinstance(key_value, (list, tuple, dict)):
                                    main_headings_value = len(key_value)
                                elif isinstance(key_value, bool):
                                    main_headings_value = int(key_value)
                                elif isinstance(key_value, (int, float)):
                                    main_headings_value = int(key_value)
                                elif isinstance(key_value, str):
                                    try:
                                        main_headings_value = int(float(key_value.strip()))
                                    except Exception:
                                        main_headings_value = None
                                break
                    content_issues_list = []
                    raw_content = None
                    content_found = False
                    content_candidates = ("content_issues", "contentIssues", "content_problems", "text_issues", "content_issue_list")
                    for cand in content_candidates:
                        if cand in page_entry:
                            raw_content = page_entry.get(cand)
                            content_found = True
                            break
                    if content_found and raw_content is not None:
                        if isinstance(raw_content, dict):
                            raw_content = [raw_content]
                        if isinstance(raw_content, str):
                            raw_content = [raw_content]
                        if isinstance(raw_content, list):
                            for content_item in raw_content:
                                if isinstance(content_item, dict):
                                    quote_value = content_item.get("quote") or content_item.get("quoted") or content_item.get("quoted_words") or content_item.get("quoted_text") or content_item.get("words") or content_item.get("text") or content_item.get("excerpt") or content_item.get("snippet") or content_item.get("evidence") or ""
                                    problem_value = content_item.get("problem") or content_item.get("issue") or content_item.get("description") or content_item.get("what") or content_item.get("detail") or content_item.get("message") or content_item.get("problem_text") or ""
                                    if not problem_value and content_item.get("text") and content_item.get("quote"):
                                        problem_value = ""
                                    content_issues_list.append({"quote": str(quote_value), "problem": str(problem_value)})
                                else:
                                    content_issues_list.append({"quote": "", "problem": str(content_item)})
                    judged_value = True
                    if "judged" in page_entry:
                        raw_judged = page_entry.get("judged")
                        if isinstance(raw_judged, bool):
                            judged_value = raw_judged
                        elif isinstance(raw_judged, str):
                            low_judged = raw_judged.strip().lower()
                            judged_value = low_judged not in ("false", "no", "0", "", "not_judged")
                        elif raw_judged is None:
                            judged_value = True
                        else:
                            judged_value = bool(raw_judged)
                    not_judged_reason_value = str(page_entry.get("not_judged_reason", "") or "")
                    pages_list.append({
                        "url": str(page_entry.get("url", "") or ""),
                        "reason": str(page_entry.get("reason", "") or ""),
                        "http_status": _safe_int(page_entry.get("http_status", 0)),
                        "horizontal_overflow": bool(page_entry.get("horizontal_overflow", False)),
                        "image": str(page_entry.get("image", "") or ""),
                        "ok": bool(page_entry.get("ok", False)),
                        "looks_broken": bool(page_entry.get("looks_broken", False)),
                        "quality_score": quality_score_value,
                        "first_impression": str(page_entry.get("first_impression", "") or ""),
                        "issues": normalized_issues,
                        "search_description_present": search_desc_value,
                        "has_search_description": search_desc_value,
                        "has_meta_description": search_desc_value,
                        "main_headings_count": main_headings_value,
                        "main_headings": main_headings_value,
                        "h1_count": main_headings_value,
                        "content_issues": content_issues_list,
                        "judged": judged_value,
                        "not_judged_reason": not_judged_reason_value,
                    })
            more_pages["pages"] = pages_list
        checklist_pass = 0
        checklist_checked = 0
        for entry in checklist:
            if entry.get("status") == "pass":
                checklist_pass += 1
            if entry.get("status") != "not_checked":
                checklist_checked += 1
        category_groups = []
        group_index = {}
        for entry in checklist:
            cat_name = str(entry.get("category", "") or "").strip() or "General"
            if cat_name not in group_index:
                group_entry = {"category": cat_name, "passed": 0, "checked": 0, "entries": []}
                group_index[cat_name] = group_entry
                category_groups.append(group_entry)
            group_entry = group_index[cat_name]
            group_entry["entries"].append(entry)
            if entry.get("status") == "pass":
                group_entry["passed"] += 1
            if entry.get("status") != "not_checked":
                group_entry["checked"] += 1
        for group_entry in category_groups:
            checked_value = group_entry["checked"]
            passed_value = group_entry["passed"]
            group_entry["pct"] = int(round((100.0 * passed_value / checked_value) if checked_value else 0.0))
            group_entry["share"] = (passed_value / checked_value) if checked_value else 0.0
            order_map = {"fail": 0, "not_checked": 1, "pass": 2}
            group_entry["entries"] = sorted(group_entry["entries"], key=lambda item_entry: order_map.get(item_entry.get("status", ""), 1))
        scoreboard = {"passed": checklist_pass, "checked": checklist_checked, "categories": category_groups}
        shopper_raw = result.get("shopper")
        shopper = {"ran": False, "goal": "", "reached_goal": False, "claimed_unverified": False, "evidence": "", "evidence_verified": False, "stuck_reason": "", "steps_taken": 0, "steps": []}
        if isinstance(shopper_raw, dict):
            steps_raw = shopper_raw.get("steps", [])
            if steps_raw is None:
                steps_raw = []
            if not isinstance(steps_raw, list):
                steps_raw = [steps_raw]
            steps_list = []
            for idx, step_entry in enumerate(steps_raw):
                if isinstance(step_entry, dict):
                    n_value = step_entry.get("n", idx + 1)
                    try:
                        n_value = int(n_value)
                    except Exception:
                        n_value = idx + 1
                    steps_list.append({"n": n_value, "action": str(step_entry.get("action", "") or ""), "url": str(step_entry.get("url", "") or ""), "image": str(step_entry.get("image", "") or "")})
                else:
                    steps_list.append({"n": idx + 1, "action": str(step_entry), "url": "", "image": ""})
            if "steps_taken" in shopper_raw and shopper_raw.get("steps_taken") is not None and str(shopper_raw.get("steps_taken")) != "":
                steps_taken_value = _safe_int(shopper_raw.get("steps_taken"))
            else:
                steps_taken_value = len(steps_list)
            shopper = {"ran": bool(shopper_raw.get("ran", False)), "goal": str(shopper_raw.get("goal", "") or ""), "reached_goal": bool(shopper_raw.get("reached_goal", False)), "claimed_unverified": bool(shopper_raw.get("claimed_unverified", False)), "evidence": str(shopper_raw.get("evidence", "") or ""), "evidence_verified": bool(shopper_raw.get("evidence_verified", False)), "stuck_reason": str(shopper_raw.get("stuck_reason", "") or ""), "steps_taken": steps_taken_value, "steps": steps_list}
        for key in ("repair_total_low_usd", "repair_total_high_usd", "rebuild_low_usd", "rebuild_high_usd"):
            facts[key] = _safe_float(facts.get(key, 0.0))
        for report in (en, ro):
            if not isinstance(report.get("findings"), list):
                report["findings"] = []
            for finding_idx, finding in enumerate(report["findings"]):
                if isinstance(finding, dict):
                    finding["cost_low_usd"] = _safe_float(finding.get("cost_low_usd", 0.0))
                    finding["cost_high_usd"] = _safe_float(finding.get("cost_high_usd", 0.0))
                    finding["category"] = str(finding.get("category", "") or "")
                    finding["title"] = str(finding.get("title", "") or "")
                    finding["plain"] = str(finding.get("plain", "") or "")
                    finding["fix_simple"] = str(finding.get("fix_simple", "") or "")
                    finding["fix_technical"] = str(finding.get("fix_technical", "") or "")
                    finding["fact"] = str(finding.get("fact", "") or "")
                    finding["num"] = finding_idx + 1
                    check_value = finding.get("check")
                    if check_value is None:
                        check_value = finding.get("check_name")
                    if check_value is None:
                        check_value = finding.get("name")
                    finding["check"] = str(check_value) if check_value is not None else ""
            if not isinstance(report.get("whats_fine"), list):
                report["whats_fine"] = []
        reports["en"] = en
        reports["ro"] = ro
        result["facts"] = facts
        result["reports"] = reports
        fix_code_raw = result.get("fix_code")
        fix_code = {}
        if isinstance(fix_code_raw, dict):
            for key, value in fix_code_raw.items():
                if isinstance(value, dict):
                    fix_code[str(key)] = {
                        "ok": bool(value.get("ok", False)),
                        "language": str(value.get("language", "")),
                        "code": str(value.get("code", "")),
                        "where": str(value.get("where", "")),
                    }
                else:
                    fix_code[str(key)] = {"ok": False, "language": "", "code": "", "where": ""}
        verification_raw = result.get("verification")
        verification = {}
        if isinstance(verification_raw, dict):
            for lang_key in ("en", "ro"):
                value = verification_raw.get(lang_key)
                if isinstance(value, dict):
                    violations = value.get("violations", [])
                    if violations is None:
                        violations = []
                    if isinstance(violations, str):
                        violations = [violations]
                    if not isinstance(violations, list):
                        violations = [violations]
                    verification[lang_key] = {
                        "ok": bool(value.get("ok", False)),
                        "faithful": bool(value.get("faithful", False)),
                        "checked_claims": _safe_int(value.get("checked_claims", 0)),
                        "violations": violations,
                    }
        evidence_raw = result.get("evidence")
        evidence = {}
        if isinstance(evidence_raw, dict):
            for key, value in evidence_raw.items():
                if isinstance(value, dict):
                    evidence[str(key)] = {
                        "image": str(value.get("image", "") or ""),
                        "marked": value.get("marked", ""),
                        "caption": str(value.get("caption", "") or ""),
                    }
        def _parse_cards(raw_value):
            parsed = {}
            if isinstance(raw_value, dict):
                for key, value in raw_value.items():
                    if isinstance(value, dict):
                        card_image = str(value.get("image", "") or "")
                        parsed[str(key)] = {
                            "image": card_image,
                            "caption": str(value.get("caption", "") or ""),
                        }
                    elif isinstance(value, str):
                        parsed[str(key)] = {"image": value, "caption": ""}
            return parsed
        cards = _parse_cards(result.get("cards"))
        cards_ro = _parse_cards(result.get("cards_ro"))
        translations_ro = {}
        translations_raw = result.get("translations")
        if translations_raw is None and isinstance(facts, dict):
            translations_raw = facts.get("translations")
        if isinstance(translations_raw, dict):
            ro_map = None
            if isinstance(translations_raw.get("ro"), dict):
                ro_map = translations_raw.get("ro")
            elif isinstance(translations_raw.get("romanian"), dict):
                ro_map = translations_raw.get("romanian")
            else:
                ro_map = translations_raw
            if isinstance(ro_map, dict):
                for key, value in ro_map.items():
                    if isinstance(value, str):
                        translations_ro[str(key)] = value
        _fixed_ro_pairs = [
            ("Security", "Securitate"), ("SECURITY", "Securitate"), ("security", "Securitate"),
            ("Mobile", "Mobil"), ("MOBILE", "Mobil"), ("mobile", "Mobil"),
            ("Look and feel", "Aspect \u0219i stil"), ("LOOK AND FEEL", "Aspect \u0219i stil"), ("look and feel", "Aspect \u0219i stil"), ("Look And Feel", "Aspect \u0219i stil"),
            ("Speed", "Vitez\u0103"), ("SPEED", "Vitez\u0103"), ("speed", "Vitez\u0103"),
            ("Getting in touch", "Contact"), ("GETTING IN TOUCH", "Contact"), ("getting in touch", "Contact"),
            ("Links", "Linkuri"), ("LINKS", "Linkuri"), ("links", "Linkuri"),
            ("Accessibility", "Accesibilitate"), ("ACCESSIBILITY", "Accesibilitate"), ("accessibility", "Accesibilitate"),
            ("Search", "C\u0103utare"), ("SEARCH", "C\u0103utare"), ("search", "C\u0103utare"),
            ("Privacy", "Confiden\u021bialitate"), ("PRIVACY", "Confiden\u021bialitate"), ("privacy", "Confiden\u021bialitate"),
            ("Trust", "\u00cencredere"), ("TRUST", "\u00cencredere"), ("trust", "\u00cencredere"),
            ("Reliability", "Fiabilitate"), ("RELIABILITY", "Fiabilitate"), ("reliability", "Fiabilitate"),
            ("Content", "Con\u021binut"), ("CONTENT", "Con\u021binut"), ("content", "Con\u021binut"),
            ("Catalog", "Catalog"), ("CATALOG", "Catalog"), ("catalog", "Catalog"),
            ("Critical", "Critic"), ("IMPORTANT", "Important"), ("Important", "Important"), ("Minor", "Minor"),
            ("critical", "critic"), ("important", "important"), ("minor", "minor"),
            ("FAILING", "RESPINS"), ("AT RISK", "\u00ceN RISC"), ("NEEDS WORK", "NECESIT\u0102 LUCRU"),
            ("GOOD", "BINE"), ("EXCELLENT", "EXCELENT"), ("REPAIR", "REPAR\u0102"), ("REBUILD", "REF\u0102"),
            ("KEEP AS IS", "P\u0102STREAZ\u0102"), ("KEEP", "P\u0102STREAZ\u0102"),
            ("Found dynamically by Muse Ember", "G\u0103sit dinamic de Muse Ember"),
            ("Found statically by the tool", "G\u0103sit static de instrument"),
            ("a business site", "un site de business"),
            ("an online store", "un magazin online"),
            ("a personal site", "un site personal"),
            ("a blog", "un blog"),
            ("an organization site", "un site de organiza\u021bie"),
            ("an application", "o aplica\u021bie"),
            ("Rough cost", "Cost aproximativ"),
            ("Proof found on the page", "Dovad\u0103 g\u0103sit\u0103 pe pagin\u0103"),
            ("Main headings", "Titluri principale"),
            ("Search description", "Descriere pentru c\u0103utare"),
            ("issues Ember saw", "probleme v\u0103zute de Ember"),
            ("independent looks by Ember", "evalu\u0103ri independente Ember"),
            ("median shown", "se afi\u0219eaz\u0103 mediana"),
            ("Requirements met", "Cerin\u021be \u00eendeplinite"),
            ("yes", "da"),
            ("missing", "lipse\u0219te"),
            ("opened the site", "a deschis site-ul"),
            ("scrolled down", "a derulat \u00een jos"),
            ("finished", "a finalizat"),
            ("jumped to a section", "a s\u0103rit la o sec\u021biune"),
            ("tapped", "a atins"),
            ("No plain http links", "F\u0103r\u0103 linkuri http simple"),
            ("Outside scripts are pinned to a version", "Scripturile externe sunt fixate la o versiune"),
            ("Few outside services on each page", "Pu\u021bine servicii externe pe fiecare pagin\u0103"),
            ("One clear phone number", "Un num\u0103r de telefon clar"),
            ("A missing page helps the visitor on", "O pagin\u0103 lips\u0103 \u00eel ajut\u0103 pe vizitator mai departe"),
            ("Each page has its own main heading", "Fiecare pagin\u0103 are propriul s\u0103u titlu principal"),
            ("Sitemap lists only real pages", "Sitemap-ul listeaz\u0103 doar pagini reale"),
            ("Machine-readable data is correct", "Datele lizibile automat sunt corecte"),
            ("No leftover pages", "F\u0103r\u0103 pagini r\u0103mase \u00een urm\u0103"),
            ("One simple technology stack", "O singur\u0103 stiv\u0103 tehnologic\u0103 simpl\u0103"),
            ("Mail sender list is strict", "Lista expeditorilor de e-mail este strict\u0103"),
            ("Mail abuse reports are collected", "Rapoartele de abuz prin e-mail sunt colectate"),
            ("Catalog data is tidy", "Datele din catalog sunt ordonate"),
            ("Product titles are distinct", "Titlurile produselor sunt distincte"),
            ("Security headers are present", "Antetele de securitate sunt prezente"),
        ]
        for _k, _v in _fixed_ro_pairs:
            translations_ro[_k] = _v
        proof_by_check = {}
        try:
            findings_source = None
            if isinstance(facts.get("findings"), (list, dict)):
                findings_source = facts.get("findings")
            elif isinstance(result.get("findings"), (list, dict)):
                findings_source = result.get("findings")
            elif isinstance(facts.get("finding"), (list, dict)):
                findings_source = facts.get("finding")
            def _norm_proof(value):
                if value is None:
                    return []
                if isinstance(value, str):
                    return [value] if value.strip() else []
                if isinstance(value, (list, tuple)):
                    out_lines = []
                    for item in value:
                        text_value = str(item)
                        if text_value.strip():
                            out_lines.append(text_value)
                    return out_lines
                text_value = str(value)
                return [text_value] if text_value.strip() else []
            if isinstance(findings_source, dict):
                for key, value in findings_source.items():
                    if isinstance(value, dict):
                        lines_value = _norm_proof(value.get("proof", value.get("proof_lines", [])))
                        if lines_value:
                            proof_by_check[str(key)] = lines_value
                    elif isinstance(value, (list, tuple, str)):
                        lines_value = _norm_proof(value)
                        if lines_value:
                            proof_by_check[str(key)] = lines_value
            elif isinstance(findings_source, list):
                for entry in findings_source:
                    if isinstance(entry, dict):
                        check_value = entry.get("check") or entry.get("check_name") or entry.get("name") or entry.get("id") or ""
                        if check_value:
                            lines_value = _norm_proof(entry.get("proof", entry.get("proof_lines", [])))
                            if lines_value:
                                proof_by_check[str(check_value)] = lines_value
            for report in (en, ro):
                if isinstance(report.get("findings"), list):
                    for finding in report["findings"]:
                        if isinstance(finding, dict) and finding.get("proof"):
                            lines_value = _norm_proof(finding.get("proof"))
                            check_value = finding.get("check")
                            if lines_value:
                                finding["proof"] = lines_value
                                if check_value and str(check_value) not in proof_by_check:
                                    proof_by_check[str(check_value)] = lines_value
        except Exception:
            if not isinstance(proof_by_check, dict):
                proof_by_check = {}
        try:
            facts_json = json.dumps(facts, indent=2, ensure_ascii=True)
        except Exception:
            facts_json = "{}"
        browser_raw = None
        browser_keys = ("lcp_seconds", "load_seconds", "requests_total", "transfer_kb")
        for container_key in ("browser", "browser_measurements", "browser_facts", "performance", "browser_performance", "measured_browser", "browser_measure"):
            candidate = None
            if isinstance(facts.get(container_key), dict):
                candidate = facts.get(container_key)
            elif isinstance(result.get(container_key), dict):
                candidate = result.get(container_key)
            if isinstance(candidate, dict) and any(k in candidate for k in browser_keys):
                browser_raw = candidate
                break
        if browser_raw is None and all(k in facts for k in browser_keys):
            browser_raw = facts
        def _fmt_browser(value):
            if isinstance(value, bool):
                return str(value)
            if isinstance(value, int):
                return str(value)
            if isinstance(value, float):
                text_value = ("%.10f" % value).rstrip("0").rstrip(".")
                return text_value if text_value else "0"
            return str(value).strip()
        browser_facts = {}
        if isinstance(browser_raw, dict):
            has_all = True
            for browser_key in browser_keys:
                if browser_key not in browser_raw or browser_raw.get(browser_key) is None or str(browser_raw.get(browser_key)).strip() == "":
                    has_all = False
                    break
            if has_all:
                browser_facts = {
                    "lcp_seconds": _fmt_browser(browser_raw.get("lcp_seconds")),
                    "load_seconds": _fmt_browser(browser_raw.get("load_seconds")),
                    "requests_total": _fmt_browser(browser_raw.get("requests_total")),
                    "transfer_kb": _fmt_browser(browser_raw.get("transfer_kb")),
                }
        catalog_raw = result.get("catalog")
        catalog = {"found": False, "platform": "", "products_read": 0, "truncated": False, "stats": {"not_purchasable": 0, "short": 0, "empty": 0}, "not_purchasable": 0, "short": 0, "empty": 0, "thin_or_empty": 0, "flag_counts": {"payment_request": 0, "test_or_placeholder": 0, "personal_or_order_data": 0, "serial_number": 0}, "not_goods_for_sale": 0, "flags": [], "batches": 0, "calls": 0}
        if isinstance(catalog_raw, dict):
            def _catalog_stat(stats_dict, candidates):
                for cand in candidates:
                    if cand in stats_dict:
                        return _safe_int(stats_dict.get(cand, 0))
                return 0
            stats_raw = catalog_raw.get("stats")
            if not isinstance(stats_raw, dict):
                stats_raw = {}
            not_purchasable_value = _catalog_stat(stats_raw, ("not_purchasable", "not_buyable", "cannot_be_bought", "not_purchasable_count"))
            short_value = _catalog_stat(stats_raw, ("short", "short_description", "short_descriptions", "thin", "thin_description", "short_count"))
            empty_value = _catalog_stat(stats_raw, ("empty", "empty_description", "empty_descriptions", "missing", "missing_description", "empty_count"))
            stats_value = dict(stats_raw) if isinstance(stats_raw, dict) else {}
            stats_value["not_purchasable"] = not_purchasable_value
            stats_value["short"] = short_value
            stats_value["empty"] = empty_value
            flag_counts_raw = catalog_raw.get("flag_counts")
            if not isinstance(flag_counts_raw, dict):
                flag_counts_raw = {}
            flag_counts_value = {
                "payment_request": _safe_int(flag_counts_raw.get("payment_request", 0)),
                "test_or_placeholder": _safe_int(flag_counts_raw.get("test_or_placeholder", 0)),
                "personal_or_order_data": _safe_int(flag_counts_raw.get("personal_or_order_data", 0)),
                "serial_number": _safe_int(flag_counts_raw.get("serial_number", 0)),
            }
            not_goods_value = flag_counts_value["payment_request"] + flag_counts_value["test_or_placeholder"] + flag_counts_value["personal_or_order_data"] + flag_counts_value["serial_number"]
            products_read_value = 0
            for cand in ("products_read", "listings_read", "products", "listings", "read"):
                if cand in catalog_raw:
                    products_read_value = _safe_int(catalog_raw.get(cand, 0))
                    break
            batches_raw = catalog_raw.get("batches", 0)
            if isinstance(batches_raw, (list, tuple, dict)):
                batches_value = len(batches_raw)
            else:
                batches_value = _safe_int(batches_raw)
            calls_raw = catalog_raw.get("calls", 0)
            if isinstance(calls_raw, (list, tuple, dict)):
                calls_value = len(calls_raw)
            else:
                calls_value = _safe_int(calls_raw)
            flags_raw = catalog_raw.get("flags", [])
            if flags_raw is None:
                flags_raw = []
            if isinstance(flags_raw, dict):
                flags_raw = [flags_raw]
            if not isinstance(flags_raw, list):
                flags_raw = []
            flags_value = []
            for flag_entry in flags_raw:
                if not isinstance(flag_entry, dict):
                    continue
                kind_value = str(flag_entry.get("kind", "") or "")
                kind_low = kind_value.strip().lower()
                sensitive_value = kind_low in ("personal_or_order_data", "serial_number")
                if kind_low in ("payment_request",) or "payment" in kind_low:
                    kind_label_value = "Payment request"
                elif kind_low in ("test_or_placeholder",) or "test" in kind_low or "placeholder" in kind_low:
                    kind_label_value = "Test or leftover"
                elif kind_low in ("personal_or_order_data",) or "personal" in kind_low or "order" in kind_low:
                    kind_label_value = "Customer or order detail"
                    sensitive_value = True
                elif kind_low in ("serial_number",) or "serial" in kind_low:
                    kind_label_value = "Serial number"
                    sensitive_value = True
                else:
                    kind_label_value = kind_value
                price_raw = flag_entry.get("price", "")
                if price_raw is None:
                    price_raw = ""
                flags_value.append({
                    "kind": kind_value,
                    "kind_label": kind_label_value,
                    "title": str(flag_entry.get("title", "") or ""),
                    "url": str(flag_entry.get("url", "") or ""),
                    "price": str(price_raw),
                    "purchasable": bool(flag_entry.get("purchasable", False)),
                    "reason": str(flag_entry.get("reason", "") or ""),
                    "sensitive": bool(sensitive_value),
                })
            catalog = {
                "found": bool(catalog_raw.get("found", False)),
                "platform": str(catalog_raw.get("platform", "") or ""),
                "products_read": products_read_value,
                "truncated": bool(catalog_raw.get("truncated", False)),
                "stats": stats_value,
                "not_purchasable": not_purchasable_value,
                "short": short_value,
                "empty": empty_value,
                "thin_or_empty": short_value + empty_value,
                "flag_counts": flag_counts_value,
                "not_goods_for_sale": not_goods_value,
                "flags": flags_value,
                "batches": batches_value,
                "calls": calls_value,
            }
        crit_count = 0
        imp_count = 0
        minor_count = 0
        for finding_item in en.get("findings", []):
            if isinstance(finding_item, dict):
                sev_value = str(finding_item.get("severity", "") or "")
                if sev_value == "SUPER_HIGH":
                    crit_count += 1
                elif sev_value == "MEDIUM":
                    imp_count += 1
                else:
                    minor_count += 1
        grade_raw = result.get("grade")
        if not isinstance(grade_raw, dict):
            grade_raw = {}
        grade_tone = str(grade_raw.get("tone", "") or "").strip().lower()
        if grade_tone not in ("bad", "warn", "good"):
            if crit_count > 0:
                grade_tone = "bad"
            elif imp_count > 0:
                grade_tone = "warn"
            else:
                grade_tone = "good"
        def _grade_int(key_name, fallback_value):
            if key_name in grade_raw and grade_raw.get(key_name) is not None and str(grade_raw.get(key_name)).strip() != "":
                return _safe_int(grade_raw.get(key_name))
            return fallback_value
        grade_checked_value = _grade_int("checked", checklist_checked)
        grade_met_value = _grade_int("met", checklist_pass)
        grade_not_checked_value = _grade_int("not_checked", len(checklist) - grade_checked_value if len(checklist) >= grade_checked_value else 0)
        grade = {
            "grade": str(grade_raw.get("grade", "") or ""),
            "tone": grade_tone,
            "critical": _grade_int("critical", crit_count),
            "important": _grade_int("important", imp_count),
            "minor": _grade_int("minor", minor_count),
            "met": grade_met_value,
            "checked": grade_checked_value,
            "not_checked": grade_not_checked_value,
            "one_line": str(grade_raw.get("one_line", "") or ""),
        }
        takes_raw = result.get("takes")
        takes = {"en": [], "ro": []}
        if isinstance(takes_raw, dict):
            for lang_key in ("en", "ro"):
                lang_list = takes_raw.get(lang_key, [])
                if isinstance(lang_list, list):
                    takes_list = []
                    for take_entry in lang_list:
                        if isinstance(take_entry, dict):
                            why_text = str(take_entry.get("why", "") or "")
                            if lang_key == "ro":
                                why_text = _fix_ro_pixel_shoes(why_text)
                            takes_list.append({"check": str(take_entry.get("check", "") or ""), "why": why_text})
                    takes[lang_key] = takes_list
        elif isinstance(takes_raw, list):
            takes_list = []
            for take_entry in takes_raw:
                if isinstance(take_entry, dict):
                    takes_list.append({"check": str(take_entry.get("check", "") or ""), "why": str(take_entry.get("why", "") or "")})
            takes["en"] = takes_list
            takes["ro"] = [{"check": item.get("check", ""), "why": _fix_ro_pixel_shoes(item.get("why", ""))} for item in takes_list]
        site_profile_raw = result.get("site_profile")
        site_profile = {"type": "", "type_plain": "", "what_it_is": "", "visitor_goal": ""}
        if isinstance(site_profile_raw, dict):
            raw_type = str(site_profile_raw.get("type", "") or "").strip()
            type_key = raw_type.strip().lower().replace("-", "_").replace(" ", "_")
            type_map = {
                "business": "a business site",
                "business_site": "a business site",
                "a_business_site": "a business site",
                "store": "an online store",
                "online_store": "an online store",
                "an_online_store": "an online store",
                "ecommerce": "an online store",
                "e_commerce": "an online store",
                "shop": "an online store",
                "personal": "a personal site",
                "personal_site": "a personal site",
                "a_personal_site": "a personal site",
                "blog": "a blog",
                "a_blog": "a blog",
                "organization": "an organization",
                "organisation": "an organization",
                "org": "an organization",
                "an_organization": "an organization",
                "an_organisation": "an organization",
                "web_application": "a web application",
                "web_app": "a web application",
                "a_web_application": "a web application",
                "application": "a web application",
                "website": "a website",
                "web_site": "a website",
                "site": "a website",
                "a_website": "a website",
            }
            type_plain = type_map.get(type_key, raw_type)
            site_profile = {
                "type": raw_type,
                "type_plain": type_plain,
                "what_it_is": str(site_profile_raw.get("what_it_is", "") or ""),
                "visitor_goal": str(site_profile_raw.get("visitor_goal", "") or ""),
            }
        exploration_raw = result.get("exploration")
        exploration = {"ledger": [], "withdrawn": [], "home": "", "pages_opened": 0}
        if isinstance(exploration_raw, dict):
            ledger_raw = exploration_raw.get("ledger", [])
            if ledger_raw is None:
                ledger_raw = []
            if isinstance(ledger_raw, str):
                ledger_raw = [ledger_raw]
            if not isinstance(ledger_raw, list):
                ledger_raw = []
            ledger_list = [str(item) for item in ledger_raw if str(item).strip() != ""]
            withdrawn_raw = exploration_raw.get("withdrawn", [])
            if withdrawn_raw is None:
                withdrawn_raw = []
            if isinstance(withdrawn_raw, dict):
                withdrawn_raw = [withdrawn_raw]
            if not isinstance(withdrawn_raw, list):
                withdrawn_raw = []
            withdrawn_list = []
            for withdrawn_entry in withdrawn_raw:
                if isinstance(withdrawn_entry, dict):
                    withdrawn_list.append({
                        "remark": str(withdrawn_entry.get("remark", "") or ""),
                        "from_page": str(withdrawn_entry.get("from_page", "") or ""),
                        "answered_by": str(withdrawn_entry.get("answered_by", "") or ""),
                    })
                elif str(withdrawn_entry).strip() != "":
                    withdrawn_list.append({"remark": str(withdrawn_entry), "from_page": "", "answered_by": ""})
            exploration = {
                "ledger": ledger_list,
                "withdrawn": withdrawn_list,
                "home": str(exploration_raw.get("home", "") or ""),
                "pages_opened": _safe_int(exploration_raw.get("pages_opened", 0)) if exploration_raw.get("pages_opened") is not None else 0,
            }
        what_works = []
        for checklist_entry in checklist:
            if checklist_entry.get("status") == "pass" and checklist_entry.get("label"):
                what_works.append(str(checklist_entry.get("label")))
        try:
            facts_source_map = {}
            facts_findings_raw = None
            if isinstance(facts.get("findings"), list):
                facts_findings_raw = facts.get("findings")
            elif isinstance(result.get("findings"), list):
                facts_findings_raw = result.get("findings")
            if isinstance(facts_findings_raw, list):
                for fact_entry in facts_findings_raw:
                    if isinstance(fact_entry, dict):
                        fact_check = fact_entry.get("check") or fact_entry.get("check_name") or fact_entry.get("name") or fact_entry.get("id") or ""
                        if fact_check:
                            facts_source_map[str(fact_check)] = {"found_by": str(fact_entry.get("found_by", "") or "").strip().lower(), "found_how": str(fact_entry.get("found_how", "") or "")}
            for report_obj in (en, ro):
                for finding_obj in report_obj.get("findings", []):
                    if isinstance(finding_obj, dict):
                        fb = str(finding_obj.get("found_by", "") or "").strip().lower()
                        fh = str(finding_obj.get("found_how", "") or "")
                        check_key = str(finding_obj.get("check", "") or "")
                        if (not fb or not fh) and check_key and check_key in facts_source_map:
                            mapped = facts_source_map[check_key]
                            if not fb:
                                fb = mapped.get("found_by", "")
                            if not fh:
                                fh = mapped.get("found_how", "")
                        finding_obj["found_by"] = fb if fb in ("ember", "code") else ""
                        finding_obj["found_how"] = fh
            sources_raw = result.get("sources")
            if not isinstance(sources_raw, dict):
                sources_raw = facts.get("sources") if isinstance(facts.get("sources"), dict) else {}
            if isinstance(sources_raw, dict) and ("ember" in sources_raw or "code" in sources_raw):
                sources_ember = _safe_int(sources_raw.get("ember", 0))
                sources_code = _safe_int(sources_raw.get("code", 0))
                sources_total = sources_ember + sources_code
            else:
                sources_ember = 0
                sources_code = 0
                for finding_obj in en.get("findings", []):
                    if isinstance(finding_obj, dict):
                        if finding_obj.get("found_by") == "ember":
                            sources_ember += 1
                        elif finding_obj.get("found_by") == "code":
                            sources_code += 1
                if en.get("findings"):
                    sources_total = len(en.get("findings"))
                else:
                    sources_total = sources_ember + sources_code
        except Exception:
            sources_ember = 0
            sources_code = 0
            sources_total = 0
        try:
            _nc_raw = facts.get("not_checked") if isinstance(facts.get("not_checked"), list) else []
            _nc_by_check = {}
            _nc_by_label = {}
            for _nc_entry in _nc_raw:
                if isinstance(_nc_entry, dict):
                    _nc_reason = str(_nc_entry.get("reason") or _nc_entry.get("measured") or _nc_entry.get("text") or _nc_entry.get("message") or "").strip()
                    if not _nc_reason:
                        continue
                    _nc_keys = []
                    for _nc_k in ("check", "check_name", "name", "label", "id", "requirement"):
                        _nc_v = str(_nc_entry.get(_nc_k) or "").strip()
                        if _nc_v and _nc_v not in _nc_keys:
                            _nc_keys.append(_nc_v)
                    for _nc_v in _nc_keys:
                        if _nc_v not in _nc_by_check:
                            _nc_by_check[_nc_v] = _nc_reason
                        if _nc_v not in _nc_by_label:
                            _nc_by_label[_nc_v] = _nc_reason
                elif isinstance(_nc_entry, str) and _nc_entry.strip():
                    pass
            def _cap_first(_text):
                _t = str(_text or "").strip()
                if not _t:
                    return _t
                return _t[0].upper() + _t[1:] if len(_t) > 1 else _t.upper()
            _nc_groups_map = {}
            _nc_order = []
            _nc_total = 0
            for _nc_item in checklist:
                if _nc_item.get("status") == "pass" or _nc_item.get("status") == "fail":
                    continue
                _nc_total += 1
                _nc_reason = str(_nc_item.get("measured") or "").strip()
                if not _nc_reason:
                    _nc_check = str(_nc_item.get("check") or "").strip()
                    _nc_label = str(_nc_item.get("label") or "").strip()
                    if _nc_check and _nc_check in _nc_by_check:
                        _nc_reason = _nc_by_check[_nc_check]
                    elif _nc_label and _nc_label in _nc_by_label:
                        _nc_reason = _nc_by_label[_nc_label]
                    elif _nc_label and _nc_label in _nc_by_check:
                        _nc_reason = _nc_by_check[_nc_label]
                    elif _nc_check and _nc_check in _nc_by_label:
                        _nc_reason = _nc_by_label[_nc_check]
                if not _nc_reason:
                    _nc_reason = "No reason was recorded"
                if _nc_reason not in _nc_groups_map:
                    _nc_groups_map[_nc_reason] = {"reason": _nc_reason, "count": 0, "labels": []}
                    _nc_order.append(_nc_reason)
                _grp = _nc_groups_map[_nc_reason]
                _grp["count"] += 1
                _lbl = str(_nc_item.get("label") or "")
                _grp["labels"].append({"label": _lbl, "label_ro": translations_ro.get(_lbl, _lbl)})
            _nc_groups = [_nc_groups_map[_k] for _k in _nc_order]
            _nc_groups = sorted(_nc_groups, key=lambda _g: -_g["count"])
            for _grp in _nc_groups:
                _raw_r = _grp["reason"]
                if _raw_r == "No reason was recorded":
                    _ro_r = translations_ro.get(_raw_r, "Nu a fost înregistrat niciun motiv")
                else:
                    _ro_r = _ro_lookup(_raw_r, translations_ro, site_profile)
                _grp["reason_display"] = _cap_first(_friendly_not_checked_reason(_raw_r, "en"))
                _grp["reason_ro"] = _cap_first(_friendly_not_checked_reason(_ro_r, "ro"))
            not_checked_groups = _nc_groups
            not_checked_total = _nc_total
        except Exception:
            not_checked_groups = []
            not_checked_total = 0
        context = {
            "result": result,
            "audit_id": str(result.get("audit_id", "")),
            "url": str(result.get("url", "")),
            "elapsed_seconds": _safe_float(result.get("elapsed_seconds", 0.0)),
            "ember_cost_usd": _safe_float(result.get("ember_cost_usd", 0.0)),
            "ember_calls": _safe_int(result.get("ember_calls", 0)),
            "model": str(result.get("model", "")),
            "step_measure": _safe_float(step.get("measure", 0.0)),
            "step_vision": _safe_float(step.get("vision", 0.0)),
            "step_report": _safe_float(step.get("report", 0.0)),
            "step_verify": step_verify,
            "has_step_verify": has_step_verify,
            "fix_code": fix_code,
            "verification": verification,
            "evidence": evidence,
            "cards": cards,
            "cards_ro": cards_ro,
            "translations_ro": translations_ro,
            "translations": translations_raw if isinstance(translations_raw, dict) else {},
            "proof_by_check": proof_by_check,
            "proof": proof_by_check,
            "facts": facts,
            "facts_json": facts_json,
            "reports": reports,
            "checklist": checklist,
            "checklist_pass": checklist_pass,
            "checklist_checked": checklist_checked,
            "bot_wall": bot_wall,
            "more_pages": more_pages,
            "catalog": catalog,
            "scoreboard": scoreboard,
            "checklist_groups": category_groups,
            "shopper": shopper,
            "browser_facts": browser_facts,
            "browser": browser_facts,
            "grade": grade,
            "takes": takes,
            "what_works": what_works,
            "site_profile": site_profile,
            "exploration": exploration,
            "visitor_goal": site_profile.get("visitor_goal", ""),
            "sources_ember": sources_ember,
            "sources_code": sources_code,
            "sources_total": sources_total,
            "not_checked_groups": not_checked_groups,
            "not_checked_total": not_checked_total,
            "first_sentence": _first_sentence,
            "ro_lookup": _ro_lookup,
            "ro_or_blank": _ro_or_blank,
            "friendly_not_checked_reason": _friendly_not_checked_reason,
        }
        return context
    except Exception:
        empty_facts = {"visual": [], "not_checked": [], "recommendation": "", "repair_total_low_usd": 0.0, "repair_total_high_usd": 0.0, "rebuild_low_usd": 0.0, "rebuild_high_usd": 0.0, "checklist": [], "bot_wall": {"detected": False, "reason": ""}}
        empty_report = {"verdict": "", "findings": [], "whats_fine": [], "first_fix": "", "repair_or_rebuild": ""}
        return {"result": {}, "audit_id": "", "url": "", "elapsed_seconds": 0.0, "ember_cost_usd": 0.0, "ember_calls": 0, "model": "", "step_measure": 0.0, "step_vision": 0.0, "step_report": 0.0, "step_verify": 0.0, "has_step_verify": False, "fix_code": {}, "verification": {}, "evidence": {}, "cards": {}, "cards_ro": {}, "translations_ro": {}, "translations": {}, "proof_by_check": {}, "proof": {}, "facts": empty_facts, "facts_json": "{}", "reports": {"en": empty_report, "ro": empty_report}, "checklist": [], "checklist_pass": 0, "checklist_checked": 0, "bot_wall": {"detected": False, "reason": ""}, "more_pages": {"links_found": 0, "pages": []}, "catalog": {"found": False, "platform": "", "products_read": 0, "truncated": False, "stats": {"not_purchasable": 0, "short": 0, "empty": 0}, "not_purchasable": 0, "short": 0, "empty": 0, "thin_or_empty": 0, "flag_counts": {"payment_request": 0, "test_or_placeholder": 0, "personal_or_order_data": 0, "serial_number": 0}, "not_goods_for_sale": 0, "flags": [], "batches": 0, "calls": 0}, "scoreboard": {"passed": 0, "checked": 0, "categories": []}, "checklist_groups": [], "shopper": {"ran": False, "goal": "", "reached_goal": False, "claimed_unverified": False, "evidence": "", "evidence_verified": False, "stuck_reason": "", "steps_taken": 0, "steps": []}, "browser_facts": {}, "browser": {}, "grade": {"grade": "", "tone": "good", "critical": 0, "important": 0, "minor": 0, "met": 0, "checked": 0, "not_checked": 0, "one_line": ""}, "takes": {"en": [], "ro": []}, "what_works": [], "site_profile": {"type": "", "type_plain": "", "what_it_is": "", "visitor_goal": ""}, "exploration": {"ledger": [], "withdrawn": [], "home": "", "pages_opened": 0}, "visitor_goal": "", "sources_ember": 0, "sources_code": 0, "sources_total": 0, "not_checked_groups": [], "not_checked_total": 0, "first_sentence": _first_sentence, "ro_lookup": _ro_lookup, "ro_or_blank": _ro_or_blank, "friendly_not_checked_reason": _friendly_not_checked_reason}


@app.route("/")
def index():
    try:
        return render_template_string(START_TEMPLATE, error="")
    except Exception:
        return make_response("Alecs QA Auditor", 500)


@app.route("/audit", methods=["POST"])
def audit():
    try:
        url = request.form.get("url", "")
        if url is None:
            url = ""
        url = str(url).strip()
        if not url or len(url) > 2000:
            return render_template_string(START_TEMPLATE, error="Please enter a URL with at most 2000 characters.")
        allowed, reason = check_url(url)
        if not allowed:
            return render_template_string(START_TEMPLATE, error="This address cannot be audited: " + str(reason))
        result = run_audit(url)
        context = _build_context(result)
        return render_template_string(REPORT_TEMPLATE, **context)
    except Exception:
        try:
            return render_template_string(START_TEMPLATE, error="Audit failed. Please try again.")
        except Exception:
            return make_response("Alecs QA Auditor", 500)


@app.route("/view/<audit_id>")
def view_saved_audit(audit_id):
    try:
        context = _load_saved_context(audit_id)
        if not context:
            return make_response("Not found", 404)
        return render_template_string(REPORT_TEMPLATE, **context)
    except Exception:
        return make_response("Not found", 404)


@app.route("/shots/<audit_id>/<filename>")
def shot(audit_id, filename):
    try:
        if not re.match(r"^[A-Za-z0-9_-]{8,}$", str(audit_id)):
            return make_response("Not found", 404)
        pattern = r"^[A-Za-z0-9_.-]+$"
        if not re.match(pattern, str(filename)) or str(filename).startswith("."):
            return make_response("Not found", 404)
        base = os.path.join(str(RUNS_DIR), str(audit_id))
        runs_resolved = Path(str(RUNS_DIR)).resolve()
        target_resolved = (Path(base) / str(filename)).resolve()
        try:
            target_resolved.relative_to(runs_resolved)
        except Exception:
            return make_response("Not found", 404)
        response = send_from_directory(base, filename)
        if str(filename).lower().endswith(".svg"):
            response.headers["Content-Type"] = "image/svg+xml"
            response.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response
    except Exception:
        return make_response("Not found", 404)


@app.route("/facts/<audit_id>")
def facts(audit_id):
    try:
        if not re.match(r"^[A-Za-z0-9_-]{8,}$", str(audit_id)):
            return make_response("Not found", 404)
        base = os.path.join(str(RUNS_DIR), str(audit_id))
        path = os.path.join(base, "measured_facts.json")
        if not os.path.isfile(path):
            return make_response("Not found", 404)
        runs_resolved = Path(str(RUNS_DIR)).resolve()
        path_resolved = Path(path).resolve()
        try:
            path_resolved.relative_to(runs_resolved)
        except Exception:
            return make_response("Not found", 404)
        return send_from_directory(base, "measured_facts.json")
    except Exception:
        return make_response("Not found", 404)


def _load_saved_context(audit_id):
    if not re.match(r"^[A-Za-z0-9_-]{8,}$", str(audit_id)):
        return None
    path = Path(str(RUNS_DIR)) / str(audit_id) / "result.json"
    runs_resolved = Path(str(RUNS_DIR)).resolve()
    path_resolved = path.resolve()
    try:
        path_resolved.relative_to(runs_resolved)
    except Exception:
        return None
    if not path_resolved.is_file():
        return None
    with open(path_resolved, "r", encoding="utf-8") as handle:
        result = json.load(handle)
    if not isinstance(result, dict):
        return None
    return _build_context(result)


@app.route("/export/<audit_id>.pdf")
def export_pdf(audit_id):
    try:
        context = _load_saved_context(audit_id)
        if not context:
            return make_response("Not found", 404)
        lang = str(request.args.get("lang", "ro") or "ro").lower()
        if lang not in ("ro", "en"):
            lang = "ro"
        html = build_export_html(
            lambda **kwargs: render_template_string(REPORT_TEMPLATE, **kwargs),
            context,
            audit_id,
            lang=lang,
        )
        run_dir = Path(str(RUNS_DIR)) / str(audit_id)
        pdf_bytes = generate_pdf_bytes(html, run_dir)
        filename = export_filename(context, audit_id, "pdf")
        response = make_response(pdf_bytes)
        response.headers["Content-Type"] = "application/pdf"
        response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
    except Exception as exc:
        try:
            return make_response("PDF export failed: " + str(exc)[:200], 500)
        except Exception:
            return make_response("PDF export failed", 500)


@app.route("/export/<audit_id>.docx")
def export_docx(audit_id):
    try:
        context = _load_saved_context(audit_id)
        if not context:
            return make_response("Not found", 404)
        lang = str(request.args.get("lang", "ro") or "ro").lower()
        if lang not in ("ro", "en"):
            lang = "ro"
        docx_bytes = generate_docx_bytes(context, audit_id, lang=lang)
        filename = export_filename(context, audit_id, "docx")
        response = make_response(docx_bytes)
        response.headers["Content-Type"] = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        response.headers["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
    except Exception as exc:
        try:
            return make_response("Word export failed: " + str(exc)[:200], 500)
        except Exception:
            return make_response("Word export failed", 500)


@app.route("/demo-broken/")
@app.route("/demo-broken/<path:name>")
def demo_broken(name="index.html"):
    try:
        if not name:
            name = "index.html"
        demo_dir = Path(__file__).resolve().parent / "demo_sites" / "broken"
        target = demo_dir / name
        if not target.is_file():
            return make_response("Not found", 404)
        return send_from_directory(str(demo_dir), name)
    except Exception:
        return make_response("Not found", 404)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5055, debug=False, threaded=True)
