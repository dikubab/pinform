import json
from pathlib import Path
import pytest
import httpx

from pinform.knowledge import ingest, retrieve
from pinform.design import Issue, interpret, local

DOCS = list(ingest())
CASES = json.loads(Path("evals/cases.json").read_text())


@pytest.mark.parametrize("example", CASES, ids=[c["prompt"] for c in CASES])
def test_design(example):
    if "error" in example:
        with pytest.raises(Issue) as exc:
            interpret(example["prompt"], DOCS)
        assert exc.value.stage == example["error"]
    else:
        result = interpret(example["prompt"], DOCS)
        assert example["want"].items() <= result["spec"].items()
        if "doc" in example:
            assert example["doc"] in {h["source"] for h in result["hits"][:3]}
            assert example["doc"] == result["evidence"][0]["source"]


def test_permissions_before_search():
    assert not any("amber" in d["text"] for d in DOCS)
    assert retrieve("amber", list(ingest(scope="lab")))[0]["source"] == "LAB-01.txt"
    assert not retrieve("amber", list(ingest(scope="unrecognized")))


def test_missing_source():
    with pytest.raises(Issue) as exc:
        interpret("2x4", [])
    assert exc.value.stage == "retrieval"


def test_source_default_drives_build():
    changed = [dict(d, text=d["text"].replace("3.20 mm", "3.45 mm")) for d in DOCS]
    assert interpret("2x3", changed)["spec"]["tail"] == 3.45
    assert interpret("2x3, 2.5 mm tail", changed)["spec"]["tail"] == 2.5


def test_unsafe_or_unknown_override():
    for override in [{"pitch": 0}, {"nonsense": 6}, {"pins": 999999}, {"hole": -1}]:
        with pytest.raises(Issue):
            interpret("2x4", DOCS, override)


def test_mocked_structured_model(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    monkeypatch.setenv("INPUT_USD_M", "1")
    monkeypatch.setenv("OUTPUT_USD_M", "2")

    def respond(url, headers, json, timeout):
        assert json["response_format"]["json_schema"]["strict"]
        assert "PF-254" in json["messages"][1]["content"]
        assert "amber" not in str(json)
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "choices": [
                    {"message": {"content": local("16 pins").model_dump_json()}}
                ],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20},
            },
        )

    monkeypatch.setattr(httpx, "post", respond)
    result = interpret("16 pins", DOCS, mode="openai")
    assert result["usage"]["usd"] == pytest.approx(0.00014)
    with pytest.raises(Issue, match="disagree"):
        interpret("8 pins", DOCS, mode="openai")


def test_no_unchecked_model_output(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test")

    def malformed(url, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": "invalid"}}]},
        )

    monkeypatch.setattr(httpx, "post", malformed)
    with pytest.raises(Issue, match="Structured extraction failed"):
        interpret("2x8", DOCS, mode="openai")


def test_unlabelled_mm_does_not_silently_use_defaults():
    with pytest.raises(Issue, match="Name each dimension"):
        interpret("8 pins at 2.00 mm", DOCS)


def test_feedback_promotion():
    from pinform.feedback import fixture

    record = dict(
        prompt="Customer identity", spec=interpret("8 pins", DOCS)["spec"], reviews=[]
    )
    with pytest.raises(ValueError):
        fixture(record, "2x4")
    record["reviews"].append(
        dict(decision="Ready for prototype", note="internal notes")
    )
    case = fixture(record, "2x4")
    assert case["want"]["pins"] == 8 and case["doc"] == "PF-254.md"
    assert "Customer" not in str(case) and "internal" not in str(case)
