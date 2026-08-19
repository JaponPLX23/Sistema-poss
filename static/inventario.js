let categoriasMapa = {};

document.addEventListener('DOMContentLoaded', async () => {
  const cats = await (await fetch('/api/categorias')).json();
  cats.forEach(c => { categoriasMapa[c.id] = c.nombre; });
  cargarProductos();
});

function fmt(n) { return n.toLocaleString('es-CO'); }

async function cargarProductos() {
  const productos = await (await fetch('/api/inventario/productos')).json();
  const porCategoria = {};
  productos.forEach(p => { (porCategoria[p.categoria_id] = porCategoria[p.categoria_id] || []).push(p); });

  const cont = document.getElementById('lista-productos');
  cont.innerHTML = Object.entries(porCategoria).map(([catId, lista]) => `
    <div style="font-weight:700;color:var(--secundario, var(--text));margin:16px 0 8px;">${categoriasMapa[catId] || 'Otros'}</div>
    ${lista.map(renderProducto).join('')}
  `).join('');
}

function renderProducto(p) {
  const stock = p.existencias === null
    ? `<button class="btn btn-sm btn-ghost" onclick="iniciarStock(${p.id})">Rastrear stock</button>`
    : `
      <button class="btn btn-sm" onclick="ajustarStock(${p.id}, -1)">−</button>
      <span style="font-family:Consolas,monospace;font-weight:700;width:34px;text-align:center;display:inline-block;color:${p.existencias <= 5 ? 'var(--red)' : 'var(--text)'};">${p.existencias <= 5 ? '⚠ ' : ''}${p.existencias}</span>
      <button class="btn btn-sm" onclick="ajustarStock(${p.id}, 1)">+</button>`;

  return `
    <div class="tarjeta" style="display:flex;align-items:center;gap:10px;margin-bottom:6px;opacity:${p.activo ? 1 : 0.5};flex-wrap:wrap;">
      <span style="font-weight:600;flex:1;min-width:160px;">${p.nombre}</span>
      <input value="${p.precio}" style="width:100px;" id="precio-${p.id}">
      <button class="btn btn-sm" onclick="guardarPrecio(${p.id})">Guardar</button>
      <div>${stock}</div>
      <label style="display:flex;align-items:center;gap:4px;font-size:12px;color:var(--text-dim);">
        <input type="checkbox" ${p.activo ? 'checked' : ''} onchange="alternarActivo(${p.id}, this.checked)"> Disponible
      </label>
    </div>`;
}

async function guardarPrecio(id) {
  const valor = parseInt(document.getElementById(`precio-${id}`).value || '0', 10);
  await fetch(`/api/inventario/productos/${id}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ precio: valor }),
  });
  cargarProductos();
}

async function alternarActivo(id, activo) {
  await fetch(`/api/inventario/productos/${id}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ activo: activo ? 1 : 0 }),
  });
  cargarProductos();
}

async function iniciarStock(id) {
  await fetch(`/api/inventario/productos/${id}/stock`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ delta: 0 }),
  });
  cargarProductos();
}

async function ajustarStock(id, delta) {
  await fetch(`/api/inventario/productos/${id}/stock`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ delta }),
  });
  cargarProductos();
}

async function agregarProducto() {
  const aviso = document.getElementById('producto-aviso');
  aviso.textContent = '';
  const payload = {
    categoria_id: parseInt(document.getElementById('nuevo-categoria').value, 10),
    nombre: document.getElementById('nuevo-nombre').value.trim(),
    precio: parseInt(document.getElementById('nuevo-precio').value || '0', 10),
    piezas_alitas: parseInt(document.getElementById('nuevo-piezas').value || '0', 10),
    codigo_barras: document.getElementById('nuevo-codigo').value.trim() || null,
  };
  if (!payload.nombre || !payload.precio) {
    aviso.textContent = 'Falta el nombre o el precio';
    return;
  }
  const resp = await fetch('/api/inventario/productos', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
  });
  const datos = await resp.json();
  if (!resp.ok) {
    aviso.textContent = datos.error || 'No se pudo agregar';
    return;
  }
  ['nuevo-nombre', 'nuevo-precio', 'nuevo-piezas', 'nuevo-codigo'].forEach(id => { document.getElementById(id).value = ''; });
  cargarProductos();
}

async function enviarWhatsApp() {
  const resultado = document.getElementById('whatsapp-resultado');
  resultado.textContent = 'Enviando…';
  resultado.style.color = 'var(--text-dim)';
  const resp = await fetch('/api/inventario/enviar-whatsapp', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({}),
  });
  const datos = await resp.json();
  resultado.style.color = datos.exito ? 'var(--green)' : 'var(--amber)';
  resultado.textContent = datos.exito ? '✓ Inventario enviado por WhatsApp' : `⚠ ${datos.detalle}`;
}
