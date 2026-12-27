from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = ROOT / "data" / "reports" / "analysis_report"
FINAL_DIR = ROOT / "data" / "reports" / "final_report"
SUMMARY_JSON = FINAL_DIR / "report_summary.json"
NETFLOW_METRICS_JSON = ROOT / "data" / "gnn" / "netflow_fox" / "gnn_metrics.json"
NETFLOW_TRAINING_SUMMARY_JSON = ROOT / "models" / "fox_gnn_v2_netflow" / "training_summary.json"

SECRET_MARKERS = ["discord.com/api/webhooks", "webhook", "token=", "password="]


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def fmt(value, digits: int = 4) -> str:
    if value is None:
        return "n/d"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def legacy_comparison_rows() -> list[dict]:
    candidates = [
        ("edge_autoencoder_baseline_v1", ROOT / "data" / "gnn" / "fox_graph" / "gnn_inference_summary.json"),
        ("pyg_gnn_v1", ROOT / "data" / "gnn" / "fox_graph" / "pyg_gnn_v1_inference_summary.json"),
        ("pyg_gnn_v2_legacy", ROOT / "data" / "gnn" / "fox_graph" / "pyg_gnn_v2_inference_summary.json"),
    ]
    rows = []
    for name, path in candidates:
        data = read_json(path)
        if not data:
            continue
        rows.append(
            {
                "model": name,
                "precision": data.get("precision") or data.get("metrics", {}).get("precision"),
                "recall": data.get("recall") or data.get("metrics", {}).get("recall"),
                "f1": data.get("f1") or data.get("metrics", {}).get("f1"),
                "pr_auc": data.get("prAuc") or data.get("pr_auc"),
                "anomaly_rows": data.get("anomalyRows"),
                "note": "pipeline anterior",
            }
        )
    return rows


def inject_v2_metrics(copied: dict[str, bool]) -> dict:
    metrics = read_json(NETFLOW_METRICS_JSON)
    training = read_json(NETFLOW_TRAINING_SUMMARY_JSON)
    if not metrics or not training:
        return {"metricsIncluded": False}

    confusion = training.get("confusionMatrix", {})
    comparison = legacy_comparison_rows()
    comparison.append(
        {
            "model": "pyg_gnn_v2_netflow",
            "precision": metrics.get("precision"),
            "recall": metrics.get("recall"),
            "f1": metrics.get("f1_score", metrics.get("f1")),
            "pr_auc": metrics.get("pr_auc"),
            "anomaly_rows": metrics.get("anomaly_rows"),
            "note": "pipeline v2 netflow limpio",
        }
    )

    html_rows = "\n".join(
        f"<tr><td>{row['model']}</td><td>{fmt(row.get('precision'))}</td><td>{fmt(row.get('recall'))}</td><td>{fmt(row.get('f1'))}</td><td>{fmt(row.get('pr_auc'))}</td><td>{fmt(row.get('anomaly_rows'), 0)}</td><td>{row['note']}</td></tr>"
        for row in comparison
    )
    html_section = f"""
<section id="metricas-v2">
  <h2>Métricas del modelo GNN v2 netflow</h2>
  <p>El modelo activo <code>pyg_gnn_v2_netflow</code> se entrenó con tráfico limpio de los dos primeros días y excluyendo la IP conocida <code>192.168.130.77</code> solo como filtro de entrenamiento. Las etiquetas de <code>validacion_fox.csv</code> se usaron únicamente después de la inferencia para evaluar.</p>
  <div class="cards">
    <article><span>Threshold</span><strong>{fmt(metrics.get('anomaly_threshold'))}</strong></article>
    <article><span>Anomalías</span><strong>{fmt(metrics.get('anomaly_rows'), 0)}</strong></article>
    <article><span>Precision</span><strong>{fmt(metrics.get('precision'))}</strong></article>
    <article><span>Recall</span><strong>{fmt(metrics.get('recall'))}</strong></article>
    <article><span>F1-score</span><strong>{fmt(metrics.get('f1_score') or metrics.get('f1'))}</strong></article>
    <article><span>PR-AUC</span><strong>{fmt(metrics.get('pr_auc'))}</strong></article>
  </div>
  <h3>Matriz de confusión</h3>
  <table><tr><th></th><th>Predicción anomalía</th><th>Predicción normal</th></tr>
    <tr><th>Real anomalía</th><td>{confusion.get('true_positives')}</td><td>{confusion.get('false_negatives')}</td></tr>
    <tr><th>Real normal</th><td>{confusion.get('false_positives')}</td><td>{confusion.get('true_negatives')}</td></tr>
  </table>
  <p><strong>Precision</strong> indica cuántas relaciones marcadas como anómalas eran realmente anómalas. <strong>Recall</strong> indica cuántas anomalías reales fueron detectadas. <strong>F1</strong> equilibra ambas.</p>
  <h3>Comparación histórica</h3>
  <p>La comparación es orientativa: los modelos legacy pertenecen al pipeline anterior y no usan exactamente la misma preparación netflow v2.</p>
  <table><tr><th>Modelo</th><th>Precision</th><th>Recall</th><th>F1</th><th>PR-AUC</th><th>Anomalías</th><th>Nota</th></tr>{html_rows}</table>
</section>
"""
    markdown_section = [
        "## Métricas del modelo GNN v2 netflow",
        "",
        "El modelo activo `pyg_gnn_v2_netflow` se entrenó con tráfico limpio de los dos primeros días y excluyendo `192.168.130.77` solo como filtro de entrenamiento. `validacion_fox.csv` se usó únicamente para evaluación posterior.",
        "",
        f"- Threshold: `{fmt(metrics.get('anomaly_threshold'))}`",
        f"- Anomalías detectadas: `{fmt(metrics.get('anomaly_rows'), 0)}`",
        f"- Precision: `{fmt(metrics.get('precision'))}`",
        f"- Recall: `{fmt(metrics.get('recall'))}`",
        f"- F1-score: `{fmt(metrics.get('f1_score') or metrics.get('f1'))}`",
        f"- PR-AUC: `{fmt(metrics.get('pr_auc'))}`",
        f"- ROC-AUC: `{fmt(metrics.get('roc_auc'))}`",
        "",
        "### Matriz de confusión",
        "",
        f"- TP: `{confusion.get('true_positives')}`",
        f"- FP: `{confusion.get('false_positives')}`",
        f"- TN: `{confusion.get('true_negatives')}`",
        f"- FN: `{confusion.get('false_negatives')}`",
        "",
        "### Comparación histórica",
        "",
        "| Modelo | Precision | Recall | F1 | PR-AUC | Anomalías | Nota |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in comparison:
        markdown_section.append(f"| {row['model']} | {fmt(row.get('precision'))} | {fmt(row.get('recall'))} | {fmt(row.get('f1'))} | {fmt(row.get('pr_auc'))} | {fmt(row.get('anomaly_rows'), 0)} | {row['note']} |")
    markdown = "\n".join(markdown_section) + "\n"

    for html_path in [FINAL_DIR / "informe.html", FINAL_DIR / "report.html"]:
        if copied.get(html_path.name) and html_path.is_file():
            text = html_path.read_text(encoding="utf-8", errors="ignore")
            if "metricas-v2" not in text:
                text = text.replace("<main>", "<main>\n" + html_section, 1) if "<main>" in text else html_section + text
                html_path.write_text(text, encoding="utf-8")
    md_path = FINAL_DIR / "report.md"
    if copied.get(md_path.name) and md_path.is_file():
        text = md_path.read_text(encoding="utf-8", errors="ignore")
        if "## Métricas del modelo GNN v2 netflow" not in text:
            md_path.write_text(markdown + "\n" + text, encoding="utf-8")
    return {"metricsIncluded": True, "metrics": metrics, "comparison": comparison}


def copy_if_exists(src: Path, dst: Path) -> bool:
    if not src.exists():
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.is_dir():
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
    else:
        shutil.copy2(src, dst)
    return True


def contains_secret(path: Path) -> bool:
    if not path.exists():
        return False
    text = path.read_text(encoding="utf-8", errors="ignore").lower()
    return any(marker.lower() in text for marker in SECRET_MARKERS)


def analysis_command(args: argparse.Namespace) -> list[str]:
    cmd = [
        sys.executable, "scripts/reporting/generate_analysis_report.py", "--top-n", str(args.top_n),
        "--include-internal-communication-maps", "--include-scenario-communication-maps",
    ]
    for kind in ("html", "markdown", "tables", "interactive"):
        if getattr(args, f"skip_{kind}"):
            cmd.append(f"--skip-{kind}")
    return cmd


def collect_outputs(args: argparse.Namespace) -> dict[str, bool]:
    """Respeta la selección incluso si el directorio contiene una ejecución anterior."""
    options = {
        "report.md": not args.skip_markdown,
        "report.html": not args.skip_html,
        "informe.html": not args.skip_html,
        "report_interactive.html": not args.skip_interactive,
        "report_data.json": True,
        "figures": True,
        "interactive_graphs": not args.skip_interactive,
        "tables": not args.skip_tables,
    }
    copied = {
        name: enabled and copy_if_exists(SOURCE_DIR / name, FINAL_DIR / name)
        for name, enabled in options.items()
    }
    if not copied["report_data.json"]:
        raise FileNotFoundError("La generación del informe no produjo report_data.json")
    return copied


def view_flags(copied: dict[str, bool]) -> dict[str, bool]:
    """Solo anuncia vistas que el informe ejecutivo puede mostrar con datos."""
    data = read_json(FINAL_DIR / "report_data.json") if copied["informe.html"] else {}
    graphs = data.get("confirmedCommunicationsReport", {}).get("graphs", [])
    groups = {g.get("group") for g in graphs if g.get("selectedEdges", 0) > 0}
    return {
        "globalViewGenerated": "" in groups,
        "intranetViewGenerated": "intranet" in groups,
        "dmzViewGenerated": "dmz" in groups,
        "internetViewGenerated": "external_internet" in groups,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--top-n", type=int, default=25)
    parser.add_argument("--skip-html", action="store_true")
    parser.add_argument("--skip-markdown", action="store_true")
    parser.add_argument("--skip-tables", action="store_true")
    parser.add_argument("--skip-interactive", action="store_true")
    args = parser.parse_args()

    cmd = analysis_command(args)
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"generate_analysis_report failed\nSTDOUT:\n{result.stdout[-4000:]}\nSTDERR:\n{result.stderr[-4000:]}")

    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    copied = collect_outputs(args)
    queries_src = ROOT / "data" / "analysis" / "graph_views" / "neo4j_visual_queries.cypher"
    queries_generated = copy_if_exists(queries_src, FINAL_DIR / "neo4j_queries.cypher")
    metric_payload = inject_v2_metrics(copied)

    def output(name: str) -> str | None:
        return str(FINAL_DIR / name) if copied[name] else None

    no_secrets = not any(
        contains_secret(FINAL_DIR / name)
        for name in ("report.html", "informe.html", "report_interactive.html") if copied[name]
    )
    source_summary_path = SOURCE_DIR / "report_summary.json"
    source_summary = read_json(source_summary_path)
    figures_generated = source_summary.get("figuresGenerated", 0) if copied["figures"] else 0
    interactive_generated = source_summary.get("interactiveGraphsGenerated", 0) if copied["interactive_graphs"] else 0
    valid = no_secrets and bool(metric_payload.get("metricsIncluded"))
    summary = {
        "status": "ok" if valid else "error",
        "outputDir": str(FINAL_DIR),
        "reportMarkdown": output("report.md"),
        "reportHtml": output("informe.html") or output("report.html"),
        "reportInteractiveHtml": output("report_interactive.html"),
        "summaryJson": str(SUMMARY_JSON),
        "dataJson": output("report_data.json"),
        "figuresGenerated": figures_generated,
        "interactiveGraphsGenerated": interactive_generated,
        "neo4jQueriesGenerated": queries_generated,
        **view_flags(copied),
        "noSecretsInHtml": no_secrets,
        "metricsIncluded": bool(metric_payload.get("metricsIncluded")),
        "modelType": "pyg_gnn_v2_netflow" if metric_payload.get("metricsIncluded") else None,
        "precision": metric_payload.get("metrics", {}).get("precision") if metric_payload.get("metricsIncluded") else None,
        "recall": metric_payload.get("metrics", {}).get("recall") if metric_payload.get("metricsIncluded") else None,
        "f1_score": metric_payload.get("metrics", {}).get("f1_score") if metric_payload.get("metricsIncluded") else None,
        "pr_auc": metric_payload.get("metrics", {}).get("pr_auc") if metric_payload.get("metricsIncluded") else None,
        "sourceReportSummary": source_summary,
        "validation": "FINAL REPORT OK" if valid else "FINAL REPORT FAIL",
    }
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if summary["status"] != "ok":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
