import csv
import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tfg-gnn/scripts/preprocessing/validate_netflow_fox.py"
SPEC = importlib.util.spec_from_file_location("validate_netflow_fox", SCRIPT)
fox = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(fox)


class FoxValidationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.traffic = Path(folder.name) / "netflow_fox.csv"
        self.labels = Path(folder.name) / "validacion_fox.csv"

    def write_csv(self, path, ids, *, port=443, extra=()):
        with path.open("w", encoding="utf-8-sig", newline="") as output:
            writer = csv.writer(output)
            columns = ("flow_id", "src_ip", "dst_ip", "dst_port", "protocol", "window_id")
            traffic = path == self.traffic
            values = ("total_bytes", "total_packets") if traffic else ("label", "is_malicious", "is_attacker_flow")
            writer.writerow(columns + values + extra)
            for key in ids:
                fields = (400, 2) if traffic else ("observación, con\nsalto", False, False)
                writer.writerow((key, "192.0.2.1", "192.0.2.2", port, "tcp", "w1") + fields + ("",) * len(extra))

    def test_valid_multiline_records_with_bom(self):
        for path in (self.traffic, self.labels):
            self.write_csv(path, ["a", "b"])
        report = fox.validate(self.traffic, self.labels)
        self.assertEqual(report["validation"], "NETFLOW FOX VALIDATION OK")
        self.assertEqual((report["rowsNetflow"], report["rowsValidation"]), (2, 2))

    def test_reordered_after_first_thousand(self):
        self.write_csv(self.traffic, range(1002))
        self.write_csv(self.labels, [*range(1000), 1001, 1000])
        self.assertIn("flow key mismatch at record 1001", fox.validate(self.traffic, self.labels)["errors"])

    def test_same_id_but_different_service(self):
        self.write_csv(self.traffic, ["a"])
        self.write_csv(self.labels, ["a"], port=80)
        self.assertEqual(fox.validate(self.traffic, self.labels)["status"], "error")

    def test_duplicate_empty_and_unpaired_rows(self):
        for left, right in [(["a", "a"], ["a", "a"]), ([""], [""]), ([], []), (["a"], ["a", "b"])]:
            with self.subTest(left=left, right=right):
                self.write_csv(self.traffic, left)
                self.write_csv(self.labels, right)
                self.assertEqual(fox.validate(self.traffic, self.labels)["status"], "error")

    def test_label_columns_excluded_even_with_different_case(self):
        leaked = ("LABEL", "ipv4_address_cli", "role_serv", "is_malicious", "dstNetwork")
        self.write_csv(self.traffic, ["a"], extra=leaked)
        self.write_csv(self.labels, ["a"])
        report = fox.validate(self.traffic, self.labels)
        self.assertEqual(report["forbiddenColumnsDetected"], list(leaked))
        self.assertEqual(report["status"], "error")

    def test_malformed_csv(self):
        self.write_csv(self.labels, ["a"])
        for bad_data in ("", "flow_id\na", '"unterminated', "flow_id,flow_id\na,b"):
            with self.subTest(data=bad_data):
                self.traffic.write_text(bad_data, encoding="utf-8")
                self.assertEqual(fox.validate(self.traffic, self.labels)["status"], "error")

    def test_missing_files_still_produce_machine_readable_summary(self):
        output = self.traffic.parent / "missing" / "summary.json"
        with patch.multiple(fox, NETFLOW_CSV=self.traffic, VALIDATION_CSV=self.labels, SUMMARY_JSON=output):
            with redirect_stdout(io.StringIO()) as stdout, self.assertRaises(SystemExit) as result:
                fox.main()
        self.assertEqual(result.exception.code, 1)
        report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(report, json.loads(stdout.getvalue()))
        self.assertEqual(report["status"], "error")
        self.assertEqual(len(report["errors"]), 2)
