"""brminer command-line interface.

  python -m brminer collect   --limit 60            # fetch public breakage threads (cached)
  python -m brminer mine                            # LLM -> structured records + machine verification
  python -m brminer triage    --issue 34237         # predict culprit/fix for a report (RAG over your dataset)
  python -m brminer triage    --file my_report.md   # ... or for a report text you paste in
  python -m brminer eval-triage                     # leave-one-out: heuristic vs LLM vs LLM+retrieval
  python -m brminer report                          # dataset tables + LLM synthesis -> reports/
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from . import core
from .baseline import heuristic_record, heuristic_triage, hosts_in, reg_domain
from .github import collect, load_threads
from .llm import make_backend

ROOT = Path(__file__).resolve().parent.parent
DATA, REPORTS = ROOT / "data", ROOT / "reports"
THREADS, RECORDS = DATA / "threads.jsonl", DATA / "records.jsonl"


def _backend(a):
    return make_backend(a.backend, a.model, a.effort)


def cmd_collect(a):
    n = collect(DATA / "cache", THREADS, a.repo, a.query, a.limit)
    ts = load_threads(THREADS)
    print(f"{n} new threads; {len(ts)} total; {sum(bool(t['patches']) for t in ts)} with fix patches")


def cmd_mine(a):
    threads = load_threads(THREADS)
    done = core.load_records(RECORDS) if not a.force else {}
    be = None if a.backend == "heuristic" else _backend(a)
    out = []
    todo = [t for t in threads[: a.limit or None] if a.force or t["number"] not in done]

    def work(t):
        try:
            return t, (heuristic_record(t) if be is None else core.mine(be, t))
        except Exception as e:  # keep going; report failures
            print(f"#{t['number']}: FAILED {e}", file=sys.stderr)
            return t, None

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        results = list(ex.map(work, todo))
    for t, rec in results:
        if rec is None:
            continue
        r = rec.model_dump()
        v = core.verify(r, t)
        out.append({"number": t["number"], "backend": a.backend, "model": getattr(be, "model", None),
                    "record": r, "verify": v})
        print(f"#{t['number']:>6} {r['site']:<28} {r['broken_feature']:<16} list={r['culprit_list']:<12} "
              f"mixed={r['mixed_script']:<7} grounded={v['evidence_grounded']}/{v['evidence_total']}")
    mode = "w" if a.force else "a"
    with RECORDS.open(mode, encoding="utf-8") as f:
        for o in out:
            f.write(json.dumps(o, ensure_ascii=False) + "\n")
    if be is not None and hasattr(be, "usage"):
        print("usage:", be.usage)
    _verify_summary()


def _verify_summary():
    rows = [json.loads(l) for l in RECORDS.read_text(encoding="utf-8").splitlines() if l.strip()]
    ev_t = sum(r["verify"]["evidence_total"] for r in rows)
    ev_g = sum(r["verify"]["evidence_grounded"] for r in rows)
    lab = [r["verify"]["list_matches_label"] for r in rows if r["verify"]["list_matches_label"] is not None]
    ff = [(r["verify"]["fix_filters_in_patch"], r["verify"]["fix_filters_total"]) for r in rows
          if r["verify"]["has_patch"]]
    res = [r["verify"]["resource_domain_in_patch"] for r in rows if r["verify"]["resource_domain_in_patch"] is not None]
    print(f"\n[verify] records={len(rows)}  evidence grounded {ev_g}/{ev_t}"
          f"  culprit_list==label {sum(lab)}/{len(lab)}"
          f"  fix filters found verbatim in patch {sum(x for x, _ in ff)}/{sum(y for _, y in ff)}"
          f"  resource domain in patch {sum(res)}/{len(res)}")


def cmd_verify(a):
    """Re-run the deterministic checks on stored records (no LLM calls)."""
    threads = {t["number"]: t for t in load_threads(THREADS)}
    rows = [json.loads(l) for l in RECORDS.read_text(encoding="utf-8").splitlines() if l.strip()]
    for r in rows:
        r["verify"] = core.verify(r["record"], threads[r["number"]])
    RECORDS.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    _verify_summary()


def _resolve_report(a, threads):
    if a.issue:
        t = next((t for t in threads if t["number"] == a.issue), None)
        if t is None:
            sys.exit(f"issue {a.issue} not in {THREADS}; run collect first")
        return t["title"], t["body"], a.issue, t
    txt = Path(a.file).read_text(encoding="utf-8")
    title = txt.splitlines()[0] if txt else "report"
    return title, txt, None, None


def cmd_triage(a):
    threads = load_threads(THREADS)
    title, body, num, t = _resolve_report(a, threads)
    retr = None if a.no_retrieval else core.Retriever(threads, core.load_records(RECORDS))
    pred, used = core.triage(_backend(a), title, body, retr, k=a.k, exclude=num, min_sim=a.min_sim)
    print(json.dumps(pred.model_dump(), indent=2, ensure_ascii=False))
    print("retrieved:", used, "| cited:", pred.cited_cases,
          "| cited-but-not-retrieved:", sorted(set(pred.cited_cases) - set(used)))
    if t is not None:
        print("\n[ground truth] label:", t.get("label_culprit_list"),
              "| fix commits:", [p["url"] for p in t["patches"]])
        for p in t["patches"]:
            print("  +", *p["added"][:8], sep="\n  + ")


def _hostset(lines):
    hs = set()
    for l in lines:
        hs |= {h for h in hosts_in(l)}
        hs |= {h.lower() for h in __import__("re").findall(r"([a-z0-9-]+(?:\.[a-z0-9-]+)+\.[a-z]{2,})", l.lower())}
    return hs


def score_triage(pred: dict, t: dict) -> dict:
    gold = t.get("label_culprit_list")
    pl = core.LIST_TO_LABEL.get(pred["culprit_list"], pred["culprit_list"])
    lines = [x for p in t["patches"] for x in p["added"] + p["removed"]]
    gold_hosts = _hostset(lines)
    gold_dom = {reg_domain(h) for h in gold_hosts}
    res = pred.get("culprit_resource")
    res_hosts = _hostset([res]) if res else set()
    fix_hosts = _hostset(pred.get("proposed_fix_filters", []))
    return {
        "list_correct": (pl == gold) if gold else None,
        "resource_domain_hit": bool({reg_domain(h) for h in res_hosts} & gold_dom) if (lines and res_hosts) else (False if lines else None),
        "fix_host_hit": bool(fix_hosts & gold_hosts) if lines else None,
    }


def cmd_eval_triage(a):
    threads = load_threads(THREADS)
    records = core.load_records(RECORDS)
    retr = core.Retriever(threads, records)
    be = None if a.only_heuristic else _backend(a)
    conds = ["heuristic"] + ([] if be is None else ["llm", "llm+rag"])
    targets = [t for t in threads if t.get("label_culprit_list") or t["patches"]][: a.limit or None]
    prev = {}
    if (REPORTS / "triage_eval.jsonl").exists() and not a.force:  # resume: keep finished predictions
        for l in (REPORTS / "triage_eval.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(l)
            prev[(r["number"], r["cond"])] = r
    rows = []

    def work(job):
        t, c = job
        if (t["number"], c) in prev:
            r = prev[(t["number"], c)]
            return t, c, r["pred"], r["retrieved"]
        try:
            if c == "heuristic":
                p, used = heuristic_triage(t["title"], t["body"]).model_dump(), []
            else:
                pr, used = core.triage(be, t["title"], t["body"], retr if c == "llm+rag" else None,
                                       k=a.k, exclude=t["number"])
                p = pr.model_dump()
            return t, c, p, used
        except Exception as e:
            print(f"#{t['number']} {c}: FAILED {e}", file=sys.stderr)
            return t, c, None, []

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        results = list(ex.map(work, [(t, c) for t in targets for c in conds]))
    for t, c, p, used in results:
        if p is None:
            continue
        s = score_triage(p, t)
        rows.append({"number": t["number"], "cond": c, "pred": p, "retrieved": used, **s})
        print(f"#{t['number']:>6} {c:<9} list={p['culprit_list']:<12} gold={t.get('label_culprit_list')!s:<12} "
              f"res={s['resource_domain_hit']!s:<5} fix={s['fix_host_hit']}")
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "triage_eval.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                               encoding="utf-8")
    md = ["| condition | culprit list acc. | resource domain hit | fix host hit |", "|---|---|---|---|"]
    for c in conds:
        rs = [r for r in rows if r["cond"] == c]
        f = lambda k: (lambda xs: f"{sum(xs)}/{len(xs)} ({100*sum(xs)/max(1,len(xs)):.0f}%)")(
            [r[k] for r in rs if r[k] is not None])
        md.append(f"| {c} | {f('list_correct')} | {f('resource_domain_hit')} | {f('fix_host_hit')} |")
    (REPORTS / "triage_eval.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n" + "\n".join(md))


def cmd_report(a):
    threads = {t["number"]: t for t in load_threads(THREADS)}
    rows = [json.loads(l) for l in RECORDS.read_text(encoding="utf-8").splitlines() if l.strip()]
    recs = {r["number"]: r["record"] for r in rows}
    REPORTS.mkdir(exist_ok=True)
    with (DATA / "dataset.csv").open("w", newline="", encoding="utf-8") as f:
        cols = ["number", "url", "site", "broken_feature", "symptom", "culprit_list", "culprit_filter",
                "culprit_resource", "culprit_resource_kind", "fix_type", "fix_filters", "mixed_script",
                "functional_dependency", "confidence"]
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for n, r in recs.items():
            w.writerow({"number": n, "url": threads[n]["url"], **{k: r[k] for k in cols[2:] if k != "fix_filters"},
                        "fix_filters": " | ".join(r["fix_filters"])})
    md = [f"# Breakage dataset report ({len(recs)} records)\n"]
    for field in ["broken_feature", "culprit_list", "culprit_resource_kind", "fix_type", "mixed_script"]:
        md.append(f"## {field}\n\n| value | n |\n|---|---|")
        md += [f"| {k} | {v} |" for k, v in Counter(r[field] for r in recs.values()).most_common()]
        md.append("")
    md.append("## Mixed-script cases (mixed_script = yes)\n")
    for n, r in recs.items():
        if r["mixed_script"] == "yes":
            md.append(f"- [#{n}]({threads[n]['url']}) **{r['site']}** `{r['culprit_resource']}`: {r['mixed_script_rationale']}")
    if a.backend != "none":
        syn, bad = core.synthesize(_backend(a), list(threads.values()), recs)
        md.append("\n## LLM synthesis (verify before use)\n")
        for title, items in [("Recurring patterns", syn.recurring_patterns),
                             ("Mixed-script candidates for repair research", syn.mixed_script_candidates)]:
            md.append(f"### {title}\n")
            md += [f"- {p.pattern} (issues: {', '.join('#'+str(i) for i in p.issues)}). *Implication:* {p.research_implication}"
                   for p in items]
            md.append("")
        md.append("### Dataset gaps\n")
        md += [f"- {g}" for g in syn.dataset_gaps]
        md.append(f"\n_Citation check: {len(bad)} cited issue numbers not in the dataset {bad}_")
    (REPORTS / "dataset_report.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"wrote {REPORTS/'dataset_report.md'} and {DATA/'dataset.csv'}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="brminer", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--backend", default="anthropic", choices=["anthropic", "claude-cli", "mock", "heuristic", "none"])
    p.add_argument("--model", default=None)
    p.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    p.add_argument("--workers", type=int, default=4, help="parallel LLM calls")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("collect")
    s.add_argument("--repo", default="uBlockOrigin/uAssets")
    s.add_argument("--query", default="is:closed breakage in:title label:fixed")
    s.add_argument("--limit", type=int, default=100)
    s = sub.add_parser("mine")
    s.add_argument("--limit", type=int, default=0)
    s.add_argument("--force", action="store_true")
    s = sub.add_parser("triage")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--issue", type=int)
    g.add_argument("--file")
    s.add_argument("--k", type=int, default=5)
    s.add_argument("--no-retrieval", action="store_true")
    s.add_argument("--min-sim", type=float, default=0.3,
                   help="only show past cases at least this similar (eval showed weak matches hurt)")
    s = sub.add_parser("eval-triage")
    s.add_argument("--limit", type=int, default=0)
    s.add_argument("--k", type=int, default=5)
    s.add_argument("--only-heuristic", action="store_true")
    s.add_argument("--force", action="store_true", help="recompute instead of resuming")
    sub.add_parser("report")
    sub.add_parser("verify")
    a = p.parse_args(argv)
    {"collect": cmd_collect, "mine": cmd_mine, "triage": cmd_triage,
     "eval-triage": cmd_eval_triage, "report": cmd_report, "verify": cmd_verify}[a.cmd](a)


if __name__ == "__main__":
    main()
