#!/usr/bin/env python3
"""Check an exported video. Reads the FILE, not the Edits project.

Looks at: length against the target, 9:16 shape and resolution, black and
frozen frames, audio dropouts, clipping and loudness, audio still sounding
right at a cut (a clipped word ending), the last word of every line being
heard (when whisper.cpp is installed and a plan is given), private things
she listed, and a light real-estate wording scan (fair-housing flags only,
not legal advice). It also writes one contact sheet of frames chosen where
captions and titles are likely, with red lines at the default safe zones
(top 12 percent and bottom 20 percent) and the words spoken at each frame.

Usage:
  check_export.py EXPORT.mp4 [--project DIR] [--plan plan-check.json] [--target SECONDS]
                  [--private "lockbox,alarm panel"] [--out DIR] [--no-transcribe]
Writes OUT/export-check.json and OUT/contact-sheet.jpg
(default OUT: PROJECT/work/check, or next to the export in .check/).
Exit codes: 0 no failures, 1 at least one FAIL, 2 could not run.
"""
from __future__ import annotations

import argparse
import os
import re
import statistics
import sys
import difflib
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reelkit_common as rk  # noqa: E402


class Checks:
    def __init__(self):
        self.items = []

    def add(self, name, status, detail, fix=""):
        self.items.append({"check": name, "status": status, "detail": detail, "fix": fix})


def interval_list(stderr, start_key, end_key):
    out, cur = [], None
    for line in stderr.splitlines():
        m = re.search(start_key + r":\s*(-?[\d.]+)", line)
        if m:
            cur = float(m.group(1))
        m = re.search(end_key + r":\s*(-?[\d.]+)", line)
        if m and cur is not None:
            out.append((cur, float(m.group(1))))
            cur = None
    return out, cur


def rms_series(samples, rate, win=0.02):
    n = max(1, int(rate * win))
    out = []
    for i in range(0, len(samples) - n, n):
        seg = samples[i:i + n]
        out.append((sum(x * x for x in seg) / float(n)) ** 0.5)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export")
    ap.add_argument("--project")
    ap.add_argument("--plan", help="plan-check.json (has the computed timeline); default PROJECT/work/plan-check.json")
    ap.add_argument("--target", type=float, help="target length in seconds")
    ap.add_argument("--private", default="", help="comma-separated things that must not be shown or said")
    ap.add_argument("--out")
    ap.add_argument("--no-transcribe", action="store_true")
    args = ap.parse_args(argv)

    rk.need_ffmpeg()
    exp = Path(args.export).expanduser().resolve()
    if not exp.is_file():
        sys.stderr.write("Export not found: %s\n" % exp)
        return 2
    info = rk.media_info(exp)
    if not info.get("ok") or info.get("kind") != "video":
        sys.stderr.write("%s is not a readable video.\n" % exp.name)
        return 2
    project = Path(args.project).expanduser().resolve() if args.project else (
        exp.parent.parent if exp.parent.name == "exports" else None)
    out = Path(args.out).expanduser() if args.out else (
        (project / "work" / "check") if project else exp.parent / ".check")
    out.mkdir(parents=True, exist_ok=True)

    plan_path = Path(args.plan) if args.plan else (project / "work" / "plan-check.json" if project else None)
    timeline, target = None, args.target
    if plan_path and plan_path.is_file():
        try:
            pc = rk.read_json(plan_path)
            timeline = pc.get("timeline")
            target = target or pc.get("target_seconds")
        except ValueError:
            pass

    ck = Checks()
    dur, w, h = info["duration"], info["width"], info["height"]

    # 1. shape, size, length
    ratio = w / float(h)
    if abs(ratio - 9 / 16.0) > 0.02:
        ck.add("shape", "FAIL", "%dx%d is not 9:16" % (w, h), "export vertical (9:16) for Reels")
    else:
        short = min(w, h)
        if short >= 1080:
            ck.add("shape", "PASS", "%dx%d, 9:16, %.0f fps" % (w, h, info["fps"]))
        elif short >= 720:
            ck.add("shape", "WARN", "%dx%d is below 1080x1920" % (w, h), "export again at 1080x1920 if Edits offers it")
        else:
            ck.add("shape", "FAIL", "%dx%d is too small" % (w, h), "export at 1080x1920")
    if target:
        dev = (dur - target) / float(target)
        st = "PASS" if abs(dev) <= 0.10 else ("WARN" if abs(dev) <= 0.25 else "FAIL")
        ck.add("length", st, "%.1f s vs target %.0f s (%+d%%)" % (dur, target, round(dev * 100)),
               "" if st == "PASS" else "trim lines or shots, or tell her the real length")
    else:
        ck.add("length", "PASS", "%.1f s (no target given)" % dur)
    if info["warnings"]:
        for wmsg in info["warnings"]:
            ck.add("file", "WARN", wmsg)

    # 2. black and frozen frames
    r = rk.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(exp), "-an",
                "-vf", "blackdetect=d=0.15:pix_th=0.1,freezedetect=n=-60dB:d=1.0", "-f", "null", "-"])
    err = rk.text_of(r.stderr)
    blacks = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+)\s+black_end:([\d.]+)", err)]
    bad_black = [(a, b) for a, b in blacks if not (a < 0.05 and b <= 0.6) and not (a > dur - 0.7)]
    if bad_black:
        ck.add("black frames", "FAIL", "black picture at " + ", ".join("%.1f-%.1f s" % x for x in bad_black),
               "fill the gap with a shot or trim it out")
    else:
        ck.add("black frames", "PASS", "none in the middle" + (" (a quick fade at the ends is fine)" if blacks else ""))
    freezes, open_freeze = interval_list(err, "freeze_start", "freeze_end")
    if open_freeze is not None:
        freezes.append((open_freeze, dur))
    freezes = [(a, b) for a, b in freezes if b - a >= 1.0 and not (a > dur - 1.2)]
    if freezes:
        ck.add("frozen frames", "WARN", "picture does not move at " + ", ".join("%.1f-%.1f s" % x for x in freezes),
               "fine for a held title or still; otherwise swap in a moving shot")
    else:
        ck.add("frozen frames", "PASS", "no stuck picture")

    # 3. audio
    samples = None
    if not info.get("has_audio"):
        ck.add("audio", "FAIL", "no audio track in the export", "check that sound was not muted on export")
    else:
        lo = rk.loudness(exp) or {}
        lufs, tp = lo.get("integrated_lufs"), lo.get("true_peak_dbtp")
        if tp is not None and tp >= -0.1:
            ck.add("clipping", "FAIL", "true peak %.1f dBTP: the sound is clipping" % tp, "lower the voice volume a few dB and export again")
        elif tp is not None and tp > -1.0:
            ck.add("clipping", "WARN", "true peak %.1f dBTP is very hot" % tp, "lower the volume about 2 dB")
        else:
            ck.add("clipping", "PASS", "true peak %s dBTP" % tp)
        if lufs is None:
            ck.add("loudness", "FAIL", "no sound found", "check the audio")
        elif lufs < -20 or lufs > -11:
            ck.add("loudness", "WARN", "%.1f LUFS (social videos sit around -14)" % lufs,
                   "raise the voice volume" if lufs < -20 else "lower the volume")
        else:
            ck.add("loudness", "PASS", "%.1f LUFS" % lufs)
        sil = rk.silence_detect(exp, -50, 0.7, dur) or []
        voice_ranges = []
        if timeline:
            voice_ranges = [(s["start"], s["end"]) for s in timeline if s.get("voice")]
        drops = [(a, b) for a, b in sil if any(a < ve - 0.1 and b > vs + 0.1 for vs, ve in voice_ranges)]
        if drops:
            ck.add("audio dropouts", "FAIL", "sound goes silent where a line should be at " + ", ".join("%.1f-%.1f s" % x for x in drops),
                   "check that the voice is not muted or moved in Edits")
        else:
            mid = [(a, b) for a, b in sil if a > 0.3 and b < dur - 0.3 and b - a >= 1.5]
            if mid and not timeline:
                ck.add("audio dropouts", "WARN", "quiet stretch(es) at " + ", ".join("%.1f-%.1f s" % x for x in mid),
                       "fine under music or B-roll; otherwise check the voice")
            else:
                ck.add("audio dropouts", "PASS", "no unexpected silence")
        samples = rk.pcm_samples(exp, 8000)

    # 4. sound at each cut (a word ending clipped)
    if samples is not None and timeline and len(samples) > 8000:
        series = rms_series(samples, 8000)
        loud = sorted(series)[int(len(series) * 0.75)] if series else 0
        bad = []
        for s in timeline:
            if not s.get("voice") or s is timeline[-1]:
                continue
            t = s["end"]
            a, b = int((t - 0.04) * 8000), int(t * 8000)
            if a < 0 or b > len(samples) or b <= a:
                continue
            seg = samples[a:b]
            rms = (sum(x * x for x in seg) / float(len(seg))) ** 0.5
            if loud and rms > 0.5 * loud:
                bad.append((t, int(rms / loud * 100)))
        if bad:
            ck.add("cut tails", "WARN", "sound is still at %s of normal speech level right at the cut at %s" % (
                "/".join("%d%%" % p for _, p in bad), ", ".join("%.1f s" % t for t, _ in bad)),
                "a word ending may be clipped: add about 2 frames of tail to those cuts")
        else:
            ck.add("cut tails", "PASS", "speech has faded out at each cut")
    elif not timeline:
        ck.add("cut tails", "SKIPPED", "no plan timeline, so cuts were not checked (pass --plan or --project)")

    # 5. what is actually said
    words, said = None, ""
    exe, model = rk.find_whisper(), rk.find_whisper_model()
    if args.no_transcribe or not (exe and model) or dur > 240:
        reason = "skipped" if args.no_transcribe else ("export is long" if dur > 240 else "no transcriber installed")
        ck.add("spoken words", "SKIPPED", "not transcribed (%s); text checks use the plan text instead" % reason)
    else:
        try:
            tr = rk.transcribe(exp, None, exp.stem, dur, None, model=model)
            words = tr["words"]
            said = " ".join(x["w"] for x in words)
            ck.add("spoken words", "PASS", "%d words heard" % len(words))
        except rk.TranscribeError as e:
            ck.add("spoken words", "SKIPPED", str(e))
    if words and timeline:
        missing = []
        for s in timeline:
            if not s.get("voice") or not s.get("text"):
                continue
            last = rk.norm_word(s["text"].split()[-1]) if s["text"].split() else ""
            if not last:
                continue
            near = [rk.norm_word(x["w"]) for x in words if s["end"] - 0.5 <= x["e"] <= s["end"] + 0.15]
            if not any(difflib.SequenceMatcher(None, last, n).ratio() >= 0.7 for n in near):
                missing.append("%s ('%s' near %.1f s)" % (s["id"], last, s["end"]))
        if missing:
            ck.add("line endings", "WARN", "last word not heard at the end of: " + "; ".join(missing),
                   "listen at those cuts; add a little tail or re-check the trim")
        else:
            ck.add("line endings", "PASS", "the last word of each line is heard")

    # 6. wording flags and private items
    text_for_scan = said or " ".join(s.get("text", "") for s in (timeline or []))
    fh = rk.scan_fair_housing(text_for_scan)
    if fh:
        ck.add("wording flags", "WARN", "%d phrase(s) may raise fair-housing concerns: %s" % (
            len(fh), "; ".join("'%s' (%s)" % (f["phrase"], f["why"]) for f in fh[:4])),
            "consider the neutral rewrites in the report. Flag only, not legal advice.")
    else:
        ck.add("wording flags", "PASS", "no flagged phrases in the %s" % ("spoken words" if said else "plan text"))
    private = [p.strip() for p in args.private.split(",") if p.strip()]
    spoken_private = [p for p in private if p.lower() in text_for_scan.lower()]
    if spoken_private:
        ck.add("private items (spoken)", "FAIL", "said out loud: " + ", ".join(spoken_private), "cut or re-record that line")
    elif private:
        ck.add("private items (spoken)", "PASS", "none of her private terms are spoken")

    # 7. contact sheet
    times = []
    if timeline:
        times.append(0.3)
        for s in timeline:
            if s.get("voice"):
                times.append(round((s["start"] + s["end"]) / 2.0, 2))
        times.append(max(0.0, dur - 0.4))
    else:
        times = [dur * f for f in (0.02, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.95)]
    cols, rows, _, _ = rk.sheet_layout(w, h)
    cap = cols * rows
    if len(times) > cap:
        step = len(times) / float(cap)
        times = [times[int(i * step)] for i in range(cap)]
    times = [min(max(0.0, t), max(0.0, dur - 0.1)) for t in times]
    sheet = out / "contact-sheet.jpg"
    got = rk.make_timed_sheet(exp, sheet, times, w, h, safe_zone=True, rulers=False)
    cells = []
    for t in got or []:
        near = ""
        if words:
            near = " ".join(x["w"] for x in words if t - 1.2 <= x["s"] <= t + 1.2)
        elif timeline:
            for s in timeline:
                if s["start"] <= t <= s["end"]:
                    near = s.get("text", "")
        cells.append({"t": round(t, 2), "spoken_near": near})
    if not got:
        ck.add("contact sheet", "WARN", "could not make the contact sheet")

    fails = [c for c in ck.items if c["status"] == "FAIL"]
    warns = [c for c in ck.items if c["status"] == "WARN"]
    res = {"tool": "check_export", "export": str(exp), "status": "FIX" if fails else ("REVIEW" if warns else "PASS"),
           "duration_s": dur, "size": "%dx%d" % (w, h), "target_s": target, "checks": ck.items,
           "fair_housing_flags": fh, "private_terms": private,
           "contact_sheet": {"path": str(sheet) if got else None, "cells": cells,
                             "legend": "red lines = default safe zones (top 12%, bottom 20%). Check captions and titles stay between them, "
                                       "do not cover faces or the subject, are spelled like the words spoken, and that none of the private items show."}}
    rk.write_json(out / "export-check.json", res)

    print("Export check: %s  (%.1f s, %dx%d)" % (res["status"], dur, w, h))
    for c in ck.items:
        print("  %-7s %-22s %s%s" % (c["status"], c["check"], c["detail"], ("  -> " + c["fix"]) if c["fix"] else ""))
    if got:
        print("Contact sheet: %s" % sheet)
    print("Details: %s" % (out / "export-check.json"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
