let mapaColoresSalsa = {};

document.addEventListener('DOMContentLoaded', async () => {
  const salsas = await (await fetch('/api/salsas')).json();
  salsas.forEach(s => { mapaColoresSalsa[s.nombre] = s.color; });
  cargarMesas();
});

function fmt(n) { return n.toLocaleString('es-CO'); }

async function cargarMesas() {
  const mesas = await (await fetch('/api/mesas')).json();
  const zonas = {};
  mesas.forEach(m => { (zonas[m.zona] = zonas[m.zona] || []).push(m); });

  const cont = document.getElementById('zonas');
  if (!mesas.length) {
    cont.innerHTML = '<p style="color:var(--text-faint);">No hay mesas creadas todavía.</p>';
    return;
  }
  cont.innerHTML = Object.entries(zonas).map(([zona, lista]) => `
    <div style="font-weight:700;color:var(--text);margin:16px 0 8px;">${zona}</div>
    <div class="grid grid-4">${lista.map(renderMesa).join('')}</div>
  `).join('');
}

function renderMesa(m) {
  const puedeEliminar = ES_ADMIN && m.estado === 'libre';
  return `
    <div class="tarjeta" style="cursor:pointer;" onclick="clickMesa(${m.id}, '${m.estado}')">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <span style="font-weight:700;">${m.nombre}</span>
        ${puedeEliminar ? `<span onclick="event.stopPropagation(); eliminarMesa(${m.id})" style="color:var(--text-faint);">🗑</span>` : ''}
      </div>
      <span class="badge-pill mesa-${m.estado}" style="margin-top:6px;display:inline-block;">${m.estado.replace('_', ' ')}</span>
    </div>`;
}

function clickMesa(id, estado) {
  if (estado === 'libre') {
    window.location.href = `/pos?mesa_id=${id}`;
  } else {
    abrirGestionMesa(id);
  }
}

async function agregarMesa() {
  const nombre = document.getElementById('nueva-mesa-nombre').value.trim();
  const zona = document.getElementById('nueva-mesa-zona').value.trim() || 'Salón';
  if (!nombre) return;
  const resp = await fetch('/api/mesas', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ nombre, zona }),
  });
  if (resp.ok) {
    document.getElementById('nueva-mesa-nombre').value = '';
    document.getElementById('nueva-mesa-zona').value = '';
    cargarMesas();
  }
}

async function eliminarMesa(id) {
  const resp = await fetch(`/api/mesas/${id}`, { method: 'DELETE' });
  if (resp.ok) cargarMesas();
}

// ---------------- Gestionar mesa ocupada / por cobrar ----------------
async function abrirGestionMesa(mesaId) {
  const mesas = await (await fetch('/api/mesas')).json();
  const mesa = mesas.find(m => m.id === mesaId);
  if (!mesa || !mesa.pedido_id) return;
  const pedido = await (await fetch(`/api/pedidos/${mesa.pedido_id}`)).json();
  const libres = mesas.filter(m => m.estado === 'libre');

  const items = pedido.items.map(it => {
    const chips = (it.salsas || []).map(s => `<span class="chip-salsa" style="background:${mapaColoresSalsa[s.salsa] || '#332424'}">${s.salsa}${s.piezas ? ' ×' + s.piezas : ''}</span>`).join('');
    return `<div style="font-size:13px;margin:2px 0;">${it.cantidad}× ${it.producto_nombre} ${chips}</div>`;
  }).join('');

  const opcionesMesas = libres.map(m => `<option value="${m.id}">${m.nombre}</option>`).join('');
  const opcionesPago = ['Efectivo', 'Nequi', 'Daviplata', 'Bancolombia (transferencia)', 'Datáfono (tarjeta)']
    .map(m => `<option value="${m}">${m}</option>`).join('');

  document.getElementById('modal-mesa-contenido').innerHTML = `
    <h2>${mesa.nombre}</h2>
    <p style="font-size:12px;color:var(--text-dim);">Pedido #${pedido.id}</p>
    <div style="margin:10px 0;">${items}</div>
    <div style="font-family:Consolas,monospace;font-weight:700;font-size:16px;margin-bottom:12px;">Subtotal: $${fmt(pedido.subtotal)}</div>
    <hr style="border-color:var(--border);">

    <div style="font-weight:700;font-size:13px;margin:12px 0 4px;">Cambiar a otra mesa</div>
    ${libres.length ? `
      <div style="display:flex;gap:6px;">
        <select id="mesa-destino">${opcionesMesas}</select>
        <button class="btn" onclick="cambiarMesa(${pedido.id})">Mover</button>
      </div>` : `<p style="font-size:12px;color:var(--text-faint);">No hay otra mesa libre ahora mismo</p>`}

    ${mesa.estado === 'ocupada' ? `
      <button class="btn" style="width:100%;background:var(--amber);color:#2A1D00;margin-top:14px;" onclick="pedirCuenta(${mesa.id})">🧾 Pedir la cuenta</button>
    ` : ''}

    <div style="font-weight:700;font-size:13px;margin:14px 0 4px;">Cobrar</div>
    <select id="cobro-metodo">${opcionesPago}</select>
    <div style="display:flex;gap:6px;margin-top:6px;">
      <input id="cobro-propina" placeholder="Propina $">
      <input id="cobro-descuento" placeholder="Descuento $">
    </div>
    <div style="display:flex;gap:6px;margin:6px 0;">
      <span style="font-size:11px;color:var(--text-faint);align-self:center;">Rápida:</span>
      <button class="btn btn-sm" onclick="propinaSugeridaMesa(${pedido.subtotal}, 10)">10%</button>
      <button class="btn btn-sm" onclick="propinaSugeridaMesa(${pedido.subtotal}, 15)">15%</button>
      <button class="btn btn-sm" onclick="propinaSugeridaMesa(${pedido.subtotal}, 20)">20%</button>
    </div>
    <button class="btn btn-primario" style="width:100%;margin-top:8px;" onclick="cobrarMesa(${mesa.id})">💳 Cobrar y liberar mesa</button>
    <button class="btn btn-ghost" style="width:100%;margin-top:6px;" onclick="cerrarModalMesa()">Cerrar</button>
  `;
  document.getElementById('modal-mesa').classList.remove('oculto');
}

function propinaSugeridaMesa(subtotal, pct) {
  document.getElementById('cobro-propina').value = Math.round(subtotal * pct / 100);
}

function cerrarModalMesa() {
  document.getElementById('modal-mesa').classList.add('oculto');
}

async function cambiarMesa(pedidoId) {
  const destino = document.getElementById('mesa-destino').value;
  await fetch(`/api/mesas/${destino}/cambiar`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pedido_id: pedidoId }),
  });
  cerrarModalMesa();
  cargarMesas();
}

async function pedirCuenta(mesaId) {
  await fetch(`/api/mesas/${mesaId}/pedir-cuenta`, { method: 'POST' });
  cerrarModalMesa();
  cargarMesas();
}

async function cobrarMesa(mesaId) {
  const payload = {
    metodo_pago: document.getElementById('cobro-metodo').value,
    propina: parseInt(document.getElementById('cobro-propina').value || '0', 10),
    descuento: parseInt(document.getElementById('cobro-descuento').value || '0', 10),
  };
  await fetch(`/api/mesas/${mesaId}/cobrar`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
  });
  cerrarModalMesa();
  cargarMesas();
}
