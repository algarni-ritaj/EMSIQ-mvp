from app.config import load_settings
from app.services import ai, fact_guard
from app.services.overview import build_overview

SOURCE = "78-year-old male. Fall. GCS 11. Takes Warfarin (blood thinner). Allergy: Morphine."
LEXICON = fact_guard.drug_lexicon(["Warfarin"])


def test_good_rewording_passes():
    candidate = "A 78-year-old man who fell, GCS 11, on Warfarin (blood thinner), allergic to Morphine."
    assert fact_guard.check(candidate, SOURCE, ["Warfarin", "Morphine"], LEXICON) == []


def test_new_number_is_rejected():
    problems = fact_guard.check("78-year-old, GCS 9, Warfarin, Morphine allergy.", SOURCE, [], LEXICON)
    assert any("New numbers" in p for p in problems)


def test_new_medicine_is_rejected():
    problems = fact_guard.check("78-year-old on Warfarin and Apixaban. Morphine allergy.", SOURCE, [], LEXICON)
    assert any("apixaban" in p for p in problems)


def test_dropped_allergy_is_rejected():
    problems = fact_guard.check("78-year-old on Warfarin after a fall.", SOURCE, ["Warfarin", "Morphine"], LEXICON)
    assert "Missing: Morphine" in problems


def test_instructions_are_rejected():
    problems = fact_guard.check("Give TXA now. Warfarin. Morphine.", SOURCE, [], LEXICON)
    assert "Contains an instruction" in problems


def _state():
    return {
        "summary": {
            "found": True,
            "identity": {"age": 78, "sex": "male"},
            "medications": [{"name": "Warfarin", "class": "anticoagulant"}],
            "allergies": [{"substance": "Morphine"}],
        },
        "complaints": ["fall"],
        "vitals": [{"gcs": 11}],
    }


def test_overview_falls_back_when_ai_adds_facts(monkeypatch):
    monkeypatch.setattr(ai, "reword", lambda settings, facts: "78-year-old on Warfarin, Morphine allergy, BP 70.")
    result = build_overview(load_settings(ai_mode="openai", openai_api_key="x"), _state())
    assert result["method"] == "template"
    assert result["guard_problems"]


def test_overview_uses_ai_when_it_passes(monkeypatch):
    text = "78-year-old male after a fall, GCS 11, on Warfarin (blood thinner); Morphine allergy."
    monkeypatch.setattr(ai, "reword", lambda settings, facts: text)
    result = build_overview(load_settings(ai_mode="openai", openai_api_key="x"), _state())
    assert result == {"text": text, "method": "ai", "guard_problems": []}


def test_ai_is_off_without_a_key():
    assert ai.reword(load_settings(ai_mode="off", openai_api_key=""), "facts") is None
