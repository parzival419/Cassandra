"""Exercise CLI privacy boundaries without reading the desktop."""

import json
import runpy
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from cassandra import __main__ as cli


@pytest.fixture
def captures(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    mocks = {}
    for sensor, result in (
        (cli.ClipboardSensor, {"text": "private-clipboard"}),
        (cli.WindowSensor, {"title": "private-document"}),
        (cli.ScreenshotSensor, {"path": "private-image.png"}),
    ):
        capture = Mock(return_value=result)
        monkeypatch.setattr(sensor, "capture", capture)
        mocks[sensor] = capture
    return mocks


def test_default_time_only(captures, tmp_path, monkeypatch):
    assert [s.name for s in cli.build_sensor_registry()] == ["time"]
    store = Mock()
    monkeypatch.setattr(cli, "ObservationStore", store)
    cli.main([])
    store.assert_not_called()
    for capture in captures.values():
        capture.assert_not_called()
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("flag,enabled", [
    ("--clipboard", cli.ClipboardSensor),
    ("--window-title", cli.WindowSensor),
    ("--screenshot", cli.ScreenshotSensor),
])
def test_independent_opt_in(flag, enabled, captures, tmp_path, capsys):
    args = [flag]
    if flag == "--screenshot":
        args.append("--persist")
    cli.main(args)
    for sensor, capture in captures.items():
        assert capture.call_count == int(sensor is enabled)
    assert "private-" not in capsys.readouterr().out
    if "--persist" not in args:
        assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("args", [["--screenshot"], ["--clip"], ["--persist", "--screen"]])
def test_invalid_options_never_capture(args, captures, tmp_path):
    with pytest.raises(SystemExit):
        cli.main(args)
    for capture in captures.values():
        capture.assert_not_called()
    assert not list(tmp_path.iterdir())


def test_details_do_not_enable_storage_or_other_sensors(captures, tmp_path, capsys):
    cli.main(["--clipboard", "--show-details"])
    assert "private-clipboard" in capsys.readouterr().out
    captures[cli.WindowSensor].assert_not_called()
    captures[cli.ScreenshotSensor].assert_not_called()
    assert not list(tmp_path.iterdir())


def test_persist_only_is_time_only(captures):
    cli.main(["--persist"])
    assert cli.ObservationStore().load_latest()["sensors"] == ["time"]
    for capture in captures.values():
        capture.assert_not_called()


def test_history_and_sensor_errors_are_quiet(captures, capsys):
    args = ["--persist", "--clipboard", "--window-title", "--screenshot"]
    cli.main(args)
    saved = json.dumps(cli.ObservationStore().load_latest())
    for value in ("private-document", "private-clipboard", "private-image.png"):
        assert value in saved
    captures[cli.WindowSensor].return_value = {"title": "private-second"}
    captures[cli.ClipboardSensor].side_effect = RuntimeError("private-failure")
    cli.main(args)
    assert list(Path("artifacts/timelines").glob("*.json"))
    assert list(Path("artifacts/episodes").glob("*.json"))
    output = capsys.readouterr()
    assert "private-" not in output.out + output.err
    assert str(Path.cwd()) not in output.out


@pytest.mark.parametrize("script", ["observation.py", "window_controller.py"])
def test_farmer_utilities_require_consent(script, monkeypatch, tmp_path):
    import win32gui

    path = Path(__file__).resolve().parents[1] / "experiments/the-farmer-was-replaced/automation" / script
    enum = Mock()
    monkeypatch.setattr(win32gui, "EnumWindows", enum)
    monkeypatch.setattr(sys, "argv", [script])
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as error:
        runpy.run_path(str(path), run_name="__main__")
    assert error.value.code == 2
    enum.assert_not_called()
    assert not list(tmp_path.iterdir())
