# Profile file templates (setup writes these; keep the headings so other skills can read them)

Write plain, short entries. Leave a field as "unknown" rather than guessing. Never write the Edits token anywhere.

## `~/Movies/Reels/profile/creator-profile.md`

```
# Creator profile
Updated: YYYY-MM-DD
## Who
- Name / what she makes / who it is for:
- Formats she makes: property tours | talk-to-camera | montage
## How she shoots
- Talking for property videos: separate voiceover | on camera | live while filming | varies
- Phone or camera, usual orientation (vertical / horizontal / mixed):
- Typical raw clip lengths:
## Defaults
- Target length: property tour __ s, talking __ s, montage __ s
- Captions: always | sometimes (when: ) | never
- Title habits (address on screen? hook line? neighborhood?):
- Safe zones: top 12%, bottom 20% (default; change here)
- Default run weight: Light (Quality only when she asks)
## Never show or say
- (lockbox codes, alarm panels, personal mail, family photos, license plates, other people's faces, ...)
## Spellings to keep exact
- Neighborhoods, streets, brokerage name, her name, team name:
## Notes
```

## `~/Movies/Reels/profile/style-profile.md`

```
# Style profile
Updated: YYYY-MM-DD   Based on: <sample names> (style only; no wording, music or footage is copied)
Confidence: low | medium | high, and why (how many samples, how clear)
## Pacing (measured by script)
- Typical shot length (median, range) / cuts per 10 s / opening shot length / total length
- Speech vs music / loudness (LUFS)
## Captions (read from the sheets)
- Case, weight, font feel (sans, serif, script), fill and outline or background colors (hex), words on screen at once, lines,
  vertical position (% of height), highlight-word behavior, animation
- Closest Edits caption style: <name from the tool map> ; what cannot be matched:
## Titles
- Where, how long, size, font feel, colors, animation
## Do
- (things the samples do that she likes)
## Avoid
```

## `~/Movies/Reels/profile/edits-tools.md`

```
# Edits tool map
Discovered: YYYY-MM-DD   Edits version (if shown): 
Connection prefix in use: mcp__plugin_reel-kit_edits__ | mcp__edits__ | other
Units for times: seconds | frames | milliseconds   File paths: full path | other
Re-run discovery after an Edits update.

| Capability | Tool name | Key parameters | Worked in smoke test? | Fallback if missing |
|---|---|---|---|---|
| project: create / open / list | | | | she creates it by hand |
| import media | | | | she drags files in |
| timeline: place / trim / split / move | | | | |
| timeline: read state | | | | render frames and look |
| text / title | | | | she adds a title by hand |
| captions: generate | | | | use text items from the transcript, or she taps Captions |
| captions: style | | | | |
| audio: voiceover / volume / mute | | | | |
| transitions / filters | | | | skip |
| render a frame | | | | ask her to screenshot |
| export | | | | she clicks Export |
| duplicate project | | | | ask before changing in place |

## Smoke test
- Date, result per step (project, import, trim, title, render frame), anything surprising.
## Missing capabilities and how each edit skill will cope
## Notes (quirks seen: required parameter order, units, limits)
```
