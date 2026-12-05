"""Checks AI wording against the source facts before it is shown.

AI may reword. It may not add numbers, medicines or instructions, and it may
not drop allergies or blood thinners. Anything that fails falls back to the
template text.
"""

import re

from app.services.catalog import EMS_DRUGS

NUMBER = re.compile(r"\d+(?:\.\d+)?")
ORDERS = re.compile(r"\b(give|administer|must|should|start|stop|prescribe)\b", re.IGNORECASE)
MAX_LENGTH = 450

COMMON_DRUG_WORDS = {
    "warfarin",
    "apixaban",
    "rivaroxaban",
    "dabigatran",
    "heparin",
    "enoxaparin",
    "clopidogrel",
    "ticagrelor",
    "aspirin",
    "insulin",
    "metformin",
    "gliclazide",
    "metoprolol",
    "bisoprolol",
    "atenolol",
    "sildenafil",
    "tadalafil",
    "morphine",
    "fentanyl",
    "codeine",
    "penicillin",
    "amoxicillin",
    "ceftriaxone",
    "gtn",
    "nitroglycerin",
    "adrenaline",
    "epinephrine",
    "amiodarone",
    "salbutamol",
    "ibuprofen",
    "paracetamol",
    "naloxone",
    "midazolam",
    "ketamine",
    "glucagon",
}


def drug_lexicon(extra_names: list[str]) -> set[str]:
    words = set(COMMON_DRUG_WORDS)
    for drug in EMS_DRUGS:
        words.add(drug["name"].split()[0].lower())
    for name in extra_names:
        words.add(name.split()[0].lower())
    return words


def _numbers(text: str) -> set[str]:
    return {n.rstrip("0").rstrip(".") if "." in n else n for n in NUMBER.findall(text)}


def check(candidate: str, source: str, required_terms: list[str], lexicon: set[str]) -> list[str]:
    problems = []
    if not candidate or not candidate.strip():
        return ["Empty response"]
    if len(candidate) > MAX_LENGTH:
        problems.append("Too long")
    new_numbers = _numbers(candidate) - _numbers(source)
    if new_numbers:
        problems.append(f"New numbers: {', '.join(sorted(new_numbers))}")
    lowered_candidate = candidate.lower()
    lowered_source = source.lower()
    for word in sorted(lexicon):
        if re.search(rf"\b{re.escape(word)}\b", lowered_candidate) and word not in lowered_source:
            problems.append(f"New medicine: {word}")
    for term in required_terms:
        if term.lower() not in lowered_candidate:
            problems.append(f"Missing: {term}")
    if ORDERS.search(candidate):
        problems.append("Contains an instruction")
    return problems
