# EMSIQ MVP

**Emergency Clinical Intelligence & Decision Support System**: *Every second counts. Every insight matters.*

**EMS** stands for Emergency Medical Services, and **IQ** for clinical intelligence and informed decisions.

When a patient can't speak for themselves, EMSIQ gives the paramedic the patient's key history in seconds. It shows allergies, blood thinners, conditions and implanted devices, combines them with the vital signs the paramedic enters, flags risks, and sends a structured handover to the receiving hospital.

> **Prototype.** All patients are synthetic. NGHA and MOH systems are **simulated**. There is no real integration and no official partnership. Not for clinical use.

## The demo in one minute

| Role | What they do |
|---|---|
| **Paramedic** | Enter the patient's ID and a reason for access → confirm identity → see the emergency summary → enter vital signs → treat (each medicine is checked first) → send the handover → close the case |
| **Hospital ED** | Receive the handover before the patient arrives and confirm receipt |
| **Supervisor** | Review every access: who, when, why, what was given, and any alerts that were overridden |

### Demo patients

| ID | Scenario | What it shows |
|---|---|---|
| `1000000001` | 78-year-old, fall, reduced consciousness | Blood thinner + fall = high bleeding risk. Records differ on warfarin dose. Morphine allergy |
| `1000000002` | 54-year-old, collapse | Insulin-treated diabetic. Enter glucose 2.6 to see the low-glucose alert |
| `1000000003` | 61-year-old, chest pain | Aspirin allergy. Sildenafil + GTN = critical. ICD on record |
| `1000000004` | 36-year-old, can't communicate | One provider offline. Old record flagged. Severe penicillin allergy |
| `1000000005` | Providers disagree on date of birth | Uncertain identity match is **blocked** |
| `1000000099` | Any unknown ID | No records found |
| *(no ID)* | **Start care now** | Care starts at once. Records can be found later from the Summary tab |

A step-by-step demo script is in [`docs/demo-script.md`](docs/demo-script.md).

| Emergency summary | Medicine check | Hospital handover |
|---|---|---|
| ![Summary](docs/screenshots/summary.png) | ![Medicine check](docs/screenshots/medicine-check.png) | ![Handover](docs/screenshots/hospital-handover.png) |

## Why EMSIQ

- **Saudi evidence:** in a 2025 qualitative study, 20 Saudi paramedics and EMTs in Riyadh and Makkah reported difficulty getting medical history and medicines, especially for older trauma patients with many medicines. ([Harthi et al., BMC Emergency Medicine 2025](https://doi.org/10.1186/s12873-024-01167-8))
- **International evidence:** after integrated EHR access was introduced for prehospital clinicians, records were opened 5,912 times across 41,582 calls, and use grew from 4.4% to 20% of encounters. ([PMC10876283](https://pmc.ncbi.nlm.nih.gov/articles/PMC10876283/))

## How the prototype covers the pitch

| Pitch | In the prototype |
|---|---|
| Workflow: Assess → Authenticate → Identify → Retrieve → Analyze → Handover | "Start care now" opens a case at once. The role-based login, reason for access, identity check, parallel lookup, rules and handover follow in order |
| Six core functions | Smart retrieval · Priority view (Summary tab) · Clinical intelligence (overview + NEWS2) · Risk detection (rules) · Decision support ("Consider…", protocol on "Why?") · Smart handover (ATMIST) |
| Wrong patient | Identity must be confirmed. **Uncertain matches are blocked** (demo `1000000005`) |
| Stale or conflicting data | Source and date on every item. "Old record" label. Dose conflicts are shown, with a request to confirm |
| False alerts / alert fatigue | Red only for critical alerts. "Got it" folds alerts away. Notes stay hidden until tapped |
| Unauthorized access | Roles, reason for access, audit log, supervisor review |
| Network failure | Offline providers are named. A lost connection shows "Continue standard care" |
| Overreliance or delay | Care starts before any lookup. The paramedic makes every decision |
| Validation: time to critical information | The supervisor sees "time to history" and how long the records lookup took for each case |
| Validation: rule safety, missing data, unauthorized access, audit completeness | 51 automated tests (`tests/`) |

## Run it on your computer

You need **Python 3.11 or newer** ([python.org/downloads](https://www.python.org/downloads/)).

```bash
# 1. Download the code
git clone https://github.com/algarni-ritaj/EMSIQ-mvp.git
cd EMSIQ-mvp

# 2. Create a private Python environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Mac / Linux:
source .venv/bin/activate

# 3. Install and start
pip install -r requirements.txt
python run.py
```

Open **http://localhost:8000**. Use a tablet-sized window (or a real tablet on the same Wi-Fi) for the paramedic view.

- **Start fresh:** stop the app, delete `instance/emsiq.db`, then start it again.
- **Two roles at once:** open the hospital view in a second browser window to watch the handover arrive live.

### Put it online (free link to share)

The repo includes `render.yaml` for [Render](https://render.com). Sign in with GitHub → **New** → **Blueprint** → pick this repository → **Deploy**. On the free plan the app sleeps when unused (the first visit takes about a minute), and demo data resets on restart.

### Optional: AI wording

Risk alerts **never** use AI. AI only rewords the short overview. Every AI sentence is checked against the recorded facts (no new numbers, medicines or instructions, and no dropped allergies or blood thinners). If the check fails, the template text is shown instead.

```bash
cp .env.example .env      # then put your key in OPENAI_API_KEY
```

Without a key, everything works using the template text.

## How it works

```
Paramedic tablet ──► EMSIQ API ──► Simulated NGHA ┐
      ▲                  │       └──► Simulated MOH  ┘  (asked in parallel, 2.5 s deadline)
      │                  ├─ merge: emergency fields only, source + date on every item
      │                  ├─ rules: allergies, interactions, NEWS2, bleeding, airway, glucose
      │                  ├─ audit log: every lookup, change and handover
      └──────────────────┴─► Hospital ED screen (structured ATMIST handover)
```

Details: [`docs/architecture.md`](docs/architecture.md) · Safety and privacy: [`docs/safety-and-privacy.md`](docs/safety-and-privacy.md) · Rules: [`docs/risk-rules.md`](docs/risk-rules.md)

## Project layout

```
app/
  providers/        simulated NGHA and MOH (synthetic JSON records)
  services/         retrieval, merge, NEWS2, risk rules, handover, AI guard, audit
  routes/           API for paramedic, hospital and supervisor roles
web/                the screens (plain HTML, CSS and JavaScript, no build step)
tests/              automated tests (pytest)
docs/               architecture, safety, rules, demo script, decisions
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
```

GitHub runs these automatically on every push and pull request.

## Team

Rana Yousef (Medicine, KSAU-HS) · Jood Aqeeli (Biochemistry, KAU) · Tala Aqeeli (Industrial Engineering, UJ) · Ritaj Bandar Algarni (Computer Science, KAU) · Lana Adel Sayed (Medicine, KSAU-HS) · Lamar Naif Alnefaie (Medicine, KSAU-HS)

## Before any real use

- Official approval and data-sharing agreements with each provider
- Real integration (for example HL7 FHIR) and technical validation
- Clinical sign-off of every rule against approved protocols. The protocol references here are **placeholders**.
- Real authentication (national SSO), encryption at rest, hosting inside Saudi Arabia, and a security review
- Assessment against the Saudi PDPL and applicable SFDA requirements
