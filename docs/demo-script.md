# Demo script (about 5 minutes)

Open two browser windows side by side: **left** for the paramedic (Ambulance A-12), **right** for the hospital (Central Hospital ED).

## 1. The unconscious patient (main story)

1. **Paramedic → New patient.** Type `1000000001`, then choose **Unconscious or unresponsive** → **Find records**.
   *Say:* "Both providers are asked at once. The reason is logged."
2. **Is this the patient?** → **Yes**.
   *Point out:* records stay hidden until identity is confirmed.
3. **Summary.** *Point out:*
   - Warfarin is listed first, and **the two records differ on the dose.** Both are shown, and neither is chosen for you.
   - Morphine allergy, with its source and date.
   - Each item shows where it came from and when it was recorded.
4. **Assess.** Tap **Fall** and **Head injury**. Enter BP 96/60, HR 62, RR 22, SpO2 94, Temp 36.4, GCS 11, AVPU **V**, Oxygen **No** → **Save vitals**.
   *Point out:* **Potential bleeding risk** (warfarin + fall), matching the slide 10 scenario, plus **Records differ: Warfarin dose**, and **NEWS2 8** appear. Tap **Why?** to show the evidence and protocol.
5. **Treat.** Tap **Morphine IV**. The recorded allergy blocks recording until "I have reviewed this" is ticked. Tap **Cancel**, then choose **Fentanyl IN** instead (related allergy, amber).
6. **Handover.** Choose **Central Hospital ED**, **10 min** → **Send handover**.
7. **Hospital window:** the handover appears within 5 seconds → **Confirm received**.
   **Paramedic window:** "Received by the hospital" appears.
8. **Close case.** *Say:* "Access to the record ends here."

## 2. When records are missing (safety)

- ID `1000000004`: NGHA is **offline**. A banner says information may be missing. The MOH record is from 2024 and is labelled **Old record**.
- Treat → **Ceftriaxone**: a **severe penicillin allergy** gives a critical cross-reaction alert.

## 3. Wrong-patient protection

- ID `1000000005`: the providers disagree on the date of birth, so the match is **blocked** and care continues without records.

## 4. Care never waits

- **Start care now, find records later** opens a case at once. Enter vitals first, then use **Find records** on the Summary tab.

## 5. Other quick cases

- `1000000003` + **Chest pain** → Treat → **GTN spray**: critical, because the patient takes sildenafil. Also shows the aspirin allergy and the ICD.
- `1000000002` + glucose **2.6** → low glucose alert that mentions insulin.

## 6. Supervisor

Sign out → **Supervisor**. Open the case: it shows the reason, **time to history**, every action with its time, the medicine given despite an alert, and when access ended. Mark it **Access appropriate**.
