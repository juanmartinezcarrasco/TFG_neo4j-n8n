"""Pruebas con FastAPI, pandas y archivos efímeros. Sin conexión al grafo ni a Discord."""

import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
GNN = ROOT / "tfg-gnn"
sys.path.insert(0, str(GNN))

from scripts.api import paths, runtime
from scripts.api.pipeline_api import app
from scripts.api.routes import dataset
from scripts.gnn.source import CSV_SOURCE


def write_fixture(directory):
    directory.mkdir(parents=True)
    for name in ("tcp_complete.csv", "tcp_nocomplete.csv", "udp_complete.csv"):
        tcp = name.startswith("tcp")
        fields = (
            "#15#c_ip:1 c_port:2 s_ip:15 s_port:16 c_bytes_all:9 s_bytes_all:23 c_pkts_all:3 s_pkts_all:17 durat:31"
            if tcp else "#c_ip:1 c_port:2 s_ip:10 s_port:11 c_bytes_all:5 s_bytes_all:14 c_pkts_all:6 s_pkts_all:15 c_durat:4"
        )
        with (directory / name).open("w", newline="", encoding="utf-8") as file:
            table = csv.writer(file)
            table.writerow([*fields.split(), "timestamp", "label", "role_cli", "role_serv"])
            for i in range(13):
                table.writerow([
                    "192.0.2.1", 5000 + i, "192.0.2.2", 443, 2000, 300, 3, 1, 1,
                    f"2022-01-15 12:{i:02}:00", "normal", "client", "server",
                ])


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_six_workflows_use_registered_routes(self):
        schema = app.openapi()
        routes = schema["paths"]
        self.assertEqual(len(routes), 23)
        for file in sorted((ROOT / "tfg-n8n/workflows").glob("*.json")):
            flow = json.loads(file.read_text(encoding="utf-8"))
            for node in flow["nodes"]:
                if not node["type"].endswith(".httpRequest"):
                    continue
                params = node["parameters"]
                path = params["url"].removeprefix("http://TFG-gnn:8000")
                operation = routes[path][params["method"].lower()]
                body = params.get("jsonBody", {})
                if body:
                    shape = operation["requestBody"]["content"]["application/json"]["schema"]
                    name = next(item["$ref"].split("/")[-1] for item in shape.get("anyOf", [shape]) if "$ref" in item)
                    fields = schema["components"]["schemas"][name]["properties"]
                    self.assertFalse(set(body) - fields.keys(), file.name)

    def test_workflow_zero_with_synthetic_data(self):
        with tempfile.TemporaryDirectory() as working:
            folder = Path(working)
            raw = folder / "data/raw/fox"
            processed = folder / "data/processed/fox"
            write_fixture(raw)
            shutil.copytree(GNN / "scripts/preprocessing", folder / "scripts/preprocessing")
            with patch.object(runtime, "ROOT", folder), patch.multiple(
                dataset, RAW_DIR=raw, RAW_FILES=sorted(raw.glob("*.csv")),
                NETFLOW_FOX_SUMMARY=processed / paths.NETFLOW_FOX_SUMMARY.name,
                NETFLOW_FOX_VALIDATION_SUMMARY=processed / paths.NETFLOW_FOX_VALIDATION_SUMMARY.name,
            ):
                self.assertEqual(self.client.get("/health").json()["status"], "ok")
                self.assertEqual(self.client.get("/dataset/check-raw-fox").json()["status"], "ok")
                prepared = self.client.post("/dataset/prepare-netflow-fox")
                self.assertEqual(prepared.status_code, 200, prepared.text)
                checked = self.client.post("/dataset/validate-netflow-fox")
                self.assertEqual(checked.status_code, 200, checked.text)
                self.assertEqual(checked.json()["rowsNetflow"], 39)
                self.assertEqual(checked.json()["rowsValidation"], 39)
                labels = processed / "validacion_fox.csv"
                with patch("scripts.gnn.features.NETFLOW_CSV", processed / "netflow_fox.csv"):
                    _, _, relations, truth, _ = CSV_SOURCE.prepare(labels)
                self.assertEqual(len(relations), 26)
                self.assertEqual(set(relations.validationJoinKey), set(truth.validationJoinKey))
                self.assertFalse({"is_malicious", "label", "role_cli"} & set(relations))
                self.assertEqual(relations.loc[relations.protocol == "tcp", "flows"].sum(), 26)
                rows = labels.read_text(encoding="utf-8").splitlines()
                rows[-2], rows[-1] = rows[-1], rows[-2]
                labels.write_text("\n".join(rows) + "\n", encoding="utf-8")
                error = self.client.post("/dataset/validate-netflow-fox")
                self.assertEqual(error.status_code, 500)
                self.assertIn("mismatch", error.json()["stdout_tail"])

    def test_simulations_never_launch_training(self):
        with patch.object(runtime, "run_python_script") as execute:
            audit = self.client.post("/gnn/train-score-evaluate", json={"safe_audit_only": True})
            self.assertIs(audit.json()["trainingPerformed"], False)
            self.assertIs(self.client.post("/gnn/train-from-neo4j").json()["dryRun"], True)
            self.assertEqual(self.client.post("/gnn/infer-from-neo4j", json={"dry_run": False}).status_code, 400)
            self.assertEqual(self.client.post("/gnn/train-score-evaluate", json={"threshold_percentile": 105}).status_code, 400)
            execute.assert_not_called()

    def test_missing_or_damaged_summary_is_reported_as_json(self):
        with tempfile.TemporaryDirectory() as folder:
            report = Path(folder) / "summary.json"
            process = subprocess.CompletedProcess(["python"], 0, stdout="", stderr="")
            with patch.object(runtime, "run_python_script", return_value=(["python"], process)), patch.object(
                dataset, "NETFLOW_FOX_VALIDATION_SUMMARY", report
            ):
                for data in [None, "invalid", "[]"]:
                    if data is not None:
                        report.write_text(data, encoding="utf-8")
                    response = self.client.post("/dataset/validate-netflow-fox")
                    self.assertEqual(response.status_code, 500)
                    self.assertEqual(response.json()["step"], "validate_netflow_fox")

    def test_failed_process_never_reuses_previous_metrics(self):
        process = subprocess.CompletedProcess(["python"], 2, stdout="x" * 8000, stderr="error")
        with patch.object(runtime, "run_python_script", return_value=(["python"], process)):
            response = self.client.post("/gnn/train-score-evaluate")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(len(response.json()["stdout_tail"]), 4000)
        self.assertNotIn("metrics", response.json())
