#!/usr/bin/env python3
"""Measure the style of a finished video she likes, so Claude can copy the
pacing and describe the caption and title look.

It measures: length, size, shot lengths (hard cuts), cuts per 10 s, the
opening shot, loudness, how much of the audio is voiced, and (if whisper.cpp
is installed) words per second. It also writes labeled contact sheets:
one of the first 4 seconds (where titles live) and several 4-second bursts at
2 frames per second, so consecutive frames show how captions appear. Yellow
ticks on the left edge of each frame mark every 10 percent of the height
(the long tick is 50 percent), which makes caption position readable.

Only the samples/.analysis/ folder is written. The sample is never changed.
Samples are for style only: do not copy wording, music or footage.

Usage:
  analyze_sample.py VIDEO [--out DIR] [--max-sheets 6] [--no-sheets] [--no-transcribe]
Output: DIR/analysis.json and DIR/sheet-*.jpg   (default DIR: <video folder>/.analysis/<name>)
"""
from __future__ import annotations

import argparse
import os
import statistics
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reelkit_common as rk  # noqa: E402


def pacing(cuts, dur):
    edges = [0.0] + [c for c in cuts if 0 < c < dur] + [dur]
    shots = [round(b - a, 2) for a, b in zip(edges, edges[1:]) if b - a > 0.05]
    if not shots:
        return {}
    return {"shot_count": len(shots),
            "median_shot_s": round(statistics.median(shots), 2),
            "mean_shot_s": round(sum(shots) / len(shots), 2),
            "shortest_shot_s": min(shots), "longest_shot_s": max(shots),
            "cuts_per_10s": round(len(shots[1:]) / dur * 10.0, 2) if dur else None,
            "opening_shot_s": shots[0], "shots_s": shots[:60]}


def caption_windows(dur, max_sheets):
    """(start, label) of 4-second bursts: the opening, then bursts spread out."""
    burst = 4.0
    wins = [(0.0, "opening")]
    rest = max_sheets - 1
    if dur <= burst or rest <= 0:
        return wins
    last_start = max(burst, dur - burst)
    n = min(rest, max(1, int((dur - burst) // burst)))
    for i in range(n):
        start = (burst + last_start) / 2.0 if n == 1 else burst + (last_start - burst) * i / (n - 1)
        wins.append((round(start, 2), "burst-%d" % (i + 1)))
    return wins


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--out")
    ap.add_argument("--max-sheets", type=int, default=6)
    ap.add_argument("--no-sheets", action="store_true")
    ap.add_argument("--no-transcribe", action="store_true")
    ap.add_argument("--scene", type=float, default=0.3, help="scene change threshold (default 0.3)")
    args = ap.parse_args(argv)

    rk.need_ffmpeg()
    video = Path(args.video).expanduser().resolve()
    if not video.is_file():
        sys.stderr.write("Sample not found: %s\n" % video)
        return 2
    info = rk.media_info(video)
    if not info.get("ok") or info.get("kind") != "video":
        sys.stderr.write("%s is not a readable video.\n" % video.name)
        return 2
    out = Path(args.out).expanduser() if args.out else video.parent / ".analysis" / video.stem
    out.mkdir(parents=True, exist_ok=True)
    dur = info["duration"]

    res = {"tool": "analyze_sample", "version": 1, "sample": video.name, "duration_s": dur,
           "width": info["width"], "height": info["height"], "orientation": info["orientation"],
           "fps": info["fps"], "hdr": info["hdr"], "warnings": list(info["warnings"]), "confidence": []}
    cuts = rk.scene_cuts(video, args.scene, info.get("start_time", 0.0))
    res["hard_cuts_s"] = cuts
    res["pacing"] = pacing(cuts, dur)
    res["confidence"].append("Shot lengths come from hard-cut detection. Dissolves, fades and "
                             "fast motion inside one shot can be missed or over-counted; treat them as +/- 20%.")

    if info.get("has_audio"):
        sil = rk.silence_detect(video, -38, 0.3, dur) or []
        voiced = rk.invert_segments(sil, dur)
        vr = sum(e - s for s, e in voiced) / dur if dur else 0.0
        res["audio"] = {"loudness": rk.loudness(video), "voiced_ratio": round(vr, 3)}
        res["speech_or_music"] = "unknown (no transcriber)"
        exe, model = rk.find_whisper(), rk.find_whisper_model()
        if not args.no_transcribe and exe and model and dur <= 180:
            try:
                tr = rk.transcribe(video, None, video.stem, dur, sil, model=model)
                wps = len(tr["words"]) / dur if dur else 0
                res["words_per_second"] = round(wps, 2)
                res["speech_or_music"] = "speech" if wps >= 1.0 else ("mostly music or sound" if wps < 0.3 else "some speech")
                res["transcript_preview"] = " ".join(w["w"] for w in tr["words"][:40])
            except rk.TranscribeError as e:
                res["speech_or_music"] = "unknown (%s)" % e
    else:
        res["audio"] = None
        res["speech_or_music"] = "no audio track"

    if not args.no_sheets:
        font = rk.font_path()
        res["labels_burned_in"] = bool(font)
        cols, rows, _, _ = rk.sheet_layout(info["width"], info["height"])
        sheets = []
        for i, (start, label) in enumerate(caption_windows(dur, args.max_sheets)):
            name = "sheet-%02d-%s.jpg" % (i + 1, label)
            cells = rk.make_sheet(video, out / name, start, 2.0, info["width"], info["height"],
                                  rulers=True, label=True, cols=cols, rows=rows, font=font)
            if cells is None:
                res["warnings"].append("could not make %s" % name)
                continue
            sheets.append({"path": str(out / name), "start_s": start, "frame_times_s": [c for c in cells if c <= dur],
                           "note": "2 frames per second; yellow ticks every 10% of height (long tick = 50%)"})
        res["sheets"] = sheets
        res["how_to_read"] = ("Open each sheet. Describe caption case, weight, font feel, fill and outline colors (hex), "
                              "words on screen at once, lines, vertical position as % of height, highlight-word "
                              "behavior and animation across consecutive frames, and the title style in 'opening'.")
    rk.write_json(out / "analysis.json", res)

    p = res["pacing"]
    print("Sample: %s  (%s, %dx%d, %.1f s)" % (video.name, info["orientation"], info["width"], info["height"], dur))
    if p:
        print("  shots: %d, median %.2f s (range %.2f to %.2f), %.1f cuts per 10 s, opening shot %.2f s" % (
            p["shot_count"], p["median_shot_s"], p["shortest_shot_s"], p["longest_shot_s"],
            p["cuts_per_10s"] or 0, p["opening_shot_s"]))
    a = res.get("audio")
    if a and a.get("loudness"):
        print("  loudness: %s LUFS, voiced %d%%, %s" % (a["loudness"]["integrated_lufs"],
                                                      round(a["voiced_ratio"] * 100), res["speech_or_music"]))
    else:
        print("  audio: %s" % res["speech_or_music"])
    print("  sheets: %d in %s" % (len(res.get("sheets", [])), out))
    print("  details: %s" % (out / "analysis.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
