"""Página de exploración del grafo exportado."""

from __future__ import annotations

import html
import json

from scripts.reporting.analysis.formatting import display
from scripts.reporting.analysis.model_data import model_rows_from_comparison


def build_interactive_html(graphs: list[dict], graph_paths: list[str], model_comparison: dict | None = None) -> str:
    embedded = json.dumps(graphs, ensure_ascii=False).replace("</", "<\\/")
    options = "".join(
        f'<option value="{html.escape(graph["graphId"])}">{html.escape(display(graph.get("title"), graph["graphId"]))}</option>'
        for graph in graphs
    )
    path_list = "".join(f"<li><code>{html.escape(path)}</code></li>" for path in graph_paths)
    model_comparison = model_comparison or {}
    model_rows = model_rows_from_comparison(model_comparison)
    if model_rows:
        model_items = "".join(
            "<tr>"
            f"<td><code>{html.escape(display(row.get('label')))}</code></td>"
            f"<td>{html.escape(str(row.get('precision', '')))}</td>"
            f"<td>{html.escape(str(row.get('recall', '')))}</td>"
            f"<td>{html.escape(str(row.get('f1', '')))}</td>"
            f"<td>{html.escape(str(row.get('anomalyRows', '')))}</td>"
            f"<td>{html.escape(str(row.get('usesPytorchGeometric', '')))}</td>"
            f"<td>{html.escape(str(row.get('usesMessagePassing', '')))}</td>"
            f"<td>{html.escape(str(row.get('usesEdgeAttrInMessagePassing', '')))}</td>"
            "</tr>"
            for row in model_rows
        )
        model_section = (
            "<h3>Comparativa de modelos</h3>"
            f"<p class=\"muted\">Modelo activo en Neo4j: <code>{html.escape(display(model_comparison.get('activeModelType'), 'unknown'))}</code>.</p>"
            "<p class=\"muted\"><code>edge_autoencoder_baseline_v1</code> es el baseline de aristas archivado. "
            "<code>pyg_gnn_v1</code> usa GraphSAGE message passing y <code>pyg_gnn_v2</code> usa edge_attr en message passing.</p>"
            "<table><thead><tr><th>Modelo</th><th>Precision</th><th>Recall</th><th>F1</th><th>Anomalias</th><th>PyG</th><th>Message passing</th><th>edge_attr MP</th></tr></thead>"
            f"<tbody>{model_items}</tbody></table>"
            f"<p class=\"muted\">{html.escape(model_comparison.get('interpretation', 'Comparativa experimental disponible en report.html.'))}</p>"
        )
    else:
        model_section = (
            "<h3>Comparativa de modelos</h3>"
            "<p class=\"muted\">Comparativa no disponible. Ejecute Workflow 04-06 con model_type=pyg_gnn_v1 y regenere el informe.</p>"
        )
    style = """
    body { margin: 0; font-family: system-ui, -apple-system, Segoe UI, sans-serif; color: #17202a; background: #f8fafc; }
    header { padding: 18px 24px; background: #102a43; color: #f8fafc; }
    header h1 { margin: 0 0 6px; font-size: 1.4rem; }
    main { display: grid; grid-template-columns: minmax(0, 1fr) 340px; min-height: calc(100vh - 88px); }
    .toolbar { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; padding: 12px 16px; background: #fff; border-bottom: 1px solid #d9e2ec; }
    select, input, button { font: inherit; padding: 7px 9px; border: 1px solid #bcccdc; border-radius: 6px; background: #fff; }
    button { cursor: pointer; }
    #canvas-wrap { position: relative; overflow: hidden; background: #ffffff; }
    #graph-svg { width: 100%; height: calc(100vh - 145px); display: block; touch-action: none; cursor: grab; }
    #graph-svg:active { cursor: grabbing; }
    aside { border-left: 1px solid #d9e2ec; background: #ffffff; padding: 16px; overflow: auto; }
    .muted { color: #65758b; }
    .pill { display: inline-block; margin: 2px 4px 2px 0; padding: 2px 7px; border-radius: 999px; background: #edf2f7; font-size: .78rem; }
    pre { white-space: pre-wrap; word-break: break-word; background: #102a43; color: #f0f4f8; padding: 10px; border-radius: 6px; font-size: .78rem; }
    table { width: 100%; border-collapse: collapse; margin: 8px 0 14px; font-size: .82rem; }
    th, td { border-bottom: 1px solid #d9e2ec; padding: 6px 4px; text-align: left; vertical-align: top; }
    th { color: #334e68; font-weight: 700; }
    .node text { pointer-events: none; }
    .node circle { stroke: #334e68; stroke-width: 1.5; }
    .node.highlight circle { stroke: #d97706; stroke-width: 4; }
    .edge { stroke: #52606d; stroke-width: 1.5; opacity: .75; marker-end: url(#arrow); }
    .edge-hit { stroke: transparent; stroke-width: 14; cursor: pointer; }
    .edge.highlight { stroke: #d97706; stroke-width: 3; opacity: 1; }
    .hidden { display: none; }
    @media (max-width: 900px) { main { grid-template-columns: 1fr; } aside { border-left: 0; border-top: 1px solid #d9e2ec; } #graph-svg { height: 68vh; } }
    """
    script = """
    const graphs = JSON.parse(document.getElementById('graph-data').textContent);
    const graphById = new Map(graphs.map(g => [g.graphId, g]));
    const colors = {VizInternalAttackerDevice:'#E53935', VizInternalDevice:'#FFD84A', VizInternalService:'#2196F3', VizScenarioAttackerDevice:'#E53935', VizScenarioDevice:'#90A4AE', VizScenarioService:'#90A4AE', VizPhase:'#ffb3a7', VizIp:'#f6ad55', VizService:'#f6e05e', VizCase:'#c4b5fd', VizWindow:'#d8b4fe', VizZone:'#a7f3d0', VizNode:'#bfdbfe'};
    const svg = document.getElementById('graph-svg');
    const viewport = document.getElementById('viewport');
    const selector = document.getElementById('graph-selector');
    const search = document.getElementById('search');
    const details = document.getElementById('details');
    let currentGraph = null;
    let positions = new Map();
    let scale = 1, tx = 0, ty = 0;
    let draggingNode = null, draggingCanvas = null;

    function esc(v){ return String(v ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
    function radius(node){ if (String(node.nodeKind||'').startsWith('scenario_')) return node.nodeKind === 'scenario_service' ? 46 : (node.nodeKind === 'scenario_attacker_device' ? 56 : 48); if (node.layout === 'bipartite_internal' || String(node.nodeKind||'').startsWith('internal_')) return node.nodeKind === 'internal_service' ? 56 : 48; return Math.min(64, Math.max(34, 28 + Math.sqrt((node.edges || 1)) * 6)); }
    function nodeColor(node){ return node.color || (node.properties && node.properties.nodeColor) || colors[node.type] || '#e2e8f0'; }
    function nodeTextColor(node){ return ['internal_service','internal_attacker_device','scenario_service','scenario_attacker_device'].includes(node.nodeKind) ? '#ffffff' : '#102a43'; }
    function readableType(node){ if (node.nodeKind === 'internal_service' || node.nodeKind === 'scenario_service') return 'Service'; if (String(node.nodeKind||'').startsWith('internal_') || String(node.nodeKind||'').startsWith('scenario_')) return 'Device'; return node.type || 'Nodo'; }
    function setTransform(){ viewport.setAttribute('transform', `translate(${tx},${ty}) scale(${scale})`); }
    function layout(graph){
      const deg = new Map(graph.nodes.map(n => [n.id, 0]));
      graph.edges.forEach(e => { deg.set(e.source, (deg.get(e.source)||0)+1); deg.set(e.target, (deg.get(e.target)||0)+1); });
      graph.nodes.forEach(n => n.edges = deg.get(n.id) || 0);
      if (graph.layout === 'bipartite_internal' || graph.layout === 'scenario_columns' || graph.nodes.some(n => n.fixed)) {
        positions.clear();
        graph.nodes.forEach(n => positions.set(n.id, {x: Number(n.x || 0), y: Number(n.y || 0)}));
        scale = 1; tx = 190; ty = 25; setTransform();
        return;
      }
      const width = 1200, height = 760, cx = width/2, cy = height/2;
      const ranked = [...graph.nodes].sort((a,b) => (b.edges-a.edges) || a.label.localeCompare(b.label));
      positions.clear();
      if (!ranked.length) return;
      positions.set(ranked[0].id, {x: cx, y: cy});
      const rest = ranked.slice(1);
      const rings = Math.max(1, Math.ceil(rest.length / 12));
      rest.forEach((node, i) => {
        const ring = Math.floor(i / 12) + 1;
        const inRing = rest.filter((_, j) => Math.floor(j / 12) + 1 === ring).length;
        const idx = i % 12;
        const angle = (Math.PI * 2 * idx) / Math.max(inRing, 1);
        const r = 170 + (ring - 1) * 150;
        positions.set(node.id, {x: cx + Math.cos(angle)*r, y: cy + Math.sin(angle)*r});
      });
      scale = 1; tx = 0; ty = 0; setTransform();
    }
    function labelLines(text, max=18){
      const words = String(text || '').replace(/\\n/g,' ').split(/\\s+/).filter(Boolean);
      const lines = []; let line = '';
      for (const word of words) {
        const candidate = `${line} ${word}`.trim();
        if (candidate.length <= max) line = candidate;
        else { if (line) lines.push(line); line = word.slice(0, max); }
        if (lines.length >= 3) break;
      }
      if (line && lines.length < 3) lines.push(line);
      return lines.length ? lines : ['Nodo'];
    }
    function showDetails(kind, item){
      const props = item.properties || {};
      const labels = item.labels ? item.labels.map(l => `<span class="pill">${esc(l)}</span>`).join('') : '';
      details.innerHTML = `<h2>${esc(kind)}</h2><h3>${esc(item.label || item.type || item.id)}</h3>${labels}<pre>${esc(JSON.stringify(props, null, 2))}</pre>`;
    }
    function render(){
      const graph = currentGraph;
      viewport.innerHTML = '';
      const nodeIds = new Set(graph.nodes.map(n => n.id));
      graph.edges.filter(e => nodeIds.has(e.source) && nodeIds.has(e.target)).forEach(edge => {
        const a = positions.get(edge.source), b = positions.get(edge.target);
        if (!a || !b) return;
        const hit = document.createElementNS('http://www.w3.org/2000/svg','line');
        hit.setAttribute('x1', a.x); hit.setAttribute('y1', a.y); hit.setAttribute('x2', b.x); hit.setAttribute('y2', b.y);
        hit.setAttribute('class','edge-hit');
        hit.addEventListener('click', ev => { ev.stopPropagation(); document.querySelectorAll('.highlight').forEach(el => el.classList.remove('highlight')); line.classList.add('highlight'); showDetails('Relación', edge); });
        const line = document.createElementNS('http://www.w3.org/2000/svg','line');
        line.setAttribute('x1', a.x); line.setAttribute('y1', a.y); line.setAttribute('x2', b.x); line.setAttribute('y2', b.y);
        line.setAttribute('class','edge');
        line.setAttribute('stroke-width', edge.width || 1.5);
        if (edge.color) line.setAttribute('stroke', edge.color);
        viewport.appendChild(line); viewport.appendChild(hit);
        if (graph.layout === 'bipartite_internal' || graph.layout === 'scenario_columns' || graph.edges.length <= 18) {
          const t = document.createElementNS('http://www.w3.org/2000/svg','text');
          t.setAttribute('x',(a.x+b.x)/2); t.setAttribute('y',(a.y+b.y)/2 - 6); t.setAttribute('text-anchor','middle'); t.setAttribute('font-size','11'); t.setAttribute('font-weight','700'); t.setAttribute('fill','#334e68'); t.textContent = edge.displayLabel || edge.label || '';
          viewport.appendChild(t);
        }
      });
      graph.nodes.forEach(node => {
        const p = positions.get(node.id); if (!p) return;
        const g = document.createElementNS('http://www.w3.org/2000/svg','g');
        g.setAttribute('class','node'); g.dataset.label = `${node.displayLabel || node.label} ${node.id} ${JSON.stringify(node.properties || {})}`.toLowerCase();
        const shape = node.shape === 'rect' || node.nodeKind === 'scenario_service';
        const c = document.createElementNS('http://www.w3.org/2000/svg', shape ? 'rect' : 'circle');
        if (shape) {
          c.setAttribute('x', p.x - 72); c.setAttribute('y', p.y - 32); c.setAttribute('width', 144); c.setAttribute('height', 64); c.setAttribute('rx', 12);
        } else {
          c.setAttribute('cx', p.x); c.setAttribute('cy', p.y); c.setAttribute('r', radius(node));
        }
        c.setAttribute('fill', nodeColor(node));
        g.appendChild(c);
        const type = document.createElementNS('http://www.w3.org/2000/svg','text');
        type.setAttribute('x', p.x); type.setAttribute('y', p.y - radius(node) + 16); type.setAttribute('text-anchor','middle'); type.setAttribute('font-size','10'); type.setAttribute('fill', nodeTextColor(node)); type.textContent = readableType(node);
        g.appendChild(type);
        labelLines(node.displayLabel || node.label, (graph.layout === 'bipartite_internal' || graph.layout === 'scenario_columns') ? 23 : 18).forEach((line, i) => {
          const t = document.createElementNS('http://www.w3.org/2000/svg','text');
          t.setAttribute('x', p.x); t.setAttribute('y', p.y - 12 + i*15); t.setAttribute('text-anchor','middle'); t.setAttribute('font-size','12'); t.setAttribute('font-weight','700'); t.setAttribute('fill', nodeTextColor(node)); t.textContent = line;
          g.appendChild(t);
        });
        g.addEventListener('pointerdown', ev => { ev.stopPropagation(); draggingNode = {node, startX: ev.clientX, startY: ev.clientY}; g.setPointerCapture(ev.pointerId); });
        g.addEventListener('click', ev => { ev.stopPropagation(); document.querySelectorAll('.highlight').forEach(el => el.classList.remove('highlight')); g.classList.add('highlight'); showDetails('Nodo', node); });
        viewport.appendChild(g);
      });
      applySearch();
    }
    function loadGraph(id){
      currentGraph = graphById.get(id) || graphs[0];
      document.getElementById('graph-title').textContent = currentGraph.title || currentGraph.graphId;
      document.getElementById('graph-description').textContent = currentGraph.description || '';
      layout(currentGraph); render(); showDetails('Grafo', {label: currentGraph.title, properties: {graphId: currentGraph.graphId, nodes: currentGraph.nodes.length, edges: currentGraph.edges.length}});
    }
    function applySearch(){
      const q = search.value.trim().toLowerCase();
      document.querySelectorAll('.node').forEach(n => n.classList.toggle('hidden', q && !n.dataset.label.includes(q)));
    }
    selector.addEventListener('change', () => loadGraph(selector.value));
    search.addEventListener('input', applySearch);
    document.getElementById('reset').addEventListener('click', () => loadGraph(currentGraph.graphId));
    svg.addEventListener('wheel', ev => { ev.preventDefault(); const factor = ev.deltaY < 0 ? 1.1 : 0.9; scale = Math.min(4, Math.max(.25, scale * factor)); setTransform(); });
    svg.addEventListener('pointerdown', ev => { if (ev.target === svg) draggingCanvas = {x: ev.clientX, y: ev.clientY}; });
    svg.addEventListener('pointermove', ev => {
      if (draggingNode) {
        const p = positions.get(draggingNode.node.id); p.x += (ev.clientX - draggingNode.startX)/scale; p.y += (ev.clientY - draggingNode.startY)/scale; draggingNode.startX = ev.clientX; draggingNode.startY = ev.clientY; render();
      } else if (draggingCanvas) {
        tx += ev.clientX - draggingCanvas.x; ty += ev.clientY - draggingCanvas.y; draggingCanvas = {x: ev.clientX, y: ev.clientY}; setTransform();
      }
    });
    svg.addEventListener('pointerup', () => { draggingNode = null; draggingCanvas = null; });
    svg.addEventListener('pointerleave', () => { draggingNode = null; draggingCanvas = null; });
    if (graphs.length) {
      loadGraph(graphs[0].graphId);
    } else {
      selector.disabled = search.disabled = document.getElementById('reset').disabled = true;
      document.getElementById('graph-title').textContent = 'Sin grafos disponibles';
      document.getElementById('details').textContent = 'No hay relaciones para mostrar en esta ejecución.';
    }
    """
    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>Informe interactivo de grafos visuales</title>
  <style>{style}</style>
</head>
<body>
  <header>
    <h1>Informe interactivo de grafos visuales</h1>
    <p>Visor offline de la capa Viz*. Permite zoom/pan, mover nodos, buscar entidades y revisar propiedades. Es una vista explicativa de actividad anomala observada, no una reconstruccion causal exacta.</p>
  </header>
  <main>
    <section>
      <div class="toolbar">
        <label>Grafo <select id="graph-selector">{options}</select></label>
        <label>Buscar <input id="search" placeholder="label, IP, serviceId..."></label>
        <button id="reset" type="button">Reset layout</button>
        <span class="muted">Datos exportados en <code>interactive_graphs/*.json</code></span>
      </div>
      <div id="canvas-wrap">
        <svg id="graph-svg" viewBox="0 0 1200 760" aria-label="Visor SVG interactivo con zoom, pan y propiedades">
          <defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#52606d"/></marker></defs>
          <g id="viewport"></g>
        </svg>
      </div>
    </section>
    <aside>
      <h2 id="graph-title">VizGraph</h2>
      <p id="graph-description" class="muted"></p>
      <h3>Metodologia</h3>
      <p class="muted">Los nodos Viz* son una capa de presentacion generada por el Workflow 08. No modifican Device, Service, TimeWindow ni OBSERVED_IN_WINDOW, y no se usan como features del modelo.</p>
      {model_section}
      <h3>JSON generados</h3>
      <ul>{path_list}</ul>
      <div id="details"><p class="muted">Seleccione un nodo o relacion para ver propiedades.</p></div>
    </aside>
  </main>
  <script id="graph-data" type="application/json">{embedded}</script>
  <script>{script}</script>
</body>
</html>
"""
