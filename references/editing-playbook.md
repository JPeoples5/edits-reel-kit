# Reel Kit editing playbook

Read this once at the start of an edit run. It is shared by every edit skill. Her profile files, the scripts and the Edits tool map are the facts; this file is the craft and the rules.

## 1. Rules that always apply

- The Edits access token is a password. Never print it, repeat it, log it or write it to a file. If she pastes it into chat, tell her it is better kept in the plugin settings prompt and carry on without repeating it.
- Only the main session talks to Edits. Helper agents (checker, picker, reviewer) work from files and scripts.
- Ask before anything that deletes or overwrites. Never delete her footage. Never overwrite an export or a project: make `-v2`, `-v3`.
- If an Edits tool gives an error, try one different approach. If it fails twice, stop, say in plain words what you were doing and what it said, and offer the by-hand fallback. Do not keep trying variations.
- Plain words in everything she reads. Explain a term once ("B-roll means the cutaway shots of the home"). Short sentences. No jargon dumps.
- Do not copy wording, music or footage from her sample videos. Samples are for style only.
- Never show or say anything on her private list (profile/creator-profile.md, "never show"). If a clip shows one, leave that clip or range out and tell her.
- Edits may not be able to download a music track for Claude (reported by a public walkthrough, not checked here), so music is a by-hand step. Always remind her: Audio, Royalty free, plus button.

## 2. The Edits tool map

Tool names are not published and can change. Never write a tool name from memory. Work from `~/Movies/Reels/profile/edits-tools.md`, which setup wrote after looking at the live tools.

1. Read the tool map. If it is missing, or a tool you need is not in the live tool list, run the short discovery in `/reel-kit:setup` step 4 first (list tools, update the file), then continue.
2. Edits tools show up as `mcp__plugin_reel-kit_edits__<tool>` (the plugin connection) or `mcp__edits__<tool>` (if she also ran the app's own copy command). If tools are loaded on demand, search for "edits" to load their descriptions. Use whichever prefix is actually connected.
3. Think in capabilities: project, import, timeline (place, trim, split, move), text/title, captions, audio and voiceover and volume, transitions and filters, render frame, export, duplicate project, read timeline state. Each has a fallback in the tool map (usually: do it by hand, or do a simpler version).
4. Units (seconds, frames or milliseconds) and file path rules are in the tool map. Edits can only open files inside `~/Movies`, so always use full paths under `~/Movies/Reels/`.
5. After any change, read the timeline back (if there is a read tool) and compare with the plan. If there is no read tool, render a frame.

## 3. Folders and names

```
~/Movies/Reels/profile/   creator-profile.md, style-profile.md, edits-tools.md
~/Movies/Reels/samples/   finished videos she likes (style only)
~/Movies/Reels/projects/YYYY-MM-DD-name/  footage/ broll/ work/ exports/
```
- Project folder: date plus a short name (`2026-12-18-oak-street`). Edits project name: the same, with ` v2` for revisions.
- Exports: `exports/<name>-v1.mp4`, then `-v2`. Never overwrite.
- Scripts only write under `work/` (and `samples/.analysis/`). Source footage is never moved or changed. If her clips are somewhere else, copy them into `footage/` or `broll/` (ask first; copying is safe, moving is not).
- Read `work/prep-brief.md` first, then `work/transcript-all.txt`. Open `prep.json` only for a detail. Do not read video or dump long JSON into the chat.

## 4. Run weight

**Light (default).** Model: Sonnet, medium effort, set by the skill. You pick and build yourself. Scripts do the measuring. At most 3 images viewed (contact sheets). One helper only: `reel-kit:checker` (Haiku). No Opus.

**Quality (opt-in).** She says "quality", "quality edit", "take your time" or "best quality". Say plainly first: "Quality mode takes longer and uses noticeably more of your usage window than Light. It is worth it for a video that matters." Then: `reel-kit:picker` (Opus) writes the cut plan from the prep outputs, you still build, `reel-kit:reviewer` (Opus) reviews the export for pacing, hook, bad takes and caption readability, and you make at most one fix round. If Opus is refused or unavailable, run Light and say so in one line.

Always report which mode ran.

## 5. Cut plan format (`work/cut-plan.json`)

Times are seconds in the source file. Each segment is one spoken line (or one stretch of a montage). A segment with a voice lasts as long as the voice; its shots play back to back and must add up to that length (within 0.25 s).

```json
{ "schema": "reel-kit/cut-plan/1", "format": "property-tour", "mode": "B", "weight": "light",
  "target_seconds": 40, "fps": 30,
  "title": {"text": "412 Oak Street", "start": 0.0, "end": 3.0},
  "segments": [
    {"id": "s1", "text": "Welcome to the kitchen.",
     "voice": {"file": "footage/talk.mov", "in": 0.17, "out": 1.67},
     "shots": [{"file": "broll/exterior.mov", "in": 0.5, "out": 1.0, "role": "broll", "note": "hero exterior"},
               {"file": "broll/kitchen.mov", "in": 0.0, "out": 1.0, "role": "broll"}]},
    {"id": "s2", "text": "This island is huge.",
     "voice": {"file": "footage/talk.mov", "in": 3.67, "out": 5.35},
     "shots": [{"file": "footage/talk.mov", "in": 3.67, "out": 5.35, "role": "talk"}]},
    {"id": "s3", "text": "", "voice": null,
     "shots": [{"file": "broll/patio.mov", "in": 2.0, "out": 3.2, "role": "broll"}]} ],
  "captions": {"on": true} }
```
- `role`: `broll` (cutaway, its sound is muted), `talk` (the speaker on camera, picture and sound together), `walk` (walkthrough clip with her narration).
- A `talk` or `walk` shot that uses the voice's own file must start at the voice `in` plus the time already spent in that segment, so the lips stay in sync. `plan_check.py` blocks drift.
- Montage segments have `voice: null` and no text.
- Run `plan_check.py` before building. A BLOCK must be fixed. The PASS result holds the computed timeline (`work/plan-check.json`, `timeline`) with start and end of every segment and shot in seconds and frames. Build from that, not from your own arithmetic.

## 6. Cutting talking (talk-to-camera, voiceover, narration)

- **One best take per line.** If a line was said more than once (prep lists repeated lines), prefer the last complete, clean read; judge delivery first (energy, no stumble), then wording. Ad-libs that land are fine.
- **Hidden restart sweep.** People start a line, pause, then say it again. A transcript of the whole stretch hides this. For every chosen range read the restart flags in the brief and the words in the range; start on the later, clean read. A gap of about 0.3 s or more inside a line is suspicious.
- **Pauses of 0.5 s or more** inside a line are cut by splitting the line into two segments. Keep a short pause only if it is a joke beat.
- **Start on the voiced onset** (the first word starts right at the cut, no air before it). **Leave about 2 frames of tail** after the last word (about 70 ms at 30 fps) so word endings are not clipped. `plan_check.py` measures both.
- **Jump cut per sentence** (roughly 2.5 to 4 s each). No fancy transitions between lines; a hard cut is the style unless her style profile says otherwise.
- **Open on a visual**, not a person waving. Put the strongest shot in the first second, and the hook title in the first 3 seconds if she wants one.
- **Loudness.** Voice should land near -14 LUFS for social. If prep shows the voice is very quiet or very loud, set the voice clip volume in Edits to correct it (small steps, then re-check on the export).
- Do not cut content to hit a length without telling her which lines would go.

## 7. B-roll (cutaway shots)

- **Layout: full frame by default.** Every B-roll shot fills the whole 9:16 frame and covers the speaker, the opening shot included. **Upper 50** (B-roll in the top half, the speaker's face in the bottom half) is an option: use it only when she asks for it or her creator profile sets it as her default. Never switch to it on your own.
- For an upper 50 shot, write "upper 50" in that shot's `note`, scale and crop the B-roll into the top half, and move the speaker down so the face sits clear in the bottom half. Render a frame to check it. If the tool map cannot do this, say so and use full frame.
- Match each shot to the words said at that moment: "kitchen" gets a kitchen shot, "backyard" the yard. When several shots cover one line, keep the room order of the walkthrough (exterior, entry, living, kitchen, bedrooms, bath, outdoor).
- Open on the strongest exterior or hero shot. End on a payoff (best view, curb shot, call to action).
- Shot length comes from her style profile (the median shot length). Without one: 1.5 to 3 s for rooms, 0.8 to 1.5 s for quick detail cuts. Use the prep brief "best steady windows" for the start point and avoid the first and last 0.3 s of a clip (camera wobble).
- Mute every B-roll shot's own sound. Use each clip's range once; a second angle if a line runs long.
- Look at the contact sheets before choosing: skip blurry, dark, tilted or shaky frames, and anything on her private list (lockbox codes, alarm panels, mail, family photos, license plates, other people's faces, mirrors with reflections).
- Vertical 9:16 is the target. Landscape clips need a crop or a fit; if the tool map has a fill/crop option, use it and keep the subject centered.

## 8. Titles and captions

- Defaults, which she can change: keep text out of the top 12% and bottom 20% of a 9:16 frame (platform buttons sit there), about 6% side margins, large enough to read on a phone (a short line, 3 to 5 words at a time for captions).
- Title: short, in the first 3 seconds, where the style profile says. Address or neighborhood, spelled exactly as she gives it.
- Captions: generate from the voice with the Edits caption tool, then restyle to match `profile/style-profile.md` (nearest style Edits offers, and say what could not be matched). No auto-captions of music or sounds. Check the spelling of names, streets and neighborhoods against what she told you and fix the words in Edits.
- Captions must not cover a face, the title, or the key subject where this can be avoided. Move them within the safe area first.
- If Edits has no caption tool: if the tool map has a text tool, add short text items from the transcript word times (3 to 4 words each); otherwise tell her to use Edits' own Captions button and offer the transcript.

## 9. Build in Edits (generic order)

1. Read the tool map and `work/plan-check.json` (`timeline`). Make sure `status` is PASS.
2. Create the project (new name; ask if the name exists). Import the files you need, in the order of use.
3. Place the segments in order from the computed timeline. Voice first, then picture. Trim to the in and out times. Mute B-roll sound.
4. Read back the timeline (or render a frame at a few cut points) and compare with the plan.
5. Title, then captions, then any transitions or filters her profile asks for (default: none).
6. Render 3 to 6 frames (opening, a caption moment, a title moment, a B-roll cut, the end) and look at them: caption inside the safe area, no overlap with the title, nothing on her private list.
7. Export to `exports/<name>-vN.mp4` (full path). If there is no export tool, tell her: "In Edits click Export and save it to ~/Movies/Reels/projects/<project>/exports/". Then wait for the file before checking.

## 10. Check and report

- Run the checker: use the Agent tool with `subagent_type` `reel-kit:checker`. Give it the project folder, the export path, the target length, her private list, and the scripts folder. It returns PASS or FIX with at most 5 findings.
- Light: apply at most one fix round only for findings that are quick (caption move, trim a tail, volume). Re-export as `-v2`. Do not loop.
- Quality: also run `reel-kit:reviewer` on the export, merge its findings with the checker's, and make at most one fix round.

Final report (short, plain words):
1. Project name in Edits, export path, length vs target, mode that ran (Light or Quality).
2. What the checker flagged, each with a no-reshoot fix.
3. Reminders: add music by hand (Audio, Royalty free, plus button); Edits project is editable for tweaks; optional: turn the automation server off (profile picture, Automation, Enable automation server).
4. A wording note if any fair-housing flags came up: flag only, with the neutral rewrite, not legal advice.

## 11. Profile files

- `creator-profile.md`: who she is, formats, how she records talking, device and orientation, target lengths, captions habit, title habits, never-show list, defaults.
- `style-profile.md`: measured pacing and caption/title look from her samples, with confidence notes.
- `edits-tools.md`: capability table with the real tool names, units, fallbacks, and the smoke test result. No token.
- If a profile file is missing, ask the few questions you need now (do not send her through the whole setup), and suggest `/reel-kit:setup` afterwards.

## 12. Real-estate care

- Listings are advertising. Avoid wording that says who should live somewhere or describes the neighbors or neighborhood make-up (the checker flags these and offers neutral rewrites; it is not legal advice).
- Faces of other people, license plates, house numbers of neighbors, personal mail and documents stay out of frame unless she says they are cleared.
- Prices, square footage and room counts she says out loud should match her listing. If a number sounds odd, ask her; do not correct it silently.
