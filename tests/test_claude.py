import json

import anthropic
import httpx2
import pytest

from pinform import api, claude
from pinform.design import Issue, interpret
from pinform.knowledge import ingest
from pinform.ollama import HeaderFields

DOCS = list(ingest())


def reply(monkeypatch, status=200, stop="end_turn", model=claude.MODEL, **values):
    """Run the real SDK against a fake network and return the sent requests."""
    sent = []
    fields = dict.fromkeys(HeaderFields.model_fields) | values

    def respond(request):
        sent.append((dict(request.headers), json.loads(request.content)))
        if status != 200:
            error = dict(type="authentication_error", message="secret detail")
            return httpx2.Response(status, json=dict(type="error", error=error))
        text = [dict(type="text", text=json.dumps(fields))]
        return httpx2.Response(
            200,
            json=dict(
                id="msg_test",
                type="message",
                role="assistant",
                model=model,
                content=text if stop == "end_turn" else [],
                stop_reason=stop,
                stop_sequence=None,
                usage=dict(input_tokens=1000, output_tokens=100),
            ),
        )

    monkeypatch.setattr(
        claude,
        "client",
        lambda: anthropic.Anthropic(
            api_key="test",
            max_retries=0,
            http_client=httpx2.Client(transport=httpx2.MockTransport(respond)),
        ),
    )
    return sent


def test_request_and_resolved_part(monkeypatch):
    sent = reply(
        monkeypatch, rows=2, pins_per_row=7, pitch=2.54, keyed=False, key_phrase="no key"
    )
    result = interpret(
        "two rows of seven terminals, 100 mil pitch and no key", DOCS, mode="claude"
    )
    assert result["spec"]["pins"] == 14 and result["spec"]["keyed"] is False
    assert result["usage"]["usd"] == pytest.approx(0.006)
    headers, body = sent[0]
    assert body["model"] == "claude-opus-5-6" and body["fallbacks"] == "default"
    assert body["output_config"]["effort"] == "low"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert "server-side-fallback-2026-07-01" in headers["anthropic-beta"]
    # Only the brief and the pitch crosswalk leave the machine.
    assert "0.64 mm wide" not in str(body["messages"])


def test_same_checks_apply(monkeypatch):
    reply(monkeypatch, pins=16, rows=2, pitch=2.54)
    with pytest.raises(Issue, match="12 mm"):
        interpret("16 pins, two rows, 2.54 mm pitch, 12 mm shroud", DOCS, mode="claude")
    with pytest.raises(Issue, match="disagree on pins"):
        interpret("10 pins, two rows, 2.54 mm pitch", DOCS, mode="claude")


@pytest.mark.parametrize(
    "options,message",
    [
        (dict(status=401), "sign-in failed"),
        (dict(status=400), "unavailable"),
        (dict(stop="refusal"), "declined"),
        (dict(stop="max_tokens"), "incomplete"),
        (dict(stop="schema_enforcement_failed"), "incomplete"),
        (dict(pins="many"), "incomplete"),
    ],
)
def test_failures_never_fall_back_to_rules(monkeypatch, options, message):
    reply(monkeypatch, **options)
    with pytest.raises(Issue, match=message) as exc:
        interpret("16 pins", DOCS, mode="claude")
    assert exc.value.stage == "provider" and "secret" not in str(exc.value)


def test_fallback_model_cost_is_unknown(monkeypatch):
    reply(monkeypatch, model="claude-opus-4-8", pins=16)
    usage = interpret("16 pins", DOCS, mode="claude")["usage"]
    assert usage["model"] == "claude-opus-4-8" and usage["usd"] is None


def test_off_unless_enabled(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    monkeypatch.setattr(api, "root", tmp_path)
    sent = reply(monkeypatch, pins=16)
    http = TestClient(api.app)
    body = dict(prompt="16 pins", mode="claude")
    monkeypatch.delenv("PINFORM_CLAUDE", raising=False)
    assert http.post("/api/designs", json=body).status_code == 403
    monkeypatch.setenv("PINFORM_CLAUDE", "1")
    monkeypatch.setattr(api, "scope", "lab")
    assert http.post("/api/designs", json=body).status_code == 403
    assert not sent
