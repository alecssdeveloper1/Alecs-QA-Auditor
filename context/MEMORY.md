# Alecs QA Auditor — Memorie proiect

- **Ce este:** fork personalizat (Alecs) al Muse Ember Website QA Auditor, raport bilingv EN+RO
- **Repo:** https://github.com/alecssdeveloper1/Alecs-QA-Auditor
- **Local:** `d:\audit\qa-auditor-alecs`, server Flask `http://127.0.0.1:5055`
- **Licență upstream:** AGPL-3.0
- **Limbă UI agent:** răspunsurile către utilizator sunt mereu în română

## Workflow obligatoriu

1. După **orice** modificare (cod, docs, skills, config): actualizează această memorie dacă e relevant
2. Commit + push pe `main` (GitHub) **imediat**, în același tur — fără cerere separată
3. Nu lăsa niciodată schimbări doar locale; sync cu https://github.com/alecssdeveloper1/Alecs-QA-Auditor e implicit

## Skills locale

- `.agents/skills/dieter-rams-design` — principii Dieter Rams pentru UI/design („Less, but better”); instalat 2026-12-03 din `FujiwaraChoki/dieter-rams-design`

## Stack

- Python + Flask (`app.py`), Playwright Chromium, Muse Ember (API key)
- Pipeline: measure → vision → report → translate RO → priority takes
- Rezultate: `runs/<audit_id>/result.json` + screenshots
- Reafișare raport fără re-audit: `/view/<audit_id>`
- Export client: `/export/<audit_id>.pdf?lang=ro|en` și `/export/<audit_id>.docx?lang=ro|en` (butoane pe raport; PDF via Playwright print full HTML expanded; Word via `python-docx`)
- Export include: findings + detaliu tehnic + proof + fix_code + dovezi (PNG + SVG convertite) + checklist + shopper + pagini interne + capturi
- README documentează export PDF/Word, `/view/<audit_id>` și `export_report.py`
- Butoane export vizibile: lângă „Audit nou” (PDF/Word) + bară sub limba (RO/EN); `body.export-mode .export-hide` le ascunde la print

## Convenții RO importante

- Finding EN: `id="finding-{{check}}"`; finding RO: `id="finding-ro-{{check}}"`
- Link „Detaliu complet” → `#finding-ro-…`; `openFinding()` alege ID-ul după `currentLang`
- Stamp-uri RO în template: Unicode real (`NECESITĂ LUCRU`), nu entități HTML în `{{ }}` (altfel apar `NECESIT&#258;`)
- Rezumat compact: folosește `first_sentence()` — nu `plain.split(".")[0]` (taie zecimalele tip `6.36`)
- „Pixel” (tracking) nu se traduce ca „pantofi”; post-fix `_fix_ro_pixel_shoes()` + reguli în `translate.py` / `priority.py`
- Diacritice RO: ș ț ă î â (virgulă jos), nu cedilla spaniolă ţ/ş
- `what_it_is` / `type_plain` trebuie colectate la traducere (`translate.py`)

## Bug-uri deja rezolvate (istoric)

### 2026-12-03 — False positive: „Termeni si conditii” ca typo/șablon

- Cauză: Ember marca lipsa diacriticelor din etichete legale/nav ca typo → `inner_pages_content` Important
- Fix: regulă în prompt + `_is_benign_ro_nav_or_legal_label()` (filtrează typo/placeholder/template pe etichete tip Termeni/Politica/GDPR)
- Completat `_fixed_ro_pairs` pentru etichete checklist rămase în EN

### 2026-12-03 — False positive: politica de confidențialitate „neterminată”

- Cauză: review-ul citea tot HTML-ul paginii (header Woodmart + meniu mobil) și trata chrome ca text de politică (`ADD ANYTHING HERE…`, `Constructor antet…`)
- Politica reală din `<main>` e OK; placeholder-ele sunt în header/meniu
- Fix: `_extract_privacy_body_html` + filtrare quote chrome; `looks_unfinished` doar dacă rămân probleme din corpul politicii
- Finding-ul separat `content_placeholders` pentru meniul mobil rămâne valid

### 2026-12-03 — Neverificat: entități HTML + timeout-uri urâte

- Cauză: entități HTML în expresii Jinja pentru „cerință” → autoescape → text literal pe ecran
- Fix: Unicode `cerință` / `cerințe`; mesaje timeout/429 prietenoase via `_friendly_not_checked_reason`

### 2026-12-03 — Inspectat ca amestecat EN/RO

- Cauză: `what_it_is` lipsea din `translations.ro` → fallback EN lângă „un magazin online”
- Fix: `ro_or_blank()` ascunde descrierea EN în UI RO; `ro_lookup()` înlocuiește `visitor_goal` EN din texte measured
- Viitoare audituri: `what_it_is` e în batch-ul de traducere
- Timeout HTTP principal ridicat 15s → 25s (`checks_http`, `checks_seo`, `checks_trust`, `crawl`) pentru mai puține „Neverificat” pe site-uri lente

### 2026-12-03 — Detaliu complet mort

- Cauză: link-ul RO ducea la finding EN (ascuns)
- Fix: href `finding-ro-` + `openFinding` language-aware

### 2026-12-03 — Calitate text RO în raport

- Stamp HTML escape → Unicode
- Compact plain tăiat la zecimale → `first_sentence`
- Pantofii Google/TikTok → Pixeli
- Prompt translate: păstrează Pixel; `what_it_is` în batch

### Anterior — Detecție RO / UI

- Privacy/contact keywords RO (`checks_browser`, `checks_http`)
- DMARC `p=none` clarificat (nu „lipsă”)
- Curățare resturi spaniole în UI
- Mapare context `es`→`ro` (raport gol)
- Ruta `/view` pentru audituri salvate

## Fișiere cheie

| Fișier | Rol |
|---|---|
| `app.py` | UI Flask, template raport, `_build_context`, `openFinding` |
| `pipeline.py` | orchestrare audit |
| `translate.py` | EN→RO batch |
| `priority.py` | top takes + why |
| `findings*.py` | findings din măsurători |
| `checks_*.py` | măsurători browser/HTTP |
| `netguard.py` | guard rețea |
| `runs/` | output local (nu pe GitHub) |

## Git / identitate

- Remote: `origin` → `alecssdeveloper1/Alecs-QA-Auditor`
- Branch: `main`
- Dacă lipsește `user.email` local: folosește env `GIT_AUTHOR_*` / `GIT_COMMITTER_*` pe commit (nu modifica `git config`)
- Autor cunoscut din istoric: Alecs `<alecssdeveloper@gmail.com>`

## Note operaționale

- `.env` cu chei API (nu comite)
- Server: `.\.venv\Scripts\python app.py` pe port 5055
- Restart după schimbări în `app.py` (nu e debug reload)
