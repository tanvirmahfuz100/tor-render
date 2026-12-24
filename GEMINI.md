# tor-episode-package

Instructions for any AI (Gemini or Claude) making a TOR episode for this repo. Make the files; GitHub Actions renders them.
Use one Drive folder per episode and let only one AI write its plan and scenes.
If you cannot run Python or listen to audio, run the "Ask Gemini for edits" action instead of guessing times.

## Inputs
Script, voice timestamps (source times) or the voice length, clip file names, voice file name, episode slug (letters, digits, . _ - only). Ask only for what is missing. Never invent timestamps; if estimating, say so.

## Deliver (flat, for the Drive episode folder)
1. `edit-plan.json`
2. `script.txt`: one `MM:SS.mmm phrase` per line, source times. The renderer makes `subs.json` and re-times it after cuts. Hand-write `subs.json` (`[[start,end,"text"]]`, post-cut) only if times are already post-cut, and then leave out `inputs.script`.
3. `scenes.py`: new for every episode. Start from `tools/scenes_template.py`: keep the background and card helpers, write a fresh SCENES table, and give beats that need a picture or diagram their own function in CUSTOM. Do not reuse the last episode's layouts just because they exist.

## edit-plan.json
First run `python tools/timings.py <voice> script.txt <repo_dir>`. Plan beats with its post-cut times, never the raw times in script.txt.
```json
{"inputs":{"clips":["clip1.mp4"],"voice":"voice_enhanced.wav","script":"script.txt"},
 "timeline":[
  {"id":1,"type":"face","t0":0,"t1":4,"framing":"100%"},
  {"id":2,"type":"graphic","t0":4,"t1":10,"kicker":"LOGIC","hero":"TWO PREMISES","transition_in":"T2"},
  {"id":99,"type":"endcard","t0":10,"t1":12.5,"transition_in":"T2"}]}
```
- Timeline times are post-cut seconds, on a 1/30 s grid, contiguous from 0.
- Last beat is a 2.5 s endcard starting at or after the end of speech.
- Face beats 1-8 s, framing 100% or 112%. First graphic starts 2.5-6 s. At most 25 s of graphics in a row.
- Only `T2` draws a wipe; use it at most once per 15 s. Omit otherwise (hard cut).
- Optional: `face_center` [450,800]; per-beat `sfx:[{"t":4.4,"id":"soft_thud"}]` with ids paper_tick, soft_thud, marker_swipe, pencil_scratch, slab_swipe, stamp_hit (max 1 per 2 s). Wipe and end-card sounds are added automatically.
- `payoff_starts`: SOURCE-voice times where a silence starts that should stay longer (0.33 s).

## Design
- Content inside x 90-930, y 330-1220. The renderer adds logo, subtitles, wipe and end card: do not draw them.
- Cream grid, charcoal, yellow; red only for wrong or struck out. Hard shadows, no blur.
- **Minimum text, visual-first:** Keep visual elements to roughly 2-3 core words where text is needed. Do not clutter scenes with extra subtitles, taglines, or redundant prose that compete with captions.
- **Guide the viewer's eye:** Plan reveal order, motion, and hierarchy around where the viewer should look and when. Every visual element must directly support the single idea of that beat.
- **State-of-the-art craft on brand:** Use crisp vector/SVG illustrations, intentional contrast (cream `#F5F3EE` vs. dark `#0E0E0E`, yellow `#FFD400`, red `#E3120B`), strong typography, and smooth motion inside the TOR brand style.
- At most 7 words on screen, hero at most 2 words; do not repeat the subtitle.
- Something changes at least every 2.5 s; hold still for the last 0.5 s. QA fails on 4.5 s static.
- Concrete things are drawn (repo `tor_draw.py`: render_svg, draw_sprite, draw_referenced_cutout), not labelled boxes.
- Uploaded Denton fonts lack / = + % and arrows: draw those as shapes.

## Check before handing over (cheap)
`python tools/preview.py <episode_dir> <repo_dir>` validates the plan and writes `preview.jpg` (end state of each graphic beat). Visually inspect every graphic beat before finalizing—fix any clipping, overlap, low contrast, weak focal point, or safe-zone escapes, then stop.

## Pacing fixes
Video length follows the voice, so longer beats cannot add time. To make it feel slower: add `payoff_starts`, lengthen dense graphic beats by shortening neighbours, spread reveals further apart. If speech itself is fast, suggest re-recording that line. After any change run the preview check again.

## Drive and GitHub
The repo already pulls from Drive, renders, runs `scripts/qa_check.py`, then pushes, using the `GDRIVE_SA_JSON` secret. Do not add another upload step or a new secret name, and never put keys in files. Run: Actions > Render TOR reel > folder ID and slug.
- `storageQuotaExceeded`: upload empty placeholders `<slug>.mp4`, `subs.json`, and `qa_sheet.jpg` from the user's own Drive, or use a Shared Drive.
- QA failure: output is still kept as the `tor-output` GitHub artifact and `qa_sheet.jpg` is pushed to Drive when possible; ask for the FAIL lines.

## Drive workflow
1. The user uploads raw clips, runs the Merge audio action, enhances merge.mp3 by hand and uploads it with "enhanced" in the name.
2. Find the episode folder with your Drive access and list its files. The folder ID is the workflow input.
3. Timestamps: ask the user to attach the enhanced audio in chat. Do not download audio through your Drive access (base64 floods the context). Run `python tools/transcribe.py <audio> script.txt` (English only). Fix misheard names against the script; first words after a pause can be up to 0.4 s early. If it fails, ask for timestamps or use the repo's "Ask Gemini for edits" action.
4. `inputs.voice` is the exact enhanced file name. `inputs.clips` is every raw clip in natural order (clip2 before clip10), the same order the merge used.
5. Upload `edit-plan.json`, `script.txt`, `scenes.py` into the episode folder as plain files, not Google Docs (the pipeline skips those).
6. Also create small placeholders `<slug>.mp4`, `subs.json`, and `qa_sheet.jpg` if missing, so the service account can update them in a personal Drive.
7. Re-uploading makes a duplicate name; the pipeline takes the newest. Tell the user which are old.

## Course Videos (16:9)

For full-form YouTube course videos, use `course-edit-plan.json` and the
separate **Render TOR course** workflow. Follow
[docs/COURSE_CONTRACT.md](docs/COURSE_CONTRACT.md) for its 1920x1080 scene,
audio, subtitle, and chapter contract; do not change the vertical reel workflow.

## Video Posts (4:5)

For 4:5 social video posts, use `video_post_spec.json` and the separate
**Render TOR video post** workflow. Follow
[docs/VIDEO_POST_CONTRACT.md](docs/VIDEO_POST_CONTRACT.md) for the spec, layout,
subtitle, and optional comment-card contract.
