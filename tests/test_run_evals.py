"""Tests for the effort option of evals/run_evals.py. They never start claude: subprocess.run
is replaced, so they cost nothing."""

import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("duckdb")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evals"))

import run_evals  # noqa: E402

CASE = {"transaction_id": "ead32a979a6af20a224f530252e53e4b", "database": "main"}


def capture_command(monkeypatch, name):
    seen = {}

    def fake_run(command, **_):
        seen["command"] = command

        class Done:
            stdout = json.dumps({"result": "ok", "total_cost_usd": 0.0, "duration_ms": 1})
            stderr = ""

        return Done()

    monkeypatch.setattr(run_evals.subprocess, "run", fake_run)
    run_evals.run_agent(name, CASE)
    return seen["command"]


def test_names_round_trip():
    assert run_evals.run_name("sonnet") == "sonnet"
    assert run_evals.run_name("sonnet", "low") == "sonnet@low"
    assert run_evals.split_name("sonnet@low") == ("sonnet", "low")
    assert run_evals.split_name("sonnet") == ("sonnet", None)
    assert run_evals.run_name("haiku", None, "skill2") == "haiku+skill2"
    assert run_evals.run_name("sonnet", "low", "skill2") == "sonnet@low+skill2"
    assert run_evals.split_name("sonnet@low+skill2") == ("sonnet", "low")
    assert run_evals.split_name("haiku+skill2") == ("haiku", None)


def test_an_effort_run_passes_the_plain_model_and_the_effort_flag(monkeypatch):
    command = capture_command(monkeypatch, "sonnet@medium")
    assert command[command.index("--model") + 1] == "sonnet"  # not "sonnet@medium"
    assert command[command.index("--effort") + 1] == "medium"


def test_a_run_without_effort_leaves_claudes_default(monkeypatch):
    command = capture_command(monkeypatch, "haiku")
    assert "--effort" not in command
    assert command[command.index("--model") + 1] == "haiku"
