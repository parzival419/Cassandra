import json
import sys

import pytest

from cassandra.environments.farmer_runs import compare, main, record

PROBE = "CASSANDRA_PLANT:a|Entities.Carrot|Soil|None|known|Hay:2:3\n"
RESULT = "CASSANDRA_PLANT_RESULT:a|Entities.Carrot|planted|Carrot\n"


def test_history(tmp_path):
    blocked = PROBE.replace(":a|", ":b|").replace(":2:3", ":2:1")
    log = blocked + PROBE + RESULT
    record(tmp_path, "b", log, probe_only=True)
    record(tmp_path, "a", log)
    with pytest.raises(FileExistsError):
        record(tmp_path, "a", log)
    diff = compare(tmp_path, "b", "a")
    assert diff["preflight"] == {"before": "blocked", "after": "allowed"}
    assert diff["outcome"]["after"] == "planted"
    assert diff["inventory"]["before"] == {"Items.Hay": 1}
    assert "ground" not in diff


@pytest.mark.parametrize("log", [
    PROBE, RESULT + PROBE, PROBE * 2 + RESULT, PROBE + RESULT.rstrip(),
    PROBE + RESULT * 2,
    PROBE + RESULT.replace(":a|", ":other|"), PROBE + RESULT.replace("|Carrot", "|Grass"),
])
def test_bad_evidence(tmp_path, log):
    with pytest.raises(ValueError):
        record(tmp_path, "a", log)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("status", ["blocked", "rejected"])
def test_unsuccessful_trial(tmp_path, status):
    path = record(tmp_path, "a", PROBE + RESULT.replace("planted", status))
    assert f'"outcome": "{status}"' in path.read_text()


@pytest.mark.parametrize("run_id", [None, 1, "", "../a", "a b", "a" * 65])
def test_invalid_id(tmp_path, run_id):
    with pytest.raises(ValueError, match="Run ID"):
        record(tmp_path, run_id, PROBE + RESULT)
    with pytest.raises(ValueError, match="Run ID"):
        compare(tmp_path, run_id, "a")
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("status", ["blocked", "rejected"])
def test_invalid_result_tile(tmp_path, status):
    result = RESULT.replace("planted|Carrot", f"{status}|INVALID_TILE")
    with pytest.raises(ValueError, match="tile entity"):
        record(tmp_path, "a", PROBE + result)
    assert not list(tmp_path.iterdir())


def test_preflight_and_trial_are_independent(tmp_path):
    log = PROBE + RESULT.replace("planted|Carrot", "blocked|None")
    path = record(tmp_path, "a", log)
    data = json.loads(path.read_text())
    assert data["schema_version"] == 1
    assert (data["preflight"], data["outcome"], data["tile_after"]) == (
        "allowed", "blocked", None
    )
    record(tmp_path, "b", log.replace(":a|", ":b|"))
    assert compare(tmp_path, "a", "b") == {}


def test_probe_only_forbids_result(tmp_path):
    with pytest.raises(ValueError):
        record(tmp_path, "a", PROBE + RESULT, probe_only=True)


@pytest.mark.parametrize("field", [
    "schema_version", "recorded_at", "evidence", "blockers", "tile_after",
    "observation.ground", "observation.inventory", "observation.cost", "observation.occupant",
])
def test_incomplete_record_on_either_side(tmp_path, field):
    path = record(tmp_path, "a", PROBE + RESULT)
    record(tmp_path, "b", (PROBE + RESULT).replace(":a|", ":b|"))
    data = json.loads(path.read_text())
    if "." in field:
        del data["observation"][field.split(".")[1]]
    else:
        del data[field]
    path.write_text(json.dumps(data))
    for pair in [("a", "b"), ("b", "a")]:
        with pytest.raises(ValueError):
            compare(tmp_path, *pair)


@pytest.mark.parametrize("field,value", [
    ("schema_version", True), ("schema_version", 2), ("run_id", "b"),
    ("crop", "Entities.Grass"), ("recorded_at", None), ("recorded_at", "2026-01-01"),
    ("evidence", [None]), ("evidence", [PROBE, RESULT, RESULT]),
    ("observation", []), ("blockers", {}), ("outcome", "blocked"),
    ("preflight", "blocked"), ("tile_after", 42),
])
def test_invalid_saved_field(tmp_path, field, value):
    path = record(tmp_path, "a", PROBE + RESULT)
    data = json.loads(path.read_text())
    data[field] = value
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        compare(tmp_path, "a", "a")


def test_boolean_is_not_a_resource_quantity(tmp_path):
    path = record(tmp_path, "a", PROBE.replace(":2:3", ":1:3") + RESULT)
    data = json.loads(path.read_text())
    data["observation"]["cost"]["Items.Hay"] = True
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match="cost"):
        compare(tmp_path, "a", "a")


@pytest.mark.parametrize("text", ["null", "[]", "{"])
def test_malformed_record_cli(tmp_path, monkeypatch, capsys, text):
    (tmp_path / "run-a.json").write_text(text)
    monkeypatch.setattr(sys, "argv", ["farmer_runs", "--root", str(tmp_path), "compare", "a", "b"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert "JSON" in capsys.readouterr().err
