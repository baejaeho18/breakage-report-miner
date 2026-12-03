"""LLM-free heuristic baseline. Used (1) as the 'remove the LLM' ablation in evaluation
and (2) to power the mock backend for offline tests."""
from __future__ import annotations

import re
from typing import Type
from urllib.parse import urlparse

from pydantic import BaseModel

from .schema import BreakageRecord, Evidence, Synthesis, TriagePrediction

URL_RE = re.compile(r"https?://[^\s)\]>'\"`]+")
HOSTPAT_RE = re.compile(r"\|\|([a-z0-9.-]+\.[a-z]{2,})", re.I)
TICK_RE = re.compile(r"`([^`\n]{4,200})`")
FEATURE_WORDS = [
    ("login_auth", r"log ?in|sign ?in|password|account|auth"),
    ("video_audio", r"video|player|stream|audio|playback"),
    ("checkout_payment", r"checkout|cart|payment|pay\b|order"),
    ("comments_social", r"comment|disqus|share"),
    ("consent_cmp", r"consent|cookie banner|cmp|gdpr"),
    ("search_forms", r"search|form|submit"),
    ("images_media", r"image|picture|gallery|thumbnail"),
    ("navigation_links", r"link|redirect|click|button|menu"),
    ("layout_rendering", r"blank|layout|render|css|display"),
    ("page_load", r"load|stuck|spinner|white page"),
]
LIST_WORDS = [
    ("EasyPrivacy", r"easyprivacy"),
    ("EasyList", r"easylist"),
    ("AdGuard", r"adguard"),
    ("regional_list", r"ruadlist|ru adlist|liste fr|easylist (germany|italy|china)|regional"),
]


def reg_domain(host: str | None) -> str | None:
    """Crude registrable domain (last two labels; three for co.jp-style suffixes)."""
    if not host:
        return None
    host = host.lower().strip(".").split(":")[0]
    parts = host.split(".")
    if len(parts) >= 3 and parts[-2] in {"co", "com", "net", "org", "ac", "ne", "or", "go"}:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def hosts_in(text: str) -> list[str]:
    hs = [urlparse(u).hostname or "" for u in URL_RE.findall(text)] + HOSTPAT_RE.findall(text)
    return [h.lower() for h in hs if h and "github" not in h and "imgur" not in h]


def site_of(thread_title: str, body: str) -> str:
    m = re.search(r"([a-z0-9-]+(?:\.[a-z0-9-]+)+)", thread_title.lower())
    if m:
        return reg_domain(m.group(1)) or m.group(1)
    hs = hosts_in(body)
    return reg_domain(hs[0]) if hs else "unknown"


def guess_list(text: str) -> str:
    low = text.lower()
    for name, pat in LIST_WORDS:
        if re.search(pat, low):
            return name
    return "uBO_filters"


def guess_feature(text: str) -> str:
    low = text.lower()
    for name, pat in FEATURE_WORDS:
        if re.search(pat, low):
            return name
    return "other"


def looks_like_filter(s: str) -> bool:
    return bool(re.search(r"^\s*(@@|\|\||##|#@#|/|\*\$|[a-z0-9.-]+##)|\$[a-z]", s))


def heuristic_triage(title: str, body: str) -> TriagePrediction:
    site = site_of(title, body)
    res = next((h for h in hosts_in(body) if reg_domain(h) != site), None)
    filt = next((t for t in TICK_RE.findall(body) if looks_like_filter(t) and not t.startswith("@@")), None)
    fix = []
    if filt and not filt.startswith("##") and "##" not in filt:
        fix = [f"@@{filt}" if filt.startswith("||") else f"@@{filt}$domain={site}"]
    elif res:
        fix = [f"@@||{res}^$domain={site}"]
    return TriagePrediction(
        culprit_list=guess_list(body), culprit_resource=res, suspected_filter=filt,
        proposed_fix_filters=fix, mixed_script_hypothesis="unclear",
        reasoning="heuristic: first list named in report; first third-party host; first filter-like code span",
        cited_cases=[], next_debug_steps=["Open the uBO logger and reload the page"], confidence=0.2)


def heuristic_record(thread: dict) -> BreakageRecord:
    text = thread["body"] + "\n" + "\n".join(c["body"] for c in thread["comments"])
    t = heuristic_triage(thread["title"], text)
    fix = [a for p in thread["patches"] for a in p["added"]][:10]
    ev = []
    if t.suspected_filter:
        ev.append(Evidence(field="culprit_filter", quote=t.suspected_filter))
    return BreakageRecord(
        site=site_of(thread["title"], thread["body"]), broken_feature=guess_feature(thread["body"]),
        symptom=thread["title"], culprit_list=t.culprit_list, culprit_filter=t.suspected_filter,
        culprit_resource=t.culprit_resource, culprit_resource_kind="unknown",
        fix_type="exception_filter" if any(f.startswith("@@") for f in fix) else ("other" if fix else "not_fixed"),
        fix_filters=fix, mixed_script="unclear", mixed_script_rationale="heuristic cannot judge",
        functional_dependency="unknown", evidence=ev, confidence=0.2)


def mock_fn(user: str, schema: Type[BaseModel]) -> BaseModel:
    """Placeholder generator for the mock backend (tests only)."""
    m = re.search(r"TITLE: (.*)", user)
    title = m.group(1) if m else ""
    if schema is TriagePrediction:
        return heuristic_triage(title, user)
    if schema is BreakageRecord:
        return heuristic_record({"title": title, "body": user, "comments": [], "patches": []})
    if schema is Synthesis:
        return Synthesis(recurring_patterns=[], mixed_script_candidates=[], dataset_gaps=["mock"])
    raise TypeError(schema)
