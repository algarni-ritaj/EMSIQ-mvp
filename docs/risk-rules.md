# Risk rules

All rules are deterministic code in `app/services/rules.py`. Every alert shows its evidence (what triggered it and where that came from) and a protocol reference.

> **Every protocol reference is a placeholder.** Each one must be replaced with the approved Saudi Red Crescent Authority or MOH protocol and signed off clinically.

## Case alerts

| Rule | Trigger | Level |
|---|---|---|
| Potential bleeding risk | Blood thinner **and** (fall, head injury, trauma, stroke symptoms or reduced consciousness). Asks the paramedic to review the protocol and confirm current medication status | Critical |
| Records differ | Providers disagree on the dose of a high-risk medicine. Asks the paramedic to confirm the current dose | Warning |
| Takes a blood thinner | Blood thinner, no trigger | Note |
| Increased bleeding risk | Antiplatelet + fall or injury | Warning |
| Airway at risk | GCS ≤ 8, or AVPU P or U | Critical |
| Low blood pressure | Systolic < 90 | Critical |
| Shock index | HR ÷ systolic ≥ 1.0 | Warning |
| Heart rate may not rise with shock | Beta-blocker + (injury, systolic < 100 or HR < 50) | Warning |
| Low blood glucose | < 4.0 mmol/L (mentions insulin or sulfonylurea if taken) | Critical |
| Very high blood glucose | > 20 mmol/L | Warning |
| Low oxygen saturation | SpO2 < 92% | Warning |
| NEWS2 | ≥ 7 critical, 5–6 warning | Critical / Warning |
| Implanted cardiac device | ICD or pacemaker on record | Note |
| PDE5 inhibitor | Sildenafil-type medicine + chest pain | Warning |
| Identity details differ | Providers disagree on name, date of birth or sex | Critical |

## Medicine checks (before recording a medicine)

| Rule | Trigger | Level |
|---|---|---|
| Recorded allergy | Medicine matches an allergy | Critical |
| Related allergy | Cross-reaction class (for example penicillin → ceftriaxone, morphine → fentanyl) | Warning, **critical if the allergy is severe** |
| Nitrate + PDE5 inhibitor | GTN with sildenafil-type medicine | Critical |
| Nitrate + low BP | GTN with systolic < 90 | Critical |
| Bleeding interaction | Aspirin or NSAID with a blood thinner | Warning |
| NSAID + kidney disease | Ibuprofen with kidney disease | Warning |
| Opioid caution | Opioid with RR < 10, reduced consciousness or systolic < 90 | Warning |
| Amiodarone + beta-blocker | | Warning |
| Allergy list may be incomplete | A provider was unavailable | Note |
| Allergies unknown | No records | Note |
| Already given | Same medicine already recorded in this case | Note |

## Keeping alerts calm

- Red is used only for critical alerts. Notes are folded away ("Show 1 note").
- "Got it" folds an alert away. It stays in the handover and the audit log.
- "Why?" shows the evidence and protocol only when asked.
- There are no sounds, flashing or pop-ups. The only pop-up is the medicine check, because that is the moment it matters.
