import json
from pathlib import Path

import pytest

from pinform import ollama
from pinform.coverage import account, keying
from pinform.design import Issue, interpret
from pinform.knowledge import ingest

DOCS = list(ingest())
CASES = json.loads(Path("evals/requirements.json").read_text())


@pytest.mark.parametrize("case", CASES, ids=[c["prompt"] for c in CASES])
def test_requirements(case):
    if "error" in case:
        with pytest.raises(Issue) as exc:
            interpret(case["prompt"], DOCS)
        assert exc.value.stage == case["error"]
    else:
        assert case["want"].items() <= interpret(case["prompt"], DOCS)["spec"].items()


@pytest.mark.parametrize(
    "text,expected",
    [
        ("not keyed", False),
        ("Leave the key out", False),
        ("shouldn’t be keyed", False),
        ("keyway: none", False),
        ("keyway left off", False),
        ("no latches, keyed", True),
        ("with a notch", True),
        ("key requirements: 16 pins", None),
        ("keyed or unkeyed", "ask"),
        ("do not omit the keyway", "ask"),
    ],
)
def test_keying(text, expected):
    assert keying(text) == expected


def test_model_cannot_drop_or_invent_a_requirement(monkeypatch):
    def answer(**kwargs):
        fields = dict.fromkeys(ollama.HeaderFields.model_fields) | kwargs
        monkeypatch.setattr(
            ollama, "infer", lambda *_: (ollama.HeaderFields(**fields), {})
        )

    answer(pins=16, rows=2, pitch=2.54)
    with pytest.raises(Issue, match="12 mm"):
        interpret("16 pins, two rows, 2.54 mm pitch, 12 mm shroud", DOCS, mode="ollama")
    answer(pins=16, rows=2, wall=1.0)
    with pytest.raises(Issue, match="not in the brief"):
        interpret("16 pins in two rows", DOCS, mode="ollama")
    answer(pins=30, rows=2, pitch=2.54, tail=4.0)
    with pytest.raises(Issue, match="does not call this a tail"):
        interpret(
            "30 contacts in two rows, 2.54 mm pitch, 4 mm mating length",
            DOCS,
            mode="ollama",
        )


def test_absent_features_and_repeated_values_are_accepted():
    assert account(
        "16 pins, 100 mil (2.54 mm) pitch, no mounting ears", {"pitch": 2.54}, 16, 2
    ) == ([], ["mounting", "ears"])


def test_unfamiliar_words_are_reported():
    assert interpret("16 pins with hooks", DOCS)["unused"] == ["hooks"]
    assert interpret("16 pins in two rows", DOCS)["unused"] == []


@pytest.mark.parametrize(
    "brief,want",
    [
        ("2 rows, 4 pins each, 2.54 mm pitch", dict(pins=8, rows=2)),
        ("a 2.54 mm part, 12 positions, two rows", dict(pins=12, pitch=2.54)),
        ("10 pins, two rows, 0.05 inch pitch", dict(pins=10, pitch=1.27)),
        ('10 pins, two rows, 0.1" pitch', dict(pins=10, pitch=2.54)),
        ("5 positions, single row, keyway left off", dict(pins=5, keyed=False)),
        ("Thirty-four pins over two rows", dict(pins=34, rows=2)),
        ("Twenty pins, two rows", dict(pins=20, rows=2)),
    ],
)
def test_ordinary_wording_is_understood(brief, want):
    assert want.items() <= interpret(brief, DOCS)["spec"].items()


def test_unexplained_sizes_still_stop():
    for brief in ("a 12 mm part, 16 pins", "16 pins, 2 mm mating length"):
        with pytest.raises(Issue):
            interpret(brief, DOCS)


def test_rules_fill_a_gap_but_never_override_the_model(monkeypatch):
    def answer(**kwargs):
        fields = dict.fromkeys(ollama.HeaderFields.model_fields) | kwargs
        monkeypatch.setattr(
            ollama, "infer", lambda *_: (ollama.HeaderFields(**fields), {})
        )

    answer(pins=10, pitch=2.54)
    trace = {}
    brief = "ten contacts along one row, 2.54 mm pitch"
    result = interpret(brief, DOCS, mode="ollama", trace=trace)
    assert result["spec"]["rows"] == 1 and trace["filled"] == ["rows"]
    answer(pins=10, rows=2, pitch=2.54)
    with pytest.raises(Issue, match="disagree on rows"):
        interpret(brief, DOCS, mode="ollama")


def test_a_repeated_answer_is_not_a_question():
    fields = dict.fromkeys(ollama.HeaderFields.model_fields)
    brief = "10 pins. It must not have a polarisation slot."
    note = dict(pins=10, keyed=False, clarification="no keyway")
    answer = ollama.HeaderFields(**(fields | note))
    assert ollama.normalize(answer, brief).clarification is None
    answer.clarification = "Should it have a keyway or not?"
    assert ollama.normalize(answer, brief).clarification


def test_a_loose_word_never_fills_the_row_count(monkeypatch):
    fields = dict.fromkeys(ollama.HeaderFields.model_fields) | dict(pins=10)
    monkeypatch.setattr(ollama, "infer", lambda *_: (ollama.HeaderFields(**fields), {}))
    with pytest.raises(Issue, match="disagree on rows"):
        interpret("a single 10 pin header", DOCS, mode="ollama")


def test_each_needs_a_stated_row_count():
    with pytest.raises(Issue):
        interpret("2 connectors with 10 pins each", DOCS)
