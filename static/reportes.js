document.addEventListener('DOMContentLoaded', cargarReportes);

function fmt(n) { return n.toLocaleString('es-CO'); }

async function cargarReportes() {
  const datos = await (await fetch('/api/reportes/resumen')).json();
  renderTarjetas(datos.hoy);
  renderGrafico(datos.ultimos_7_dias);
  renderMasVendidos(datos.mas_vendidos);
}

function renderTarjetas(hoy) {
  const porCanal = (hoy.por_canal || []).map(c => `${c.canal}: $${fmt(c.total)}`).join(' · ') || 'Sin ventas todavía';
  const dev = hoy.devueltos;
  document.getElementById('tarjetas-resumen').innerHTML = `
    <div class="tarjeta"><div style="color:var(--text-dim);font-size:12px;">Ventas de hoy</div>
      <div style="font-family:Consolas,monospace;font-size:24px;font-weight:700;margin-top:4px;">$${fmt(hoy.total)}</div></div>
    <div class="tarjeta"><div style="color:var(--text-dim);font-size:12px;">Pedidos hoy</div>
      <div style="font-family:Consolas,monospace;font-size:24px;font-weight:700;margin-top:4px;">${hoy.pedidos}</div></div>
    <div class="tarjeta"><div style="color:var(--text-dim);font-size:12px;">Por canal</div>
      <div style="font-size:13px;margin-top:6px;">${porCanal}</div></div>
    <div class="tarjeta"><div style="color:var(--text-dim);font-size:12px;">Devoluciones hoy</div>
      <div style="font-family:Consolas,monospace;font-size:24px;font-weight:700;margin-top:4px;color:${dev.cantidad ? 'var(--red)' : 'var(--text)'};">${dev.cantidad}${dev.cantidad ? ' · $' + fmt(dev.total) : ''}</div></div>
  `;
}

function renderGrafico(dias) {
  const maximo = Math.max(1, ...dias.map(d => d.total));
  document.getElementById('grafico-barras').innerHTML = dias.map(d => {
    const alturaPct = Math.round((d.total / maximo) * 100);
    const esMax = d.total === maximo && d.total > 0;
    const etiqueta = d.fecha.slice(5); // MM-DD
    return `
      <div style="flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%;">
        <span style="font-size:10px;color:var(--text-faint);margin-bottom:4px;">${d.total ? Math.round(d.total / 1000) + 'k' : ''}</span>
        <div style="width:100%;background:${esMax ? 'var(--amber)' : 'var(--red)'};border-radius:4px 4px 0 0;height:${Math.max(alturaPct, 2)}%;"></div>
        <span style="font-size:10px;color:var(--text-dim);margin-top:4px;">${etiqueta}</span>
      </div>`;
  }).join('');
}

function renderMasVendidos(items) {
  const cont = document.getElementById('mas-vendidos');
  if (!items.length) {
    cont.innerHTML = '<p style="color:var(--text-faint);font-size:13px;">Aún no hay ventas registradas.</p>';
    return;
  }
  const maximo = Math.max(...items.map(i => i.unidades));
  cont.innerHTML = items.map(i => `
    <div style="margin-bottom:8px;">
      <div style="font-size:13px;">${i.nombre} · ${i.unidades}</div>
      <div style="background:var(--surface-2);border-radius:999px;height:6px;margin-top:3px;">
        <div style="background:var(--amber);width:${(i.unidades / maximo) * 100}%;height:100%;border-radius:999px;"></div>
      </div>
    </div>`).join('');
}
