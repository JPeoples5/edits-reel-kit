#!/usr/bin/env python3
"""Shared helpers for the Reel Kit scripts.

Standard library only. Needs ffmpeg and ffprobe on the machine. Transcription
needs a whisper.cpp command line tool (whisper-cli) plus a model file; when it
is missing every function degrades to a clear message instead of crashing.

Nothing in here modifies or moves source footage.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

VIDEO_EXTS = {".mov", ".mp4", ".m4v", ".mts", ".m2ts", ".mxf", ".avi", ".mkv",
              ".webm", ".hevc", ".3gp"}
AUDIO_EXTS = {".wav", ".m4a", ".mp3", ".aac", ".aiff", ".aif", ".flac", ".caf",
              ".ogg", ".opus"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".heic", ".webp", ".tif", ".tiff", ".gif"}


# ----------------------------------------------------------------- basics

def reels_home() -> Path:
    """The working folder. Defaults to ~/Movies/Reels (Edits can only open
    files inside ~/Movies). REELKIT_HOME overrides it, which the tests use."""
    env = os.environ.get("REELKIT_HOME")
    return Path(env).expanduser() if env else Path.home() / "Movies" / "Reels"


def tool_dirs() -> list:
    home = reels_home()
    return [str(home / ".tools" / "bin"), str(home / ".tools"),
            "/opt/homebrew/bin", "/usr/local/bin"]


def which(name: str):
    """Find a command on PATH or in the usual Homebrew / kit folders."""
    path = os.pathsep.join([os.environ.get("PATH", "")] + tool_dirs())
    return shutil.which(name, path=path)


def need_ffmpeg() -> None:
    missing = [t for t in ("ffmpeg", "ffprobe") if not which(t)]
    if missing:
        sys.stderr.write(
            "Missing tool(s): %s. Run /reel-kit:setup (or scripts/install_tools.sh) "
            "to install ffmpeg.\n" % ", ".join(missing))
        sys.exit(3)


def run(cmd, timeout=None, input_bytes=None):
    """Run a command (list form, so spaces in paths are safe)."""
    cmd = [str(c) for c in cmd]
    if cmd and cmd[0] in ("ffmpeg", "ffprobe"):
        cmd[0] = which(cmd[0]) or cmd[0]
    try:
        return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=timeout, input=input_bytes)
    except FileNotFoundError:
        class _R:
            returncode = 127
            stdout = b""
            stderr = ("command not found: %s" % cmd[0]).encode()
        return _R()
    except subprocess.TimeoutExpired:
        class _T:
            returncode = 124
            stdout = b""
            stderr = b"timed out"
        return _T()


def text_of(b) -> str:
    return b.decode("utf-8", "replace") if isinstance(b, (bytes, bytearray)) else str(b)


def write_json(path, data) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def read_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def fmt_time(sec) -> str:
    if sec is None:
        return "?"
    sec = float(sec)
    m = int(sec // 60)
    return "%d:%04.1f" % (m, sec - 60 * m)


def num(x, default=None):
    try:
        v = float(x)
        return v if v == v and v not in (float("inf"), float("-inf")) else default
    except (TypeError, ValueError):
        return default


def clip_id_for(rel_path: str, taken: set) -> str:
    """A short, file-safe id from a relative path. Unique within `taken`."""
    stem = re.sub(r"[^A-Za-z0-9_.-]+", "-", Path(rel_path).stem).strip("-") or "clip"
    cid, n = stem, 2
    while cid in taken:
        cid = "%s-%d" % (stem, n)
        n += 1
    taken.add(cid)
    return cid


# ------------------------------------------------------------ media info

def ffprobe(path):
    r = run(["ffprobe", "-v", "error", "-show_format", "-show_streams",
             "-of", "json", str(path)], timeout=60)
    if r.returncode != 0:
        return None
    try:
        return json.loads(text_of(r.stdout))
    except ValueError:
        return None


def _rate(s):
    if not s or s == "0/0":
        return None
    try:
        if "/" in s:
            a, b = s.split("/")
            return float(a) / float(b) if float(b) else None
        return float(s)
    except ValueError:
        return None


def media_info(path) -> dict:
    """Facts about one file. Handles iPhone rotation, HDR and variable frame
    rate. Never raises; returns {"ok": False, ...} for unreadable files."""
    p = Path(path)
    ext = p.suffix.lower()
    info = {"ok": False, "kind": "unknown", "warnings": []}
    if ext in IMAGE_EXTS:
        info.update(kind="image")
        return info
    data = ffprobe(p)
    if not data:
        info["warnings"].append("ffprobe could not read this file")
        return info
    streams = data.get("streams", [])
    fmt = data.get("format", {})
    v = next((s for s in streams if s.get("codec_type") == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur = num(fmt.get("duration")) or (num(v.get("duration")) if v else None) \
        or (num(a.get("duration")) if a else None) or 0.0
    info.update(ok=True, duration=round(dur, 3), size_bytes=int(num(fmt.get("size"), 0) or 0),
                has_audio=a is not None, format=fmt.get("format_name", ""))
    if a:
        info.update(audio_codec=a.get("codec_name"), sample_rate=int(num(a.get("sample_rate"), 0) or 0),
                    channels=a.get("channels"))
    if v:
        w, h = int(v.get("width", 0)), int(v.get("height", 0))
        rot = 0
        for sd in v.get("side_data_list", []) or []:
            if "rotation" in sd:
                rot = int(round(num(sd["rotation"], 0)))
        if not rot:
            rot = int(round(num((v.get("tags") or {}).get("rotate"), 0)))
        rot = rot % 360
        if rot in (90, 270):
            dw, dh = h, w
        else:
            dw, dh = w, h
        avg, r = _rate(v.get("avg_frame_rate")), _rate(v.get("r_frame_rate"))
        fps = avg or r or 0.0
        vfr = bool(avg and r and abs(avg - r) / max(r, 1e-9) > 0.03)
        trc = (v.get("color_transfer") or "")
        hdr = trc in ("smpte2084", "arib-std-b67")
        info.update(kind="video", width=dw, height=dh, coded_width=w, coded_height=h,
                    rotation=rot, fps=round(fps, 3), vfr=vfr, hdr=hdr,
                    codec=v.get("codec_name"), pix_fmt=v.get("pix_fmt"),
                    start_time=num(v.get("start_time"), 0.0) or 0.0,
                    orientation="portrait" if dh > dw else ("landscape" if dw > dh else "square"))
        if vfr:
            info["warnings"].append("variable frame rate (typical for iPhone); Edits may need it, cuts are placed in seconds")
        if hdr:
            info["warnings"].append("HDR video; colors may look flat or different in previews")
        if v.get("codec_name") == "hevc":
            info["hevc"] = True
    elif a:
        info["kind"] = "audio"
    return info


def list_media(folder) -> tuple:
    """(media files sorted by name, skipped names). Skips hidden and macOS
    resource-fork files."""
    media, skipped = [], []
    f = Path(folder)
    if not f.is_dir():
        return media, skipped
    for p in sorted(f.rglob("*"), key=lambda x: str(x).lower()):
        if not p.is_file():
            continue
        if any(part.startswith(".") for part in p.relative_to(f).parts):
            continue
        ext = p.suffix.lower()
        if ext in VIDEO_EXTS or ext in AUDIO_EXTS:
            media.append(p)
        elif ext in IMAGE_EXTS:
            skipped.append(str(p.relative_to(f)) + " (photo: not used by the scripts)")
    return media, skipped


# ------------------------------------------------------- audio analysis

def silence_detect(path, noise_db=-35, min_dur=0.4, duration=None):
    """List of [start, end] silent stretches, or None if there is no audio."""
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-map", "0:a:0?",
             "-af", "silencedetect=noise=%sdB:d=%s" % (noise_db, min_dur), "-f", "null", "-"])
    err = text_of(r.stderr)
    if r.returncode != 0 and "silence" not in err:
        return None
    out, start = [], None
    for line in err.splitlines():
        m = re.search(r"silence_start: (-?[\d.]+)", line)
        if m:
            start = max(0.0, float(m.group(1)))
        m = re.search(r"silence_end: (-?[\d.]+)", line)
        if m and start is not None:
            out.append([round(start, 3), round(float(m.group(1)), 3)])
            start = None
    if start is not None and duration:
        out.append([round(start, 3), round(duration, 3)])
    return out


def invert_segments(silences, duration, min_len=0.15):
    """Voiced stretches = everything that is not silent."""
    segs, pos = [], 0.0
    for s, e in silences or []:
        if s - pos >= min_len:
            segs.append([round(pos, 3), round(s, 3)])
        pos = max(pos, e)
    if duration - pos >= min_len:
        segs.append([round(pos, 3), round(duration, 3)])
    return segs


def loudness(path):
    """Integrated loudness (LUFS), true peak (dBTP), loudness range (LU)."""
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-map", "0:a:0?",
             "-af", "loudnorm=print_format=json", "-f", "null", "-"])
    err = text_of(r.stderr)
    m = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", err, re.S)
    if not m:
        return None
    try:
        d = json.loads(m[-1])
    except ValueError:
        return None
    return {"integrated_lufs": num(d.get("input_i")), "true_peak_dbtp": num(d.get("input_tp")),
            "range_lu": num(d.get("input_lra"))}


def scene_cuts(path, threshold=0.3, start_time=0.0):
    """Times of hard picture changes (seconds from the start of the clip)."""
    vf = "scale=320:-2,select='gt(scene,%s)',showinfo" % threshold
    r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-an", "-vf", vf,
             "-f", "null", "-"])
    cuts = []
    for line in text_of(r.stderr).splitlines():
        if "showinfo" in line:
            m = re.search(r"pts_time:\s*(-?[\d.]+)", line)
            if m:
                t = float(m.group(1)) - (start_time or 0.0)
                if t > 0.05:
                    cuts.append(round(t, 3))
    return cuts


def extract_wav(src, dst, start=None, dur=None) -> bool:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    if start is not None:
        cmd += ["-ss", "%.3f" % start]
    cmd += ["-i", str(src)]
    if dur is not None:
        cmd += ["-t", "%.3f" % dur]
    cmd += ["-vn", "-map", "0:a:0?", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(dst)]
    r = run(cmd)
    return r.returncode == 0 and Path(dst).exists() and Path(dst).stat().st_size > 1000


def pcm_samples(path, rate=8000, start=None, dur=None):
    """Mono signed 16-bit samples as a list of ints (pure Python friendly)."""
    import array
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error"]
    if start is not None:
        cmd += ["-ss", "%.3f" % start]
    cmd += ["-i", str(path)]
    if dur is not None:
        cmd += ["-t", "%.3f" % dur]
    cmd += ["-vn", "-map", "0:a:0?", "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"]
    r = run(cmd)
    a = array.array("h")
    raw = r.stdout[: len(r.stdout) // 2 * 2]
    a.frombytes(raw)
    if sys.byteorder == "big":
        a.byteswap()
    return a


# ---------------------------------------------------------- transcription

class TranscribeError(Exception):
    pass


def find_whisper():
    for name in ("whisper-cli", "whisper-cpp", "whisper.cpp", "main"):
        p = which(name)
        if p and name == "main":
            # A bare "main" is too generic; only trust it inside the kit folder.
            if str(reels_home() / ".tools") not in p:
                continue
        if p:
            return p
    return None


def find_whisper_model():
    env = os.environ.get("REELKIT_WHISPER_MODEL")
    if env and Path(env).is_file():
        return env
    mdir = reels_home() / ".tools" / "models"
    if mdir.is_dir():
        cands = sorted(mdir.glob("ggml-*.bin"), key=lambda p: p.stat().st_size)
        if cands:
            # prefer an English model, else any
            en = [c for c in cands if ".en" in c.name]
            return str((en or cands)[-1])
    return None


def _ts_to_sec(s):
    m = re.match(r"(\d+):(\d+):(\d+)[.,](\d+)", str(s))
    if not m:
        return None
    h, mi, se, ms = m.groups()
    return int(h) * 3600 + int(mi) * 60 + int(se) + float("0." + ms)


def _entry_span(e):
    off = e.get("offsets")
    if isinstance(off, dict) and "from" in off:
        return off["from"] / 1000.0, off["to"] / 1000.0
    ts = e.get("timestamps")
    if isinstance(ts, dict) and "from" in ts:
        return _ts_to_sec(ts["from"]), _ts_to_sec(ts["to"])
    if "start" in e and "end" in e:
        return float(e["start"]), float(e["end"])
    return None, None


_NONSPEECH = re.compile(r"^\s*[\[\(\*<].*[\]\)\*>]\s*$")


def parse_whisper_json(data) -> list:
    """Turn whisper.cpp JSON (-oj or -ojf, one word per entry or whole
    sentences) into [{"w", "s", "e"}] words with times in seconds."""
    entries = data.get("transcription")
    if entries is None:
        entries = data.get("segments", [])
    words = []

    def add(text, s, e, glue_ok):
        text = text.strip()
        if not text or s is None:
            return
        no_lead_space = glue_ok
        if words and no_lead_space and (re.match(r"^[^\w]+$", text) or text.startswith("'") or text.startswith("\u2019")):
            words[-1]["w"] += text
            words[-1]["e"] = round(e, 3)
            return
        words.append({"w": text, "s": round(s, 3), "e": round(e, 3)})

    for ent in entries:
        text = ent.get("text", "")
        if not text.strip() or _NONSPEECH.match(text):
            continue
        s, e = _entry_span(ent)
        if s is None:
            continue
        toks = ent.get("tokens")
        multi = len(text.strip().split()) > 1
        if multi and toks:
            cur = None
            for t in toks:
                tt = t.get("text", "")
                if not tt.strip() or tt.startswith("[_") or _NONSPEECH.match(tt):
                    continue
                ts, te = _entry_span(t)
                if ts is None:
                    continue
                if cur is None or tt.startswith(" "):
                    if cur:
                        words.append(cur)
                    cur = {"w": tt.strip(), "s": round(ts, 3), "e": round(te, 3)}
                else:
                    cur["w"] += tt
                    cur["e"] = round(te, 3)
            if cur:
                words.append(cur)
        elif multi:
            parts = text.split()
            total = sum(len(p) for p in parts) or 1
            pos = s
            for p in parts:
                d = (e - s) * len(p) / total
                words.append({"w": p, "s": round(pos, 3), "e": round(pos + d, 3)})
                pos += d
        else:
            add(text, s, e, not text.startswith(" "))
    return words


def norm_word(w: str) -> str:
    return re.sub(r"[^a-z0-9']+", "", w.lower().replace("\u2019", "'"))


def words_to_sentences(words, gap=0.7) -> list:
    sents, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        end_punct = re.search(r"[.?!]$", w["w"]) is not None
        long_gap = i + 1 < len(words) and words[i + 1]["s"] - w["e"] >= gap
        if end_punct or long_gap or i == len(words) - 1:
            sents.append({"i0": cur[0], "i1": cur[-1],
                          "text": " ".join(words[j]["w"] for j in cur),
                          "start": words[cur[0]]["s"], "end": words[cur[-1]]["e"]})
            cur = []
    return sents


def find_restarts(words, min_gap=0.25, lookahead=14) -> list:
    """Flag places where the speaker said the same words twice with a pause
    between (a hidden restart / 'said it twice'). Warnings, not proof."""
    nw = [norm_word(w["w"]) for w in words]
    out, skip_to = [], -1
    for i in range(len(words)):
        if i < skip_to:
            continue
        hit = None
        # stutter: same word twice in a row
        if i + 1 < len(words) and nw[i] and nw[i] == nw[i + 1] and len(nw[i]) > 1:
            hit = (1, i + 1)
        for n in (3, 2):
            if hit and hit[0] >= 2:
                break
            if i + n > len(words):
                continue
            ng = nw[i:i + n]
            if not all(ng):
                continue
            for j in range(i + n, min(len(words) - n + 1, i + lookahead)):
                if nw[j:j + n] != ng:
                    continue
                gaps = [words[k + 1]["s"] - words[k]["e"] for k in range(i + n - 1, j)]
                if gaps and max(gaps) >= min_gap:
                    hit = (n, j)
                    break
            if hit and hit[0] == n:
                break
        if hit:
            n, j = hit
            out.append({"first_at": words[i]["s"], "repeat_at": words[j]["s"],
                        "text": " ".join(w["w"] for w in words[i:i + max(n, 2)]),
                        "advice": "start the cut on the later, clean read (at %.2f s)" % words[j]["s"]})
            skip_to = j
    return out


def retake_groups(sentences, threshold=0.62, min_words=3) -> list:
    """Group sentences that are near-repeats of each other (the same line read
    more than once). Returns groups with 2+ takes, in time order."""
    cand = [s for s in sentences if len(s["text"].split()) >= min_words][:400]
    norm = [re.sub(r"[^a-z0-9 ]+", "", s["text"].lower()) for s in cand]
    used, groups = set(), []
    for i in range(len(cand)):
        if i in used:
            continue
        grp = [i]
        for j in range(i + 1, len(cand)):
            if j in used:
                continue
            if difflib.SequenceMatcher(None, norm[i], norm[j]).ratio() >= threshold:
                grp.append(j)
        if len(grp) > 1:
            used.update(grp)
            groups.append({"takes": [{"start": cand[k]["start"], "end": cand[k]["end"],
                                      "text": cand[k]["text"]} for k in grp]})
    return groups


def _chunk_bounds(duration, silences, target=150.0, lo=90.0, hi=175.0):
    if duration <= hi + 10:
        return [(0.0, duration)]
    mids = [(s + e) / 2.0 for s, e in (silences or [])]
    bounds, pos = [], 0.0
    while duration - pos > hi + 10:
        c = [m for m in mids if pos + lo <= m <= pos + hi]
        cut = min(c, key=lambda m: abs(m - (pos + target))) if c else pos + target
        bounds.append((pos, cut))
        pos = cut
    bounds.append((pos, duration))
    return bounds


def transcribe(src, work_dir, clip_id, duration, silences=None, language="en", model=None):
    """Run whisper.cpp on the clip's audio. Returns {"words": [...], ...}.
    Raises TranscribeError with a plain-words reason when it cannot."""
    exe = find_whisper()
    if not exe:
        raise TranscribeError("no whisper.cpp tool found (whisper-cli). Run /reel-kit:setup to install it.")
    model = model or find_whisper_model()
    if not model:
        raise TranscribeError("no whisper model file found in %s. Run /reel-kit:setup." %
                              (reels_home() / ".tools" / "models"))
    tmp = Path(tempfile.mkdtemp(prefix="reelkit-"))
    try:
        wav = tmp / "audio.wav"
        if not extract_wav(src, wav):
            raise TranscribeError("could not read the audio of %s" % Path(src).name)
        words = []
        for n, (a, b) in enumerate(_chunk_bounds(duration, silences)):
            part = tmp / ("part%d.wav" % n)
            if not extract_wav(wav, part, start=a, dur=b - a):
                raise TranscribeError("could not cut an audio chunk")
            prefix = tmp / ("out%d" % n)
            r = run([exe, "-m", model, "-f", part, "-ojf", "-ml", "1", "-sow",
                     "-l", language, "-np", "-of", prefix], timeout=1800)
            jf = Path(str(prefix) + ".json")
            if r.returncode != 0 or not jf.exists():
                raise TranscribeError("whisper failed: %s" % " ".join(text_of(r.stderr).split())[-200:])
            for w in parse_whisper_json(read_json(jf)):
                w["s"] = round(w["s"] + a, 3)
                w["e"] = round(w["e"] + a, 3)
                words.append(w)
        sents = words_to_sentences(words)
        return {"clip": clip_id, "source": str(src), "model": Path(model).name,
                "words": words, "sentences": sents,
                "restarts": find_restarts(words), "retakes": retake_groups(sents)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# ----------------------------------------------------------- contact sheets

FONT_CANDIDATES = [
    "/System/Library/Fonts/Helvetica.ttc",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
    "/System/Library/Fonts/SFNS.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]


def has_filter(name: str) -> bool:
    r = run(["ffmpeg", "-hide_banner", "-filters"])
    return re.search(r"\b%s\b" % re.escape(name), text_of(r.stdout)) is not None


def font_path():
    """A usable font file for drawtext, or None (then labels are skipped and
    the timestamps live in the JSON instead)."""
    if not has_filter("drawtext"):
        return None
    for c in FONT_CANDIDATES:
        if Path(c).is_file():
            return c
    r = run(["fc-match", "-f", "%{file}", "sans"])
    p = text_of(r.stdout).strip()
    return p if p and Path(p).is_file() else None


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def sheet_layout(width, height, sheet_w=1500):
    """(cols, rows, cell_w, cell_h) so a sheet is about sheet_w wide and at
    most about 1500 tall."""
    if height > width:
        cols, rows = 5, 2
    else:
        cols, rows = 3, 3
    cw = (sheet_w // cols) // 2 * 2
    ch = int(round(cw * height / float(width) / 2.0)) * 2
    return cols, rows, cw, max(ch, 2)


def make_sheet(video, out_path, start, fps, width, height, rulers=False, safe_zone=False,
               label=True, cols=None, rows=None, sheet_w=1500, font=None):
    """One labeled contact sheet starting at `start` seconds, `fps` frames per
    second. Returns the list of cell times (seconds), or None on failure."""
    c, r_, cw, ch = sheet_layout(width, height, sheet_w)
    cols, rows = cols or c, rows or r_
    if (cols, rows) != (c, r_):
        cw = (sheet_w // cols) // 2 * 2
        ch = int(round(cw * height / float(width) / 2.0)) * 2
    n = cols * rows
    chain = ["fps=%s" % ("%.6f" % fps), "scale=%d:%d:force_original_aspect_ratio=decrease" % (cw, ch),
             "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black" % (cw, ch)]
    if rulers:
        for k in range(1, 10):
            wfrac = 0.14 if k == 5 else 0.07
            chain.append("drawbox=x=0:y=ih*%d/10-1:w=iw*%s:h=2:color=yellow@0.95:t=fill" % (k, wfrac))
    if safe_zone:
        chain.append("drawbox=x=0:y=ih*0.12:w=iw:h=2:color=red@0.8:t=fill")
        chain.append("drawbox=x=0:y=ih*0.80:w=iw:h=2:color=red@0.8:t=fill")
    if label:
        font = font or font_path()
        if font:
            chain.append("drawtext=fontfile='%s':text='%%{pts\\:hms\\:%.3f}':x=4:y=4:fontsize=%d:"
                         "fontcolor=white:box=1:boxcolor=black@0.65" % (_esc(font), start, max(12, cw // 14)))
    chain.append("tile=%dx%d:padding=2:margin=2:color=black" % (cols, rows))
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", "%.3f" % max(0.0, start),
           "-i", str(video), "-t", "%.3f" % (n / float(fps) + 0.2), "-an", "-vf", ",".join(chain),
           "-frames:v", "1", "-q:v", "3", str(out_path)]
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    res = run(cmd, timeout=300)
    if res.returncode != 0 or not Path(out_path).exists():
        return None
    return [round(start + i / float(fps), 2) for i in range(n)]


# ---------------------------------------------------- motion / sharpness

def motion_series(path, duration, width_hint=96, fps=None):
    """Per-sample sharpness and motion from tiny gray frames. Pure Python.
    Returns {"fps", "sharp": [...], "motion": [...]} or None."""
    if not duration or duration <= 0:
        return None
    if fps is None:
        fps = 4 if duration <= 60 else (2 if duration <= 300 else 1)
    side = width_hint
    r = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path), "-an",
             "-vf", "fps=%s,scale=%d:%d,format=gray" % (fps, side, side),
             "-f", "rawvideo", "-pix_fmt", "gray", "-"], timeout=900)
    raw = r.stdout
    fs = side * side
    n = len(raw) // fs
    if n < 2:
        return None
    sharp, motion, prev = [], [], None
    for k in range(n):
        fr = raw[k * fs:(k + 1) * fs]
        # sharpness: mean absolute neighbour difference (horizontal + vertical)
        h = sum(abs(fr[i] - fr[i + 1]) for i in range(0, fs - 1) if (i + 1) % side)
        v = sum(abs(fr[i] - fr[i + side]) for i in range(0, fs - side))
        sharp.append((h + v) / float(2 * fs))
        if prev is None:
            motion.append(0.0)
        else:
            motion.append(sum(abs(a - b) for a, b in zip(fr, prev)) / float(fs))
        prev = fr
    return {"fps": fps, "sharp": [round(x, 3) for x in sharp], "motion": [round(x, 3) for x in motion]}


def _pct_rank(values):
    """Percentile rank 0..1 with ties sharing the same (average) rank."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0.0] * len(values)
    i, n = 0, len(order)
    while i < n:
        j = i
        while j + 1 < n and values[order[j + 1]] == values[order[i]]:
            j += 1
        r = (i + j) / 2.0 / float(max(1, n - 1))
        for k in range(i, j + 1):
            out[order[k]] = r
        i = j + 1
    return out


def best_windows(series, duration, win=1.5, cuts=None, top=3, edge=0.3):
    """Rank windows of `win` seconds by sharpness and a pleasant amount of
    motion. Windows that contain a scene cut are skipped."""
    if not series:
        return []
    fps = series["fps"]
    sharp, motion = series["sharp"], series["motion"]
    n = len(sharp)
    k = max(1, int(round(win * fps)))
    if n < k:
        return [{"start": 0.0, "end": round(duration, 2), "score": 0.0}]
    ws = []
    step = max(1, int(round(0.25 * fps)))
    for i in range(0, n - k + 1, step):
        t0, t1 = i / float(fps), (i + k) / float(fps)
        if duration > win + 2 * edge and (t0 < edge or t1 > duration - edge):
            continue
        if any(t0 + 0.05 < c < t1 - 0.05 for c in (cuts or [])):
            continue
        ws.append((t0, t1, sum(sharp[i:i + k]) / k, sum(motion[i + 1:i + k]) / max(1, k - 1)))
    if not ws:
        return [{"start": 0.0, "end": round(min(win, duration), 2), "score": 0.0}]
    sp = _pct_rank([w[2] for w in ws])
    mp = _pct_rank([w[3] for w in ws])
    scored = []
    for (t0, t1, sh, mo), s, m in zip(ws, sp, mp):
        pref = max(0.0, 1.0 - abs(m - 0.65) * 2.0)
        scored.append((0.6 * s + 0.4 * pref, t0, t1, sh, mo))
    scored.sort(reverse=True)
    picked = []
    for sc, t0, t1, sh, mo in scored:
        if all(t1 <= p["start"] or t0 >= p["end"] for p in picked):
            picked.append({"start": round(t0, 2), "end": round(t1, 2), "score": round(sc, 3),
                           "sharpness": round(sh, 2), "motion": round(mo, 2)})
        if len(picked) >= top:
            break
    return picked


# ------------------------------------------------------ real-estate wording

# Light flags only. These phrases can read as describing who should live
# somewhere or the make-up of a neighborhood, which can raise fair-housing
# concerns. Not legal advice. Each pattern has a neutral rewrite idea.
FAIR_HOUSING_PATTERNS = [
    (r"\b(perfect|ideal|great|best)\s+(for|place for)\s+(a\s+)?(young\s+)?(famil(y|ies)|couples?|singles?|bachelors?|retirees|seniors|newlyweds|professionals)\b",
     "describes who should live here", "Describe the home instead: \"four bedrooms and a fenced yard\"."),
    (r"\b(family|kid|child)[- ]?(friendly|oriented)\b",
     "describes the kind of household", "Say what is there: \"a fenced yard and a quiet cul-de-sac\"."),
    (r"\b(safe|secure|crime[- ]free|low[- ]crime|dangerous|sketchy|rough)\s+(neighbou?rhood|area|street|community|part of town)\b",
     "talks about neighborhood safety", "Point to a verifiable feature: \"a gated entry\" or \"a security system\"."),
    (r"\b(great|good|top|best|excellent)\s+schools?\b",
     "school quality can steer buyers", "Use a neutral fact: \"zoned to Oak Elementary (check the district site)\"."),
    (r"\b(exclusive|desirable|up[- ]and[- ]coming|changing|transitional|prestigious|established)\s+(neighbou?rhood|area|community)\b",
     "describes who lives in the neighborhood", "Describe features: \"tree-lined streets, two blocks from the park\"."),
    (r"\b(christian|church|synagogue|mosque|jewish|muslim|catholic|white|black|asian|hispanic|latino|ethnic)\b[^.]{0,30}\b(neighbou?rhood|community|area|nearby|walking distance)\b",
     "mentions religion, race or ethnicity", "Leave it out, or name a landmark such as a park or a main road."),
    (r"\b(walking distance|steps|minutes)\s+(to|from)\s+(a\s+)?(church|synagogue|mosque|temple)\b",
     "names a place of worship", "Use a neutral landmark: a park, a grocery store, a main road."),
    (r"\b(no|few|without)\s+(kids|children)\b|\badults?[- ]only\b|\bsingles? only\b",
     "limits who can live there", "Remove it. Describe the home."),
    (r"\bmaster\s+(bed(room)?|suite|bath(room)?)\b",
     "industry is moving to \"primary\"", "Say \"primary bedroom\" or \"primary suite\"."),
    (r"\b(mother|father)[- ]in[- ]law\s+(suite|apartment|quarters)\b|\bbachelor pad\b|\bman cave\b|\bhandicap(ped)?\b",
     "wording that implies a type of person", "Say \"guest suite\", \"separate living space\" or \"accessible\"."),
]


def scan_fair_housing(text: str) -> list:
    out = []
    for pat, why, rewrite in FAIR_HOUSING_PATTERNS:
        for m in re.finditer(pat, text, re.I):
            out.append({"phrase": m.group(0), "why": why, "neutral_rewrite": rewrite,
                        "note": "Flag only. Not legal advice."})
    return out


def make_timed_sheet(video, out_path, times, width, height, safe_zone=True, rulers=False,
                     font=None, sheet_w=1500, labels=None):
    """Contact sheet of frames at specific times (seconds). Used for checking
    an export: red lines mark the default safe zones (top 12% and bottom 20%).
    Returns the times that made it onto the sheet, or None on failure."""
    cols, rows, cw, ch = sheet_layout(width, height, sheet_w)
    times = list(times)[: cols * rows]
    font = font or font_path()
    tmp = Path(tempfile.mkdtemp(prefix="reelkit-sheet-"))
    try:
        got = []
        for i, t in enumerate(times):
            chain = ["scale=%d:%d:force_original_aspect_ratio=decrease" % (cw, ch),
                     "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black" % (cw, ch)]
            if rulers:
                for k in range(1, 10):
                    chain.append("drawbox=x=0:y=ih*%d/10-1:w=iw*%s:h=2:color=yellow@0.95:t=fill" % (k, 0.14 if k == 5 else 0.07))
            if safe_zone:
                chain.append("drawbox=x=0:y=ih*0.12:w=iw:h=2:color=red@0.8:t=fill")
                chain.append("drawbox=x=0:y=ih*0.80:w=iw:h=2:color=red@0.8:t=fill")
            if font:
                label = (labels[i] if labels else "%.1fs" % t).replace("'", "")
                chain.append("drawtext=fontfile='%s':text='%s':x=4:y=4:fontsize=%d:fontcolor=white:box=1:boxcolor=black@0.65"
                             % (_esc(font), _esc(label), max(12, cw // 14)))
            r = run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", "%.3f" % max(0.0, t),
                     "-i", str(video), "-frames:v", "1", "-an", "-vf", ",".join(chain),
                     str(tmp / ("f%02d.png" % (len(got) + 1)))], timeout=120)
            if r.returncode == 0 and (tmp / ("f%02d.png" % (len(got) + 1))).exists():
                got.append(t)
        if not got:
            return None
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        r = run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-framerate", "1",
                 "-i", str(tmp / "f%02d.png"), "-vf", "tile=%dx%d:padding=2:margin=2:color=black" % (cols, rows),
                 "-frames:v", "1", "-q:v", "3", str(out_path)], timeout=120)
        return got if r.returncode == 0 and Path(out_path).exists() else None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
