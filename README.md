# Breakage Report Miner (`brminer`)

An LLM-powered tool that turns public content-blocker **breakage reports** into a structured,
machine-verified dataset, and uses that dataset to **triage new reports** (likely culprit list,
blocked resource, candidate fix filter, mixed-script hypothesis).

It is built for research on *website breakage caused by privacy/ad blocking* and on
*repairing mixed tracking scripts* (resources that serve both site functionality and tracking).

## Why

Filter-list maintainers resolve thousands of breakage reports on GitHub. Each thread holds
exactly what breakage research needs (which feature broke, which rule and resource caused it,
how it was fixed), but in free text, spread across a report, comments and a commit in another
repository. Collecting it by hand does not scale, and keyword rules cannot tell *why* a login
form depended on a blocked identity endpoint, or whether that endpoint also tracks users.

## What it does

| Command | Input | Output | LLM role |
|---|---|---|---|
| `collect` | GitHub issue search (default: closed, `label:fixed`, "breakage" in title of `uBlockOrigin/uAssets`) | `data/threads.jsonl`: report, comments, labels, **fix-commit patches** (from comment links and issue events) | none |
| `mine` | threads | `data/records.jsonl`: one typed record per thread (feature, symptom, culprit list/rule/resource, fix type, fix filters, mixed-script judgement, evidence quotes) **plus machine verification** | extraction + reasoning, schema-constrained |
| `triage` | a new report (`--issue N` or `--file report.md`) | predicted culprit, proposed uBO filter, debug steps, cited past cases | reasoning over the report + retrieved similar cases from *your* dataset |
| `eval-triage` | labelled threads | leave-one-out accuracy for heuristic vs LLM vs LLM+retrieval, `reports/triage_eval.md` | — |
| `report` | records | `data/dataset.csv`, `reports/dataset_report.md` with tables, mixed-script cases and an LLM synthesis with a citation check | cross-case synthesis |

**Verification (no trust in the LLM):** every evidence quote must appear verbatim in the
thread; fix filters are checked against the actual commit patch; the culprit list is compared
with maintainers' `broken by …` labels; cited issue numbers are checked to exist.

## Install

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
```

LLM access (one of):

- **Anthropic API** (default backend): set `ANTHROPIC_API_KEY` in your shell. Default model
  `claude-opus-5-5`; override with `--model` or `BRMINER_MODEL`.
- **Claude Code CLI**: `--backend claude-cli` uses `claude -p` (log in with `claude` first).
  The CLI is run with all tools disabled (`--tools ""`), no MCP servers, and an empty working
  directory, so the model cannot read the dataset on disk. (An early run with tools enabled let the
  model read stored answers; see `reports/triage_eval_LEAKY_tools_enabled.md`.)

Optional: `GITHUB_TOKEN` raises the GitHub API limit from 60 to 5,000 requests/hour.
Everything fetched is cached under `data/cache/`, so re-running `collect` resumes after a rate limit.

## Usage

```bash
python -m brminer collect --limit 100          # fetch threads (cached)
python -m brminer mine                         # LLM extraction + verification summary
python -m brminer triage --issue 32857         # leave-one-out triage of a known issue (hides past cases below --min-sim 0.3)
python -m brminer triage --file samples/new_report.md
python -m brminer eval-triage --limit 30       # heuristic vs LLM vs LLM+RAG
python -m brminer report                       # dataset.csv + dataset_report.md
```

`--backend heuristic` (for `mine`/`eval-triage`) runs the LLM-free baseline, and
`--backend none` makes `report` skip the LLM synthesis.

Offline tests (no key, no network): `python tests/test_offline.py`.

## Example (issue #34237, delfi.ee)

The report says the login form is missing; the reporter points at an EasyPrivacy rule
`/identity/token/verify?browser_id=` hitting `auth.piano.delfi.ee`. A maintainer replies that
the same problem hits slate.com and removes the entry because *"Piano is too problematic"*.
`mine` turns this into a record with `broken_feature=login_auth`, `culprit_list=EasyPrivacy`,
`culprit_resource_kind=third_party_functional_script`, `mixed_script` judged from the evidence
(Piano provides both identity/paywall and analytics), and evidence quotes that are machine-checked.

## Results on 53 resolved uAssets breakage threads (Claude Opus via CLI)

| Mining check | Heuristic | LLM |
|---|---|---|
| Evidence quotes found verbatim | 16/16 | 267/267 |
| Culprit list = maintainer label | 14/37 | 34/37 |
| Fix filters verbatim in commits | 164/164 (copies all lines) | 119/148 |

| Triage from report text only (leave-one-out) | Culprit list | Fix host match |
|---|---|---|
| Heuristic | 5/37 | 1/53 |
| LLM, no retrieval | 7/37 | 17/53 |
| LLM + own dataset (k=5) | 11/37 | 18/53 |

Mixed-script spot check: 7 of 8 `yes` records justified (`reports/manual_check_mixed.md`).
Reproduce everything with `bash run_all.sh claude-cli opus` (or `anthropic`).

## Layout

```
brminer/   github.py (collection, patches)  schema.py (typed records)  llm.py (backends)
           core.py (mine, verify, retrieve, triage, synthesize)  baseline.py (LLM-free ablation)  cli.py
tests/     test_offline.py
data/      threads.jsonl  records.jsonl  dataset.csv   (cache/ is git-ignored)
reports/   triage_eval.md  dataset_report.md
samples/   new_report.md
demo/      make_video.py (renders the demo video from captures/, real command output, with TTS narration)
```

## Limitations

- Ground truth is partial: only some threads link a fix commit, and `broken by …` labels exist
  for about two thirds of threads. "Mixed script" has no ground truth; it is an LLM judgement
  with evidence and must be spot-checked.
- Domain matching uses a crude registrable-domain rule (no Public Suffix List).
- Data comes from one tracker (uAssets); other lists (EasyList, AdGuard) use different templates.

## Acknowledgements

Data: public issues of [uBlockOrigin/uAssets](https://github.com/uBlockOrigin/uAssets) and linked
filter-list commits. LLM: Anthropic Claude via the `anthropic` Python SDK. Retrieval: scikit-learn TF-IDF.
