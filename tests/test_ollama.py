import httpx
import pytest

from pinform import ollama
from pinform.design import Issue, interpret
from pinform.evaluate import evaluate
from pinform.knowledge import ingest

DOCS = list(ingest())


def fields(**kwargs):
    defaults = dict.fromkeys(ollama.HeaderFields.model_fields)
    return ollama.HeaderFields(**(defaults | kwargs))


def test_grid_is_multiplied_in_python():
    values = fields(rows=2, pins_per_row=9, keyed=False)
    result = ollama.normalize(values, "two rows with nine terminals each")
    assert result.pins == 18 and result.keyed is None
    with pytest.raises(Issue, match="disagree"):
        ollama.normalize(fields(rows=2, pins=9, pins_per_row=9), "2 x 9, 9 pins")


def test_local_model_request_and_audit(monkeypatch):
    def respond(url, json, timeout, trust_env):
        assert url == "http://127.0.0.1:11434/api/chat"
        assert not trust_env and not json["stream"]
        assert json["format"] == ollama.HeaderFields.model_json_schema()
        assert "0.64 mm wide" not in json["messages"][1]["content"]
        assert "100 mil" in json["messages"][1]["content"]
        reply = fields(
            rows=2, pins_per_row=7, pitch=2.54, keyed=False, key_phrase="no key"
        )
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "model": ollama.MODEL,
                "message": {"content": reply.model_dump_json()},
                "done": True,
                "done_reason": "stop",
                "prompt_eval_count": 480,
                "eval_count": 63,
            },
        )

    monkeypatch.setattr(httpx, "post", respond)
    result = interpret(
        "two rows of seven terminals, 100 mil pitch and no key", DOCS, mode="ollama"
    )
    assert result["spec"]["pins"] == 14 and result["spec"]["keyed"] is False
    assert result["extraction"]["pins_per_row"] == 7
    assert result["usage"]["output"] == 63


def test_unavailable_provider_never_falls_back(monkeypatch):
    def down(*args, **kwargs):
        raise httpx.ConnectError("unavailable")

    monkeypatch.setattr(httpx, "post", down)
    report = evaluate([{"prompt": "8 pins", "want": {"pins": 8}}], "ollama", False)
    assert report["passed"] == 0 and report["provider_failures"] == 1


def test_guard_retains_failed_response(monkeypatch):
    monkeypatch.setattr(
        ollama, "infer", lambda *_: (fields(pins=12), {"input": 10, "output": 5})
    )
    report = evaluate([{"prompt": "10 pins", "want": {"pins": 10}}], "ollama", False)
    assert report["guarded"] == 1 and report["passed"] == 0
    assert (
        report["cases"][0]["extraction"]["pins"] == 12 and report["output_tokens"] == 5
    )


def test_numeric_grid_labels_do_not_supply_a_total():
    assert (
        ollama.expand_grid("2×7, pitch 2.54 mm")
        == "(rows=2, pins_per_row=7), pitch 2.54 mm"
    )
    assert ollama.expand_grid("2x7, 14 pins").endswith(", 14 pins")
    assert ollama.expand_grid("2.54 x 1.27 mm") == "2.54 x 1.27 mm"


def test_units_and_negated_feature_grounding():
    assert (
        ollama.model_brief("Two rows at 100 mil pitch") == "Two rows at 2.54 mm pitch"
    )
    assert (
        ollama.normalize(
            fields(keyed=False, key_phrase="no notch"),
            "Leave out the polarization notch.",
        ).keyed
        is False
    )
    with pytest.raises(Issue, match="confirmation"):
        ollama.normalize(
            fields(keyed=False, key_phrase="no notch"), "notch on the front"
        )
