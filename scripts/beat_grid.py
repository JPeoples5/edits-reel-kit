#!/usr/bin/env python3
"""Work out where picture cuts should land to match a music beat.

Give it a tempo (--bpm) or a music file (--music) and it prints cut times in
seconds. With a music file it estimates the tempo and where the first beat
falls (pure Python, so it is rough: always sanity check against what she
hears; a tempo she tells you beats the estimate). Music itself is added by
hand in Edits; this only plans the cut points.

Usage:
  beat_grid.py --bpm 110 --duration 20
  beat_grid.py --music song.mp3 --duration 25 --target-shot 1.2
Options:
  --bpm N            tempo in beats per minute
  --music FILE       estimate the tempo and first beat from this file
  --first-beat S     time of the first beat in seconds (default 0, or estimated)
  --duration S       total length of the video
  --shots K          number of shots wanted (alternative to --duration)
  --target-shot S    preferred shot length, default 1.2 (picks 1, 2, 4 or 8 beats per shot)
  --cut-every N      force N beats per shot
  --out FILE         write JSON here too (default: print summary only)
"""
from __future__ import annotations

import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import reelkit_common as rk  # noqa: E402


def onset_envelope(path, max_seconds=90.0, rate=8000, hop_ms=10):
    s = rk.pcm_samples(path, rate=rate, start=0.0, dur=max_seconds)
    hop = int(rate * hop_ms / 1000)
    if len(s) < hop * 50:
        return None, hop_ms
    env = []
    for i in range(0, len(s) - hop, hop):
        seg = s[i:i + hop]
        env.append(math.log1p(sum(abs(x) for x in seg) / float(hop)))
    onset = [0.0] + [max(0.0, env[i] - env[i - 1]) for i in range(1, len(env))]
    mean = sum(onset) / len(onset)
    return [max(0.0, o - mean) for o in onset], hop_ms


def estimate_tempo(path, lo=70.0, hi=180.0):
    """Return (bpm, first_beat_seconds, confidence) or None."""
    onset, hop_ms = onset_envelope(path)
    if not onset:
        return None
    fps = 1000.0 / hop_ms
    n = len(onset)
    best = (0.0, None, None)
    total = sum(onset) or 1.0
    scores = []
    bpm = lo
    while bpm <= hi:
        period = fps * 60.0 / bpm
        bestphase, bestscore = 0, 0.0
        for ph in range(int(period)):
            sc, k = 0.0, 0
            pos = float(ph)
            while pos < n - 1:
                sc += onset[int(round(pos))]
                pos += period
                k += 1
            sc /= max(k, 1)
            if sc > bestscore:
                bestscore, bestphase = sc, ph
        # mild prior toward 90-150 BPM, where most music for short videos sits
        prior = 1.0 if 90 <= bpm <= 150 else 0.85
        scores.append((bestscore * prior, bpm, bestphase))
        bpm += 0.5
    scores.sort(reverse=True)
    top = scores[0]
    mean = sum(s[0] for s in scores) / len(scores)
    conf = top[0] / mean if mean else 0.0
    if top[0] <= 0:
        return None
    return top[1], top[2] / fps, conf


def pick_beats_per_shot(beat_s, target):
    return min((1, 2, 4, 8), key=lambda n: abs(n * beat_s - target))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--music")
    ap.add_argument("--first-beat", type=float)
    ap.add_argument("--duration", type=float)
    ap.add_argument("--shots", type=int)
    ap.add_argument("--target-shot", type=float, default=1.2)
    ap.add_argument("--cut-every", type=int)
    ap.add_argument("--out")
    args = ap.parse_args(argv)

    if not args.bpm and not args.music:
        sys.stderr.write("Give --bpm or --music.\n")
        return 2
    if not args.duration and not args.shots:
        sys.stderr.write("Give --duration or --shots.\n")
        return 2
    source, conf = "given", None
    first = args.first_beat
    bpm = args.bpm
    if args.music:
        rk.need_ffmpeg()
        if not os.path.isfile(args.music):
            sys.stderr.write("Music file not found: %s\n" % args.music)
            return 2
        est = estimate_tempo(args.music)
        if est is None:
            if not bpm:
                sys.stderr.write("Could not hear a steady beat in that file. Ask for the BPM, or cut by feel.\n")
                return 2
        else:
            if not bpm:
                bpm, est_first, conf = est
                source = "estimated"
                if first is None:
                    first = est_first
            elif first is None:
                first = est[1]
    first = first or 0.0
    beat = 60.0 / bpm
    n = args.cut_every or pick_beats_per_shot(beat, args.target_shot)
    step = n * beat
    if args.duration:
        duration = args.duration
    else:
        duration = first + args.shots * step if first else args.shots * step
    cuts, k = [], 0
    while True:
        t = first + k * step
        if t >= duration - 0.3:
            break
        if t > 0.05:
            cuts.append(round(t, 3))
        k += 1
        if args.shots and len(cuts) >= args.shots - 1:
            break
    edges = [0.0] + cuts + [duration]
    shots = [round(b - a, 3) for a, b in zip(edges, edges[1:])]
    beats = [round(first + i * beat, 3) for i in range(int((duration - first) / beat) + 1)]
    res = {"tool": "beat_grid", "bpm": round(bpm, 2), "bpm_source": source, "beat_seconds": round(beat, 4),
           "first_beat_s": round(first, 3), "beats_per_shot": n, "duration_s": round(duration, 3),
           "cut_times_s": cuts, "shot_lengths_s": shots, "beats_s": beats[:200]}
    if conf is not None:
        res["confidence"] = round(conf, 2)
        res["note"] = "Estimated from the audio. Confirm by ear; a tempo she gives you wins."
    if args.out:
        rk.write_json(args.out, res)
    print("Tempo %.1f BPM (%s), first beat at %.2f s, a cut every %d beat(s) = %.2f s" % (bpm, source, first, n, step))
    print("Cut times (s): %s" % ", ".join("%.2f" % c for c in cuts))
    print("Shot lengths (s): %s" % ", ".join("%.2f" % s for s in shots))
    if conf is not None and conf < 2.0:
        print("Low confidence (%.1f): the beat may be unclear. Ask her for the tempo." % conf)
    return 0


if __name__ == "__main__":
    sys.exit(main())
