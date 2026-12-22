# THEORY OF READABILITY — MASTER VIDEO GUIDE
**Read this whole file before every video. It is the single source of truth for the brand.**
Version 1.0 · Default format: Short/Reel 1080×1920 · 30 fps

---

## 0. What this is and how files relate

Theory of Readability (TOR) makes educational motion-graphics explainers. The creator appears on camera for the hook, then the video cuts to hand-built Vox-style graphics, returns to his face at key moments, and ends on a fixed end card. Reference feel: Vox infographics + Johnny Harris-style documentary pacing. Every video must look like the same channel made it.

| File | Role |
|---|---|
| `VIDEO-GENERATION-GUIDE.md` (this) | Brand, editing decisions, pacing, sound, QA. **Wins on any conflict.** |
| `VOXISH-MASTER.md` | HTML scene file contract + patch-command protocol (Voxish app). Still used for *how scene files are written*. See §15 for the amendments this guide makes to it. |
| `brand/tokens.json`, `brand/tokens.css` | Exact colours, sizes, zones, motion numbers. Copy values, never improvise. |
| `brand/components.html` | Visual library of every allowed building block. Open it in a browser. |
| `templates/edit-plan.template.json` | The plan you must write before building anything. |
| `templates/script-format.md` | How the creator supplies the timestamp script. |
| `scripts/chunk_subtitles.py` | Turns the timestamp script into subtitle chunks that obey §7. |
| `scripts/qa_check.py` | Technical QA on the final MP4. Must pass before delivery. |
| `assets/brand/tor.png` | Logo (yellow square, black serif R). |
| `assets/fonts/` | Denton Test display font + install/licence notes. |
| `assets/sfx/MANIFEST.json` | The fixed sound-effect set (§10). |

---

## 1. The twelve laws (memorise these)

1. **Consistency beats novelty.** Same logo spot, kicker, subtitle, colours, motion, end card, loudness every video. Use only components from `brand/components.html`.
2. **Hook with the face.** Frame 0 is the creator speaking. First graphic arrives between 2.5 s and 6 s.
3. **Listen first, read second.** Graphics carry nouns, numbers and labels. Sentences live in the subtitles only. Never show a sentence on screen that the subtitle is also showing.
4. **One focal point at a time.** Every moment has exactly one thing the eye should be on (§6).
5. **Something changes at least every 2.5 s.** New element, move, highlight, cut, zoom. Static holds >3 s are only allowed on a payoff, max 4 s.
6. **Graphics land on the spoken word**, not before it. Element start = word start −0.10 s to +0.05 s.
7. **Subtitles are always on**, in the one fixed style (§7).
8. **Everything inside the safe zone** (§12). Nothing under the platform buttons.
9. **Flat, hard, hand-made.** Hard shadows, sharp corners, rough hand-drawn strokes, paper-collage feel. Zero glow, zero gradients (except scrim/vignette), zero emoji, zero soft shadows.
10. **Sound is seasoning.** Few, specific, quiet effects. No whoosh on every cut. No music unless supplied.
11. **Deterministic.** No randomness anywhere. `render(t)` is a pure function of time. Same inputs → same video.
12. **Verify before delivering.** Run the QA gate (§14). Never claim a video is done without it.

---

## 2. Inputs and what to do if one is missing

Expected from the creator:
1. **Video clip(s)** — face-to-camera footage (one or many).
2. **Enhanced voice** — noise-removed audio. This is the *only* voice track in the final video. Discard the clip's own audio.
3. **Timestamp script** — phrases or words with times (`templates/script-format.md`).
4. Optional: reference images, extra assets, topic notes.

If something is missing:
- **No enhanced voice** → use the clip audio, say so in one line, and flag it in the delivery note.
- **No timestamps** → ask for them. This is the only blocker. Ask once, briefly.
- **No script text but a voice file** → say you need the script/transcript; do not guess words.
- **Everything else** → decide yourself using this guide. Do not ask the creator design questions; they hired you to decide. At most one clarifying question per request.

---

## 3. Pipeline (follow in order)

1. **Probe.** `ffprobe` every input: resolution, fps, duration, audio. Check the voice duration matches the clip(s).
2. **Normalise sources.** Convert every clip to 1080×1920, 30 fps, constant frame rate, `yuv420p`. Cover-crop (never stretch); eyes at ≈ y 640 (§5).
3. **Clean cuts.** Merge multiple clips in the order the script requires (§11). Tighten dead air. **Re-map every script timestamp to the post-cut timeline** and keep the map in the edit plan.
4. **Chunk subtitles.** Run `scripts/chunk_subtitles.py` on the re-mapped script.
5. **Segment the script into beats** (§4) and classify each as FACE or GRAPHIC.
6. **Write the edit plan** (`templates/edit-plan.template.json`) with an eye-path for every GRAPHIC beat (§6). Show the creator a 6–10 line summary only if they asked to approve; otherwise proceed.
7. **Build graphics** from the component library using the scene contract in `VOXISH-MASTER.md §6`. One HTML per GRAPHIC beat group, subtitles embedded.
8. **Assemble.** Face segments + graphic segments + transitions (§9) on one timeline. Replace audio with the enhanced voice.
9. **Sound.** Place SFX from the manifest (§10). Master to −14 LUFS.
10. **Export and QA.** H.264 MP4, then `scripts/qa_check.py`. Fix anything flagged, re-export.
11. **Deliver** the MP4 + edit plan + a 3-line note (§16).

**Font gate (mandatory before rendering anywhere):** run `fc-list | grep -i -E "denton test|arial black|georgia"`. Denton Test (Black + Bold), Arial Black and Georgia must all be present (Denton files are in `assets/fonts/denton-test/`, installed system-wide). If any is missing, **do not render**: a fallback font silently changes the brand look. Tell the creator and deliver scene files only.

If the Voxish app is the renderer, output scene files and patch commands exactly as `VOXISH-MASTER.md` says. If rendering in a sandbox, verify `ffmpeg` and a headless browser exist first; if the browser is missing, say so and deliver scene files plus an ffmpeg assembly script instead of pretending to have rendered.

---

## 4. FACE or GRAPHIC — the decision engine

Classify every spoken beat with this table. Top match wins.

| Beat content | Show | Why |
|---|---|---|
| Opening hook (first sentence) | **FACE** | Trust + curiosity. 3–5 s, max 6. |
| Personal opinion, stakes, "here's the thing", emotional turn | **FACE** | Human beat; graphics would dilute it. |
| A question put to the viewer | **FACE** (or graphic with `?` hero if the question is the topic) | Direct address. |
| New section starts / big topic shift | **FACE** 1–3 s *then* graphic via SLAB wipe | Resets attention. |
| Object, number, comparison, process, definition, example | **GRAPHIC** | This is what graphics are for. |
| Abstract claim with nothing to draw | **FACE** with punch-in | Don't invent filler visuals. |
| Final takeaway | **GRAPHIC** hero line → **FACE** last 1–3 s optional | Payoff then person. |
| Last 2–2.5 s | **END CARD** | Fixed. |

**Rhythm rules**
- Never more than **25 s** of continuous graphics without a FACE beat (2–6 s).
- Never more than **8 s** of continuous face without a visual change (cut, punch-in, or graphic).
- A graphic beat lasts **3–12 s** and contains 2–4 sub-beats (build-up). Under 3 s feels glitchy; over 12 s must contain a scene change.
- Aim for roughly **60–70 % graphic / 30–40 % face** in a typical video. The first 6 s are face-dominant.
- Graphics never hide the face for less than 1.5 s (avoid flicker).

---

## 5. Face footage treatment

- Cover-crop to 1080×1920. Eyes at about **y 640** (one-third line). Head top must stay below y 330. Chin well above y 1250 so subtitles never cover the mouth.
- **Jump cuts:** remove silence > 0.35 s down to ≈ 0.12–0.18 s; cut false starts and filler (um, uh, repeated words). Keep a deliberate 0.3–0.5 s pause directly before a payoff.
- **Variety without gimmicks:** alternate framing on consecutive cuts: 100 % → 112 % → 100 %. If a face take runs > 4 s uncut, apply a slow linear push 100 → 104 %.
- Colour: neutral, mild contrast lift only. No filters, no LUT looks, no vignette. Match exposure between clips.
- Face segments carry: subtitles + logo. Nothing else.

---

## 6. Beat planning and eye path (required for every GRAPHIC beat)

The viewer's eye must be *led*, never left to wander. Plan it before building.

**Screen zones (1080×1920)**

| Zone | Rect (x, y, w, h) | Use |
|---|---|---|
| K Kicker | 90, 240, ≤ 560, 70 | Section tag, top-left |
| L Logo | 820, 240, 110, 110 | Top-right, always |
| H Hero | 90–930, 400–900 | The one big thing |
| S Support | 90–930, 900–1200 | Labels, secondary items |
| C Caption band | 90–930, 1256–1400 | **Subtitles only. Nothing else.** |

**Reading path:** K → H → S, left → right and top → bottom. New elements appear *next to or below* where the eye already is, never on the opposite side of the screen.

**Per beat, write down (in the edit plan):**
1. `line` — what is being said.
2. `hero` — the single visual idea (≤ 1 sentence).
3. `eye_path` — e.g. `K → H(card, centre) → S(label) ` and the order elements enter.
4. `enter` — time of each element, tied to a word timestamp.
5. `exit` — what happens to the old focus when the new one arrives (dim to 0.4 opacity, then remove).

**Attention tools (in order of strength):** motion > size > yellow plate > red accent > position. Use one at a time. When something new enters, the previous focus goes still and dims. A hand-drawn circle/arrow/underline is the *only* thing allowed to move while text is on screen.

**Choose the visual from the concept:**

| Concept | Visual archetype |
|---|---|
| Two things compared | Two cards side by side (or yellow/charcoal split card), same size, labels beneath |
| A sequence / process | 3 stacked boxes with arrows, filled one by one (max 4) |
| A number or stat | Giant digits slam in + a 2-word unit label; nothing else |
| Something is wrong / ruled out | Red hand-drawn strike or X across it |
| Key thing to notice | Red hand-drawn circle or yellow highlighter bar |
| Breaking something into parts | One card, then parts drop out beneath it as small cards |
| Before → after | Left card → arrow → right card, red accent on the change |
| Uncertainty, fear, "nobody knows" | Dark scene (`#0E0E0E`, grid, vignette). Max one dark scene per video unless the topic is dark. |
| Definition / new term | Term on a yellow plate, plain-language gloss in serif italic beneath |
| Real-world object | Paper-collage cutout (slight −2°…+2° tilt) on the grid |

**Layout variety:** do not centre every scene. Alternate centred, left-weighted and diagonal compositions across a video, but always keep the C band empty.

---

## 7. Text budget and subtitles

**On-screen text budget (excluding subtitles, kicker, logo):**
- Peak **7 words** visible at once. Hero word/number: ≤ 2 words. Labels: ≤ 3 words each.
- Each text block is on screen **≥ 1.5 s** after it settles.
- One text animation at a time. Never overlap two text entrances.
- Hero text must not restate the subtitle. If the creator says "unbelievable is broken into three tokens", the hero is `un | believ | able`, not a sentence.

**Subtitle style — fixed, never varied**

| Property | Value |
|---|---|
| Plate | flat `#1A1A1A`, sharp corners, padding 12 px 24 px, no stripe, no border |
| Text | `Arial Black`, 48 px, weight 900, tracking −1 px, `#FFFFFF`, single line |
| Position | horizontally centred, **bottom edge at y 1400** (inside band C) |
| Chunking | 2–5 words, **≤ 26 characters**, 0.5–2.6 s each, breaks on phrase boundaries |
| Sync | chunk appears on first word's timestamp, leaves on last word's end (+0.1 s max) |
| Emphasis | optionally ONE key word per chunk in `#FFD400` (max 1 chunk in 3). Never yellow plate behind subtitle text. |
| Case | sentence case as spoken (not all caps) |
| Always on | face scenes and graphic scenes, no gaps while speech is happening |

Generate chunks with `python scripts/chunk_subtitles.py <script> --out subs.json`. It enforces the limits above. Never hand-type timings.

---

## 8. Visual language

Tokens are in `brand/tokens.json`. Summary:

- **Canvas:** cream `#F5F3EE` with an 80 px construction grid (`rgba(26,26,26,0.07)`). Dark variant `#0E0E0E` with a faint cream grid and vignette. End card yellow.
- **Palette:** charcoal `#1A1A1A`, brand yellow `#FFD400`, red `#E3120B` (accent only), card paper `#FFFDF7`, greys `#5A5A5A` / `#8A8A8A`. Logo keeps its own yellow `#F5C32C`.
- **Type:** display (kicker, hero words/numbers, labels, plates, split cards, end-card name) = **Denton Test** Black 900 / Bold 700; subtitles = `Arial Black` (fixed); glosses = `Georgia` italic. No fourth family. Denton Test lacks `? ! : ; ' " % & ( )` and dashes, so keep display text free of them or use the Georgia fallback deliberately (`assets/fonts/README.md`).
- **Shapes:** cards `#FFFDF7` with 4 px charcoal border and **flat 8 px hard shadow**; plates (yellow/red/charcoal) with 4–10 px hard shadow; `border-radius: 0` everywhere.
- **Kicker tag:** yellow plate, charcoal Denton Test Bold caps ≤ 3 words, 4 px hard shadow, top-left. Names the section ("TOKENS", "SPACES"). It stays constant across a section and changes only when the section changes.
- **Hand-drawn markup:** SVG paths with the displacement filter (`feTurbulence` fixed seed), 8–14 px stroke, round caps. Red for strike/circle, yellow bar for highlight.
- **Visual Research & Illustration (`tor_draw.py`):** Concrete objects, places, people, mechanisms, and landmarks MUST be grounded in online image searches first—never drawn as generic labeled rectangles. Either draw a multi-layer SVG illustration (`render_svg_layers` + `draw_sprite`) inspired by the real reference, or frame the actual image via `draw_referenced_cutout(..., source_ref="Source: ... (Fair Use)")` for educational commentary.
- **Collage:** optional cut-out objects/newspaper texture, halftone allowed, ±2° tilt.
- **Logo:** `tor.png`, 110 px, top-right (zone L), on every scene except the end card.

**Do not design like an AI.** Banned: neon/glows, gradient fills, glassmorphism, blurred shadows, rounded cards or pills, badge chips, coloured left-border quote blocks, emoji, generic stock-icon grids, symmetrical centred-everything layouts, lorem-style fake data, fake percentages, "tech" particle fields, lens flares. When unsure, make it flatter, heavier and more hand-made.

**Contrast:** white/cream text gets `text-shadow: 4px 4px 0 #1A1A1A`; charcoal text on dark gets `4px 4px 0 #F5F3EE`; yellow background ⇒ charcoal text, always.

---

## 9. Motion and transitions

**Stepped feel:** every scene quantises time: `t = Math.round(t*12)/12` (already in the existing scenes). Keep it; it is part of the look. Export at 30 fps.

**Standard motions (durations in seconds, easing from the existing scenes):**

| Motion | Spec |
|---|---|
| Slam-in (cards, hero) | scale 1.55 → 1, 0.30 s, ease-out-quint; opacity reaches 1 in the first 12 % |
| Label/caption in | translateY 8–14 px → 0 + fade, 0.30–0.35 s, ease-out-cubic |
| Plate stamp | scaleX 0 → 1 from the left, 0.40 s, ease-out-quint |
| Stroke draw | stroke-dashoffset 1 → 0, 0.5–0.9 s, ease-in-out-cubic |
| Shake (impact only) | 0.4 s decaying sine, ≤ 9 px, once per video |
| Exit | fade 0.2–0.35 s, never slide away |

**Transitions (only these four exist):**

| ID | Name | Use | Spec |
|---|---|---|---|
| T1 | **Cut** | Default (≈ 80 %) | Hard cut, 2-frame audio crossfade |
| T2 | **Slab** | FACE ↔ GRAPHIC at hook exit and section changes | Flat `#FFD400` rectangle wipes left → right: 4 frames cover, 4 frames reveal. Max once per 15 s |
| T3 | **Snap-zoom** | Between face takes | Cut to 112 % framing |
| T4 | **Split card** | Section title / contrast ("A vs B") | Yellow top half, charcoal bottom half, two words each, 1.6–2.4 s |

No crossfades, spins, glitches, zooms-through, or 3D flips. Ever.

**Last 0.5 s of every graphic scene is fully static** so cuts land clean.

---

## 10. Sound design

- **Voice:** the enhanced voice only. Don't re-denoise. Gentle de-ess/limit only if QA shows clipping.
- **Master:** −14 LUFS integrated (±1), true peak ≤ −1.0 dBTP, 48 kHz, 192 kbps AAC.
- **Music:** none by default. If the creator supplies a bed: −26 dB under voice, ducked 3 dB more during emphasis words, no vocals.
- **SFX set (exactly these, files named in `assets/sfx/MANIFEST.json`):**

| ID | Fires on | Level (rel. voice peak) |
|---|---|---|
| `paper_tick` | card or label appears | −14 dB |
| `soft_thud` | hero/number slam-in | −10 dB |
| `marker_swipe` | highlight bar, underline, plate stamp | −14 dB |
| `pencil_scratch` | hand-drawn path/strike/circle drawing | −16 dB |
| `slab_swipe` | T2 transition only | −10 dB |
| `stamp_hit` | verdict plate (KEPT / YES / WRONG / the answer) | −10 dB |

- **Budget:** ≤ 1 SFX per 2 s on average. Never two at once. None during FACE segments except T2. None on the spoken emphasis word itself; place it 0.05–0.10 s before. Never a riser, never a "whoosh" on a plain cut.
- If an SFX file is missing, **skip it silently** and note it in the delivery. Never synthesise a substitute.

---

## 11. Multiple clips, cuts and merging

1. Order clips by the script, not by filename.
2. Match: same crop, same scale, exposure and audio level. If lighting differs sharply, bridge it with a graphic beat rather than a hard cut.
3. A clip boundary should fall on a sentence boundary, ideally covered by a graphic or T3.
4. Keep a **timeline map** `source_time → final_time` in the edit plan; all subtitles, SFX and graphics use final time only.
5. Total length: aim 30–90 s. If the script naturally runs longer, cut repetition first, never speed up speech beyond 1.05×.

---

## 12. Safe zones (1080×1920)

| Edge | Reserved | Because |
|---|---|---|
| Top | y < 230 | Status bar, Reels/Shorts header, camera icon |
| Bottom | y > 1400 | Caption, username, audio line, CTA button, progress bar |
| Right | x > 930 (y 900–1650 worst) | Like/comment/share/remix buttons |
| Left | x < 90 | Edge margin |

**Rect for text and key elements: x 90–930, y 230–1400.** Subtitles occupy y ≈ 1316–1400. Graphic content stays **y 330–1220**. Decorative bleed (grid, collage corners) may run to the edges but must carry no information. Check with the overlay toggle in `brand/components.html`.

---

## 13. End card (fixed, identical every time)

Last **2.5 s**. Full-frame `#FFD400`. Centre: logo (≈ 330 px), `THEORY OF READABILITY` (Denton Test Black, charcoal, underlined with a 4 px rule), `Follow for more` (Georgia). Enters by T2 slab. No subtitles on the end card. No SFX except `stamp_hit` at its first frame. Everything inside the safe rect.

---

## 14. QA gate (run before delivering)

Run `python scripts/qa_check.py final.mp4`. It checks format, loudness, black frames and static stretches and builds a contact sheet. Then verify by eye on the sheet:

- [ ] Display text in true Denton Test, subtitles in true Arial Black (no silent fallback; no `?` `!` `:` left to fall back in display text)
- [ ] 1080×1920, 30 fps, H.264, yuv420p, AAC; bitrate ≥ 8 Mbps
- [ ] Loudness −14 ±1 LUFS, true peak ≤ −1.0 dBTP
- [ ] Frame 0 is the face; first graphic between 2.5 and 6 s
- [ ] Face beat at least every 25 s of graphics; no 8 s+ untouched face
- [ ] Something changes at least every 2.5 s (no static >3 s except a ≤4 s payoff)
- [ ] Subtitles present for all speech; ≤ 26 chars; bottom edge y 1400
- [ ] Peak on-screen text ≤ 7 words; every block ≥ 1.5 s; no sentence duplicates the subtitle
- [ ] Nothing outside the safe rect; band C clean of graphics
- [ ] Only library components; no banned styles (§8)
- [ ] Logo present top-right on all but the end card; kicker consistent per section
- [ ] SFX within budget; none during face segments except T2
- [ ] End card exact; last frame static
- [ ] Audio is the enhanced voice, in sync (spot-check 3 moments)

If any box fails, fix and re-run. Do not deliver with a known failure; if something cannot be fixed, say exactly what and why.

---

## 15. Amendments to `VOXISH-MASTER.md` (apply these; they replace the old values)

| VOXISH-MASTER | Old | New |
|---|---|---|
| §6 / §10 safe zone, short | x 160–920, y 80–1450 | x 90–930, y 230–1400 (text 160–920 still preferred for body copy) |
| §10 top UI | text below y 120 | text below y 230 |
| §10 right UI | text left of x 900 | left of x 930 |
| Logo (`#channel-logo`) | top 80, right 80, 120 px | x 820, y 240, 110 px |
| Subtitle (`#subtitle-container`) | `bottom:280px`, bg `#000` | bottom edge y 1400 (`bottom:520px`), bg `#1A1A1A`, ≤ 26 chars |
| §12 / §13 | overlay + readability rules | unchanged; apply to FACE segments' overlay |
| §6, §12g, §14 headline font | `'Arial Black'` 900 | `'Denton Test', Georgia, serif` 900/700 for display; Arial Black only for subtitles; tracking about −0.02em, not −10 px |

The pre-existing scenes `1.html`–`9.html` place subtitles at y ≈ 1556–1640 and the logo at y 80; regenerate or patch them when reused. Patch pattern: `FINDA N.html | bottom:280px >> bottom:520px`.

---

## 16. Delivery format (keep it short)

```
Done: TOR-EP###-slug-v1.mp4 (mm:ss, 1080×1920)
Structure: face hook 0–4.2 s → N graphic beats → end card. Faces at: 0, 31, 58 s.
Flags: <only real issues: missing SFX, low audio, assumptions> — or "none"
```
Also provide `edit-plan.json` and `subs.json`. No long explanations unless asked.

---

## 17. Open decisions for the creator (defaults chosen; change here once)

1. **Headline typeface: decided, Denton.** Licence caveat: the supplied files are the *Test* preview, personal-use only. Buy the full licence before publishing at scale (see `assets/fonts/README.md`).
2. **Safe-zone positions** (logo and subtitles moved vs. current scenes). Revert by editing §15 and `tokens.json → layout`.
3. **SFX files.** The set is defined; the audio files must be supplied into `assets/sfx/`.
