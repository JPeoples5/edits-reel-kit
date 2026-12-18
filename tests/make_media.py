#!/usr/bin/env python3
"""Generate small synthetic test media with ffmpeg (no real footage needed).

Usage: make_media.py OUT_DIR
Creates OUT_DIR/project/{footage,broll,work} and OUT_DIR/samples/sample.mp4,
OUT_DIR/click120.wav and OUT_DIR/export.mp4 (a finished-looking export).
"""
import os
import subprocess
import sys
import wave
import struct
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import reelkit_common as rk  # noqa: E402


def ff(*args):
    r = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + [str(a) for a in args],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        sys.stderr.write(r.stderr.decode("utf-8", "replace"))
        raise SystemExit("ffmpeg failed: %s" % " ".join(map(str, args))[:200])


def tone_with_gaps(dur, gaps, freq=300):
    """lavfi audio source: a sine with silent gaps (list of (start, end))."""
    en = "+".join("between(t,%s,%s)" % g for g in gaps) or "0"
    return "sine=f=%d:d=%s,volume=0:enable='%s',volume=0.5" % (freq, dur, en)


def main(out):
    out = Path(out)
    (out / "project" / "footage").mkdir(parents=True, exist_ok=True)
    (out / "project" / "broll").mkdir(parents=True, exist_ok=True)
    (out / "project" / "work").mkdir(parents=True, exist_ok=True)
    (out / "samples").mkdir(parents=True, exist_ok=True)
    foot, brl = out / "project" / "footage", out / "project" / "broll"

    # portrait talking clip, 12 s, voiced 0-3, gap 3-4.2, voiced 4.2-8, gap 8-9, voiced 9-12
    ff("-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=12", "-f", "lavfi",
       "-i", tone_with_gaps(12, [(3, 4.2), (8, 9)]),
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", foot / "talk clip.mp4")
    # audio-only voiceover with a long pause
    ff("-f", "lavfi", "-i", tone_with_gaps(8, [(3.0, 4.0)], 220), "-c:a", "aac", foot / "vo.m4a")
    # landscape clip stored rotated (iPhone style): coded 1920x1080, displayed 1080x1920
    ff("-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=30:d=3", "-c:v", "libx264", "-pix_fmt", "yuv420p",
       out / "land.mp4")
    ff("-display_rotation", "90", "-i", out / "land.mp4", "-c", "copy", brl / "rotated_exterior.mov")
    # b-roll with three hard cuts (different colors), 6 s
    f = ("color=c=black:s=1080x1920:d=2:r=30[a];color=c=white:s=1080x1920:d=2:r=30[b];"
         "color=c=gray:s=1080x1920:d=2:r=30[c];[a][b][c]concat=n=3:v=1:a=0[v]")
    ff("-filter_complex", f, "-map", "[v]", "-c:v", "libx264", "-pix_fmt", "yuv420p", brl / "kitchen_cuts.mp4")
    # sharp 3 s then blurred 3 s (for the window picker)
    f = ("testsrc2=s=1080x1920:r=30:d=6,split[a][b];[a]trim=0:3,setpts=PTS-STARTPTS[s];"
         "[b]trim=3:6,setpts=PTS-STARTPTS,boxblur=40:5[bl];[s][bl]concat=n=2:v=1:a=0[v]")
    ff("-f", "lavfi", "-i", f.split(",split")[0], "-filter_complex",
       "[0:v]split[a][b];[a]trim=0:3,setpts=PTS-STARTPTS[s];[b]trim=3:6,setpts=PTS-STARTPTS,boxblur=40:5[bl];"
       "[s][bl]concat=n=2:v=1:a=0[v]", "-map", "[v]", "-c:v", "libx264", "-pix_fmt", "yuv420p", brl / "sharp_then_blur.mp4")

    # a "sample" finished video: 3 hard cuts with burned-in caption text
    font = rk.font_path()
    fx = ""
    if font:
        fx = (",drawtext=fontfile='%s':text='HELLO FROM THE KITCHEN':x=(w-tw)/2:y=h*0.62:fontsize=64:"
              "fontcolor=white:borderw=4:bordercolor=black" % font)
    f = ("color=c=0x101010:s=1080x1920:d=2.5:r=30[a];color=c=0xe0e0e0:s=1080x1920:d=2.5:r=30[b];"
         "color=c=0x606060:s=1080x1920:d=5:r=30[c];[a][b][c]concat=n=3:v=1:a=0[v0];[v0]null%s[v]" % fx)
    ff("-filter_complex", f, "-f", "lavfi", "-i", tone_with_gaps(10, [(4, 5)]), "-map", "[v]", "-map", "0:a",
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", out / "samples" / "sample.mp4")

    # an "export" for check_export: portrait 1080x1920, 8 s, with a black stretch and a silent stretch
    f = ("testsrc2=s=1080x1920:r=30:d=8,drawbox=enable='between(t,5,5.6)':x=0:y=0:w=iw:h=ih:color=black:t=fill[v]")
    ff("-f", "lavfi", "-i", f.split("[v]")[0], "-f", "lavfi", "-i", tone_with_gaps(8, [(3, 4.5)]),
       "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", out / "export.mp4")

    # 120 BPM click track, 8 s, 8 kHz mono wav (clicks at 0, 0.5, 1.0 ...)
    rate = 8000
    n = rate * 8
    samples = [0] * n
    for beat in range(16):
        i0 = int(beat * 0.5 * rate)
        for k in range(80):
            if i0 + k < n:
                samples[i0 + k] = int(20000 * (1 - k / 80.0) * (1 if k % 4 < 2 else -1))
    with wave.open(str(out / "click120.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", s) for s in samples))
    print("test media written to %s" % out)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
