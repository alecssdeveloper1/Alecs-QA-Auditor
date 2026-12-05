"""Full-report export to PDF and Word for client delivery."""

from __future__ import annotations

import io
import os
import re
from pathlib import Path

from pipeline import RUNS_DIR


def _safe_name(url_text, audit_id):
    try:
        host = re.sub(r"^https?://", "", str(url_text or ""), flags=re.I)
        host = host.split("/")[0].strip() or "audit"
        host = re.sub(r"[^A-Za-z0-9._-]+", "-", host).strip("-") or "audit"
    except Exception:
        host = "audit"
    return f"Alecs-QA-{host}-{audit_id}"


def _run_dir(audit_id):
    return Path(str(RUNS_DIR)) / str(audit_id)


def _rewrite_shot_urls(html, audit_id):
    pattern = re.compile(re.escape(f"/shots/{audit_id}/"))
    return pattern.sub("", html)


def _prepare_export_script(lang):
    lang = "ro" if str(lang).lower() == "ro" else "en"
    return f"""
<script>
(function() {{
  function expandAll() {{
    try {{
      if (typeof showLang === "function") {{ showLang("{lang}"); }}
      if (typeof showSource === "function") {{ showSource("all"); }}
      document.querySelectorAll("details").forEach(function(d) {{ d.setAttribute("open", ""); }});
      document.querySelectorAll(".showall-extra").forEach(function(el) {{ el.style.display = "block"; }});
      document.querySelectorAll(".show-all-btn").forEach(function(btn) {{
        try {{ if (typeof setShowAllText === "function") {{ setShowAllText(btn, true); }} }} catch (e) {{}}
      }});
      document.querySelectorAll(".export-hide").forEach(function(el) {{ el.style.display = "none"; }});
      document.body.classList.add("export-mode");
    }} catch (err) {{}}
  }}
  if (document.readyState === "loading") {{
    document.addEventListener("DOMContentLoaded", expandAll);
  }} else {{
    expandAll();
  }}
  window.addEventListener("load", expandAll);
}})();
</script>
"""


def _inject_export_assets(html, lang):
    css = """
<style id="export-print-css">
body.export-mode .lang-switch,
body.export-mode .export-bar,
body.export-mode .export-hide,
body.export-mode .lightbox,
body.export-mode .copy-btn { display: none !important; }
body.export-mode details { break-inside: avoid; }
body.export-mode .finding-compact,
body.export-mode .finding-item,
body.export-mode .take-row,
body.export-mode .shot,
body.export-mode .evidence-box { break-inside: avoid; page-break-inside: avoid; }
body.export-mode img { max-width: 100%; height: auto; }
body.export-mode .showall-extra { display: block !important; }
@media print {
  body { background: #fff !important; }
  a { color: inherit; text-decoration: none; }
}
</style>
"""
    script = _prepare_export_script(lang)
    if "</head>" in html:
        html = html.replace("</head>", css + "</head>", 1)
    else:
        html = css + html
    if "</body>" in html:
        html = html.replace("</body>", script + "</body>", 1)
    else:
        html = html + script
    return html


def build_export_html(render_html_fn, context, audit_id, lang="ro"):
    ctx = dict(context or {})
    ctx["export_mode"] = True
    ctx["export_lang"] = "ro" if str(lang).lower() == "ro" else "en"
    html = render_html_fn(**ctx)
    if not isinstance(html, str):
        html = str(html)
    html = _rewrite_shot_urls(html, audit_id)
    html = _inject_export_assets(html, ctx["export_lang"])
    return html


def generate_pdf_bytes(html, run_dir):
    from playwright.sync_api import sync_playwright

    run_path = Path(run_dir).resolve()
    base_url = run_path.as_uri()
    if not base_url.endswith("/"):
        base_url = base_url + "/"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.set_content(html, wait_until="load", timeout=120000)
            try:
                page.wait_for_timeout(800)
            except Exception:
                pass
            pdf_bytes = page.pdf(
                format="A4",
                print_background=True,
                margin={"top": "12mm", "right": "10mm", "bottom": "12mm", "left": "10mm"},
                prefer_css_page_size=False,
            )
        finally:
            browser.close()
    return pdf_bytes


def _docx_add_heading(doc, text, level=1):
    try:
        if text:
            doc.add_heading(str(text), level=level)
    except Exception:
        pass


def _docx_add_para(doc, text, bold=False):
    try:
        value = str(text or "").strip()
        if not value:
            return
        p = doc.add_paragraph()
        run = p.add_run(value)
        run.bold = bool(bold)
    except Exception:
        pass


def _docx_add_image(doc, path, width_inches=5.5):
    try:
        from docx.shared import Inches

        if path and Path(path).is_file():
            doc.add_picture(str(path), width=Inches(width_inches))
    except Exception:
        pass


def _pick_report(context, lang):
    reports = context.get("reports") if isinstance(context, dict) else {}
    if not isinstance(reports, dict):
        return {}
    key = "ro" if lang == "ro" else "en"
    report = reports.get(key) or reports.get("en") or {}
    return report if isinstance(report, dict) else {}


def _tr(context, text, lang):
    if lang != "ro":
        return str(text or "")
    translations = context.get("translations_ro") if isinstance(context, dict) else {}
    if isinstance(translations, dict) and text in translations:
        return str(translations.get(text) or text)
    return str(text or "")


def _clean_measured(text, lang="en"):
    value = str(text or "").strip()
    if not value:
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
    if len(value) > 220:
        return value[:217].rstrip() + "..."
    return value


def generate_docx_bytes(context, audit_id, lang="ro"):
    from docx import Document
    from docx.shared import Pt

    lang = "ro" if str(lang).lower() == "ro" else "en"
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    url = str(context.get("url") or "")
    grade = context.get("grade") if isinstance(context.get("grade"), dict) else {}
    report = _pick_report(context, lang)
    takes = context.get("takes") if isinstance(context.get("takes"), dict) else {}
    take_list = takes.get(lang) if isinstance(takes.get(lang), list) else takes.get("en") or []
    findings = report.get("findings") if isinstance(report.get("findings"), list) else []
    checklist = context.get("checklist") if isinstance(context.get("checklist"), list) else []
    what_works = context.get("what_works") if isinstance(context.get("what_works"), list) else []
    shopper = context.get("shopper") if isinstance(context.get("shopper"), dict) else {}
    site_profile = context.get("site_profile") if isinstance(context.get("site_profile"), dict) else {}
    facts = context.get("facts") if isinstance(context.get("facts"), dict) else {}
    evidence = context.get("evidence") if isinstance(context.get("evidence"), dict) else {}
    cards = context.get("cards_ro") if lang == "ro" and isinstance(context.get("cards_ro"), dict) else {}
    if not cards:
        cards = context.get("cards") if isinstance(context.get("cards"), dict) else {}
    proof_by_check = context.get("proof_by_check") if isinstance(context.get("proof_by_check"), dict) else {}
    not_checked_groups = context.get("not_checked_groups") if isinstance(context.get("not_checked_groups"), list) else []
    run_path = _run_dir(audit_id)

    title = "Alecs QA Auditor — Raport de inspecție" if lang == "ro" else "Alecs QA Auditor — Inspection report"
    _docx_add_heading(doc, title, 0)
    _docx_add_para(doc, url, bold=True)
    _docx_add_para(
        doc,
        (("Notă: " if lang == "ro" else "Grade: ") + str(grade.get("grade") or "")),
        bold=True,
    )
    if site_profile.get("type_plain") or site_profile.get("what_it_is"):
        inspected = "Inspectat ca: " if lang == "ro" else "Inspected as: "
        parts = []
        if site_profile.get("type_plain"):
            parts.append(_tr(context, site_profile.get("type_plain"), lang))
        if site_profile.get("what_it_is"):
            what = site_profile.get("what_it_is")
            what_disp = _tr(context, what, lang) if lang == "ro" else what
            if what_disp and what_disp != what and lang == "ro":
                parts.append(what_disp)
            elif lang == "en" and what:
                parts.append(str(what))
            elif lang == "ro" and what_disp and what_disp != what:
                parts.append(what_disp)
        _docx_add_para(doc, inspected + " ".join([p for p in parts if p]))

    _docx_add_heading(doc, "Pe scurt" if lang == "ro" else "At a glance", 1)
    _docx_add_para(doc, report.get("verdict") or "")
    _docx_add_para(
        doc,
        f"{grade.get('critical', 0)} / {grade.get('important', 0)} / {grade.get('minor', 0)} "
        + ("critice / importante / minore" if lang == "ro" else "critical / important / minor"),
    )
    _docx_add_para(
        doc,
        f"{grade.get('met', 0)} / {grade.get('checked', 0)} "
        + ("cerințe îndeplinite" if lang == "ro" else "requirements met"),
    )

    if take_list:
        _docx_add_heading(doc, "Ce contează cel mai mult" if lang == "ro" else "What matters most", 1)
        findings_by_check = {}
        for finding in findings:
            if isinstance(finding, dict) and finding.get("check"):
                findings_by_check[str(finding.get("check"))] = finding
        for index, take in enumerate(take_list, start=1):
            if not isinstance(take, dict):
                continue
            check = str(take.get("check") or "")
            finding = findings_by_check.get(check, {})
            title_f = finding.get("title") if isinstance(finding, dict) else check
            _docx_add_heading(doc, f"{index}. {title_f}", 2)
            _docx_add_para(doc, take.get("why") or "")
            img_name = ""
            if check in evidence and isinstance(evidence.get(check), dict):
                img_name = evidence[check].get("image") or ""
            if not img_name and check in cards and isinstance(cards.get(check), dict):
                img_name = cards[check].get("image") or ""
            if img_name:
                _docx_add_image(doc, run_path / img_name)

    _docx_add_heading(doc, "Tot ce e greșit" if lang == "ro" else "Everything that is wrong", 1)
    for finding in findings:
        if not isinstance(finding, dict):
            continue
        num = finding.get("num") or ""
        title_f = finding.get("title") or ""
        _docx_add_heading(doc, f"{num}. {title_f}".strip(), 2)
        sev = finding.get("severity") or ""
        cat = finding.get("category") or ""
        _docx_add_para(doc, f"{sev} · {_tr(context, cat, lang)}".strip(" ·"))
        _docx_add_para(doc, finding.get("plain") or "")
        if finding.get("fix_simple"):
            _docx_add_para(
                doc,
                (("Cum se remediază: " if lang == "ro" else "How to fix: ") + str(finding.get("fix_simple"))),
            )
        if finding.get("fix_technical"):
            _docx_add_para(doc, ("Detaliu tehnic: " if lang == "ro" else "Technical detail: ") + str(finding.get("fix_technical")))
        if finding.get("fact"):
            _docx_add_para(doc, _tr(context, finding.get("fact"), lang))
        try:
            low = float(finding.get("cost_low_usd") or 0)
            high = float(finding.get("cost_high_usd") or 0)
            if high > 0:
                _docx_add_para(doc, f"{'Cost aproximativ' if lang == 'ro' else 'Rough cost'} ${low:.2f} - ${high:.2f}")
        except Exception:
            pass
        check = str(finding.get("check") or "")
        lines = proof_by_check.get(check) if check else None
        if isinstance(lines, list) and lines:
            for line in lines[:8]:
                _docx_add_para(doc, "• " + _tr(context, line, lang))
        img_name = ""
        if check in evidence and isinstance(evidence.get(check), dict):
            img_name = evidence[check].get("image") or ""
        if not img_name and check in cards and isinstance(cards.get(check), dict):
            img_name = cards[check].get("image") or ""
        if img_name:
            _docx_add_image(doc, run_path / img_name)

    _docx_add_heading(doc, "Cât ar costa" if lang == "ro" else "What it would cost", 1)
    rec = str(facts.get("recommendation") or "")
    _docx_add_para(doc, rec, bold=True)
    try:
        _docx_add_para(
            doc,
            f"{'Reparație' if lang == 'ro' else 'Repair'}: "
            f"${float(facts.get('repair_total_low_usd') or 0):.2f} - ${float(facts.get('repair_total_high_usd') or 0):.2f}",
        )
        _docx_add_para(
            doc,
            f"{'Reconstrucție' if lang == 'ro' else 'Rebuild'}: "
            f"${float(facts.get('rebuild_low_usd') or 0):.2f} - ${float(facts.get('rebuild_high_usd') or 0):.2f}",
        )
    except Exception:
        pass
    _docx_add_para(doc, report.get("repair_or_rebuild") or "")

    if report.get("first_fix"):
        _docx_add_heading(doc, "Prioritate" if lang == "ro" else "Priority", 1)
        _docx_add_para(doc, report.get("first_fix"))

    if checklist:
        _docx_add_heading(doc, "Lista completă de verificare" if lang == "ro" else "Full checklist", 1)
        for entry in checklist:
            if not isinstance(entry, dict):
                continue
            status = str(entry.get("status") or "")
            mark = "✓" if status == "pass" else ("✗" if status == "fail" else "○")
            label = _tr(context, entry.get("label") or "", lang)
            measured = entry.get("measured") or ""
            if lang == "ro":
                measured = _tr(context, measured, lang)
            measured = _clean_measured(measured, lang)
            _docx_add_para(doc, f"{mark} {label}")
            if measured:
                _docx_add_para(doc, measured)

    if not_checked_groups:
        _docx_add_heading(doc, "Neverificat de data aceasta" if lang == "ro" else "Not checked this time", 1)
        for group in not_checked_groups:
            if not isinstance(group, dict):
                continue
            reason = group.get("reason_ro") if lang == "ro" else group.get("reason_display")
            _docx_add_para(doc, f"{reason} ({group.get('count', 0)})", bold=True)
            for item in group.get("labels") or []:
                if isinstance(item, dict):
                    label = item.get("label_ro") if lang == "ro" else item.get("label")
                    _docx_add_para(doc, "• " + str(label or ""))

    if what_works:
        _docx_add_heading(doc, "Ce funcționează" if lang == "ro" else "What works", 1)
        for item in what_works:
            _docx_add_para(doc, "✓ " + _tr(context, item, lang))

    if shopper.get("ran"):
        _docx_add_heading(doc, "Cum arată pentru un client" if lang == "ro" else "How it looks for a customer", 1)
        goal = shopper.get("goal") or site_profile.get("visitor_goal") or ""
        goal_disp = _tr(context, goal, lang)
        if shopper.get("reached_goal"):
            _docx_add_para(
                doc,
                (("ATINS — obiectiv: " if lang == "ro" else "REACHED — goal: ") + str(goal_disp)),
                bold=True,
            )
        else:
            _docx_add_para(
                doc,
                (("BLOCAT — obiectiv: " if lang == "ro" else "STUCK — goal: ") + str(goal_disp)),
                bold=True,
            )
        if shopper.get("evidence"):
            _docx_add_para(doc, _tr(context, shopper.get("evidence"), lang))
        for step in shopper.get("steps") or []:
            if not isinstance(step, dict):
                continue
            action = _tr(context, step.get("action") or "", lang)
            _docx_add_para(doc, f"Pas {step.get('n', '')}: {action}")
            shot = step.get("screenshot") or step.get("image") or ""
            if shot:
                _docx_add_image(doc, run_path / shot, width_inches=4.5)

    visual = facts.get("visual") if isinstance(facts.get("visual"), list) else []
    if visual:
        _docx_add_heading(doc, "Capturi de ecran" if lang == "ro" else "Screenshots", 1)
        for item in visual:
            if not isinstance(item, dict):
                continue
            name = item.get("name") or ""
            score = item.get("quality_score")
            label = f"{name} — {score}/10" if score is not None else str(name)
            _docx_add_para(doc, label, bold=True)
            if name:
                png = run_path / f"{name}.png"
                if png.is_file():
                    _docx_add_image(doc, png, width_inches=5.2)

    _docx_add_heading(doc, "Notă" if lang == "ro" else "Note", 1)
    if lang == "ro":
        _docx_add_para(
            doc,
            "Costurile de reparație sunt estimări aproximative de piață, nu o ofertă. "
            "Fiecare măsurătoare din acest raport a fost făcută de cod; Muse Ember a judecat ce a văzut și a scris explicațiile. "
            "Raport generat de Alecs QA Auditor.",
        )
    else:
        _docx_add_para(
            doc,
            "Repair costs are rough market estimates, not a quote. "
            "Every measurement in this report was taken by code; Muse Ember judged what it saw and wrote the explanations. "
            "Report generated by Alecs QA Auditor.",
        )

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def export_filename(context, audit_id, ext):
    return _safe_name(context.get("url") if isinstance(context, dict) else "", audit_id) + "." + ext.lstrip(".")
