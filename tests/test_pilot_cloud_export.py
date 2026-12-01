import json, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.pilot_cloud_export import build_exports, write_outputs


def _attempt(i, code):
    return {"id": f"a{i}", "participant_id": code, "subject_id": "math", "topic_id": "math.linear_equations",
            "question_id": f"q{i}", "skill_ids": [], "response": 0, "correct": i % 2, "score": i % 2, "max_score": 1,
            "seconds": 20, "timestamp_utc": f"2026-11-25T10:{i:02d}:00Z", "mode": "topicQuiz",
            "content_version": "2026-11-10.70", "error_type_id": "", "misconception_id": ""}


def test_cloud_rows_become_analyzable_exports(tmp_path):
    tables = {
        "pilot_sessions": [{"participant_code": "P01", "payload": {"variant": "bkt_graph", "consent_at": "2026-11-25T10:00:00Z", "app_version": "t", "content_version": "2026-11-10.70", "bkt_version": "bkt-v0-assumed"}}],
        "pilot_attempts": [{"id": f"a{i}", "participant_code": "P01", "payload": _attempt(i, "P01")} for i in range(25)],
        "pilot_events": [],
        "pilot_surveys": [{"participant_code": "P01", "payload": {"instrument": "SUS", "answers": [4, 2] * 5, "score": 75, "at": "2026-11-25T11:00:00Z"}}],
    }
    exports = build_exports(tables, "2026-11-25T12:00:00Z")
    assert exports["P01"]["variant"] == "bkt_graph" and len(exports["P01"]["attempts"]) == 25
    summary = write_outputs(exports, tmp_path / "in")
    assert summary["sus_mean"] == 75.0 and summary["attempts"] == 25
    assert json.loads((tmp_path / "in" / "vektor-pilot-P01.json").read_text(encoding="utf-8"))["format"] == "vektor-pilot"
    root = Path(__file__).resolve().parents[1]
    run = subprocess.run([sys.executable, str(root / "scripts" / "analyze_pilot.py"), "--input-dir", str(tmp_path / "in"), "--out-dir", str(tmp_path / "out")], capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 0, run.stderr[-800:]


def test_exclude_codes_drops_test_participants_everywhere():
    # P29 = live end-to-end check, P30 = selftest-anon-insert row (task 65, stage 2.9).
    from scripts.pilot_cloud_export import drop_codes, parse_codes
    tables = {
        "pilot_sessions": [{"participant_code": c, "payload": {}} for c in ("P01", "P29")],
        "pilot_attempts": [{"id": f"{c}-{i}", "participant_code": c, "payload": _attempt(i, c)} for c in ("P01", "P29", "P30") for i in range(3)],
        "pilot_events": [{"id": "e1", "participant_code": "P29", "payload": {}}],
        "pilot_surveys": [{"participant_code": "P30", "payload": {"id": "selftest-anon-insert"}}],
    }
    kept, removed = drop_codes(tables, parse_codes(" p29 ,P30"))
    assert {r["participant_code"] for rows in kept.values() for r in rows} == {"P01"}
    assert removed == {"pilot_sessions": 1, "pilot_attempts": 6, "pilot_events": 1, "pilot_surveys": 1}
    assert set(build_exports(kept, "2026-11-25T12:00:00Z")) == {"P01"}


def test_exclude_codes_default_keeps_everything_and_rejects_garbage():
    import pytest
    from scripts.pilot_cloud_export import drop_codes, parse_codes
    tables = {"pilot_attempts": [{"id": "a", "participant_code": "P29", "payload": {}}]}
    kept, removed = drop_codes(tables, parse_codes(""))
    assert kept == tables and removed == {"pilot_attempts": 0}
    with pytest.raises(ValueError):
        parse_codes("P29,DROP TABLE")
