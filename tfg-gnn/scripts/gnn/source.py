"""Adaptadores de entrada. Cada entrenamiento conserva su propia configuración."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from scripts.gnn.config import DATA_DIR, MODEL_DIR, resolve_output_dirs
from scripts.gnn.features import build_relation_windows, load_inputs
from scripts.gnn.labels import build_ground_truth


FramePair = tuple[pd.DataFrame, pd.DataFrame]


@dataclass(frozen=True)
class TrainingSource:
    load: Callable[[Path], FramePair]
    aggregate: Callable[[pd.DataFrame], pd.DataFrame]
    labels: Callable[[pd.DataFrame, pd.DataFrame], FramePair]
    directories: Callable[[str | None], tuple[Path, Path, bool]]
    baseline_data: Path
    baseline_models: Path
    write_csv_fold_report: bool

    def prepare(self, validation_path: Path):
        """La agregación solo recibe tráfico. Las etiquetas se unen por separado."""
        traffic, validation = self.load(validation_path)
        relations = self.aggregate(traffic)
        relation_labels, flow_labels = self.labels(traffic, validation)
        return traffic, validation, relations, relation_labels, flow_labels


CSV_SOURCE = TrainingSource(
    load=load_inputs,
    aggregate=build_relation_windows,
    labels=build_ground_truth,
    directories=resolve_output_dirs,
    baseline_data=DATA_DIR,
    baseline_models=MODEL_DIR,
    write_csv_fold_report=True,
)
