#!/usr/bin/env python3
"""Prepare a Reel Kit project: read every clip once and write small files that
Claude can read instead of watching video.

For each clip in footage/ and broll/ it records: size, length, frame rate,
rotation, HDR and variable-frame-rate flags, loudness, silences, voiced
stretches, scene changes, a contact sheet (a grid of labeled frames), a
transcript with word times (when whisper.cpp is installed), restart and
retake candidates, and (for short clips) the sharpest steady 1.5 s windows.

Source footage is never modified or moved. Everything is written under the
project's work/ folder.

Usage:
  prep_footage.py PROJECT_DIR [--out DIR] [--no-sheets] [--no-transcribe]
                  [--no-motion] [--window SECONDS] [--max-sheets N]
Output: work/prep-brief.md (read this first), work/prep.json (plus work/transcripts/, work/sheets/, work/transcript-all.txt)
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reelkit_common as rk  # noqa: E402


def analyze_clip(path, project, role, cid, args, font, whisper_ok):
    rel = str(path.relative_to(project))
    info = rk.media_info(path)
    clip = {"id": cid, "path": rel, "role": role, "kind": info.get("kind"), "warnings": list(info.get("warnings", []))}
    if not info.get("ok"):
        clip["error"] = "could not be read"
        return clip
    for k in ("duration", "width", "height", "orientation", "fps", "rotation", "vfr", "hdr", "codec",
              "has_audio", "audio_codec", "channels", "sample_rate"):
        if k in info:
            clip[k] = info[k]
    dur = info["duration"]
    if dur < 0.2:
        clip["warnings"].append("very short file")
        return clip

    if info.get("has_audio"):
        sil = rk.silence_detect(path, args.silence_db, args.silence_min, dur)
        clip["silences"] = sil or []
        clip["speech_segments"] = rk.invert_segments(sil or [], dur)
        voiced = sum(e - s for s, e in clip["speech_segments"])
        clip["speech_ratio"] = round(voiced / dur, 3) if dur else 0.0
        clip["loudness"] = rk.loudness(path)
        lu = (clip["loudness"] or {}).get("integrated_lufs")
        if lu is not None and lu < -30 and clip["speech_ratio"] > 0.1:
            clip["warnings"].append("audio is very quiet (%.0f LUFS); loudness will be raised in the edit" % lu)
    else:
        clip["speech_ratio"] = 0.0

    if info["kind"] == "video":
        cuts = rk.scene_cuts(path, args.scene, info.get("start_time", 0.0))
        clip["scene_cuts"] = cuts
        clip["scene_cuts_per_min"] = round(len(cuts) / (dur / 60.0), 1) if dur else 0.0
        if not args.no_sheets:
            clip["sheets"] = make_sheets(path, project, cid, dur, info, args, font)
            if clip["sheets"] is None:
                clip["warnings"].append("contact sheet could not be made")
                clip["sheets"] = []
        if not args.no_motion and dur <= 300:
            series = rk.motion_series(path, dur)
            if series:
                clip["best_windows"] = rk.best_windows(series, dur, args.window, cuts)

    # transcript (talking footage only; b-roll ambient sound is not worth the time)
    if role == "footage" and info.get("has_audio") and clip.get("speech_ratio", 0) >= 0.05:
        if args.no_transcribe:
            clip["transcript"] = None
            clip["transcript_note"] = "skipped (--no-transcribe)"
        elif not whisper_ok[0]:
            clip["transcript"] = None
            clip["transcript_note"] = whisper_ok[1]
        else:
            try:
                tr = rk.transcribe(path, None, cid, dur, clip.get("silences"), model=whisper_ok[2])
                out = Path(args.out) / "transcripts" / (cid + ".json")
                rk.write_json(out, tr)
                clip["transcript"] = str(out.relative_to(project)) if project in out.parents else str(out)
                clip["word_count"] = len(tr["words"])
                clip["restarts"] = tr["restarts"]
                clip["retakes"] = tr["retakes"]
                clip["transcript_preview"] = " ".join(w["w"] for w in tr["words"][:30])
            except rk.TranscribeError as e:
                clip["transcript"] = None
                clip["transcript_note"] = str(e)
    return clip


def make_sheets(path, project, cid, dur, info, args, font):
    cols, rows, _, _ = rk.sheet_layout(info["width"], info["height"])
    per = cols * rows
    n_frames = max(6, min(args.max_sheets * per, int(math.ceil(dur / 2.0))))
    n_frames = min(n_frames, max(6, int(dur * 4)))
    interval = dur / float(n_frames)
    fps = 1.0 / interval
    sheets = []
    out_dir = Path(args.out) / "sheets" / cid
    k = 0
    while k * per < n_frames and k < args.max_sheets:
        start = k * per * interval
        name = "%s-sheet-%02d.jpg" % (cid, k + 1)
        cells = rk.make_sheet(path, out_dir / name, start, fps, info["width"], info["height"],
                              label=True, font=font)
        if cells is None:
            return None
        cells = [c for c in cells if c <= dur]
        sheets.append({"path": str((out_dir / name).relative_to(project)) if project in (out_dir / name).parents else str(out_dir / name),
                       "cells_seconds": cells, "columns": cols, "rows": rows,
                       "labels_burned_in": bool(font)})
        k += 1
    return sheets


def mode_hint(clips):
    foot = [c for c in clips if c["role"] == "footage"]
    brl = [c for c in clips if c["role"] == "broll"]
    audio_only = [c for c in foot if c["kind"] == "audio"]
    vids = [c for c in foot if c["kind"] == "video"]
    spoken = [c for c in vids if c.get("speech_ratio", 0) >= 0.25]
    h = {"mode": "unknown", "why": []}
    if audio_only:
        h["mode"] = "A"
        h["why"].append("footage/ has audio-only file(s): a separate voiceover")
    elif spoken:
        quiet_cuts = [c for c in spoken if c.get("scene_cuts_per_min", 0) < 4]
        if brl and quiet_cuts:
            h["mode"] = "B_or_A"
            h["why"].append("speech over mostly one continuous shot, plus b-roll files: probably talking to camera "
                            "(mode B), or a voiceover recorded on video (mode A). Check a contact sheet for a face.")
        elif quiet_cuts:
            h["mode"] = "talking_no_broll"
            h["why"].append("speech over one continuous shot and no b-roll: talk-to-camera only (use talking-video)")
        else:
            h["mode"] = "C"
            h["why"].append("speech over footage that changes shot often: narration while walking through (mode C)")
    elif vids and brl:
        h["mode"] = "montage_or_A"
        h["why"].append("little or no speech in footage/")
    elif vids or brl:
        h["mode"] = "montage"
        h["why"].append("no speech found: montage")
    h["note"] = "A hint only. Confirm by looking at a contact sheet and asking if unsure."
    return h


def write_readable_transcript(clips, out_path):
    lines = []
    for c in clips:
        if not c.get("transcript"):
            continue
        tpath = Path(c["transcript"])
        if not tpath.is_absolute():
            tpath = Path(out_path).parent.parent / tpath
        try:
            tr = rk.read_json(tpath)
        except (OSError, ValueError):
            continue
        lines.append("## %s (%s)" % (c["id"], c["path"]))
        for s in tr["sentences"]:
            lines.append("[%s-%s] %s" % (rk.fmt_time(s["start"]), rk.fmt_time(s["end"]), s["text"]))
        lines.append("")
    if lines:
        Path(out_path).write_text("\n".join(lines), encoding="utf-8")


def write_brief(result, out_path):
    """A compact text version of prep.json: this is what Claude reads first."""
    L = ["# Footage brief", "", "Mode hint: **%s** (%s)" % (result["mode_hint"]["mode"], "; ".join(result["mode_hint"]["why"])), ""]
    tr = result["transcriber"]
    L.append("Transcriber: %s" % ("%s (%s)" % (tr["tool"], tr["model"]) if tr["used"] else "none, using silence-based segments"))
    L.append("")
    for c in result["clips"]:
        if c.get("error"):
            L.append("- **%s** (%s): could not be read" % (c["id"], c["path"]))
            continue
        bits = ["%s" % c["role"], rk.fmt_time(c.get("duration"))]
        if c.get("width"):
            bits.append("%dx%d %s%s%s" % (c["width"], c["height"], c.get("orientation", ""),
                                         ", HDR" if c.get("hdr") else "", ", variable fps" if c.get("vfr") else ""))
        if c.get("has_audio") and c.get("loudness"):
            bits.append("%s LUFS" % c["loudness"].get("integrated_lufs"))
        if "speech_ratio" in c and c.get("has_audio"):
            bits.append("speech %d%%" % round(c["speech_ratio"] * 100))
        L.append("- **%s** `%s`: %s" % (c["id"], c["path"], ", ".join(bits)))
        if c.get("scene_cuts"):
            L.append("  - picture cuts at: %s" % ", ".join("%.1f" % x for x in c["scene_cuts"][:20]))
        if c.get("speech_segments") and not c.get("transcript"):
            L.append("  - voiced stretches: %s" % ", ".join("%.1f-%.1f" % tuple(x) for x in c["speech_segments"][:20]))
        if c.get("best_windows"):
            L.append("  - best steady windows: %s" % ", ".join("%.2f-%.2f (score %.2f)" % (w["start"], w["end"], w["score"]) for w in c["best_windows"]))
        for r in c.get("restarts") or []:
            L.append("  - possible restart at %.2f s: \"%s\" said again at %.2f s" % (r["first_at"], r["text"], r["repeat_at"]))
        for g in c.get("retakes") or []:
            L.append("  - line read %d times: %s" % (len(g["takes"]), "; ".join("%.1f-%.1f s" % (t["start"], t["end"]) for t in g["takes"])))
        if c.get("sheets"):
            L.append("  - contact sheet(s): %s" % ", ".join(sh["path"] for sh in c["sheets"]))
        if c.get("transcript"):
            L.append("  - transcript: %s (%d words); readable copy in work/transcript-all.txt" % (c["transcript"], c.get("word_count", 0)))
        elif c.get("transcript_note"):
            L.append("  - no transcript: %s" % c["transcript_note"])
        for w in c["warnings"]:
            L.append("  - note: %s" % w)
    if result.get("skipped"):
        L += ["", "Skipped: " + "; ".join(result["skipped"])]
    Path(out_path).write_text("\n".join(L) + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", help="project folder (contains footage/ and broll/)")
    ap.add_argument("--out", help="output folder (default: PROJECT/work)")
    ap.add_argument("--no-sheets", action="store_true", help="skip contact sheets")
    ap.add_argument("--no-transcribe", action="store_true", help="skip transcription")
    ap.add_argument("--no-motion", action="store_true", help="skip motion/sharpness window scoring")
    ap.add_argument("--window", type=float, default=1.5, help="window length for best_windows (seconds)")
    ap.add_argument("--max-sheets", type=int, default=6, help="most contact sheets per clip (default 6)")
    ap.add_argument("--silence-db", type=float, default=-35, help="silence threshold in dB (default -35)")
    ap.add_argument("--silence-min", type=float, default=0.4, help="shortest silence to report, seconds")
    ap.add_argument("--scene", type=float, default=0.3, help="scene change threshold 0-1 (default 0.3)")
    args = ap.parse_args(argv)

    rk.need_ffmpeg()
    project = Path(args.project).expanduser().resolve()
    if not project.is_dir():
        sys.stderr.write("Project folder not found: %s\n" % project)
        return 2
    args.out = str(Path(args.out).expanduser().resolve() if args.out else project / "work")
    Path(args.out).mkdir(parents=True, exist_ok=True)

    foot, sk1 = rk.list_media(project / "footage")
    brl, sk2 = rk.list_media(project / "broll")
    if not foot and not brl:
        sys.stderr.write("No video or audio found in %s/footage or %s/broll. Put the clips there first.\n" % (project, project))
        return 2

    font = rk.font_path()
    whisper_ok = (False, "", None)
    exe, model = rk.find_whisper(), rk.find_whisper_model()
    if exe and model:
        whisper_ok = (True, "", model)
    elif not exe:
        whisper_ok = (False, "no transcription tool installed; using silence-based segments only (run /reel-kit:setup to add whisper.cpp)", None)
    else:
        whisper_ok = (False, "no whisper model file; using silence-based segments only (run /reel-kit:setup)", None)

    taken, clips = set(), []
    for role, files in (("footage", foot), ("broll", brl)):
        for p in files:
            cid = rk.clip_id_for(str(p.relative_to(project)), taken)
            sys.stderr.write("reading %s ...\n" % p.name)
            clips.append(analyze_clip(p, project, role, cid, args, font, whisper_ok))

    hint = mode_hint(clips)
    result = {"tool": "prep_footage", "version": 1, "created": datetime.now().isoformat(timespec="seconds"),
              "project": str(project), "work_dir": args.out,
              "transcriber": {"tool": Path(exe).name if exe else None, "model": Path(model).name if model else None,
                              "used": bool(whisper_ok[0] and not args.no_transcribe)},
              "contact_sheet_labels": bool(font), "mode_hint": hint, "clips": clips,
              "skipped": sk1 + sk2}
    out_json = Path(args.out) / "prep.json"
    rk.write_json(out_json, result)
    write_readable_transcript(clips, Path(args.out) / "transcript-all.txt")
    write_brief(result, Path(args.out) / "prep-brief.md")

    # short human summary
    print("Prepared %d clip(s). Read first: %s (details: %s)" % (len(clips), Path(args.out) / "prep-brief.md", out_json))
    if not whisper_ok[0] and not args.no_transcribe:
        print("Note: %s" % whisper_ok[1])
    for c in clips:
        if c.get("error"):
            print("  %-22s %s  ERROR %s" % (c["id"], c["role"], c["error"]))
            continue
        bits = ["%s" % rk.fmt_time(c.get("duration"))]
        if c.get("width"):
            bits.append("%dx%d %s" % (c["width"], c["height"], c.get("orientation", "")))
        if "speech_ratio" in c and c.get("has_audio"):
            bits.append("speech %d%%" % round(c["speech_ratio"] * 100))
        if "scene_cuts" in c:
            bits.append("%d cuts" % len(c["scene_cuts"]))
        if c.get("word_count"):
            bits.append("%d words" % c["word_count"])
        if c.get("restarts"):
            bits.append("%d possible restarts" % len(c["restarts"]))
        if c.get("retakes"):
            bits.append("%d repeated lines" % len(c["retakes"]))
        print("  %-22s %-7s %s" % (c["id"], c["role"], ", ".join(bits)))
        for w in c["warnings"]:
            print("      note: %s" % w)
    print("Mode hint: %s (%s)" % (hint["mode"], "; ".join(hint["why"]) or "no clues"))
    if result["skipped"]:
        print("Skipped: %s" % "; ".join(result["skipped"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
