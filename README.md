# Reel Kit

Reel Kit is a Claude Code plugin that edits short-form Reels for you inside **Instagram Edits for Mac**. You describe the video you want. Claude creates a project in Edits, imports your clips, cleans up the talking, places B-roll (the cutaway shots), adds titles and captions in your style, and exports an MP4. Every edit also leaves an editable project in Edits, so you can finish by hand.

It is built for creators who film on a phone, and it ships with three edit types:

| Command | For |
|---|---|
| `/reel-kit:property-tour` | Home and property videos: B-roll of the home with you talking over it |
| `/reel-kit:talking-video` | Talk-to-camera videos (get ready with me, tips, updates) |
| `/reel-kit:montage` | Short clips with little or no talking, optionally cut to a beat |

Plus `/reel-kit:setup`, `/reel-kit:captions`, `/reel-kit:revise` and `/reel-kit:help`.

**New to Terminal or Claude Code?** Follow [START-HERE.txt](START-HERE.txt). It covers everything from installing the apps to your first video, in plain steps.

## Requirements

- A Mac with an Apple silicon chip (M1 or newer) and macOS 15.1 or newer. The automation feature is in the Mac app, and it only works on the same Mac that runs Edits.
- The Instagram **Edits** app for Mac ([download](https://edits.instagram.com/desktop/)), signed in.
- [Claude Code](https://claude.com/claude-code) on a Claude Pro (or higher) plan.
- Homebrew (the standard Mac tool installer). Setup installs ffmpeg and whisper-cpp with it, and downloads an English speech model (about 470 MB by default; a quicker 150 MB option exists but is less accurate on names and streets). Speech-to-text runs on your Mac; nothing is uploaded.

## Install

In Claude Code:

```
/plugin marketplace add JPeoples5/edits-reel-kit
/plugin install reel-kit@edits-reel-kit
```

Claude Code asks for your **Edits access token** during install (see "First run").

## First run

1. In Edits, click your profile picture (top right), then **Automation**, and turn on **Enable automation server**. Copy the access token it shows. Treat it like a password: anyone who has it can edit your projects while the server is on.
2. Paste the token into the prompt Claude Code shows for the plugin. You can open that prompt again with `/plugin`, choose `reel-kit`, then Configure options (the menu wording may differ slightly; look for the plugin's settings or options). Then run `/reload-plugins`.
3. Type `/reel-kit:setup`. It checks your Mac, installs the helper tools, looks at which Edits tools are available, asks about the videos you make, and learns your style from 2 to 5 finished videos you like.

There are two ways to connect Claude to Edits, and you only need one. The token prompt in step 2 is the recommended way. The other way is the copy button in Edits: under "Connect an AI client", click copy next to Claude Code, paste that command into Terminal and press Return, then restart Claude Code. If you did both by accident, that is fine: Reel Kit finds whichever connection works. This video by TechPP shows the copy button way on screen: https://www.youtube.com/watch?v=q0RiV6UmsN8

## Light and Quality

Every edit is **Light** by default: Claude Sonnet at medium effort, scripts do the measuring, and one small helper (Haiku) checks the export. It is fast and gentle on a Pro plan.

Add the word `quality` (for example `/reel-kit:property-tour quality`) for the slower version. It adds an Opus planner that chooses takes and shots, and an Opus reviewer that looks at the finished video for pacing, hook, bad takes and caption readability, with up to one fix round. Quality uses noticeably more of your usage window. If Opus is refused or unavailable, Reel Kit says so in one line and runs Light.

## Folders

Edits can only open files inside your Movies folder, so everything lives there:

```
~/Movies/Reels/
  profile/    creator-profile.md, style-profile.md, edits-tools.md
  samples/    finished videos you like (style only)
  projects/YYYY-MM-DD-name/
    footage/  talking clips or voiceover
    broll/    cutaway shots
    work/     notes and plans written by the kit
    exports/  name-v1.mp4, name-v2.mp4 (never overwritten)
  .tools/     speech model and test clip
```

Your original clips are never changed or moved. The scripts only write under `work/` and `samples/.analysis/`.

## Updating

In Terminal, then restart Claude Code:

```
claude plugin marketplace update edits-reel-kit
claude plugin update reel-kit@edits-reel-kit
```

The plugin has no version number, so installs follow the latest commit. After an Edits app update, run `/reel-kit:setup reconnect` so the kit looks at the Edits tools again.

## Privacy

Everything stays on your Mac. The Edits connection is local (`127.0.0.1`, not the internet). The access token is stored by Claude Code as a secret setting; Reel Kit never prints it or writes it to a file. Video, audio and transcripts are processed by local tools. Claude itself sees the text reports and the contact-sheet images the scripts make (small grids of frames), not your full videos. Turn the automation server off in Edits when you are finished (profile picture, Automation, Enable automation server).

## Known limits

- **Music is always by hand.** Edits may not be able to download a music track for Claude (a public walkthrough reported that it could not), so add music by hand. In Edits: Audio, Royalty free, click a track to preview it, click the plus button.
- **The Edits tool list is undocumented and can change.** Reel Kit looks at the live tools during setup and writes a tool map. It never relies on remembered tool names. If Edits updates and something stops working, run `/reel-kit:setup reconnect`. Where a tool does not exist (for example duplicating a project or exporting), the kit says so and gives you the by-hand step.
- Real-estate wording checks are light flags only (phrases that describe who should live somewhere or the make-up of a neighborhood). They are not legal advice.
- Caption styles are matched to the closest style Edits offers. Exact fonts from another creator's video usually cannot be matched.

## Troubleshooting

| What you see | Try |
|---|---|
| No Edits tools appear | Is Edits open with Enable automation server on? Is the token current (regenerate in Edits, paste again in `/plugin`, Configure options, then `/reload-plugins`)? Restart Claude Code once. |
| "Tool errored twice" message | Reel Kit stops on purpose. Read what it says, fix the cause (often the server got turned off) and run the command again. |
| Edits cannot open a file | The file is outside `~/Movies`. Copy it into the project's `footage/` or `broll/` folder. |
| No transcript, "no transcription tool" | Run `/reel-kit:setup` (installs whisper-cpp and a speech model). Edits still work, using pauses to find lines. |
| `python3` or `xcode-select` message | Run `xcode-select --install` in Terminal, click Install, wait, then try again. |
| Words on the captions are misspelled | Tell Claude the right spelling; it fixes them in Edits and remembers names listed in your profile. |
| The export is missing | If Edits has no export tool, click Export in Edits and save to the project's `exports/` folder, then tell Claude. |
| You pasted your token into chat by mistake | Click regenerate in Edits (Automation) and use the new token in the plugin settings. |

## For the owner

- Local test on a Mac: see `TESTING.md`.
- Tests that run without Edits (the scripts, plan checks, fake transcriber): `tests/run_tests.sh` (needs python3 and ffmpeg).
- Skills are in `skills/`, helper agents in `agents/`, the shared craft rules in `references/editing-playbook.md`, scripts in `scripts/` (Python 3 standard library plus ffmpeg and whisper-cpp only).
