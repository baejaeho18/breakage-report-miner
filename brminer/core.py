"""Mining, verification, retrieval-augmented triage and synthesis."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .baseline import hosts_in, reg_domain
from .github import iter_text
from .llm import Backend
from .schema import BreakageRecord, Synthesis, TriagePrediction

DOMAIN_PRIMER = """You are a web-privacy researcher's assistant specialised in content-blocker breakage.
Background you must apply:
- Filter syntax (uBlock Origin / Adblock Plus): `||host^` blocks a host, `@@` marks an exception,
  `$script,domain=x` are options, `##`/`#@#` are cosmetic rules, `##+js(...)` / `+js()` are scriptlets,
  `$redirect=` / `$redirect-rule=` swap a resource for a neutered surrogate.
- Lists: uBO's own lists (uAssets: filters.txt, quick-fixes.txt, unbreak.txt, privacy.txt ...),
  EasyList (ads), EasyPrivacy (tracking), AdGuard lists, regional lists (RU AdList, Liste FR, ...).
  Use culprit_list="other_list" for any other stock list (e.g. AdGuard URL Tracking, Peter Lowe's,
  Fanboy annoyances) when you cannot name it more precisely; "uBO_filters" only when a uBO-owned
  list (uAssets) contained the breaking rule. A user's issue template lists ENABLED lists; that is
  not evidence of which list caused the breakage.
- A MIXED script/resource is one whose code or endpoint serves BOTH site functionality the user
  needs (login, paywall/identity, video, consent, checkout) AND tracking/advertising
  (analytics beacons, identity syncing, fingerprinting, ad decisioning). Blocking it breaks the
  site; allowing it leaks data. Say "yes" only when the thread gives evidence for both roles,
  "no" when the resource is purely functional (or purely tracking and the breakage came from
  a page-side bug), otherwise "unclear".
Rules: Use only the evidence provided. Every `evidence.quote` MUST be copied verbatim from the
input text (it is machine-checked). Prefer null / "unknown" / "unclear" over guessing."""

MINE_TASK = """Turn this resolved breakage thread into ONE dataset record.
If a FIX COMMIT is shown, `fix_filters` must be the relevant added/changed filter lines from it
(drop lines unrelated to this site). `culprit_list` is the list that contained the BREAKING
rule (not the list where the fix landed). Give 2-5 evidence quotes.\n\n"""

TRIAGE_TASK = """A NEW breakage report arrived; maintainers have not replied yet.
Predict the culprit and a fix. You also get similar RESOLVED past cases from the researcher's
dataset; use them when they genuinely match (same vendor, endpoint or symptom) and cite them as
#<issue>. Do not cite cases you did not use. `proposed_fix_filters` must be valid uBO syntax and
as narrow as possible (scope with domain= where you can).\n\n"""

SYNTH_TASK = """Below are structured records of resolved breakage cases. For a researcher who builds
(a) a breakage-website dataset and (b) sub-function repair of mixed tracking scripts, find:
1. recurring patterns (same vendor/endpoint/feature/fix strategy across >=2 issues),
2. mixed-script candidates worth studying for repair (cite issues),
3. gaps: what the dataset is missing to be useful for that research.
Cite only issue numbers that appear in the records.\n\n"""


# ---------------------------------------------------------------- mining
def thread_text(thread: dict, include_comments=True, include_patches=True, max_chars=24000) -> str:
    txt = "\n\n".join(iter_text(thread, include_comments, include_patches))
    return txt[:max_chars]


def mine(backend: Backend, thread: dict) -> BreakageRecord:
    return backend.structured(DOMAIN_PRIMER, MINE_TASK + thread_text(thread), BreakageRecord)


# ---------------------------------------------------------------- verification
LIST_TO_LABEL = {"AdGuard": "other_list"}

def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def verify(record: dict, thread: dict) -> dict:
    """Machine checks that do not trust the LLM."""
    src = _norm(thread_text(thread, max_chars=10**7))
    quotes = record.get("evidence", [])
    grounded = [q for q in quotes if _norm(q["quote"]) and _norm(q["quote"]) in src]
    added = {a.strip() for p in thread["patches"] for a in p["added"] + p["removed"]}  # fix may add OR remove
    ff = [f.strip() for f in record.get("fix_filters", [])]
    patch_hosts = {reg_domain(h) for a in added for h in hosts_in(a) + re.findall(r"([a-z0-9-]+\.[a-z.]{2,})", a)}
    res_dom = reg_domain((hosts_in(record.get("culprit_resource") or "") or [record.get("culprit_resource") or ""])[0]) \
        if record.get("culprit_resource") else None
    return {
        "evidence_total": len(quotes),
        "evidence_grounded": len(grounded),
        "ungrounded_quotes": [q["quote"] for q in quotes if q not in grounded],
        "has_patch": bool(added),
        "fix_filters_in_patch": sum(f in added for f in ff) if added else None,
        "fix_filters_total": len(ff),
        "resource_domain_in_patch": (res_dom in patch_hosts) if (added and res_dom) else None,
        # maintainers label any non-EasyList/EasyPrivacy/regional stock list (e.g. AdGuard) "other list"
        "list_matches_label": (LIST_TO_LABEL.get(record.get("culprit_list"), record.get("culprit_list"))
                               == thread.get("label_culprit_list"))
        if thread.get("label_culprit_list") else None,
    }


# ---------------------------------------------------------------- retrieval
class Retriever:
    """TF-IDF over past reports + their mined records (vendor names, endpoints, features)."""

    def __init__(self, threads: list[dict], records: dict[int, dict]):
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.items = [t for t in threads if t["number"] in records]
        self.records = records
        docs = [self._doc(t, records[t["number"]]) for t in self.items]
        self.vec = TfidfVectorizer(token_pattern=r"[A-Za-z0-9_.\-/]{2,}", sublinear_tf=True)
        self.mat = self.vec.fit_transform(docs) if docs else None

    @staticmethod
    def _doc(t: dict, r: dict) -> str:
        return " ".join([t["title"], t["body"][:3000], r.get("culprit_resource") or "",
                         r.get("culprit_filter") or "", " ".join(r.get("fix_filters", [])),
                         r.get("broken_feature", ""), r.get("symptom", "")])

    def search(self, query: str, k: int = 5, exclude: int | None = None) -> list[tuple[dict, float]]:
        if self.mat is None:
            return []
        from sklearn.metrics.pairwise import cosine_similarity

        sims = cosine_similarity(self.vec.transform([query]), self.mat)[0]
        order = sims.argsort()[::-1]
        out = []
        for i in order:
            t = self.items[i]
            if t["number"] == exclude:
                continue
            out.append((t, float(sims[i])))
            if len(out) == k:
                break
        return out


def format_case(t: dict, r: dict) -> str:
    keys = ["site", "broken_feature", "symptom", "culprit_list", "culprit_filter",
            "culprit_resource", "fix_type", "fix_filters", "mixed_script", "functional_dependency"]
    return f"#{t['number']} {t['title']}\n" + json.dumps({k: r.get(k) for k in keys}, ensure_ascii=False)


def report_only_text(title: str, body: str) -> str:
    """What a triager sees at report time: no labels, no comments, no fix."""
    return f"TITLE: {title}\nREPORT:\n{body[:12000]}"


def triage(backend: Backend, title: str, body: str, retriever: Retriever | None,
           k: int = 5, exclude: int | None = None, min_sim: float = 0.0) -> tuple[TriagePrediction, list[int]]:
    ctx, used = "", []
    if retriever is not None:
        hits = [h for h in retriever.search(title + " " + body, k=k, exclude=exclude) if h[1] >= min_sim]
        used = [t["number"] for t, _ in hits]
    if used:
        ctx = "PAST RESOLVED CASES (from the researcher's dataset):\n" + "\n\n".join(
            format_case(t, retriever.records[t["number"]]) for t, _ in hits) + "\n\n"
    pred = backend.structured(DOMAIN_PRIMER, TRIAGE_TASK + ctx + "NEW REPORT:\n" + report_only_text(title, body),
                              TriagePrediction)
    return pred, used


# ---------------------------------------------------------------- synthesis
def synthesize(backend: Backend, threads: list[dict], records: dict[int, dict]) -> tuple[Synthesis, list[int]]:
    lines = [format_case(t, records[t["number"]]) for t in threads if t["number"] in records]
    syn = backend.structured(DOMAIN_PRIMER, SYNTH_TASK + "\n\n".join(lines), Synthesis)
    valid = set(records)
    bad = sorted({i for f in syn.recurring_patterns + syn.mixed_script_candidates for i in f.issues} - valid)
    return syn, bad


# ---------------------------------------------------------------- io helpers
def load_records(path: Path) -> dict[int, dict]:
    if not path.exists():
        return {}
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            out[d["number"]] = d["record"]
    return out
