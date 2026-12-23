# TOR Course Video Contract

Course videos use a separate `tor_course_pipeline.py` renderer and the
`Render TOR course` workflow. The existing vertical reel renderer and workflow
remain unchanged. Episode files are flat in the Drive folder.

## Plan file

Provide `course-edit-plan.json`. The renderer also accepts `edit-plan.json` if
its top-level `format` is `"course"`. Plans use this shape:

```json
{
  "episode": "TOR-COURSE001-example",
  "format": "course",
  "resolution": [1920, 1080],
  "audio_mode": "gentle",
  "burn_subs": false,
  "graphic_fps": 12,
  "inputs": {
    "voice": "voice_enhanced.wav",
    "clips": [],
    "bgm": "BGM.mp3",
    "script": "script.txt"
  },
  "chapters": [{ "t": 0, "title": "Introduction" }],
  "timeline": [
    { "id": 1, "type": "graphic", "t0": 0, "t1": 10, "hero": "A clear idea" },
    { "id": 2, "type": "endcard", "t0": 10, "t1": 14.5 }
  ]
}
```

Output is 1920x1080 at 30 fps. Timeline times are seconds on the 30 fps grid,
contiguous from zero. `inputs.voice` is required. `inputs.clips` may be omitted
or empty for audio-only videos; a non-empty list enables video beats. `bgm`
defaults to `BGM.mp3`. Optional plan keys include `payoff_starts` for reel-mode
pause trimming and `chapters`, whose times are seconds on the rendered
post-cut timeline.

Beat types are `graphic`, `face`, `split`, `pip`, `intro`, `section_card`, and
`endcard`. `face`, `split`, and `pip` require a clip, either named as `clip` on
the beat or selected in order from `inputs.clips`. `clip_in` selects the source
offset in seconds. `split` places the speaker video beside the graphic; `pip`
places the speaker in a corner over the graphic. Built-in cards accept `title`
and `kicker`. `transition_in` supports `T2` (yellow slab) and `fade` (a 0.5-second
crossfade from the preceding beat).

## Audio modes and subtitles

`audio_mode` can be `off`, `gentle` (the course default), or `reel`.
`off` uses the voice without cutting. `gentle` (the default) only trims the
middle of silences longer than 2.5 seconds, preserving at least 1.5 seconds;
`reel` uses the reel pipeline's more aggressive silence tightening and optional
`payoff_starts`. Plan and subtitle times for `gentle` and `reel` are post-cut.
Workflow inputs can override the mode. Optional per-beat `sfx` entries use
the existing TOR SFX names and `BGM.mp3` (or `inputs.bgm`) is mixed when
present.

The pipeline always exports `<slug>.srt` for YouTube captions. It is generated
from `subs.json`, or from the timestamped file named by `inputs.script`.
`burn_subs` defaults to `false`; set it to `true` to also render captions into
the video. If `chapters` is present, `chapters.txt` is exported in YouTube
description format (`MM:SS Title`, or `H:MM:SS Title` after one hour).

## `scenes.py` and visual safe zone

For any `graphic`, `split`, or `pip` beat, the flat episode folder must contain
`scenes.py` with:

```python
def draw_graphic(t, beat, fonts):
    # Return an RGB PIL image sized exactly 1920x1080.
    ...
```

The renderer samples graphics at `graphic_fps` (default 12) and smoothly
interpolates them to the 30 fps output. `t` is the absolute post-cut timeline
time in seconds. `fonts` contains `black`, `bold`,
`subtitle`, and `italic` font paths resolved by `tor_fonts.py`. Scene code may
use `tor_draw.py`'s SVG, sprite, and cutout helpers. The renderer adds the TOR
logo and optional burned subtitles; do not duplicate them in scenes.

Keep primary graphic content inside the 1920x1080 safe zone **x 120..1800,
y 90..880**. The top-right logo and lower caption area are reserved. Use TOR
cream `#F5F3EE`, dark `#0E0E0E`, charcoal `#1A1A1A`, yellow `#FFD400`, red
`#E3120B`, an 80 px grid, and hard shadows.

## Workflow

Run **Actions > Render TOR course**, providing the Drive folder ID and episode
slug. The workflow reuses `GDRIVE_SA_JSON` and `GDRIVE_ROOT_FOLDER_ID`, pushes
the MP4, SRT, and optional chapters file to Drive, and retains the same
deliverables as a GitHub artifact for seven days.
