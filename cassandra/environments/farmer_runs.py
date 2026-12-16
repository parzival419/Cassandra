"""Record and compare tagged Farmer carrot trials without controlling the game."""

import argparse
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from cassandra.environments.farmer_log import game_output_marker
from cassandra.environments.farmer_probe import (
    carrot_trial_source, parse_planting_probe, parse_tile_entity,
    planting_probe_source, verify_carrot_trial,
)
from cassandra.environments.farmer_rules import planting_blockers
from cassandra.research.store import _encode_json, _publish_file

CROP = "Entities.Carrot"
SCHEMA_VERSION = 1


def run_path(root: Path, run_id: str) -> Path:
    if not isinstance(run_id, str):
        raise ValueError("Run ID must be a nonempty string.")
    game_output_marker("run", run_id)
    return root / f"run-{run_id}.json"


def _parse_evidence(run_id: str, output: str, probe_only: bool) -> dict:
    """Require one complete, ordered set of evidence for this run."""
    probe = f"CASSANDRA_PLANT:{run_id}|"
    result = f"CASSANDRA_PLANT_RESULT:{run_id}|"
    lines = [line.lstrip() for line in output.splitlines(keepends=True)
             if line.lstrip().startswith((probe, result))]
    expected = [probe] if probe_only else [probe, result]
    if len(lines) != len(expected) or any(
        not line.startswith(marker) or not line.endswith(("\r", "\n"))
        for line, marker in zip(lines, expected)
    ):
        raise ValueError("Missing, incomplete, repeated or out-of-order run evidence.")
    state = asdict(parse_planting_probe(output, CROP, run_id=run_id))
    blockers = list(planting_blockers(CROP, **state))
    outcome, tile = "probe_only", None
    if not probe_only:
        fields = lines[1].strip().split("|")
        if len(fields) != 4 or fields[1] != CROP or not fields[3]:
            raise ValueError("Invalid carrot result.")
        outcome, tile = fields[2:]
        if outcome == "planted":
            verify_carrot_trial(output, run_id=run_id)
        elif outcome not in {"blocked", "rejected"}:
            raise ValueError("Unknown trial outcome.")
        tile = parse_tile_entity(tile)
    return {
        "crop": CROP, "observation": state, "blockers": blockers,
        "preflight": "blocked" if blockers else "allowed",
        "outcome": outcome, "tile_after": tile, "evidence": lines,
    }


def record(root: Path, run_id: str, output: str, *, probe_only: bool = False) -> Path:
    path = run_path(root, run_id)
    data = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id, "recorded_at": datetime.now(timezone.utc).isoformat(),
        **_parse_evidence(run_id, output, probe_only),
    }
    root.mkdir(parents=True, exist_ok=True)
    _publish_file(path, _encode_json(data))
    return path


def _load(root: Path, run_id: str) -> dict:
    text = run_path(root, run_id).read_text(encoding="utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON for run {run_id}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Run {run_id} must be a JSON object.")
    version = data.get("schema_version")
    if type(version) is not int or version != SCHEMA_VERSION:
        raise ValueError(f"Run {run_id} has a missing or unsupported schema_version.")
    if data.get("run_id") != run_id or data.get("crop") != CROP:
        raise ValueError(f"Run identity mismatch for {run_id}.")
    try:
        timestamp = datetime.fromisoformat(data.get("recorded_at"))
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid recorded_at for run {run_id}.") from exc
    if timestamp.tzinfo is None:
        raise ValueError(f"Missing recorded_at timezone for run {run_id}.")

    lines = data.get("evidence")
    if not isinstance(lines, list) or not all(isinstance(line, str) for line in lines):
        raise ValueError(f"Invalid evidence for run {run_id}.")
    expected = _parse_evidence(run_id, "".join(lines), data.get("outcome") == "probe_only")
    if data.keys() != expected.keys() | {"schema_version", "run_id", "recorded_at"}:
        raise ValueError(f"Missing or unexpected fields in run {run_id}.")
    # Python equates True with 1. Resource quantities must be JSON numbers.
    observation = data["observation"]
    if not isinstance(observation, dict):
        raise ValueError(f"Invalid observation for run {run_id}.")
    for field in ("cost", "inventory"):
        amounts = observation.get(field)
        if field == "cost" and amounts is None:
            continue
        if not isinstance(amounts, dict) or any(
            type(value) not in (int, float) for value in amounts.values()
        ):
            raise ValueError(f"Invalid {field} for run {run_id}.")
    for field, value in expected.items():
        if data[field] != value:
            raise ValueError(f"Run {run_id} field {field} does not match its evidence.")
    return {**observation, **{
        key: data[key] for key in ("preflight", "blockers", "outcome", "tile_after")
    }}


def compare(root: Path, before: str, after: str) -> dict:
    """Compare observations and decisions, ignoring timestamps and raw log text."""
    a, b = _load(root, before), _load(root, after)
    return {key: {"before": value, "after": b[key]}
            for key, value in a.items() if value != b[key]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("artifacts/farmer/runs"))
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("source", "record", "compare"):
        sub = commands.add_parser(name)
        sub.add_argument("run_id")
        if name == "compare":
            sub.add_argument("after")
        else:
            sub.add_argument("--trial", action="store_true", help="include guarded planting")
            if name == "record":
                sub.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "source":
            source = planting_probe_source(CROP, run_id=args.run_id)
            if args.trial:
                source += carrot_trial_source(run_id=args.run_id)
            print(source, end="")
        elif args.command == "record":
            print(record(args.root, args.run_id, args.output.read_text(encoding="utf-8-sig"),
                         probe_only=not args.trial))
        else:
            print(json.dumps(compare(args.root, args.run_id, args.after), indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
