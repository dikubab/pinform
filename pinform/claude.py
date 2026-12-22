"""Opt-in Claude inference. Same prompt, schema and checks as the local model."""

import json
import time

import anthropic

from .design import Issue
from .ollama import SYSTEM, HeaderFields, model_brief, pitch_references

MODEL = "claude-opus-5-6"
# USD per million tokens, Claude API list price, December 2026.
INPUT_USD, OUTPUT_USD = 4, 20


def client():
    # Uses ANTHROPIC_API_KEY or the profile saved by `ant auth login`.
    return anthropic.Anthropic(timeout=60)


def infer(prompt, evidence):
    started = time.perf_counter()
    try:
        response = client().beta.messages.parse(
            model=MODEL,
            max_tokens=4096,
            system=SYSTEM,
            messages=[
                dict(
                    role="user",
                    content="REFERENCES (do not extract):\n"
                    + pitch_references(evidence)
                    + "\n\nBRIEF: "
                    + json.dumps(model_brief(prompt), ensure_ascii=False),
                )
            ],
            thinking=dict(type="adaptive"),
            output_config=dict(effort="low"),
            output_format=HeaderFields,
            fallbacks="default",
            betas=["server-side-fallback-2026-07-01"],
        )
    except anthropic.AuthenticationError as exc:
        raise Issue(
            "Claude sign-in failed. Run “ant auth login” or set ANTHROPIC_API_KEY, then restart.",
            "provider",
        ) from exc
    except ValueError as exc:  # Output that does not match the schema.
        raise Issue(
            "Claude returned an incomplete or invalid response. Try rephrasing the brief.",
            "provider",
        ) from exc
    except (anthropic.AnthropicError, TypeError) as exc:
        raise Issue(
            "Claude unavailable. Check the sign-in, API credit and connection, then retry.",
            "provider",
        ) from exc
    if response.stop_reason == "refusal":
        raise Issue("Claude declined this brief. Try rephrasing it.", "provider")
    if response.stop_reason != "end_turn" or response.parsed_output is None:
        raise Issue(
            "Claude returned an incomplete or invalid response. Try rephrasing the brief.",
            "provider",
        )
    used = response.usage
    # A fallback model has its own price, so report the cost as unknown.
    usd = (
        (used.input_tokens * INPUT_USD + used.output_tokens * OUTPUT_USD) / 1e6
        if response.model == MODEL
        else None
    )
    return response.parsed_output, dict(
        model=response.model,
        input=used.input_tokens,
        output=used.output_tokens,
        usd=usd,
        inference_ms=round((time.perf_counter() - started) * 1000, 2),
        provider="anthropic",
    )
