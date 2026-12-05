# Architecture

## Components

| Part | Where | Job |
|---|---|---|
| Screens | `web/` | Paramedic (tablet), hospital ED and supervisor views. Plain ES modules, no build step |
| API | `app/routes/` | Role-checked endpoints. Flask + SQLite |
| Provider adapters | `app/providers/` | Simulated NGHA and MOH. Each one can be online, offline or slow per patient |
| Retrieval | `app/services/retrieval.py` | Asks every provider in parallel with one deadline |
| Merge | `app/services/merge.py` | Keeps emergency fields only. Adds the source and date to every item. Flags dose conflicts, old records and identity mismatches |
| Rules | `app/services/rules.py`, `news2.py` | Deterministic risk alerts and medicine checks |
| Overview | `app/services/overview.py`, `ai.py`, `fact_guard.py` | Template sentence, optionally reworded by AI and checked against the facts |
| Handover | `app/services/handover.py` | ATMIST + history + records used |
| Audit | `app/services/audit.py` | Every lookup, change, override and handover |

## Data flow

```mermaid
sequenceDiagram
    participant P as Paramedic
    participant A as EMS-Link API
    participant N as NGHA (simulated)
    participant M as MOH (simulated)
    participant H as Hospital ED
    P->>A: ID + reason for access
    A->>A: audit: record_lookup (reason)
    par
        A->>N: fetch record
        A->>M: fetch record
    end
    A->>A: merge emergency fields only, discard the rest
    A-->>P: "Is this the patient?" (name, age, sex only)
    P->>A: confirm
    A-->>P: emergency summary + alerts
    P->>A: complaint, vital signs, treatment
    A-->>P: updated alerts (rules), NEWS2
    P->>A: send handover
    A->>H: structured handover
    H->>A: confirm received
    P->>A: close case (access ends)
```

## Case states

`verify` → `active` → `handed_over` → `closed`

- **verify:** only name, age, sex and masked ID are shown.
- **active:** the full emergency summary is shown, and the case can be edited.
- **handed_over:** read-only, waiting for or confirmed by the hospital.
- **closed:** the paramedic can no longer see the record. The supervisor can still review the case.

## Swapping in real systems later

Each provider only needs a `fetch(national_id) -> dict | None` method that returns the same shape as `app/providers/data/*.json`. A real adapter would map an HL7 FHIR `Patient` / `AllergyIntolerance` / `MedicationStatement` / `Condition` / `Procedure` / `Device` bundle into that shape. Nothing else changes.
