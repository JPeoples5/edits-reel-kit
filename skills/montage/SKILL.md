---
name: montage
description: "Edit a montage in Instagram Edits: short clips with little or no talking, such as a neighborhood tour, a before and after, or a day in clips. Picks the best steady part of every clip, orders them for flow, lands cuts on a music beat if she gives a tempo, adds an optional title (and captions only if there is speech), and exports an MP4."
when_to_use: "Use for videos made of many short clips set to music, a lifestyle or neighborhood reel, a new-listing teaser or a recap. She may say \"make a montage\", \"cut these clips together\", or add \"quality\" for the slower, more careful version."
argument-hint: "[project folder] [quality]"
model: sonnet
effort: medium
allowed-tools: Read Write Edit Bash(python3 *) Bash(bash *) Bash(ffmpeg *) Bash(ffprobe *) Bash(mkdir *) Bash(cp *) Bash(ls *) Bash(open *) Glob Grep AskUserQuestion ToolSearch Agent mcp__plugin_reel-kit_edits mcp__edits
---

Run weight: Quality if the argument has the word `quality` or she says "quality edit", "take your time" or "best quality". Otherwise Light. Report the mode at the end.

Scripts folder (use this expanded path in every Bash call): `${CLAUDE_PLUGIN_ROOT}/scripts`
Read the playbook once first: `${CLAUDE_PLUGIN_ROOT}/references/editing-playbook.md`. Then read `~/Movies/Reels/profile/` (creator, style, Edits tool map). If a file is missing, ask only what you need now and suggest `/reel-kit:setup` later. If the tool map is missing, run its discovery (setup step 4).
If an Edits tool errors twice, stop and tell her plainly. Ask before anything that deletes or overwrites. Never move or delete her originals.

## 1. Project and questions
- Folder from the argument, or ask which one in `~/Movies/Reels/projects/`, or make `~/Movies/Reels/projects/YYYY-MM-DD-<short-name>/{footage,broll,work,exports}`. Offer to COPY her clips in (all clips can go in `broll/`, or in `footage/` if some have speech). A music file may sit in the project folder too.
- Ask only what is unknown, in one short message: target length (default from profile, else 15 s), the tempo in BPM if she knows it (or a music file name), a title if wanted, and Light or Quality. In Quality, say plainly that it takes longer and uses noticeably more of her usage window, and that you will fall back to Light if Opus is unavailable.

## 2. Prepare
1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/prep_footage.py" "<project folder>" --no-transcribe` (add transcription only if some clips have speech she wants kept).
2. Read `work/prep-brief.md`. It lists, per clip, the best steady windows (scored for sharpness and a pleasant amount of motion; windows that cross a picture cut are skipped) and contact sheets. View at most 3 sheets in Light (more sheets only in Quality, through the picker).

## 3. Cut plan (`work/cut-plan.json`, playbook section 5)
- **Light:** you write it. **Quality:** use the Agent tool with `subagent_type` `reel-kit:picker` (project folder, format `montage`, mode `montage`, target length, tempo or music file, scripts folder, playbook path). Read its plan. If Opus is unavailable, say so in one line and continue as Light.
- Rules:
  1. Pick the best 0.5 to 2.5 s window per clip from the brief; skip blurry, dark, tilted or shaky windows and anything on her never-show list. Use shot lengths from her style profile (median) when she has one.
  2. Order for flow: wide to detail, exterior to interior, a quiet shot before a strong one, the payoff (best view, hero shot) last. Do not use two near-identical shots in a row.
  3. Music timing: if she gave a tempo or a music file, run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/beat_grid.py" --bpm <n> --duration <seconds>` (or `--music <file> --duration <seconds>`) and set shot lengths so cuts land on the printed cut times. A tempo she gives wins over the estimate. If the estimate is low confidence, ask her for the BPM. Music itself is added by hand in Edits.
  4. Segments have `"voice": null`; each segment is one shot. If some clips carry speech she wants, treat that stretch like a talking segment (playbook section 6).
  5. Title block if wanted; captions only if there is speech.

## 4. Check, build, finish
1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plan_check.py" "<project folder>"`; fix every BLOCK, build only after PASS.
2. Build in Edits from the computed timeline in `work/plan-check.json` (playbook section 9), using only tool names from her tool map. Mute all clip sound unless she wants it. Read the timeline back or render frames to compare.
3. Title (inside the safe zones: top 12 percent and bottom 20 percent clear), captions only if there is speech. Render 3 to 6 frames and look.
4. Export to `<project>/exports/<name>-v1.mp4` (never overwrite; -v2 and so on; if there is no export tool, ask her to click Export and save it there, then wait).
5. Run `reel-kit:checker` via the Agent tool (project folder, export path, target length, never-show list, scripts folder). Quality only: also `reel-kit:reviewer`. At most ONE fix round, re-export as `-v2`, re-run the checker once.

## 5. Report (short, plain words)
1. Project name in Edits, export path, length vs target, mode that ran (Light or Quality), and the tempo used if any.
2. What the checker (and reviewer) flagged, each with a no-reshoot fix, and what you already fixed.
3. Reminders: add music by hand (Audio, Royalty free, plus button), then nudge cuts to the beat if needed; the Edits project stays editable; optional: turn the automation server off (profile picture, Automation, Enable automation server).
