#!/usr/bin/env python3
"""Tests for the Reel Kit scripts. Run: python3 -m unittest discover -s tests -v
(or tests/run_tests.sh). Needs ffmpeg and ffprobe; whisper-cpp is not needed
because a fake transcriber stands in for it."""
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import reelkit_common as rk  # noqa: E402

HAVE_FFMPEG = bool(rk.which("ffmpeg") and rk.which("ffprobe"))


def run(args, env=None, cwd=None):
    e = dict(os.environ)
    e.update(env or {})
    return subprocess.run([str(a) for a in args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          env=e, cwd=cwd, universal_newlines=True)


def py(script, *args, env=None):
    return run([sys.executable, SCRIPTS / script] + list(args), env=env)


def _open(p):
    with open(p) as f:
        return io.StringIO(f.read())


class Fixtures(unittest.TestCase):
    def test_whisper_word_entries(self):
        d = json.load(_open(HERE / "fixtures" / "whisper_words.json"))
        words = rk.parse_whisper_json(d)
        texts = [w["w"] for w in words]
        self.assertIn("kitchen.", texts)          # "." glued to the word
        self.assertIn("don't", texts)             # "'t" glued to "don"
        self.assertNotIn("[BLANK_AUDIO]", texts)  # non-speech skipped
        self.assertEqual(len(words), 17)
        k = [w for w in words if w["w"] == "kitchen."][0]
        self.assertAlmostEqual(k["s"], 0.95)
        self.assertAlmostEqual(k["e"], 1.6)

    def test_whisper_sentence_tokens(self):
        d = json.load(_open(HERE / "fixtures" / "whisper_sentence_tokens.json"))
        words = rk.parse_whisper_json(d)
        self.assertEqual([w["w"] for w in words], ["Hello", "there", "friend."])
        self.assertAlmostEqual(words[2]["s"], 1.6)
        self.assertAlmostEqual(words[2]["e"], 3.0)

    def test_whisper_plain_segment_spreads_words(self):
        d = json.load(_open(HERE / "fixtures" / "whisper_plain_segment.json"))
        words = rk.parse_whisper_json(d)
        self.assertEqual([w["w"] for w in words], ["Big", "backyard", "here"])
        self.assertAlmostEqual(words[0]["s"], 1.0)
        self.assertAlmostEqual(words[-1]["e"], 3.0)

    def test_sentences_restarts_retakes(self):
        words = rk.parse_whisper_json(json.load(_open(HERE / "fixtures" / "whisper_words.json")))
        sents = rk.words_to_sentences(words)
        self.assertGreaterEqual(len(sents), 4)
        r = rk.find_restarts(words)
        self.assertEqual(len(r), 1)
        self.assertAlmostEqual(r[0]["repeat_at"], 3.7)
        groups = rk.retake_groups([
            {"text": "This kitchen has a big island", "start": 0, "end": 2},
            {"text": "Um this kitchen has a really big island", "start": 3, "end": 5},
            {"text": "Totally different sentence about the yard", "start": 6, "end": 8}])
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(groups[0]["takes"]), 2)

    def test_fair_housing_flags(self):
        hits = rk.scan_fair_housing("This is perfect for young families in a safe neighborhood with a master bedroom.")
        why = " ".join(h["why"] for h in hits)
        self.assertIn("who should live here", why)
        self.assertIn("safety", why)
        self.assertIn("primary", why)
        self.assertEqual(rk.scan_fair_housing("Four bedrooms, a fenced yard and a new roof."), [])

    def test_chunk_bounds(self):
        b = rk._chunk_bounds(400, [[100, 101], [240, 241], [330, 331]])
        self.assertGreaterEqual(len(b), 3)
        self.assertEqual(b[0][0], 0.0)
        self.assertEqual(b[-1][1], 400)
        for (a1, b1), (a2, b2) in zip(b, b[1:]):
            self.assertEqual(b1, a2)
        self.assertEqual(rk._chunk_bounds(100, []), [(0.0, 100)])

    def test_best_windows_prefers_sharp_and_skips_cuts(self):
        fps = 4
        sharp = [1.0] * 12 + [5.0] * 12
        motion = [2.0] * 24
        w = rk.best_windows({"fps": fps, "sharp": sharp, "motion": motion}, 6.0, 1.5, cuts=[], top=1)
        self.assertGreaterEqual(w[0]["start"], 2.9)
        w2 = rk.best_windows({"fps": fps, "sharp": sharp, "motion": motion}, 6.0, 1.5, cuts=[4.5], top=3)
        for x in w2:
            self.assertFalse(x["start"] < 4.5 < x["end"])


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg not installed")
class WithMedia(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="reelkit-test-"))
        r = run([sys.executable, HERE / "make_media.py", cls.tmp])
        assert r.returncode == 0, r.stderr
        cls.project = cls.tmp / "project"
        # a project folder with a space, like a real address folder
        cls.spaced = cls.tmp / "My Project 12"
        shutil.copytree(cls.project, cls.spaced)
        cls.home = cls.tmp / "reels-home"
        (cls.home / ".tools" / "bin").mkdir(parents=True)
        (cls.home / ".tools" / "models").mkdir(parents=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def env_fake_whisper(self):
        exe = self.home / ".tools" / "bin" / "whisper-cli"
        shutil.copy(HERE / "fake_whisper.py", exe)
        exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
        (self.home / ".tools" / "models" / "ggml-fake.en.bin").write_bytes(b"x" * 2048)
        return {"REELKIT_HOME": str(self.home),
                "FAKE_WHISPER_FIXTURE": str(HERE / "fixtures" / "whisper_words.json")}

    # ---- media info
    def test_media_info_rotation_and_audio(self):
        mi = rk.media_info(self.project / "broll" / "rotated_exterior.mov")
        self.assertEqual((mi["width"], mi["height"]), (1080, 1920))
        self.assertEqual(mi["orientation"], "portrait")
        self.assertIn(mi["rotation"], (90, 270))
        self.assertFalse(mi["has_audio"])
        va = rk.media_info(self.project / "footage" / "vo.m4a")
        self.assertEqual(va["kind"], "audio")

    def test_media_info_hdr_hevc_and_variable_frame_rate(self):
        r = run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=540x960:r=30:d=1",
                 "-c:v", "libx265", "-preset", "ultrafast", "-pix_fmt", "yuv420p10le", "-x265-params",
                 "colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc:log-level=none",
                 "-tag:v", "hvc1", self.tmp / "hdr.mov"])
        if r.returncode == 0:
            mi = rk.media_info(self.tmp / "hdr.mov")
            self.assertTrue(mi["hdr"])
            self.assertTrue(mi.get("hevc"))
            self.assertTrue(any("HDR" in w for w in mi["warnings"]))
        r = run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=4",
                 "-vf", "select='lt(mod(n,7),3)'", "-fps_mode", "vfr", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                 self.tmp / "vfr.mp4"])
        self.assertEqual(r.returncode, 0, r.stderr)
        mi = rk.media_info(self.tmp / "vfr.mp4")
        self.assertTrue(mi["vfr"], mi)

    # ---- prep_footage without a transcriber
    def test_prep_no_transcriber(self):
        env = {"REELKIT_HOME": str(self.tmp / "empty-home")}
        r = py("prep_footage.py", self.spaced, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("no transcription tool installed", r.stdout)
        d = json.load(_open(self.spaced / "work" / "prep.json"))
        by = {c["id"]: c for c in d["clips"]}
        self.assertEqual(set(by), {"talk-clip", "vo", "kitchen_cuts", "rotated_exterior", "sharp_then_blur"})
        t = by["talk-clip"]
        self.assertIsNone(t["transcript"])
        self.assertEqual(len(t["speech_segments"]), 3)      # voiced, gap, voiced, gap, voiced
        self.assertTrue(by["vo"]["kind"] == "audio")
        self.assertEqual(len(by["kitchen_cuts"]["scene_cuts"]), 2)
        self.assertAlmostEqual(by["kitchen_cuts"]["scene_cuts"][0], 2.0, delta=0.1)
        self.assertEqual(by["rotated_exterior"]["width"], 1080)
        bw = by["sharp_then_blur"]["best_windows"][0]
        self.assertLess(bw["start"], 3.0)                   # picks the sharp half
        self.assertTrue(by["talk-clip"]["sheets"])
        self.assertTrue((self.spaced / by["talk-clip"]["sheets"][0]["path"]).exists())
        self.assertEqual(d["mode_hint"]["mode"], "A")
        # source footage untouched
        self.assertTrue((self.spaced / "footage" / "talk clip.mp4").exists())
        shutil.rmtree(self.spaced / "work")

    # ---- prep with the fake transcriber, then plan_check, then check_export
    def test_prep_with_transcriber_and_plan_flow(self):
        env = self.env_fake_whisper()
        proj = self.tmp / "flow project"
        shutil.copytree(self.project, proj)
        r = py("prep_footage.py", proj, "--no-motion", env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        d = json.load(_open(proj / "work" / "prep.json"))
        t = [c for c in d["clips"] if c["id"] == "talk-clip"][0]
        self.assertTrue(t["transcript"])
        self.assertGreater(t["word_count"], 10)
        self.assertEqual(len(t["restarts"]), 1)
        self.assertTrue((proj / "work" / "transcript-all.txt").read_text().strip())

        def plan(segments, **kw):
            p = {"schema": "reel-kit/cut-plan/1", "fps": 30, "segments": segments}
            p.update(kw)
            (proj / "work" / "cut-plan.json").write_text(json.dumps(p))
            return py("plan_check.py", proj)

        talk = "footage/talk clip.mp4"
        ext, kit = "broll/rotated_exterior.mov", "broll/kitchen_cuts.mp4"
        good = [
            {"id": "s1", "text": "Welcome to the kitchen.", "voice": {"file": talk, "in": 0.17, "out": 1.67},
             "shots": [{"file": ext, "in": 0.5, "out": 1.0, "role": "broll"}, {"file": kit, "in": 0.0, "out": 1.0, "role": "broll"}]},
            {"id": "s2", "text": "this island is huge", "voice": {"file": talk, "in": 3.67, "out": 5.35},
             "shots": [{"file": talk, "in": 3.67, "out": 5.35, "role": "talk"}]},
        ]
        r = plan(good, target_seconds=3)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        res = json.load(_open(proj / "work" / "plan-check.json"))
        self.assertEqual(res["status"], "PASS")
        self.assertAlmostEqual(res["total_seconds"], 3.18, places=2)
        self.assertEqual(res["timeline"][1]["start_frame"], 45)
        self.assertEqual(res["timeline"][0]["shots"][1]["start"], 0.5)

        # clipped end of a word
        bad = json.loads(json.dumps(good))
        bad[0]["voice"]["out"] = 1.3
        bad[0]["shots"][1]["out"] = 0.63
        r = plan(bad)
        self.assertEqual(r.returncode, 1)
        self.assertIn("kitchen", r.stdout)
        # start inside a word
        bad = json.loads(json.dumps(good))
        bad[0]["voice"]["in"] = 0.4
        bad[0]["shots"][1]["out"] = 0.77
        self.assertEqual(plan(bad).returncode, 1)
        # shots do not add up to voice
        bad = json.loads(json.dumps(good))
        bad[0]["shots"][1]["out"] = 0.2
        r = plan(bad)
        self.assertEqual(r.returncode, 1)
        self.assertIn("add up", r.stdout)
        # same spoken range twice
        bad = json.loads(json.dumps(good)) + [dict(good[0], id="s3")]
        r = plan(bad)
        self.assertEqual(r.returncode, 1)
        self.assertIn("overlaps", r.stdout)
        # missing file and out of range
        bad = json.loads(json.dumps(good))
        bad[0]["shots"][0]["file"] = "broll/nope.mp4"
        self.assertEqual(plan(bad).returncode, 1)
        bad = json.loads(json.dumps(good))
        bad[0]["shots"][0]["out"] = 99
        self.assertEqual(plan(bad).returncode, 1)
        # lip sync drift
        bad = json.loads(json.dumps(good))
        bad[1]["shots"][0]["in"] = 3.0
        bad[1]["shots"][0]["out"] = 4.68
        r = plan(bad)
        self.assertEqual(r.returncode, 1)
        self.assertIn("lip sync", r.stdout)
        # restart + tail warnings are warnings, not blocks
        warn = json.loads(json.dumps(good))
        warn[1]["voice"].update({"in": 2.55})
        warn[1]["shots"][0].update({"in": 2.55})
        r = plan(warn)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("possible restart", r.stdout)
        # no plan file
        (proj / "work" / "cut-plan.json").unlink()
        self.assertEqual(py("plan_check.py", proj).returncode, 2)

        # export check using the good plan's timeline
        plan(good, target_seconds=3)
        r = py("check_export.py", self.tmp / "export.mp4", "--project", proj, "--out", proj / "work" / "check",
               "--plan", proj / "work" / "plan-check.json", env=env)
        res = json.load(_open(proj / "work" / "check" / "export-check.json"))
        checks = {c["check"]: c for c in res["checks"]}
        self.assertEqual(checks["black frames"]["status"], "FAIL")
        self.assertEqual(checks["cut tails"]["status"], "WARN")
        self.assertTrue((proj / "work" / "check" / "contact-sheet.jpg").exists())
        self.assertEqual(r.returncode, 1)
        self.assertEqual(checks["wording flags"]["status"], "WARN")   # "Perfect for families" in the fake transcript
        self.assertEqual(res["status"], "FIX")

    def test_transcribe_chunks_long_audio(self):
        env = self.env_fake_whisper()
        long_wav = self.tmp / "long.m4a"
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
             "sine=f=300:d=400,volume=0:enable='between(t,100,101)+between(t,240,241)+between(t,330,331)'",
             "-c:a", "aac", long_wav])
        log = self.tmp / "whisper.log"
        if log.exists():
            log.unlink()
        env.update({"FAKE_WHISPER_MODE": "chunk", "FAKE_WHISPER_LOG": str(log)})
        old = dict(os.environ)
        os.environ.update(env)
        try:
            sil = rk.silence_detect(long_wav, -35, 0.4, 400)
            tr = rk.transcribe(long_wav, None, "long", 400.0, sil)
        finally:
            os.environ.clear()
            os.environ.update(old)
        calls = log.read_text().strip().splitlines()
        self.assertGreaterEqual(len(calls), 3)
        starts = [w["s"] for w in tr["words"]]
        self.assertEqual(starts, sorted(starts))
        self.assertEqual(len(calls), 3)
        self.assertAlmostEqual(starts[-1], 241.0, delta=1.0)   # the last chunk starts at the silence near 240.5

    def test_analyze_sample(self):
        out = self.tmp / "analysis"
        r = py("analyze_sample.py", self.tmp / "samples" / "sample.mp4", "--out", out, env={"REELKIT_HOME": str(self.tmp / "empty-home")})
        self.assertEqual(r.returncode, 0, r.stderr)
        a = json.load(_open(out / "analysis.json"))
        self.assertEqual(a["pacing"]["shot_count"], 3)
        self.assertAlmostEqual(a["pacing"]["median_shot_s"], 2.5, delta=0.2)
        self.assertAlmostEqual(a["pacing"]["opening_shot_s"], 2.5, delta=0.2)
        self.assertGreaterEqual(len(a["sheets"]), 2)
        for s in a["sheets"]:
            self.assertTrue(Path(s["path"]).exists())
        self.assertIn("unknown", a["speech_or_music"])

    def test_beat_grid_estimates_tempo_and_offset(self):
        r = py("beat_grid.py", "--music", self.tmp / "click120.wav", "--duration", "8")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("120.0 BPM", r.stdout)
        shifted = self.tmp / "click120-late.wav"
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", self.tmp / "click120.wav", "-af", "adelay=230", shifted])
        out = self.tmp / "grid.json"
        r = py("beat_grid.py", "--music", shifted, "--duration", "8", "--cut-every", "2", "--out", out)
        self.assertEqual(r.returncode, 0, r.stderr)
        g = json.load(_open(out))
        self.assertAlmostEqual(g["first_beat_s"] % 0.5, 0.23, delta=0.04)
        self.assertAlmostEqual(g["cut_times_s"][1] - g["cut_times_s"][0], 1.0, places=2)
        r = py("beat_grid.py", "--bpm", "100", "--shots", "5")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(len(json.load(_open(out))["cut_times_s"]) > 0, True)

    def test_check_export_runs_without_plan(self):
        r = py("check_export.py", self.tmp / "export.mp4", "--out", self.tmp / "chk2",
               env={"REELKIT_HOME": str(self.tmp / "empty-home")})
        self.assertIn("Export check", r.stdout)
        self.assertTrue((self.tmp / "chk2" / "export-check.json").exists())


def frontmatter(path):
    text = Path(path).read_text(encoding="utf-8")
    assert text.startswith("---\n"), path
    head = text.split("\n---\n", 1)[0].splitlines()[1:]
    out = {}
    for line in head:
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def strict_frontmatter_check(path):
    """Parse the frontmatter strictly. Uses PyYAML when present; otherwise rejects
    an unquoted ': ' (or ' #') inside a plain scalar, which is what breaks YAML."""
    text = Path(path).read_text(encoding="utf-8")
    head = text.split("\n---\n", 1)[0][4:]
    try:
        import yaml
    except ImportError:
        yaml = None
    if yaml:
        data = yaml.safe_load(head)
        assert isinstance(data, dict), path
        for k, v in data.items():
            assert isinstance(v, (str, int, float, bool, list)), "%s: %s parsed oddly" % (path, k)
        return data
    for line in head.splitlines():
        if line.startswith(" ") or ":" not in line:
            continue
        key, val = line.split(":", 1)
        val = val.strip()
        if val.startswith('"') or val.startswith("'") or val.startswith("["):
            continue
        assert ": " not in val and " #" not in val, "%s: unquoted ': ' in value of %s" % (path, key)
    return {}


class Docs(unittest.TestCase):
    def test_frontmatter_is_strict_yaml(self):
        files = list((ROOT / "skills").glob("*/SKILL.md")) + list((ROOT / "agents").glob("*.md"))
        self.assertEqual(len(files), 10)
        for p in files:
            strict_frontmatter_check(p)
        # the fallback rule itself rejects the known bad shape
        import tempfile as _t
        with _t.TemporaryDirectory() as d:
            bad = Path(d) / "bad.md"
            bad.write_text("---\nname: x\ndescription: Edit a video: fast\n---\nbody\n")
            try:
                import yaml  # noqa: F401
                with self.assertRaises(Exception):
                    strict_frontmatter_check(bad)
            except ImportError:
                with self.assertRaises(AssertionError):
                    strict_frontmatter_check(bad)

    def test_agent_tool_allowed_where_agents_are_used(self):
        for p in (ROOT / "skills").glob("*/SKILL.md"):
            text = p.read_text(encoding="utf-8")
            if "reel-kit:checker" in text or "reel-kit:reviewer" in text or "reel-kit:picker" in text:
                self.assertIn(" Agent ", frontmatter(p)["allowed-tools"] + " ", p)

    def test_license_and_default_model(self):
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text())
        pj = json.load(_open(ROOT / ".claude-plugin" / "plugin.json"))
        self.assertEqual(pj["license"], "MIT")
        self.assertIn('MODEL_NAME="small.en"', (ROOT / "scripts" / "install_tools.sh").read_text())

    def test_skills_have_frontmatter_and_stay_short(self):
        skills = sorted((ROOT / "skills").glob("*/SKILL.md"))
        self.assertEqual([p.parent.name for p in skills],
                         ["captions", "help", "montage", "property-tour", "revise", "setup", "talking-video"])
        for p in skills:
            fm = frontmatter(p)
            for key in ("name", "description", "model", "effort"):
                self.assertIn(key, fm, "%s lacks %s" % (p, key))
            self.assertEqual(fm["name"], p.parent.name)
            self.assertLessEqual(len(p.read_text().splitlines()), 140, p)
            if p.parent.name != "help":
                self.assertEqual((fm["model"], fm["effort"]), ("sonnet", "medium"), p)
        self.assertLessEqual(len((ROOT / "references" / "editing-playbook.md").read_text().splitlines()), 170)

    def test_agents_frontmatter(self):
        want = {"checker": "haiku", "picker": "opus", "reviewer": "opus"}
        for name, model in want.items():
            fm = frontmatter(ROOT / "agents" / (name + ".md"))
            self.assertEqual(fm["name"], name)
            self.assertEqual(fm["model"], model)
            self.assertEqual(fm["effort"], "high")
            self.assertNotIn("mcp__", fm["tools"])        # only the main session touches Edits
        self.assertEqual(frontmatter(ROOT / "agents" / "checker.md")["tools"], "Read, Bash, Glob")

    def test_manifests(self):
        pj = json.load(_open(ROOT / ".claude-plugin" / "plugin.json"))
        self.assertEqual(pj["name"], "reel-kit")
        self.assertNotIn("version", pj)
        self.assertTrue(pj["userConfig"]["edits_token"]["sensitive"])
        self.assertEqual(pj["mcpServers"]["edits"]["url"], "http://127.0.0.1:19501/mcp")
        self.assertIn("${user_config.edits_token}", pj["mcpServers"]["edits"]["headers"]["Authorization"])
        mj = json.load(_open(ROOT / ".claude-plugin" / "marketplace.json"))
        self.assertEqual(mj["name"], "edits-reel-kit")
        self.assertEqual(mj["plugins"][0]["name"], "reel-kit")

    def test_writing_rules_and_no_private_names(self):
        import re
        for p in ROOT.rglob("*"):
            if not p.is_file() or ".git" in p.parts or p.suffix in (".jpg", ".mp4", ".pyc") or p.name == "test_reelkit.py":
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            self.assertNotIn("\u2014", text, "em dash in %s" % p)
            self.assertIsNone(re.search(r"full stop", text, re.I), p)
            self.assertIsNone(re.search(r"content-factory|davinci|tayyab|notion", text, re.I), p)


class Cli(unittest.TestCase):
    def test_help_for_every_script(self):
        for name in ("prep_footage.py", "analyze_sample.py", "plan_check.py", "beat_grid.py", "check_export.py"):
            r = py(name, "--help")
            self.assertEqual(r.returncode, 0, name)
            self.assertIn("usage", r.stdout.lower(), name)
        for name in ("check_mac.sh", "install_tools.sh"):
            r = run(["bash", SCRIPTS / name, "--help"])
            self.assertEqual(r.returncode, 0, name)
            self.assertTrue(r.stdout.strip(), name)

    def test_missing_ffmpeg_is_polite(self):
        r = run(["env", "PATH=/nonexistent", sys.executable, SCRIPTS / "prep_footage.py", "/tmp"])
        if rk.which("ffmpeg") and "/usr/local/bin" in (rk.which("ffmpeg") or ""):
            self.skipTest("ffmpeg lives in a folder the scripts always search")
        self.assertEqual(r.returncode, 3)
        self.assertIn("ffmpeg", r.stderr)

    def test_shell_scripts_fail_politely_off_mac(self):
        if sys.platform == "darwin":
            self.skipTest("on a Mac")
        for name in ("check_mac.sh", "install_tools.sh"):
            r = run(["bash", SCRIPTS / name])
            self.assertEqual(r.returncode, 3)
            self.assertIn("only works on a Mac", r.stdout)

    def _stub_mac(self, tmp, macos="15.2", arm="1", with_brew=True):
        """Fake the few Mac-only commands so the shell logic can run on Linux."""
        bindir = Path(tmp) / "stubs"
        bindir.mkdir(exist_ok=True)

        def w(name, body):
            p = bindir / name
            p.write_text("#!/bin/bash\n" + body + "\n")
            p.chmod(0o755)
        w("uname", 'echo Darwin')
        w("sysctl", 'echo %s' % arm)
        w("sw_vers", 'echo %s' % macos)
        w("curl", 'echo 000')
        if with_brew:
            w("brew", 'echo "brew $@" >> "%s/brew.log"' % tmp)
        return bindir

    def test_check_mac_logic_with_stubs(self):
        with tempfile.TemporaryDirectory() as tmp:
            b = self._stub_mac(tmp, macos="15.2")
            r = run(["bash", SCRIPTS / "check_mac.sh"], env={"PATH": "%s:%s" % (b, os.environ["PATH"]), "REELKIT_HOME": tmp + "/h"})
            self.assertIn("OK   Apple silicon", r.stdout)
            self.assertIn("OK   macOS: 15.2", r.stdout)
            self.assertIn("FIX  Edits app", r.stdout)           # not installed on this machine
            self.assertEqual(r.returncode, 1)
            b = self._stub_mac(tmp, macos="14.7", arm="0")
            r = run(["bash", SCRIPTS / "check_mac.sh"], env={"PATH": "%s:%s" % (b, os.environ["PATH"]), "REELKIT_HOME": tmp + "/h"})
            self.assertIn("FIX  macOS", r.stdout)
            self.assertIn("FIX  Apple silicon", r.stdout)
            b = self._stub_mac(tmp, macos="15.1")
            r = run(["bash", SCRIPTS / "check_mac.sh"], env={"PATH": "%s:%s" % (b, os.environ["PATH"]), "REELKIT_HOME": tmp + "/h"})
            self.assertIn("OK   macOS: 15.1", r.stdout)

    def test_install_tools_dry_run_and_no_brew(self):
        with tempfile.TemporaryDirectory() as tmp:
            b = self._stub_mac(tmp, with_brew=False)
            # no Homebrew on PATH: prints the one-line install and exits 10, creates folders only outside dry run
            env = {"PATH": "%s:/usr/bin:/bin" % b, "REELKIT_HOME": tmp + "/h"}
            r = run(["bash", SCRIPTS / "install_tools.sh"], env=env)
            self.assertEqual(r.returncode, 10)
            self.assertIn("Homebrew/install", r.stdout)
            self.assertTrue((Path(tmp) / "h" / "profile").is_dir())
            b = self._stub_mac(tmp, with_brew=True)
            env = {"PATH": "%s:/usr/bin:/bin" % b, "REELKIT_HOME": tmp + "/h2"}
            r = run(["bash", SCRIPTS / "install_tools.sh", "--dry-run"], env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("(dry run) brew install whisper-cpp", r.stdout)
            self.assertIn("small.en", r.stdout)
            self.assertIn("470 MB", r.stdout)
            self.assertFalse((Path(tmp) / "h2").exists())
            self.assertFalse((Path(tmp) / "brew.log").exists())


if __name__ == "__main__":
    unittest.main()
