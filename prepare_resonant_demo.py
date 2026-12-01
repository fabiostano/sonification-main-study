"""Import an existing Resonant Body endpoint run as a separate draft catalog."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil

from design import ACOUSTICS, ROOT, load_manifest


AXES = {
    "pitch": ("pitch", "Hz", "Fundamental frequency", "control_fundamental_hz"),
    "brightness": ("brightness", "ratio", "Amplitude multiplier one octave above the brightness pivot",
                   "control_brightness_tilt_db_per_octave"),
    "roughness": ("roughness", "ratio", "Effective fast amplitude modulation depth",
                  "control_effective_roughness_depth"),
    "noisiness": ("noisiness", "ratio", "Added noise RMS divided by tonal RMS", "control_source_hnr_db"),
    "pulse_frequency": ("pulsation", "Hz", "Slow amplitude modulation frequency at fixed depth 0.25",
                        "control_pulsation_hz"),
}


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(source):
    metadata = json.loads(source.with_suffix(".json").read_text(encoding="utf-8"))
    if checksum(source) != metadata["sha256_csv"]:
        raise ValueError("Endpoint CSV checksum mismatch.")
    with source.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    conditions = {(row["target_characteristic"], int(row["condition_level"])): row for row in rows}
    expected = {("reference", 3)} | {(AXES[axis][0], level) for axis in ACOUSTICS for level in (1, 5)}
    if len(rows) != len(expected) or set(conditions) != expected:
        raise ValueError("Expected one reference and ten endpoints.")
    if any(row["base_label"] != "Resonant body drone" or float(row["control_slow_am_depth"]) != .25 for row in rows):
        raise ValueError("Expected Resonant Body renders with pulse depth 0.25.")

    mp3_dir = source.parent / metadata["mp3_directory"]
    assets = ROOT / "_static" / "audio" / "resonant-demo"
    assets.mkdir(parents=True, exist_ok=True)
    imported = {}
    for (target, level), row in conditions.items():
        audio = mp3_dir / f"{target}-{level}.mp3"
        if not audio.is_file() or not audio.stat().st_size:
            raise ValueError(f"Missing endpoint audio: {audio}")
        sha = checksum(audio)
        destination = assets / f"{sha[:24]}.mp3"
        if destination.exists() and checksum(destination) != sha:
            raise ValueError(f"Existing asset checksum mismatch: {destination}")
        if not destination.exists():
            shutil.copyfile(audio, destination)
        imported[target, level] = {
            "stimulus_id": f"resonant_{target}_{level}", "audio": destination.relative_to(ROOT / "_static").as_posix(),
            "sha256": sha, "source_wav_sha256": row["wav_sha256"],
        }

    manifest = {"version": f"resonant-body-demo-{metadata['run_id']}-en", "status": "draft",
                "base_id": metadata["base_id"], "duration_s": float(conditions["reference", 3]["excerpt_duration_s"]),
                "source_endpoint_csv_sha256": metadata["sha256_csv"], "axes": {},
                "attention_checks": load_manifest()["attention_checks"]}
    for axis in ACOUSTICS:
        target, unit, description, column = AXES[axis]
        levels = []
        for condition in ((target, 1), ("reference", 3), (target, 5)):
            raw = conditions[condition][column]
            if axis == "noisiness":
                value = 10 ** (-float(raw) / 20) if raw else 0.0
            elif axis == "brightness":
                value = 10 ** (float(raw) / 20)
            else:
                value = float(raw)
            levels.append({**imported[condition], "physical_value": value})
        manifest["axes"][axis] = {"reference_index": 1, "unit": unit,
                                  "parameter_definition": description, "levels": levels}

    output = ROOT / "stimuli-resonant-demo.json"
    data = json.dumps(manifest, indent=2, allow_nan=False) + "\n"
    if output.exists() and output.read_text(encoding="utf-8") != data:
        raise ValueError(f"Refusing to replace the existing demo catalog: {output}")
    if not output.exists():
        output.write_text(data, encoding="utf-8")
    load_manifest(output)
    print(f"Verified 11 Resonant Body audio files and catalog: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("endpoint_csv", type=Path)
    prepare(parser.parse_args().endpoint_csv.resolve())
