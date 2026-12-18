# First test on your Mac

Reel Kit was built and tested in a cloud container, which has no Edits app. The scripts, plan checks and plugin format were tested there. **Nothing that talks to Edits has been tested.** This list is for your first real run. Please keep notes on every step that does not go as written.

## Before you start
- Apple silicon Mac, macOS 15.1 or newer, Edits installed and signed in.
- Claude Code installed and signed in.
- Homebrew installed (or be ready to paste its one-line installer; setup shows it).
- 3 to 6 short phone clips of anything (a room, your desk): one with you talking, a few B-roll clips. For the property test, a real or pretend home walkthrough.

## 1. Install from the local folder
```
git clone https://github.com/JPeoples5/edits-reel-kit ~/edits-reel-kit      # or copy the folder
claude --plugin-dir ~/edits-reel-kit
```
Then, inside Claude Code:
- [ ] `/help` lists `reel-kit:setup`, `property-tour`, `talking-video`, `montage`, `captions`, `revise`, `help`.
- [ ] If the Edits access token prompt did not appear, open `/plugin`, pick `reel-kit`, then its settings or options (the menu wording may differ), and paste the token. Then `/reload-plugins`. (If `--plugin-dir` does not offer the prompt, use `claude plugin configure reel-kit` in Terminal, or the app's copy-command route from the README.)
- [ ] The marketplace route works too: `/plugin marketplace add ~/edits-reel-kit` then `/plugin install reel-kit@edits-reel-kit`.

## 2. Run setup
In Edits: profile picture, Automation, turn on Enable automation server, copy the token.
- [ ] `/reel-kit:setup` runs `check_mac.sh`. Every line is OK (or has a fix that works).
- [ ] The tool install works (ffmpeg, whisper-cpp, speech model) or Homebrew's line is shown.
- [ ] Edits tools are found. Note the exact prefix (`mcp__plugin_reel-kit_edits__...` or `mcp__edits__...`).
- [ ] Discovery writes `~/Movies/Reels/profile/edits-tools.md`. Open it and read it: does the table match what Edits can really do?
- [ ] The smoke test creates a project called "Reel Kit Test" in Edits, imports a clip, trims it, adds a title, renders a frame.
- [ ] The questions come one at a time and the profile files are written.
- [ ] Sample analysis: drop 2 to 3 finished videos in `~/Movies/Reels/samples/`. The contact sheets are written to `samples/.analysis/` and the style description looks right when you look at the sheets yourself.

## 3. The three-video test (Light first)
Make a project folder under `~/Movies/Reels/projects/` for each, or let the skill make one and copy clips in.

| # | Command | Footage | Look for |
|---|---|---|---|
| 1 | `/reel-kit:property-tour` | B-roll plus a voiceover or on-camera talking | Mode detected correctly (A, B or C). First shot is a strong visual. Shots match what is said. No clipped word endings. Title and captions inside the safe zones. Export lands in `exports/`. |
| 2 | `/reel-kit:talking-video` | One clip of you talking with a deliberate flub, a pause and a repeated line | The repeated line is used once, pauses are cut, the cuts are on word starts, captions are right. |
| 3 | `/reel-kit:montage` | 8 to 12 short clips; try a BPM | Best moment of each clip chosen, order has flow, cuts land on the beat you gave. |
| 4 | `/reel-kit:property-tour quality` | Same project as test 1 | Opus planner and reviewer run (or Light is used with a one-line note). It is slower. Compare with test 1. |

For each video also check:
- [ ] Which mode ran is stated in the report, and the report has the project name, export path, length vs target and fixes with no reshoot.
- [ ] The project in Edits is editable and matches the export.
- [ ] A file in `exports/` is never overwritten (run the edit twice: `-v1` then `-v2`).
- [ ] `/reel-kit:revise` with two notes at once (for example "cut the second line, make the captions bigger") makes one new version.
- [ ] `/reel-kit:captions match ~/Movies/Reels/samples/<a sample>` describes the caption style and asks before updating the profile.
- [ ] The token never appears in chat output or in any file under `~/Movies/Reels/` (try `grep -r "<first 6 characters of your token>" ~/Movies/Reels`).
- [ ] How much of your Claude usage window did a Light edit use? A Quality edit?

## If something breaks, send back
1. The contents of `~/Movies/Reels/profile/edits-tools.md` (it has no token; check before sending).
2. The step that failed and the exact message Claude showed.
3. For an edit problem: the project's `work/prep-brief.md`, `work/cut-plan.json`, `work/plan-check.json` and `work/check/export-check.json`.
4. Your macOS version, chip, and the Edits app version.

## Assumptions to confirm (these were written without seeing the Edits tools)
- Tool names and units are discovered, not assumed. Check that the discovery table is right for: import, trim, place on a timeline in a given order, mute a clip, title, caption generate and style, render frame, export, duplicate project.
- `${CLAUDE_PLUGIN_ROOT}` expands in skill bodies, and Bash calls run the scripts at the expanded path.
- The `allowed-tools` lines in the skills let Claude use the Edits tools without a permission prompt for each one. If you see a prompt per Edits action, note which tool name it was so the pattern can be tightened.
- The Opus helpers (`reel-kit:picker`, `reel-kit:reviewer`) run on your plan. On a plan without Opus the kit should say so and use Light.
- Edits accepts files in `~/Movies/Reels/projects/...` including names with spaces.
