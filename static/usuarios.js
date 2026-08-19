document.addEventListener('DOMContentLoaded', cargarUsuarios);

async function cargarUsuarios() {
  const usuarios = await (await fetch('/api/usuarios_lista')).json();
  document.getElementById('tabla-usuarios').innerHTML = usuarios.map(renderFila).join('');
}

function renderFila(u) {
  const opciones = ['empleado', 'administrador'].map(r =>
    `<option value="${r}" ${r === u.rol ? 'selected' : ''}>${r === 'empleado' ? 'Empleado / mesero' : 'Administrador / jefe'}</option>`
  ).join('');
  return `
    <tr>
      <td>${u.email}</td>
      <td>${u.nombre || '—'}</td>
      <td><select onchange="cambiarRol(${u.id}, this.value)">${opciones}</select></td>
      <td>
        <button class="btn btn-sm ${u.activo ? '' : 'btn-ghost'}" onclick="alternarActivo(${u.id}, ${u.activo ? 0 : 1})">
          ${u.activo ? 'Activo' : 'Inactivo'}
        </button>
      </td>
      <td style="font-size:12px;color:var(--text-dim);">${u.ultimo_acceso ? u.ultimo_acceso.replace('T', ' ') : 'Nunca'}</td>
      <td><span style="cursor:pointer;color:var(--text-faint);" onclick="eliminarUsuario(${u.id})">🗑</span></td>
    </tr>`;
}

async function agregarUsuario() {
  const email = document.getElementById('nuevo-email').value.trim();
  const rol = document.getElementById('nuevo-rol').value;
  const aviso = document.getElementById('usuarios-aviso');
  aviso.textContent = '';
  if (!email) return;

  const resp = await fetch('/api/usuarios', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, rol }),
  });
  const datos = await resp.json();
  if (!resp.ok) {
    aviso.textContent = datos.error || 'No se pudo agregar';
    return;
  }
  document.getElementById('nuevo-email').value = '';
  cargarUsuarios();
}

async function cambiarRol(id, rol) {
  await fetch(`/api/usuarios/${id}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ rol }),
  });
  cargarUsuarios();
}

async function alternarActivo(id, nuevoValor) {
  await fetch(`/api/usuarios/${id}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ activo: nuevoValor }),
  });
  cargarUsuarios();
}

async function eliminarUsuario(id) {
  const resp = await fetch(`/api/usuarios/${id}`, { method: 'DELETE' });
  const datos = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    alert(datos.error || 'No se pudo eliminar');
    return;
  }
  cargarUsuarios();
}
