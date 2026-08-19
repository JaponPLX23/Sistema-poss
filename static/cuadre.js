document.addEventListener('DOMContentLoaded', () => { cargarPagos(); cargarHistorial(); });

function fmt(n) { return n.toLocaleString('es-CO'); }

async function cargarPagos() {
  const pagos = await (await fetch('/api/cuadre/pagos')).json();
  const cont = document.getElementById('pagos-hoy');
  if (!pagos.length) {
    cont.innerHTML = '<p style="color:var(--text-faint);font-size:13px;">Todavía no hay ventas cobradas hoy.</p>';
    return;
  }
  const total = pagos.reduce((s, p) => s + p.total, 0);
  cont.innerHTML = pagos.map(p => `
    <div style="display:flex;justify-content:space-between;padding:5px 0;font-size:13px;">
      <span>${p.metodo_pago} (${p.pedidos})</span>
      <span style="font-family:Consolas,monospace;font-weight:700;">$${fmt(p.total)}</span>
    </div>`).join('') + `
    <hr style="border-color:var(--border);margin:8px 0;">
    <div style="display:flex;justify-content:space-between;font-weight:700;">
      <span>Total del día</span><span style="font-family:Consolas,monospace;">$${fmt(total)}</span>
    </div>`;
}

async function cargarHistorial() {
  const cierres = await (await fetch('/api/cuadre/cierres')).json();
  const cont = document.getElementById('historial-cierres');
  if (!cierres.length) {
    cont.innerHTML = '<p style="color:var(--text-faint);font-size:13px;">Todavía no se ha registrado ningún cierre.</p>';
    return;
  }
  cont.innerHTML = cierres.map(c => {
    const color = c.diferencia === 0 ? 'var(--green)' : 'var(--red)';
    const signo = c.diferencia > 0 ? '+' : '';
    return `<div style="background:var(--surface-2);border-radius:8px;padding:8px 12px;margin-bottom:6px;font-size:13px;color:${color};">
      ${c.fecha} — esperado $${fmt(c.efectivo_esperado)} · contado $${fmt(c.efectivo_contado)} · dif. ${signo}${fmt(c.diferencia)}
    </div>`;
  }).join('');
}

async function registrarCierre() {
  const payload = {
    fondo_inicial: parseInt(document.getElementById('fondo-inicial').value || '0', 10),
    efectivo_contado: parseInt(document.getElementById('efectivo-contado').value || '0', 10),
    notas: document.getElementById('cuadre-notas').value || null,
  };
  const resp = await fetch('/api/cuadre/cierres', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
  });
  const datos = await resp.json();
  const resultado = document.getElementById('cuadre-resultado');
  if (datos.diferencia === 0) {
    resultado.style.color = 'var(--green)'; resultado.textContent = '✓ Caja cuadrada exacta.';
  } else if (datos.diferencia > 0) {
    resultado.style.color = 'var(--amber)'; resultado.textContent = `Sobran $${fmt(datos.diferencia)} en caja.`;
  } else {
    resultado.style.color = 'var(--red)'; resultado.textContent = `Faltan $${fmt(-datos.diferencia)} en caja.`;
  }
  ['fondo-inicial', 'efectivo-contado', 'cuadre-notas'].forEach(id => { document.getElementById(id).value = ''; });
  cargarHistorial();
}
