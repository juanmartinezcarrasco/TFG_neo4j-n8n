"""Pruebas de integración sobre los artefactos publicados. No requieren servicios."""

import ast
import csv
import json
from pathlib import Path
import re
import unittest
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
GNN = ROOT / "tfg-gnn"
PUBLIC = GNN / "reports_nvl/public"
WORKFLOWS = ROOT / "tfg-n8n/workflows"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


class RepositoryTests(unittest.TestCase):
    def test_local_documentation_links(self):
        pages = [ROOT / "README.md", *ROOT.glob("*/README.md"), *ROOT.glob("docs/*.md")]
        pages.extend([GNN / "data/README.md", GNN / "reports_nvl/README.md"])
        for page in pages:
            for link in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8-sig")):
                url = urlsplit(link)
                if url.scheme or url.netloc:
                    continue
                target = page.parent / unquote(url.path) if url.path else page
                with self.subTest(page=page.name, link=link):
                    self.assertTrue(target.exists(), f"Broken link from {page}: {link}")
                    if url.fragment and target.suffix == ".md":
                        titles = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M)
                        anchors = {re.sub(r"[^\w -]", "", t.lower()).replace(" ", "-") for t in titles}
                        self.assertIn(unquote(url.fragment), anchors)

    def test_n8n_requests_match_api(self):
        paths = sorted((GNN / "scripts/api/routes").glob("*.py"))
        routes = set()
        for path in paths:
            for func in ast.parse(path.read_text(encoding="utf-8")).body:
                if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for dec in func.decorator_list:
                    if isinstance(dec, ast.Call) and ast.unparse(dec.func) in {"router.get", "router.post"}:
                        route = (dec.func.attr.upper(), ast.literal_eval(dec.args[0]))
                        self.assertNotIn(route, routes, path)
                        routes.add(route)
        files = sorted(WORKFLOWS.glob("*.json"))
        self.assertEqual([p.name[:2] for p in files], [f"{i:02}" for i in range(6)])
        for file in files:
            with self.subTest(file=file.name):
                flow = read_json(file)
                self.assertIs(flow["active"], False)
                self.assertEqual(flow["nodes"][0]["type"], "n8n-nodes-base.manualTrigger")
                requests = []
                for node in flow["nodes"]:
                    self.assertNotIn("credentials", node)
                    if node["type"] == "n8n-nodes-base.httpRequest":
                        params = node["parameters"]
                        url = urlsplit(params["url"])
                        self.assertEqual((url.scheme, url.netloc), ("http", "TFG-gnn:8000"))
                        request = (params.get("method", "GET"), url.path)
                        self.assertIn(request, routes)
                        requests.append(request)
                self.assertEqual(requests[0], ("GET", "/health"))
                self.assertIn("POST", [method for method, _ in requests])

    def test_discord_summary_is_offline(self):
        flow = read_json(next(WORKFLOWS.glob("04*.json")))
        types = [node["type"].split(".")[-1] for node in flow["nodes"]]
        self.assertEqual(types, ["manualTrigger", "httpRequest", "httpRequest", "code"])
        params = flow["nodes"][2]["parameters"]
        self.assertTrue(params["url"].endswith("/alerts/gnn-discord-summary"))
        self.assertEqual(params["jsonBody"]["mode"], "offline_summary")
        self.assertIs(params["jsonBody"]["notifyAndMark"], False)

    def test_graph_bundle_matches_public_files(self):
        script = (PUBLIC / "graphs-data.js").read_text(encoding="utf-8").strip()
        bundle = json.loads(script.removeprefix("window.NVL_GRAPHS = ").removesuffix(";"))
        index = read_json(PUBLIC / "graphs/index.json")
        self.assertEqual(bundle["index"], index)
        files = {graph["file"] for graph in index["graphs"]}
        self.assertEqual(files, set(bundle["graphs"]))
        for file in files:
            if bundle["graphs"][file] != read_json(PUBLIC / "graphs" / file):
                self.fail(f"graphs-data.js differs from {file}")

    def test_demo_matches_fold_three_results(self):
        index = read_json(PUBLIC / "graphs/index.json")
        self.assertEqual(index["reportType"], "neo4j_to_pyg_fold3_static_nvl")
        comparison = GNN / "data/reports/neo4j_to_pyg/fox_fold3/neo4j_vs_csv_fold3_comparison.csv"
        with comparison.open(encoding="utf-8-sig", newline="") as stream:
            run = next(r for r in csv.DictReader(stream) if r["source"] == "neo4j_to_pyg_fold3")
        self.assertEqual(index["scoredRelationWindows"], int(run["test_edges"]))
        for metric, value in index["metrics"].items():
            self.assertAlmostEqual(value, float(run[metric]))

    def test_fox_case_study(self):
        windows = read_json(PUBLIC / "graphs/top_anomalous_windows.json")["tables"]["topAnomalousWindows"]["rows"]
        peaks = sorted(windows, key=lambda row: row["anomalyCount"], reverse=True)[:2]
        self.assertEqual([(w["fechaHora"], w["anomalyCount"]) for w in peaks], [
            ("2022-01-18 11:59:00", 9686), ("2022-01-18 12:17:00", 8459),
        ])
        rows = read_json(PUBLIC / "graphs/communications_full.json")["tables"]["communications"]["rows"]
        top = sorted(rows, key=lambda r: r["maxScore"], reverse=True)[:5]
        self.assertEqual({row["srcIp"] for row in top}, {"172.17.130.196"})
        intranet = [row for row in top if row["dstZone"] == "INTRANET"]
        self.assertEqual({row["dstIp"] for row in intranet}, {"10.35.35.206", "10.35.33.111"})
        self.assertEqual(sum(r["anomalyRelations"] for r in intranet), 2844)
        diagram = ElementTree.parse(ROOT / "docs/figuras/fox.svg")
        counts = [f'{r["anomalyRelations"]:,}'.replace(",", ".") for r in top]
        labels = [word.strip() for word in diagram.getroot().itertext()]
        for count in set(counts):
            self.assertEqual(labels.count(count), counts.count(count))
