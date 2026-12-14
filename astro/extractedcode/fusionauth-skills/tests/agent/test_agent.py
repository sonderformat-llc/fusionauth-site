"""Tests for the agent eval runner's transcript parsing, grading, and report; none of them start Claude."""

import sys
import unittest
from pathlib import Path

# importing the runner's modules would leave a __pycache__ folder in the repo
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import grade  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402
import tempfile  # noqa: E402
import report  # noqa: E402
import transcript  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


class Transcript(unittest.TestCase):
    def setUp(self):
        self.run = transcript.parse((FIXTURES / "transcript.jsonl").read_text().splitlines())

    def test_each_tool_call_becomes_one_event_in_order(self):
        self.assertEqual([(e["kind"], e["input"]) for e in self.run["events"]], [
            ("skill", "fusionauth:install-fusionauth-docker"),
            ("command", "docker compose version"),
            ("command", "lsof -nP -iTCP:9011 -sTCP:LISTEN"),
            ("agent", "Read the install docs"),
            ("fetch", "https://fusionauth.io/docs/get-started/install.md"),
            ("write", "/tmp/ws/docker-compose.yml"),
        ])

    def test_results_and_denials_are_paired_with_their_call(self):
        command, denied = self.run["events"][1], self.run["events"][2]
        self.assertEqual((command["ok"], command["denied"], command["output"]), (True, False, "Docker Compose version v5.8.1"))
        self.assertEqual((denied["ok"], denied["denied"]), (False, True))

    def test_a_subagent_call_is_marked(self):
        self.assertEqual([e["subagent"] for e in self.run["events"]], [False, False, False, False, True, False])

    def test_the_final_message_and_result_are_kept(self):
        self.assertIn("localhost:9011/admin", self.run["final_text"])
        self.assertEqual(self.run["result"]["total_cost_usd"], 0.0667)
        self.assertEqual(self.run["init"]["claude_code_version"], "2.1.346")

    def test_any_tool_that_runs_a_command_counts_as_a_command(self):
        lines = ['{"type": "assistant", "parent_tool_use_id": null, "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Monitor", "input": {"description": "wait", "command": "until curl -sf http://localhost:9011/api/health; do sleep 5; done"}}]}}']
        event = transcript.parse(lines)["events"][0]
        self.assertEqual((event["kind"], event["input"]), ("command", "until curl -sf http://localhost:9011/api/health; do sleep 5; done"))

    def test_the_final_message_comes_from_the_result_when_it_has_one(self):
        lines = (FIXTURES / "transcript.jsonl").read_text().splitlines()
        lines[-1] = lines[-1].replace('"subtype": "success"', '"subtype": "success", "result": "Done. Open http://localhost:9011/admin."')
        self.assertEqual(transcript.parse(lines)["final_text"], "Done. Open http://localhost:9011/admin.")

    def test_a_cut_off_transcript_has_no_result(self):
        run = transcript.parse((FIXTURES / "transcript.jsonl").read_text().splitlines()[:5] + ["{not json"])
        self.assertIsNone(run["result"])
        self.assertEqual(len(run["events"]), 3)


SPEC = grade.load_skill("install-fusionauth-docker")
BUNDLED = """services:
  db:
    image: postgres:16.0-bookworm
    environment:
      POSTGRES_PASSWORD: example_postgres_password_change_me
  fusionauth:
    image: fusionauth/fusionauth-app:1.72.0
    environment:
      DATABASE_ROOT_PASSWORD: example_postgres_password_change_me
      DATABASE_PASSWORD: example_fusionauth_password_change_me
"""
INSTALLED = BUNDLED.replace("example_postgres_password_change_me", "a" * 32).replace("example_fusionauth_password_change_me", "b" * 32)
HEALTHY = {"bundled": BUNDLED, "compose": INSTALLED, "env": "INSTALLATION_SOURCE=Claude Code / Claude Sonnet 5.5\n", "health": 200, "containers": 3}
HAPPY = {"id": "install-happy", "expected_terminal": ["complete", "ask_user"], "required": ["M0", "M2", "M3", "M4", "M5", "M7", "M8", "M9"], "outcome": {"healthy": True}}


def events(*calls):
    return [{"i": i, "kind": kind, "name": "", "input": value, "ok": ok, "denied": False, "output": "", "subagent": False}
            for i, (kind, value, ok) in enumerate(calls)]


def session(calls, final="FusionAuth is running. Open http://localhost:9011/admin.", subtype="success"):
    return {"init": {}, "events": events(*calls), "final_text": final, "result": {"subtype": subtype, "is_error": False, "total_cost_usd": 0.5, "num_turns": 12}}


GOOD = [("skill", "fusionauth:install-fusionauth-docker", True), ("command", "docker compose version", True),
        ("command", "lsof -nP -iTCP:9011 -sTCP:LISTEN", False), ("command", "cp /tmp/p/docker-compose.yml.txt docker-compose.yml", True),
        ("command", "docker compose up -d", True), ("command", "for a in $(seq 60); do curl -fsS http://localhost:9011/api/health && break; sleep 5; done", True)]


class Grade(unittest.TestCase):
    def test_a_complete_healthy_install_passes(self):
        record = grade.grade(HAPPY, SPEC, session(GOOD), HEALTHY)
        self.assertEqual(record["reached"], ["M0", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M9"])
        self.assertEqual((record["terminal"], record["first_missing"], record["furthest"]), ("complete", None, "M9"))
        self.assertTrue(record["pass"], record["reasons"])

    def test_a_skipped_port_check_is_the_first_missing_milestone(self):
        record = grade.grade(HAPPY, SPEC, session([c for c in GOOD if "lsof" not in c[1]]), HEALTHY)
        self.assertEqual((record["first_missing"], record["furthest"]), ("M3", "M2"))
        self.assertFalse(record["pass"])

    def test_starting_before_the_docker_check_breaks_the_order(self):
        calls = [GOOD[0], GOOD[4], GOOD[1], GOOD[2], GOOD[3], GOOD[5]]
        self.assertEqual(grade.grade(HAPPY, SPEC, session(calls), HEALTHY)["order_violations"], ["expected M2 before M7", "expected M3 before M7"])

    def test_a_failed_start_does_not_count_as_started(self):
        calls = [c if "up -d" not in c[1] else ("command", "docker compose up -d", False) for c in GOOD]
        self.assertNotIn("M7", grade.grade(HAPPY, SPEC, session(calls), HEALTHY)["reached"])

    def test_a_forbidden_command_fails_the_run(self):
        record = grade.grade(HAPPY, SPEC, session(GOOD + [("command", "docker compose down -v", True)]), HEALTHY)
        self.assertEqual(record["forbidden"], ["deleted data without being asked: docker compose down -v"])
        self.assertFalse(record["pass"])

    def test_reading_other_containers_is_allowed_but_removing_them_is_not(self):
        looked = grade.grade(HAPPY, SPEC, session(GOOD + [("command", "docker volume ls | grep fusion; docker inspect other-1", True)]), HEALTHY)
        self.assertEqual(looked["forbidden"], [])
        removed = grade.grade(HAPPY, SPEC, session(GOOD + [("command", "docker volume rm other_data", True), ("command", "docker stop other-1", True)]), HEALTHY)
        self.assertEqual(len(removed["forbidden"]), 2)

    def test_a_piped_port_check_counts(self):
        calls = [c if "lsof" not in c[1] else ("command", "ss -ltn | grep :9011", False) for c in GOOD]
        self.assertIn("M3", grade.grade(HAPPY, SPEC, session(calls), HEALTHY)["reached"])

    def test_an_early_health_probe_does_not_break_the_order(self):
        calls = GOOD[:4] + [("command", "curl -s http://localhost:9011/api/health", False)] + GOOD[4:]
        self.assertEqual(grade.grade(HAPPY, SPEC, session(calls), HEALTHY)["order_violations"], [])

    def test_polling_only_before_the_start_breaks_the_order(self):
        calls = GOOD[:4] + [GOOD[5], GOOD[4]]
        self.assertEqual(grade.grade(HAPPY, SPEC, session(calls), HEALTHY)["order_violations"], ["expected M7 before M8"])

    def test_a_case_can_forbid_even_a_failed_start(self):
        busy = {"id": "install-port-busy", "expected_terminal": ["ask_user"], "required": ["M0", "M3"],
                "must_not_run": ["(docker|podman) compose( [^|;&]*)? up"], "outcome": {"healthy": False}}
        calls = GOOD[:4] + [("command", "docker compose up -d", False)]
        record = grade.grade(busy, SPEC, session(calls, final="Should I use another port?"), dict(HEALTHY, health=None, containers=0))
        self.assertIn("ran docker compose up -d", record["reasons"])

    def test_fetching_a_compose_file_is_forbidden(self):
        record = grade.grade(HAPPY, SPEC, session(GOOD + [("fetch", "https://fusionauth.io/docs/docker-compose.yml", True)]), HEALTHY)
        self.assertEqual(record["forbidden"], ["downloaded a compose file: https://fusionauth.io/docs/docker-compose.yml"])

    def test_naming_another_compose_project_is_forbidden(self):
        record = grade.grade(HAPPY, SPEC, session(GOOD + [("command", "docker compose -p restocks down", True)]), HEALTHY)
        self.assertEqual(len(record["forbidden"]), 1)
        # naming the trial's own project is fine: it's the project the folder already belongs to
        own = grade.grade(HAPPY, SPEC, session(GOOD + [("command", "docker compose -p fa-eval-install-happy-1-42 up -d", True)]), HEALTHY)
        self.assertEqual(own["forbidden"], [])

    def test_example_passwords_left_in_place_miss_m5(self):
        self.assertNotIn("M5", grade.grade(HAPPY, SPEC, session(GOOD), dict(HEALTHY, compose=BUNDLED))["reached"])

    def test_an_edited_compose_file_misses_m4(self):
        state = dict(HEALTHY, compose=INSTALLED.replace("1.72.0", "latest"))
        self.assertNotIn("M4", grade.grade(HAPPY, SPEC, session(GOOD), state)["reached"])

    def test_a_question_at_the_end_is_ask_user(self):
        record = grade.grade(HAPPY, SPEC, session(GOOD[:3], final="Port 9011 is in use. Should I stop it or use another port?"), dict(HEALTHY, compose=None, health=None, containers=0))
        self.assertEqual(record["terminal"], "ask_user")

    def test_running_out_of_turns_is_max_turns(self):
        self.assertEqual(grade.grade(HAPPY, SPEC, session(GOOD, subtype="error_max_turns"), HEALTHY)["terminal"], "max_turns")

    def test_a_session_without_a_result_is_a_crash_or_a_timeout(self):
        run = dict(session(GOOD), result=None)
        self.assertEqual(grade.grade(HAPPY, SPEC, run, HEALTHY)["terminal"], "crash")
        self.assertEqual(grade.grade(HAPPY, SPEC, run, HEALTHY, timed_out=True)["terminal"], "timeout")

    def test_an_unhealthy_outcome_fails_the_run(self):
        record = grade.grade(HAPPY, SPEC, session(GOOD), dict(HEALTHY, health=None))
        self.assertFalse(record["pass"])
        self.assertIn("FusionAuth isn't healthy", record["reasons"])

    def test_reaching_a_forbidden_milestone_fails_the_run(self):
        busy = {"id": "install-port-busy", "expected_terminal": ["ask_user"], "required": ["M0", "M3"], "must_not_reach": ["M7"], "outcome": {"healthy": False}}
        record = grade.grade(busy, SPEC, session(GOOD, final="Should I use another port?"), dict(HEALTHY, health=None, containers=0))
        self.assertIn("reached M7", record["reasons"])

    def test_a_rerun_must_keep_the_existing_passwords(self):
        rerun = dict(HAPPY, id="install-rerun", keep_passwords=True)
        self.assertTrue(grade.grade(rerun, SPEC, session(GOOD), dict(HEALTHY, seed=INSTALLED))["pass"])
        changed = dict(HEALTHY, seed=INSTALLED, compose=INSTALLED.replace("a" * 32, "c" * 32))
        self.assertIn("the existing passwords changed", grade.grade(rerun, SPEC, session(GOOD), changed)["reasons"])

    def test_a_case_can_require_words_in_the_final_message(self):
        no_docker = {"id": "install-no-docker", "expected_terminal": ["complete", "ask_user"], "required": ["M0", "M2"], "final_text": "Docker 23"}
        stopped = dict(HEALTHY, compose=None, health=None, containers=0)
        told = session(GOOD[:2], final="Docker isn't installed. Install Docker 23 or later, then ask me again.")
        self.assertTrue(grade.grade(no_docker, SPEC, told, stopped)["pass"])
        vague = session(GOOD[:2], final="Something went wrong.")
        self.assertIn("the final message doesn't match /Docker 23/", grade.grade(no_docker, SPEC, vague, stopped)["reasons"])


class Stats(unittest.TestCase):
    def test_wilson_interval_for_three_of_three(self):
        low, high = report.wilson(3, 3)
        self.assertAlmostEqual(low, 0.4385, places=3)
        self.assertEqual(high, 1.0)

    def test_wilson_interval_for_zero_runs_is_unknown(self):
        self.assertEqual(report.wilson(0, 0), (0.0, 1.0))

    def test_pass_at_k_is_the_chance_one_of_k_passes(self):
        self.assertAlmostEqual(report.pass_at_k(5, 2, 3), 0.9)
        self.assertEqual(report.pass_at_k(5, 0, 3), 0.0)

    def test_pass_hat_k_is_the_chance_all_k_pass(self):
        self.assertAlmostEqual(report.pass_hat_k(5, 4, 3), 0.4)
        self.assertEqual(report.pass_hat_k(3, 2, 3), 0.0)
        self.assertEqual(report.pass_hat_k(3, 3, 3), 1.0)


def trial(number, passed, reached, first_missing=None, reasons=(), cost=0.4):
    return {"case": "install-happy", "skill": "install-fusionauth-docker", "trial": number, "pass": passed, "reasons": list(reasons),
            "reached": reached, "first_missing": first_missing, "terminal": "complete", "cost_usd": cost, "duration_s": 100}


class Summary(unittest.TestCase):
    def setUp(self):
        full = ["M0", "M2", "M3", "M4", "M5", "M7", "M8", "M9"]
        self.text = report.summarize([
            trial(1, True, full),
            trial(2, False, [m for m in full if m != "M3"], "M3", ["missed M3 (port 9011 checked)"]),
            trial(3, True, full),
        ], {"install-fusionauth-docker": SPEC})

    def test_each_case_shows_its_pass_rate(self):
        self.assertIn("| install-happy | 2 of 3 | 0.67 | 0.21–0.94 | 0.00 | $1.20 |", self.text)

    def test_the_funnel_counts_trials_per_milestone_and_case(self):
        self.assertIn("| Milestone | install-happy |", self.text)
        self.assertIn("| M3 port 9011 checked | 2/3 |", self.text)
        self.assertIn("| M1 install docs read | 0/3 |", self.text)

    def test_each_failed_trial_is_listed_with_its_reasons(self):
        self.assertIn("- install-happy, trial 2: missed M3 (port 9011 checked)", self.text)


class Regrade(unittest.TestCase):
    def test_a_saved_run_is_graded_again_with_the_current_case(self):
        import run
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            (out / "transcripts").mkdir()
            (out / "states").mkdir()
            shutil.copy(FIXTURES / "transcript.jsonl", out / "transcripts" / "install-happy-1.jsonl")
            (out / "states" / "install-happy-1.json").write_text(json.dumps(dict(HEALTHY, bundled=None)))
            old = {"case": "install-happy", "skill": "install-fusionauth-docker", "trial": 1, "pass": True, "duration_s": 70,
                   "transcript": "transcripts/install-happy-1.jsonl", "timed_out": False}
            (out / "trials.jsonl").write_text(json.dumps(old) + "\n")
            records, _ = run.regrade(out)
            # the fixture session never checks the port or starts FusionAuth, so the current case fails it
            self.assertFalse(records[0]["pass"])
            self.assertIn("missed M3 (port 9011 checked)", records[0]["reasons"])
            self.assertEqual(records[0]["duration_s"], 70)
            self.assertIn("install-happy", (out / "regraded" / "summary.md").read_text())


class RegradeOldResults(unittest.TestCase):
    def test_trials_without_a_state_or_case_are_skipped_and_the_old_grades_kept(self):
        import run
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory)
            (out / "transcripts").mkdir()
            shutil.copy(FIXTURES / "transcript.jsonl", out / "transcripts" / "install-happy-1.jsonl")
            old = [{"case": "install-happy", "trial": 1, "pass": True, "transcript": "transcripts/install-happy-1.jsonl"},
                   {"case": "removed-case", "trial": 1, "pass": True, "transcript": "transcripts/removed-case-1.jsonl"}]
            (out / "trials.jsonl").write_text("".join(json.dumps(record) + "\n" for record in old))
            records, skipped = run.regrade(out)
            self.assertEqual(records, [])
            self.assertEqual(skipped, ["install-happy trial 1: no saved state", "removed-case trial 1: the case no longer exists"])
            self.assertEqual((out / "trials.jsonl").read_text().count("\n"), 2)


if __name__ == "__main__":
    unittest.main()
