"""Comprueba la separación de experimentos y las métricas con ejemplos pequeños."""

import csv
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parents[1] / "tfg-gnn"
sys.path.insert(0, str(PROJECT))

from scripts.gnn.evaluation import metrics_from_predictions, score_errors
from scripts.gnn.features import build_relation_windows, standardize
from scripts.gnn.labels import build_ground_truth
from scripts.gnn.source import CSV_SOURCE
from scripts.gnn.train_score_evaluate_from_neo4j import NEO4J_SOURCE


class ScientificTests(unittest.TestCase):
    def test_threshold_uses_training_only_and_includes_equality(self):
        train = np.array([0.0, 1.0, 2.0])
        threshold, scores, detected = score_errors(train, np.array([0.5, 1.0, 200.0]), 50)
        self.assertEqual(threshold, 1.0)
        np.testing.assert_array_equal(scores, [0.5, 1.0, 200.0])
        np.testing.assert_array_equal(detected, [False, True, True])

    def test_zero_errors_do_not_create_infinite_scores(self):
        threshold, scores, _ = score_errors(np.zeros(4), np.array([0.0, 0.1]), 99)
        self.assertEqual(threshold, 1.0)
        self.assertTrue(np.isfinite(scores).all())
        normalized, _, _ = standardize(np.ones((4, 2)))
        self.assertTrue((normalized == 0).all())

    def test_invalid_predictions_and_scores_are_rejected(self):
        with self.assertRaises(ValueError):
            metrics_from_predictions(np.ones(2), np.ones((2, 1)), np.ones(2))
        for vector in [[], [np.nan], [-1], [float("inf")]]:
            with self.assertRaises(ValueError):
                score_errors(np.array(vector), np.ones(1), 99)

    def test_csv_and_neo4j_sources_are_independent(self):
        original = CSV_SOURCE.directories(None)
        self.assertIs(CSV_SOURCE.aggregate, build_relation_windows)
        self.assertNotEqual(original[:2], NEO4J_SOURCE.directories(None)[:2])
        self.assertEqual(original, CSV_SOURCE.directories(None))
        self.assertFalse(NEO4J_SOURCE.write_csv_fold_report)
        with self.assertRaises(ValueError):
            CSV_SOURCE.directories("../outside")

    def test_duplicate_or_unknown_labels_do_not_become_normal_flows(self):
        traffic = pd.DataFrame({
            "flow_id": ["a", "b"], "start_time": 1, "window_start": 1, "window_id": "w",
            "src_ip": "192.0.2.1", "dst_ip": "192.0.2.2", "dst_port": 443, "protocol": "tcp",
        })
        for ids in (["a", "a"], ["a", "c"], ["b"]):
            with self.assertRaises(ValueError):
                build_ground_truth(traffic, pd.DataFrame({"flow_id": ids}))

    def test_reconstruct_published_rates_from_confusion_counts(self):
        table = PROJECT / "data/reports/neo4j_to_pyg/fox_fold3/neo4j_vs_csv_fold3_comparison.csv"
        with table.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                counts = [int(row[name]) for name in ("TP", "FP", "TN", "FN")]
                truth = np.repeat([1, 0, 0, 1], counts)
                predictions = np.repeat([1, 1, 0, 0], counts)
                metrics = metrics_from_predictions(truth, predictions, predictions.astype(float))
                for metric in ("precision", "recall", "f1"):
                    self.assertAlmostEqual(metrics[metric], float(row[metric]), places=10)
