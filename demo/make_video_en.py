"""Demo video with the author's own (Korean) voice recording, English on-screen text and
English subtitles. Screens show real captured command output (demo/captures/).

    python demo/make_video_en.py demo/voice/user_voice.m4a   # -> demo/demo_en.mp4

Scene boundaries and subtitle timings come from the recording's transcript
(demo/transcribe.py -> demo/voice/user_voice16k.segments.json), checked by hand.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

import imageio.v2 as imageio
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw

import make_video as mv  # reuse rendering helpers and captured content

HERE = Path(__file__).resolve().parent
W, H, FPS = mv.W, mv.H, mv.FPS

# (start, title, command, lines) — start times in seconds within the recording
SCENES = [
    (0.0, "Breakage Report Miner", None, None),
    (24.6, "Problem: the evidence is scattered", "(GitHub) uBlockOrigin/uAssets issue #34237", mv.issue_card()),
    (47.6, "1. collect: reports, comments, labels, fix commits", "python -m brminer collect --limit 100",
     mv.cap("collect.txt") + ["", "$ python demo/summarize_threads.py"] + mv.cap("threads_summary.txt")),
    (64.6, "2. mine: the LLM turns a thread into a typed record", "python -m brminer mine   # record for #34237",
     mv.cap("record_34237.txt")),
    (89.6, "Verification: checked by code, not trusted", "python -m brminer verify", mv.cap("verify.txt")),
    (114.6, "3. triage: diagnose a new report with my dataset", "python -m brminer triage --issue 32857 --min-sim 0",
     mv.triage_view()),
    (148.0, "Evaluation: heuristic vs LLM vs LLM + my dataset", "type reports\\triage_eval.md",
     (mv.ROOT / "reports/triage_eval.md").read_text(encoding="utf-8").splitlines()
     + ["", "first run (tools enabled, LEAKY): llm 16/37  ->  sandboxed rerun: llm 7/37"]),
    (174.6, "4. report: mixed-script candidates and limitations", "python -m brminer report",
     ["Mixed-script candidates for repair research (LLM synthesis, citation check: 0 invalid):", ""]
     + mv.cap("mixed.txt") + ["", "manual check: 7/8 mixed_script=yes records justified, 1 over-call"]),
]

# English subtitles aligned to the transcript segments of the recording
SUBS = [
    (1.6, 14.6, "Hello. I study websites that break because of ad and tracker blocking, and the repair of "
                "mixed tracking scripts that do both site functionality and tracking."),
    (14.6, 24.6, "For this assignment I built Breakage Report Miner, an LLM tool that keeps growing "
                 "my breakage dataset for research."),
    (24.6, 29.6, "Filter-list repositories hold tens of thousands of breakage reports like this one."),
    (29.6, 41.6, "What broke, which rule blocked what, and how it was fixed are scattered across the report, "
                 "maintainer comments, and commits in other repositories."),
    (41.6, 47.6, "Until now I read these threads and copied the facts by hand."),
    (47.6, 59.6, "Step one is collection: the GitHub API gathers 53 resolved breakage issues, finds the fix "
                 "commits in comments and issue events, and attaches the actual filter changes."),
    (59.6, 64.6, "Every request is cached, so re-running costs nothing."),
    (64.6, 71.6, "Step two is LLM extraction: Claude turns one thread into a record with a fixed schema."),
    (71.6, 81.6, "The broken feature is login, the culprit list is EasyPrivacy, the fix removed the rule, "
                 "and five evidence quotes are attached."),
    (81.6, 89.6, "Mixed script is left 'unclear', because the reporter only guessed that the request "
                 "might carry tracking."),
    (89.6, 100.6, "Verification is the key part: code checks that every quote exists in the thread, that fix "
                  "filters exist in the real commits, and that the culprit list matches the maintainers' label."),
    (100.6, 110.6, "All 267 quotes were found in the source, and the culprit list matched the label in 34 of 37 cases."),
    (110.6, 114.6, "Keyword rules get only 14."),
    (114.6, 125.6, "Step three diagnoses a new report: it sees only the report text, before maintainers reply, "
                   "plus similar past cases retrieved from my dataset."),
    (125.6, 130.6, "This report only says that the login form keeps reloading."),
    (130.6, 139.6, "Citing the earlier Ubisoft DataDome case, the tool proposed a DataDome exception, and the "
                   "real fix printed below was also a DataDome exception."),
    (139.6, 148.0, "This run left the culprit list as 'unknown': LLM output varies a little from run to run."),
    (148.6, 152.6, "I evaluated all 53 cases leave-one-out."),
    (152.6, 159.6, "Culprit-list accuracy: heuristic 5, LLM alone 7, and 11 with my dataset."),
    (159.6, 168.6, "In the first evaluation the LLM used tools to read the answer file on disk, inflating "
                   "its score to 16."),
    (168.6, 174.6, "I disabled tools, re-ran it in an empty folder, and documented this in the report."),
    (174.6, 179.6, "Finally, the report step groups cases into candidates for repair research."),
    (179.6, 188.6, "Candidates such as DataDome, Piano and Cxense, and analytics scripts inside login flows "
                   "are ready for my experiments."),
    (188.6, 190.6, "The limitations are clear."),
    (190.6, 197.6, "Mixed-script status has no ground truth, so I must review it, and information that is "
                   "only in screenshots is invisible to the tool."),
    (197.6, 205.6, "Still, it takes over the most tedious part of growing my dataset, so I will keep "
                   "using it after this course."),
    (205.6, 209.3, "Thank you."),
]

# Subtitles follow the spoken language (Korean); set SUB_LANG = "en" for English subtitles.
SUB_LANG = "en"
if SUB_LANG == "ko":
    from subs_ko import SUBS_KO as SUBS  # noqa: E402,F811


def draw_sub_en(d: ImageDraw.ImageDraw, s: str):
    lines = textwrap.wrap(s, 46 if SUB_LANG == "ko" else 78)
    y = H - 24 - 30 * len(lines)
    d.rectangle([0, y - 12, W, H], fill=(0, 0, 0))
    for i, l in enumerate(lines):
        w = d.textlength(l, font=mv.KO)
        d.text(((W - w) / 2, y + 30 * i), l, font=mv.KO, fill=(255, 255, 255))


def render(t: float, idx: int, start: float, dur: float) -> np.ndarray:
    _, title, cmd, lines = SCENES[idx]
    sub = next((s for a, b, s in SUBS if a <= t < b), "")
    if cmd is None:
        im = Image.new("RGB", (W, H), mv.BG)
        d = ImageDraw.Draw(im)
        for txt, f, y, c in [(title, mv.KO_T, 220, mv.FG),
                             ("Turning content-blocker breakage reports into a verified research dataset with an LLM",
                              mv.KO, 300, mv.ACC),
                             ("CSE554 Advanced Data Mining · Assignment #2 · Jaeho Bae", mv.KO, 360, mv.DIM)]:
            d.text(((W - d.textlength(txt, font=f)) / 2, y), txt, font=f, fill=c)
    else:
        sc = {"title": title, "cmd": cmd, "lines": lines}
        arr = mv.frame(sc, t - start, dur, [(0, 1e9, "")])
        im = Image.fromarray(arr.copy())
        d = ImageDraw.Draw(im)
        d.rectangle([0, H - 110, W, H], fill=mv.BG)  # clear the Korean subtitle bar from mv.frame
    if sub:
        draw_sub_en(d, sub)
    return np.asarray(im)


def main(audio: str):
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    total = 209.4
    out = HERE / "demo_en.mp4"
    with tempfile.TemporaryDirectory() as td:
        silent = Path(td) / "v.mp4"
        wr = imageio.get_writer(str(silent), fps=FPS, codec="libx264", quality=7, macro_block_size=8)
        starts = [s[0] for s in SCENES] + [total]
        for k in range(int(total * FPS)):
            t = k / FPS
            idx = max(i for i in range(len(SCENES)) if starts[i] <= t)
            wr.append_data(render(t, idx, starts[idx], starts[idx + 1] - starts[idx]))
        wr.close()
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(silent), "-i", audio, "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-shortest", str(out)], check=True)
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1])
