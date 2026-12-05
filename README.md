<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=gradient&customColorList=12,6,20,24&height=220&section=header&text=Alecs%20QA%20Auditor&fontSize=52&fontColor=ffffff&fontAlignY=38&desc=Code%20measures%20·%20Muse%20Ember%20judges%20·%20EN%20%2B%20RO%20report&descAlignY=58&descSize=14" width="100%" alt="Alecs QA Auditor banner"/>

[![Typing SVG](https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=22&duration=2800&pause=900&color=F59E0B&center=true&vCenter=true&multiline=true&width=780&height=90&lines=Audit+profesional+în+1–3+minute;Codul+măsoară+·+Ember+judecă;Raport+bilingv+EN+%2B+RO)](https://github.com/alecssdeveloper1/Alecs-QA-Auditor)

<br/>

### 🌐 Limbă / Language

[![Română](https://img.shields.io/badge/🇷🇴_Română-002B7F?style=for-the-badge)](#-română)
[![English](https://img.shields.io/badge/🇬🇧_English-CF142B?style=for-the-badge)](#-english)

<br/>

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-local_UI-000000?style=for-the-badge&logo=flask&logoColor=white)
![Playwright](https://img.shields.io/badge/Playwright-Chromium-2EAD33?style=for-the-badge&logo=playwright&logoColor=white)
![License](https://img.shields.io/badge/license-AGPL--3.0-22C55E?style=for-the-badge&logo=gnu&logoColor=white)
[![GitHub stars](https://img.shields.io/github/stars/alecssdeveloper1/Alecs-QA-Auditor?style=for-the-badge&color=F59E0B&logo=github)](https://github.com/alecssdeveloper1/Alecs-QA-Auditor)

<br/>

![Muse Ember](https://img.shields.io/badge/Muse_Ember-1.0-EF4444?style=flat-square)
![EN+RO](https://img.shields.io/badge/Raport-EN%20%2B%20RO-0EA5E9?style=flat-square)
![Cost](https://img.shields.io/badge/Cost-~0.04–0.19%20USD-22C55E?style=flat-square)
![Speed](https://img.shields.io/badge/Durată-1–3%20min-8B5CF6?style=flat-square)
![Checks](https://img.shields.io/badge/Cerințe-~85-F97316?style=flat-square)

<br/>

**RO:** Audit de website local — codul măsoară, Muse Ember judecă, raport pentru proprietar în **engleză și română**.
**EN:** Local website audit — code measures, Muse Ember judges, owner report in **English and Romanian**.

<img src="https://user-images.githubusercontent.com/74038190/212284100-561aa473-3905-4a80-b561-0d28506553ee.gif" width="700" alt="animated divider">

</div>

<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=12,6,20&height=4" width="100%"/>

# 🇷🇴 Română

## ✨ Ce face

Lipești un URL. În 1–3 minute primești un raport cu notă, probleme prioritare, dovezi, fix-uri și checklist.

| | |
|:---:|:---|
| 📏 | **Codul măsoară** — Chromium headless, HTTP, SEO, TLS, WordPress, viteză, accesibilitate, trust (~85 cerințe, fără AI) |
| 🧠 | **Muse Ember judecă** — clasifică site-ul, explorează ca un vizitator, citește conținutul, prioritizează, scrie raportul |
| 📸 | **Dovezi** — screenshot-uri și carduri vizuale pentru findings |
| 🛠️ | **Fix-uri** — explicație simplă + cod gata de lipit (de revizuit) |
| 📄 | **Export client** — PDF și Word cu tot raportul (dovezi, detalii tehnice, fix-uri) |
| 🇷🇴 | **EN + RO** — interfață și raport bilingve |

Regula: **codul măsoară, Ember judecă**. Ember nu inventează findings acolo unde se poate verifica.

Demo original (upstream): https://youtu.be/tHzzVGFsk0Q

## 🚀 Instalare

```bash
git clone https://github.com/alecssdeveloper1/Alecs-QA-Auditor.git
cd Alecs-QA-Auditor

python -m venv .venv
# Windows:
.\.venv\Scripts\activate
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
python -m playwright install chromium

copy .env.example .env   # sau: cp .env.example .env
# editează .env → MODEL_API_KEY=cheia_ta_Meta
```

## ▶️ Utilizare

```bash
python app.py
```

Deschide **http://127.0.0.1:5055**, lipește URL-ul și pornește inspecția.

Poți testa și site-ul demo defect din aplicație (`/demo-broken/`).

Pe raport: **Descarcă PDF** / **Descarcă Word** (limbă RO sau EN). Include findings, dovezi (capturi + carduri), detalii tehnice, proof, fix-uri și checklist.

Rapoarte deja rulate: `http://127.0.0.1:5055/view/<audit_id>`.

## 📊 Cost tipic per audit

| Metrică | Interval |
|---|---|
| Durată | ~1–3 minute |
| Apeluri Ember | ~38–171 |
| Cost | ~0.04–0.19 USD |

## 🗂️ Fișiere cheie

| Fișier | Rol |
|---|---|
| `app.py` | Interfață web locală (EN/RO) |
| `pipeline.py` | Orchestrează auditul |
| `ember_client.py` | Singurul loc care apelează Muse Ember |
| `report.py` / `translate.py` | Raport + traducere română |
| `export_report.py` | Export PDF (Playwright) și Word (`python-docx`) |
| `checks_*.py`, `tls_check.py`, `pagespeed.py`… | Măsurători fără AI |
| `demo_sites/broken/` | Site demo intenționat defect |
| `context/MEMORY.md` | Memorie proiect (decizii, bug-uri, convenții) |

## 🔐 Securitate

- Ascultă doar pe `127.0.0.1:5055`
- Refuză adrese locale/private (`netguard.py`, `url_guard.py`)
- `.env` e în `.gitignore` — **nu comite cheia API**

## ⚠️ Limitări

- Tool local (nu e SaaS public)
- Estimările de cost sunt orientative, nu oferte
- Fix-urile Ember trebuie revizuite înainte de folosire
- Formulariile nu sunt trimise
- Judecățile de design/conținut pot greși — de aceea există verificare pe citate, mediană pe viziune și fact-check

## 📜 Upstream & licență

Fork după [Website QA Auditor Lite](https://github.com/Exa747/Muse-Ember-Hackathon-2026) (Muse Ember Hackathon 2026, Rodrigo Landa / Metrolux Solutions Inc).

**AGPL-3.0** — copyright original păstrat; acest fork (branding + localizare RO) e întreținut de **Alecs** ([@alecssdeveloper1](https://github.com/alecssdeveloper1)).
Orice serviciu derivat (inclusiv hosted) trebuie publicat sub aceeași licență. Vezi `LICENSE`.

<img src="https://user-images.githubusercontent.com/74038190/212284115-f47cd8ff-2ffb-4e04-b05e-b6f0c4555a7f.gif" width="100%" alt="animated line">

---

# 🇬🇧 English

## What it does

Paste a URL. In 1–3 minutes you get a graded report with top findings, evidence, fixes and a full checklist.

| | |
|:---:|:---|
| 📏 | **Code measures** — headless Chromium, HTTP, SEO, TLS, WordPress, speed, a11y, trust (~85 requirements, no AI) |
| 🧠 | **Muse Ember judges** — classifies the site, explores like a visitor, reads content, prioritizes, writes the report |
| 📸 | **Evidence** — screenshots and visual cards for findings |
| 🛠️ | **Fixes** — plain explanation + paste-ready code (review first) |
| 📄 | **Client export** — PDF and Word with the full report (evidence, technical detail, fixes) |
| 🇷🇴 | **EN + RO** — bilingual UI and report |

Rule: **code measures, Ember judges**. Ember does not invent findings where code can verify.

Upstream demo: https://youtu.be/tHzzVGFsk0Q

## Quick start

```bash
git clone https://github.com/alecssdeveloper1/Alecs-QA-Auditor.git
cd Alecs-QA-Auditor
python -m venv .venv && source .venv/bin/activate   # Windows: .\.venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium
cp .env.example .env   # set MODEL_API_KEY
python app.py
```

Open **http://127.0.0.1:5055** and paste a website URL. Try the built-in broken demo at `/demo-broken/`.

On the report: **Download PDF** / **Download Word** (RO or EN). Includes findings, evidence (screenshots + cards), technical detail, proof, fixes, and checklist.

Past runs: `http://127.0.0.1:5055/view/<audit_id>`.

## Typical cost

| Metric | Range |
|---|---|
| Duration | ~1–3 minutes |
| Ember calls | ~38–171 |
| Cost | ~0.04–0.19 USD |

## Security

- Listens only on `127.0.0.1:5055`
- Blocks local/private addresses
- Keep `MODEL_API_KEY` in `.env` (gitignored)

## Credits / upstream

- Based on [Muse-Ember-Hackathon-2026](https://github.com/Exa747/Muse-Ember-Hackathon-2026) by Rodrigo Landa / Metrolux Solutions Inc (AGPL-3.0)
- Runtime model: **muse-ember-1.0** via Meta Model API
- This public fork is maintained by **Alecs** ([@alecssdeveloper1](https://github.com/alecssdeveloper1))

## License

**AGPL-3.0** — original copyright retained. Hosted derivatives must stay AGPL. See `LICENSE`.

---

<img src="https://capsule-render.vercel.app/api?type=rect&color=gradient&customColorList=12,6,20&height=4" width="100%"/>

<div align="center">

### ☕ Donează / Donate

Dacă proiectul te ajută, poți susține dezvoltarea:

[![Wise](https://img.shields.io/badge/Wise-Donează-9FE870?style=for-the-badge&logo=wise&logoColor=black)](https://wise.com/pay/me/alexandrup104)
[![Revolut](https://img.shields.io/badge/Revolut-Donează-0075EB?style=for-the-badge&logo=revolut&logoColor=white)](https://revolut.me/alecss12)
[![GitHub Sponsors](https://img.shields.io/badge/GitHub_Sponsors-alecssdeveloper1-db61a2?style=for-the-badge&logo=githubsponsors&logoColor=white)](https://github.com/sponsors/alecssdeveloper1)

<br/>

### 📞 Contact

[![WhatsApp](https://img.shields.io/badge/WhatsApp-+40_732_159_658-25D366?style=for-the-badge&logo=whatsapp&logoColor=white)](https://wa.me/40732159658)
[![Telegram](https://img.shields.io/badge/Telegram-@alecss12-26A5E4?style=for-the-badge&logo=telegram&logoColor=white)](https://t.me/alecss12)
[![GitHub](https://img.shields.io/badge/GitHub-@alecssdeveloper1-181717?style=for-the-badge&logo=github&logoColor=white)](https://github.com/alecssdeveloper1)
[![Email](https://img.shields.io/badge/Email-alecssdeveloper@gmail.com-EA4335?style=for-the-badge&logo=gmail&logoColor=white)](mailto:alecssdeveloper@gmail.com)
[![Web](https://img.shields.io/badge/Web-megaesim.us-0EA5E9?style=for-the-badge&logo=googlechrome&logoColor=white)](https://www.megaesim.us)

</div>

<img src="https://capsule-render.vercel.app/api?type=waving&color=gradient&customColorList=12,6,20,24&height=120&section=footer" width="100%" alt="footer"/>
