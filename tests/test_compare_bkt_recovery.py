import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.compare_bkt_recovery import differences, main  # noqa: E402


def test_identical_blocks_have_no_differences():
    block = {"rows": [{"n": 20, "mae": {"slip": 0.043}}], "seed": 1}
    assert differences(block, json.loads(json.dumps(block))) == []


def test_any_float_change_is_reported_without_tolerance():
    a = {"rows": [{"mae": {"slip": 0.043}}]}
    b = {"rows": [{"mae": {"slip": 0.0430000001}}]}
    assert differences(a, b) == ["recovery.rows[0].mae.slip: 0.043 ≠ 0.0430000001"]


def test_cli_exit_codes(tmp_path, monkeypatch):
    ref = tmp_path / "a.json"; ref.write_text(json.dumps({"recovery": {"x": 1}}), encoding="utf-8")
    same = tmp_path / "b.json"; same.write_text(json.dumps({"recovery": {"x": 1}, "other": 2}), encoding="utf-8")
    diff = tmp_path / "c.json"; diff.write_text(json.dumps({"recovery": {"x": 2}}), encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", str(ref), str(same)]); assert main() == 0
    monkeypatch.setattr(sys, "argv", ["x", str(ref), str(diff)]); assert main() == 1
