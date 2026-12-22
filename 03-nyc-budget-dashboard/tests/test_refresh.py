"""The rules that keep bad data out of the dashboard. Run with: python -m unittest discover tests"""
import argparse
import csv
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from etl import refresh

PUB = {"updated_at": "2026-07-08T00:00:00Z", "rows": 10, "adopted": "1", "modified": "2", "plan": "3"}
OLD = {"20260512": PUB, "20260630": PUB}


class RefreshTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.commands, self.fail_on = [], None
        env = {"DATABRICKS_HOST": "h", "DATABRICKS_HTTP_PATH": "p", "DATABRICKS_TOKEN": "t"}
        for patch in (mock.patch.multiple(refresh, ROOT=self.dir, STATE=self.dir / "state.json",
                                          RUN_LOG=self.dir / "log.csv", RUN_RESULTS=self.dir / "results.json",
                                          PREFLIGHT_DB=self.dir / "pre.duckdb", RETRY_WAIT=0, run=self.fake_run),
                      mock.patch.dict("os.environ", env)):
            patch.start()
            self.addCleanup(patch.stop)
        refresh.STATE.write_text(json.dumps(OLD))
        self.connect = mock.MagicMock()  # stands in for Databricks
        self.cursor = self.connect.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
        self.cursor.fetchone.return_value = (100,)
        patch = mock.patch.object(refresh, "connect", self.connect)
        patch.start()
        self.addCleanup(patch.stop)

    def fake_run(self, *cmd, **_):
        line = " ".join(map(str, cmd))
        self.commands.append(line)
        if self.fail_on and self.fail_on in line:
            raise subprocess.CalledProcessError(1, line)

    def go(self, new, **flags):
        args = argparse.Namespace(**{"target": "databricks_token", "force": False, "validate_only": False, **flags})
        record = {"status": "failed"}
        with mock.patch.object(refresh, "source_state", return_value=new):
            try:
                refresh.refresh(args, record)
            except (subprocess.CalledProcessError, SystemExit):
                pass
        return record

    def ran(self, text):
        return any(text in c for c in self.commands)

    def state(self):
        return json.loads(refresh.STATE.read_text())

    def test_no_change_only_runs_one_small_query(self):
        record = self.go(OLD)
        self.assertEqual((record["status"], record["failed_stage"]), ("no_change", ""))
        self.assertIn("databricks_seconds", record)
        self.assertEqual(self.commands, [])
        self.cursor.execute.assert_called_once()

    def test_no_change_on_duckdb_never_contacts_databricks(self):
        self.assertEqual(self.go(OLD, target="duckdb")["status"], "no_change")
        self.connect.assert_not_called()

    def test_expired_token_or_empty_tables_are_reported(self):
        self.cursor.fetchone.return_value = (0,)
        self.assertEqual(self.go(OLD)["failed_stage"], "keepalive")
        self.connect.side_effect = SystemExit("invalid token")
        record = self.go(OLD)
        self.assertEqual((record["status"], record["failed_stage"]), ("failed", "keepalive"))
        self.assertEqual(self.state(), OLD)

    def test_new_publication_is_loaded_and_remembered(self):
        new = {**OLD, "20270115": PUB}
        record = self.go(new)
        self.assertEqual((record["status"], record["changed_publications"]), ("updated", "20270115"))
        self.assertTrue(self.ran("databricks_token --skip-extract --reload 20270115"))
        self.assertEqual(self.state(), new)

    def test_correction_with_the_same_row_count_is_detected(self):
        self.assertEqual(refresh.find_changes(OLD, {**OLD, "20260630": {**PUB, "plan": "4"}}), ["20260630"])

    def test_failed_validation_never_reaches_databricks(self):
        self.fail_on = "build --target duckdb"
        record = self.go({**OLD, "20270115": PUB})
        self.assertEqual((record["status"], record["failed_stage"]), ("failed", "validate"))
        self.assertFalse(self.ran("databricks"))
        self.assertFalse(self.ran("build_workbook"))
        self.assertEqual(self.state(), OLD)

    def test_failed_databricks_tests_stop_publishing(self):
        self.fail_on = "build --target databricks_token"
        record = self.go({**OLD, "20270115": PUB})
        self.assertEqual((record["status"], record["failed_stage"]), ("failed", "build"))
        self.assertFalse(self.ran("etl.publish --target databricks_token"))
        self.assertFalse(self.ran("build_workbook"))
        self.assertEqual(self.state(), OLD)

    def databricks_builds(self, *outcomes):
        """Give each Databricks build in turn a dbt status. Anything but 'pass' makes it exit with an error."""
        left = list(outcomes)

        def run(*cmd, **_):
            self.fake_run(*cmd)
            if "build --target databricks_token" in self.commands[-1]:
                status = left.pop(0)
                refresh.RUN_RESULTS.write_text(json.dumps({"results": [{"unique_id": "test.x", "status": status}]}))
                if status != "pass":
                    raise subprocess.CalledProcessError(1, "dbt")
        with mock.patch.object(refresh, "run", run):
            record = self.go({**OLD, "20270115": PUB})
        return record, sum("build --target databricks_token" in c for c in self.commands)

    def test_databricks_error_is_retried_once(self):
        record, builds = self.databricks_builds("error", "pass")
        self.assertEqual((record["status"], record["tests_passed"], record["tests_failed"], builds), ("updated", 1, 0, 2))

    def test_second_databricks_error_stops_the_run(self):
        record, builds = self.databricks_builds("error", "error")
        self.assertEqual((record["status"], record["failed_stage"], builds), ("failed", "build", 2))
        self.assertFalse(self.ran("etl.publish --target databricks_token"))

    def test_failed_data_test_is_never_retried(self):
        record, builds = self.databricks_builds("fail")
        self.assertEqual((record["status"], record["failed_stage"], builds), ("failed", "build", 1))
        self.assertFalse(self.ran("etl.publish --target databricks_token"))

    def test_withdrawn_publication_stops_the_run(self):
        record = self.go({"20260630": PUB})
        self.assertEqual((record["status"], record["failed_stage"]), ("failed", "check"))
        self.assertEqual(self.commands, [])

    def test_validate_only_publishes_nothing(self):
        self.assertEqual(self.go(OLD, validate_only=True)["status"], "validated")
        self.assertFalse(self.ran("databricks"))
        self.assertTrue(self.ran("--check-only"))
        self.assertEqual(self.state(), OLD)

    def test_every_run_is_logged(self):
        for status in ("failed", "no_change"):
            refresh.write_record({"status": status, "failed_stage": ""})
        with refresh.RUN_LOG.open() as f:
            self.assertEqual([r["status"] for r in csv.DictReader(f)], ["failed", "no_change"])


if __name__ == "__main__":
    unittest.main()
