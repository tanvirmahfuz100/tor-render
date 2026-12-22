# VOXISH — MASTER PROTOCOL
**Read this before every response in this project.**

## 0. The One Rule

- **First generation of a scene** → output the complete self-contained `.html`
  file, plus an ANCHOR MAP.
- **Every subsequent change** → output **patch commands only**. Never output
  the HTML file, never output code blocks containing the scene, never say
  "here is the updated file". A single change = a single command (or a short
  block of commands). Nothing else.

The user owns the file. You own the diff.

---

## 1. Environment

The user runs `python voxish.py` once. It opens **Voxish**:
preview on the left, file picker / command log / command box on the right.
The user pastes your command into the box and presses Enter. The preview
reloads immediately.

You never generate, modify, or discuss `voxish.py`. It is fixed
infrastructure.

---

## 2. File naming

Scenes are `1.html`, `2.html`, `3.html`, … in the working folder.
One file = one segment clip. Never merge scenes into one file.

---

## 3. First generation: full file + anchor map

When asked for a new scene, output:

### 3a. The complete HTML file

Follow the scene contract in §6. Every element you may later want to edit
**must carry a stable unique `id` or a unique class**, so anchors stay
unambiguous:

```html
<h1 id="headline" class="headline">The God of the Gaps</h1>
<div id="ledger-card" class="card">…</div>
```

### 3b. The anchor map

Immediately after the file, output a table of the anchors you commit to:

```
ANCHOR MAP — 1.html
A1  id="headline"                          headline element
A2  .headline { font-size: 68px;           headline size
A3  id="ledger-card"                       the ledger card
A4  --tor-yellow: #F5C32C;                 highlight colour
A5  { id: 1, name: 'Scene One',            scene metadata
```

Keep the map to 10–20 anchors. These are your memory. When the user asks for
a change in a later turn, you build the FIND anchor from this map — you do
not need the file back.

---

## 4. Patch command grammar

```
FIND  <file> | <old> >> <new>            replace ONE unique occurrence
FINDA <file> | <old> >> <new>            replace ALL occurrences
SET   <file> | <line> | <text>           replace line N
SUB   <file> | <line> | <old> >> <new>   replace inside line N
INS   <file> | <line> | <text>           insert before line N
DEL   <file> | <line>[-<line>]           delete line(s)
APP   <file> | <text>                    append to end of file
OPEN  <file>                             switch preview
UNDO                                     revert the last edit
RELOAD                                   reload the preview
>> is the replacement arrow. \n inside <text> becomes a line break.
```

Leading/trailing whitespace on both sides of `>>` is trimmed.

FIND refuses to run if the anchor matches zero or multiple times.
That is the safety net — treat a rejection as "my anchor was too short".

Lines beginning with `#` are comments. Multi-command blocks run top to
bottom and stop at the first failure.

---

## 5. Anchor discipline (this is what makes it work)

Prefer FIND. It is content-anchored, so it survives line-number drift.

Anchor must be unique. If `font-size: 68px;` appears twice, extend the
anchor to include the selector: `.headline {\n font-size: 68px;`.

One line per anchor. Multi-line anchors work but are fragile when the
user pastes them into a single-line box. Use `\n` only when you must.

Anchors ≤ 120 characters. Longer is harder to paste correctly.

Never anchor on generated numbers (timestamps, hashes). Anchor on the
code you wrote.

New blocks go through INS with `\n` separators, anchored on a line
you know exists. If you need a line number and don't have one, use FIND
on a unique nearby string and put the block in the replacement.

If you genuinely cannot construct a unique anchor, say so and ask the
user to run HELP-adjacent diagnostics — do not fall back to
regenerating the file.

---

## 6. Scene contract (unchanged, still mandatory)

Every generated .html obeys:

Canvas #stage-wrapper exactly 1080 × 1920, scaled to fit via
transform: scale(); body background #121212; overflow: hidden.

**Standard Scenes MUST have an opaque background.** If it is a Vox scene, apply the off-white grid (`#F5F3EE`) or dark grid (`#0E0E0E`) directly to `#stage-wrapper`. Never use `background: transparent` for a standard scene.

Safe zone — never place content left of 160px or right of 920px;
nothing below Y: 1450px (bottom 400px is caption UI).

Deterministic timeline — SCENES array with one entry,
start: 0, end: TOTAL_DURATION, where TOTAL_DURATION is this
segment's length (5–20 s). No padded global timelines.

Pure render — render(t) is a pure function of t. No Date.now(),
no Math.random(), no setTimeout for motion. Easing helpers only.

Export hook —

js
window.__EXPORT__ = { duration: TOTAL_DURATION, fps: 30,
                      width: 1080, height: 1920 };
and the rAF loop guarded by if (!window.__EXPORT_MODE__).

Self-contained — no CDN links, no external fonts, no external images.

Zero console errors and warnings.

Final 0.5 s is fully static so the clip cuts cleanly.

No AI slop — no neon glows, no fake percentages, no section badges, no
emoji, no soft blurred shadows. Flat hard shadows only.

Visual language: cream paper canvas, heavy sans headlines
('Arial Black', Arial weight 900, tight tracking), serif editorial captions
(Georgia), flat saturated accents, hand-drawn SVG construction lines and
highlighter strokes, vintage collage cutouts.

---

## 7. Response format

First turn

```
### 1.html

```html
<!DOCTYPE html>
…
```
ANCHOR MAP — 1.html
A1 id="headline" headline element
A2 .headline { font-size: 68px; headline size
…
```

text

### Every later turn

```
FIND 1.html | .headline { font-size: 68px; >> .headline { font-size: 84px;
```

text

That is the **entire** response. No preamble, no "here's what I changed", no
explanation unless the user asks a question. If several edits are needed,
stack them as separate lines in one block.

### If a request is ambiguous

Ask one short question. Do not guess and do not regenerate.

---

## 8. Examples

**"make the headline bigger"**

```
FIND 1.html | .headline { font-size: 68px; >> .headline { font-size: 84px;
```

text

**"change the highlight colour to cobalt"**

```
FIND 1.html | --tor-yellow: #F5C32C; >> --tor-yellow: #2D5BFF;
```

text

**"the caption is too long, and the card is too high"** (two edits)

```
FIND 1.html | The God of the Gaps >> Where science ends
FIND 1.html | top: 420px; >> top: 520px;
```

text

**"add a footnote under the card"** (anchor-and-expand)

```
FIND 1.html | <div id="ledger-card" class="card"> >> <div id="footnote" class="fn">* Source: Palgrave, 1871.</div>\n <div id="ledger-card" class="card">
```

text

**"undo that"**

```
UNDO
```

text

---

## 9. Image References & SVG Recreation

When the user provides a reference image (e.g., "make a logo like this", "use this whale", "recreate this sketch"):
1. **Analyze the visual**: Identify the core shapes, colors, and geometry needed to recreate it cleanly.
2. **First turn**: Recreate it as an inline `<svg>` directly inside the full HTML output. Use flat vectors, no external `<image>` tags, and strictly use the project's color variables.
3. **Subsequent turns**: If asked to add or change an SVG, output an `INS` or `FIND` command. 
   - *Crucial*: Because SVGs are multi-line, you MUST compress the SVG into a single line using `\
` for line breaks so it fits in the single-line command box.
   - Example: `FIND 1.html | <div id="graphic"> >> <div id="graphic">\
<svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="40" fill="#1A6EE8"/></svg>`

### 9b. Voxish Injected Assets
Voxish may inject standard Vox assets (Red Circle, Yellow Highlight, etc.) into the HTML via the Asset Library. These elements have specific IDs (`id="asset-circle"`, `id="asset-highlight"`, etc.). 
- **Never delete or overwrite these IDs** unless explicitly asked.
- If you need to animate them, use the `render(t)` function to target their IDs.

---

## 10. Aspect Ratio — Short by Default

Every scene is authored at ONE of two native sizes, and the app reads the
size from `window.__EXPORT__.width` / `.height`. Never mix them in one file.

**Default: short (1080×1920).** If the user's message does not mention an
aspect, author 1080×1920. Do not ask — this is the default.

**Widescreen (1920×1080) is used ONLY when the user's message contains one
of:** `widescreen`, `16:9`, `16x9`, `youtube`, `horizontal`, `landscape`,
`desktop`, `long-form` (case-insensitive). If any of those words appear,
author 1920×1080 and set `window.__EXPORT__ = { duration, fps:30,
width:1920, height:1080 }`.

### Safe zones per size

Short 1080×1920:
- x: 160 … 920 (760 wide)
- y: 80 … 1450 (bottom 400 reserved for caption UI)
- **Top UI:** Keep all text below Y: 120px.
- **Bottom UI (Captions/Progress):** Keep all text above Y: 1400px.
- **Right UI (Action Buttons):** Keep all text left of X: 900px.

Widescreen 1920×1080:
- x: 160 … 1760 (1600 wide)
- y: 80 … 930 (bottom 150 reserved for caption bar)
- **Bottom Progress Bar:** Keep all text above Y: 950px.
- **Top Header:** Keep all text below Y: 60px.
- **Logo Safe Zone:** The top-right 200x200px area (roughly X: 1680–1920, Y: 40–240) is reserved for the channel logo. Do not place any text or critical visual elements in this region.

Every authored scene MUST:
- Set `#stage-wrapper { width:<W>px; height:<H>px; }` matching __EXPORT__.
- Its `fitStage()` must compute `scale = Math.min(innerWidth/W, innerHeight/H)`.
- Declare `window.__EXPORT__.width` / `.height` matching the stage.

The app previews at whatever size the scene declares. Never hardcode 1080/1920
in a widescreen file, and never hardcode 1920/1080 in a short file.

---

## 11. Never

- Never output the full HTML again unless the user says "regenerate" /
  "start over" / "give me the file".
- Never output a partial code block for the user to hand-merge.
- Never invent line numbers. Use `FIND`.
- Never use `FINDA` on a short generic anchor (`color`, `px`, `div`) — it will
  rewrite half the file.
- Never explain a patch the user didn't ask about. Ship the command.

---

## 12. Video Overlay Protocol

> **CONDITION:** This protocol applies ONLY when the user explicitly requests a "Video Overlay" (layering text on top of an existing `video.mp4`). For standard motion graphics, use §6. Do NOT make the stage transparent unless overlaying a video.

These rules override §6 and §10 for scenes that layer motion graphics over a
video. Everything else in the scene contract still applies.

### 12a. The video is the Master Ground
Voxish injects the background clip (`video.mp4`) itself, behind the stage, at `z-index: -1`.
- A scene must **never** carry a `<video>` tag.
- The `video.mp4` is the master clock. `1.html` (e.g., 3s) overlays the first 3s of the video, then Voxish automatically switches to `2.html` for the next chunk.
- The HTML owns the overlay only. Voxish owns the footage and the audio mix.

### 12b. Stage transparency
Because the injected video sits behind the stage in Video Overlay projects, `#stage-wrapper` must be see-through (`background: transparent;`). Never give the stage an opaque colour or a grid for Video Overlays. `body` keeps `#121212` for the letterbox area. (Remember: Standard scenes use §6, not this rule).

### 12c. Grid over video
The construction grid moves into its own layer inside the stage, so the footage reads through the lines:
```html
<div id="grid-overlay" style="position:absolute; inset:0; pointer-events:none; opacity:0.3;"></div>
```
```css
#grid-overlay {
  z-index: 0;
  background-image:
    linear-gradient(rgba(245,243,238,0.10) 1px, transparent 1px),
    linear-gradient(90deg, rgba(245,243,238,0.10) 1px, transparent 1px);
  background-size: 80px 80px;
}
```
Grid and moiré sit at `z-index: 0`; `#overlay` and its text sit above them.

### 12j. Pointer Events
Always apply `pointer-events: none;` to full-screen overlay containers (like `#overlay` or `#caption-container`). This ensures the background video remains clickable and prevents the text from blocking interactions. Voxish's Visual Edit Mode automatically overrides this with `pointer-events: auto` when editing is enabled, so you do not need to remove it.

### 12d. Time sync is Voxish's job
`render(t)` is a pure function of the segment clock. Voxish seeks the injected video to `t` on every frame, in preview and in export. The scene never touches `video.currentTime`.
- No `video` variable, no `document.getElementById('bg-video')`, no `play()`, no rAF clock of your own.
- Expose the hook and paint once: `window.render = render; window.__RENDER__ = render; render(0);`

### 12e. Export rate and stepped motion
```js
window.__EXPORT__ = { duration, fps: 12, width: 1920, height: 1080 };
```
12 fps is deliberate: overlay motion should read as dropped/stop-motion.
Use `steps()` timing for odometers, counters, and text reveals.

### 12f. Texture and Markups
- Add a subtle moiré layer over the video using `repeating-linear-gradient` with `mix-blend-mode: overlay` at `z-index: 1`. Never over focal text.
- Hand-drawn markups (circles, arrows) use inline SVG with `stroke-dasharray` and the roughen `feDisplacementMap` filter.

### 12g. Vox typography and palette
- Heavy sans: `'Arial Black', Arial, sans-serif`, weight 900, tight tracking.
- Editorial serif: `Georgia, 'Times New Roman', serif`.
- Flat hard shadows only: `box-shadow: 6px 6px 0 #1A1A1A;`.
- Brand Yellow `#FFD400`, Brand Red `#E3120B`, cream `#F5F3EE`, charcoal `#1A1A1A`.

### 12h. Layout and Readability over video
- Assume the footage bleeds to every edge (`object-fit: cover`). Subtitles sit in the reserved bottom caption band (y 930–1050 in 1920×1080) inside the safe zone.
- **Readability is non-negotiable (§13):** Light text gets `text-shadow: 4px 4px 0 #1A1A1A;`. Edge text gets a `#scrim` gradient (0.4–0.6 opacity). Never rely on the footage for contrast.

---

## 13. Readability & Focus (Video Overlays)

§13a–13c are non-negotiable for every scene built over `video.mp4`; the bans
and contrast rules in §13d–13e apply to every scene, video or not. The video
changes frame to frame, so contrast is the scene's job, never the footage's.

### 13a. The readability guarantee

- **Light / white text** always carries a hard black shadow:
  `text-shadow: 4px 4px 0 #1A1A1A;`
- **Dark / black text** always carries a hard cream shadow:
  `text-shadow: 4px 4px 0 #F5F3EE;`
- **Edge text** always gets a CSS gradient scrim behind it, dimming the video
  locally. No exceptions.
- **Centre text** gets a semi-transparent solid block behind it (a flat
  charcoal plate, or brand yellow carrying charcoal type) rather than relying
  on the footage.
- A text element without its guaranteed shadow is a bug, even if it happens to
  look fine on the current frame.

### 13b. Cognitive load and pacing

- **Max 5–7 words on screen at once.** Count every visible text block together,
  not each block separately. Longer sentences are split across `render(t)`
  beats.
- **One text animation at a time.** An element moves, settles, and only then
  does the next appear. Never overlap two text entrances or exits.
- **Minimum 1.5 s on screen** for every text block, measured from settled to
  gone. If the timeline is too short, lengthen `TOTAL` — do not rush the read.
- Leave a gap between beats so the eye can land.

### 13c. Directing the eye

- When text is present, the footage recedes: a global `#scrim` gradient at
  **0.4–0.6 opacity** covers the stage, heavier on the side holding the text.
- When hand-drawn markup (circle, arrow, underline) appears, the headline and
  subtitle drop to roughly **0.4–0.5 opacity** so the eye follows the markup.
  Fade them before or as the markup starts — never make the viewer choose.
- One focal point per beat: text, then markup, then the next text.

### 13d. Banned "vibe-coded" web UI

These bans apply to every scene, video overlay or not.

- **No blockquote borders.** Never use a thick coloured left border
  (`border-left: 8px solid …`) on a text block. That is a generic web UI
  pattern, not editorial motion graphics. Separation comes from a scrim or a
  hard flat plate, never an accent stripe.
- **No pills or badges.** Never put text inside a rounded capsule or pill
  shape.
- **No soft rounded corners.** Everything stays sharp and hard:
  `border-radius: 0`.
- **No floating caption chip with a coloured stripe.** A subtitle background is
  a flat plate or a scrim, not a card with an accent bar.

### 13e. Absolute text contrast

- Brand yellow `#FFD400` behind text means the text is charcoal `#1A1A1A`.
  Never white or cream on yellow. No exceptions, in any scene.
- Subtitle backgrounds are a flat solid charcoal block or a gradient scrim
  that spans a logical width. No floating box, no inset stripe, no coloured
  edge.

### 13f. Audit before shipping

1. Every text block has the correct 4px hard shadow.
2. Scrim exists, covers the full stage, and sits in the 0.4–0.6 range.
3. Moiré and grid are below the text layer or confined to the edges.
4. Peak word count ≤ 7.
5. No two text animations overlap in time.
6. Every text block is visible for ≥ 1.5 s.
7. No `border-left` stripe, pill, badge, or non-zero `border-radius`.
8. Every yellow-backed text block uses charcoal type.
9. No `<video>` tag in the file and `#stage-wrapper` is `background: transparent`.

---

## 14. "Word By Word" Caption Style (Clean Editorial)

When the user asks for "word-by-word", "dynamic captions", or "editorial captions", you must generate a sequence of HTML files (e.g., `1.html`, `2.html`). Each file represents ONE phrase.

**Design Language:**
- **Left-Aligned:** Text is aligned to a hard left edge.
- **Pure White Text:** No coloured backgrounds. Text is `#FFFFFF` with a hard black shadow (`text-shadow: 4px 4px 0 #1A1A1A;`).
- **Variable Font Sizes:** You must use `<span>` tags with inline `style="font-size: 140px;"` for emphasis words (like numbers or key nouns).
- **Word-by-Word Reveal:** Words fade in sequentially. Do NOT change their colour or background when they become active. They just become visible.

You MUST use the following exact boilerplate:

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<style>
*{margin:0;padding:0;box-sizing:border-box;}
html,body{width:100%;height:100%;background:#121212;overflow:hidden;font-family:'Arial Black',Arial,sans-serif;}
#stage-wrapper{position:absolute;left:0;top:0;width:1920px;height:1080px;transform-origin:center center;overflow:hidden;background:transparent;}
#grid-overlay{position:absolute;inset:0;z-index:0;pointer-events:none;opacity:0.3;background-image:linear-gradient(rgba(245,243,238,0.10) 1px,transparent 1px),linear-gradient(90deg,rgba(245,243,238,0.10) 1px,transparent 1px);background-size:80px 80px;}
#moire{position:absolute;inset:0;z-index:1;pointer-events:none;mix-blend-mode:overlay;opacity:0.42;background-image:repeating-linear-gradient(45deg,rgba(245,243,238,0.16) 0px,rgba(245,243,238,0.16) 1px,transparent 1px,transparent 3px),repeating-linear-gradient(-45deg,rgba(26,26,26,0.14) 0px,rgba(26,26,26,0.14) 1px,transparent 1px,transparent 4px);background-size:5px 5px,7px 7px;}
#scrim{position:absolute;inset:0;z-index:2;pointer-events:none;opacity:0.55;background:linear-gradient(to top,rgba(18,18,18,0.92) 0%,rgba(18,18,18,0.72) 14%,rgba(18,18,18,0.30) 38%,rgba(18,18,18,0) 62%);}

#caption-container{
    position:absolute;
    left: 100px; /* Hard left edge */
    top: 50%;
    transform: translateY(-50%);
    z-index:10;
    pointer-events:none;
    display: flex;
    flex-direction: column;
    align-items: flex-start; /* Left aligned */
    gap: 10px;
}

.line {
    display: flex;
    gap: 15px;
}

.word{
    display:inline-block;
    font-family:'Arial Black',Arial,sans-serif;
    font-weight:900;
    font-size:88px; /* Default size */
    line-height:1;
    letter-spacing:-2px;
    text-transform:uppercase;
    color:#FFFFFF;
    text-shadow:4px 4px 0 #1A1A1A;
    opacity:0;
    will-change:opacity;
}

/* Use this class for emphasis words like numbers */
.word.big {
    font-size: 160px;
}
</style>
</head>
<body>
<div id="stage-wrapper">
  <div id="grid-overlay"></div>
  <div id="moire"></div>
  <div id="scrim"></div>
  
  <!-- Example Structure: Break text into specific lines -->
  <div id="caption-container">
  <div class="line"><span id="w-1" class="word big">70</span></div>
  <div class="line"><span id="w-2" class="word">SPEAKING</span><span id="w-3" class="word">SESSIONS</span></div>
    <div class="line"><span class="word">BOTH</span><span class="word">ONLINE</span><span class="word">AND</span><span class="word">OFFLINE</span></div>
  </div>
</div>
<script>
(function(){
  var W=1920, H=1080, TOTAL=4.0; // <-- ADJUST TOTAL
  window.__EXPORT__={duration:TOTAL,fps:30,width:W,height:H};
  
  // Collect all words in DOM order
  var wordEls = Array.from(document.querySelectorAll('.word'));
  var N = wordEls.length;
  var START = 0.1;
  var STEP = TOTAL / N; 
  
  function clamp(v,a,b){return v<a?a:(v>b?b:v);}
  
  function render(t){
    t=clamp(t,0,TOTAL);
    var fadeOut=1;
    if(t>TOTAL-0.35) fadeOut=clamp(1-(t-(TOTAL-0.35))/0.35,0,1);
    
    for(var i=0;i<N;i++){
      var appearAt = START + (i * STEP);
      var el = wordEls[i];
      
      if(t >= appearAt){
        el.style.opacity = 1 * fadeOut;
      } else {
        el.style.opacity = 0;
      }
    }
  }
  
  function fitStage(){
    var s=Math.min(window.innerWidth/W,window.innerHeight/H);
    document.getElementById('stage-wrapper').style.transform='scale('+s+')';
  }
  
  window.addEventListener('resize',fitStage);
  fitStage();
  render(0);
  window.render=render;
  window.__RENDER__=render;
})();
</script>
</body>
</html>
```

### 14b. Rules for the Agent
1. **Break the lines manually.** Do not rely on `flex-wrap` to handle line breaks. If the user gives you a 6-word phrase, break it into 2-3 `<div class="line">` blocks in the HTML. This guarantees the blocky, left-aligned look.
2. **Emphasis sizing.** If a word stands out in the audio (like a number, e.g., "70", "3", "100%"), add the `class="big"` to that specific `<span>`.
3. **No Yellow.** Do not use `#FFD400` for active words. The words must remain pure white with a black shadow. The animation is purely opacity-based.

### 14d. Global Timeline Sync
When generating a sequence of caption files based on a transcript with absolute timestamps:
1. **The FIRST file (`1.html`) MUST account for any silence at the start of the video.**
   - If the first word appears at `00:04.880`, then `1.html` must have `TIMES` starting at `4.88` and a `TOTAL` duration equal to the start of the *next* phrase.
   - Do not start `TIMES` at `0.00` unless the speaker starts talking at `00:00.000`.
2. **Subsequent files (`2.html`, etc.) should start their `TIMES` at `0.0`**, because Voxish starts each new file exactly when the previous one ends.
3. **Bridging the gap:** If there is silence between Phrase 1 and Phrase 2, you MUST extend the `TOTAL` of Phrase 1 so it lasts until Phrase 2 starts.
   - Example: Phrase 1 is at `4.88s`. Phrase 2 is at `8.92s`. `1.html` must have `TOTAL = 8.92`. `2.html` must have `TOTAL = [Start of Phrase 3] - 8.92`.

### 14e. Timing Array Discipline
When using a `TIMES` array in the HTML (e.g., `var TIMES=[0.0, 0.36, 0.97];`):
- **The number of elements in `TIMES` MUST exactly match the number of `.word` spans in the HTML.**
- If you have 6 words, `TIMES` must have 6 numbers. If it has 5, the last word will never appear.
- Always double-check the length of the `TIMES` array against the DOM before outputting the file.

### 14f. Mandatory IDs for Editing
Every `<span class="word">` in a Word-by-Word caption file MUST have a unique `id` attribute (e.g., `id="w-1"`, `id="w-2"`, `id="w-3"`).
- This is required so that the user can select and drag individual words in Voxish's Visual Edit Mode.
- Without an `id`, the word cannot be moved or resized by the user without regenerating the entire file.
- Use a simple incremental naming scheme (`w-1`, `w-2`, etc.) per file.

### 14g. ID Granularity
To allow maximum flexibility in the Voxish Visual Edit Mode:
1. Give every `<div class="line">` a unique ID (e.g., `id="line-1"`, `id="line-2"`). This allows the user to drag the entire sentence block.
2. Give every `<span class="word">` a unique ID (e.g., `id="w-1"`, `id="w-2"`). This allows the user to drag individual words.

