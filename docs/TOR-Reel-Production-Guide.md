# TOR Reel Production Guide (paste into the Project)

Purpose: produce short vertical reels for **Theory of Readability (TOR)** in the same style every time, starting from the creator's own face clips and voice. This file records what worked, the exact numbers, and the traps hit in the first build (the "logic / Eratosthenes" reel). **The brand kit (`TOR-Brand-Kit.zip`, especially `VIDEO-GENERATION-GUIDE.md`) is the source of truth for style. This file covers the workflow and lessons. If the two disagree, the brand kit wins.**

---

## 0. How to work with the creator

- He wants simple, natural language that does not sound like AI.
- Whenever Claude assumes something about him or his situation, it must say so ("I'm assuming...").
- Tone: cooperative and friendly. Substantive points are framed as "one thing you may want to watch...". He dislikes the phrase "push back". He wants real, substantive concerns raised, but not disagreement for its own sake.
- When the creator says "do what is best", decide, do it, and explain the decision in one or two lines.
- Ask at most one question, and only if it truly blocks the work.
- Final reply: short. Say what was made, what was assumed, and what to listen for. Do not over-explain.

## 0.5 Start of every new chat

All Project files are stored flat (no folders). **Run `bash setup.sh` first.** It finds the files (it searches `/mnt/project`, the uploads folder and a few others), rebuilds the folder layout the code expects under `/home/claude/brand`, installs the fonts, installs `skia-python` and `sherpa-onnx`, downloads the speech model if missing, and prints the font gate (Denton Test, Arial Black, Georgia). If it prints `MISSING: <file>`, ask the creator to upload that file in the chat.

Files in the Project: this guide; `VIDEO-GENERATION-GUIDE.md` and `VOXISH-MASTER.md` (brand source of truth); `tokens.json`, `tokens.css`, `components.html`; `tor.png`; the Denton Test `.otf` fonts; `qa_check.py`, `chunk_subtitles.py`; `edit-plan.template.json`, `script-format.md`; `sfx-MANIFEST.json`; code `lib.py`, `scenes.py`, `render.py`, `sfx.py`; and `example_words_t.json` / `example_subs_t.json` (sample data from the first reel, used only if no real data exists). `scenes.py` is specific to the logic reel and must be adapted for each new script. Per-reel files (face clips, voice, script, music) are uploaded in the chat, not stored in the Project.

## 1. Inputs to expect, and checks on arrival

| Input | Notes |
|---|---|
| Face clips (`VID_*.mp4`) and/or `merged.mp4` | Phone clips store 1920x1080 with rotation metadata -90, so the real picture is **1080x1920 portrait**. ffmpeg auto-rotates. Check with `ffprobe -show_entries stream_side_data=rotation`. |
| `merged-enhanced-v2.mp3` (or similar) | Enhanced voice. It matches `merged.mp4` in duration. Use it as the voice, not the camera audio. |
| Script or transcript with timestamps | **Do not trust the timestamps.** In the first build the pasted transcript was about 13 s shorter than the audio and had auto-corrected the creator's mistakes ("800" where he actually said 80,000). Always re-time from the audio itself (section 2). |
| `TOR-Brand-Kit.zip` | Contains `VIDEO-GENERATION-GUIDE.md`, `tokens.json`, `components.html`, `tor.png`, Denton Test fonts, `scripts/chunk_subtitles.py`, `scripts/qa_check.py`, `assets/sfx/MANIFEST.json` (no audio files inside). |
| Background music (optional) | Free or no-copyright track the creator supplies. |

**Upload failures happen.** If a zip or file is named but not in `/mnt/user-data/uploads`, say so plainly and ask for a re-upload. Do not guess the brand.

Every request: run `ffprobe` on everything first, then `ls /mnt/user-data/uploads`.

## 2. Getting reliable word timestamps (Claude cannot listen)

The sandbox has no Whisper. HuggingFace and most model hosts are blocked, but **GitHub release assets are allowed**.

```bash
pip install sherpa-onnx --break-system-packages
curl -L -o z.tar.bz2 https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-zipformer-gigaspeech-2023-12-12.tar.bz2
tar xjf z.tar.bz2       # about 310 MB, takes about 1 min
```

- Convert the audio to 16 kHz mono s16le raw. Decode in **25 s windows** with `OfflineRecognizer.from_transducer(... decoding_method='greedy_search')`. Use `result.tokens` and `result.timestamps`, and add the window offset.
- Accuracy is very good for his accent. Names get mangled ("Eratosthenes" becomes "ERATOSENUS"), so align to the known script, not the ASR text.
- **Token timestamps arrive up to about 0.3 to 0.4 s early on the first word after a pause.** Fix: run `ffmpeg -af silencedetect=noise=-35dB:d=0.1`. If a word start falls inside a silence, snap it to that silence's end. Then spread any words that collapsed onto the same instant across the span to the next reliable word, weighted by character count.
- Alignment: `difflib.SequenceMatcher` between script tokens and ASR tokens. Spoken forms for numbers are `2000` = two thousand, `1/50th` = one fiftieth, `40,000` = forty thousand. Interpolate unmatched words.
- `pocketsphinx` (pip, bundled model) is only good for rough boundaries. Do not use it for words.
- **Use ASR to verify edits too.** Transcribe the original at the cut spots to confirm what was actually said, then transcribe the final audio to confirm the cut reads cleanly. This was the only way to "listen".

## 3. Fixing speech mistakes (wrong number etc.)

1. Locate the bad span in the **original** audio using ASR plus a fine 20 ms RMS envelope. Find the dip between words.
2. Cut so both joins land in near-silence. Use 20 ms `afade` in and out at every join. Never cut mid-vowel.
3. Cut audio and video with the same boundaries (section 4).
4. Cover the visual jump with a graphic (for example a hero number) so the cut is never visible.
5. Re-run ASR on the result and confirm the sentence reads correctly. Tell the creator the exact timestamps that were cut so he can listen to those spots.
6. State what was left on purpose (for example "forty thousand kilometer" kept as he said it).

## 4. Tightening dead air (the guide requires it)

- Compute silences with `silencedetect` (-35 dB, 0.1 s). For each gap >0.35 s, keep about 0.16 s (0.20 s if the gap was >0.6 s) by removing the middle of the silence.
- **Keep longer pauses (0.30 to 0.55 s) before payoffs:** the second "Well", the second "Can we really", the closing question, "next time", "40,000", and the gap where the big hero number slams.
- **Snap every cut boundary to the 1/30 s grid** and cut video with `select='between(n,a,b-1)+...'` using **frame numbers**, then `setpts=N/30/TB`. Cut audio with `atrim` plus `afade` (12 ms) plus `concat`. Because both use the same frame-aligned boundaries, durations match exactly (verified: 84.4667 s on both).
- The first build went from 116 s to 84.5 s of speech this way, which fits the 30 to 90 s target.
- `select` with 50+ terms on 1080p takes about 2 min to encode (veryfast, crf 14). Do it once and reuse the face track file.

## 5. Face framing (face beats)

Source frame is 1080x1920. His eyes sit around y = 800 and his face centre around x = 450.

- Base framing: **scale 1.15**, with source point (450, 800) mapped to output (517, 640). Eyes land near y = 640, head top below y = 330, chin above y = 1250.
- Snap zoom (alternate on consecutive face beats): **scale 1.288**. Slow push on long beats: 1.15 to 1.196.
- Coverage maths (no black edges): the visible source window is x in [450 - 517/s, 450 + 563/s] and y in [800 - 640/s, 800 + 1280/s]. It stays inside 0..1080 and 0..1920 for s from 1.15 to 1.33.
- Face gets only: subtitles plus logo. No other overlays.

## 6. Rendering stack (what worked)

- **Skia** (`pip install skia-python --break-system-packages`) draws every frame. It is fast: about **0.1 s per frame**, so 2,613 frames is about 2.5 min on 1 CPU. Frame size is 1080x1920 at 30 fps.
- Pipe frames to ffmpeg: `surface.makeImageSnapshot().toarray(colorType=skia.kBGRA_8888_ColorType)` into `-f rawvideo -pix_fmt bgra`, then `libx264 -preset veryfast -crf 17 -pix_fmt yuv420p`.
- Face frames come from a second ffmpeg process: `-ss <start> -i face_cut.mp4 -f rawvideo -pix_fmt rgba -`. Build the skia Image with `Image.fromarray(..., colorType=kRGBA_8888_ColorType)`.
- **A bash call is killed after 300 s and background jobs die when the call returns.** Render in 2 chunks (frame ranges), concat with `-f concat -c copy`, then mux audio.
- Quantise animation time to 12 fps (`round(t*12)/12`). Draw subtitles with real time.
- Do not attempt a Chromium or HTML renderer. Skia was faster and fully controllable on 1 CPU.
- Keep the build as modules: `lib.py` (primitives), `scenes.py` (timeline), `render.py` (loop), `sfx.py` (audio).

### Fonts

- **Denton Test** (Black 900 and Bold 700) is installed from the kit. It **lacks these glyphs:** `/ = + -> <-> % bullet`. Avoid them. A question mark is drawn with the serif font in bold. Multiplication sign `×`, comma, period and digits are present.
- Subtitles should be **Arial Black** and glosses **Georgia Italic**. **Neither is installed in the sandbox.** The brand guide says to stop rather than silently substitute. In the first build the creator allowed stand-ins, so **Archivo Black** and **Gelasio** were used, clearly labelled as a preview. Real fonts can be swapped via three path constants at the top of `lib.py`. Ask once per Project whether the stand-ins are acceptable. Mention it in the delivery note.
- Stand-in file paths in the sandbox: `/usr/share/fonts/truetype/google-fonts/ofl/archivoblack/ArchivoBlack-Regular.ttf` and `.../gelasio/Gelasio-Italic[wght].ttf`.

## 6.5 Visual Research & Illustration Protocol (No Lazy Boxes!)

1. **Online Image Search First:** Before writing any `GRAPHIC` beat, list every concrete noun, object, place, person, brand/UI, mechanism, or historical event in the script. Run online image searches (`image_agent:fetch_images` / `google:search`) to study real visual references (proportions, silhouette, recognizable parts, colors).
2. **Draw vs. Real Image Decision Rule:**
   - **Draw with `tor_draw.py` (`render_svg` / `render_svg_layers` + `draw_sprite`)** when the beat needs a stylized editorial object, map, anatomy/mechanism, landmark, or multi-step animated reveal. Build multi-layer `<svg>`s based on the real reference's proportions and `tokens.json` colors (`#1A1A1A`, `#FFFDF7`, `#FFD400`, `#E3120B`), and animate each `<g id="...">` layer sequentially!
   - **Add the Real Image with Reference (`draw_referenced_cutout`)** when an authentic photograph, news headline, artwork, or screenshot is more suited than a drawing. Frame it in a Vox paper cutout (`halftone=True` optional) with `source_ref="Source: <Origin> (Educational / Fair Use)"` at the bottom of the card. *(Because the VM shell has no outbound internet, if a newly found web photo is not yet in `UPLOADS/` or Drive, either share the image with the user to upload/drop in Drive, or illustrate it faithfully in SVG from the online reference.)*
3. **Banned:** Never represent a concrete thing (e.g. a server, brain, court, camera, satellite, building) as a plain rectangle with a keyword inside it. Boxes and plates are strictly for text emphasis, labels, and premise chains.

## 7. Style rules actually applied (from the brand guide)

- Canvas cream `#F5F3EE` with an 80 px grid. Charcoal `#1A1A1A`, yellow `#FFD400`, red `#E3120B` (accent for wrong, strike and untested only), paper `#FFFDF7`.
- Cards: 4 px charcoal border, **hard 8 px offset shadow, no blur**. Plates: yellow or red with a hard shadow. Text uppercase Denton Black, tracking about -1 to -4.
- Safe zones: kicker at (90, 240). Logo 110 px at (820, 240) on every scene except the end card. Content lives in y 330 to 1220. **Subtitles sit at y 1316 to 1400** (black plate, Arial Black 48, tracking -1, one yellow emphasis word in about 1 of 3 chunks). Right edge x > 930 is reserved for platform buttons.
- Text budget: at most about 7 words visible, labels at most 3 words, hero at most 2 words. Do not restate the subtitle. Dim older elements to 0.4 when a new one enters.
- Rhythm: face hook 3 s, graphic beat 3 to 12 s with 2 to 4 sub-beats, face beat 1 to 3 s at questions and section turns, never more than about 25 s of continuous graphics, **last 0.5 s of every graphic scene static**.
- Transitions: T1 hard cut; T2 yellow slab wipe (4 frames cover, 4 frames reveal; at most once per 15 s; hook exit, a new section, and into the end card); T4 split card for a section opener (top yellow, bottom charcoal, 2 words each).
- Sections get a kicker (1 to 3 words) that stays constant until the section changes.
- End card: 2.5 s, yellow, logo 330 px, "THEORY OF READABILITY", rule, "Follow for more".
- **Hide jump cuts behind graphics.** Plan graphic beats over every cut.

### Component patterns that worked

- Premise chain: two cards joined by a hand-drawn arrow, rows stacked (rows at y 410 / 600 / 880, card height 150).
- Highlight bar plus plate for "reasons" versus "conclusion". Red hand-drawn strike plus a red NO plate for a wrong conclusion.
- Term plus known-unknown cards for a definition. A hero number slam plus unit plate for numbers. An equation row plus a stamped result plate for maths.
- Numbered cards (1, 2, 3) for a list of premises.
- Schematic diagrams drawn from primitives: Earth disc, sun, obelisks on a ground arc (parallel yellow rays), angle wedge. Collage cutouts (penguin, cat, parrot) with a paper outline and a hard shadow.
- Hand-drawn strokes: jittered polylines with a deterministic noise function, drawn partially with `PathMeasure.getSegment`.

## 8. Sound effects (non-generic, procedural)

The kit's `MANIFEST.json` lists sound names but **ships no audio files**. The creator said: add sounds yourself, **not generic ones**. Built from noise textures, no stock beeps or whooshes:

- `paper_tick`: band-passed noise (1.8 to 7 kHz) with a 6 ms decay plus a short low tap. Level -17 dB relative to the voice peak.
- `soft_thud`: sine with a pitch drop (48 Hz plus 55 Hz decaying), low-passed noise transient. -9 dB. Used on hero numbers.
- `marker_swipe`: noise band 1.2 to 3.6 kHz, slow attack, felt grain. -19 dB. Used on highlight bars.
- `pencil_scratch`: three high-passed (>3.2 kHz) noise bursts with random grain amplitude. -19 dB. Used on strikes and arrows.
- `slab_swipe`: 0.7 to 6.5 kHz noise with sparse crackle, 0.34 s. -11 dB.
- `stamp_hit`: mid noise slap plus a 95 Hz thump. -10 dB. Used on plates and the end card.

Placement: **start each cue 0.03 to 0.05 s before its element**. No sound during face beats, except the slab. About 60 cues in 87 s was the upper end. Do not stack cues on every row.
Collect cues by calling each scene function once and de-duplicating the list. Scenes record cues as they run.

## 9. Audio mastering (the QA gate is strict)

Targets (from `qa_check.py`): loudness **-14 LUFS +/-1.5**, true peak **<= -1.0 dBTP**.

Chain that passed (voice plus SFX only):
1. `acompressor=threshold=-20dB:ratio=3:attack=4:release=90:makeup=3`
2. Two-pass `loudnorm` (measure first, apply with `measured_*` and `linear=true`)
3. `volume=+2.4dB`, then `alimiter=limit=0.72:attack=3:release=60:level=false`

Lessons:
- A single-pass `loudnorm` undershoots (-16.6 LUFS in the first try).
- **AAC encoding adds about +1 to 1.5 dB true-peak overshoot.** A limiter ceiling of 0.72 (about -2.8 dBFS) gave -1.4 dBTP after AAC. 0.80 gave -0.7 and failed.
- Remux the video with `-c:v copy` when only the audio changes.

### Background music (v2 recipe)

- Trim to the video length. Fade in 1.6 s, fade out about 2 s at the very end (hold the music through the end card).
- Gain about -7 dB before mixing (a track at -19.4 LUFS ends up about 17 dB under the voice).
- **Duck it under speech:** `sidechaincompress=threshold=0.012:ratio=7:attack=25:release=450` with the voice and SFX mix as the sidechain input. Convert the voice to stereo first.
- Combine with `amix=inputs=2:weights='1 1':normalize=0`, then do the two-pass loudnorm plus limiter (the music mix needed +1.8 dB, not +2.4).
- Check levels with `ebur128` on slices: speech sections about -13.5 LUFS, end card about -26 LUFS.
- Keep the voice+SFX stem and the music separate so the music can be re-balanced without re-rendering video.
- Only use music the creator says is free. Mention the track name in the delivery note.

## 10. QA before delivery

1. Render 4 to 6 test PNGs of key beats and view them before the full render (this caught: text colliding with a "?", a check mark over text, a split-card number under the logo, an empty gap after cards exited).
2. Print the schedule: for each graphic scene, the start, end, and any cue in the last 0.45 s.
3. `python3 brand/scripts/qa_check.py final.mp4 --sheet qa_sheet.jpg`. It must PASS. Bitrate under 8 Mbps is a soft warning only (flat graphics encode small). The last tile of the contact sheet can be black padding, not a black frame.
4. Transcribe the final audio with the ASR from section 2 and read it end to end.
5. View the contact sheet. Check face rhythm, safe zones and text budget by eye.

## 11. Delivery

- Files to `/mnt/user-data/outputs`, then `present_files`. Typical set: the reel MP4(s), and a zip of the build scripts (`lib.py`, `scenes.py`, `render.py`, `sfx.py`, `words_t.json`, `subs_t.json`, `cutmap.json`, `tor.png`) so another machine with the real fonts can re-render.
- Naming used: `TOR_reel_motion_graphics.mp4` (no music) and `TOR_reel_motion_graphics_v2_music.mp4`.
- The final message states: what was cut and where (timestamps), pacing changes, fonts used, SFX nature, assumptions (for example "schematic Earth, exaggerated Alexandria tilt"), and what to listen for.

## 12. Per-reel checklist (copy for each new video)

- [ ] ffprobe all files; confirm portrait and durations; confirm brand zip and music arrived
- [ ] Script text and any known speech mistakes (ask for these only if missing)
- [ ] Re-time from audio with ASR; snap to silences; align to script
- [ ] Apply requested cuts in silence; verify with ASR
- [ ] Tighten dead air; keep payoff pauses; frame-quantised cuts for audio and video
- [ ] Plan the schedule: hook face, slab, graphic beats, face beats, T4, end card; hide cuts behind graphics
- [ ] Subtitle chunks (min hold 0.5 s, max 26 characters), emphasis word in about 1 of 3
- [ ] Test frames, then full render in chunks
- [ ] SFX synth plus mix; music ducked (if provided); two-pass loudnorm plus limiter
- [ ] qa_check PASS; final ASR read-through; contact sheet check
- [ ] Deliver, with the assumptions and listen-for list

## 13. Known open items

- Real **Arial Black** and **Georgia** are not available in the sandbox. Renders use stand-ins unless the creator re-renders locally with the real files.
- The kit's SFX manifest has no audio files. Cues are synthesised.
- The sandbox cannot play audio. All audio checks are by ASR and loudness measurement, so always tell the creator exactly which moments to listen to.
