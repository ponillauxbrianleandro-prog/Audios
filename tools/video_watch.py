#!/usr/bin/env python3
"""Watch videos (short or long) the way an analyst would: metadata, transcript, sparse scan, dense look, OCR, motion.

Everything works on a local file or an http(s) URL that yt-dlp supports (YouTube, archive.org, Wikimedia Commons, direct links...).
Output goes to cache/video_watch/<name>/ (git-ignored). Contact sheets are PNGs meant to be *read as images* by the analyst.

  python tools/video_watch.py search "albion online cat mount" [-n 8]        # list results (YouTube search listing only)
  python tools/video_watch.py info <url|file>                                # metadata, chapters, duration (no download)
  python tools/video_watch.py transcript <youtube-url|id> [--lang es,en]     # captions with timestamps (youtube-transcript-api)
  python tools/video_watch.py fetch <url> [--height 360] [--section 0:10-0:40] [--cookies cookies.txt]
  python tools/video_watch.py scan <file> [--fps 0.5] [--asr] [--clip "a glitch;a car flying"] [--sheet-every 60]
  python tools/video_watch.py look <file> --t 12:30-12:45 [--fps 4]          # dense frames + contact sheet for one window
  python tools/video_watch.py ocr  <file> --t 12:30-12:45 [--fps 1]          # on-screen text (HUD, subtitles)
  python tools/video_watch.py motion <file> --t 1-4 --points "320,240;400,260"   # Lucas-Kanade tracks + dominant period (gait cycles)
  python tools/video_watch.py thumbs <youtube-url|id>                        # oEmbed metadata + the 4 official thumbnails (works when the watch page is bot-checked)
  python tools/video_watch.py describe <file> --t 0-4 [--n 6] [--ask "..."]  # local vision-language model (SmolVLM2-500M-Video) describes a window
  python tools/video_watch.py watch <file> [--t a-b] [--win 4]               # scan -> describe every window -> watch.json (the "see it" loop for a video)

Rules: no bypassing of access controls. If a site answers with a bot check / login wall, `fetch` stops and says so; the
owner can then supply cookies (--cookies) or another source. Third-party videos are only cached locally, never committed.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "cache" / "video_watch"
VIDEOS = ROOT / "cache" / "video"


def tsec(s: str) -> float:
    """'1:02:03' | '12:30' | '95' | '95.5' -> seconds."""
    parts = [float(p) for p in str(s).split(":")]
    out = 0.0
    for p in parts:
        out = out * 60 + p
    return out


def fmt(t: float) -> str:
    t = int(round(t))
    return f"{t // 3600:d}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60:d}:{t % 60:02d}"


def window(s: str | None):
    if not s:
        return None, None
    a, b = (s.split("-", 1) + [None])[:2]
    return tsec(a), (tsec(b) if b else None)


def work_dir(src: str) -> Path:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(src).stem if Path(src).exists() else src)[-60:]
    d = CACHE / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def probe(path: str) -> dict:
    o = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path], capture_output=True, text=True)
    j = json.loads(o.stdout or "{}")
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), {})
    a = next((s for s in j.get("streams", []) if s.get("codec_type") == "audio"), None)
    return dict(duration=float(j.get("format", {}).get("duration", 0) or 0), width=v.get("width"), height=v.get("height"),
                fps=v.get("r_frame_rate"), has_audio=a is not None, size_mb=round(int(j.get("format", {}).get("size", 0) or 0) / 1e6, 2))


# ---------------------------------------------------------------- contact sheets
def contact_sheet(frames: list[tuple[float, Path]], out: Path, cols: int = 5, thumb_w: int = 320, labels: list[str] | None = None):
    from PIL import Image, ImageDraw
    if not frames:
        return None
    ims = [Image.open(p).convert("RGB") for _, p in frames]
    tw = thumb_w
    th = int(ims[0].height * tw / ims[0].width)
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows * th), (12, 12, 16))
    d = ImageDraw.Draw(sheet)
    for i, ((t, _), im) in enumerate(zip(frames, ims)):
        x, y = (i % cols) * tw, (i // cols) * th
        sheet.paste(im.resize((tw, th)), (x, y))
        lab = fmt(t) + (f"  {labels[i]}" if labels else "")
        d.rectangle([x, y, x + 8 + 7 * len(lab), y + 16], fill=(0, 0, 0))
        d.text((x + 4, y + 2), lab, fill=(255, 255, 255))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return out


def extract_frames(path: str, outdir: Path, t0: float, t1: float | None, fps: float, width: int = 384, prefix: str = "f") -> list[tuple[float, Path]]:
    outdir.mkdir(parents=True, exist_ok=True)
    for old in outdir.glob(f"{prefix}_*.jpg"):
        old.unlink()
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", str(t0)]
    if t1:
        cmd += ["-t", str(max(0.1, t1 - t0))]
    cmd += ["-i", path, "-vf", f"fps={fps},scale={width}:-2", "-q:v", "4", str(outdir / f"{prefix}_%06d.jpg")]
    subprocess.run(cmd, check=True)
    files = sorted(outdir.glob(f"{prefix}_*.jpg"))
    return [(t0 + i / fps, p) for i, p in enumerate(files)]


# ---------------------------------------------------------------- commands
def cmd_search(a):
    from yt_dlp import YoutubeDL
    with YoutubeDL(dict(quiet=True, extract_flat=True, skip_download=True)) as y:
        r = y.extract_info(f"ytsearch{a.n}:{a.query}", download=False)
    for e in r["entries"]:
        print(f"{e.get('id')}  {fmt(e.get('duration') or 0):>8}  {e.get('view_count') or 0:>9} views  {e.get('title')}")


def cmd_info(a):
    if Path(a.src).exists():
        print(json.dumps(probe(a.src), indent=1))
        return
    from yt_dlp import YoutubeDL
    opts = dict(quiet=True, skip_download=True, noplaylist=True)
    if a.cookies:
        opts["cookiefile"] = a.cookies
    with YoutubeDL(opts) as y:
        i = y.extract_info(a.src, download=False)
    keep = {k: i.get(k) for k in ("id", "title", "uploader", "duration", "view_count", "like_count", "upload_date", "description", "chapters", "categories", "tags")}
    keep["description"] = (keep["description"] or "")[:1500]
    print(json.dumps(keep, indent=1, ensure_ascii=False, default=str))


def cmd_transcript(a):
    from youtube_transcript_api import YouTubeTranscriptApi
    vid = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", a.src)
    vid = vid.group(1) if vid else a.src
    t = YouTubeTranscriptApi().fetch(vid, languages=a.lang.split(","))
    out = [dict(t=round(s.start, 2), d=round(s.duration, 2), text=s.text) for s in t.snippets]
    d = work_dir(vid)
    (d / "transcript.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    for s in out[: a.head]:
        print(f"[{fmt(s['t'])}] {s['text']}")
    print(f"... {len(out)} snippets -> {d / 'transcript.json'}")


def cmd_fetch(a):
    from yt_dlp import YoutubeDL
    from yt_dlp.utils import DownloadError
    VIDEOS.mkdir(parents=True, exist_ok=True)
    opts = dict(format=f"bv*[height<={a.height}]+ba/b[height<={a.height}]/worst", outtmpl=str(VIDEOS / "%(id)s.%(ext)s"), noplaylist=True,
                merge_output_format="mp4", quiet=True, no_warnings=True, retries=2)
    if a.cookies:
        opts["cookiefile"] = a.cookies
    if a.section:
        from yt_dlp.utils import download_range_func
        t0, t1 = window(a.section)
        opts["download_ranges"] = download_range_func(None, [(t0, t1 or 1e9)])
        opts["outtmpl"] = str(VIDEOS / ("%(id)s_" + re.sub(r"[^0-9-]", "_", a.section) + ".%(ext)s"))
    t = time.time()
    try:
        with YoutubeDL(opts) as y:
            i = y.extract_info(a.url, download=True)
            f = y.prepare_filename(i)
    except DownloadError as e:
        msg = str(e)
        if re.search(r"not a bot|Sign in|HTTP Error 403|429", msg):
            print("BLOCKED by the site (bot check / login / rate limit). Not bypassing. Options: owner exports cookies (--cookies), or use another source.\n", msg[:300])
            sys.exit(3)
        raise
    p = Path(f)
    if not p.exists():
        p = next(VIDEOS.glob(f"{i['id']}*.mp4"), p)
    print(json.dumps(dict(file=str(p), seconds=round(time.time() - t, 1), **probe(str(p))), indent=1))


def cmd_scan(a):
    """Sparse pass over a (possibly long) video: scene cuts + optional ASR + optional CLIP queries -> interest timeline + sheets."""
    d = work_dir(a.src)
    pr = probe(a.src)
    dur = pr["duration"]
    t0, t1 = window(a.t)
    t0, t1 = t0 or 0.0, t1 or dur
    t = time.time()
    frames = extract_frames(a.src, d / "scan", t0, t1, a.fps, width=384, prefix="s")
    report = dict(src=a.src, probe=pr, window=[t0, t1], sampled=len(frames), fps=a.fps)
    # 1) scene cuts
    try:
        from scenedetect import ContentDetector, detect
        cuts = detect(a.src, ContentDetector(threshold=27.0), start_time=t0, end_time=t1) if (t1 - t0) < 4000 else []
        report["cuts"] = [round(c[0].seconds, 2) for c in cuts]
    except Exception as e:  # noqa: BLE001
        report["cuts_error"] = repr(e)[:200]
    # 2) motion/activity curve (mean abs frame diff on the sparse frames)
    import numpy as np
    from PIL import Image
    small = [np.asarray(Image.open(p).convert("L").resize((96, 54)), np.float32) for _, p in frames]
    act = [0.0] + [float(np.abs(small[i] - small[i - 1]).mean()) for i in range(1, len(small))]
    report["activity"] = [round(x, 2) for x in act]
    # 3) CLIP zero-shot queries
    if a.clip:
        import open_clip
        import torch
        qs = [q.strip() for q in a.clip.split(";") if q.strip()]
        model, _, prep = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
        tok = open_clip.get_tokenizer("ViT-B-32")
        model.eval()
        with torch.no_grad():
            tf = model.encode_text(tok(qs + ["a normal frame of a video game"]))
            tf /= tf.norm(dim=-1, keepdim=True)
            scores = []
            for i in range(0, len(frames), 32):
                x = torch.stack([prep(Image.open(p).convert("RGB")) for _, p in frames[i:i + 32]])
                imf = model.encode_image(x)
                imf /= imf.norm(dim=-1, keepdim=True)
                scores.append((100 * imf @ tf.T).softmax(-1)[:, :-1])
            sc = torch.cat(scores).numpy()
        report["clip_queries"] = qs
        top = []
        for qi, q in enumerate(qs):
            idx = np.argsort(-sc[:, qi])[:5]
            top.append(dict(query=q, best=[dict(t=round(frames[j][0], 1), p=round(float(sc[j, qi]), 3)) for j in idx]))
        report["clip_top"] = top
    # 4) ASR (optional; slow on long media)
    if a.asr and pr["has_audio"]:
        from faster_whisper import WhisperModel
        wav = d / "audio16k.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t0), "-t", str(t1 - t0), "-i", a.src, "-ac", "1", "-ar", "16000", str(wav)], check=True)
        m = WhisperModel("small", device="cpu", compute_type="int8", download_root=str(ROOT / "models" / "hf"))
        import soundfile as sf
        audio, _ = sf.read(str(wav), dtype="float32")          # pass an array: faster-whisper's own decoder breaks with av>=19
        segs, info = m.transcribe(audio, vad_filter=True, language=a.lang)
        report["asr"] = [dict(t=round(t0 + s.start, 1), text=s.text.strip()) for s in segs]
        report["asr_lang"] = info.language
    # 5) contact sheets (every N seconds), activity peaks
    step_s = a.sheet_every or (t1 - t0) / a.max_sheet_frames          # default: max_sheet_frames thumbnails evenly spread over the window
    step = max(1, int(round(step_s * a.fps)))
    sel = frames[::step][: a.max_sheet_frames]
    sheet = contact_sheet(sel, d / "scan_sheet.png", cols=6)
    pk = np.argsort(-np.array(act))[:12]
    peaks = sorted([(frames[j][0], frames[j][1]) for j in pk])
    sheet2 = contact_sheet(peaks, d / "scan_peaks.png", cols=6)
    report["sheet"] = str(sheet) if sheet else None
    report["peaks_sheet"] = str(sheet2) if sheet2 else None
    report["activity_peaks_t"] = [round(x, 1) for x, _ in peaks]
    report["seconds_spent"] = round(time.time() - t, 1)
    (d / "scan.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))
    brief = {k: v for k, v in report.items() if k not in ("activity", "asr", "cuts")}
    brief["n_cuts"] = len(report.get("cuts", []))
    brief["asr_lines"] = len(report.get("asr", []))
    print(json.dumps(brief, indent=1, ensure_ascii=False))
    print("full report:", d / "scan.json")


def cmd_look(a):
    d = work_dir(a.src)
    t0, t1 = window(a.t)
    frames = extract_frames(a.src, d / "look", t0 or 0, t1 or (t0 or 0) + 5, a.fps, width=a.width, prefix="l")
    out = contact_sheet(frames[: a.max], d / f"look_{int(t0 or 0)}.png", cols=a.cols, thumb_w=a.thumb)
    print(f"{len(frames)} frames; sheet: {out}")


def ocr_lines(path):
    """[(text, conf)] for one image; works with the `rapidocr` package (py3.13) and falls back to the legacy `rapidocr_onnxruntime`."""
    global _OCR
    if _OCR is None:
        try:
            from rapidocr import RapidOCR
            _OCR = ("new", RapidOCR())
        except Exception:  # noqa: BLE001
            from rapidocr_onnxruntime import RapidOCR
            _OCR = ("old", RapidOCR())
    kind, eng = _OCR
    if kind == "new":
        r = eng(str(path))
        return list(zip(r.txts or [], [float(c) for c in (r.scores or [])]))
    res, _ = eng(str(path))
    return [(txt, float(conf)) for _, txt, conf in (res or [])]


_OCR = None


def cmd_ocr(a):
    d = work_dir(a.src)
    t0, t1 = window(a.t)
    frames = extract_frames(a.src, d / "ocr", t0 or 0, t1 or (t0 or 0) + 5, a.fps, width=960, prefix="o")
    seen = {}
    for t, p in frames:
        for txt, conf in ocr_lines(p):
            if conf > 0.6:
                seen.setdefault(txt, []).append(round(t, 1))
    for txt, ts in sorted(seen.items(), key=lambda kv: kv[1][0]):
        print(f"{fmt(ts[0])}-{fmt(ts[-1])}  {txt}")


def cmd_motion(a):
    import cv2
    import numpy as np
    t0, t1 = window(a.t)
    cap = cv2.VideoCapture(a.src)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    cap.set(cv2.CAP_PROP_POS_FRAMES, int((t0 or 0) * fps))
    pts = np.array([[float(v) for v in p.split(",")] for p in a.points.split(";")], np.float32).reshape(-1, 1, 2)
    ok, prev = cap.read()
    g0 = cv2.cvtColor(prev, cv2.COLOR_BGR2GRAY)
    tracks = [pts.reshape(-1, 2).copy()]
    n = int(((t1 or (t0 or 0) + 3) - (t0 or 0)) * fps)
    for _ in range(n):
        ok, fr = cap.read()
        if not ok:
            break
        g1 = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY)
        pts, st, _ = cv2.calcOpticalFlowPyrLK(g0, g1, pts, None, winSize=(21, 21), maxLevel=3)
        tracks.append(pts.reshape(-1, 2).copy())
        g0 = g1
    T = np.array(tracks)  # frames x points x 2
    res = dict(fps=fps, frames=len(T), points=T.shape[1], per_point=[])
    for k in range(T.shape[1]):
        for ax, name in ((0, "x"), (1, "y")):
            s = T[:, k, ax] - np.polyval(np.polyfit(np.arange(len(T)), T[:, k, ax], 1), np.arange(len(T)))
            sp = np.abs(np.fft.rfft(s * np.hanning(len(s))))
            f = np.fft.rfftfreq(len(s), 1 / fps)
            j = 1 + int(np.argmax(sp[1:]))
            res["per_point"].append(dict(point=k, axis=name, dominant_hz=round(float(f[j]), 3), period_s=round(1 / float(f[j]), 3) if f[j] > 0 else None, amplitude_px=round(float(np.ptp(s)), 1)))
    out = work_dir(a.src) / "motion.json"
    out.write_text(json.dumps(dict(summary=res, tracks=T.round(2).tolist()), indent=0))
    print(json.dumps(res, indent=1))
    print("tracks ->", out)


# ---------------------------------------------------------------- round 3: see a video without downloading it (thumbnails) and understand frames (local VLM)
def _yt_id(s: str) -> str:
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", s)
    return m.group(1) if m else s


def cmd_thumbs(a):
    """oEmbed (title/author) + the official thumbnails i.ytimg.com/vi/ID/{0,1,2,3}.jpg. These are public and unaffected by the bot check; the 3 numbered ones are frames at ~25/50/75 % of the video."""
    import urllib.request
    vid = _yt_id(a.src)
    d = work_dir(f"thumbs_{vid}")
    meta = {}
    try:
        u = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={vid}&format=json"
        meta = json.loads(urllib.request.urlopen(u, timeout=20).read())
    except Exception as e:  # noqa: BLE001
        meta = {"oembed_error": repr(e)[:160]}
    got = []
    for name in ("hqdefault", "1", "2", "3", "maxresdefault"):
        p = d / f"{name}.jpg"
        try:
            data = urllib.request.urlopen(f"https://i.ytimg.com/vi/{vid}/{name}.jpg", timeout=20).read()
            if len(data) > 2000:
                p.write_bytes(data)
                got.append((0.0, p))
        except Exception:  # noqa: BLE001  (maxresdefault is often 404)
            pass
    sheet = contact_sheet(got, d / "thumbs_sheet.png", cols=5, thumb_w=320) if got else None
    print(json.dumps(dict(id=vid, title=meta.get("title"), author=meta.get("author_name"), thumbs=[str(p) for _, p in got], sheet=str(sheet) if sheet else None, oembed_error=meta.get("oembed_error")), indent=1, ensure_ascii=False))
    if a.describe and got:
        for _, p in got[:3]:
            print(p.name, "->", vlm_describe([p], a.ask))


_VLM = None
VLM_ID = "HuggingFaceTB/SmolVLM2-500M-Video-Instruct"


def vlm_describe(images, ask=None, max_new=120):
    """Describe 1..8 images (frames of one window) with SmolVLM2-500M (CPU). Returns text."""
    global _VLM
    import os
    os.environ.setdefault("HF_HOME", str(ROOT / "models" / "hf"))
    import torch
    from PIL import Image
    from transformers import AutoModelForImageTextToText, AutoProcessor
    if _VLM is None:
        torch.set_num_threads(int(os.environ.get("VLM_THREADS", "2")))
        proc = AutoProcessor.from_pretrained(VLM_ID, do_image_splitting=False, size={"longest_edge": 384})     # 64 visual tokens per frame instead of ~1000 (CPU)
        model = AutoModelForImageTextToText.from_pretrained(VLM_ID, torch_dtype=torch.float32).eval()
        _VLM = (proc, model)
    proc, model = _VLM
    ims = [Image.open(p).convert("RGB") for p in images]
    q = ask or "Describe what happens in these consecutive frames: subjects, motion, camera, colours, on-screen text."
    content = [{"type": "image"} for _ in ims] + [{"type": "text", "text": q}]
    prompt = proc.apply_chat_template([{"role": "user", "content": content}], add_generation_prompt=True)
    inp = proc(text=prompt, images=[ims], return_tensors="pt")
    with torch.no_grad():
        out = model.generate(**inp, max_new_tokens=max_new, do_sample=False)
    txt = proc.batch_decode(out[:, inp["input_ids"].shape[1]:], skip_special_tokens=True)[0]
    return txt.strip()


def cmd_describe(a):
    d = work_dir(a.src)
    t0, t1 = window(a.t)
    t0 = t0 or 0.0
    t1 = t1 or t0 + 4.0
    fps = max(a.n / max(t1 - t0, 0.5), 0.2)
    frames = extract_frames(a.src, d / "describe", t0, t1, fps, width=384, prefix="d")[: a.n]
    t = time.time()
    txt = vlm_describe([p for _, p in frames], a.ask)
    sheet = contact_sheet(frames, d / f"describe_{int(t0)}.png", cols=min(len(frames), 4), thumb_w=240)
    print(json.dumps(dict(window=[t0, t1], frames=len(frames), sheet=str(sheet) if sheet else None, seconds=round(time.time() - t, 1), description=txt), indent=1, ensure_ascii=False))


def cmd_watch(a):
    """The whole loop for one video: cuts + OCR text + a VLM description per window -> cache/video_watch/<name>/watch.json (the analyst reads it, then opens the sheets)."""
    d = work_dir(a.src)
    pr = probe(a.src)
    t0, t1 = window(a.t)
    t0, t1 = t0 or 0.0, t1 or pr["duration"]
    wins = []
    x = t0
    while x < t1 - 0.2:
        wins.append((x, min(x + a.win, t1)))
        x += a.win
    rep = dict(src=a.src, probe=pr, windows=[])
    t = time.time()
    try:
        from scenedetect import ContentDetector, detect
        rep["cuts"] = [round(c[0].seconds, 2) for c in detect(a.src, ContentDetector(threshold=27.0), start_time=t0, end_time=t1)]
    except Exception as e:  # noqa: BLE001
        rep["cuts_error"] = repr(e)[:160]
    for i, (w0, w1) in enumerate(wins[: a.max_windows]):
        fr = extract_frames(a.src, d / f"watch{i}", w0, w1, max(a.n / (w1 - w0), 0.3), width=384, prefix="w")[: a.n]
        if not fr:
            continue
        texts = sorted({tx for _, p in fr[:: max(1, len(fr) // 2)] for tx, c in ocr_lines(p) if c > 0.6}) if a.ocr else []
        rep["windows"].append(dict(t=[round(w0, 1), round(w1, 1)], text_on_screen=texts, description=vlm_describe([p for _, p in fr], a.ask, max_new=90),
                                   sheet=str(contact_sheet(fr, d / f"watch_{i}.png", cols=4, thumb_w=240) or "")))
    rep["seconds_spent"] = round(time.time() - t, 1)
    (d / "watch.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    print("full report:", d / "watch.json")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("search"); s.add_argument("query"); s.add_argument("-n", type=int, default=8); s.set_defaults(f=cmd_search)
    s = sp.add_parser("info"); s.add_argument("src"); s.add_argument("--cookies"); s.set_defaults(f=cmd_info)
    s = sp.add_parser("transcript"); s.add_argument("src"); s.add_argument("--lang", default="es,en"); s.add_argument("--head", type=int, default=15); s.set_defaults(f=cmd_transcript)
    s = sp.add_parser("fetch"); s.add_argument("url"); s.add_argument("--height", type=int, default=360); s.add_argument("--section"); s.add_argument("--cookies"); s.set_defaults(f=cmd_fetch)
    s = sp.add_parser("scan"); s.add_argument("src"); s.add_argument("--t"); s.add_argument("--fps", type=float, default=0.5); s.add_argument("--asr", action="store_true")
    s.add_argument("--lang"); s.add_argument("--clip"); s.add_argument("--sheet-every", type=float, default=None); s.add_argument("--max-sheet-frames", type=int, default=48); s.set_defaults(f=cmd_scan)
    s = sp.add_parser("look"); s.add_argument("src"); s.add_argument("--t", required=True); s.add_argument("--fps", type=float, default=2); s.add_argument("--width", type=int, default=640)
    s.add_argument("--thumb", type=int, default=320); s.add_argument("--cols", type=int, default=4); s.add_argument("--max", type=int, default=24); s.set_defaults(f=cmd_look)
    s = sp.add_parser("ocr"); s.add_argument("src"); s.add_argument("--t", required=True); s.add_argument("--fps", type=float, default=1); s.set_defaults(f=cmd_ocr)
    s = sp.add_parser("thumbs"); s.add_argument("src"); s.add_argument("--describe", action="store_true"); s.add_argument("--ask"); s.set_defaults(f=cmd_thumbs)
    s = sp.add_parser("describe"); s.add_argument("src"); s.add_argument("--t", required=True); s.add_argument("--n", type=int, default=6); s.add_argument("--ask"); s.set_defaults(f=cmd_describe)
    s = sp.add_parser("watch"); s.add_argument("src"); s.add_argument("--t"); s.add_argument("--win", type=float, default=4.0); s.add_argument("--n", type=int, default=5)
    s.add_argument("--max-windows", type=int, default=12); s.add_argument("--ocr", action="store_true"); s.add_argument("--ask"); s.set_defaults(f=cmd_watch)
    s = sp.add_parser("motion"); s.add_argument("src"); s.add_argument("--t", required=True); s.add_argument("--points", required=True); s.set_defaults(f=cmd_motion)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
