---
name: help
description: "One-screen guide to Reel Kit: what each command does, where files live, Light versus Quality, how to add music by hand, how to update the plugin, and how to turn the Edits automation off."
when_to_use: "Use when she asks what the kit can do, how to use it, what a command is, where her files are, or how to update or turn things off."
model: sonnet
effort: low
allowed-tools: Read Glob
---

Show this guide as it is, in plain words, in one reply. Do not start any edit. If she is missing profile files (check `~/Movies/Reels/profile/` with Glob), add one line at the end: "Run /reel-kit:setup first." If something in the guide does not fit what she asks, answer briefly after it.

**Reel Kit: edit Reels in Instagram Edits with Claude**

| Type this | What it does |
|---|---|
| `/reel-kit:setup` | First-time setup. Checks your Mac, installs helper tools, connects Edits, learns your style from sample videos. Run `/reel-kit:setup update-style` to add or change samples. |
| `/reel-kit:property-tour` | Home video: your clips of the property with your voice over them. Cleans up the talking, places shots room by room, adds a title and captions, exports. |
| `/reel-kit:talking-video` | Talk-to-camera video. Picks the best take of each line, cuts pauses and repeats, adds captions and an optional hook title. |
| `/reel-kit:montage` | Short clips with little talking. Picks the best moment of each clip and can cut to the beat if you give a tempo. |
| `/reel-kit:captions` | Add or restyle captions. "Match the captions in this video" learns the look of a video you like. |
| `/reel-kit:revise` | Small changes to the last edit ("cut the second line", "swap the kitchen shot"). |
| `/reel-kit:help` | This screen. |

**Light or Quality.** Every edit is Light by default: fast and gentle on your Claude usage. Add the word `quality` (for example `/reel-kit:property-tour quality`) for a slower, more careful pass with a second set of eyes. Quality uses noticeably more of your usage window. If it is not available on your plan, the kit says so and uses Light.

**Where things are** (everything stays on your Mac, in your Movies folder, because Edits can only open files there)
- `~/Movies/Reels/projects/<date-name>/` holds `footage/` (your talking clips or voiceover), `broll/` (cutaway shots), `work/` (the kit's notes) and `exports/` (finished videos: `name-v1.mp4`, `-v2`, never overwritten).
- `~/Movies/Reels/profile/` holds what the kit knows about you and your style. `~/Movies/Reels/samples/` holds videos you like.
- Every edit also leaves an editable project inside Edits.

**Music is by hand.** In Edits: Audio, Royalty free, click a track to preview it, click the plus button to add it.

**Turning automation off.** When you are finished: in Edits click your profile picture (top right), Automation, turn off Enable automation server. Turn it on again when you want Claude to edit. If you ever think someone saw your access token, click regenerate there and paste the new one in `/plugin` (reel-kit, Configure options).

**Updating the kit.** Type `/plugin marketplace update edits-reel-kit`, then `/reload-plugins`. After an Edits app update, run `/reel-kit:setup reconnect` so the kit looks at the Edits tools again.

**Stuck?** Say what you were doing and what you saw. The kit stops after two failed tries instead of guessing.
