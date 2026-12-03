# Alecs QA Auditor

Audit profesional de website în **1–3 minute**, cu raport bilingv **engleză + română**.

Fork personalizat de Alecs (`alecssdeveloper1`), pe baza proiectului open-source [Website QA Auditor Lite](https://github.com/Exa747/Muse-Ember-Hackathon-2026) (Muse Ember Hackathon 2026, Rodrigo Landa / Metrolux Solutions Inc).

Demo original: https://youtu.be/tHzzVGFsk0Q

## Ce face

1. **Codul măsoară** — Chromium headless, HTTP, SEO, TLS, WordPress, viteză, accesibilitate, trust (~85 cerințe, fără AI).
2. **Muse Ember judecă** — clasifică site-ul, explorează ca un vizitator, citește conținutul, prioritizează, scrie raportul și fix-urile.
3. **Raport EN + RO** — notă (RESPINS → EXCELENT), constatări cu dovezi, costuri estimate, checklist, fact-check.

Regula: *codul măsoară, Ember judecă*. Ember nu inventează findings acolo unde se poate verifica.

## Pentru cine

MSP-uri, agenții și developeri care vor un pre-screening rapid. Poate deveni self-service (bring-your-own-key) — toate apelurile trec prin `ember_client.py`.

## Cerințe

- Python **3.11+**
- Cheie **Meta Model API** (`MODEL_API_KEY`) pentru Muse Ember
- Playwright / Chromium

## Instalare

```bash
git clone https://github.com/alecssdeveloper1/Alecs-QA-Auditor.git
cd Alecs-QA-Auditor

pip install -r requirements.txt
python -m playwright install chromium

copy .env.example .env
# editează .env și pune MODEL_API_KEY=...
```

## Rulare

```bash
python app.py
```

Deschide **http://127.0.0.1:5055**, lipește un URL și pornește inspecția.

Poți testa și site-ul demo defect din aplicație (`/demo-broken/`).

## Limbi

- Interfața: **English** / **Română** (comutator pe pagina de start și în raport)
- Raportul generat: **EN + RO** (scriere + traducere prin Muse Ember)

## Cost tipic per audit

| Metrică | Interval |
|---|---|
| Durată | ~1–3 minute |
| Apeluri Ember | ~38–171 |
| Cost | ~0.04–0.19 USD |

## Structură (fișiere cheie)

| Fișier | Rol |
|---|---|
| `app.py` | Interfață web locală (EN/RO) |
| `pipeline.py` | Orchestrează auditul |
| `ember_client.py` | Singurul loc care apelează Muse Ember |
| `report.py` / `translate.py` | Raport + traducere română |
| `checks_*.py`, `tls_check.py`, `pagespeed.py`… | Măsurători fără AI |
| `demo_sites/broken/` | Site demo intenționat defect |

## Securitate

- Ascultă doar pe `127.0.0.1:5055`
- Refuză adrese locale/private pe request-uri (`netguard.py`, `url_guard.py`)
- `.env` este în `.gitignore` — nu comite cheia API

## Licență

Codul original: Copyright (C) 2026 Rodrigo Landa — **AGPL-3.0**.

Acest fork: personalizare și localizare română de **Alecs** (2026), tot sub **AGPL-3.0**.
Orice serviciu derivat (inclusiv hosted) trebuie publicat sub aceeași licență. Vezi `LICENSE`.

## Limitări

- Tool local (nu e SaaS public)
- Estimările de cost sunt orientative, nu oferte
- Fix-urile generate de Ember trebuie revizuite înainte de folosire
- Formulariile nu sunt trimise (nu se testează submit-ul)
- Judecățile de design/conținut pot greși — de aceea există verificare pe citate, mediană pe viziune și fact-check

## Credite

- Proiect original: Rodrigo Landa / Metrolux Solutions Inc — Muse Ember Hackathon 2026
- Fork RO + branding: **Alecs** (`alecssdeveloper1`)
- Model runtime: **muse-ember-1.0** via Meta Model API
