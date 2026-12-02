"""Backend checks: python3 -m unittest discover -s tests"""
import json
import copy
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.app.content import all_topics, load_content, validate_content  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from review_status import (assert_draft_or_teacher_reviewed, pilot_lesson_check_ids,  # noqa: E402
                           pilot_lesson_topic_ids)
from scripts.audit_content import audit_content  # noqa: E402
from scripts.check_official_languages import index_errors, strict_question_errors  # noqa: E402
from scripts.build_static import build as build_static, pilot_app_source, seed_for_build  # noqa: E402
from scripts.analyze_pilot import SYNTHETIC_BANNER, analyze as analyze_pilot  # noqa: E402
from scripts.make_synthetic_attempts import generate as make_synthetic_attempts  # noqa: E402
from backend.app.engine import BKTParameters, spread_to_prerequisites, update_mastery  # noqa: E402
from backend.app.graph import GraphCycleError, assert_acyclic, find_cycle  # noqa: E402
from backend.app.irt import estimate_ability, probability_correct  # noqa: E402
from backend.app.recommenders import recommend  # noqa: E402
from scripts.evaluate_recommenders import (bootstrap_ci, evaluate as evaluate_recommenders,
                                           metrics as recommender_metrics, prospective_recommendation_metrics,
                                           random_topic_sample, temporal_test_target_ids, read_csv as read_attempt_csv,
                                           read_input_dir)  # noqa: E402

FIXTURE = json.loads((ROOT / "tests" / "fixtures" / "bkt_sequence.json").read_text(encoding="utf-8"))
# The only set of BKT numbers: the same file the browser and the API read.
PARAMS = BKTParameters.from_dict(load_content()["models"]["bkt"])
RECOMMENDER_FIXTURE = json.loads((ROOT / "tests" / "fixtures" / "recommender_synthetic.json").read_text(encoding="utf-8"))


class RecommenderTests(unittest.TestCase):
    def test_placement_attempts_update_history_but_are_not_test_targets(self):
        events = [
            {"id": "p1", "mode": "placement"},
            {"id": "q1", "mode": "learn"},
            {"id": "q2", "mode": "learn"},
            {"id": "p2", "mode": "placement"},
            {"id": "q3", "mode": "learn"},
            {"id": "q4", "mode": "learn"},
        ]
        self.assertEqual(temporal_test_target_ids(events, 0.5), {"q3", "q4"})

    def test_all_four_recommenders_match_frozen_parity_fixture(self):
        fixture = RECOMMENDER_FIXTURE
        attempts = fixture["attempts"][:-1]  # the exam row is intentionally excluded
        expected = {
            "fixed": ["c", "d", "a"],
            "frequency": ["b", "c", "d"],
            "bkt": ["b", "c", "d"],
            "bkt_graph": ["b", "c", "d"],
        }
        for variant, ranking in expected.items():
            with self.subTest(variant=variant):
                self.assertEqual(recommend(variant, fixture["topics"], attempts, fixture["params"], fixture["now_ms"]), ranking)

    def test_graph_recommender_surfaces_an_unseen_activated_prerequisite(self):
        now = 1_700_000_000_000
        topics = [{"id": "a", "title": "Base", "requires": []}, {"id": "b", "title": "Child", "requires": ["a"]}]
        topics += [{"id": tid, "title": tid, "requires": []} for tid in "cdefgh"]
        attempts = []
        for tid in "cdefgh":
            for i in range(12):
                attempts.append({"id": f"{tid}{i}", "topic": tid, "correct": True, "mode": "learn", "timestamp": now - 1000 - i})
        for i, correct in enumerate((True, True, False, False)):
            attempts.append({"id": f"b{i}", "topic": "b", "correct": correct, "mode": "learn", "timestamp": now - 100 + i})
        params = load_content()["models"]["bkt"]
        bkt_rank = recommend("bkt", topics, attempts, params, now, 3)
        graph_rank = recommend("bkt_graph", topics, attempts, params, now, 3)
        self.assertGreater(bkt_rank.index("a"), bkt_rank.index("b"))
        self.assertLess(graph_rank.index("a"), graph_rank.index("b"))

    def test_mastered_topic_review_schedule_uses_3_7_14_day_intervals(self):
        from backend.app.recommenders import mastery_review_status
        now = 1_800_000_000_000
        rows = [{"topic": "x", "correct": True, "mode": "learn", "timestamp": now - 2 * 86400000 + i * 86400000} for i in range(3)]
        self.assertEqual(mastery_review_status(rows, "x", {"p": .9, "n": 3}, now),
                         {"mastered": True, "due": False, "dueAt": now + 3 * 86400000, "intervalDays": 3})
        rows.append({"topic": "x", "correct": True, "mode": "lesson", "timestamp": now + 3 * 86400000})
        self.assertEqual(mastery_review_status(rows, "x", {"p": .95, "n": 4}, now + 8 * 86400000),
                         {"mastered": True, "due": False, "dueAt": now + 10 * 86400000, "intervalDays": 7})

    def test_prediction_metrics_hand_calculated_and_single_class(self):
        result = recommender_metrics([1, 0], [0.8, 0.2])
        self.assertEqual(result["auc_roc"], 1.0)
        self.assertAlmostEqual(result["brier"], 0.04)
        self.assertAlmostEqual(result["rmse"], 0.2)
        self.assertEqual(recommender_metrics([1, 0], [0.5, 0.5])["auc_roc"], 0.5)
        one_class = recommender_metrics([1, 1], [0.8, 0.7])
        self.assertIsNone(one_class["auc_roc"])
        self.assertIn("недостатньо даних", one_class["note"])

    def test_synthetic_evaluation_is_deterministic_and_keeps_bkt_graph_probabilities_equal(self):
        fixture = RECOMMENDER_FIXTURE
        content = {"content_version": "synthetic-test", "models": {"bkt": fixture["params"]},
                   "subjects": [{"id": "test", "topics": fixture["topics"]}]}
        rows = [{**row, "subject": "test"} for row in fixture["attempts"]]
        first = evaluate_recommenders(rows, content, seed=17)
        second = evaluate_recommenders(rows, content, seed=17)
        self.assertEqual(first, second)
        self.assertEqual(first["metadata"]["seed"], 17)
        self.assertEqual(first["variants"]["bkt"]["brier"], first["variants"]["bkt_graph"]["brier"])
        self.assertEqual(first["variants"]["bkt"]["auc_roc"], first["variants"]["bkt_graph"]["auc_roc"])

    def test_browser_csv_schema_is_read_without_manual_changes(self):
        header = "participant_id,subject_id,topic_id,question_id,response,correct,score,max_score,timestamp_utc,mode,content_version,error_type_id\n"
        row = 'uuid-1,math,math.linear_equations,m1,"x, y",0,0,1,2026-11-07T12:00:00.000Z,learn,2026-11-07.41,sign_error\n'
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "attempts.csv"
            path.write_text(header + row, encoding="utf-8")
            parsed = read_attempt_csv(path)
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["participant_id"], "uuid-1")
        self.assertFalse(parsed[0]["correct"])
        self.assertEqual(parsed[0]["mode"], "learn")

    def test_csv_seconds_is_optional_and_read_when_present(self):
        old = "participant_id,subject_id,topic_id,correct,timestamp_utc,mode\nuuid,math,m,1,2026-11-07T12:00:00Z,learn\n"
        new = "participant_id,subject_id,topic_id,correct,timestamp_utc,mode,seconds\nuuid,math,m,1,2026-11-07T12:00:00Z,learn,12.5\n"
        with tempfile.TemporaryDirectory() as folder:
            paths = [Path(folder) / "old.csv", Path(folder) / "new.csv"]
            for path, text in zip(paths, (old, new)):
                path.write_text(text, encoding="utf-8")
            self.assertIsNone(read_attempt_csv(paths[0])[0]["seconds"])
            self.assertEqual(read_attempt_csv(paths[1])[0]["seconds"], 12.5)

    def test_bootstrap_ci_is_reproducible_and_requires_five_participants(self):
        small = {f"p{i}": {"hit": [1, 1]} for i in range(4)}
        self.assertEqual(bootstrap_ci(small, "hit_at_3", 9)["note"], "CI: недостатньо учасників")
        enough = {f"p{i}": {"hit": [i % 2, 1]} for i in range(8)}
        self.assertEqual(bootstrap_ci(enough, "hit_at_3", 9), bootstrap_ci(enough, "hit_at_3", 9))
        self.assertGreaterEqual(bootstrap_ci(enough, "hit_at_3", 9)["low"], 0)
        topics = [f"t{i}" for i in range(12)]
        self.assertEqual(random_topic_sample(topics, __import__("random").Random(9)), random_topic_sample(topics, __import__("random").Random(9)))
        self.assertNotEqual(random_topic_sample(topics, __import__("random").Random(9)), random_topic_sample(topics, __import__("random").Random(10)))

    def test_cli_synthetic_csv_is_deterministic_and_clearly_labeled(self):
        fixture_csv = ROOT / "tests" / "fixtures" / "attempts_synthetic.csv"
        with tempfile.TemporaryDirectory() as folder:
            reports = []
            for i in (1, 2):
                json_path, md_path = Path(folder) / f"r{i}.json", Path(folder) / f"r{i}.md"
                run = subprocess.run([sys.executable, str(ROOT / "scripts" / "evaluate_recommenders.py"),
                                      "--input", str(fixture_csv), "--seed", "17", "--synthetic",
                                      "--json", str(json_path), "--markdown", str(md_path)],
                                     cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True)
                self.assertTrue(run.stdout.startswith("СИНТЕТИЧНІ ДАНІ — НЕ РЕЗУЛЬТАТ ПІЛОТУ"))
                self.assertTrue(md_path.read_text(encoding="utf-8").startswith("СИНТЕТИЧНІ ДАНІ — НЕ РЕЗУЛЬТАТ ПІЛОТУ"))
                reports.append(json.loads(json_path.read_text(encoding="utf-8")))
            self.assertEqual(reports[0], reports[1])
            # The lesson observation is now an allowed mastery observation; exam remains excluded.
            self.assertEqual(reports[0]["metadata"]["eligible_attempts"], 9)

    def test_synthetic_flag_is_inferred_from_csv_metadata(self):
        fixture_csv = ROOT / "tests" / "fixtures" / "attempts_synthetic.csv"
        with tempfile.TemporaryDirectory() as folder:
            run = subprocess.run([sys.executable, str(ROOT / "scripts" / "evaluate_recommenders.py"),
                                  "--input", str(fixture_csv), "--json", str(Path(folder) / "r.json"),
                                  "--markdown", str(Path(folder) / "r.md")],
                                 cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True)
            self.assertTrue(run.stdout.startswith("СИНТЕТИЧНІ ДАНІ — НЕ РЕЗУЛЬТАТ ПІЛОТУ"))

    def test_pilot_json_import_deduplicates_attempts_and_measures_followup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            payload = {
                "format": "vektor-pilot", "version": 1, "participantId": "P07",
                "recommendationEvents": [{"id": "r1", "participantId": "P07", "timestamp": 1794052800000,
                                          "variant": "frequency", "action": "shown", "shownTopicIds": ["math.linear_equations"]}],
                "attempts": [{"id": "a1", "participant_id": "P07", "subject_id": "math", "topic_id": "math.linear_equations",
                              "question_id": "m3", "response": "x=3", "correct": 1, "seconds": 40,
                              "timestamp_utc": "2026-11-07T13:00:00.000Z", "mode": "learn", "content_version": "c1"}],
            }
            (root / "vektor-pilot-P07-2026-11-07.json").write_text(json.dumps(payload), encoding="utf-8")
            (root / "duplicate.csv").write_text("participant_id,subject_id,topic_id,question_id,response,correct,timestamp_utc,mode\nP07,math,math.linear_equations,m3,x=3,1,2026-11-07T13:00:00Z,learn\n", encoding="utf-8")
            rows, events = read_input_dir(root)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["id"], "a1")
            result = prospective_recommendation_metrics(rows, events)
            self.assertEqual(result["frequency"]["shown_topics"], 1)
            self.assertEqual(result["frequency"]["correct_rate_7d"], 1.0)
            self.assertIn("недостатньо даних", result["frequency"]["note"])

    def test_pilot_import_rejects_unknown_schema(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "vektor-pilot-bad.json").write_text('{"format":"other","version":1}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Непідтримуваний файл пілоту"):
                read_input_dir(root)


class OfficialLanguageCheckTests(unittest.TestCase):
    def test_history_demo_imports_and_omissions_account_for_every_number(self):
        root = Path(__file__).resolve().parents[1]
        # Claude 2026-11-17: +12 (2023), +3 (2024), +3 (2026) transcribed from UCOYAO PDFs; the rest stay in `omitted` with reasons.
        expected_imported = {2023: 20, 2024: 25, 2026: 23}
        for year, imported_count in expected_imported.items():
            bank = json.loads((root / f"data/official/history/nmt-{year}-demo.json").read_text(encoding="utf-8"))
            imported = [row["original_number"] for row in bank["questions"]]
            omitted = [row["original_number"] for row in bank["omitted"]]
            self.assertEqual(len(imported), imported_count)
            self.assertEqual(sorted(imported + omitted), list(range(1, 31)), f"history {year} coverage")
            self.assertEqual(len(set(imported + omitted)), 30, f"history {year} duplicate/missing position")
            self.assertTrue(all(row.get("reason") and row.get("status") == "omitted" for row in bank["omitted"]))

    def test_matching_uses_right_choices_and_embedded_text_as_reading_source(self):
        root = Path(__file__).resolve().parents[1]
        bank = json.loads((root / "data/official/english/nmt-2023-demo.json").read_text(encoding="utf-8"))
        q = next(item for item in bank["questions"] if item["id"] == "official-nmt23-english-01")
        errors = strict_question_errors(q)
        self.assertNotIn("choice count differs from PDF", errors)
        self.assertNotIn("reading question missing stimulus", errors)

    def test_nmt23_english_adapted_demo_covers_all_32_scored_positions_and_keys(self):
        root = Path(__file__).resolve().parents[1]
        bank = json.loads((root / "data/official/english/nmt-2023-demo.json").read_text(encoding="utf-8"))
        questions = bank["questions"]
        covered = []
        for question in questions:
            covered.extend(question.get("original_numbers", [question["original_number"]]))
        self.assertEqual(sorted(covered), list(range(1, 33)))
        self.assertEqual(sum(question["points"] for question in questions), 32)
        self.assertTrue(all(question["pilot_scope"] is False for question in questions))
        # Офіційні завдання: draft або reviewed іменованим учителем (import_official_review.py).
        for question in questions:
            assert_draft_or_teacher_reviewed(self, question)
        by_id = {question["id"]: question for question in questions}
        self.assertEqual([by_id[f"official-nmt23-english-{n:02d}"]["answer"] for n in range(6, 11)], [2, 0, 1, 3, 2])
        self.assertEqual(by_id["official-nmt23-english-11-13"]["answer"], {"0": 5, "1": 1, "2": 4})
        self.assertEqual(by_id["official-nmt23-english-14-16"]["answer"], {"0": 0, "1": 3, "2": 7})
        self.assertTrue(all(question.get("stimulus_id") or (question.get("type") == "matching" and all(len(str(item)) >= 35 for item in question.get("left", []))) for question in questions if question.get("topic") == "eng.reading"))

    def test_official_language_index_must_match_bank_question_count(self):
        root = Path(__file__).resolve().parents[1]
        language_dir = root / "data/official/english"
        self.assertEqual(index_errors(language_dir), [])
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            index = json.loads((language_dir / "index.json").read_text(encoding="utf-8"))
            entry = next(row for row in index["banks"] if row["file"] == "nmt-2023-demo.json")
            (target / "nmt-2023-demo.json").write_text((language_dir / "nmt-2023-demo.json").read_text(encoding="utf-8"), encoding="utf-8")
            index["banks"] = [entry]
            entry["questions"] += 1
            (target / "index.json").write_text(json.dumps(index), encoding="utf-8")
            self.assertIn("question count mismatch", "\n".join(index_errors(target)))

class ContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._seed_content = load_content()
        cls._seed_audit = audit_content(cls._seed_content)

    def _scoped_content(self, subject_id=None, topic_id=None, keep_cards=False):
        import copy
        base = self._seed_content
        scoped = {
            k: copy.deepcopy(v)
            for k, v in base.items()
            if k not in {"subjects", "cards"}
        }
        scoped["cards"] = copy.deepcopy(base.get("cards", [])) if keep_cards else []
        subjects = []
        for s in base.get("subjects", []):
            if subject_id is not None and s.get("id") != subject_id:
                continue
            s_copy = copy.deepcopy(s)
            if topic_id is not None:
                s_copy["topics"] = [t for t in s_copy.get("topics", []) if t.get("id") == topic_id]
                s_copy["questions"] = [q for q in s_copy.get("questions", []) if q.get("topic") == topic_id]
            subjects.append(s_copy)
            if subject_id is not None:
                break
        scoped["subjects"] = subjects
        return scoped

    def test_analysis_builds_bannered_tables_and_svg_charts_on_synthetic_data(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            inputs, output = root / "inputs", root / "report"
            inputs.mkdir()
            make_synthetic_attempts(2, 3, 7, inputs / "attempts.csv")
            summary = analyze_pilot(inputs, output, seed=4, min_attempts=1)
            self.assertTrue(summary["synthetic"])
            self.assertEqual(summary["participants"]["total"], 2)
            report = (output / "report.md").read_text(encoding="utf-8")
            payload = json.loads((output / "summary.json").read_text(encoding="utf-8"))
            self.assertIn(SYNTHETIC_BANNER, report)
            self.assertEqual(payload["banner"], SYNTHETIC_BANNER)
            self.assertEqual(len(list(output.glob("*.svg"))), 5)
            import xml.etree.ElementTree as ET
            for chart in output.glob("*.svg"):
                tree = ET.parse(chart)
                self.assertIn(SYNTHETIC_BANNER, "".join(tree.getroot().itertext()))
            self.assertIn("accuracy_by_day.svg", report)
            self.assertIn("prerequisite_edges.svg", report)
            self.assertIn("Спроб на учасника", report)

    def test_analysis_refuses_mixed_synthetic_and_real_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            inputs = root / "inputs"; inputs.mkdir()
            make_synthetic_attempts(1, 1, 1, inputs / "synthetic.csv")
            (inputs / "real.csv").write_text(
                "participant_id,subject_id,topic_id,question_id,response,correct,timestamp_utc,mode,content_version\n"
                "P01,math,math.linear_equations,m1,A,1,2026-11-07T10:00:00Z,learn,c1\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "змішані синтетичні та реальні"):
                analyze_pilot(inputs, root / "out", min_attempts=1)

    def test_analysis_handles_a_minimal_single_participant_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            inputs = root / "inputs"; inputs.mkdir()
            make_synthetic_attempts(1, 1, 3, inputs / "minimal.csv")
            result = analyze_pilot(inputs, root / "out", seed=2, min_attempts=1)
            self.assertEqual(result["participants"]["total"], 1)
            self.assertEqual(result["attempts"]["total"], 3)
            self.assertTrue(any("Мала кількість учасників" in warning for warning in result["warnings"]))

    def test_static_build_has_relative_content_and_root_service_worker_scope(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as folder:
            output = Path(folder) / "site"
            build_static(output)
            app = (output / "app.js").read_text(encoding="utf-8")
            loader = (output / "content_loader.js").read_text(encoding="utf-8")
            sw = (output / "sw.js").read_text(encoding="utf-8")
            manifest = json.loads((output / "manifest.webmanifest").read_text(encoding="utf-8"))
            self.assertIn("'./data/seed_content.json'", loader)
            self.assertIn("'./data/generated/math_items.json'", loader)
            self.assertIn("'./data/official/math/index.json'", loader)
            self.assertIn("'./data/seed_content.json'", sw)
            self.assertIn("'./data/generated/math_items.json'", sw)
            self.assertIn("'./data/english/vocab_1000.json'", sw)
            self.assertNotIn("'../data/english/vocab_1000.json'", sw)
            self.assertIn("'./data/official/math/index.json'", sw)
            self.assertTrue((output / "data/course/math/syllabus.json").is_file())
            self.assertTrue((output / "data/reference/history.json").is_file())
            self.assertTrue((output / "data/english/vocab_1000.json").is_file())
            self.assertNotIn("'../data/", app)
            self.assertNotIn('"../data/', app)
            # Task 65: lesson illustrations 404'd on Pages because course.js built `../` + path apart from `data/`,
            # so the build rewrite missed it. Every built module must point at data/ inside the build folder.
            course = (output / "course.js").read_text(encoding="utf-8")
            self.assertIn("`./data/course/${match[1]}`", course)
            for module in output.rglob("*.js"):
                self.assertNotRegex(module.read_text(encoding="utf-8"), r"['\"`]\.\./data/", module.name)
            self.assertEqual(manifest["scope"], "./")
            self.assertTrue((output / "index.html").is_file())
            self.assertTrue((output / "data" / "seed_content.json").is_file())
            self.assertTrue((output / "data" / "generated" / "math_items.json").is_file())
            self.assertTrue((output / "data" / "official" / "math" / "nmt-2026-demo.json").is_file())
            self.assertTrue((output / "data" / "official" / "math" / "nmt-2023-demo.json").is_file())
            self.assertTrue((output / "icons.svg").is_file())
            self.assertTrue((output / "data" / "official" / "math" / "nmt-2024-demo.json").is_file())
            self.assertTrue((output / "data" / "official" / "math" / "nmt-2025-lrc-math-1.json").is_file())
            self.assertTrue((output / "data" / "official" / "math" / "nmt-2025-lrc-math-2.json").is_file())
            self.assertEqual(json.loads((output / "BUILD_STATUS.json").read_text(encoding="utf-8"))["status"], "draft-not-for-pilot")
            for year in (2019, 2020, 2021):
                self.assertTrue((output / "data" / "official" / "math" / f"zno-{year}-math-main.json").is_file())
            self.assertTrue((output / "data" / "official" / "math" / "index.json").is_file())
            self.assertTrue((output / "vendor" / "katex" / "katex.min.js").is_file())
            (output / "user-file.txt").write_text("keep", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "сторонні файли"):
                build_static(output)

    def test_frozen_math_pilot_copy_contains_only_math_subject_content(self):
        seed = json.loads((ROOT / "data/seed_content.json").read_text(encoding="utf-8"))
        filtered = seed_for_build(seed, {"pilot_scope": ["math"]})
        self.assertEqual([subject["id"] for subject in filtered["subjects"]], ["math"])
        self.assertTrue(all(card["subject"] == "math" for card in filtered["cards"]))
        self.assertTrue(all(key.startswith("math:") for key in filtered["task_guides"]))
        self.assertEqual(len(seed["subjects"]), 4, "the source content must not be mutated")
        original = "const pilotRequested = new URLSearchParams(location.search).get('pilot') === '1';"
        self.assertEqual(pilot_app_source(original, {"pilot_scope": ["math"]}), "const pilotRequested = true;")
        self.assertEqual(pilot_app_source(original, None), original)

    def test_math_teacher_packet_is_compact_fresh_and_excludes_frozen_demo(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "math_review.md"
            run = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_review_packet.py"),
                                  "--subject", "math", "--out", str(output)],
                                 cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True)
            packet = output.read_text(encoding="utf-8")
            self.assertIn("Пакет предметної перевірки: Математика", packet)
            self.assertIn("**Ключ:**", packet)
            self.assertIn("**Пояснення:**", packet)
            self.assertIn("☐ ОК  ☐ Виправити", packet)
            self.assertNotIn("`m1`", packet)
            checked = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_review_packet.py"),
                                      "--subject", "math", "--out", str(output), "--check"],
                                     cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True)
            self.assertIn("актуальний", checked.stdout)

    def test_math_template_packet_contains_skill_map_distractors_and_two_examples(self):
        from scripts.build_review_packet import build_template_review_packet
        packet, csv_text = build_template_review_packet()
        self.assertIn("Розв’язання словами", packet)
        self.assertIn("типове хибне уявлення", packet)
        self.assertIn("Навичка | Передумови | Чому потрібні", packet)
        self.assertIn("Рівносильне перенесення доданків", packet)
        self.assertIn("Два приклади (ключ позначено)", packet)
        self.assertIn("docs/pilot/math_templates_review.csv", packet)
        self.assertNotIn("Три згенеровані приклади", packet)
        self.assertEqual(csv_text.splitlines()[0], "template_id,verdict,comment")
        self.assertEqual(len(csv_text.splitlines()) - 1, 26)

    def test_content_auditor_has_no_hard_errors_on_seed(self):
        errors, warnings = self._seed_audit
        self.assertEqual(errors, [])
        self.assertIn("history-source-candidate[h1]", "\n".join(warnings))
        self.assertNotIn("history-source-candidate[h4]", "\n".join(warnings))
        # Generated-task warnings are advisory; the current bank intentionally
        # includes generated items so the audit must not treat their IDs as an
        # error condition.

    def test_lesson_leak_audit_ignores_shared_words_from_matching_stem(self):
        errors, _ = self._seed_audit
        self.assertNotIn(
            "lesson-text-answers[math.geometry/official-nmt25-math-1-18]",
            "\n".join(errors),
        )

    def test_content_auditor_rejects_math_explanation_boilerplate(self):
        content = self._scoped_content("math")
        question = next(q for subject in content["subjects"] for q in subject["questions"]
                        if q.get("id") == "official-nmt24-math-01")
        question["explanation"] = "Обчислимо результат. Відповідь — 4."
        errors, _ = audit_content(content)
        self.assertIn("official-math-explanation-boilerplate[official-nmt24-math-01]", "\n".join(errors))

    def test_content_auditor_rejects_service_prefix_on_cards(self):
        content = self._scoped_content("math", "math.vectors", keep_cards=True)
        card = next(card for card in content["cards"] if card.get("id") == "card-vector-length")
        card["back"] = "Українське правило: довжина вектора дорівнює √(a²+b²)."
        errors, _ = audit_content(content)
        self.assertIn("card-service-prefix[card-vector-length.back]", "\n".join(errors))

    def test_content_auditor_flags_short_vague_official_ukrainian_explanation(self):
        content = self._scoped_content("ukrainian")
        question = next(q for subject in content["subjects"] for q in subject["questions"]
                        if q.get("id") == "official-nmt26-ukr-15")
        question["explanation"] = "Правильний варіант — Д."
        _, warnings = audit_content(content)
        self.assertIn("official-ukrainian-rule-vague[official-nmt26-ukr-15]", "\n".join(warnings))

    def test_content_auditor_rejects_official_graphic_reference_without_art(self):
        content = self._scoped_content("math")
        question = next(q for subject in content["subjects"] for q in subject["questions"]
                        if q.get("id") == "official-zno2019-math-07")
        question.pop("illustration_svg", None)
        question.pop("illustration_alt", None)
        errors, _ = audit_content(content)
        self.assertIn("official-missing-illustration[official-zno2019-math-07]", "\n".join(errors))

    def test_content_auditor_warns_about_stock_official_math_explanations(self):
        content = self._scoped_content("math")
        question = next(q for subject in content["subjects"] for q in subject["questions"]
                        if q.get("id") == "official-nmt24-math-01")
        question["explanation"] = "Це випливає з правила або факту, який перевіряє саме це завдання."
        warnings = "\n".join(audit_content(content)[1])
        self.assertIn("official-explanation-generic[official-nmt24-math-01]", warnings)

    def test_official_tasks_have_page_level_transcription_provenance(self):
        content = load_content()
        official = [q for subject in content["subjects"] for q in subject["questions"]
                    if str(q.get("source", "")).startswith(("zno-", "ucocyao-"))]
        self.assertGreaterEqual(len(official), 43)
        self.assertTrue(all(isinstance(q.get("transcription", {}).get("pdf_page"), int) and
                            q["transcription"].get("checked_by") in {"codex", "claude"} and  # Claude 2026-11-17: Claude-made page transcriptions are labelled honestly
                            q["transcription"].get("method") in {"page_image", "pdf_text", "adapted_from_page_image", "reconstructed_from_key"} for q in official))
        # "reconstructed_from_key" added by Claude 2026-11-16: official-nmt24-ukrainian-02 is rebuilt from the official key and
        # the official NMT stress list because the source page is not in the repo; it is labelled honestly instead of "page_image".

    def test_content_auditor_detects_each_quality_category(self):
        # Synthetic mutation cases run on scoped subject/topic slices for speed while preserving exact auditor rules.
        # 1. Skewed answer positions.
        content = self._scoped_content("math")
        for subject in content["subjects"]:
            if subject["id"] == "math":
                for q in subject["questions"]:
                    if "practice" in q["purposes"]:
                        q["answer"] = 0
        self.assertIn("balance[math]", "\n".join(audit_content(content)[0]))

        # 2. Near-copy in a topic with shared choices; warnings are advisory.
        content = self._scoped_content("math", "math.linear_equations")
        questions = {q["id"]: q for s in content["subjects"] for q in s["questions"]}
        questions["m4"]["prompt"] = questions["m1"]["prompt"]
        questions["m4"]["choices"] = list(questions["m1"]["choices"])
        questions["m4"]["answer"] = questions["m1"]["answer"]
        self.assertIn("near-copy[math.linear_equations]", "\n".join(audit_content(content)[1]))

        content = self._scoped_content("ukrainian", "ukr.phonetics")
        questions = {q["id"]: q for s in content["subjects"] for q in s["questions"]}
        questions["u11"]["prompt"] = questions["u10"]["prompt"]
        questions["u11"]["choices"] = list(questions["u10"]["choices"])
        self.assertNotIn("near-copy[ukr.phonetics]: u10 / u11", "\n".join(audit_content(content)[1]))

        # The task-specific letter giveaway that motivated the auditor is advisory.
        content = self._scoped_content("ukrainian", "ukr.phonetics")
        q = next(q for s in content["subjects"] for q in s["questions"] if q["id"] == "u21")
        q["prompt"] = "У якому слові буква ї позначає два звуки?"
        q["choices"] = ["мрія", "країна", "яблуко", "листя"]
        q["answer"] = 1
        self.assertIn("лише правильний варіант містить потрібну літеру", "\n".join(audit_content(content)[1]))

        # 3. Answer text leaks in hints and worked examples.
        content = self._scoped_content("history")
        q = next(q for s in content["subjects"] for q in s["questions"] if q["id"] == "h14")
        q["hint"] = q["choices"][q["answer"]]
        self.assertIn("answer-leak[h14]", "\n".join(audit_content(content)[0]))
        content = self._scoped_content("math", "math.linear_equations")
        topic = next(t for s in content["subjects"] for t in s["topics"] if t["id"] == "math.linear_equations")
        q = next(q for s in content["subjects"] for q in s["questions"] if q["id"] == "m17")
        q["prompt"] = "Яку дію виконати першою в рівнянні 5x + 7 = 22?"
        q["choices"] = ["Відняти 7", "Поділити на 5", "Додати 7", "Помножити на 5"]
        q["answer"] = 0
        topic["lesson"]["worked_example"]["answer"] = "Відняти 7"
        topic["lesson"]["worked_example"]["steps"].append("Спочатку треба відняти 7")
        self.assertIn("lesson-answer-leak[math.linear_equations/m17]", "\n".join(audit_content(content)[0]))
        content = self._scoped_content("math", "math.linear_equations")
        questions = {q["id"]: q for s in content["subjects"] for q in s["questions"]}
        questions["m1"]["prompt"] = questions["m17"]["prompt"]
        self.assertIn("lesson-diagnostic-overlap[math.linear_equations]", "\n".join(audit_content(content)[1]))
        # 3b. The lesson TEXT must not answer any task of its topic (Claude review of 5.2: e42/e58, e15, e3, m7, m24).
        content = self._scoped_content("english", "eng.passive_voice")
        topics = {t["id"]: t for s in content["subjects"] for t in s["topics"]}
        topics["eng.passive_voice"]["lesson"]["explain_from_zero"].append("Наприклад: “The invitations were sent.”")
        self.assertIn("lesson-text-answers[eng.passive_voice/e42]", "\n".join(audit_content(content)[0]))
        content = self._scoped_content("math", "math.solids")
        topics = {t["id"]: t for s in content["subjects"] for t in s["topics"]}
        topics["math.solids"]["lesson"]["worked_example"].update(prompt="Знайдіть об’єм коробки 5 см × 4 см × 3 см.", answer="60 см³.")
        self.assertIn("lesson-text-answers[math.solids/m7]", "\n".join(audit_content(content)[0]))

        # A no-blank question that is directly answered in a lesson sentence
        # must be detected; a transferable rule that only shares «пів» must not.
        content = self._scoped_content("english", "eng.passive_voice")
        questions = {q["id"]: q for s in content["subjects"] for q in s["questions"]}
        questions["e42"]["prompt"] = "What happened to the invitations when the office was closed?"
        topics = {t["id"]: t for subj in content["subjects"] for t in subj["topics"]}
        topics["eng.passive_voice"]["lesson"]["explain_from_zero"].append("The invitations were sent after the office closed.")
        self.assertIn("lesson-text-answers[eng.passive_voice/e42]", "\n".join(audit_content(content)[0]))
        errors, _ = self._seed_audit
        self.assertNotIn("lesson-text-answers[ukr.spelling/u5]", "\n".join(errors))

        content = self._scoped_content("english")
        questions = {q["id"]: q for s in content["subjects"] for q in s["questions"]}
        questions["e61"]["detailed_explanation"]["steps"][0] = "Identify the two past events."
        self.assertIn("language[e61.detailed_explanation", "\n".join(audit_content(content)[0]))

        # Aggregate key-length bias is measured in normalized characters and
        # reported per subject, rather than relying only on individual warnings.
        content = self._scoped_content("math")
        math = next(s for s in content["subjects"] if s["id"] == "math")
        for q in math["questions"]:
            if q.get("type", "single_choice") not in {"single_choice", "cloze_choice"}:
                continue
            q["choices"][q["answer"]] = "correct answer that is deliberately much longer than every distractor"
            for i in range(len(q["choices"])):
                if i != q["answer"]:
                    q["choices"][i] = "x"
        self.assertIn("key-length-rate[math]", "\n".join(audit_content(content)[0]))

        # 4. A conspicuously long correct choice is a warning, not a build failure.
        content = self._scoped_content("math")
        q = next(q for s in content["subjects"] for q in s["questions"] if q["id"] == "m2")
        q["choices"][q["answer"]] = "the unusually long correct answer that stands out from all other options"
        self.assertIn("guessability[m2]", "\n".join(audit_content(content)[1]))

        # 5. Missing Ukrainian and mixed Latin/Cyrillic in one Ukrainian token.
        content = self._scoped_content("ukrainian")
        q = next(q for s in content["subjects"] for q in s["questions"] if q["id"] == "u1")
        q["hint"] = "Use the rule"
        q["explanation"] = "Correct answer"
        q["error"] = "Wrong spelling"
        q["prompt"] = "Tест написання слів"
        errs = "\n".join(audit_content(content)[0])
        self.assertIn("language[u1.hint]", errs)
        self.assertIn("language[u1.explanation]", errs)
        self.assertIn("language[u1.error]", errs)
        self.assertIn("mixed-alphabet[u1.prompt]", errs)
        content = self._scoped_content("math", "math.linear_equations")
        content["task_guides"]["math:single_choice"]["steps"][0] = "Solve the problem."
        self.assertIn("language[task_guides.math:single_choice.steps", "\n".join(audit_content(content)[0]))

        # 6. Broken source references fail; weakly sourced dated history is reported.
        content = self._scoped_content("history")
        q = next(q for s in content["subjects"] for q in s["questions"] if q["id"] == "h14")
        q["source"] = "missing-source"
        self.assertIn("source[h14]", "\n".join(audit_content(content)[0]))
        content = self._scoped_content("history")
        q = next(q for s in content["subjects"] for q in s["questions"] if q["id"] == "h14")
        q["prompt"] += " У 1651 р."
        warnings = "\n".join(audit_content(content)[1])
        self.assertIn("history-source-candidate[h14]", warnings)
        content = self._scoped_content("history")
        external = next(s for s in content["sources"] if s["id"] == "eiu-referendum-1991")
        external.pop("url")
        self.assertIn("потрібне поле url", "\n".join(audit_content(content)[0]))
        content = self._scoped_content("history")
        source = next(s for s in content["sources"] if s["id"] == "eiu-referendum-1991")
        source["url"] = "https://example.org/?q=normative-dictionary"
        self.assertIn("search-source[eiu-referendum-1991]", "\n".join(audit_content(content)[1]))
        content = self._scoped_content("history")
        next(q for s in content["subjects"] for q in s["questions"] if q["id"] == "h11")["references"] = ["unknown-reference"]
        self.assertIn("невідоме джерело в references", "\n".join(validate_content(content)))

    def test_new_english_lessons_explain_in_ukrainian(self):
        content = load_content()
        expected = {"eng.reading", "eng.passive_voice", "eng.word_formation", "eng.countability"}
        subject = next(s for s in content["subjects"] if s["id"] == "english")
        lessons = {t["id"]: t["lesson"] for t in subject["topics"] if t["id"] in expected}
        self.assertEqual(set(lessons), expected)
        for topic_id, lesson in lessons.items():
            texts = [*lesson["explain_from_zero"], *lesson["full_explanation"]]
            texts.extend(step for step in lesson["worked_example"]["steps"])
            texts.extend(part for error in lesson["common_errors"] for part in (error["mistake"], error["why"]))
            self.assertTrue(all(any("а" <= ch.lower() <= "я" or ch.lower() in "іїєґ" for ch in text) for text in texts), topic_id)

    def test_seed_content_is_valid(self):
        self.assertEqual(validate_content(load_content()), [])

    def test_inequality_tasks_use_the_inequalities_topic_and_skill(self):
        content = load_content()
        math = next(subject for subject in content["subjects"] if subject["id"] == "math")
        tasks = [q for q in math["questions"] if "нерівн" in q.get("prompt", "").lower()]
        self.assertTrue(tasks)
        self.assertTrue(all(q["topic"] == "math.inequalities" for q in tasks))
        self.assertTrue(all(any(skill.startswith("math.skill.") and skill in {row["id"] for row in content["math_skills"] if row["topic"] == "math.inequalities"} for skill in q["skills"]) for q in tasks))
        broken = copy.deepcopy(content)
        task = next(q for q in next(s for s in broken["subjects"] if s["id"] == "math")["questions"] if "нерівн" in q.get("prompt", "").lower())
        task["topic"] = "math.linear_equations"
        self.assertIn("умова про нерівність має належати темі", "\n".join(validate_content(broken)))

    def test_learner_feedback_has_no_double_terminal_punctuation(self):
        for name in ("app.js", "index.html"):
            text = (ROOT / "app" / name).read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"(?<=[\wА-Яа-яІіЇїЄєҐґ])\.\.(?=[\s<'\"`])", text), name)
            self.assertNotIn("гіпотеза", text.lower(), name)

    def test_every_used_subject_and_question_type_has_a_method_guide(self):
        content = load_content()
        self.assertEqual(validate_content(content), [])
        broken = copy.deepcopy(content)
        del broken["task_guides"]["math:matching"]
        self.assertIn("немає task guide для math:matching", "\n".join(validate_content(broken)))

    def test_stage6_cards_summaries_and_detailed_explanations_are_validated(self):
        content = load_content()
        self.assertEqual(len(content['cards']), 138)
        self.assertTrue(all(card['status'] == 'draft' and card['reviewed_at'] is None for card in content['cards']))
        self.assertTrue(all(len(topic['lesson']['summary']) >= 3 for subject in content['subjects'] for topic in subject['topics'] if 'lesson' in topic))
        covered = {(card['subject'], card['topic']) for card in content['cards']}
        all_topics = {(subject['id'], topic['id']) for subject in content['subjects'] for topic in subject['topics'] if not topic.get('external_only')}
        self.assertEqual(all_topics - covered, set(), 'кожна тема має містити щонайменше одну картку')
        broken = json.loads(json.dumps(content))
        broken['cards'][0]['source'] = 'not-a-source'
        self.assertIn('невідоме джерело', '\n'.join(validate_content(broken)))
        broken = json.loads(json.dumps(content))
        q = next(q for s in broken['subjects'] for q in s['questions'] if q.get('detailed_explanation'))
        q['detailed_explanation']['distractor_notes'].pop(next(iter(q['detailed_explanation']['distractor_notes'])))
        self.assertIn('окрема нотатка для кожного дистрактора', '\n'.join(validate_content(broken)))

    def test_stage8a_details_cover_every_non_demo_task_and_auditor_rejects_boilerplate(self):
        content = load_content()
        protected = {"m1", "m2", "e1", "e2", "u1", "u2", "h1", "h2"}
        ordinary = [q for s in content["subjects"] for q in s["questions"] if q["id"] not in protected]
        self.assertEqual(len(ordinary), 796)  # +27 official Ukrainian and +18 official history items (Claude 2026-11-17, keys checked against UCOYAO PDF tables)
        self.assertTrue(all(2 <= len(q["detailed_explanation"]["steps"]) <= 5 for q in ordinary))
        self.assertTrue(all(q["detailed_explanation"]["distractor_notes"] for q in ordinary))
        missing = json.loads(json.dumps(content))
        next(q for s in missing["subjects"] for q in s["questions"] if q["id"] == "m3").pop("detailed_explanation")
        self.assertIn("детальний розбір до кожного недемозавдання", "\n".join(validate_content(missing)))
        short = json.loads(json.dumps(content))
        next(q for s in short["subjects"] for q in s["questions"] if q["id"] == "m3")["detailed_explanation"]["steps"] = ["Лише один крок"]
        self.assertIn("steps мають містити 2–5 кроків", "\n".join(validate_content(short)))
        broken = json.loads(json.dumps(content))
        q = next(q for s in broken["subjects"] for q in s["questions"] if q["id"] == "m3")
        q["detailed_explanation"]["distractor_notes"]["0"] = "Варіант не задовольняє ключову умову завдання."
        errors, _ = audit_content(broken)
        self.assertIn("detailed-note-template[m3]", "\n".join(errors))
        broken = json.loads(json.dumps(content))
        topic = next(t for s in broken["subjects"] for t in s["topics"] if t["id"] == "math.linear_equations")
        topic["lesson"]["summary"][0] = topic["lesson"]["full_explanation"][0].split(". ")[0] + "."
        errors, _ = audit_content(broken)
        self.assertIn("summary-reuses-lesson[math.linear_equations]", "\n".join(errors))

    def test_nmt24_english_feedback_is_ukrainian(self):
        bank = json.loads((ROOT / "data/official/english/nmt-2024-demo.json").read_text(encoding="utf-8"))
        for question in bank["questions"]:
            detail = question["detailed_explanation"]
            learner_text = [*detail["steps"], *detail["distractor_notes"].values()]
            self.assertTrue(all(re.search(r"[А-Яа-яІіЇїЄєҐґ]", text) for text in learner_text), question["id"])
        self.assertEqual(sum(q.get("points", 0) for q in bank["questions"]), 32)

    def test_nmt26_english_adaptation_covers_all_scored_positions_and_has_ukrainian_feedback(self):
        bank = json.loads((ROOT / "data/official/english/nmt-2026-demo.json").read_text(encoding="utf-8"))
        covered = [n for q in bank["questions"] for n in q.get("original_numbers", [q["original_number"]])]
        self.assertEqual(sorted(covered), list(range(1, 33)))
        self.assertEqual(sum(q["points"] for q in bank["questions"]), 32)
        # Офіційні завдання: draft або reviewed іменованим учителем (import_official_review.py).
        for q in bank["questions"]:
            assert_draft_or_teacher_reviewed(self, q)
        for question in bank["questions"]:
            detail = question["detailed_explanation"]
            learner_text = [*detail["steps"], *detail["distractor_notes"].values()]
            self.assertTrue(all(re.search(r"[А-Яа-яІіЇїЄєҐґ]", text) for text in learner_text), question["id"])

    def test_validator_accepts_supported_nmt_answer_shapes_and_rejects_bad_indices(self):
        base = load_content()
        cases = []
        matching = json.loads(json.dumps(base))
        q = next(q for s in matching["subjects"] for q in s["questions"] if q["id"] == "m3")
        q.update(type="matching", left=["Перша ознака", "Друга ознака"], right=["Ознака В", "Ознака А", "Зайвий варіант"], answer={"0": 1, "1": 0})
        q["detailed_explanation"]["distractor_notes"] = {"0": "Цей вираз легко сплутати з квадратом числа; перевір корінь через зворотне піднесення до квадрата.", "1": "Не прирівнюй показник до результату: степінь означає повторне множення основи."}
        cases.append((matching, q, "matching", {"0": 1, "1": 0}))
        ordering = json.loads(json.dumps(base))
        q = next(q for s in ordering["subjects"] for q in s["questions"] if q["id"] == "h3")
        q.update(type="ordering", items=["Перша подія", "Друга подія", "Третя подія", "Четверта подія"], answer=[0, 1, 2, 3], scoring="history_endpoints_2026")
        q["detailed_explanation"]["distractor_notes"] = {str(i): f"Перевір, чи не переставлено подію {i + 1} місцями з подією іншого періоду." for i in range(4)}
        cases.append((ordering, q, "ordering", [0, 1, 2, 3]))
        multi = json.loads(json.dumps(base))
        q = next(q for s in multi["subjects"] for q in s["questions"] if q["id"] == "h3")
        q.update(type="multiple_choice", choices=["Варіант А", "Варіант Б", "Варіант В", "Варіант Г", "Варіант Д", "Варіант Е", "Варіант Є"], answer=[0, 2, 4], select=3)
        q["detailed_explanation"]["distractor_notes"] = {"1": "Цей варіант не відповідає умові про першу ознаку.", "3": "Цей варіант описує іншу подію.", "5": "Ця ознака не належить до наведеного переліку.", "6": "Цей варіант суперечить умові."}
        cases.append((multi, q, "multiple_choice", [0, 2, 4]))
        short = json.loads(json.dumps(base))
        q = next(q for s in short["subjects"] for q in s["questions"] if q["id"] == "m3")
        q.update(type="short_answer", answer=5)
        q["detailed_explanation"]["distractor_notes"] = {"common_errors": "Поширена помилка — округлити проміжний результат до завершення обчислень."}
        cases.append((short, q, "short_answer", "5"))
        for candidate, question, qtype, response in cases:
            self.assertEqual(validate_content(candidate), [], qtype)
            broken = json.loads(json.dumps(candidate))
            invalid = next(q for s in broken["subjects"] for q in s["questions"] if q["id"] == question["id"])
            if qtype == "matching": invalid["answer"]["0"] = 99
            elif qtype == "ordering": invalid["answer"] = [0, 0, 2, 3]
            elif qtype == "multiple_choice": invalid["answer"] = [0, 2, 2]
            else: invalid["answer"] = True
            self.assertTrue(validate_content(broken), qtype)

    def test_topic_map_expands_without_renaming_legacy_ids(self):
        content = load_content()
        expected = {
            "math": {"math.linear_equations", "math.functions", "math.geometry", "math.solids"},
            "english": {"eng.tenses", "eng.reading", "eng.vocabulary", "eng.conditionals"},
            "ukrainian": {"ukr.spelling", "ukr.morphology", "ukr.syntax", "ukr.punctuation"},
            "history": {"hist.chronology", "hist.people", "hist.maps", "hist.causes"},
        }
        for subject in content["subjects"]:
            self.assertEqual(len(subject["topics"]), 18 if subject["id"] == "math" else 8, subject["id"])
            self.assertTrue(expected[subject["id"]].issubset({t["id"] for t in subject["topics"]}))
        new_source = next(s for s in content["sources"] if s["id"] == "owner-hmt-notes-2026")
        self.assertEqual((new_source["status"], new_source["reviewed_at"]), ("draft", None))

    def test_bkt_version_matches_fixture(self):
        # expected values in the fixture were computed for this version only
        self.assertEqual(load_content()["models"]["bkt"]["version"], FIXTURE["bkt_version"])
        self.assertNotIn("params", FIXTURE, "fixture must not keep a second copy of BKT numbers")

    def test_missing_bkt_params_is_an_error(self):
        content = load_content()
        del content["models"]["bkt"]["slip"]
        self.assertIn("slip", "\n".join(validate_content(content)))
        with self.assertRaises(KeyError):
            BKTParameters.from_dict(content["models"]["bkt"])

    def test_reviewed_at_rules(self):
        def problems_for(**fields):
            content = load_content()
            content["subjects"][0]["topics"][0].update(fields)
            return "\n".join(validate_content(content))

        self.assertEqual(problems_for(status="draft", reviewed_at=None), "")
        # Claude 2026-11-19: «reviewed» тепер вимагає й імені рецензента (захист від самопризначення статусу ШІ).
        self.assertEqual(problems_for(status="reviewed", reviewed_at="2026-11-01", reviewed_by="О. К."), "")
        self.assertIn("reviewed_by", problems_for(status="reviewed", reviewed_at="2026-11-01"))
        self.assertIn("reviewed_by", problems_for(status="reviewed", reviewed_at="2026-11-01", reviewed_by="  "))
        self.assertIn("лише для draft", problems_for(status="reviewed", reviewed_at=None))
        self.assertIn("коректною датою", problems_for(status="reviewed", reviewed_at="2026-02-30"))
        self.assertIn("YYYY-MM-DD", problems_for(status="reviewed", reviewed_at="01.11.2026"))
        self.assertIn("майбутньому", problems_for(status="reviewed", reviewed_at="2999-01-01"))
        content = load_content()
        del content["subjects"][0]["questions"][0]["reviewed_at"]
        self.assertIn("немає поля reviewed_at", "\n".join(validate_content(content)))

    def test_every_subject_has_eight_draft_lessons(self):
        content = load_content()
        expected = {"math": 15, "english": 8, "ukrainian": 8, "history": 8}
        # Уроки пілотних тем математики вчитель може затвердити через scripts/import_pilot_review.py
        # (reviewed + дата + ім'я); для решти уроків інструменту рецензії немає — лише draft.
        pilot_topics = pilot_lesson_topic_ids(content)
        for subject in content["subjects"]:
            lessons = [t for t in subject["topics"] if "lesson" in t]
            self.assertEqual(len(lessons), expected[subject["id"]], subject["id"])
            for topic in lessons:
                if topic["id"] in pilot_topics:
                    assert_draft_or_teacher_reviewed(self, topic["lesson"], topic["id"])
                else:
                    self.assertEqual(topic["lesson"]["status"], "draft", topic["id"])
                    self.assertIsNone(topic["lesson"]["reviewed_at"], topic["id"])

    def test_every_topic_has_at_least_three_practice_questions(self):
        content = load_content()
        for subject in content["subjects"]:
            for topic in subject["topics"]:
                if topic.get("external_only"):
                    continue
                count = sum(q["topic"] == topic["id"] and "practice" in q["purposes"] for q in subject["questions"])
                self.assertGreaterEqual(count, 3, topic["id"])

    def test_lesson_schema_rules(self):
        def problems_for(mutate):
            content = load_content()
            topic = next(t for t in content["subjects"][0]["topics"] if "lesson" in t)
            mutate(topic["lesson"], content)
            return "\n".join(validate_content(content))

        self.assertEqual(problems_for(lambda lesson, c: None), "")
        self.assertIn("explain_from_zero", problems_for(lambda lesson, c: lesson.update(explain_from_zero=[])))
        self.assertIn("full_explanation", problems_for(lambda lesson, c: lesson.update(full_explanation=["  "])))
        self.assertIn("steps", problems_for(lambda lesson, c: lesson["worked_example"].update(steps=[])))
        self.assertIn("answer", problems_for(lambda lesson, c: lesson["worked_example"].pop("answer")))
        self.assertIn("common_errors[0]", problems_for(lambda lesson, c: lesson["common_errors"][0].pop("why")))
        self.assertIn("немає завдання", problems_for(lambda lesson, c: lesson.update(check_question="nope")))
        self.assertIn("належить до теми", problems_for(lambda lesson, c: lesson.update(check_question="m3")))
        self.assertIn("references", problems_for(lambda lesson, c: lesson.update(references=["nowhere"])))
        self.assertIn("невідоме поле", problems_for(lambda lesson, c: lesson.update(extra_block="x")))
        self.assertIn("лише для draft", problems_for(lambda lesson, c: lesson.update(status="reviewed")))

    def test_question_purposes(self):
        def problems_for(qid, purposes):
            content = load_content()
            question = next(q for sub in content["subjects"] for q in sub["questions"] if q["id"] == qid)
            if purposes is None:
                question.pop("purposes")
            else:
                question["purposes"] = purposes
            return "\n".join(validate_content(content))

        self.assertIn("purposes", problems_for("m1", None))
        self.assertIn("purposes", problems_for("m1", []))
        self.assertIn("невідоме призначення", problems_for("m1", ["practice", "quiz"]))
        self.assertIn("повторне", problems_for("m1", ["exam", "exam"]))
        self.assertIn("не позначене purpose lesson_check", problems_for("m3", ["practice"]))
        self.assertIn("жоден урок", problems_for("m1", ["practice", "lesson_check"]))

    def test_assignment_language_duplicates_and_answer_balance_are_validated(self):
        content = load_content()
        self.assertEqual(validate_content(content), [])
        bad = load_content()
        next(q for s in bad["subjects"] for q in s["questions"] if q["id"] == "u5")["purposes"].append("diagnostic")
        self.assertIn("взаємовиключні", "\n".join(validate_content(bad)))
        bad = load_content()
        next(q for s in bad["subjects"] for q in s["questions"] if q["id"] == "h4")["prompt"] = next(q for q in bad["subjects"][3]["questions"] if q["id"] == "h1")["prompt"]
        self.assertIn("повторне формулювання", "\n".join(validate_content(bad)))
        bad = load_content()
        for q in bad["subjects"][0]["questions"]:
            if "practice" in q["purposes"]:
                q["answer"] = 0
        self.assertIn("перевищує 40%", "\n".join(validate_content(bad)))

    def test_learner_text_has_no_author_workflow_notes(self):
        content = load_content()
        self.assertEqual(validate_content(content), [])
        bad = load_content()
        next(q for s in bad["subjects"] for q in s["questions"] if q["id"] == "h7")["hint"] = "Знайдіть відповідь у конспекті автора."
        self.assertIn("службова згадка", "\n".join(validate_content(bad)))

    def test_english_hints_and_explanations_are_ukrainian(self):
        import re
        content = load_content()
        english = next(s for s in content["subjects"] if s["id"] == "english")
        for q in english["questions"]:
            if q["id"] in {f"e{i}" for i in range(5, 27)} | {f"e{i}" for i in range(39, 57)}:
                self.assertRegex(q["hint"], r"[А-Яа-яІіЇїЄєҐґ]")
                self.assertRegex(q["explanation"], r"[А-Яа-яІіЇїЄєҐґ]")

    def test_exam_records_are_unchanged_and_distinct_diagnostic_probes_exist(self):
        content = load_content()
        by_id = {q["id"]: q for s in content["subjects"] for q in s["questions"]}
        baseline = json.loads((ROOT / "tests" / "fixtures" / "exam_baseline.json").read_text(encoding="utf-8"))
        for qid, value in baseline.items():
            self.assertEqual(json.dumps(by_id[qid], ensure_ascii=False, sort_keys=True), value)
        for qid in ("u5", "u6", "h6", "h10"):
            self.assertNotIn("diagnostic", by_id[qid]["purposes"])
            self.assertIn("lesson_check", by_id[qid]["purposes"])
        self.assertIn("diagnostic", by_id["u19"]["purposes"])
        self.assertIn("diagnostic", by_id["h19"]["purposes"])
        self.assertIn("diagnostic", by_id["h20"]["purposes"])

    def test_exam_has_no_lesson_check_or_diagnostic_only_questions(self):
        questions = [q for sub in load_content()["subjects"] for q in sub["questions"]]
        exam = [q["id"] for q in questions if "exam" in q["purposes"]]
        self.assertEqual(sorted(exam), ["e1", "e2", "h1", "h2", "m1", "m2", "u1", "u2"])
        for q in questions:
            if "lesson_check" in q["purposes"]:
                self.assertNotIn("exam", q["purposes"], q["id"])

    def test_official_2026_math_bank_is_attributed_and_keeps_demo_exam_isolated(self):
        content = load_content()
        math = next(row for row in content["subjects"] if row["id"] == "math")
        official = [q for q in math["questions"] if q["id"].startswith("official-nmt26-math-")]
        self.assertEqual(len(official), 22)
        self.assertEqual({q["type"] for q in official}, {"single_choice", "matching", "short_answer"})
        self.assertEqual(sum(q["type"] == "single_choice" for q in official), 15)
        self.assertEqual(sum(q["type"] == "matching" for q in official), 3)
        self.assertEqual(sum(q["type"] == "short_answer" for q in official), 4)
        # Офіційні завдання: draft або reviewed іменованим учителем (import_official_review.py).
        for q in official:
            assert_draft_or_teacher_reviewed(self, q)
        self.assertTrue(all(q["source"] == "ucocyao-nmt-2026-math-demo" for q in official))
        self.assertTrue(all("exam" not in q["purposes"] for q in official))
        self.assertEqual(sorted(q["id"] for subject in content["subjects"] for q in subject["questions"] if "exam" in q["purposes"]),
                         ["e1", "e2", "h1", "h2", "m1", "m2", "u1", "u2"])

    def test_unreviewed_content_stays_draft(self):
        content = load_content()
        questions = [q for sub in content["subjects"] for q in sub["questions"]]
        # Учитель може затвердити (reviewed + дата + ім'я) лише офіційні завдання
        # (import_official_review.py) і пілотні уроки математики з їхніми перевірочними
        # питаннями (import_pilot_review.py). Усе інше має лишатися draft.
        reviewable_questions = {q["id"] for q in questions if q["id"].startswith("official-")} | pilot_lesson_check_ids(content)
        pilot_topics = pilot_lesson_topic_ids(content)
        for question in questions:
            if question["id"] in reviewable_questions:
                assert_draft_or_teacher_reviewed(self, question)
            else:
                self.assertEqual((question["status"], question["reviewed_at"]), ("draft", None), question["id"])
        for topic in all_topics(content):
            if "lesson" not in topic:
                continue
            if topic["id"] in pilot_topics:
                assert_draft_or_teacher_reviewed(self, topic["lesson"], topic["id"])
            else:
                self.assertEqual((topic["lesson"]["status"], topic["lesson"]["reviewed_at"]), ("draft", None), topic["id"])

    def test_review_packet_covers_new_lessons_diagnostics_and_training_questions(self):
        from scripts.build_review_packet import build
        packet = build(load_content())
        self.assertIn("# Частина А. Уроки", packet)
        self.assertIn("# Частина Б. Діагностичні завдання", packet)
        self.assertIn("# Частина В. Тренувальні завдання", packet)
        self.assertIn("Переяславська рада 1654", packet)
        self.assertIn("Декларація про державний суверенітет України", packet)
        self.assertIn("`e16`", packet)
        self.assertIn("`h6`", packet)
        self.assertNotIn("зараз недосяжне в потоці", packet)

    def test_error_label_shown_to_learner_is_ukrainian(self):
        content = load_content()
        question = next(q for sub in content["subjects"] for q in sub["questions"] if q["id"] == "m22")
        question["error"] = "equation steps"
        self.assertIn("мітка error має бути українською", "\n".join(validate_content(content)))

    def test_no_near_copies_found_in_claude_review(self):
        """m22/m23/m24 and e51 used to repeat m9/m11/m15 and e6; e18 repeated lesson check e39."""
        q = {x["id"]: x for sub in load_content()["subjects"] for x in sub["questions"]}
        for a, b in (("m9", "m22"), ("m11", "m23"), ("m15", "m24"), ("e6", "e51"), ("e18", "e39")):
            self.assertNotEqual(q[a]["choices"][q[a]["answer"]], q[b]["choices"][q[b]["answer"]], (a, b))
            self.assertLess(len(set(q[a]["choices"]) & set(q[b]["choices"])), 3, (a, b))

    def test_lesson_example_does_not_answer_its_check(self):
        """The worked example must not be the check question itself (found in math.numbers, eng.articles, ukr.phonetics)."""
        content = load_content()
        questions = {q["id"]: q for sub in content["subjects"] for q in sub["questions"]}
        for topic in all_topics(content):
            lesson = topic.get("lesson")
            if not lesson:
                continue
            check = questions[lesson["check_question"]]
            example = lesson["worked_example"]["prompt"] + " " + lesson["worked_example"]["answer"]
            key = check["choices"][check["answer"]]
            self.assertFalse(check["prompt"] in example, topic["id"])
            if len(key) > 3:
                self.assertNotIn(key, lesson["worked_example"]["prompt"], topic["id"])

    def test_unknown_source_is_reported(self):
        content = load_content()
        content["subjects"][0]["questions"][0]["source"] = "nowhere"
        self.assertIn("невідоме джерело", "\n".join(validate_content(content)))

    def test_error_type_registry_is_complete_and_subject_scoped(self):
        content = load_content()
        self.assertTrue(content["error_types"])
        self.assertEqual(validate_content(content), [])
        bad = load_content()
        bad["subjects"][0]["questions"][0]["error_type"] = "eng.grammar_form"
        self.assertIn("належить іншому предмету", "\n".join(validate_content(bad)))
        bad = load_content()
        bad["subjects"][0]["questions"][0].pop("error_type")
        self.assertIn("немає обов’язкового error_type", "\n".join(validate_content(bad)))
        bad = load_content()
        bad["subjects"][0]["questions"][0]["error_type"] = "missing"
        self.assertIn("невідомий тип помилки", "\n".join(validate_content(bad)))
        bad = load_content()
        bad["error_types"][0]["allow_unused"] = False
        bad["error_types"][0]["id"] = "unused.type"
        self.assertIn("не використовується", "\n".join(validate_content(bad)))

    def test_graph_branches_require_practice_and_two_diagnostic_probes(self):
        content = load_content()
        self.assertEqual(validate_content(content), [])
        low_coverage = load_content()
        topic_questions = [q for s in low_coverage["subjects"] for q in s["questions"] if q["topic"] == "ukr.spelling" and "practice" in q["purposes"] and q.get("source") != "ucocyao-nmt-2026-ukrainian-demo"]
        victims = {q["id"] for q in topic_questions[3:]}
        next(s for s in low_coverage["subjects"] if s["id"] == "ukrainian")["questions"] = [q for q in next(s for s in low_coverage["subjects"] if s["id"] == "ukrainian")["questions"] if q["id"] not in victims and q.get("source") != "ucocyao-nmt-2026-ukrainian-demo"]
        self.assertIn("ukr.spelling: лише 3 завдань practice; потрібно щонайменше 4", "\n".join(validate_content(low_coverage)))
        bad = load_content()
        bad["subjects"][0]["questions"] = [q for q in bad["subjects"][0]["questions"] if q["topic"] != "math.solids"]
        self.assertIn("math.solids: тема з requires має лише 0 завдань practice", "\n".join(validate_content(bad)))
        bad = load_content()
        for q in bad["subjects"][0]["questions"]:
            if q["topic"] == "math.geometry":
                q["purposes"] = [purpose for purpose in q["purposes"] if purpose != "diagnostic"]
        self.assertIn("math.geometry: тема-передумова має лише 0 завдань diagnostic", "\n".join(validate_content(bad)))

    def test_validator_catches_problems(self):
        content = load_content()
        topic = content["subjects"][0]["topics"][0]
        topic["mastery"] = 0.4
        topic["requires"] = ["math.functions"]  # functions already requires linear_equations
        content["subjects"][0]["questions"][0]["answer"] = 9
        problems = "\n".join(validate_content(content))
        self.assertIn("mastery", problems)
        self.assertIn("цикл", problems)
        self.assertIn("індекс відповіді", problems)


class OfficialLanguageExplanationTests(unittest.TestCase):
    def test_nmt24_pronoun_explanation_distinguishes_ani_and_khto_zna(self):
        path = ROOT / "data" / "official" / "ukrainian" / "nmt-2024-demo.json"
        bank = json.loads(path.read_text(encoding="utf-8"))
        question = next(q for q in bank["questions"] if q["id"] == "official-nmt24-ukrainian-06")
        detail = question["detailed_explanation"]
        self.assertIn("аніхто", detail["wrong_options"]["1"])
        self.assertIn("написано правильно разом", detail["wrong_options"]["1"])
        self.assertIn("хтозна-що", detail["wrong_options"]["1"])
        self.assertEqual(detail["wrong_options"], detail["distractor_notes"])
        self.assertIn("pravopys-2019", question["references"])


class BKTTests(unittest.TestCase):
    def test_shared_fixture_sequence(self):
        p = PARAMS.p_init
        for correct, expected in zip(FIXTURE["answers"], FIXTURE["expected"]):
            p = update_mastery(p, correct, PARAMS)
            self.assertAlmostEqual(p, expected, places=9)

    def test_direction_and_bounds(self):
        self.assertGreater(update_mastery(0.5, True, PARAMS), 0.5)
        self.assertLess(update_mastery(0.5, False, PARAMS), 0.5)
        for prior in (0.0, 1.0, -3, 7):
            self.assertTrue(0.0 <= update_mastery(prior, False, PARAMS) <= 1.0)

    def test_single_error_does_not_collapse_estimate(self):
        p = PARAMS.p_init
        for _ in range(6):
            p = update_mastery(p, True, PARAMS)
        self.assertGreater(update_mastery(p, False, PARAMS), 0.5)


class GraphTests(unittest.TestCase):
    def test_cycle_detected_and_reported(self):
        edges = {"a": ["b"], "b": ["c"], "c": ["a"], "d": []}
        cycle = find_cycle(edges)
        self.assertEqual(cycle[0], cycle[-1])
        with self.assertRaises(GraphCycleError):
            assert_acyclic(edges)

    def test_acyclic_graph(self):
        self.assertIsNone(find_cycle({"a": ["b"], "b": [], "c": ["b"]}))

    def test_propagation_terminates_on_cycle_and_decays(self):
        topics = [
            {"id": "a", "title": "A", "requires": ["b"]},
            {"id": "b", "title": "B", "requires": ["c"]},
            {"id": "c", "title": "C", "requires": ["a"]},
        ]
        result = spread_to_prerequisites("a", topics, {}, PARAMS.p_init)
        by_id = {row["concept_id"]: row for row in result}
        self.assertGreater(by_id["b"]["activation"], by_id["c"]["activation"])
        self.assertNotIn("a", by_id)


class IRTTests(unittest.TestCase):
    def test_probability_at_difficulty_is_half(self):
        self.assertAlmostEqual(probability_correct(0.3, 1.2, 0.3), 0.5)

    def test_estimate_moves_with_answers(self):
        items = [{"a": 1.0, "b": 0.0, "correct": True}] * 3
        self.assertGreater(estimate_ability(items)["theta"], 0)


class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            from fastapi.testclient import TestClient
        except Exception as error:  # fastapi/httpx not installed
            raise unittest.SkipTest(f"API tests skipped: {error}")
        from backend.app.main import app
        cls.client = TestClient(app)

    def test_health_and_content(self):
        health = self.client.get("/api/health").json()
        self.assertEqual(health["bkt_version"], FIXTURE["bkt_version"])
        self.assertEqual(len(self.client.get("/api/content").json()["subjects"]), 4)

    def test_attempt_flow(self):
        wrong = self.client.post("/api/attempt", json={"user_id": "t", "question_id": "m2", "concept_id": "math.functions", "correct": False}).json()
        self.assertLess(wrong["p_known"], PARAMS.p_init)
        self.assertEqual(wrong["prerequisite_candidates"][0]["concept_id"], "math.linear_equations")
        self.assertIn("Можливо", wrong["recommendation"])
        self.assertEqual(self.client.post("/api/attempt", json={"user_id": "t", "question_id": "x", "concept_id": "nope", "correct": True}).status_code, 404)
