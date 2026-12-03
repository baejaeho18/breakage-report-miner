"""Collect breakage threads from public filter-list issue trackers.

Everything is cached on disk under data/cache so that re-runs cost no API calls.
Unauthenticated GitHub API access allows 60 requests/hour; set GITHUB_TOKEN to raise it.
Commit patches are fetched from github.com/<repo>/commit/<sha>.patch, which does not
count against the REST API limit.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Iterable

import requests

API = "https://api.github.com"
COMMIT_RE = re.compile(r"github\.com/([\w.-]+/[\w.-]+)/commit/([0-9a-f]{7,40})", re.I)
LABEL_TO_LIST = {
    "broken by EasyList": "EasyList",
    "broken by EasyPrivacy": "EasyPrivacy",
    "broken by regional list": "regional_list",
    "broken by other list": "other_list",
}


# Commits are also "referenced" from personal forks; keep only upstream filter-list owners.
UPSTREAM_OWNERS = {"ublockorigin", "gorhill", "easylist", "adguardteam", "list-kr", "yokoffing"}


class RateLimited(RuntimeError):
    pass


def _headers() -> dict:
    h = {"Accept": "application/vnd.github+json", "User-Agent": "brminer-research-tool"}
    tok = os.environ.get("GITHUB_TOKEN")
    if tok:
        h["Authorization"] = f"Bearer {tok}"
    return h


def _get_json(url: str, params: dict | None = None):
    r = requests.get(url, params=params, headers=_headers(), timeout=30)
    if r.status_code in (403, 429) and r.headers.get("X-RateLimit-Remaining") == "0":
        reset = int(r.headers.get("X-RateLimit-Reset", "0"))
        raise RateLimited(f"GitHub rate limit hit; resets at {time.ctime(reset)}")
    r.raise_for_status()
    return r.json()


def _cached(path: Path, fetch):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    data = fetch()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


def search_issues(cache: Path, repo: str, extra_query: str, limit: int = 100) -> list[dict]:
    q = f"repo:{repo} is:issue {extra_query}"
    key = re.sub(r"[^\w]+", "_", q)[:120]
    data = _cached(cache / "search" / f"{key}.json",
                   lambda: _get_json(f"{API}/search/issues", {"q": q, "per_page": min(limit, 100)}))
    return data["items"][:limit]


def fetch_comments(cache: Path, repo: str, number: int) -> list[dict]:
    path = cache / "comments" / repo.replace("/", "_") / f"{number}.json"
    return _cached(path, lambda: _get_json(f"{API}/repos/{repo}/issues/{number}/comments",
                                           {"per_page": 100}))


def fetch_events(cache: Path, repo: str, number: int) -> list[dict]:
    """Issue events carry the commits that referenced or closed the issue."""
    path = cache / "events" / repo.replace("/", "_") / f"{number}.json"
    return _cached(path, lambda: _get_json(f"{API}/repos/{repo}/issues/{number}/events",
                                           {"per_page": 100}))


def fetch_patch(cache: Path, repo: str, sha: str) -> str | None:
    path = cache / "patches" / f"{repo.replace('/', '_')}_{sha}.patch"
    if path.exists():
        return path.read_text(encoding="utf-8")
    r = requests.get(f"https://github.com/{repo}/commit/{sha}.patch",
                     headers={"User-Agent": "brminer-research-tool"}, timeout=30)
    if r.status_code != 200:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(r.text, encoding="utf-8")
    return r.text


def clean_body(body: str) -> str:
    """Drop the issue template's prerequisite checklist; keep the user's report."""
    body = body or ""
    body = re.sub(r"### Prerequisites.*?(?=\n### )", "", body, flags=re.S)
    body = re.sub(r"<details>.*?</details>", "[details omitted]", body, flags=re.S)
    return body.strip()


def parse_patch(patch: str) -> dict:
    files, added, removed = [], [], []
    for line in patch.splitlines():
        if line.startswith("+++ b/"):
            files.append(line[6:])
        elif line.startswith("+") and not line.startswith("+++"):
            added.append(line[1:])
        elif line.startswith("-") and not line.startswith("---"):
            removed.append(line[1:])
    keep = lambda xs: [x for x in xs if x.strip() and not x.lstrip().startswith("!")]
    return {"files": files, "added": keep(added), "removed": keep(removed)}


def build_thread(cache: Path, repo: str, issue: dict, with_comments: bool = True,
                 with_events: bool = True) -> dict:
    comments = fetch_comments(cache, repo, issue["number"]) if with_comments and issue.get("comments") else []
    text_blobs = [issue.get("body") or ""] + [c.get("body") or "" for c in comments]
    patches, seen = [], set()
    for blob in text_blobs:
        for prepo, sha in COMMIT_RE.findall(blob):
            if sha[:7] in seen or prepo.split("/")[0].lower() not in UPSTREAM_OWNERS:
                continue
            seen.add(sha[:7])
            p = fetch_patch(cache, prepo, sha)
            if p:
                patches.append({"url": f"https://github.com/{prepo}/commit/{sha}", **parse_patch(p)})
    if with_events:
        for ev in fetch_events(cache, repo, issue["number"]):
            cid, curl = ev.get("commit_id"), ev.get("commit_url") or ""
            m = re.search(r"repos/([\w.-]+/[\w.-]+)/commits/", curl)
            if not cid or not m or cid[:7] in seen or m.group(1).split("/")[0].lower() not in UPSTREAM_OWNERS:
                continue
            seen.add(cid[:7])
            p = fetch_patch(cache, m.group(1), cid)
            if p:
                patches.append({"url": f"https://github.com/{m.group(1)}/commit/{cid}", **parse_patch(p)})
    labels = [l["name"] for l in issue.get("labels", [])]
    gold = next((LABEL_TO_LIST[l] for l in labels if l in LABEL_TO_LIST), None)
    return {
        "repo": repo,
        "number": issue["number"],
        "url": issue["html_url"],
        "title": issue["title"],
        "labels": labels,
        "label_culprit_list": gold,
        "created_at": issue.get("created_at"),
        "body": clean_body(issue.get("body") or ""),
        "comments": [{"author": c["user"]["login"], "role": c.get("author_association", ""),
                      "body": c.get("body") or ""} for c in comments],
        "patches": patches,
    }


def collect(cache: Path, out: Path, repo: str, query: str, limit: int) -> int:
    """(Re)build threads for matching issues into out (JSONL). API calls are cached, so
    re-running after a rate-limit stop resumes where it left off."""
    old = {t["number"]: t for t in load_threads(out)} if out.exists() else {}
    built, n_new = dict(old), 0
    for it in search_issues(cache, repo, query, limit):
        try:
            built[it["number"]] = build_thread(cache, repo, it)
            n_new += it["number"] not in old
        except RateLimited as e:
            print(f"[stop] {e}. Re-run later to resume.")
            break
    out.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in built.values()),
                   encoding="utf-8")
    return n_new


def load_threads(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def iter_text(thread: dict, include_comments=True, include_patches=True) -> Iterable[str]:
    yield f"TITLE: {thread['title']}"
    yield f"LABELS: {', '.join(thread['labels'])}"
    yield "REPORT:\n" + thread["body"]
    if include_comments:
        for c in thread["comments"]:
            yield f"COMMENT by {c['author']} ({c['role']}):\n{c['body']}"
    if include_patches:
        for p in thread["patches"]:
            yield (f"FIX COMMIT {p['url']} (files: {', '.join(p['files'])})\n"
                   + "\n".join("+ " + a[:300] for a in p["added"][:40])
                   + ("\n" if p["removed"] else "")
                   + "\n".join("- " + r[:300] for r in p["removed"][:40]))
