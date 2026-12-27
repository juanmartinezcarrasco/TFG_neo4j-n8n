"""Cuerpos de petición de FastAPI para los flujos actuales e históricos."""

from pydantic import BaseModel, Field


class ExportGraphViewsRequest(BaseModel):
    top_n: int = Field(default=50, ge=1, le=500)
    suspicious_ip_limit: int = Field(default=20, ge=1, le=200)
    affected_services_limit: int = Field(default=20, ge=1, le=200)
    write_neo4j_cases: bool = False
    write_visual_graphs: bool = True
    include_internal_communication_maps: bool = True
    internal_map_max_edges: int = Field(default=80, ge=1, le=500)
    internal_map_top_services_per_device: int = Field(default=8, ge=1, le=100)
    internal_map_min_total_bytes: int = Field(default=1, ge=0)
    include_scenario_communication_maps: bool = True
    scenario_map_max_edges: int = Field(default=100, ge=1, le=1000)
    scenario_map_include_zero_byte_scans: bool = True
    scenario_map_include_attacker: bool = True


class GenerateAnalysisReportRequest(BaseModel):
    top_n: int = Field(default=25, ge=1, le=200)
    include_html: bool = True
    include_markdown: bool = True
    include_tables: bool = True
    include_visual_graphs: bool = True
    include_internal_communication_maps: bool = True
    include_scenario_communication_maps: bool = True


class EnrichNetworkScopeRequest(BaseModel):
    config_path: str | None = None
    update_device_labels: bool = True
    update_service_labels: bool = True


class BuildNetworkTopologyRequest(BaseModel):
    include_external_summary: bool = True
    rebuild_zone_relationships: bool = True


class ImportGnnScoresRequest(BaseModel):
    model_type: str = "edge_autoencoder_baseline"


class PrepareGnnDatasetRequest(BaseModel):
    include_pyg: bool = True
    include_pyg_v2: bool = False


class TrainGnnModelRequest(BaseModel):
    model_type: str = "edge_autoencoder_baseline"


class RunGnnInferenceRequest(BaseModel):
    model_type: str = "edge_autoencoder_baseline"


class ImportNetflowWindowsRequest(BaseModel):
    input_csv: str = "data/processed/fox/netflow_fox.csv"
    resetDatabase: bool = False
    window_size_seconds: int = 60


class TrainScoreEvaluateRequest(BaseModel):
    model_type: str = "pyg_gnn_v2_netflow"
    run_id: str | None = None
    fold_id: str | None = None
    train_start: str = "2022-01-15T00:00:00"
    train_end: str = "2022-01-16T23:59:59"
    test_start: str | None = None
    test_end: str | None = None
    exclude_ips_from_train: list[str] = Field(default_factory=lambda: ["192.168.130.77"])
    validation_csv: str = "data/processed/fox/validacion_fox.csv"
    threshold_method: str = "train_percentile"
    threshold_percentile: float = 99.0
    safe_audit_only: bool = False
    output_subdir: str | None = None
    import_to_neo4j: bool = False
    update_active_model: bool = False


class TrainFromNeo4jRequest(BaseModel):
    scenario: str = "fox"
    fold: str = "fold3"
    run_id: str | None = None
    train_start: str = "2022-01-15T00:00:00"
    train_end: str = "2022-01-17T09:04:45"
    test_start: str = "2022-01-17T09:04:46"
    test_end: str = "2022-01-19T23:59:59"
    exclude_ip: list[str] = Field(default_factory=lambda: ["192.168.130.77"])
    dry_run: bool = True
    import_scores_to_neo4j: bool = False
    epochs: int = Field(default=50, ge=1, le=500)
    patience: int = Field(default=8, ge=1, le=100)


class InferFromNeo4jRequest(BaseModel):
    scenario: str = "fox"
    model_dir: str = "models/neo4j_gnn_v2_netflow/fox_fold3_pre_attack_train"
    run_id: str | None = None
    start: str | None = None
    end: str | None = None
    threshold: float | None = None
    write_to_neo4j: bool = False
    score_property: str = "neo4jAnomalyScore"
    flag_property: str = "neo4jIsAnomaly"
    dry_run: bool = True


class ImportNetflowGnnScoresRequest(BaseModel):
    scores_csv: str = "data/gnn/netflow_fox/gnn_scores.csv"
    metrics_json: str = "data/gnn/netflow_fox/gnn_metrics.json"
    model_type: str = "pyg_gnn_v2_netflow"


class AlertGnnDiscordSummaryRequest(BaseModel):
    mode: str = "offline_summary"
    notifyAndMark: bool = False
    limit: int = Field(default=5, ge=1, le=25)


class GenerateFinalReportRequest(BaseModel):
    top_n: int = Field(default=25, ge=1, le=200)
    include_html: bool = True
    include_markdown: bool = True
    include_tables: bool = True
    include_interactive: bool = True
SUPPORTED_GNN_MODEL_TYPES = {"edge_autoencoder_baseline", "pyg_gnn_v1", "pyg_gnn_v2"}
