#!/usr/bin/env python3
"""Check a cut plan BEFORE anything is built in Edits.

The plan is work/cut-plan.json (format described in references/editing-playbook.md).
It blocks (exit 1) on mistakes that would ruin the edit and warns about
things worth a second look:

BLOCKS  missing files, times outside a clip, a cut that clips the start or end
        of a spoken word, overlapping uses of the same spoken range, picture
        that does not add up to the voice length, talking video out of sync
        with its own sound, an empty plan.
WARNS   tails shorter than about 2 frames, dead air at a cut, pauses of
        0.5 s or more inside a line, restarts ("said it twice"), very short or
        very long shots, reused B-roll, length far from the target.

On PASS it also writes the computed timeline (start and end of every segment
and shot, in seconds and frames) into work/plan-check.json. Build from that.

Usage: plan_check.py PROJECT_DIR [--plan FILE] [--out FILE] [--fps 30]
Exit codes: 0 pass (maybe with warnings), 1 blocked, 2 could not run.
"""
from __future__ import annotations

import argparse
import os
import sys
import difflib
import re
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reelkit_common as rk  # noqa: E402

TWO_FRAMES = 2 / 30.0


class Report:
    def __init__(self):
        self.blocks, self.warnings = [], []

    def block(self, where, msg, fix=""):
        self.blocks.append({"where": where, "problem": msg, "fix": fix})

    def warn(self, where, msg, fix=""):
        self.warnings.append({"where": where, "problem": msg, "fix": fix})


def load_prep(project, work):
    p = work / "prep.json"
    if p.exists():
        try:
            return rk.read_json(p)
        except ValueError:
            return None
    return None


class Media:
    """Looks up duration, audio facts and transcript words for a project file."""

    def __init__(self, project, prep):
        self.project, self.prep, self.cache, self.tcache = project, prep, {}, {}
        self.by_path = {c["path"]: c for c in (prep or {}).get("clips", [])}

    def path(self, rel):
        return (self.project / rel)

    def info(self, rel):
        if rel in self.cache:
            return self.cache[rel]
        c = self.by_path.get(rel)
        if c and c.get("duration") is not None:
            self.cache[rel] = c
            return c
        p = self.path(rel)
        if not p.is_file():
            self.cache[rel] = None
            return None
        mi = rk.media_info(p)
        self.cache[rel] = mi if mi.get("ok") else None
        return self.cache[rel]

    def words(self, rel):
        if rel in self.tcache:
            return self.tcache[rel]
        c = self.by_path.get(rel)
        words = None
        if c and c.get("transcript"):
            tp = Path(c["transcript"])
            tp = tp if tp.is_absolute() else self.project / tp
            try:
                words = rk.read_json(tp)["words"]
            except (OSError, ValueError, KeyError):
                words = None
        self.tcache[rel] = words
        return words


def num_field(d, k):
    v = d.get(k)
    return float(v) if isinstance(v, (int, float)) else None


def check_voice(rep, where, voice, media, seg_text):
    rel = voice.get("file")
    i, o = num_field(voice, "in"), num_field(voice, "out")
    info = media.info(rel) if rel else None
    if not rel or info is None:
        rep.block(where, "voice file %r is missing or unreadable" % rel, "check the name or put the file in footage/")
        return None
    if i is None or o is None or i < 0 or o <= i:
        rep.block(where, "voice in/out are not valid numbers (in=%r, out=%r)" % (voice.get("in"), voice.get("out")),
                  "give in and out in seconds with out larger than in")
        return None
    dur = info.get("duration", 0)
    if o > dur + 0.05:
        rep.block(where, "voice out %.2f is past the end of %s (%.2f s)" % (o, rel, dur), "pick a time inside the clip")
        return None
    words = media.words(rel)
    if words is None:
        c = media.by_path.get(rel)
        segs = (c or {}).get("speech_segments")
        rep.warn(where, "no transcript for %s, so word-end checks were skipped" % rel,
                 "install the transcriber with /reel-kit:setup, then re-run prep_footage.py")
        for s, e in segs or []:
            for t, name in ((i, "start"), (o, "end")):
                if s + 0.05 < t < e - 0.05:
                    rep.warn(where, "the %s of this cut (%.2f s) lands in the middle of speech" % (name, t),
                             "move it into a pause")
        return {"in": i, "out": o}
    inside = [w for w in words if w["e"] > i + 0.02 and w["s"] < o - 0.02]
    if not inside:
        rep.warn(where, "no words found between %.2f and %.2f s of %s" % (i, o, rel),
                 "check the times; this range may be silence")
        return {"in": i, "out": o}
    for w in words:
        if w["s"] + 0.04 < i < w["e"] - 0.04:
            rep.block(where, "the cut starts inside the word '%s' (%.2f-%.2f, cut at %.2f)" % (w["w"], w["s"], w["e"], i),
                      "move the start to %.2f or earlier (just before the word begins)" % max(0.0, w["s"] - 0.03))
        if w["s"] + 0.05 < o < w["e"] - 0.03:
            rep.block(where, "the cut ends inside the word '%s' (%.2f-%.2f, cut at %.2f): the word would be clipped" % (
                w["w"], w["s"], w["e"], o), "move the end to %.2f (about 2 frames after the word ends)" % (w["e"] + TWO_FRAMES))
    first, last = inside[0], inside[-1]
    lead, tail = first["s"] - i, o - last["e"]
    if 0 <= tail < 0.05 and not any(b["where"] == where and "clipped" in b["problem"] for b in rep.blocks):
        rep.warn(where, "only %d ms after the last word '%s'" % (round(tail * 1000), last["w"]),
                 "end at %.2f so word endings are not clipped (about 2 frames of tail)" % (last["e"] + TWO_FRAMES))
    if tail > 0.5:
        rep.warn(where, "%.2f s of dead air after the last word" % tail, "end at %.2f" % (last["e"] + TWO_FRAMES))
    if lead > 0.25:
        rep.warn(where, "%.2f s of dead air before the first word '%s'" % (lead, first["w"]),
                 "start at %.2f (on the voiced onset)" % max(0.0, first["s"] - 0.03))
    for a, b in zip(inside, inside[1:]):
        if b["s"] - a["e"] >= 0.5:
            rep.warn(where, "a %.2f s pause inside the line, between '%s' and '%s'" % (b["s"] - a["e"], a["w"], b["w"]),
                     "split the line into two segments and cut the pause")
    for r in rk.find_restarts(inside):
        rep.warn(where, "possible restart: '%s' is said again at %.2f s" % (r["text"], r["repeat_at"]), r["advice"])
    if seg_text:
        said = " ".join(w["w"] for w in inside)
        a = re.sub(r"[^a-z0-9 ]+", "", seg_text.lower())
        b = re.sub(r"[^a-z0-9 ]+", "", said.lower())
        if difflib.SequenceMatcher(None, a, b).ratio() < 0.5:
            rep.warn(where, "plan text does not match what is said here (said: '%s')" % said[:80],
                     "fix the times or the text")
    return {"in": i, "out": o}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--plan", help="default: PROJECT/work/cut-plan.json")
    ap.add_argument("--out", help="default: PROJECT/work/plan-check.json")
    ap.add_argument("--fps", type=float, default=None, help="frame rate for the frame numbers (default: plan's fps or 30)")
    args = ap.parse_args(argv)

    rk.need_ffmpeg()
    project = Path(args.project).expanduser().resolve()
    work = project / "work"
    plan_path = Path(args.plan) if args.plan else work / "cut-plan.json"
    out_path = Path(args.out) if args.out else work / "plan-check.json"
    if not plan_path.is_file():
        sys.stderr.write("No plan found at %s\n" % plan_path)
        return 2
    try:
        plan = rk.read_json(plan_path)
    except ValueError as e:
        sys.stderr.write("The plan is not valid JSON: %s\n" % e)
        return 2
    fps = args.fps or plan.get("fps") or 30.0
    rep = Report()
    media = Media(project, load_prep(project, work))
    segs = plan.get("segments") or []
    if not segs:
        rep.block("plan", "the plan has no segments", "write at least one segment")

    t, computed, used_voice, used_broll = 0.0, [], {}, {}
    movies = str(Path.home() / "Movies")
    if os.path.commonpath([str(project), movies]) != movies:
        rep.warn("project", "the project folder is outside ~/Movies; Edits can only open files inside Movies",
                 "move the project under ~/Movies/Reels/projects")
    for n, seg in enumerate(segs, 1):
        sid = seg.get("id") or "s%d" % n
        where = "segment %s" % sid
        voice, shots = seg.get("voice"), seg.get("shots") or []
        if not voice and not shots:
            rep.block(where, "no voice and no shots", "remove it or fill it in")
            continue
        vdur = None
        if voice:
            v = check_voice(rep, where, voice, media, seg.get("text", ""))
            if v:
                vdur = v["out"] - v["in"]
                for (a, b) in used_voice.get(voice["file"], []):
                    if v["in"] < b - 0.05 and v["out"] > a + 0.05:
                        rep.block(where, "the spoken range %.2f-%.2f of %s overlaps another segment (%.2f-%.2f)" % (
                            v["in"], v["out"], voice["file"], a, b), "each line should use its own range once")
                used_voice.setdefault(voice["file"], []).append((v["in"], v["out"]))
        total, tl_shots, off = 0.0, [], 0.0
        for k, sh in enumerate(shots, 1):
            swhere = "%s shot %d" % (where, k)
            rel = sh.get("file")
            info = media.info(rel) if rel else None
            si, so = num_field(sh, "in"), num_field(sh, "out")
            if info is None:
                rep.block(swhere, "file %r is missing or unreadable" % rel, "check the name")
                continue
            if si is None or so is None or si < 0 or so <= si:
                rep.block(swhere, "in/out are not valid (in=%r, out=%r)" % (sh.get("in"), sh.get("out")), "fix the times")
                continue
            if so > info.get("duration", 0) + 0.05:
                rep.block(swhere, "out %.2f is past the end of %s (%.2f s)" % (so, rel, info.get("duration", 0)),
                          "pick a time inside the clip")
                continue
            d = so - si
            role = sh.get("role", "broll")
            if role in ("talk", "walk") and voice and rel == voice.get("file"):
                want = voice["in"] + off
                if abs(si - want) > 0.05:
                    rep.block(swhere, "picture starts at %.2f but its own sound is at %.2f here: lip sync would drift" % (si, want),
                              "use in = %.2f for this shot" % want)
            if role == "broll":
                if d < 0.4:
                    rep.warn(swhere, "very short B-roll shot (%.2f s)" % d, "use at least about 0.5 s")
                if d > 6.0:
                    rep.warn(swhere, "long B-roll shot (%.2f s)" % d, "split it or use a second angle")
                for (a, b, w2) in used_broll.get(rel, []):
                    if si < b - 0.5 and so > a + 0.5:
                        rep.warn(swhere, "reuses %.2f-%.2f of %s already used in %s" % (si, so, rel, w2), "use a different part or clip")
                used_broll.setdefault(rel, []).append((si, so, swhere))
            tl_shots.append({"file": rel, "role": role, "in": round(si, 3), "out": round(so, 3), "note": sh.get("note", ""),
                             "start": None, "end": None, "dur": round(d, 3)})
            off += d
            total += d
        seg_len = vdur if vdur is not None else total
        if vdur is not None and shots and abs(total - vdur) > 0.25:
            rep.block(where, "the shots add up to %.2f s but the voice is %.2f s" % (total, vdur),
                      "lengthen or shorten a shot so they match (within 0.25 s)")
        pos = t
        for sh in tl_shots:
            sh["start"], sh["end"] = round(pos, 3), round(pos + sh["dur"], 3)
            sh["start_frame"], sh["end_frame"] = int(round(sh["start"] * fps)), int(round(sh["end"] * fps))
            pos += sh["dur"]
        entry = {"id": sid, "text": seg.get("text", ""), "start": round(t, 3), "end": round(t + seg_len, 3),
                 "start_frame": int(round(t * fps)), "end_frame": int(round((t + seg_len) * fps)),
                 "voice": ({"file": voice["file"], "in": voice.get("in"), "out": voice.get("out")} if voice else None),
                 "shots": tl_shots}
        computed.append(entry)
        t += seg_len

    title = plan.get("title")
    if title:
        if not str(title.get("text", "")).strip():
            rep.warn("title", "title text is empty", "give it text or remove it")
        ts, te = num_field(title, "start") or 0.0, num_field(title, "end")
        if te is None or te <= ts:
            rep.warn("title", "title end is not after its start", "show it for about 2 to 3 seconds")
        elif te - ts < 0.8:
            rep.warn("title", "title is on screen under 0.8 s: too short to read", "hold it 2 to 3 seconds")
        elif te > t + 0.05:
            rep.warn("title", "title runs past the end of the video", "end it earlier")

    target = plan.get("target_seconds")
    if target and t:
        dev = (t - target) / target
        if abs(dev) > 0.15:
            rep.warn("length", "total %.1f s vs target %s s (%+d%%)" % (t, target, round(dev * 100)),
                     "trim lines or add shots, or confirm the longer length is fine")

    status = "BLOCK" if rep.blocks else "PASS"
    result = {"tool": "plan_check", "status": status, "plan": str(plan_path), "fps": fps,
              "total_seconds": round(t, 3), "target_seconds": target,
              "blocks": rep.blocks, "warnings": rep.warnings}
    if status == "PASS":
        result["timeline"] = computed
    rk.write_json(out_path, result)

    print("Plan check: %s  (%d segments, %.1f s%s)" % (status, len(segs), t, ", target %s s" % target if target else ""))
    for b in rep.blocks:
        print("  BLOCK  %s: %s -> %s" % (b["where"], b["problem"], b["fix"]))
    for w in rep.warnings:
        print("  warn   %s: %s -> %s" % (w["where"], w["problem"], w["fix"]))
    print("Details: %s" % out_path)
    return 1 if rep.blocks else 0


if __name__ == "__main__":
    sys.exit(main())
