"""Offline tests: no API key or network needed.  Run:  python tests/test_offline.py

1. The Anthropic backend builds a valid request (captured by a fake HTTP transport) and
   parses a schema-valid structured answer.
2. The verifier flags hallucinated evidence quotes and checks fix filters against the patch.
3. Retrieval excludes the query issue itself (no leakage in leave-one-out evaluation).
4. The full triage path runs end to end with the mock backend.
"""
import json
import sys
from pathlib import Path

import httpx2 as httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from brminer import core  # noqa: E402
from brminer.llm import AnthropicBackend, make_backend  # noqa: E402
from brminer.schema import BreakageRecord  # noqa: E402

THREAD = {
    "number": 1, "title": "example.com: breakage", "labels": ["broken by EasyPrivacy"],
    "label_culprit_list": "EasyPrivacy",
    "body": "Login form missing. Rule `/identity/token/verify?browser_id=` in EasyPrivacy blocks "
            "https://auth.vendor-id.com/id/api/v1/identity/token/verify",
    "comments": [{"author": "m", "role": "MEMBER", "body": "Piano is too problematic. Removed."}],
    "patches": [{"url": "https://github.com/easylist/easylist/commit/abc", "files": ["easyprivacy_general.txt"],
                 "added": ["@@||auth.vendor-id.com/id/api/v1/identity/token/verify$xhr"], "removed": []}],
}
RECORD = {
    "site": "example.com", "broken_feature": "login_auth", "symptom": "login form missing",
    "culprit_list": "EasyPrivacy", "culprit_filter": "/identity/token/verify?browser_id=",
    "culprit_resource": "https://auth.vendor-id.com/id/api/v1/identity/token/verify",
    "culprit_resource_kind": "third_party_functional_script", "fix_type": "exception_filter",
    "fix_filters": ["@@||auth.vendor-id.com/id/api/v1/identity/token/verify$xhr"],
    "mixed_script": "yes", "mixed_script_rationale": "identity + analytics",
    "functional_dependency": "login widget calls token verify",
    "evidence": [{"field": "symptom", "quote": "Login form   missing."},
                 {"field": "fix", "quote": "this sentence is not in the thread"}],
    "confidence": 0.8,
}


def test_anthropic_request_shape():
    seen = {}

    def handler(req: httpx.Request):
        seen["body"] = json.loads(req.content)
        seen["beta"] = req.headers.get("anthropic-beta")
        return httpx.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
            "content": [{"type": "text", "text": json.dumps(RECORD)}],
            "stop_reason": "end_turn", "stop_sequence": None,
            "usage": {"input_tokens": 10, "output_tokens": 5}})

    import anthropic
    be = AnthropicBackend.__new__(AnthropicBackend)
    be.client = anthropic.Anthropic(api_key="test", http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    be.model, be.effort, be.usage = "claude-opus-5-5", "medium", {"input_tokens": 0, "output_tokens": 0, "calls": 0}
    rec = be.structured("sys", "user", BreakageRecord)
    assert rec.mixed_script == "yes" and rec.site == "example.com"
    b = seen["body"]
    assert b["model"] == "claude-opus-5-5" and b["thinking"] == {"type": "adaptive"}
    assert b["output_config"]["effort"] == "medium" and b["output_config"]["format"]["type"] == "json_schema"
    assert b["fallbacks"] == "default" and "server-side-fallback-2026-07-01" in seen["beta"]
    print("ok  anthropic request shape + structured parse")


def test_verifier():
    v = core.verify(RECORD, THREAD)
    assert v["evidence_total"] == 2 and v["evidence_grounded"] == 1, v
    assert v["fix_filters_in_patch"] == 1 and v["resource_domain_in_patch"] is True
    assert v["list_matches_label"] is True
    print("ok  verifier catches ungrounded quote:", v["ungrounded_quotes"])


def test_retrieval_excludes_self():
    t2 = dict(THREAD, number=2, title="other.org: breakage", body="video player broken on other.org")
    r = core.Retriever([THREAD, t2], {1: RECORD, 2: dict(RECORD, site="other.org")})
    hits = r.search(THREAD["title"] + THREAD["body"], k=5, exclude=1)
    assert [t["number"] for t, _ in hits] == [2]
    print("ok  retrieval excludes the query issue")


def test_triage_mock_end_to_end():
    r = core.Retriever([THREAD], {1: RECORD})
    pred, used = core.triage(make_backend("mock"), "news.example.net: breakage",
                             "Login broken. `||auth.vendor-id.com^` blocked", r, k=3)
    assert used == [1] and pred.culprit_resource == "auth.vendor-id.com", pred
    print("ok  triage pipeline (mock backend):", pred.proposed_fix_filters)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
    print("all offline tests passed")
