#!/usr/bin/env python3
"""Render a full-bleed TPE ukulele Reel with caller-provided overlays."""

import argparse
import importlib.util
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import ImageFont


WIDTH = 1080
HEIGHT = 1920
FPS = 30


def resolve_file(workdir, value, field):
    if not value:
        raise ValueError(f"edit-plan.json is missing {field}")
    path = (workdir / value).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"{field} file not found: {path}")
    return path


def resolve_fonts(workdir):
    roots = (workdir, Path("./fonts"), Path("/usr/share/fonts/truetype/dejavu"))

    def locate(names):
        for root in roots:
            for name in names:
                candidate = root / name
                if candidate.is_file():
                    return candidate
        return None

    bold_path = locate(("DMSans-Bold.ttf", "DejaVuSans-Bold.ttf"))
    regular_path = locate(("DMSans-Regular.ttf", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"))
    if not bold_path:
        raise FileNotFoundError("DM Sans or DejaVuSans-Bold.ttf could not be located")
    if not regular_path:
        regular_path = bold_path

    def load(path, style):
        font = ImageFont.truetype(str(path), 48)
        if path.name.startswith("DMSans") and hasattr(font, "set_variation_by_name"):
            try:
                font.set_variation_by_name(style)
            except (OSError, ValueError):
                pass
        return font

    return {
        "bold": load(bold_path, "Bold"),
        "regular": load(regular_path, "Regular"),
    }


def get_audio_path(workdir, plan, raw_video):
    inputs = plan.get("inputs", {})
    audio = plan.get("audio", {})
    candidates = (
        inputs.get("audio"),
        audio.get("file") if isinstance(audio, dict) else None,
        audio.get("source") if isinstance(audio, dict) else None,
        inputs.get("raw_video"),
    )
    for candidate in candidates:
        if candidate:
            path = resolve_file(workdir, candidate, "audio source")
            return path
    return raw_video


def probe_audio(path):
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "a:0",
            "-show_entries", "stream=index", "-of", "csv=p=0", str(path),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0 and bool(result.stdout.strip())


def cutmap_segments(cutmap):
    if not isinstance(cutmap, list) or not cutmap:
        raise ValueError("edit-plan.json must contain a non-empty cutmap")
    segments = []
    for segment in cutmap:
        if not isinstance(segment, (list, tuple)) or len(segment) < 2:
            raise ValueError(f"Invalid cutmap segment: {segment!r}")
        start, end = float(segment[0]), float(segment[1])
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
            raise ValueError(f"Invalid cutmap source range: {segment!r}")
        segments.append((start, end))
    return segments


def filter_graph(segments, audio_config, total):
    graph = []
    for index, (start, end) in enumerate(segments):
        graph.append(
            f"[0:v]trim=start={start:.6f}:end={end:.6f},"
            f"setpts=PTS-STARTPTS,fps={FPS},"
            f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
            f"crop={WIDTH}:{HEIGHT},setsar=1[v{index}]"
        )
        graph.append(
            f"[1:a]atrim=start={start:.6f}:end={end:.6f},"
            f"asetpts=PTS-STARTPTS[a{index}]"
        )
    video_inputs = "".join(f"[v{i}]" for i in range(len(segments)))
    audio_inputs = "".join(f"[a{i}]" for i in range(len(segments)))
    graph.append(f"{video_inputs}concat=n={len(segments)}:v=1:a=0[base]")
    graph.append(f"{audio_inputs}concat=n={len(segments)}:v=0:a=1[joined_audio]")

    target_lufs = float(audio_config.get("target_lufs", -14))
    true_peak_db = float(audio_config.get("true_peak_db", -1.5))
    fade_in = max(0.0, float(audio_config.get("fade_in_sec", 0)))
    fade_out = max(0.0, float(audio_config.get("fade_out_sec", 0)))
    if not all(math.isfinite(value) for value in (target_lufs, true_peak_db, fade_in, fade_out)):
        raise ValueError("Audio normalization and fade values must be finite numbers")
    audio_filters = [
        f"atrim=duration={total:.6f}",
        f"loudnorm=I={target_lufs}:TP={true_peak_db}:LRA=11",
    ]
    if fade_in > 0:
        audio_filters.append(f"afade=t=in:st=0:d={fade_in:.6f}")
    if fade_out > 0:
        audio_filters.append(f"afade=t=out:st={max(0, total - fade_out):.6f}:d={fade_out:.6f}")
    graph.append(f"[joined_audio]{','.join(audio_filters)}[audio]")
    return ";".join(graph)


def load_overlay(workdir):
    overlay_path = workdir / "overlays.py"
    if not overlay_path.is_file():
        raise FileNotFoundError(f"Overlay module not found: {overlay_path}")
    spec = importlib.util.spec_from_file_location("tpe_overlays", overlay_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load overlay module: {overlay_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    draw_overlay = getattr(module, "draw_overlay", None)
    if not callable(draw_overlay):
        raise AttributeError("overlays.py must define draw_overlay(...)")
    return draw_overlay


def render(workdir, output):
    plan_path = workdir / "edit-plan.json"
    with plan_path.open(encoding="utf-8") as source:
        plan = json.load(source)

    canvas = plan.get("canvas")
    if isinstance(canvas, dict):
        dimensions = (canvas.get("width"), canvas.get("height"))
    elif isinstance(canvas, (list, tuple)) and len(canvas) == 2:
        dimensions = tuple(canvas)
    else:
        dimensions = (WIDTH, HEIGHT)
    if tuple(map(int, dimensions)) != (WIDTH, HEIGHT):
        raise ValueError(f"canvas must be {WIDTH}x{HEIGHT}, got {dimensions}")

    inputs = plan.get("inputs", {})
    raw_video = resolve_file(workdir, inputs.get("raw_video"), "inputs.raw_video")
    audio_path = get_audio_path(workdir, plan, raw_video)
    if not probe_audio(audio_path):
        raise ValueError(f"No audio stream found in audio source: {audio_path}")
    segments = cutmap_segments(plan.get("cutmap"))
    cut_duration = sum(end - start for start, end in segments)
    total = float(plan.get("total", cut_duration))
    if not math.isfinite(total) or total <= 0:
        raise ValueError("edit-plan.json total must be a positive number")
    frame_count = round(total * FPS)
    if frame_count <= 0:
        raise ValueError("edit-plan.json total is too short to render a frame")

    cover_path = None
    cover_name = inputs.get("cover_art")
    if cover_name:
        cover_path = resolve_file(workdir, cover_name, "inputs.cover_art")
    envelope = plan.get("audio_envelope", [])
    sections = plan.get("tab_sections", [])
    fonts = resolve_fonts(workdir)
    draw_overlay = load_overlay(workdir)
    output.parent.mkdir(parents=True, exist_ok=True)

    graph = filter_graph(segments, plan.get("audio") or {}, total)
    with tempfile.TemporaryFile() as error_log:
        command = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(raw_video),
        ]
        if audio_path != raw_video:
            command.extend(["-i", str(audio_path)])
            video_index, audio_index = 0, 1
        else:
            video_index, audio_index = 0, 0
        if video_index != 0 or audio_index != 1:
            graph = graph.replace("[1:a]", f"[{audio_index}:a]")
            graph = graph.replace("[0:v]", f"[{video_index}:v]")
        command.extend(
            [
                "-f", "rawvideo", "-pix_fmt", "rgba",
                "-s:v", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "pipe:0",
                "-filter_complex",
                graph
                + f";[base][{2 if audio_path != raw_video else 1}:v]"
                + "overlay=0:0:shortest=1,format=yuv420p[final]",
                "-map", "[final]", "-map", "[audio]",
                "-frames:v", str(frame_count), "-t", f"{total:.6f}",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
                "-preset", "medium", "-movflags", "+faststart",
                "-c:a", "aac", "-b:a", "192k", str(output),
            ]
        )
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=error_log)
        try:
            for frame_index in range(frame_count):
                image = draw_overlay(
                    frame_index / FPS,
                    beat=None,
                    fonts=fonts,
                    envelope=envelope,
                    sections=sections,
                    cover_path=str(cover_path) if cover_path else None,
                )
                if image.size != (WIDTH, HEIGHT):
                    raise ValueError(
                        f"Overlay frame {frame_index} is {image.size}; expected {(WIDTH, HEIGHT)}"
                    )
                if image.mode != "RGBA":
                    image = image.convert("RGBA")
                process.stdin.write(image.tobytes())
            process.stdin.close()
            return_code = process.wait()
        except BaseException:
            if process.stdin and not process.stdin.closed:
                process.stdin.close()
            process.wait()
            raise
        if return_code:
            error_log.seek(0)
            details = error_log.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"ffmpeg failed ({return_code}):\n{details}")
    print(f"Rendered {output} ({frame_count} frames at {FPS} fps)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, default=Path("./work"))
    parser.add_argument("--output", type=Path, default=Path("./out/tpe_reel_final.mp4"))
    args = parser.parse_args()
    try:
        render(args.workdir.resolve(), args.output.resolve())
    except (OSError, ValueError, RuntimeError, ImportError, AttributeError, KeyError) as exc:
        print(f"render_tpe_reel: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
