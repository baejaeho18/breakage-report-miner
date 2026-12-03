"""Print what `collect` gathered (used in the demo video)."""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from brminer.github import load_threads  # noqa: E402

T = load_threads(Path(__file__).resolve().parent.parent / "data/threads.jsonl")
print(f"threads: {len(T)}   comments: {sum(len(t['comments']) for t in T)}   "
      f"fix commits: {sum(len(t['patches']) for t in T)}")
print("maintainer labels:", dict(Counter(t["label_culprit_list"] for t in T if t["label_culprit_list"])))
print("commit repos:", dict(Counter("/".join(p["url"].split("/")[3:5]) for t in T for p in t["patches"])))
