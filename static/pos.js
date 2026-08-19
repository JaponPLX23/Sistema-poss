let categorias = [];
let categoriaActiva = null;
let carrito = [];
let mesaSeleccionada = MESA_PENDIENTE;
let salsasCatalogo = [];

let modalProducto = null;
let modalLimite = 0;
let modalCantidades = {};
let modalPresentacion = 'bañadas';

document.addEventListener('DOMContentLoaded', () => {
  actualizarBannerMesa();
  cargarSalsasCatalogo().then(() => cargarCategorias());
  document.getElementById('buscador').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') buscar();
  });
});

// ---------------- Mesa ----------------
function actualizarBannerMesa() {
  const banner = document.getElementById('banner-mesa');
  const btnCobrar = document.getElementById('btn-cobrar');
  const bloquePago = document.getElementById('bloque-pago');
  if (mesaSeleccionada) {
    banner.classList.remove('oculto');
    document.getElementById('banner-mesa-texto').textContent = `🍽 Mesa: ${mesaSeleccionada.nombre}`;
    bloquePago.classList.add('oculto');
    btnCobrar.textContent = 'Enviar a cocina (se cobra después)';
  } else {
    banner.classList.add('oculto');
    bloquePago.classList.remove('oculto');
    btnCobrar.textContent = 'Cobrar y enviar a cocina';
  }
}
function quitarMesa() {
  mesaSeleccionada = null;
  actualizarBannerMesa();
}

// ---------------- Categorías / productos ----------------
async function cargarCategorias() {
  categorias = await (await fetch('/api/categorias')).json();
  const cont = document.getElementById('categorias');
  cont.innerHTML = categorias.map(c =>
    `<button class="btn btn-sm ${c.id === categoriaActiva ? 'btn-primario' : ''}" onclick="elegirCategoria(${c.id})">${c.nombre}</button>`
  ).join('');
  if (categorias.length && categoriaActiva === null) {
    categoriaActiva = categorias[0].id;
  }
  if (categoriaActiva !== null) cargarProductos(categoriaActiva);
}

function elegirCategoria(id) {
  categoriaActiva = id;
  document.querySelectorAll('#categorias button').forEach((b, i) => {
    b.classList.toggle('btn-primario', categorias[i].id === id);
  });
  cargarProductos(id);
}

async function cargarProductos(categoriaId) {
  const productos = await (await fetch(`/api/productos?categoria_id=${categoriaId}`)).json();
  document.getElementById('productos').innerHTML = productos.map(renderProducto).join('');
}

function renderProducto(p) {
  const desc = p.descripcion ? `<div style="font-size:11px;color:var(--text-dim);">${p.descripcion}</div>` : '';
  return `
    <div class="tarjeta" style="cursor:pointer;" onclick='agregarAlCarrito(${JSON.stringify(p)})'>
      <div style="font-weight:700;">${p.nombre}</div>
      ${desc}
      <div style="font-family:Consolas,monospace;color:var(--text);margin-top:8px;font-size:15px;">$${fmt(p.precio)}</div>
    </div>`;
}

function fmt(n) { return n.toLocaleString('es-CO'); }

// ---------------- Carrito ----------------
function agregarAlCarrito(producto) {
  if (producto.piezas_alitas > 0) {
    abrirModalSalsas(producto);
  } else {
    confirmarAgregar(producto, [], null);
  }
}

function confirmarAgregar(producto, salsas, presentacion) {
  const existente = carrito.find(it =>
    it.producto.id === producto.id &&
    JSON.stringify(it.salsas) === JSON.stringify(salsas) &&
    it.presentacion === presentacion
  );
  if (existente) {
    existente.cantidad += 1;
  } else {
    carrito.push({ producto, cantidad: 1, salsas, presentacion });
  }
  renderCarrito();
}

function quitarItem(idx) {
  carrito.splice(idx, 1);
  renderCarrito();
}

function renderCarrito() {
  const cont = document.getElementById('carrito');
  if (!carrito.length) {
    cont.innerHTML = '<p style="color:var(--text-faint);font-size:13px;">Toca un producto del menú para agregarlo</p>';
    document.getElementById('total').textContent = '0';
    return;
  }
  let total = 0;
  cont.innerHTML = carrito.map((it, idx) => {
    const subtotal = it.producto.precio * it.cantidad;
    total += subtotal;
    const chips = (it.salsas || []).map(s =>
      `<span class="chip-salsa" style="background:${colorSalsa(s.salsa)}">${s.salsa} ×${s.piezas}</span>`
    ).join('');
    const presentacion = it.presentacion ? `<span style="font-size:10px;color:var(--text-faint);"> ${it.presentacion}</span>` : '';
    return `
      <div style="background:var(--surface-2);border-radius:8px;padding:8px 10px;margin-bottom:6px;">
        <div style="display:flex;justify-content:space-between;">
          <span style="font-weight:600;font-size:13px;">${it.cantidad}× ${it.producto.nombre}</span>
          <span style="cursor:pointer;color:var(--text-dim);" onclick="quitarItem(${idx})">✕</span>
        </div>
        ${chips ? `<div style="margin-top:4px;">${chips}${presentacion}</div>` : ''}
        <div style="font-family:Consolas,monospace;font-size:13px;color:var(--text);margin-top:4px;">$${fmt(subtotal)}</div>
      </div>`;
  }).join('');
  document.getElementById('total').textContent = fmt(total);
}

function propinaSugerida(pct) {
  const subtotal = carrito.reduce((s, it) => s + it.producto.precio * it.cantidad, 0);
  document.getElementById('propina').value = Math.round(subtotal * pct / 100);
}

// ---------------- Modal de salsas ----------------
async function cargarSalsasCatalogo() {
  salsasCatalogo = await (await fetch('/api/salsas')).json();
}
function colorSalsa(nombre) {
  const s = salsasCatalogo.find(x => x.nombre === nombre);
  return s ? s.color : '#332424';
}

function abrirModalSalsas(producto) {
  modalProducto = producto;
  modalLimite = Math.max(1, Math.ceil(producto.piezas_alitas / 5));
  modalCantidades = {};
  modalPresentacion = 'bañadas';

  document.getElementById('modal-titulo').textContent = producto.nombre;
  document.getElementById('modal-sub').textContent =
    `Elige hasta ${modalLimite} salsa(s) para mezclar entre las ${producto.piezas_alitas} piezas`;
  document.getElementById('modal-lista-salsas').innerHTML = salsasCatalogo.map(s => `
    <label style="display:flex;align-items:center;gap:8px;padding:4px 0;cursor:pointer;">
      <input type="checkbox" value="${s.nombre}" onchange="alMarcarSalsa()">
      <span class="chip-salsa" style="background:${s.color}">${s.nombre}</span>
    </label>`).join('');
  document.getElementById('modal-aviso').textContent = '';
  reconstruirReparto([]);
  refrescarBotonesPresentacion();
  document.getElementById('modal-salsas').classList.remove('oculto');
}

function cerrarModalSalsas() {
  document.getElementById('modal-salsas').classList.add('oculto');
  modalProducto = null;
}

function elegidasActuales() {
  return Array.from(document.querySelectorAll('#modal-lista-salsas input:checked')).map(i => i.value);
}

function alMarcarSalsa() {
  let elegidas = elegidasActuales();
  const avisoEl = document.getElementById('modal-aviso');
  if (elegidas.length > modalLimite) {
    const checks = document.querySelectorAll('#modal-lista-salsas input:checked');
    checks[checks.length - 1].checked = false;
    avisoEl.textContent = `Máximo ${modalLimite} salsa(s) para este combo`;
    elegidas = elegidasActuales();
  } else {
    avisoEl.textContent = '';
  }
  reconstruirReparto(elegidas);
}

function reconstruirReparto(elegidas) {
  modalCantidades = {};
  if (!elegidas.length) {
    document.getElementById('modal-reparto').innerHTML =
      '<p style="color:var(--text-faint);font-size:12px;">Marca al menos una salsa arriba</p>';
    return;
  }
  const total = modalProducto.piezas_alitas;
  const base = Math.floor(total / elegidas.length);
  const resto = total % elegidas.length;
  elegidas.forEach((nombre, i) => {
    modalCantidades[nombre] = base + (i < resto ? 1 : 0);
  });
  renderReparto();
}

function renderReparto() {
  const cont = document.getElementById('modal-reparto');
  const nombres = Object.keys(modalCantidades);
  cont.innerHTML = nombres.map(nombre => `
    <div style="display:flex;align-items:center;gap:8px;padding:3px 0;">
      <span class="chip-salsa" style="background:${colorSalsa(nombre)}">${nombre}</span>
      <div style="margin-left:auto;display:flex;align-items:center;gap:8px;">
        <button class="btn btn-sm" onclick="cambiarCantidad('${nombre}', -1)">−</button>
        <span style="font-family:Consolas,monospace;width:20px;text-align:center;display:inline-block;">${modalCantidades[nombre]}</span>
        <button class="btn btn-sm" onclick="cambiarCantidad('${nombre}', 1)">+</button>
      </div>
    </div>`).join('') + totalRepartoHTML();
}

function totalRepartoHTML() {
  const asignado = Object.values(modalCantidades).reduce((a, b) => a + b, 0);
  const total = modalProducto.piezas_alitas;
  const color = asignado === total ? 'var(--text-dim)' : 'var(--amber)';
  return `<p style="font-size:12px;color:${color};margin-top:6px;">Repartidas: ${asignado} / ${total}</p>`;
}

function cambiarCantidad(nombre, delta) {
  modalCantidades[nombre] = Math.max(0, (modalCantidades[nombre] || 0) + delta);
  renderReparto();
}

function elegirPresentacion(valor) {
  modalPresentacion = valor;
  refrescarBotonesPresentacion();
}
function refrescarBotonesPresentacion() {
  document.getElementById('btn-banadas').classList.toggle('btn-primario', modalPresentacion === 'bañadas');
  document.getElementById('btn-aparte').classList.toggle('btn-primario', modalPresentacion === 'aparte');
}

function confirmarSalsas() {
  const nombres = Object.keys(modalCantidades);
  if (!nombres.length) {
    const producto = modalProducto, presentacion = modalPresentacion;
    cerrarModalSalsas();
    confirmarAgregar(producto, [], presentacion);
    return;
  }
  const asignado = Object.values(modalCantidades).reduce((a, b) => a + b, 0);
  if (asignado !== modalProducto.piezas_alitas) {
    document.getElementById('modal-aviso').textContent =
      `Reparte exactamente ${modalProducto.piezas_alitas} piezas (llevas ${asignado})`;
    return;
  }
  const salsas = nombres.filter(n => modalCantidades[n] > 0).map(n => ({ salsa: n, piezas: modalCantidades[n] }));
  const producto = modalProducto;
  const presentacion = modalPresentacion;
  cerrarModalSalsas();
  confirmarAgregar(producto, salsas, presentacion);
}

// ---------------- Búsqueda por nombre o código ----------------
async function buscar() {
  const campo = document.getElementById('buscador');
  const texto = campo.value.trim();
  campo.value = '';
  const cajaResultados = document.getElementById('resultados-busqueda');
  cajaResultados.classList.add('oculto');
  if (!texto) return;

  const resultados = await (await fetch(`/api/buscar?q=${encodeURIComponent(texto)}`)).json();
  if (resultados.length === 1) {
    agregarAlCarrito(resultados[0]);
  } else if (resultados.length > 1) {
    cajaResultados.innerHTML = resultados.map(p =>
      `<div style="padding:8px;cursor:pointer;border-bottom:1px solid var(--border);" onclick='elegirResultado(${JSON.stringify(p)})'>${p.nombre} — $${fmt(p.precio)}</div>`
    ).join('');
    cajaResultados.classList.remove('oculto');
  }
}
function elegirResultado(p) {
  document.getElementById('resultados-busqueda').classList.add('oculto');
  agregarAlCarrito(p);
}

// ---------------- Cobrar ----------------
async function cobrar() {
  if (!carrito.length) return;
  const items = carrito.map(it => ({
    producto_id: it.producto.id, cantidad: it.cantidad, salsas: it.salsas, presentacion: it.presentacion,
  }));
  const payload = {
    items,
    cliente_nombre: document.getElementById('cliente').value || null,
    notas: document.getElementById('notas').value || null,
  };
  if (mesaSeleccionada) {
    payload.mesa_id = mesaSeleccionada.id;
  } else {
    payload.metodo_pago = document.getElementById('metodo_pago').value;
    payload.propina = parseInt(document.getElementById('propina').value || '0', 10);
    payload.descuento = parseInt(document.getElementById('descuento').value || '0', 10);
  }

  const resp = await fetch('/api/pedidos', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
  });
  const pedido = await resp.json();
  if (!resp.ok) {
    document.getElementById('confirmacion').style.color = 'var(--red)';
    document.getElementById('confirmacion').textContent = pedido.error || 'No se pudo crear el pedido';
    return;
  }

  const mensaje = mesaSeleccionada
    ? `✓ Pedido #${pedido.id} enviado a cocina — Mesa ${mesaSeleccionada.nombre} (pendiente por cobrar)`
    : `✓ Pedido #${pedido.id} cobrado e impreso ($${fmt(pedido.total)})`;
  document.getElementById('confirmacion').style.color = 'var(--green)';
  document.getElementById('confirmacion').textContent = mensaje;

  carrito = [];
  mesaSeleccionada = null;
  document.getElementById('cliente').value = '';
  document.getElementById('notas').value = '';
  document.getElementById('propina').value = '';
  document.getElementById('descuento').value = '';
  renderCarrito();
  actualizarBannerMesa();
  setTimeout(() => { document.getElementById('confirmacion').textContent = ''; }, 4000);
}
