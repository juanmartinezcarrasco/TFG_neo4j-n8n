"""Generación reproducible de informes sin una instancia de Neo4j."""

import json
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import MagicMock, patch

PROJECT = Path(__file__).resolve().parents[1] / "tfg-gnn"
sys.path.insert(0, str(PROJECT))

from scripts.reporting import generate_final_report as final
from scripts.reporting import generate_analysis_report as analysis
from scripts.reporting.analysis import settings, validation, figures, interactive, visual_graphs
from scripts.reporting.analysis.communication_graph import build_informe_graph_specs


class ReportTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.original = settings.OUTPUT_DIR
        self.root = Path(work.name)
        self.source = self.root / "source"
        self.output = self.root / "output"
        self.source.mkdir()
        self.output.mkdir()
        self.enterContext(patch.multiple(final, SOURCE_DIR=self.source, FINAL_DIR=self.output))

    def test_partial_run_ignores_stale_files(self):
        for name in ("informe.html", "report.html", "report.md", "report_interactive.html"):
            (self.source / name).write_text("antiguo", encoding="utf-8")
        (self.source / "report_data.json").write_text("{}", encoding="utf-8")
        args = Namespace(top_n=4, skip_html=True, skip_interactive=True, skip_tables=True, skip_markdown=False)
        command = final.analysis_command(args)
        self.assertIn("--skip-interactive", command)
        self.assertNotIn("--skip-markdown", command)
        copied = final.collect_outputs(args)
        self.assertEqual({p.name for p in self.output.iterdir()}, {"report.md", "report_data.json"})
        self.assertFalse(any(final.view_flags(copied).values()))

    def test_views_are_counted_only_when_they_have_edges(self):
        graphs = [
            {"group": "", "selectedEdges": 2},
            {"group": "intranet", "selectedEdges": 2},
            {"group": "dmz", "selectedEdges": 0},
        ]
        data = {"confirmedCommunicationsReport": {"graphs": graphs}}
        (self.output / "report_data.json").write_text(json.dumps(data), encoding="utf-8")
        flags = final.view_flags({"informe.html": True})
        self.assertEqual({key for key, value in flags.items() if value}, {"globalViewGenerated", "intranetViewGenerated"})

    def test_an_empty_topology_still_has_valid_svg_views(self):
        for view in build_informe_graph_specs([]):
            self.assertEqual(view["selectedEdges"], 0)
            self.assertIn("<svg", view["svg"])

    def test_analysis_from_empty_session(self):
        # Reubica los artefactos en una carpeta nueva. Nunca toca informes del usuario.
        for module in (analysis, settings, validation, figures, interactive, visual_graphs):
            for name, value in list(vars(module).items()):
                if isinstance(value, Path) and value.is_relative_to(self.original):
                    self.enterContext(patch.object(module, name, self.source / value.relative_to(self.original)))
        driver = MagicMock()
        rows = driver.__enter__.return_value.session.return_value.__enter__.return_value.run.return_value
        rows.single.return_value = None
        with patch.object(analysis, "get_neo4j_driver", return_value=driver):
            summary = analysis.generate_report(5, True, True, True, True, include_interactive=False)
        self.assertEqual(summary["validation"], "ANALYSIS REPORT OK")
        self.assertFalse(summary["interactiveReportGenerated"])
        self.assertIsNone(summary["reportInteractiveHtml"])
        self.assertTrue((self.source / "report.html").is_file())
        self.assertFalse((self.source / "report_interactive.html").exists())

        with patch.object(analysis, "get_neo4j_driver", return_value=driver):
            summary = analysis.generate_report(5, False, False, False, True)
        self.assertTrue(summary["interactiveReportGenerated"])
        self.assertTrue((self.source / "report_interactive.html").is_file())
        self.assertIsNone(summary["reportHtml"])
        self.assertIsNone(summary["reportMarkdown"])
