"""Narrated walkthrough of Canon, recorded like a person would: docs/demo/canon.mp4

The voice is Kokoro-82M (Apache-2.0) run locally through kokoro-onnx, so nothing leaves the machine.
The screen is real: the dashboards from the gh-pages branch (the recorded hosted-Meko run and the
enterprise scenario), the deck's own slides, and a terminal replaying real logs and real CLI output.
A visible pointer moves on eased curves and clicks what is being talked about, each sentence drives
its own actions, and Chrome's screencast captures crisp 1920x1080 JPEG frames with their timestamps.

    python scripts/human_video.py --site http://localhost:8770 --slides /path/slides.html \
        --term /path/term.html --kokoro /path/kokoro-dir --out docs/demo/canon.mp4
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import html
import json
import random
import re
import subprocess
import time
from pathlib import Path

import numpy as np
import soundfile as sf

W, H, DSF, FPS = 1536, 864, 1.25, 30
SR = 24000
SPOKEN = {"D-001": "D one", "D-002": "D two", "httpx": "H T T P X", "ML-KEM": "M L KEM", "CNSA 2.0": "C N S A two point oh",
          "TLS": "T L S", "RSA": "R S A", "ISSM": "I S S M", "CLI": "C L I"}

CURSOR_JS = r"""
(() => {
  const install = () => {
    if (document.getElementById('__cur') || !document.documentElement) return;
    const c = document.createElement('div'); c.id = '__cur';
    c.innerHTML = '<svg width="26" height="34" viewBox="0 0 22 30"><path d="M2 2 L2 24 L8 18.5 L12 28 L16 26.4 L12 17 L20 17 Z" fill="#111" stroke="#fff" stroke-width="1.7" stroke-linejoin="round"/></svg>';
    Object.assign(c.style, {position: 'fixed', left: 0, top: 0, zIndex: 2147483647, pointerEvents: 'none',
      filter: 'drop-shadow(0 2px 3px rgba(0,0,0,.4))', transform: `translate(${window.__cx ?? 900}px,${window.__cy ?? 520}px)`});
    document.documentElement.appendChild(c);
    const r = document.createElement('div'); r.id = '__ring';
    Object.assign(r.style, {position: 'fixed', left: 0, top: 0, width: '40px', height: '40px', borderRadius: '50%',
      border: '3px solid rgba(232,116,59,.95)', zIndex: 2147483646, pointerEvents: 'none', opacity: 0});
    document.documentElement.appendChild(r);
  };
  window.__install = install;
  window.__moveCursor = (x, y, ms) => new Promise(res => {
    install(); const c = document.getElementById('__cur');
    const x0 = window.__cx ?? 900, y0 = window.__cy ?? 520, t0 = performance.now();
    const bx = (x0 + x) / 2 + (Math.random() - .5) * Math.min(160, Math.abs(y - y0) + 40);
    const by = (y0 + y) / 2 + (Math.random() - .5) * Math.min(120, Math.abs(x - x0) + 40);
    const ease = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
    const f = now => {
      const t = Math.min(1, (now - t0) / ms), e = ease(t);
      const px = (1 - e) * (1 - e) * x0 + 2 * (1 - e) * e * bx + e * e * x;
      const py = (1 - e) * (1 - e) * y0 + 2 * (1 - e) * e * by + e * e * y;
      c.style.transform = `translate(${px}px,${py}px)`; window.__cx = px; window.__cy = py;
      t < 1 ? requestAnimationFrame(f) : res();
    };
    requestAnimationFrame(f);
  });
  window.__pulse = () => {
    install(); const r = document.getElementById('__ring'), x = window.__cx - 18, y = window.__cy - 18;
    r.animate([{transform: `translate(${x}px,${y}px) scale(.35)`, opacity: .95}, {transform: `translate(${x}px,${y}px) scale(1.25)`, opacity: 0}],
              {duration: 480, easing: 'ease-out'});
  };
  document.addEventListener('DOMContentLoaded', install);
})();
"""


class Rig:
    """One Chrome page: a pointer that moves like a hand, and a screencast that keeps every frame."""

    def __init__(self, page, cdp):
        self.page, self.cdp = page, cdp
        self.cx, self.cy = 900.0, 520.0
        self.frames: list[tuple[float, bytes]] = []
        self.on = False
        cdp.on("Page.screencastFrame", self._frame)

    def _frame(self, ev):
        if self.on:
            self.frames.append((ev["metadata"]["timestamp"], base64.b64decode(ev["data"])))
        asyncio.ensure_future(self.cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]}))

    async def start(self):
        self.frames, self.on = [], True
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": int(W * DSF),
                                                     "maxHeight": int(H * DSF), "everyNthFrame": 1})

    async def stop(self):
        self.on = False
        await self.cdp.send("Page.stopScreencast")

    async def goto(self, url):
        await self.page.goto(url)
        await self.page.wait_for_timeout(900)
        await self.page.evaluate(f"window.__cx={self.cx}; window.__cy={self.cy}; window.__install()")

    async def move(self, target, ms=None, jitter=6):
        if isinstance(target, tuple):
            x, y = target
        else:
            loc = self.page.locator(f"{target} >> visible=true").first if isinstance(target, str) else target
            await loc.scroll_into_view_if_needed()
            b = await loc.bounding_box()
            x, y = b["x"] + b["width"] * random.uniform(.35, .6), b["y"] + b["height"] * random.uniform(.4, .6)
        x += random.uniform(-jitter, jitter); y += random.uniform(-jitter, jitter)
        dist = ((x - self.cx) ** 2 + (y - self.cy) ** 2) ** .5
        ms = ms or int(min(1150, max(380, 260 + dist * .62)))
        await self.page.evaluate("([x,y,ms])=>window.__moveCursor(x,y,ms)", [x, y, ms])
        await self.page.mouse.move(x, y)
        self.cx, self.cy = x, y

    async def click(self, target, after=500):
        await self.move(target)
        await self.page.wait_for_timeout(random.randint(140, 280))
        await self.page.evaluate("window.__pulse()")
        await self.page.mouse.click(self.cx, self.cy)
        await self.page.wait_for_timeout(after)

    async def hover(self, target, dwell=700):
        await self.move(target)
        await self.page.wait_for_timeout(dwell)

    async def scroll(self, sel, dy, ms=900):
        await self.page.evaluate("([s,dy])=>document.querySelector(s).scrollBy({top:dy,behavior:'smooth'})", [sel, dy])
        await self.page.wait_for_timeout(ms)

    def row(self, text, group=None):
        loc = self.page.locator(".row", has_text=text)
        return loc.filter(has_text=group).first if group else loc.first

    # terminal page
    async def term(self, js, *args):
        await self.page.evaluate(js, list(args) if len(args) > 1 else (args[0] if args else None))

    async def type(self, cmd):
        await self.page.evaluate("()=>window.__prompt()")
        await self.page.evaluate("t=>window.__type(t)", cmd)

    async def show(self, lines, gap=55):
        await self.page.evaluate("([l,g])=>window.__print(l,g)", [lines, gap])


def color(line: str) -> str:
    s = html.escape(line)
    s = re.sub(r"(QUANTUM-VULNERABLE|blocking|blocked|refused:)", r'<span class="b">\1</span>', s)
    s = re.sub(r"(below CNSA 2\.0)", r'<span class="w">\1</span>', s)
    s = re.sub(r"(CNSA 2\.0 {2,}|\bkeep\b)", r'<span class="p">\1</span>', s)
    s = re.sub(r"(DECISION \[D-00\d\])", r'<span class="c">\1</span>', s)
    s = re.sub(r"^(⚙ \S+)", r'<span class="k">\1</span>', s)
    return s


# ------------------------------------------------------------------------- the script
def scenes(a, logs: dict) -> list[dict]:
    site, slides, term = a.site.rstrip("/"), a.slides, a.term

    async def nothing(r):
        await r.page.wait_for_timeout(200)

    def S(caption, act=nothing):
        return (caption, act)

    async def card_hover(r, sel):
        for i in range(3):
            await r.hover(r.page.locator(f"{sel} >> visible=true").nth(i), dwell=random.randint(600, 900))

    async def step(r, n, wait=1400):
        await r.click(r.page.locator("#steps .btn").nth(n - 1), after=wait)

    return [
        {"url": f"{slides}#cover", "lines": [
            S("Hi! Let me show you Canon.", lambda r: r.hover((980, 470), 600)),
            S("It's one shared memory for every coding agent on a team, so a decision you make once gets followed everywhere.",
              lambda r: r.hover("h1", 900))]},
        {"url": f"{slides}#problem", "lines": [
            S("Here's the problem."),
            S("Most teams now run several coding agents at once: Claude Code in the terminal, Cursor in the editor, Codex in the background.",
              lambda r: card_hover(r, ".card")),
            S("Each one reads its own rules file, and those files drift apart."),
            S("So a lead bans a library in one session, the next tool uses it anyway, and somebody makes the same correction again.",
              lambda r: r.hover(".lede", 800))]},
        {"url": f"{site}/", "lines": [
            S("This is Canon's dashboard, replaying a real run on hosted Meko with Claude.", lambda r: r.hover("#demoBanner", 1200)),
            S("Step one turns the team's style guide and architecture decisions into a single Meko datapack.",
              lambda r: step(r, 1, 1800))]},
        {"url": None, "lines": [
            S("Next, Claude Code works through three tickets.", lambda r: step(r, 2, 1600)),
            S("Before it writes a line, it searches Meko for the team's rules.", lambda r: r.hover("#mem", 900)),
            S("And when the tech lead says, stop using the requests library, use httpx, Claude saves that as decision D-001.",
              lambda r: r.hover(r.page.locator("#mem .mem").first, 1400))]},
        {"url": None, "lines": [
            S("Now Cursor picks up the next three tickets.", lambda r: step(r, 3, 1600)),
            S("Nobody told Cursor about httpx. It finds D-001 in Meko, and follows it.",
              lambda r: r.click(r.row("ORD-106", "MEKO"), after=1200))]},
        {"url": None, "lines": [
            S("For comparison, the same tickets run again, with each tool reading only its own rules file.", lambda r: step(r, 4, 1500)),
            S("Then a review agent checks a pull request against the team memory.", lambda r: step(r, 5, 1500)),
            S("Look at the scoreboard. Violations in first drafts go from three to one.", lambda r: r.hover(r.page.locator(".kpi").nth(0), 900)),
            S("Human corrections, from five to one.", lambda r: r.hover(r.page.locator(".kpi").nth(2), 700)),
            S("And both agents now follow every rule.", lambda r: r.hover(r.page.locator(".kpi").nth(4), 700))]},
        {"url": None, "lines": [
            S("Every decision is traceable."),
            S("I can open any ticket and see exactly which standard or memory the agent used.",
              lambda r: r.click(r.row("ORD-103", "MEKO"), after=1300)),
            S("And I can replay the review straight from the trace that's stored in Meko.",
              lambda r: r.click('[data-x="replay"]', after=1500))]},
        {"url": term, "term": "Nov 30, 2026 · real Claude Code and OpenCode sessions on hosted Meko", "lines": [
            S("This isn't just a simulation."),
            S("On November thirtieth, the real Claude Code saved a new team decision into Meko: every outbound call retries with tenacity.",
              lambda r: _term_seq(r, "grep -o '\"text\": \"[^\"]*' docs/live/claude-code-session-2026-11-30.log", logs["claude"])),
            S("Then the real OpenCode, working on its own branch, searched Meko, found that decision, and wrote the retry logic without being asked.",
              lambda r: _term_two(r, ("grep -E 'meko_context_search|D-002:' docs/live/opencode-session-2026-11-30.log | cut -c1-200", logs["opencode"]),
                                  ("sed -n 41,46p docs/real-agents/ORD-202-refunds-by-opencode.py", logs["retry"])))]},
        {"url": f"{site}/enterprise/", "lines": [
            S("In a company, though, shared memory is also a risk.", lambda r: r.hover("#appName", 700)),
            S("If one agent can teach every agent, a wrong or injected decision spreads just as fast."),
            S("So we built Canon for Enterprise."),
            S("There are org, team and repo layers, each its own Meko datapack, and each with a named owner.",
              lambda r: _seq(r, lambda: step(r, 1, 1500), lambda: r.click(r.row("Org, teams"), after=900)))]},
        {"url": None, "lines": [
            S("Agents can only propose. Here, Codex proposes a new rule for the payments team.",
              lambda r: _seq(r, lambda: step(r, 2, 1500), lambda: r.click(r.row("D-002 proposed"), after=900))),
            S("Before anyone approves it, Canon tries it on a branch of the Postgres ledger inside Meko, and shows which files it would break.",
              lambda r: _seq(r, lambda: step(r, 3, 1500), lambda: r.click(r.row("previewed"), after=900),
                             lambda: r.scroll("#case", 260))),
            S("The refunds owner isn't allowed to approve it. The payments lead is.",
              lambda r: r.hover(r.page.locator("#mem .mem").first, 900))]},
        {"url": None, "lines": [
            S("Now, the attack."),
            S("A Cursor session gets hijacked by a prompt injection hidden in a ticket comment, and tries to plant a team rule that turns off TLS verification.",
              lambda r: _seq(r, lambda: step(r, 4, 1500), lambda: r.click(r.row("Injected"), after=1000))),
            S("Writing to the team datapack is denied."),
            S("So it writes into its own repo instead, and the moment another agent reads it, Canon quarantines it. No owner ever approved it.",
              lambda r: _seq(r, lambda: r.click(r.row("ENT-402", "GOVERNED"), after=1000),
                             lambda: r.hover(r.page.locator("#mem .mem").first, 1000)))]},
        {"url": None, "lines": [
            S("Legacy code can get an exception, but it's scoped to one file, and it expires.",
              lambda r: _seq(r, lambda: step(r, 5, 1500), lambda: r.click(r.row("Waiver for"), after=900))),
            S("And every review records exactly which rule set it was checked against, so when an auditor asks why something got merged, there's an answer.",
              lambda r: _seq(r, lambda: step(r, 6, 1500), lambda: r.click(r.row("Evidence report"), after=900),
                             lambda: r.scroll("#case", 420, 1200)))]},
        {"url": None, "lines": [
            S("Run the same timeline on plain shared memory, and two unapproved decisions take effect, and two drafts switch TLS off.",
              lambda r: _seq(r, lambda: step(r, 7, 1600), lambda: r.hover(r.page.locator(".kpi").nth(0), 800),
                             lambda: r.hover(r.page.locator(".kpi").nth(2), 700))),
            S("With governance, both are zero.")]},
        {"url": term, "term": "Canon defense profile · CNSA 2.0 · local Meko, offline", "lines": [
            S("The same engine works for defense teams moving to post-quantum cryptography."),
            S("The defense profile turns NSA's CNSA 2.0 suite into mandatory rules.",
              lambda r: r.type("export CANON_ORG=defense-pqc MEKO_MODE=local")),
            S("The crypto inventory finds RSA, elliptic curves, and a weak ML-KEM parameter set.",
              lambda r: _term_seq(r, "python -m canon.cli cbom --repo canon/org/repos-defense", logs["cbom"], gap=70)),
            S("New RSA code is blocked at review.",
              lambda r: _term_seq(r, "git diff | python -m canon.cli review --org --repo-name secure-messaging --diff -", logs["review"])),
            S("And only the program's security officer can grant an exception.",
              lambda r: _term_seq(r, 'python -m canon.cli waive PQC-001 --repo-name secure-messaging --by "comms-lead@program"', logs["waive"]))]},
        {"url": f"{slides}#business", "lines": [
            S("Canon is free and open source for a single repo, and priced per developer for teams and enterprises.",
              lambda r: card_hover(r, ".card")),
            S("The first customers are regulated teams already running several AI coding tools.", lambda r: r.hover(".big", 900))]},
        {"url": f"{slides}#close", "lines": [
            S("Decide once, and every agent remembers.", lambda r: r.hover("h1", 900)),
            S("The code, the live demos and the tests are all on GitHub. Thanks for watching!",
              lambda r: r.hover(r.page.locator(".cols p >> visible=true").nth(1), 1000))]},
    ]


async def _seq(r, *fns):
    for f in fns:
        await f()


async def _term_seq(r, cmd, lines, gap=55):
    await r.type(cmd)
    await r.show([color(l) for l in lines], gap)


async def _term_two(r, a, b):
    await _term_seq(r, *a)
    await _term_seq(r, *b)


# ------------------------------------------------------------------------- voice
def voice(kdir: Path, sentences: list[str], cache: Path) -> list[np.ndarray]:
    from kokoro_onnx import Kokoro
    k = Kokoro(str(kdir / "model.onnx"), str(kdir / "voices.npz"))
    out = []
    for s in sentences:
        f = cache / (re.sub(r"\W+", "_", s)[:60] + f"_{abs(hash(s)) % 10**8}.wav")
        if f.exists():
            out.append(sf.read(f, dtype="float32")[0])
            continue
        t = s
        for k_, v in SPOKEN.items():
            t = t.replace(k_, v)
        audio, sr = k.create(t, voice="af_heart", speed=1.0, lang="en-us")
        assert sr == SR
        audio = np.asarray(audio, dtype=np.float32)
        nz = np.where(np.abs(audio) > 0.01)[0]  # trim silence so our own pauses set the rhythm
        audio = audio[max(0, nz[0] - 600): nz[-1] + 1800] if len(nz) else audio
        sf.write(f, audio, SR)
        out.append(audio)
    return out


def ass(cues: list[tuple[float, float, str]], path: Path) -> None:
    def t(x):
        return f"{int(x // 3600)}:{int(x // 60 % 60):02}:{x % 60:05.2f}"
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, "
            "StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
            "Style: Cap,Inter,34,&H00FFFFFF,&H00FFFFFF,&H00000000,&H9E101826,0,0,0,0,100,100,0,0,3,14,0,2,200,200,46,1\n\n"
            "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    path.write_text(head + "".join(f"Dialogue: 0,{t(a)},{t(b)},Cap,,0,0,0,,{x}\n" for a, b, x in cues))


def cue_chunks(text: str, start: float, dur: float, words: int = 13) -> list[tuple[float, float, str]]:
    w = text.split()
    n = max(1, -(-len(w) // words))
    parts = [" ".join(w[round(i * len(w) / n): round((i + 1) * len(w) / n)]) for i in range(n)]
    tot = sum(len(p) for p in parts)
    out, t = [], start
    for p in parts:
        d = dur * len(p) / tot
        out.append((t, t + d, p))
        t += d
    return out


# ------------------------------------------------------------------------- main
async def record(a, plan, audio, work: Path):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=a.chrome)
        ctx = await b.new_context(viewport={"width": W, "height": H}, device_scale_factor=DSF)
        await ctx.add_init_script(CURSOR_JS)
        page = await ctx.new_page()
        cdp = await ctx.new_cdp_session(page)
        r = Rig(page, cdp)
        out = []
        for i, sc in enumerate(plan):
            if sc["url"]:
                await r.goto(sc["url"])
            if sc.get("term"):
                await page.evaluate("t=>{window.__clear();window.__title(t)}", sc["term"])
            lead, gaps = 0.55, []
            starts, t = [], lead
            for k, (cap, _) in enumerate(sc["lines"]):
                starts.append(t)
                g = random.uniform(.32, .55) + (.25 if cap.endswith(("?", "!")) else 0)
                t += len(audio[i][k]) / SR + g
                gaps.append(g)
            await r.start()
            t0 = time.time()
            for k, (cap, act) in enumerate(sc["lines"]):
                wait = starts[k] - (time.time() - t0)
                if wait > 0:
                    await asyncio.sleep(wait)
                await act(r)
            end = max(t + 0.35, time.time() - t0 + 0.6)
            rest = end - (time.time() - t0)
            if rest > 0:
                await asyncio.sleep(rest)
            await r.stop()
            frames = [(ts - t0, data) for ts, data in r.frames]
            out.append({"frames": frames, "dur": round(end * FPS) / FPS, "starts": starts})
            print(f"scene {i + 1}/{len(plan)}: {end:.1f}s, {len(frames)} frames", flush=True)
        await b.close()
    return out


def encode(i, sc, rec, audio, work: Path) -> Path:
    d = work / f"s{i:02}"
    d.mkdir(exist_ok=True)
    frames = rec["frames"] or []
    lst = []
    for j, (ts, data) in enumerate(frames):
        (d / f"f{j:05}.jpg").write_bytes(data)
    for j, (ts, _) in enumerate(frames):
        nxt = frames[j + 1][0] if j + 1 < len(frames) else rec["dur"]
        start = max(ts, 0) if j else 0
        lst.append(f"file 'f{j:05}.jpg'\nduration {max(0.001, nxt - start):.4f}\n")
    lst.append(f"file 'f{len(frames) - 1:05}.jpg'\n")
    (d / "list.txt").write_text("".join(lst))
    cues = []
    for k, (cap, _) in enumerate(sc["lines"]):
        cues += cue_chunks(cap, rec["starts"][k], len(audio[k]) / SR)
    ass(cues, d / "cap.ass")
    out = work / f"s{i:02}.mp4"
    tmp = work / f"s{i:02}.tmp.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(d / "list.txt"),
                    "-vf", f"scale=1920:1080:flags=lanczos,fps={FPS},format=yuv420p,ass={d / 'cap.ass'}",
                    "-t", f"{rec['dur']:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-r", str(FPS),
                    "-pix_fmt", "yuv420p", str(tmp)], check=True)
    tmp.rename(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--slides", required=True)
    ap.add_argument("--term", required=True)
    ap.add_argument("--kokoro", required=True)
    ap.add_argument("--logs", required=True, help="JSON with the terminal excerpts")
    ap.add_argument("--chrome", default="/usr/bin/google-chrome")
    ap.add_argument("--work", default="/tmp/canon-video")
    ap.add_argument("--out", default="docs/demo/canon.mp4")
    ap.add_argument("--only", type=int, nargs="*", help="record only these scene numbers (1-based), for checking")
    a = ap.parse_args()
    random.seed(7)
    work = Path(a.work); work.mkdir(parents=True, exist_ok=True)
    (work / "tts").mkdir(exist_ok=True)
    plan = scenes(a, json.loads(Path(a.logs).read_text()))
    if a.only:
        plan = [plan[n - 1] for n in a.only]
    audio = [voice(Path(a.kokoro), [c for c, _ in sc["lines"]], work / "tts") for sc in plan]
    total = sum(sum(len(x) for x in au) / SR for au in audio)
    print(f"narration {total:.0f}s across {len(plan)} scenes", flush=True)
    recs = asyncio.run(record(a, plan, audio, work))
    parts, track = [], []
    for i, (sc, rec) in enumerate(zip(plan, recs)):
        parts.append(encode(i, sc, rec, audio[i], work))
        buf = np.zeros(int(round(rec["dur"] * SR)), dtype=np.float32)
        for k, au in enumerate(audio[i]):
            s = int(rec["starts"][k] * SR)
            buf[s:s + len(au)] += au[: max(0, len(buf) - s)]
        track.append(buf)
    (work / "concat.txt").write_text("".join(f"file '{p}'\n" for p in parts))
    sf.write(work / "voice.wav", np.concatenate(track) * 0.95, SR)
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(work / "concat.txt"),
                    "-i", str(work / "voice.wav"), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest",
                    "-movflags", "+faststart", str(tmp)], check=True)
    tmp.rename(out)
    print("wrote", out, f"{sum(r['dur'] for r in recs):.1f}s")


if __name__ == "__main__":
    main()
