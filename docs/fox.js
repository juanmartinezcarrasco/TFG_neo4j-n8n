// Trabaja con la misma instantánea local que el visor NVL. No consulta la API.
const $ = id => document.getElementById(id)
const number = value => value.toLocaleString('es-ES', { useGrouping: 'always' })
const names = {
  'Cloud share': 'Recurso en la nube', 'Servidor intranet': 'Servidor de intranet',
  'Servidor ficheros': 'Servidor de ficheros', 'Firewall intranet': 'Cortafuegos interno',
  'Firewall DMZ': 'Cortafuegos de la DMZ', 'Mail DMZ': 'Correo de la DMZ'
}
const zoneName = zone => zone === 'INTRANET' ? 'Red interna' : zone
const sum = rows => rows.reduce((total, row) => total + row.anomalyRelations, 0)
function el(tag, text, className = '') {
  const node = document.createElement(tag)
  node.className = className
  node.textContent = text
  return node
}

function showWindows(windows) {
  const top = [...windows].sort((a, b) => b.anomalyCount - a.anomalyCount).slice(0, 5)
  const max = top[0].anomalyCount
  for (const w of top.sort((a, b) => a.fechaHora.localeCompare(b.fechaHora))) {
    const row = el('div', '', w.anomalyCount === max ? 'row peak' : 'row')
    const track = el('div', '', 'track')
    const bar = el('div', '', 'bar')
    bar.style.width = (100 * w.anomalyCount / max) + '%'
    track.append(bar)
    row.append(el('time', w.fechaHora.slice(11, 16)), track, el('strong', number(w.anomalyCount)))
    $('minutos').append(row)
  }
}

function showDestinations(destinations) {
  const selected = $('zona').value
  const rows = destinations.filter(row => !selected || row.dstZone === selected)
  $('destinos').replaceChildren()
  for (const row of rows) {
    const details = el('details', '', row.dstZone === 'INTRANET' ? 'internal' : '')
    const title = el('summary', '')
    const count = number(row.anomalyRelations) + (row.anomalyRelations === 1 ? ' anomalía' : ' anomalías')
    const name = row.dstName.split(' | ')[0]
    title.append(el('strong', names[name] || name), el('small', zoneName(row.dstZone)), el('span', count))
    const score = row.maxScore.toLocaleString('es-ES', {minimumFractionDigits: 2, maximumFractionDigits: 2})
    const info = [row.dstIp, 'Puntuación máxima ' + score, number(row.totalFlows) + ' flujos', row.bytesHuman]
    details.append(title, el('p', info.join(' · ')))
    $('destinos').append(details)
  }
  $('total').textContent = rows.length + ' destinos visibles con ' + number(sum(rows)) + ' comunicaciones anómalas en la muestra.'
}

function start({ index, graphs }) {
  if (index.reportType !== 'neo4j_to_pyg_fold3_static_nvl' || index.scenario !== 'fox') {
    throw new Error('La exportación local ya no corresponde al caso publicado.')
  }
  const windows = graphs['top_anomalous_windows.json'].tables.topAnomalousWindows.rows
  const destinations = graphs['communications_full.json'].tables.communications.rows
    .filter(row => row.srcIp === '172.17.130.196')
    .sort((a, b) => b.maxScore - a.maxScore)
  const servers = destinations.filter(row => ['10.35.35.206', '10.35.33.111'].includes(row.dstIp))
  if (!windows.length || servers.length !== 2) throw new Error('Muestra incompleta.')
  $('hallazgo').textContent = 'El servidor de intranet y el de ficheros acumularon ' + number(sum(servers)) +
    ' comunicaciones anómalas desde la VPN. Filtra por red interna para ver qué otros equipos recibieron tráfico.'
  showWindows(windows)
  showDestinations(destinations)
  $('zona').addEventListener('change', () => showDestinations(destinations))
  $('fuente').textContent = 'Muestra estática de AIT NetFlow. ' + number(index.scoredRelationWindows) +
    ' comunicaciones evaluadas entre el 17 y el 19 de enero de 2022. Los destinos visibles son una selección de la vista de comunicaciones.'
  $('aviso').hidden = true
  $('caso').hidden = false
}

try {
  start(window.NVL_GRAPHS)
} catch {
  $('aviso').textContent = 'Faltan los datos originales de FOX. Abre docs/fox.html desde una copia completa del repositorio que conserve tfg-gnn/reports_nvl/public/graphs-data.js.'
}
