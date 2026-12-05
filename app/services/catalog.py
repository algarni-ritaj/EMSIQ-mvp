"""Fixed lists used by the screens and the rules. All demo values."""

ACCESS_REASONS = [
    {"id": "unconscious", "label": "Unconscious or unresponsive"},
    {"id": "cannot_communicate", "label": "Cannot communicate"},
    {"id": "confused", "label": "Confused or altered"},
    {"id": "consented", "label": "Patient agreed"},
]

COMPLAINTS = [
    {"id": "fall", "label": "Fall"},
    {"id": "head_injury", "label": "Head injury"},
    {"id": "trauma", "label": "Trauma / collision"},
    {"id": "collapse", "label": "Collapse"},
    {"id": "chest_pain", "label": "Chest pain"},
    {"id": "breathing", "label": "Breathing difficulty"},
    {"id": "stroke", "label": "Stroke symptoms"},
    {"id": "seizure", "label": "Seizure"},
    {"id": "allergic_reaction", "label": "Allergic reaction"},
    {"id": "abdominal_pain", "label": "Abdominal pain"},
]

TRAUMA_COMPLAINTS = {"fall", "head_injury", "trauma"}

MEDICATION_CLASS_LABELS = {
    "anticoagulant": "Blood thinner",
    "antiplatelet": "Antiplatelet",
    "beta_blocker": "Beta-blocker",
    "insulin": "Insulin",
    "sulfonylurea": "Sulfonylurea",
    "pde5_inhibitor": "PDE5 inhibitor",
    "statin": "Statin",
    "biguanide": "Diabetes tablet",
    "thyroid": "Thyroid",
    "beta2_agonist": "Reliever inhaler",
    "inhaled_steroid": "Preventer inhaler",
}

HIGH_RISK_CLASSES = {
    "anticoagulant",
    "antiplatelet",
    "insulin",
    "sulfonylurea",
    "pde5_inhibitor",
    "beta_blocker",
}

# Medicines a paramedic may give. "classes" drive allergy and interaction checks.
EMS_DRUGS = [
    {"id": "oxygen", "name": "Oxygen", "classes": ["oxygen"], "default_dose": "15 L/min"},
    {"id": "aspirin", "name": "Aspirin", "classes": ["salicylate", "nsaid"], "default_dose": "300 mg"},
    {"id": "gtn", "name": "GTN spray", "classes": ["nitrate"], "default_dose": "400 mcg"},
    {"id": "salbutamol", "name": "Salbutamol nebuliser", "classes": ["beta2_agonist"], "default_dose": "5 mg"},
    {"id": "adrenaline", "name": "Adrenaline IM", "classes": ["sympathomimetic"], "default_dose": "0.5 mg"},
    {"id": "glucose_gel", "name": "Oral glucose gel", "classes": ["glucose"], "default_dose": "15 g"},
    {"id": "dextrose", "name": "Dextrose 10% IV", "classes": ["glucose"], "default_dose": "100 mL"},
    {"id": "glucagon", "name": "Glucagon IM", "classes": ["glucagon"], "default_dose": "1 mg"},
    {"id": "paracetamol", "name": "Paracetamol IV", "classes": ["paracetamol"], "default_dose": "1 g"},
    {"id": "ibuprofen", "name": "Ibuprofen", "classes": ["nsaid"], "default_dose": "400 mg"},
    {"id": "morphine", "name": "Morphine IV", "classes": ["opioid"], "default_dose": "2.5 mg"},
    {"id": "fentanyl", "name": "Fentanyl IN", "classes": ["opioid"], "default_dose": "50 mcg"},
    {"id": "ondansetron", "name": "Ondansetron", "classes": ["antiemetic"], "default_dose": "4 mg"},
    {"id": "txa", "name": "Tranexamic acid", "classes": ["antifibrinolytic"], "default_dose": "1 g"},
    {"id": "amiodarone", "name": "Amiodarone", "classes": ["antiarrhythmic"], "default_dose": "300 mg"},
    {"id": "ceftriaxone", "name": "Ceftriaxone", "classes": ["beta_lactam", "cephalosporin"], "default_dose": "2 g"},
    {"id": "saline", "name": "Sodium chloride 0.9%", "classes": ["fluid"], "default_dose": "250 mL"},
]

PROCEDURES = [
    {"id": "iv_access", "name": "IV access"},
    {"id": "airway_adjunct", "name": "Airway adjunct"},
    {"id": "c_spine", "name": "Spinal motion restriction"},
    {"id": "splint", "name": "Splint"},
    {"id": "ecg_12", "name": "12-lead ECG"},
    {"id": "defib_pads", "name": "Defibrillator pads on"},
    {"id": "cpr", "name": "CPR"},
    {"id": "wound_care", "name": "Bleeding control"},
]

# Recorded allergy substance -> drug classes it covers (exact) and
# classes with possible cross-reactivity (related).
ALLERGY_MAP = {
    "aspirin": {"exact": {"salicylate"}, "related": {"nsaid"}},
    "nsaid": {"exact": {"nsaid"}, "related": {"salicylate"}},
    "ibuprofen": {"exact": set(), "related": {"nsaid", "salicylate"}},
    "penicillin": {"exact": set(), "related": {"beta_lactam"}},
    "morphine": {"exact": set(), "related": {"opioid"}},
    "codeine": {"exact": set(), "related": {"opioid"}},
    "opioids": {"exact": {"opioid"}, "related": set()},
    "paracetamol": {"exact": {"paracetamol"}, "related": set()},
    "ceftriaxone": {"exact": set(), "related": {"cephalosporin", "beta_lactam"}},
}

HOSPITALS = [
    {"id": "central", "name": "Central Hospital ED (simulated)"},
    {"id": "north", "name": "North Hospital ED (simulated)"},
]

DEMO_PATIENTS = [
    {"national_id": "1000000001", "hint": "Fall, reduced consciousness"},
    {"national_id": "1000000002", "hint": "Collapse, diabetic"},
    {"national_id": "1000000003", "hint": "Chest pain, cardiac history"},
    {"national_id": "1000000004", "hint": "One provider offline, old record"},
    {"national_id": "1000000005", "hint": "Records disagree on identity (blocked)"},
    {"national_id": "1000000099", "hint": "No records found"},
]


def drug_by_id(drug_id: str) -> dict | None:
    return next((d for d in EMS_DRUGS if d["id"] == drug_id), None)


def procedure_by_id(procedure_id: str) -> dict | None:
    return next((p for p in PROCEDURES if p["id"] == procedure_id), None)


def hospital_by_id(hospital_id: str) -> dict | None:
    return next((h for h in HOSPITALS if h["id"] == hospital_id), None)


def complaint_label(complaint_id: str) -> str:
    return next((c["label"] for c in COMPLAINTS if c["id"] == complaint_id), complaint_id)


def reason_label(reason_id: str) -> str:
    if not reason_id:
        return "No record access"
    return next((r["label"] for r in ACCESS_REASONS if r["id"] == reason_id), reason_id)
