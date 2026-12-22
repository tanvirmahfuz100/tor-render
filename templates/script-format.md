# Timestamp script — accepted formats

Any ONE of these works. `scripts/chunk_subtitles.py` detects it automatically.

**1. Phrase lines (most common).** Start time of each phrase; the phrase ends where the next begins.
```
00:00.000 Have you ever wondered how a machine reads Chinese?
00:04.880 English has twenty-six letters.
00:08.920 Chinese has thousands of characters.
```
Also accepted: `[00:04.880]`, `0:04.88`, `4.88` (seconds), `00:00:04,880`.

**2. SRT / VTT** (`.srt`, `.vtt`) — used as given.

**3. Word-level JSON** (`.json`): `[{"word":"English","start":4.88,"end":5.30}, ...]` — most accurate.

Notes
- Times are on the **source** voice timeline. If clips are cut, pass `--map cutmap.json` (list of `[src_start, src_end, final_start]`) and the tool re-times everything.
- If only phrase starts are given, word times are interpolated by character count. Say so in the delivery note.
- Last phrase ends at `--end <seconds>` (default: +2.0 s).
