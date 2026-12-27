"""Punto de entrada de Uvicorn y composición de las rutas de n8n."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .routes import analysis, dataset, graph, legacy, legacy_gnn, neo4j_pyg, outputs, training
from .runtime import StepError


app = FastAPI(title="TFG Pipeline API")

for module in (dataset, graph, training, neo4j_pyg, outputs, analysis, legacy, legacy_gnn):
    app.include_router(module.router)


@app.exception_handler(StepError)
async def step_error_handler(request: Request, exc: StepError):
    return JSONResponse(status_code=500, content=exc.payload)
