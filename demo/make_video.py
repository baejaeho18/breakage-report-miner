"""Build the demo video (MP4) from REAL captured command output.

Each scene shows a command and the output that command actually printed when it was run
(demo/captures/*.txt, produced by running brminer), with Korean narration synthesised by the
Windows TTS voice (Microsoft Heami) and subtitles. Requires: pillow, imageio, imageio-ffmpeg.

    python demo/make_video.py            # -> demo/demo.mp4
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import textwrap
import wave
from pathlib import Path

import imageio.v2 as imageio
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CAP = HERE / "captures"
W, H, FPS = 1280, 720, 8
MONO = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 17)
MONO_B = ImageFont.truetype("C:/Windows/Fonts/consolab.ttf", 17)
KO = ImageFont.truetype("C:/Windows/Fonts/malgun.ttf", 22)
KO_B = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 30)
KO_T = ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", 46)
BG, FG, DIM, ACC, GRN, YEL = (24, 26, 33), (220, 223, 228), (130, 136, 150), (97, 175, 239), (152, 195, 121), (229, 192, 123)
COLS, ROWS = 108, 22


def cap(name: str) -> list[str]:
    return (CAP / name).read_text(encoding="utf-8").splitlines()


def wrap(lines: list[str]) -> list[str]:
    out = []
    for l in lines:
        out += textwrap.wrap(l, COLS, subsequent_indent="    ", replace_whitespace=False, drop_whitespace=False) or [""]
    return out


def issue_card() -> list[str]:
    t = next(json.loads(l) for l in (ROOT / "data/threads.jsonl").read_text(encoding="utf-8").splitlines()
             if json.loads(l)["number"] == 34237)
    body = t["body"].split("### Description", 1)[-1].strip().splitlines()[:9]
    lines = [f"{t['url']}", f"#{t['number']}  {t['title']}    labels: {', '.join(t['labels'])}", ""]
    lines += body + ["", "COMMENTS:"] + [f"  {c['author']}: {c['body'][:95]}" for c in t["comments"]]
    lines += ["", f"linked commits: {len(t['patches'])}  " + " ".join(p['url'].split('/')[4] for p in t['patches'])]
    return lines


def triage_view() -> list[str]:
    lines = cap("triage_32857.txt")
    d = json.loads("\n".join(lines[: next(i for i, l in enumerate(lines) if l.startswith("}")) + 1]))
    rest = [l for l in lines[lines.index("}") + 1:] if l.strip() not in ("", "+")]
    out = [f"culprit_list         : {d['culprit_list']}", "proposed_fix_filters :"]
    out += [f"   {f}" for f in d["proposed_fix_filters"]]
    out += ["cited_cases          : " + ", ".join(f"#{c}" for c in d["cited_cases"]),
            "reasoning (excerpt)  : " + d["reasoning"][:420] + " ...", ""]
    return out + rest


SCENES = [
    dict(title="Breakage Report Miner", kind="title",
         sub="LLM으로 콘텐츠 차단기 breakage 신고를 검증된 연구 데이터셋으로",
         say="안녕하세요. 저는 광고와 트래커 차단 때문에 웹사이트가 깨지는 문제, 그리고 기능과 추적을 함께 수행하는 "
             "mixed tracking script의 수리를 연구하고 있습니다. 이번 과제에서는 제 연구용 breakage 데이터셋을 "
             "계속 늘려 주는 LLM 도구, Breakage Report Miner를 만들었습니다."),
    dict(title="문제: 정보가 흩어져 있다", cmd="(GitHub) uBlockOrigin/uAssets issue #34237", lines=issue_card(),
         say="필터 리스트 저장소에는 이런 breakage 신고가 수만 건 있습니다. 어떤 기능이 깨졌는지, 어떤 규칙이 무엇을 막았는지, "
             "어떻게 고쳤는지가 신고 본문, 메인테이너 댓글, 그리고 다른 저장소의 커밋에 흩어져 있습니다. "
             "지금까지는 이것을 제가 손으로 읽고 옮겼습니다."),
    dict(title="1. collect: 신고, 댓글, 라벨, 수정 커밋 수집", cmd="python -m brminer collect --limit 100",
         lines=cap("collect.txt") + ["", "$ python demo/summarize_threads.py"] + cap("threads_summary.txt"),
         say="첫 단계는 수집입니다. GitHub API로 해결된 breakage 이슈 53건을 모으고, 댓글과 이슈 이벤트에서 "
             "수정 커밋을 찾아 실제 필터 변경 내용까지 붙입니다. 모든 요청은 캐시되어 다시 실행해도 비용이 없습니다."),
    dict(title="2. mine: LLM이 스레드를 스키마 레코드로", cmd="python -m brminer mine   # record for #34237",
         lines=cap("record_34237.txt"),
         say="두 번째는 LLM 추출입니다. Claude가 스레드 하나를 정해진 스키마의 레코드로 바꿉니다. "
             "깨진 기능은 로그인, 원인 리스트는 EasyPrivacy, 수정 방식은 규칙 제거이고, 근거 인용문도 다섯 개 붙어 있습니다. "
             "mixed script 여부는, 신고자가 추적 가능성을 추측으로만 말했기 때문에 unclear로 남겼습니다."),
    dict(title="검증: LLM을 믿지 않고 코드로 확인", cmd="python -m brminer verify", lines=cap("verify.txt"),
         say="중요한 것은 검증입니다. 인용문이 원문에 실제로 있는지, 수정 필터가 실제 커밋에 있는지, 원인 리스트가 "
             "메인테이너 라벨과 같은지를 코드로 확인합니다. 인용문 267개가 모두 원문에 있었고, 원인 리스트는 37건 중 34건이 "
             "라벨과 일치했습니다. 같은 일을 키워드 규칙으로 하면 14건에 그칩니다."),
    dict(title="3. triage: 새 신고를 내 데이터셋으로 진단", cmd="python -m brminer triage --issue 32857 --min-sim 0",
         lines=triage_view(),
         say="세 번째는 새 신고 진단입니다. 메인테이너 답변이 오기 전의 신고 본문만 주고, 제 데이터셋에서 비슷한 과거 사례를 찾아 붙입니다. "
             "이 신고는 로그인 폼이 계속 새로고침된다는 말뿐입니다. 도구는 과거 Ubisoft의 DataDome 사례를 근거로 "
             "DataDome 예외 필터를 제안했고, 아래에 출력된 실제 수정 커밋도 DataDome 예외였습니다. "
             "다만 이번 실행에서는 원인 리스트를 unknown으로 남겼는데, LLM 출력은 실행마다 조금씩 달라집니다."),
    dict(title="평가: 휴리스틱 vs LLM vs LLM + 내 데이터셋", cmd="type reports\\triage_eval.md",
         lines=(ROOT / "reports/triage_eval.md").read_text(encoding="utf-8").splitlines()
         + ["", "first run (tools enabled, LEAKY): llm 16/37  ->  sandboxed rerun: llm 7/37"],
         say="53건 전체를 하나씩 빼고 평가했습니다. 원인 리스트 정확도는 휴리스틱 5건, LLM 단독 7건, 제 데이터셋을 붙이면 11건입니다. "
             "처음 평가에서는 LLM이 도구로 디스크의 정답 파일을 읽어 점수가 16건으로 부풀었습니다. "
             "도구를 끄고 빈 폴더에서 다시 재서 바로잡았고, 이 과정도 보고서에 적었습니다."),
    dict(title="4. report: mixed-script 후보와 한계", cmd="python -m brminer report",
         lines=["Mixed-script candidates for repair research (LLM synthesis, citation check: 0 invalid):", ""]
         + cap("mixed.txt") + ["", "manual check: 7/8 mixed_script=yes records justified, 1 over-call"],
         say="마지막으로 리포트 단계는 사례들을 묶어 수리 연구 후보를 뽑습니다. DataDome, Piano와 Cxense, 로그인 흐름 안의 분석 스크립트 같은 "
             "후보는 제가 바로 실험에 쓸 수 있습니다. 한계도 분명합니다. mixed 여부에는 정답이 없어 제가 검토해야 하고, "
             "스크린샷에만 있는 정보는 보지 못합니다. 그래도 데이터셋을 늘리는 가장 지루한 일을 대신해 주기 때문에, "
             "과제가 끝난 뒤에도 계속 쓸 생각입니다. 감사합니다."),
]


def tts(text: str, out: Path) -> float:
    ps = out.with_suffix(".ps1")
    txt = out.with_suffix(".txt")
    txt.write_text(text, encoding="utf-8")
    ps.write_text(
        "Add-Type -AssemblyName System.Speech\n"
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
        "$s.SelectVoice('Microsoft Heami Desktop')\n$s.Rate = 1\n"
        f"$s.SetOutputToWaveFile('{out}')\n"
        f"$s.Speak([IO.File]::ReadAllText('{txt}', [Text.Encoding]::UTF8))\n$s.Dispose()\n", encoding="utf-8-sig")
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps)], check=True)
    with wave.open(str(out)) as w:
        return w.getnframes() / w.getframerate()


def subtitles(text: str, dur: float) -> list[tuple[float, float, str]]:
    sents = [s.strip() + "." for s in text.replace("?", ".").split(".") if s.strip()]
    total = sum(len(s) for s in sents)
    t, out = 0.0, []
    for s in sents:
        d = dur * len(s) / total
        out.append((t, t + d, s))
        t += d
    return out


def draw_sub(d: ImageDraw.ImageDraw, s: str):
    lines = textwrap.wrap(s, 46)
    y = H - 28 - 34 * len(lines)
    d.rectangle([0, y - 12, W, H], fill=(0, 0, 0))
    for i, l in enumerate(lines):
        w = d.textlength(l, font=KO)
        d.text(((W - w) / 2, y + 34 * i), l, font=KO, fill=(255, 255, 255))


def frame(scene: dict, t: float, dur: float, subs) -> np.ndarray:
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    cur = next((s for a, b, s in subs if a <= t < b), subs[-1][2])
    if scene.get("kind") == "title":
        for txt, f, y, c in [(scene["title"], KO_T, 230, FG), (scene["sub"], KO_B, 310, ACC),
                             ("CSE554 Advanced Data Mining · Assignment #2", KO, 380, DIM)]:
            d.text(((W - d.textlength(txt, font=f)) / 2, y), txt, font=f, fill=c)
        draw_sub(d, cur)
        return np.asarray(im)
    d.rectangle([0, 0, W, 54], fill=(40, 44, 52))
    d.text((24, 10), scene["title"], font=KO_B, fill=YEL)
    x0, y0, lh = 24, 72, 22
    cmd = scene["cmd"]
    n = min(len(cmd), int(len(cmd) * t / 1.5))
    d.text((x0, y0), "$ ", font=MONO_B, fill=GRN)
    d.text((x0 + 20, y0), cmd[:n] + ("_" if t < 1.5 else ""), font=MONO_B, fill=FG)
    body = wrap(scene["lines"])
    shown = 0 if t < 1.8 else min(len(body), int(len(body) * (t - 1.8) / max(1.0, 0.35 * dur)) + 1)
    vis = body[:shown]
    if len(vis) > ROWS:  # scroll through long output over the rest of the scene
        extra = len(body) - ROWS
        k = min(extra, int(extra * max(0.0, t - 0.45 * dur) / (0.45 * dur)))
        vis = body[k:k + ROWS] if shown == len(body) else vis[-ROWS:]
    for i, l in enumerate(vis):
        col = GRN if l.lstrip().startswith(("@@", "+", "[verify]", "|")) else FG
        d.text((x0, y0 + 30 + i * lh), l, font=MONO, fill=col)
    draw_sub(d, cur)
    return np.asarray(im)


def main():
    out = HERE / "demo.mp4"
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        wavs, durs = [], []
        for i, sc in enumerate(SCENES):
            w = td / f"s{i}.wav"
            durs.append(tts(sc["say"], w) + 0.8)
            wavs.append(w)
        # concatenate narration with 0.8 s pauses
        params, data = None, b""
        for w, dur in zip(wavs, durs):
            with wave.open(str(w)) as f:
                params = f.getparams()
                frames = f.readframes(f.getnframes())
                pad = int((dur * params.framerate) - f.getnframes()) * params.sampwidth * params.nchannels
                data += frames + b"\x00" * max(0, pad)
        audio = td / "narration.wav"
        with wave.open(str(audio), "wb") as f:
            f.setparams(params)
            f.writeframes(data)
        silent = td / "video.mp4"
        writer = imageio.get_writer(str(silent), fps=FPS, codec="libx264", quality=7, macro_block_size=8)
        for sc, dur in zip(SCENES, durs):
            subs = subtitles(sc["say"], dur - 0.8)
            for k in range(int(dur * FPS)):
                writer.append_data(frame(sc, k / FPS, dur, subs))
        writer.close()
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(silent), "-i", str(audio), "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "128k", "-shortest", str(out)], check=True)
    print(f"wrote {out}  ({sum(durs):.0f} s)")


if __name__ == "__main__":
    main()
