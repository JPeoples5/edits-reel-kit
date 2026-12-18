---
name: captions
description: "Add or restyle captions on a project in Instagram Edits, using her style profile or a style she describes. Can also match the captions of a video she likes (it measures the sample, shows what it found, and asks before updating her profile). Checks safe zones, readability, overlap and spelling."
when_to_use: "Use when she says add captions, change the captions, make the captions bigger, restyle captions, or match the captions in this video. Works on the current Edits project or one she names."
argument-hint: "[project name or folder] [match <video file>] [style description]"
model: sonnet
effort: medium
allowed-tools: Read Write Edit Bash(python3 *) Bash(bash *) Bash(ffmpeg *) Bash(ffprobe *) Bash(mkdir *) Bash(cp *) Bash(ls *) Bash(open *) Glob Grep AskUserQuestion ToolSearch Agent mcp__plugin_reel-kit_edits mcp__edits
---

Scripts folder (use this expanded path in every Bash call): `${CLAUDE_PLUGIN_ROOT}/scripts`
Read the playbook once first (section 8 covers captions): `${CLAUDE_PLUGIN_ROOT}/references/editing-playbook.md`. Then read her files in `~/Movies/Reels/profile/` (creator, style, Edits tool map). If the tool map is missing, run its discovery (setup step 4) first.
If an Edits tool errors twice, stop and tell her plainly. Ask before anything that deletes or overwrites. Never touch the original footage.

Run weight: this is a Light job (Sonnet, medium effort). No helper agents unless she asks for a full check, then use `reel-kit:checker` on a new export.

## 1. Which project and which style
- Project: the one named in the argument, else the project you just worked on, else ask. If Edits has several, list them from the tool map's project tool and let her choose.
- Style, in this order: (a) a style she describes in words; (b) `match <file>`: run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/analyze_sample.py" "<file>"`, LOOK at its sheets (yellow ticks every 10 percent of the height, long tick = 50 percent; 2 frames per second) and describe case, weight, font feel, fill and outline colors as hex, words on screen at once, lines, vertical position as a percent, highlight-word behavior and animation; show her the description and the closest style Edits offers, say what cannot be matched, and ASK before updating `~/Movies/Reels/profile/style-profile.md` (keep a dated copy of the old text in the file if she says yes); (c) `style-profile.md`.
- Do not copy another creator's wording, music or footage. Only the look.

## 2. Make the captions
1. If the project has no captions: generate them from the voice with the Edits caption tool in the tool map. If there is no such tool, use the playbook fallback (text items from the transcript word times, 3 to 4 words each) or tell her to tap Captions in Edits and then restyle.
2. Apply the style with the caption style tool in the tool map: font feel, size, colors, outline or background, position, highlight and animation. Use the closest option Edits offers. If a setting does not exist, say which one and use the nearest alternative.
3. Words: sound effects and music are not captioned. Fix spelling of names, streets, neighborhoods and her brokerage against `creator-profile.md` ("spellings to keep exact") and what she tells you. Ask her to confirm any name you are unsure of. Edit the words in Edits.

## 3. Check (before telling her it is done)
- Inside the safe zones: nothing in the top 12 percent or bottom 20 percent of the vertical frame (platform buttons and text sit there). These are defaults she can change in her profile.
- Readable at phone size: short chunks (3 to 4 words), large enough, strong contrast with the picture (outline or a soft background if the picture is busy).
- Nothing over a face, the title, or the key subject where it can be avoided; move the captions within the safe area first, then shrink slightly.
- Render 4 to 6 frames spread across the video (include a bright shot and a busy shot) and look at them. Fix and re-render once if something overlaps.

## 4. Report (short, plain words)
Project name, what style was applied and what could not be matched, frames you checked, any spelling you changed, and whether her profile was updated. If this changes an exported video, the old export is not touched: tell her to export again (the new file is `-v2`). Reminder: add music by hand if she has not.
