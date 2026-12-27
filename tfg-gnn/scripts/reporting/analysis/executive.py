"""Vista ejecutiva del análisis de comunicaciones."""

from __future__ import annotations

import html
import json

from scripts.reporting.analysis.communication_graph import render_timeline_svg
from scripts.reporting.analysis.formatting import display
from scripts.reporting.analysis.networks import SUBNET_GROUPS
from scripts.reporting.analysis.sections import html_table, render_top_bar_svg


def build_informe_interactive_viewer(report: dict) -> str:
    graphs = report.get("graphs", [])
    if not graphs:
        return '<p class="muted">No hay grafos disponibles para el visor interactivo.</p>'
    graph_payload = json.dumps(graphs, ensure_ascii=False).replace("</", "<\\/")
    group_payload = json.dumps(SUBNET_GROUPS, ensure_ascii=False).replace("</", "<\\/")
    options = "".join(
        f'<option value="{html.escape(graph["graphId"])}">{html.escape(display(graph.get("title"), graph["graphId"]))}</option>'
        for graph in graphs
    )
    group_controls = "".join(
        f'<label><input type="checkbox" class="subnet-filter" value="{html.escape(group["key"])}" checked> {html.escape(group["title"])}</label>'
        for group in SUBNET_GROUPS
    )
    script = """
    const infGraphs = JSON.parse(document.getElementById('inf-graphs-data').textContent);
    const infGroups = JSON.parse(document.getElementById('inf-groups-data').textContent);
    const infById = new Map(infGraphs.map(g => [g.graphId, g]));
    const infSvg = document.getElementById('inf-svg');
    const infView = document.getElementById('inf-view');
    const infDetails = document.getElementById('inf-details');
    const infSelector = document.getElementById('inf-selector');
    let infScale = 1, infTx = 0, infTy = 0, infDrag = null;
    function esc(v){ return String(v ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
    function activeGroups(){ return new Set([...document.querySelectorAll('.subnet-filter')].filter(c=>c.checked).map(c=>c.value)); }
    function groupColor(key){ const g = infGroups.find(x => x.key === key); return g ? (g.color || '#94A3B8') : '#94A3B8'; }
    function visible(edge){
      const groups = activeGroups();
      if (!groups.has(edge.sourceGroup) || !groups.has(edge.serviceGroup)) return false;
      if (document.getElementById('inf-only-anom').checked && !edge.pygV2Anomaly) return false;
      return Number(edge.bytes || 0) >= Number(document.getElementById('inf-min-bytes').value || 0);
    }
    function setTransform(){ infView.setAttribute('transform', `translate(${infTx},${infTy}) scale(${infScale})`); }
    function details(kind, obj){ infDetails.innerHTML = `<strong>${esc(kind)}</strong><pre>${esc(JSON.stringify(obj, null, 2))}</pre>`; }
    function renderInf(){
      const graph = infById.get(infSelector.value) || infGraphs[0];
      const edges = (graph.edges || []).filter(visible).slice(0, 160);
      const nodes = new Map();
      for (const e of edges) {
        const did = 'device:' + e.srcIp, sid = 'service:' + e.serviceId;
        if (!nodes.has(did)) nodes.set(did, {id:did, kind:'Device', label:e.srcIp, group:e.sourceGroup, bytes:0});
        if (!nodes.has(sid)) nodes.set(sid, {id:sid, kind:'Service', label:e.serviceLabel || e.serviceId, group:e.serviceGroup, bytes:0});
        nodes.get(did).bytes += Number(e.bytes || 0);
        nodes.get(sid).bytes += Number(e.bytes || 0);
      }
      const devices = [...nodes.values()].filter(n => n.kind === 'Device').sort((a,b)=>b.bytes-a.bytes || a.label.localeCompare(b.label));
      const services = [...nodes.values()].filter(n => n.kind === 'Service').sort((a,b)=>b.bytes-a.bytes || a.label.localeCompare(b.label));
      const height = Math.max(700, 140 + Math.max(devices.length, services.length) * 72);
      infSvg.setAttribute('viewBox', `0 0 1060 ${height}`);
      infView.innerHTML = '<defs><marker id="inf-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L10 5 L0 10z" fill="#64748b"/></marker></defs>';
      const pos = new Map();
      const place = (items, x) => {
        const gap = Math.max(58, Math.min(96, (height - 170) / Math.max(items.length - 1, 1)));
        items.forEach((n, i) => pos.set(n.id, {x, y: 90 + i * gap}));
      };
      place(devices, 150); place(services, 800);
      for (const e of edges) {
        const a = pos.get('device:' + e.srcIp), b = pos.get('service:' + e.serviceId);
        if (!a || !b) continue;
        const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
        line.setAttribute('x1', a.x); line.setAttribute('y1', a.y); line.setAttribute('x2', b.x); line.setAttribute('y2', b.y);
        line.setAttribute('stroke', e.pygV2Anomaly && document.getElementById('inf-red-anom').checked ? '#DC2626' : '#94A3B8');
        line.setAttribute('stroke-width', Math.max(2, Math.min(8, 1.5 + Math.log10(Number(e.bytes || 1) + 1))));
        line.setAttribute('opacity', e.pygV2Anomaly ? '0.95' : '0.72');
        line.setAttribute('marker-end', 'url(#inf-arrow)');
        line.addEventListener('click', () => details('Relación', e));
        infView.appendChild(line);
        const label = document.createElementNS('http://www.w3.org/2000/svg', 'text');
        label.setAttribute('x', (a.x + b.x) / 2); label.setAttribute('y', (a.y + b.y) / 2 - 8);
        label.setAttribute('text-anchor', 'middle'); label.setAttribute('font-size', '12'); label.setAttribute('font-weight', '800'); label.setAttribute('fill', '#334155');
        label.textContent = e.bytesHuman || e.totalBytesHuman || '';
        infView.appendChild(label);
      }
      for (const n of [...devices, ...services]) {
        const p = pos.get(n.id); if (!p) continue;
        const g = document.createElementNS('http://www.w3.org/2000/svg', 'g');
        const isSvc = n.kind === 'Service';
        const shape = document.createElementNS('http://www.w3.org/2000/svg', isSvc ? 'rect' : 'circle');
        if (isSvc) {
          shape.setAttribute('x', p.x - 82); shape.setAttribute('y', p.y - 32); shape.setAttribute('width', 164); shape.setAttribute('height', 64); shape.setAttribute('rx', 12); shape.setAttribute('fill', '#2196F3'); shape.setAttribute('stroke', '#0D47A1');
        } else {
          shape.setAttribute('cx', p.x); shape.setAttribute('cy', p.y); shape.setAttribute('r', 48); shape.setAttribute('fill', groupColor(n.group)); shape.setAttribute('stroke', '#92400E');
        }
        shape.setAttribute('stroke-width', '2'); g.appendChild(shape);
        String(n.label).match(/.{1,20}/g).slice(0,3).forEach((line, i) => {
          const t = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          t.setAttribute('x', p.x); t.setAttribute('y', p.y - 8 + i * 15); t.setAttribute('text-anchor', 'middle');
          t.setAttribute('font-size', '12'); t.setAttribute('font-weight', '800'); t.setAttribute('fill', isSvc ? '#fff' : '#111827'); t.textContent = line; g.appendChild(t);
        });
        g.addEventListener('click', () => details(n.kind, n));
        infView.appendChild(g);
      }
      details('Grafo filtrado', {graphId: graph.graphId, edges: edges.length, devices: devices.length, services: services.length});
    }
    ['change','input'].forEach(ev => document.querySelectorAll('#inf-selector,.subnet-filter,#inf-red-anom,#inf-only-anom,#inf-min-bytes').forEach(el => el.addEventListener(ev, renderInf)));
    document.getElementById('inf-reset').addEventListener('click', () => { infScale=1; infTx=0; infTy=0; setTransform(); renderInf(); });
    infSvg.addEventListener('wheel', ev => { ev.preventDefault(); infScale = Math.max(.25, Math.min(4, infScale * (ev.deltaY < 0 ? 1.1 : .9))); setTransform(); });
    infSvg.addEventListener('pointerdown', ev => { infDrag = {x:ev.clientX, y:ev.clientY}; });
    infSvg.addEventListener('pointermove', ev => { if (!infDrag) return; infTx += ev.clientX - infDrag.x; infTy += ev.clientY - infDrag.y; infDrag = {x:ev.clientX, y:ev.clientY}; setTransform(); });
    infSvg.addEventListener('pointerup', () => { infDrag = null; });
    renderInf();
    """
    return f"""
    <div class="live-viewer">
      <div class="viewer-toolbar">
        <label>Grafo <select id="inf-selector">{options}</select></label>
        <fieldset><legend>Subredes</legend>{group_controls}</fieldset>
        <label><input type="checkbox" id="inf-red-anom" checked> anomalías en rojo</label>
        <label><input type="checkbox" id="inf-only-anom"> solo anomalías</label>
        <label>Min bytes <input id="inf-min-bytes" type="number" min="0" value="1"></label>
        <button type="button" id="inf-reset">Reset vista</button>
      </div>
      <svg id="inf-svg" viewBox="0 0 1060 700"><g id="inf-view"></g></svg>
      <aside class="viewer-side">
        <div id="inf-details" class="details"></div>
      </aside>
    </div>
    <script id="inf-graphs-data" type="application/json">{graph_payload}</script>
    <script id="inf-groups-data" type="application/json">{group_payload}</script>
    <script>{script}</script>
    """


def build_informe_html(data: dict) -> str:
    report = data.get("confirmedCommunicationsReport", {})
    global_summary = data.get("globalSummary", {})
    if not report.get("available"):
        body = "<p>No hay comunicaciones con bytes &gt; 0 disponibles para generar el informe ejecutivo.</p>"
    else:
        graph_sections = []
        for graph in report.get("graphs", []):
            graph_sections.append(
                '<section class="graph-card">'
                f'<h3>{html.escape(display(graph.get("title"), graph.get("graphId")))}</h3>'
                f'<p class="muted">{html.escape(display(graph.get("description"), ""))}</p>'
                f'<p class="muted">Relaciones candidatas: <strong>{html.escape(str(graph.get("candidateEdges", 0)))}</strong> · mostradas: <strong>{html.escape(str(graph.get("selectedEdges", 0)))}</strong> · nodos: <strong>{html.escape(str(graph.get("nodes", 0)))}</strong>.</p>'
                f'{graph.get("svg", "")}'
                '</section>'
            )

        group_columns = [
            ("title", "Grupo"),
            ("prefix", "IPs origen"),
            ("activeIps", "IPs activas"),
            ("flows", "Flows"),
            ("bytesHuman", "Bytes agregados"),
            ("anomalousIps", "IPs con anomalías"),
        ]
        source_columns = [
            ("ip", "IP"),
            ("role", "Rol contexto"),
            ("network", "Red contexto"),
            ("flows", "Flujos"),
            ("bytesHuman", "Bytes agregados"),
            ("uniqueServices", "Servicios"),
            ("pygV2AnomalyCount", "Rel. anómalas"),
            ("maxPygV2Score", "Max score"),
        ]
        edge_columns = [
            ("srcIp", "Device origen"),
            ("srcContextRole", "Rol contexto"),
            ("sourceGroupTitle", "Red origen"),
            ("serviceLabel", "Service"),
            ("serviceGroupTitle", "Red service"),
            ("flows", "Flows"),
            ("bytesHuman", "Bytes"),
            ("windows", "Ventanas"),
            ("pygV2AnomalyCount", "Rel. anómalas"),
            ("maxPygV2Score", "Max score"),
        ]
        anomaly_ip_columns = [
            ("ip", "IP"),
            ("role", "Rol contexto"),
            ("sourceGroupTitle", "Grupo"),
            ("anomalyRelations", "Rel. anómalas"),
            ("flows", "Flows"),
            ("bytesHuman", "Bytes"),
            ("uniqueServices", "Servicios"),
            ("maxScore", "Max score"),
        ]
        anomaly_service_columns = [
            ("serviceLabel", "Servicio/puerto"),
            ("serviceGroupTitle", "Grupo"),
            ("serviceScope", "Scope"),
            ("serviceKind", "Kind"),
            ("anomalyRelations", "Rel. anómalas"),
            ("uniqueSources", "IPs origen"),
            ("flows", "Flows"),
            ("bytesHuman", "Bytes"),
            ("maxScore", "Max score"),
        ]
        window_columns = [
            ("windowId", "Window"),
            ("start", "Inicio"),
            ("end", "Fin"),
            ("anomalyRelations", "Rel. anómalas"),
            ("anomalyBytesHuman", "Bytes anómalos"),
            ("uniqueSources", "IPs"),
            ("uniqueServices", "Servicios"),
            ("maxScore", "Max score"),
        ]

        body = f"""
  <section id="resumen">
    <h2>Resumen ejecutivo</h2>
    <div class="cards">
      <article><span>Modelo activo</span><strong>{html.escape(display(global_summary.get("activeModelType"), report.get("modelType", "pyg_gnn_v2")))}</strong></article>
      <article><span>Relaciones scoreadas</span><strong>{html.escape(str(global_summary.get("scoredRelationships", 0)))}</strong></article>
      <article><span>Relaciones anómalas</span><strong>{html.escape(str(global_summary.get("anomalyRelationships", 0)))}</strong></article>
      <article><span>Comunicaciones confirmadas</span><strong>{html.escape(str(report.get("confirmedEdgesCandidateCount", 0)))}</strong></article>
    </div>
    <p>Este informe muestra comunicaciones reales con <strong>bytes &gt; 0</strong> entre IPs origen y servicios confirmados/observados. La dirección del grafo es <code>Device origen -&gt; Service</code>. Se excluyen las relaciones sin intercambio de bytes para evitar representar escaneos sin tráfico útil.</p>
    <p>Las etiquetas de cada relación muestran los bytes agregados. En los mapas con anomalías, una relación roja significa que al menos una observación de esa comunicación fue marcada como anómala por <code>pyg_gnn_v2</code>. No implica causalidad fuerte.</p>
    <p>La GNN no asigna nombres semánticos a las anomalías. El modelo genera <code>reconstructionError</code>, <code>anomalyScore</code> e <code>isAnomaly</code>; roles y redes proceden solo de <code>entorno_empresa.yaml</code>.</p>
  </section>

  <section id="visor">
    <h2>Visor interactivo de comunicaciones reales</h2>
    <p class="muted">Permite ocultar/mostrar subredes, colorear anomalías, mostrar solo anomalías, ajustar bytes mínimos y hacer zoom/pan sobre un mapa bipartito Device -&gt; Service.</p>
    {build_informe_interactive_viewer(report)}
  </section>

  <section id="grupos">
    <h2>Grupos de IPs origen activas</h2>
    {html_table(report.get("subnetGroups", []), group_columns)}
  </section>

  <section id="detalle-ip">
    <h2>Detalle por IP origen</h2>
    {html_table(report.get("sourceIps", []), source_columns)}
  </section>

  <section id="grafos">
    <h2>Grafos de comunicaciones reales</h2>
    <p class="muted">Se muestran mapas resumidos para que sean legibles en defensa/demo. Las tablas posteriores conservan el detalle principal de relaciones y anomalías.</p>
    {''.join(graph_sections)}
  </section>

  <section id="relaciones">
    <h2>Relaciones con más bytes</h2>
    {html_table(report.get("confirmedEdgesTable", []), edge_columns)}
    <h2>Relaciones marcadas como anómalas por GNN v2</h2>
    {html_table(report.get("pygV2AnomalyEdgesTable", []), edge_columns)}
  </section>

  <section id="anomalias">
    <h2>IPs que más aparecen en flujos anómalos GNN v2</h2>
    {render_top_bar_svg(report.get("anomalousIps", []), "ip", "anomalyRelations", "Top IPs por relaciones anómalas PyG v2")}
    {html_table(report.get("anomalousIps", []), anomaly_ip_columns)}
  </section>

  <section id="timeline">
    <h2>Línea temporal de anomalías</h2>
    <p>Reconstrucción temporal aproximada desde el inicio del dataset. Los picos indican ventanas donde el modelo concentró más relaciones anómalas.</p>
    {render_timeline_svg(report.get("timeline", []))}
    <h3>Ventanas con más anomalías</h3>
    {html_table(report.get("topWindows", []), window_columns)}
  </section>

  <section id="servicios">
    <h2>Servicios y puertos más afectados</h2>
    {render_top_bar_svg(report.get("anomalousServices", []), "serviceLabel", "anomalyRelations", "Top servicios/puertos por anomalías PyG v2")}
    {html_table(report.get("anomalousServices", []), anomaly_service_columns)}
  </section>
"""

    style = """
    :root { color-scheme: light; --ink:#0f172a; --muted:#64748b; --line:#e2e8f0; --bg:#f8fafc; --panel:#ffffff; --accent:#2563eb; --danger:#dc2626; }
    body { margin: 0; font-family: system-ui, -apple-system, Segoe UI, sans-serif; color: var(--ink); background: var(--bg); }
    header { padding: 24px 32px; background: #111827; color: white; }
    header h1 { margin: 0 0 8px; font-size: 2rem; }
    header p { margin: 0; color: #cbd5e1; max-width: 1100px; }
    main { max-width: 1280px; margin: 0 auto; padding: 24px; }
    nav { display: flex; flex-wrap: wrap; gap: 10px; margin: 0 0 22px; }
    nav a { color: #1d4ed8; text-decoration: none; background: #dbeafe; border: 1px solid #bfdbfe; padding: 7px 10px; border-radius: 6px; font-weight: 700; }
    section { margin: 24px 0; }
    .cards { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
    article { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 14px; }
    article span { display: block; color: var(--muted); font-size: .86rem; }
    article strong { display: block; margin-top: 5px; font-size: 1.25rem; }
    table { width: 100%; border-collapse: collapse; background: var(--panel); border: 1px solid var(--line); border-radius: 8px; overflow: hidden; font-size: .88rem; }
    th, td { border-bottom: 1px solid var(--line); padding: 8px 9px; text-align: left; vertical-align: top; }
    th { background: #f1f5f9; color: #334155; font-weight: 800; }
    tr:last-child td { border-bottom: 0; }
    .muted { color: var(--muted); }
    code { background: #e2e8f0; padding: 1px 5px; border-radius: 4px; }
    .graph-card { background: var(--panel); border: 1px solid var(--line); border-radius: 10px; padding: 16px; overflow-x: auto; }
    .graph-card svg, .chart svg { max-width: 100%; height: auto; display: block; }
    .live-viewer { display: grid; grid-template-columns: minmax(0, 1fr) 330px; gap: 14px; background: #fff; border: 1px solid var(--line); border-radius: 10px; padding: 14px; }
    .viewer-toolbar { grid-column: 1 / -1; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
    .viewer-toolbar fieldset { border: 1px solid var(--line); border-radius: 8px; display: flex; flex-wrap: wrap; gap: 8px; padding: 6px 10px; }
    .viewer-toolbar legend { padding: 0 4px; color: var(--muted); font-weight: 700; }
    .viewer-toolbar input, .viewer-toolbar select, .viewer-toolbar button, .viewer-side input, .viewer-side button { font: inherit; padding: 6px 8px; border: 1px solid #cbd5e1; border-radius: 6px; background: #fff; }
    #inf-svg { width: 100%; min-height: 680px; border: 1px solid var(--line); border-radius: 8px; background: #ffffff; cursor: grab; touch-action: none; }
    #inf-svg:active { cursor: grabbing; }
    .viewer-side { border: 1px solid var(--line); border-radius: 8px; padding: 12px; overflow: auto; max-height: 760px; }
    .viewer-side pre, .details pre { white-space: pre-wrap; word-break: break-word; background: #0f172a; color: #e2e8f0; border-radius: 8px; padding: 10px; font-size: .76rem; }
    @media (max-width: 900px) { .cards { grid-template-columns: 1fr 1fr; } main { padding: 14px; } }
    @media (max-width: 900px) { .live-viewer { grid-template-columns: 1fr; } }
    @media (max-width: 560px) { .cards { grid-template-columns: 1fr; } }
    """
    nav = " ".join(
        f'<a href="#{anchor}">{title}</a>'
        for anchor, title in [
            ("resumen", "Resumen"),
            ("visor", "Visor"),
            ("grupos", "Grupos"),
            ("detalle-ip", "IPs"),
            ("grafos", "Grafos"),
            ("relaciones", "Relaciones"),
            ("anomalias", "IPs anómalas"),
            ("timeline", "Timeline"),
            ("servicios", "Servicios"),
        ]
    )
    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>Informe de comunicaciones reales</title>
  <style>{style}</style>
</head>
<body>
  <header>
    <h1>Informe de comunicaciones reales y anomalías GNN v2</h1>
    <p>Mapa ejecutivo de comunicaciones con bytes de información entre subredes conocidas y servicios observados. No usa labels/fases como features; solo como metadatos de explicación si existen.</p>
  </header>
  <main>
    <nav>{nav}</nav>
    {body}
  </main>
</body>
</html>
"""
