---
name: talking-video
description: "Edit a talk-to-camera video (get ready with me, tips, market updates) in Instagram Edits: best take per line, repeated starts removed, pauses cut, a jump cut per sentence, optional cutaway B-roll or product shots, an optional hook title, and captions. Exports an MP4 and leaves an editable Edits project."
when_to_use: "Use for videos where she talks to the camera, such as GRWM, advice, a day in the life or a quick update. She may say \"edit my talking video\", \"clean up this take\", or add \"quality\" for the slower, more careful version."
argument-hint: "[project folder] [quality]"
model: sonnet
effort: medium
allowed-tools: Read Write Edit Bash(python3 *) Bash(bash *) Bash(ffmpeg *) Bash(ffprobe *) Bash(mkdir *) Bash(cp *) Bash(ls *) Bash(open *) Glob Grep AskUserQuestion ToolSearch Agent mcp__plugin_reel-kit_edits mcp__edits
---

Run weight: Quality if the argument has the word `quality` or she says "quality edit", "take your time" or "best quality". Otherwise Light. Report the mode at the end.

Scripts folder (use this expanded path in every Bash call): `${CLAUDE_PLUGIN_ROOT}/scripts`
Read the playbook once first: `${CLAUDE_PLUGIN_ROOT}/references/editing-playbook.md` (rules, cut plan format, talking craft in section 6). Then read `~/Movies/Reels/profile/` (creator, style, Edits tool map). If a file is missing, ask only what you need now and suggest `/reel-kit:setup` later. If the tool map is missing, run its discovery (setup step 4).
If an Edits tool errors twice, stop and tell her plainly. Ask before anything that deletes or overwrites. Never move or delete her originals.

## 1. Project and questions
- Folder from the argument, or ask which one in `~/Movies/Reels/projects/`, or make `~/Movies/Reels/projects/YYYY-MM-DD-<short-name>/{footage,broll,work,exports}` and offer to COPY her clips in (talking takes into `footage/`, cutaways or product shots into `broll/`).
- Ask only what is unknown, in one short message: target length (default from profile, else 45 s), whether she wants a hook title in the first 3 seconds (and the words), whether captions are on (default from profile), and Light or Quality. In Quality, say plainly that it takes longer and uses noticeably more of her usage window, and that you will fall back to Light if Opus is unavailable.

## 2. Prepare
1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/prep_footage.py" "<project folder>"`.
2. Read `work/prep-brief.md` and `work/transcript-all.txt`. The brief lists lines she said more than once (retakes) and possible restarts. Without a transcript, say so and work from the voiced stretches; tell her `/reel-kit:setup` adds the transcriber.

## 3. Cut plan (`work/cut-plan.json`, playbook section 5)
- **Light:** you write it. **Quality:** use the Agent tool with `subagent_type` `reel-kit:picker` (give it the project folder, format `talking-video`, mode `talking`, target length, the scripts folder and the playbook path), then read its plan. If Opus is unavailable say so in one line and continue as Light.
- Rules (details in playbook section 6):
  1. Best take per line: delivery first, usually the last complete clean read. Keep ad-libs that land.
  2. Hidden restart sweep on every chosen range: start on the later, clean read.
  3. Cut every pause of 0.5 s or more by splitting the line. Start each cut on the voiced onset and leave about 2 frames of tail.
  4. A hard jump cut per sentence (about 2.5 to 4 s each). Each segment's `talk` shot uses the voice's own file at the same time so lips stay in sync.
  5. If `broll/` has files: cover some lines with cutaways (role `broll`, muted) where the shot matches the words, never more than about 40 percent of the time, and never in the first line unless she asked. Product shots go on the line that names the product. Cutaways are full frame; upper 50 only if she asks (playbook section 7).
  6. Open on the strongest moment, not a greeting that wastes the first second; if the first line is a greeting, start the cut on its energetic part or lead with the hook line. Tell her if you reorder anything.
  7. Hook title (if wanted): short, in the first 3 seconds, in the title block of the plan.
  8. If the total is over the target by more than 15 percent, name the lines that could go and ask; never cut content silently.

## 4. Check, build, finish
1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plan_check.py" "<project folder>"`. Fix every BLOCK (clipped word, bad times, sync drift, overlap). Fix quick warnings. Build only after PASS.
2. Build in Edits from the computed timeline in `work/plan-check.json` (playbook section 9), using only tool names from her tool map. Read the timeline back or render frames to compare with the plan.
3. Hook title and captions as in the plan and her style profile; keep them inside the safe zones (top 12 percent and bottom 20 percent clear); confirm the spelling of any names with her and fix those words in Edits. Render 3 to 6 frames and look for overlap between captions, title and face.
4. Export to `<project>/exports/<name>-v1.mp4` (never overwrite; -v2 and so on; if there is no export tool, ask her to click Export and save it there, and wait for the file).
5. Run `reel-kit:checker` via the Agent tool (project folder, export path, target length, her never-show list as comma-separated words, scripts folder). Quality only: also run `reel-kit:reviewer`. At most ONE fix round for quick fixes, re-export as `-v2`, re-run the checker once. Big problems and reshoots are described, not attempted.

## 5. Report (short, plain words)
1. Project name in Edits, export path, length vs target, mode that ran (Light or Quality).
2. What the checker (and reviewer) flagged, each with a no-reshoot fix, and what you already fixed. Lines you reordered or dropped.
3. Reminders: add music by hand (Audio, Royalty free, plus button); the Edits project stays editable; optional: turn the automation server off (profile picture, Automation, Enable automation server).
