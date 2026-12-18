---
name: revise
description: "Make small changes to the last edit, like cut the second line, swap the kitchen shot, make the captions bigger or shorten the ending. Duplicates the project as a new version when Edits can, changes only what was asked, batches several notes into one pass, and re-checks only the changed spots."
when_to_use: "Use after an edit when she gives notes: cut that, swap this shot, change the title, move captions, fix a word, make it shorter. Not for a brand new video; use property-tour, talking-video or montage for that."
argument-hint: "[her notes] [quality]"
model: sonnet
effort: medium
allowed-tools: Read Write Edit Bash(python3 *) Bash(bash *) Bash(ffmpeg *) Bash(ffprobe *) Bash(mkdir *) Bash(cp *) Bash(ls *) Bash(open *) Glob Grep AskUserQuestion ToolSearch Agent mcp__plugin_reel-kit_edits mcp__edits
---

Scripts folder (use this expanded path in every Bash call): `${CLAUDE_PLUGIN_ROOT}/scripts`
Read the playbook once first: `${CLAUDE_PLUGIN_ROOT}/references/editing-playbook.md`. Then her tool map `~/Movies/Reels/profile/edits-tools.md` (if missing, run setup step 4 discovery first) and, for style questions, `style-profile.md`.
If an Edits tool errors twice, stop and tell her plainly. Ask before anything that deletes or overwrites. Never touch the original footage and never overwrite an export.

Run weight: Light (Sonnet, medium). Use Quality only if she says so, and tell her plainly that Quality uses noticeably more of her usage window; then run `reel-kit:reviewer` on the new export in addition to the checker (Opus). If Opus is unavailable say so and use Light.

## 1. Find what to change
- The last project: ask if unclear. Its folder is under `~/Movies/Reels/projects/`; read `work/cut-plan.json`, `work/plan-check.json` and the newest file in `exports/`.
- Collect ALL her notes first and restate them as a short numbered list so she can correct it. Batch them into one pass. Ask a question only when a note is ambiguous ("which kitchen shot?": show the contact sheet in `work/sheets/`). If a note would change the whole feel (new music, new order), say it is a bigger change and ask how far she wants to go.
- Translate each note into a change on the plan: a segment dropped or trimmed, a shot swapped (pick from the prep brief's best windows and sheets), title text, caption style, volume. Keep everything else identical.

## 2. Make a new version
1. Update `work/cut-plan.json` (keep the old one as `work/cut-plan-v<N>.json`), then run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/plan_check.py" "<project folder>"` and fix every BLOCK. If footage changed or new clips were added, run `prep_footage.py` again first.
2. If the tool map has a duplicate-project tool, duplicate the project as `<name> v<N+1>` and change only the affected parts. If it has none, tell her: "Edits cannot copy a project from here. I can change the current project in place (the old version would be gone), or you can duplicate it in Edits first." Wait for her choice; change in place only with her OK.
3. Apply the changes with the tools from the tool map. Read the timeline back or render frames at each changed spot and compare with the plan.
4. Export to `exports/<name>-v<N+1>.mp4`. Never overwrite an earlier export.

## 3. Lightweight re-check
- Render frames only at the changed spots (plus the cut before and after each) and look. Run `reel-kit:checker` on the new export with the same inputs as before (project folder, export path, target length, never-show list, scripts folder), and tell it which spots changed so it focuses there.
- At most one more fix round. Do not loop.

## 4. Report (short, plain words)
The note-by-note list of what changed (and anything you did not do, with the reason), new project name and export path, new length, the checker's result with no-reshoot fixes, and which mode ran. Reminders: music is added by hand (Audio, Royalty free, plus button); optional: turn the automation server off.
