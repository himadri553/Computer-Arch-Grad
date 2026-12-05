"""Tests for src/selfcheck.py, src/report.py and src/main.py."""

import os
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
B1 = os.path.join(HERE, "..", "programs", "b1_array_sum.hex")

from loader import load_program, parse_program  # noqa: E402
from main import EXIT_BAD_INPUT, EXIT_MISMATCH, EXIT_OK, main  # noqa: E402
from report import used_data_addresses  # noqa: E402
from selfcheck import compare_states, format_selfcheck, selfcheck  # noqa: E402


# ---------------------------------------------------------------------------
# selfcheck
# ---------------------------------------------------------------------------
def test_selfcheck_passes_on_b1():
    result = selfcheck(load_program(B1))
    assert result.ok is True
    assert result.mismatches == []
    assert result.functional["data"][10] == 61
    assert result.pipeline["data"][10] == 61


def test_compare_states_reports_each_difference():
    func = {"registers": [0] * 8, "data": [0] * 256, "retired": 5, "halted": True}
    pipe = {"registers": [0, 0, 0, 7, 0, 0, 0, 0], "data": [0] * 255 + [9],
            "retired": 6, "halted": True}
    mismatches = compare_states(func, pipe)
    assert "R3: functional 0, pipeline 7" in mismatches
    assert "[255]: functional 0, pipeline 9" in mismatches
    assert any(m.startswith("retired") for m in mismatches)


def test_compare_states_empty_when_equal():
    state = {"registers": [1] * 8, "data": [2] * 256, "retired": 3, "halted": True}
    assert compare_states(state, dict(state)) == []


def test_format_selfcheck_pass_and_fail_text():
    ok_result = selfcheck(load_program(B1))
    assert format_selfcheck(ok_result).startswith("PASS")
    ok_result.ok = False
    ok_result.mismatches = ["R1: functional 1, pipeline 2"]
    text = format_selfcheck(ok_result)
    assert text.startswith("FAIL")
    assert "R1: functional 1, pipeline 2" in text


# ---------------------------------------------------------------------------
# report helpers
# ---------------------------------------------------------------------------
def test_used_data_includes_program_data_and_changed_cells():
    program = parse_program("0x0000\n.data\n8 1\n")
    data = [0] * 256
    data[8] = 1      # unchanged from .data
    data[20] = 5     # written by the program
    assert used_data_addresses(program, data) == [8, 20] or \
        used_data_addresses(program, data) == [8, 20]
    assert used_data_addresses(program, data) == [8, 20]


# ---------------------------------------------------------------------------
# main (command line)
# ---------------------------------------------------------------------------
def test_pipeline_run_prints_report(capsys):
    code = main([B1])
    out = capsys.readouterr().out
    assert code == EXIT_OK
    assert "Engine: pipeline" in out
    assert "R3 = 61" in out
    assert "[10] = 61" in out
    assert "Cycles:" in out and "CPI:" in out


def test_functional_run_has_no_cycles(capsys):
    code = main(["-functional", B1])
    out = capsys.readouterr().out
    assert code == EXIT_OK
    assert "Engine: functional" in out
    assert "Cycles:" not in out


def test_selfcheck_flag_passes(capsys):
    code = main(["-selfcheck", B1])
    assert code == EXIT_OK
    assert "PASS" in capsys.readouterr().out


def test_missing_file_is_bad_input(capsys):
    code = main(["does_not_exist.hex"])
    assert code == EXIT_BAD_INPUT
    assert "error" in capsys.readouterr().err


def test_bad_program_text_is_bad_input(tmp_path, capsys):
    path = tmp_path / "bad.hex"
    path.write_text("16D0\n", encoding="utf-8")   # missing 0x prefix
    code = main([str(path)])
    assert code == EXIT_BAD_INPUT
    assert "line 1" in capsys.readouterr().err


def test_trace_with_functional_is_rejected(capsys):
    code = main(["-trace", "-functional", B1])
    assert code == EXIT_BAD_INPUT
    assert "-trace" in capsys.readouterr().err


def test_engine_flags_cannot_be_combined():
    with pytest.raises(SystemExit):
        main(["-functional", "-pipeline", B1])


def test_runaway_program_is_a_run_error(tmp_path, capsys):
    path = tmp_path / "loop.hex"
    path.write_text("0xB03F\n0x4000\n0x4000\n", encoding="utf-8")
    code = main(["-limit", "50", str(path)])
    assert code == 3
    assert "error" in capsys.readouterr().err
