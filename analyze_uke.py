#!/usr/bin/env python3
"""Draft ukulele tablature from a TPE edit-plan's trimmed audio."""

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path


TUNINGS = {
    "high-G": {"A": 69, "E": 64, "C": 60, "G": 67},
    "low-G": {"A": 69, "E": 64, "C": 60, "G": 55},
}
STRING_ORDER = ("A", "E", "C", "G")
MAX_FRET = 24
NOTES_PER_SECTION = 6


def resolve_file(workdir, value, description):
    if not value:
        raise ValueError(f"Missing {description}")
    path = (workdir / value).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"{description} not found: {path}")
    return path


def locate_audio(workdir, plan):
    if plan is not None:
        inputs = plan.get("inputs", {})
        audio = plan.get("audio", {})
        for candidate in (
            inputs.get("audio"),
            audio.get("file") if isinstance(audio, dict) else None,
            audio.get("source") if isinstance(audio, dict) else None,
            inputs.get("raw_video"),
        ):
            if candidate:
                return resolve_file(workdir, candidate, "audio source")
        raise ValueError("edit-plan.json does not identify an audio source")
    extensions = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".mp4", ".mov", ".mkv"}
    candidates = sorted(
        path for path in workdir.iterdir()
        if path.is_file() and path.suffix.lower() in extensions
    )
    audio_only = [path for path in candidates if path.suffix.lower() not in {".mp4", ".mov", ".mkv"}]
    if audio_only:
        return audio_only[0]
    if candidates:
        return candidates[0]
    raise FileNotFoundError(f"No raw audio or video file found in {workdir}")


def get_cutmap(plan):
    if plan is None or not plan.get("cutmap"):
        return None
    segments = []
    for item in plan["cutmap"]:
        if not isinstance(item, (list, tuple)) or len(item) < 2:
            raise ValueError(f"Invalid cutmap segment: {item!r}")
        start, end = float(item[0]), float(item[1])
        if not math.isfinite(start) or not math.isfinite(end) or start < 0 or end <= start:
            raise ValueError(f"Invalid cutmap source range: {item!r}")
        segments.append((start, end))
    if not segments:
        return None
    return segments


def make_analysis_audio(source, segments, destination):
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source)]
    if segments:
        filters = []
        labels = []
        for index, (start, end) in enumerate(segments):
            filters.append(
                f"[0:a]atrim=start={start:.6f}:end={end:.6f},"
                f"asetpts=PTS-STARTPTS[a{index}]"
            )
            labels.append(f"[a{index}]")
        filters.append(
            f"{''.join(labels)}concat=n={len(segments)}:v=0:a=1,"
            "aresample=44100,aformat=channel_layouts=mono[out]"
        )
        command.extend(["-filter_complex", ";".join(filters), "-map", "[out]"])
    else:
        command.extend(["-map", "0:a:0", "-vn", "-ac", "1", "-ar", "44100"])
    command.extend(["-c:a", "pcm_s16le", str(destination)])
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f"Could not prepare audio for analysis:\n{result.stderr}")


def get_note_positions(midi_pitch, tuning):
    positions = []
    for string in STRING_ORDER:
        fret = midi_pitch - tuning[string]
        if 0 <= fret <= MAX_FRET:
            positions.append((string, fret))
    return positions


def assign_positions(notes, tuning):
    if not notes:
        return notes
    candidate_sets = [get_note_positions(note["midi"], tuning) for note in notes]
    if any(not candidates for candidates in candidate_sets):
        raise ValueError("Detected pitches fall outside the ukulele's playable range")
    costs = [{position: position[1] * 0.15 for position in candidate_sets[0]}]
    parents = [{}]
    for index in range(1, len(notes)):
        current_costs = {}
        current_parents = {}
        for position in candidate_sets[index]:
            options = []
            for prior, prior_cost in costs[-1].items():
                fret_jump = abs(position[1] - prior[1])
                string_jump = abs(STRING_ORDER.index(position[0]) - STRING_ORDER.index(prior[0]))
                cost = prior_cost + position[1] * 0.15 + fret_jump + string_jump * 0.25
                options.append((cost, prior))
            current_costs[position], current_parents[position] = min(options)
        costs.append(current_costs)
        parents.append(current_parents)
    position = min(costs[-1], key=costs[-1].get)
    chosen = [position]
    for index in range(len(notes) - 1, 0, -1):
        position = parents[index][position]
        chosen.append(position)
    for note, (string, fret) in zip(notes, reversed(chosen)):
        note["string"] = string
        note["fret"] = fret
    return notes


def extract_notes(audio_path):
    os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
    from basic_pitch.inference import predict

    with tempfile.TemporaryDirectory(prefix="tpe-basic-pitch-") as output_dir:
        _, midi_data, _ = predict(
            str(audio_path),
            output_directory=output_dir,
            save_midi=True,
            sonify_midi=False,
        )
    notes = []
    bends = []
    for instrument in midi_data.instruments:
        for note in instrument.notes:
            notes.append(
                {
                    "t": round(float(note.start), 4),
                    "duration": round(float(note.end - note.start), 4),
                    "midi": int(note.pitch),
                    "velocity": int(note.velocity),
                }
            )
        for bend in instrument.pitch_bends:
            bends.append({"t": float(bend.time), "value": int(bend.pitch)})
    notes.sort(key=lambda note: (note["t"], note["midi"]))
    for note in notes:
        start = note["t"]
        end = start + note["duration"]
        note["pitch_bends"] = [
            {"t": round(bend["t"], 4), "value": bend["value"]}
            for bend in bends
            if start <= bend["t"] <= end
        ]
    return notes


def section_notes(notes):
    sections = []
    for offset in range(0, len(notes), NOTES_PER_SECTION):
        group = notes[offset : offset + NOTES_PER_SECTION]
        sections.append(
            {
                "t0": group[0]["t"],
                "t1": round(max(note["t"] + note["duration"] for note in group), 4),
                "notes": group,
            }
        )
    return sections


def analyze(workdir, output, tuning_name):
    plan = None
    plan_path = workdir / "edit-plan.json"
    if plan_path.is_file():
        with plan_path.open(encoding="utf-8") as source:
            plan = json.load(source)
    source_audio = locate_audio(workdir, plan)
    segments = get_cutmap(plan)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="tpe-uke-") as temporary_dir:
        prepared = Path(temporary_dir) / "analysis.wav"
        make_analysis_audio(source_audio, segments, prepared)
        notes = assign_positions(extract_notes(prepared), TUNINGS[tuning_name])
    if not notes:
        raise ValueError("basic-pitch did not detect any notes")
    result = {
        "tab_tuning": ["A", "E", "C", "G"],
        "tab_sections": section_notes(notes),
    }
    with output.open("w", encoding="utf-8") as destination:
        json.dump(result, destination, indent=2, ensure_ascii=False)
        destination.write("\n")
    print(f"Wrote {output} with {len(notes)} notes in {len(result['tab_sections'])} sections")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workdir", type=Path, default=Path("./work"))
    parser.add_argument("--tuning", choices=tuple(TUNINGS), default="high-G")
    parser.add_argument("--output", type=Path, default=Path("./out/tab_draft.json"))
    args = parser.parse_args()
    try:
        analyze(args.workdir.resolve(), args.output.resolve(), args.tuning)
    except (OSError, ValueError, RuntimeError, ImportError, KeyError) as exc:
        print(f"analyze_uke: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
