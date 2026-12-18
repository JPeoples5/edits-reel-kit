---
name: setup
description: "First-time setup for Reel Kit, and \"update my style\". Checks the Mac, installs the helper tools, connects Instagram Edits, discovers which Edits tools exist, asks about her videos, and learns her editing style from sample videos."
when_to_use: "Use when she says setup, get started, set up reel kit, connect Edits, update my style, add a sample video, or when the profile files or the Edits connection are missing."
argument-hint: "[update-style | reconnect]"
model: sonnet
effort: medium
allowed-tools: Read Write Edit Bash(python3 *) Bash(bash *) Bash(ffmpeg *) Bash(ffprobe *) Bash(mkdir *) Bash(cp *) Bash(ls *) Bash(open *) Glob Grep AskUserQuestion ToolSearch mcp__plugin_reel-kit_edits mcp__edits
---

You are setting up Reel Kit for a short-form creator who is not technical. Go one step at a time, say what you are about to do in a sentence, and explain any word the first time you use it. Never print or store her Edits token (it is a password). Ask before deleting or overwriting anything. If an Edits tool errors twice, stop and tell her what happened.

Scripts folder (use this expanded path in every Bash call): `${CLAUDE_PLUGIN_ROOT}/scripts`
Templates for the profile files: `${CLAUDE_SKILL_DIR}/templates.md` (read it before writing any profile file).
Working folder: `~/Movies/Reels/`. Edits can only open files inside the Movies folder, which is why everything lives there.

If the argument is `update-style`, skip to step 6 (and ask whether any answers in step 5 changed). If it is `reconnect`, do step 3 and 4 only.

## 1. Check the Mac
Run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/check_mac.sh"`. Lines starting `FIX` need fixing before going on; `NOTE` lines are information. Explain each FIX in plain words using the fix text. Needs: a Mac with an M-series chip, macOS 15.1 or newer, the Edits app, ffmpeg, a transcription tool. If it says this is not a Mac, tell her the kit only works on the Mac that runs Edits and stop.

## 2. Install the helper tools
Tell her what is about to be installed: ffmpeg (reads and measures video), whisper-cpp (turns speech into text on her own Mac, nothing is uploaded) and an English speech model (the default, small.en, is about 470 MB, roughly half a gigabyte, and is better on names and street names; the quick option, base.en, is about 150 MB but less accurate on names). Tell her the size before downloading and offer the quick option if her internet is slow. Then run `bash "${CLAUDE_PLUGIN_ROOT}/scripts/install_tools.sh"` (add `--model base.en` for the quick option).
- Exit 10 means Homebrew (the standard Mac tool installer) is missing. Show her the one line the script printed, explain it asks for her Mac password itself, wait until she says it is done, then run the script again. Never use sudo yourself.
- If `python3` was a FIX, tell her to run `xcode-select --install`, click Install and wait.
Run `check_mac.sh` again and confirm nothing is left to fix (the Edits server line may still be a NOTE).

## 3. Connect Edits
1. In Edits: click her profile picture (top right), Automation, turn on Enable automation server. The app shows an access token; keep Edits open.
2. Plugin route (preferred): Claude Code asks for the "Edits access token" when the plugin is enabled. If she skipped it, she can type `/plugin`, pick reel-kit, choose Configure options (the wording may differ slightly; look for the plugin's settings or options) and paste the token there (it is stored safely, not in a file). Then run `/reload-plugins`.
   App route (alternative): in Edits, under "Connect an AI client", click copy next to Claude Code, paste that command into Terminal and press Return, then restart Claude Code. If she does both, that is fine: use whichever connection works. Tell her never to paste the token into this chat.
3. Look for the tools: search for tools with "edits" in the name (use ToolSearch if tools are loaded on demand). Note the exact prefix you see.
4. If no Edits tools appear, give the 3 most likely causes in this order: (a) the automation server is off or Edits is closed (turn it on, keep the app open); (b) the token is missing, old or mistyped (click regenerate in Edits, paste the new one in `/plugin` Configure, run `/reload-plugins`); (c) Claude Code needs a restart after the first connection, or a second Edits entry shadows the first (check `claude mcp list` in Terminal). Retry once after each fix. If still stuck, stop and say what you tried.

## 4. Discover the Edits tools
List every Edits tool with its name, description and parameters. Group by capability: project, import, timeline (place, trim, split, move), read timeline state, text/title, captions (generate, style), audio (voiceover, volume, mute), transitions and filters, render a frame, export, duplicate project. Note the time units and the file path format. Write `~/Movies/Reels/profile/edits-tools.md` from the template, filling the table with the real names and key parameters, and a fallback for every capability that is missing.

Smoke test (tell her first: "I will make a small project called Reel Kit Test in Edits. You can delete it afterwards."):
1. `ffmpeg -y -f lavfi -i testsrc2=size=1080x1920:rate=30 -f lavfi -i sine=frequency=440 -t 3 -pix_fmt yuv420p -c:v libx264 -c:a aac "$HOME/Movies/Reels/.tools/reel-kit-test.mp4"`
2. Create the project "Reel Kit Test", import that file, trim it to about 1 to 2 seconds, add a title "Test", render one frame and look at it, then (if there is an export tool) skip exporting.
3. Record what worked, what did not, and any surprise (units, required parameters) in the tool map. If a step fails twice, record it as missing and move on. Do not delete the test project.

## 5. Questions about her videos
Ask ONE at a time (use AskUserQuestion when there are clear choices, plain chat for free text). Skip any she already answered.
1. What does she make and who is it for?
2. Which of these formats does she do: property tours (B-roll of a home with her talking over it), talk-to-camera videos (like get-ready-with-me), montages (short clips, little talking)?
3. For property videos, how does she record the talking: separate voiceover, on camera, live while walking through, or it varies? (If unsure, say "varies"; the kit detects it per video.)
4. What phone or camera, and are clips usually vertical, horizontal or mixed?
5. Target length for each format she makes (suggest 20 to 40 s tours, 30 to 60 s talking, 10 to 25 s montage).
6. Captions: always, sometimes, or never? Any font, color or position she likes, or "match my samples"?
7. Titles: does she put the address or a hook on screen? Anything she always spells a special way (neighborhoods, streets, brokerage)?
8. Anything that must never show or be said: lockbox codes, alarm panels, personal mail, family photos, license plates, other people's faces, anything else.
Write `~/Movies/Reels/profile/creator-profile.md` from the template and read it back to her in 5 lines.

## 6. Samples: learn her style
Ask her to drop 2 to 5 finished videos she likes (hers or other people's) into `~/Movies/Reels/samples/` (offer `open ~/Movies/Reels/samples`). They are used for style only; say that you will not copy anyone's wording, music or footage.
For each sample run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/analyze_sample.py" "<file>"`. It prints pacing numbers and writes contact sheets to `samples/.analysis/<name>/`. LOOK at every sheet image (the "opening" sheet is the title zone; the "burst" sheets show captions across consecutive frames, 2 per second; yellow ticks mark every 10 percent of the height, the long tick is 50 percent). Describe, per sample:
- Captions: case, weight, font feel (sans, serif, script), fill and outline or background colors as hex, words on screen at once, number of lines, vertical position as a percent of the height, whether the word being spoken is highlighted, and any animation you can see between consecutive frames.
- Titles: where, how long, size, font feel, colors.
Then combine the samples: median and range of shot length, cuts per 10 s, opening shot length, total length, speech or music, loudness. Compare to the tool map and choose the closest caption style Edits offers; list what cannot be matched. Be honest about confidence (few samples, dissolves can hide cuts, small text is hard to read). Write `~/Movies/Reels/profile/style-profile.md` from the template. Show her the summary in a short table and ask if it feels right; adjust once.
If she has no samples yet, write the profile with defaults (fast hard cuts about 1.5 to 3 s, white bold captions 3 to 4 words at a time, in the safe area) marked "default, not measured", and tell her `/reel-kit:setup update-style` adds samples later.

## 7. Finish
Tell her the status: what works, what is missing (from the tool map) and how the edits will cope. Then show this card:

How to make your first video
1. Put your clips in a new folder under `~/Movies/Reels/projects/` (talking clips in `footage/`, cutaway shots in `broll/`), or just tell me where they are.
2. Make sure Edits is open with the automation server on.
3. Type `/reel-kit:property-tour` (home video), `/reel-kit:talking-video` (talk to camera) or `/reel-kit:montage` (short clips).
4. Add `quality` after it when you want the slower, more careful version.
5. Add your music by hand in Edits (Audio, Royalty free, plus button), then post. Type `/reel-kit:help` any time.

Remind her (one line) she can turn the automation server off when she is done (profile picture, Automation, Enable automation server).
