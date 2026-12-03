"""LLM backends. Every call returns a validated Pydantic object.

- anthropic : Claude via the official SDK with structured outputs (default).
- claude-cli: `claude -p` (Claude Code) for users with a subscription instead of an API key.
- mock      : deterministic, LLM-free stand-in used ONLY by tests / offline dry runs.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from typing import Callable, Type, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)
DEFAULT_MODEL = os.environ.get("BRMINER_MODEL", "claude-opus-5-5")


class Backend:
    name = "base"

    def structured(self, system: str, user: str, schema: Type[T]) -> T:  # pragma: no cover
        raise NotImplementedError


class AnthropicBackend(Backend):
    name = "anthropic"

    def __init__(self, model: str = DEFAULT_MODEL, effort: str = "medium"):
        import anthropic  # imported lazily so tests run without the SDK configured

        self.client = anthropic.Anthropic()
        self.model, self.effort = model, effort
        self.usage = {"input_tokens": 0, "output_tokens": 0, "calls": 0}

    def structured(self, system: str, user: str, schema: Type[T]) -> T:
        resp = self.client.beta.messages.parse(
            model=self.model,
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_format=schema,
            thinking={"type": "adaptive"},
            output_config={"effort": self.effort},
            # Route safety-classifier refusals to a fallback model instead of failing.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        self.usage["calls"] += 1
        self.usage["input_tokens"] += resp.usage.input_tokens
        self.usage["output_tokens"] += resp.usage.output_tokens
        if resp.stop_reason == "refusal":
            raise RuntimeError("model refused this item")
        if resp.parsed_output is None:
            raise RuntimeError(f"no parsed output (stop_reason={resp.stop_reason})")
        return resp.parsed_output


class ClaudeCLIBackend(Backend):
    """Uses the local `claude` CLI in print mode. Output is validated against the schema;
    one repair round-trip is attempted if the JSON is invalid."""
    name = "claude-cli"

    def __init__(self, model: str | None = None):
        self.model = model

    def _run(self, prompt: str) -> str:
        # Plain model call: no built-in tools, no MCP servers, run from an empty directory, so the
        # model cannot read the dataset on disk (that would leak answers into the evaluation).
        cmd = [shutil.which("claude") or "claude", "-p", "--output-format", "text",
               "--tools", "", "--strict-mcp-config", "--no-session-persistence"]
        if self.model:
            cmd += ["--model", self.model]
        with tempfile.TemporaryDirectory() as empty:
            r = subprocess.run(cmd, input=prompt, capture_output=True, text=True,
                               encoding="utf-8", timeout=600, cwd=empty)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.strip() or r.stdout.strip())
        return r.stdout

    def structured(self, system: str, user: str, schema: Type[T]) -> T:
        schema_txt = json.dumps(schema.model_json_schema())
        prompt = (f"{system}\n\n{user}\n\nReturn ONLY one JSON object (no prose, no code fence) "
                  f"that validates against this JSON Schema:\n{schema_txt}")
        out = self._run(prompt)
        for attempt in range(2):
            m = re.search(r"\{.*\}", out, re.S)
            try:
                return schema.model_validate_json(m.group(0) if m else out)
            except (ValidationError, AttributeError) as e:
                if attempt:
                    raise
                out = self._run(f"Your JSON was invalid: {e}\nFix it. Return ONLY the JSON.\n{out}")
        raise AssertionError("unreachable")


class MockBackend(Backend):
    """Not an LLM. Produces schema-valid placeholders from a heuristic so the pipeline,
    verifier and evaluator can be tested without credentials. Never report its output."""
    name = "mock"

    def __init__(self, fn: Callable[[str, Type[BaseModel]], BaseModel]):
        self.fn = fn

    def structured(self, system: str, user: str, schema: Type[T]) -> T:
        return self.fn(user, schema)


def make_backend(name: str, model: str | None = None, effort: str = "medium") -> Backend:
    if name == "anthropic":
        return AnthropicBackend(model or DEFAULT_MODEL, effort)
    if name == "claude-cli":
        return ClaudeCLIBackend(model)
    if name == "mock":
        from .baseline import mock_fn
        return MockBackend(mock_fn)
    raise ValueError(f"unknown backend {name}")
