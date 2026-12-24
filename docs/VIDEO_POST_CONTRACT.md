# TOR Video Post Contract (4:5)

Video posts use `render_video_post.py` and the separate **Render TOR video
post** workflow. This format is independent of the reel, course, and photo-post
renderers. Keep the episode files flat in one Google Drive folder.

## `video_post_spec.json`

Start from [`templates/video-post-spec.template.json`](../templates/video-post-spec.template.json).
The spec names the video and describes the static header, optional captions,
audio, crop, and comment card:

```json
{
  "slug": "TOR-POST001-example",
  "resolution": [1080, 1350],
  "fps": 30,
  "header_height": 390,
  "category": ["READABILITY"],
  "headline_lines": ["A natural headline", "with a clear second line"],
  "highlight_phrases": ["natural headline"],
  "source_line": "Source: Example | Video: Example",
  "input_video": "input.mp4",
  "start_sec": null,
  "end_sec": null,
  "crop_mode": "cover",
  "crop_x": 0.5,
  "crop_y": 0.5,
  "logo": "tor.png",
  "burn_subs": false,
  "subs_file": "subs.json",
  "audio_mode": "source",
  "volume": 1.0
}
```

`input_video`, optional `voice_file`, optional `bgm`, and `subs_file` refer to
files in the episode folder. A `null` trim endpoint leaves that end untrimmed.
`crop_mode` is `cover` (default; `crop_x` and `crop_y` are focal anchors from
0.0 to 1.0) or `contain` (dark letterbox). Audio can be `source` (default),
`mute`, or `voice` (requires `voice_file`). `volume` is a non-negative
multiplier; optional `bgm` names a music file mixed under the selected audio.

Output is 1080x1350 at 30 fps, H.264 `yuv420p`, with AAC audio at 48 kHz stereo
when audio is enabled.

## Layout

The top dark band defaults to 390 px (about 29% of the 1350 px canvas). It
contains a compact left-aligned category row, natural left-aligned headline
lines, and a source line directly below. Highlights wrap only the exact
substrings in `highlight_phrases`; headline lines are never justified or
stretched to fill their width. The video fills the area below the header with
a seamless dark-to-video edge and no divider bar. The TOR logo sits at the
bottom-left with a 48 px safe margin.

Use `DentonTest-Black-900.otf` for the headline. Denton Test lacks some
punctuation and symbols (including `/`, `=`, `+`, `%`, and arrows); use a
clean sans-serif for those glyphs rather than leaving blanks or substituting
unreadable marks. Keep the category and source line in sans-serif.

## Subtitles

`subs.json` uses `[[start, end, "text"], ...]` times in seconds relative to the
rendered clip. Subtitles default to off (`burn_subs: false`) because uploaded
clips may already contain captions. Set `burn_subs` to `true` in the spec or
use the workflow override to burn short, bottom-center yellow phrases with a
dark outline. Captions are offset from the left logo safe area. If the subtitle
file exists, `<slug>.srt` is exported whether or not captions are burned.

## Optional comment card

An optional `comment_card` object adds `<slug>-comment-card.png`, a 2160x2160
dark reading card with exactly two left-aligned paragraphs, a bottom-left
source line, and a small bottom-right TOR logo:

```json
"comment_card": {
  "paragraphs": ["First paragraph.", "Second paragraph."],
  "source_line": "Source: Example"
}
```

Run **Actions > Render TOR video post** with the Drive folder ID and slug.
The workflow uses the existing `GDRIVE_SA_JSON` service-account secret and
Drive sync, uploads the MP4 and any optional outputs back to the folder, and
keeps a GitHub Actions artifact for seven days.
