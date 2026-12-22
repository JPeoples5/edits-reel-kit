---
name: property-tour
description: "Edit a home or property video in Instagram Edits: B-roll of the home with her talking over it (voiceover, on-camera takes, or narration recorded while walking through). Cleans up the talking, places the shots room by room, adds a title and captions, exports an MP4 and leaves an editable Edits project."
when_to_use: "Use for listing videos, home tours, open-house teasers or any B-roll of a property with her voice. She may say \"edit my tour\", \"make a reel of this house\", \"property tour\", or add \"quality\" for the slower, more careful version."
argument-hint: "[project folder] [quality]"
model: sonnet
effort: medium
allowed-tools: Read Write Edit Bash(python3 *) Bash(bash *) Bash(ffmpeg *) Bash(ffprobe *) Bash(mkdir *) Bash(cp *) Bash(ls *) Bash(open *) Glob Grep AskUserQuestion ToolSearch Agent mcp__plugin_reel-kit_edits mcp__edits
---

Run weight: Quality if the argument has the word `quality` or she says "quality edit", "take your time" or "best quality". Otherwise Light. Report the mode at the end.

Scripts folder (use this expanded path in every Bash call): `${CLAUDE_PLUGIN_ROOT}/scripts`
Before anything else, read the playbook once: `${CLAUDE_PLUGIN_ROOT}/references/editing-playbook.md`. It holds the rules, the cut plan format and the craft. Then read her files in `~/Movies/Reels/profile/` (creator, style, Edits tool map). If a file is missing, ask only the few questions you need now and suggest `/reel-kit:setup` later. If the tool map is missing, run its discovery (setup step 4) first.

If an Edits tool errors twice, stop and tell her plainly what you were doing. Ask before anything that deletes or overwrites.

## 1. Project and questions
- Find the project: the folder in the argument, or ask which one in `~/Movies/Reels/projects/` (list them), or make a new one: `mkdir -p ~/Movies/Reels/projects/YYYY-MM-DD-<short-name>/{footage,broll,work,exports}`. If her clips are somewhere else, offer to COPY them in (talking or voiceover into `footage/`, cutaway shots into `broll/`). Never move or delete her originals.
- Ask only what is not already known, in one short message: address or title text for the screen (or none), target length (default from her profile, else 30 s), and Light or Quality if not clear. In Quality, say plainly: "Quality mode takes longer and uses noticeably more of your usage window. If Opus is unavailable I will use Light instead."

## 2. Prepare the footage (scripts measure, you read)
1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/prep_footage.py" "<project folder>"` (takes a minute or two; it reads every clip once and never changes them).
2. Read `work/prep-brief.md`, then `work/transcript-all.txt` (if it exists). Open `prep.json` only for a detail. If there is no transcript (no transcriber installed), say so: lines are found from pauses instead, and tell her `/reel-kit:setup` adds the transcriber.
3. Tell her anything the brief flags in plain words (a clip is horizontal, very quiet, high-dynamic-range, or unreadable).

## 3. Decide the mode (per video; confirm only if unclear)
| Mode | What is in `footage/` | How to treat it |
|---|---|---|
| A voiceover | an audio file, or a video used only for its sound | Her voice runs the video; B-roll covers every line. Mute any picture that comes with the voice file |
| B on camera | talking clips showing her face, plus B-roll in `broll/` | Open on a B-roll hero shot under the hook line, cover most lines with B-roll, and show her face for the greeting and the closing call to action (or as she prefers) |
| C live narration | one or more walkthrough clips where she talks while filming | The clip's own picture and sound stay together: trim the start and end, cut pauses of 0.5 s or more, and nothing else. Add cutaways only if `broll/` has clips and she wants them |
Use `mode_hint` from the brief plus one contact sheet (a face to camera, or rooms?). If clips differ, decide per clip.

## 4. Cut plan
Write (Light) or request (Quality) `work/cut-plan.json` in the format in the playbook, section 5.
- **Light:** you write it. View at most 3 contact sheets: the one that decides the mode, the likely hero exterior, and the kitchen or best interior. Use the brief's "best steady windows" for B-roll start points.
- **Quality:** use the Agent tool with `subagent_type` `reel-kit:picker`. Give it the project folder, format `property-tour`, the mode, the target length, the scripts folder (the expanded path above) and the playbook path. It writes the plan and runs the plan check. Read its summary and the plan. If the Agent tool refuses Opus or is unavailable, say so in one line and continue as Light.
Plan rules (playbook sections 6 and 7 hold the detail):
1. One best take per line; delivery first; remove hidden restarts; start on the voiced onset; about 2 frames of tail; split on pauses of 0.5 s or more.
2. Open on the strongest exterior or hero shot. Follow the walkthrough order of rooms. Match each shot to the words said at that moment ("kitchen" gets a kitchen shot). Mute B-roll sound. B-roll is full frame; upper 50 only if she asks (playbook section 7).
3. Shot lengths follow her style profile (median shot length); no clip range used twice; nothing from her never-show list.
4. If the plan runs over the target by more than 15 percent, drop the weakest line or room and tell her which one. Do not cut anything else silently.
5. Title block from step 1 (start 0, end about 3 s) if she wants one.

## 5. Check the plan, then build
1. `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plan_check.py" "<project folder>"`. A BLOCK must be fixed (it means a word would be clipped, times are wrong, picture and voice do not add up, or a file is missing). Warnings: fix the quick ones. Do not build until it says PASS.
2. Build in Edits from the computed timeline in `work/plan-check.json`, following playbook section 9. Use the tool names from her tool map only. Project name: `<folder name>` (add ` v2` etc. if it exists; ask before reusing a name).
3. Read the timeline back if there is a read tool, otherwise render frames. Compare with the plan.

## 6. Title, captions, check frames
- Title as in the plan. Captions: if her profile says always (or she asked), generate them from the voice and restyle to match `style-profile.md`; stay inside the safe zones (top 12 percent and bottom 20 percent clear). Confirm the spelling of the address, street and neighborhood with her before finalizing, and fix those words in Edits.
- Render 3 to 6 frames (opening, a caption moment, the title moment, a B-roll cut, the end) and look: captions clear of the title and faces, nothing from the never-show list.

## 7. Export and check
- Export to `<project>/exports/<name>-v1.mp4` (never overwrite; use -v2 and so on). If Edits has no export tool, ask her to click Export and save it there, and wait for the file.
- Run `reel-kit:checker` with the Agent tool (give it the project folder, the export path, the target length, her never-show list as comma-separated words, and the scripts folder). It returns PASS or FIX with at most 5 findings.
- **Quality only:** also run `reel-kit:reviewer` on the export. Merge both lists.
- Make at most ONE fix round for findings that are quick, re-export as `-v2`, and re-run the checker once. If something needs a reshoot or a big change, describe it and leave it to her.

## 8. Report (short, plain words)
1. Project name in Edits, export path, length vs target, mode that ran (Light or Quality, and which property mode A, B or C).
2. What the checker (and reviewer) flagged, each with a fix that needs no reshoot, and which you already fixed.
3. Real-estate wording flags if any: the phrase, a neutral rewrite, flag only, not legal advice.
4. Reminders: add music by hand (Audio, Royalty free, plus button); the Edits project stays editable; optional: turn the automation server off (profile picture, Automation, Enable automation server).
