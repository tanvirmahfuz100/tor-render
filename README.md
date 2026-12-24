# TOR render

Keep this repository **private**. Run: Actions > Render TOR reel > Run workflow.

## Episode folder on Drive (flat, no subfolders)

- `edit-plan.json` (see `templates/edit-plan.template.json`)
- the clips and voice file named in `inputs`
- the timestamp script named in `inputs.script`, or `subs.json` (post-cut times)
- `scenes.py`, needed if any beat is `graphic`
- optional: `BGM.mp3`, `display-black.otf`, `display-bold.otf`, `subtitle.ttf`, `serif-italic.ttf`

## edit-plan.json

`timeline` times are on the post-cut timeline, contiguous from 0, ending with an `endcard` beat
that starts at or after the end of speech. Clips joined in order must be in sync with the voice.
Optional keys: `face_center` (default `[450, 800]`), `payoff_starts`, per-beat `framing`,
`transition_in: "T2"`, `sfx: [{"t": 4.4, "id": "soft_thud"}]`.

## scenes.py

    def draw_graphic(t, beat, fonts):  # returns a 1080x1920 PIL image
        ...

`t` is stepped to 12 per second; `fonts` has `black`, `bold`, `subtitle`, `italic` paths.
The renderer adds logo, subtitles, T2 wipe and end card.

**`scenes.py` is code that runs on the GitHub runner.** Only give edit access to the Drive
folder to people you trust with the repo.

## Fonts

Without supplied fonts, DejaVu stand-ins are used and a warning is printed. Override with
`TOR_FONT_BLACK`, `TOR_FONT_BOLD`, `TOR_FONT_SUBTITLE`, `TOR_FONT_ITALIC`, or add the files
to the episode folder. The guides ask for the real brand fonts before publishing.

## Drive storage

A service account cannot own new files in a personal My Drive. Use a Shared Drive, or upload
empty placeholders named `<slug>.mp4`, `edit-plan.json` (already there) and `subs.json` so the
workflow only updates files you own. Rendered files are also kept as a GitHub artifact for 7 days.

AI agents: read `GEMINI.md` before making episode files.

## Course Videos (16:9)

Full-form YouTube course videos use the separate `Render TOR course` workflow
and `tor_course_pipeline.py`; the reel workflow stays vertical and unchanged.
See the [course video contract](docs/COURSE_CONTRACT.md) for the plan schema,
audio modes, scene contract, captions, and chapters.

## Video Posts (4:5)

4:5 social video posts use the separate `Render TOR video post` workflow and
`render_video_post.py`. See the [video post contract](docs/VIDEO_POST_CONTRACT.md)
for the spec, header layout, subtitles, and optional comment card.
