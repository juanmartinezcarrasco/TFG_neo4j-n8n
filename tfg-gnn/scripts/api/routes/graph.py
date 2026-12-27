"""Importación y enriquecimiento del grafo temporal."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from scripts.api.paths import (
    NETFLOW_GNN_SCORES_IMPORT_SUMMARY,
    NETFLOW_NEO4J_IMPORT_SUMMARY,
    NETWORK_SCOPE_SUMMARY,
    NETWORK_TOPOLOGY_SUMMARY,
)
from scripts.api.runtime import read_json_if_exists, run_python_script, run_step
from scripts.api.schemas import (
    BuildNetworkTopologyRequest,
    EnrichNetworkScopeRequest,
    ImportNetflowGnnScoresRequest,
    ImportNetflowWindowsRequest,
)


router = APIRouter()


@router.post("/neo4j/enrich-network-scope")
def enrich_network_scope(request: EnrichNetworkScopeRequest):
    """
    Enriquece el grafo Neo4j actual con scope de red sin resetear datos.
    """
    extra_args = []
    if request.config_path:
        extra_args.extend(["--config-path", request.config_path])
    if not request.update_device_labels:
        extra_args.append("--no-device-labels")
    if not request.update_service_labels:
        extra_args.append("--no-service-labels")

    cmd, result = run_python_script(
        "scripts/neo4j/enrich_network_scope.py",
        extra_args=extra_args,
    )
    if result.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "enrich_network_scope",
                "command": cmd,
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )

    summary = read_json_if_exists(NETWORK_SCOPE_SUMMARY)
    if summary is None:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "enrich_network_scope",
                "message": f"No se encontro el summary: {NETWORK_SCOPE_SUMMARY}",
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )

    return {
        "status": summary.get("status"),
        "step": "enrich_network_scope",
        "message": "Enriquecimiento de scope de red completado correctamente.",
        "outputSummary": str(NETWORK_SCOPE_SUMMARY),
        "totalDevices": summary.get("totalDevices"),
        "observedIps": summary.get("observedIps"),
        "enterpriseAssets": summary.get("enterpriseAssets"),
        "protectedEnterpriseAssets": summary.get("protectedEnterpriseAssets"),
        "knownScenarioAssets": summary.get("knownScenarioAssets"),
        "externalEndpoints": summary.get("externalEndpoints"),
        "externalObservedEndpoints": summary.get("externalObservedEndpoints"),
        "specialEndpoints": summary.get("specialEndpoints"),
        "unknownObservedEndpoints": summary.get("unknownObservedEndpoints"),
        "totalServices": summary.get("totalServices"),
        "observedServiceEndpoints": summary.get("observedServiceEndpoints"),
        "enterpriseServices": summary.get("enterpriseServices"),
        "enterpriseServiceEndpointsObserved": summary.get("enterpriseServiceEndpointsObserved"),
        "candidateEnterpriseServices": summary.get("candidateEnterpriseServices"),
        "scannedPortEndpoints": summary.get("scannedPortEndpoints"),
        "externalServiceEndpoints": summary.get("externalServiceEndpoints"),
        "externalServices": summary.get("externalServices"),
        "specialServiceEndpoints": summary.get("specialServiceEndpoints"),
        "specialServices": summary.get("specialServices"),
        "unknownServiceEndpoints": summary.get("unknownServiceEndpoints"),
        "contradictoryDevices": summary.get("contradictoryDevices"),
        "contradictoryServices": summary.get("contradictoryServices"),
        "validation": summary.get("validation"),
        "stdout_tail": result.stdout[-3000:],
    }


@router.post("/neo4j/build-network-topology")
def build_network_topology(request: BuildNetworkTopologyRequest):
    """
    Construye una capa analitica agregada de topologia empresarial.
    """
    extra_args = []
    if not request.include_external_summary:
        extra_args.append("--skip-external-summary")
    if not request.rebuild_zone_relationships:
        extra_args.append("--no-rebuild-zone-relationships")

    cmd, result = run_python_script(
        "scripts/neo4j/build_network_topology.py",
        extra_args=extra_args,
    )
    if result.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "build_network_topology",
                "command": cmd,
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )

    summary = read_json_if_exists(NETWORK_TOPOLOGY_SUMMARY)
    if summary is None:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "build_network_topology",
                "message": f"No se encontro el summary: {NETWORK_TOPOLOGY_SUMMARY}",
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )

    return {
        "status": summary.get("status"),
        "step": "build_network_topology",
        "message": "Topología empresarial agregada construida correctamente.",
        "outputSummary": str(NETWORK_TOPOLOGY_SUMMARY),
        "observedIps": summary.get("observedIps"),
        "enterpriseAssets": summary.get("enterpriseAssets"),
        "protectedEnterpriseAssets": summary.get("protectedEnterpriseAssets"),
        "knownScenarioAssets": summary.get("knownScenarioAssets"),
        "externalEndpoints": summary.get("externalEndpoints"),
        "externalObservedEndpoints": summary.get("externalObservedEndpoints"),
        "enterpriseServices": summary.get("enterpriseServices"),
        "observedServiceEndpoints": summary.get("observedServiceEndpoints"),
        "enterpriseServiceEndpointsObserved": summary.get("enterpriseServiceEndpointsObserved"),
        "candidateEnterpriseServices": summary.get("candidateEnterpriseServices"),
        "scannedPortEndpoints": summary.get("scannedPortEndpoints"),
        "externalServices": summary.get("externalServiceEndpoints"),
        "specialServiceEndpoints": summary.get("specialServiceEndpoints"),
        "unknownObservedEndpoints": summary.get("unknownObservedEndpoints"),
        "unknownServiceEndpoints": summary.get("unknownServiceEndpoints"),
        "networkZones": summary.get("networkZones"),
        "zoneCommunications": summary.get("zoneCommunications"),
        "validation": summary.get("validation"),
        "stdout_tail": result.stdout[-3000:],
    }


@router.post("/neo4j/import-netflow-windows")
def import_netflow_windows(request: ImportNetflowWindowsRequest | None = None):
    """
    Pipeline v2: importa solo `netflow_fox.csv` al grafo base.
    `resetDatabase` es `false` por defecto.
    """
    request = request or ImportNetflowWindowsRequest()
    extra_args = [
        "--input-csv",
        request.input_csv,
        "--window-size-seconds",
        str(request.window_size_seconds),
    ]
    if request.resetDatabase:
        extra_args.append("--reset-database")
    summary, result = run_step(
        "import_netflow_windows", "scripts/neo4j/import_netflow_windows_to_neo4j.py",
        NETFLOW_NEO4J_IMPORT_SUMMARY, extra_args,
    )
    return {
        "status": summary.get("status"),
        "step": "import_netflow_windows",
        "devices": summary.get("devices"),
        "services": summary.get("services"),
        "timeWindows": summary.get("timeWindows"),
        "observedInWindow": summary.get("observedInWindow"),
        "consumes": summary.get("consumes"),
        "offers": summary.get("offers"),
        "resetDatabase": summary.get("resetDatabase"),
        "noGroundTruthPropertiesInNeo4j": summary.get("noGroundTruthPropertiesInNeo4j"),
        "importedFrom": summary.get("importedFrom"),
        "validation": summary.get("validation"),
        "stdout_tail": result.stdout[-3000:],
    }


@router.post("/neo4j/import-netflow-gnn-scores")
def import_netflow_gnn_scores(request: ImportNetflowGnnScoresRequest | None = None):
    """
    Pipeline v2: importa scores GNN ya calculados usando MATCH sobre
    relaciones existentes.
    """
    request = request or ImportNetflowGnnScoresRequest()
    extra_args = ["--scores-csv", request.scores_csv, "--metrics-json", request.metrics_json, "--model-type", request.model_type]
    summary, result = run_step(
        "import_netflow_gnn_scores", "scripts/neo4j/import_netflow_gnn_scores.py",
        NETFLOW_GNN_SCORES_IMPORT_SUMMARY, extra_args,
    )
    return {
        "status": summary.get("status"),
        "step": "import_netflow_gnn_scores",
        "activeModelType": summary.get("activeModelType"),
        "relationshipsMatched": summary.get("relationshipsMatched"),
        "relationshipsUpdated": summary.get("relationshipsUpdated"),
        "missingRelationships": summary.get("missingRelationships"),
        "deviceScoresUpdated": summary.get("deviceScoresUpdated"),
        "serviceScoresUpdated": summary.get("serviceScoresUpdated"),
        "timeWindowScoresUpdated": summary.get("timeWindowScoresUpdated"),
        "modelRunCreated": summary.get("modelRunCreated"),
        "validation": summary.get("validation"),
        "stdout_tail": result.stdout[-3000:],
    }
