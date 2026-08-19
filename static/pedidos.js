const SIGUIENTE_ESTADO = { nuevo: 'en_preparacion', en_preparacion: 'listo', listo: 'entregado' };
const ETIQUETA_AVANZAR = { nuevo: 'Empezar a preparar', en_preparacion: 'Marcar listo', listo: 'Marcar entregado' };
let pedidoParaAccion = null;
let mapaColoresSalsa = {};

document.addEventListener('DOMContentLoaded', async () => {
  const salsas = await (await fetch('/api/salsas')).json();
  salsas.forEach(s => { mapaColoresSalsa[s.nombre] = s.color; });
  cargarPedidos();
});

function fmt(n) { return n.toLocaleString('es-CO'); }

async function cargarPedidos() {
  const canal = document.getElementById('filtro-canal').value;
  const estadoSel = document.getElementById('filtro-estado').value;
  const params = new URLSearchParams();
  if (canal) params.set('canal', canal);
  if (estadoSel && estadoSel !== 'activos') params.set('estado', estadoSel);

  let pedidos = await (await fetch(`/api/pedidos?${params}`)).json();
  if (estadoSel === 'activos') {
    pedidos = pedidos.filter(p => ['nuevo', 'en_preparacion', 'listo'].includes(p.estado));
  }

  const cont = document.getElementById('lista-pedidos');
  if (!pedidos.length) {
    cont.innerHTML = '<p style="color:var(--text-faint);">No hay pedidos con este filtro todavía.</p>';
    return;
  }
  cont.innerHTML = pedidos.map(renderPedido).join('');
}

function renderPedido(p) {
  const datos = [p.mesa_nombre ? `Mesa ${p.mesa_nombre}` : null, p.cliente_nombre, p.cliente_telefono, p.direccion]
    .filter(Boolean).join(' · ');
  const items = p.items.map(it => {
    const chips = (it.salsas || []).map(s => `<span class="chip-salsa" style="background:${mapaColoresSalsa[s.salsa] || '#332424'}">${s.salsa}${s.piezas ? ' ×' + s.piezas : ''}</span>`).join('');
    return `<div style="font-size:13px;margin:2px 0;">${it.cantidad}× ${it.producto_nombre} ${chips}</div>`;
  }).join('');
  const sinCobrar = !p.pagado ? `<span style="color:var(--amber);font-size:12px;">• sin cobrar</span>` : '';
  const motivo = p.estado === 'devuelto' && p.motivo_devolucion
    ? `<div style="color:var(--red);font-size:12px;margin-top:4px;">Motivo: ${p.motivo_devolucion}</div>` : '';

  const btnAvanzar = SIGUIENTE_ESTADO[p.estado]
    ? `<button class="btn btn-sm" style="background:var(--green);color:#06210f;" onclick="avanzar(${p.id})">${ETIQUETA_AVANZAR[p.estado]}</button>` : '';
  const btnCancelar = !['entregado', 'cancelado', 'devuelto'].includes(p.estado)
    ? `<button class="btn btn-sm btn-ghost" onclick="pedirCancelar(${p.id})">Cancelar</button>` : '';
  const btnDevolver = !['cancelado', 'devuelto'].includes(p.estado) && p.pagado
    ? `<button class="btn btn-sm btn-ghost" onclick="pedirDevolucion(${p.id})">Devolver</button>` : '';

  return `
    <div class="tarjeta" style="margin-bottom:10px;">
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
        <span style="font-weight:700;">Pedido #${p.id}</span>
        <span class="badge-pill canal-${p.canal}">${p.canal}</span>
        <span class="badge-pill estado-${p.estado}">${p.estado.replace('_', ' ')}</span>
        ${sinCobrar}
        <span style="margin-left:auto;font-size:11px;color:var(--text-faint);">${p.fecha_hora.replace('T', '  ·  ')}</span>
      </div>
      ${datos ? `<div style="font-size:13px;color:var(--text-dim);margin-top:4px;">${datos}</div>` : ''}
      ${motivo}
      <div style="margin-top:8px;">${items}</div>
      <div style="display:flex;align-items:center;gap:6px;margin-top:10px;">
        <span style="font-family:Consolas,monospace;font-weight:700;">$${fmt(p.total)}</span>
        <div style="margin-left:auto;display:flex;gap:6px;">
          ${btnAvanzar}
          <button class="btn btn-sm btn-ghost" onclick="reimprimir(${p.id})">Reimprimir</button>
          ${btnCancelar}
          ${btnDevolver}
        </div>
      </div>
    </div>`;
}

async function avanzar(id) {
  await fetch(`/api/pedidos/${id}/avanzar`, { method: 'POST' });
  cargarPedidos();
}
async function reimprimir(id) {
  await fetch(`/api/pedidos/${id}/reimprimir`, { method: 'POST' });
}
function pedirCancelar(id) {
  pedidoParaAccion = id;
  document.getElementById('modal-cancelar').classList.remove('oculto');
}
async function confirmarCancelacion() {
  await fetch(`/api/pedidos/${pedidoParaAccion}/cancelar`, { method: 'POST' });
  cerrarModal('modal-cancelar');
  cargarPedidos();
}
function pedirDevolucion(id) {
  pedidoParaAccion = id;
  document.getElementById('motivo-devolucion').value = '';
  document.getElementById('modal-devolver').classList.remove('oculto');
}
async function confirmarDevolucion() {
  const motivo = document.getElementById('motivo-devolucion').value.trim();
  if (!motivo) return;
  await fetch(`/api/pedidos/${pedidoParaAccion}/devolver`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ motivo }),
  });
  cerrarModal('modal-devolver');
  cargarPedidos();
}
function cerrarModal(id) {
  document.getElementById(id).classList.add('oculto');
  pedidoParaAccion = null;
}
