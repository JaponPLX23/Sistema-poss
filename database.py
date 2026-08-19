"""
Capa de datos de Alitas Mix POS.

Una sola base SQLite (alitas_mix.db) que comparten:
  - la app de escritorio (mostrador, mesas, cuadre de caja),
  - el simulador/integración de Rappi,
  - el servidor de WhatsApp con IA.

Un pedido que "llega" por WhatsApp o Rappi no vive en un mundo aparte:
se inserta en la misma tabla `pedidos` que uno de mostrador o de mesa,
con un campo `canal` que dice de dónde vino. Así el mesero, el reporte
del día, la cocina y el cuadre de caja ven todo en un solo lugar.
"""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta

from config import DB_PATH

ESTADOS = ["nuevo", "en_preparacion", "listo", "entregado", "cancelado", "devuelto"]
CANALES = ["local", "rappi", "whatsapp"]
ESTADOS_MESA = ["libre", "ocupada", "por_cobrar"]
METODOS_PAGO = ["Efectivo", "Nequi", "Daviplata", "Bancolombia (transferencia)", "Datáfono (tarjeta)"]
ROLES_USUARIO = ["administrador", "empleado"]


@contextmanager
def conexion():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Creación del esquema
# ---------------------------------------------------------------------------
def init_db():
    with conexion() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS categorias (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL UNIQUE,
                orden INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS productos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                categoria_id INTEGER NOT NULL,
                nombre TEXT NOT NULL,
                descripcion TEXT,
                precio INTEGER NOT NULL,
                piezas_alitas INTEGER DEFAULT 0,
                codigo_barras TEXT UNIQUE,
                activo INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (categoria_id) REFERENCES categorias(id)
            );

            CREATE TABLE IF NOT EXISTS salsas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL UNIQUE,
                color_hex TEXT
            );

            CREATE TABLE IF NOT EXISTS mesas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                zona TEXT NOT NULL DEFAULT 'Salón',
                estado TEXT NOT NULL DEFAULT 'libre',
                pedido_id INTEGER,
                FOREIGN KEY (pedido_id) REFERENCES pedidos(id)
            );

            CREATE TABLE IF NOT EXISTS pedidos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha_hora TEXT NOT NULL,
                canal TEXT NOT NULL DEFAULT 'local',
                estado TEXT NOT NULL DEFAULT 'nuevo',
                cliente_nombre TEXT,
                cliente_telefono TEXT,
                direccion TEXT,
                metodo_pago TEXT,
                notas TEXT,
                mesa_id INTEGER,
                subtotal INTEGER NOT NULL DEFAULT 0,
                propina INTEGER NOT NULL DEFAULT 0,
                descuento INTEGER NOT NULL DEFAULT 0,
                descuento_motivo TEXT,
                pagado INTEGER NOT NULL DEFAULT 1,
                motivo_devolucion TEXT,
                total INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS pedido_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pedido_id INTEGER NOT NULL,
                producto_id INTEGER NOT NULL,
                cantidad INTEGER NOT NULL DEFAULT 1,
                salsas TEXT,
                presentacion TEXT,
                precio_unitario INTEGER NOT NULL,
                notas TEXT,
                FOREIGN KEY (pedido_id) REFERENCES pedidos(id) ON DELETE CASCADE,
                FOREIGN KEY (producto_id) REFERENCES productos(id)
            );

            CREATE TABLE IF NOT EXISTS cierres_caja (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                fecha_hora_cierre TEXT NOT NULL,
                fondo_inicial INTEGER NOT NULL DEFAULT 0,
                efectivo_esperado INTEGER NOT NULL DEFAULT 0,
                efectivo_contado INTEGER NOT NULL DEFAULT 0,
                diferencia INTEGER NOT NULL DEFAULT 0,
                totales_por_metodo TEXT,
                notas TEXT
            );

            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                nombre TEXT,
                rol TEXT NOT NULL DEFAULT 'empleado',
                activo INTEGER NOT NULL DEFAULT 1,
                fecha_creacion TEXT,
                ultimo_acceso TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_pedidos_fecha ON pedidos(fecha_hora);
            CREATE INDEX IF NOT EXISTS idx_pedidos_estado ON pedidos(estado);
            """
        )
    _migrar_esquema()
    _seed_si_vacio()


def _migrar_esquema():
    """Si ya existía una alitas_mix.db de una versión anterior (sin mesas,
    cuadre de caja, etc.), le agrega las columnas nuevas sin borrar nada."""
    with conexion() as conn:
        columnas_pedidos = {r["name"] for r in conn.execute("PRAGMA table_info(pedidos)")}
        for nombre, tipo in [
            ("mesa_id", "INTEGER"), ("subtotal", "INTEGER NOT NULL DEFAULT 0"),
            ("propina", "INTEGER NOT NULL DEFAULT 0"), ("descuento", "INTEGER NOT NULL DEFAULT 0"),
            ("descuento_motivo", "TEXT"), ("pagado", "INTEGER NOT NULL DEFAULT 1"),
            ("motivo_devolucion", "TEXT"),
        ]:
            if nombre not in columnas_pedidos:
                conn.execute(f"ALTER TABLE pedidos ADD COLUMN {nombre} {tipo}")

        columnas_productos = {r["name"] for r in conn.execute("PRAGMA table_info(productos)")}
        if "existencias" not in columnas_productos:
            conn.execute("ALTER TABLE productos ADD COLUMN existencias INTEGER")

        columnas_items = {r["name"] for r in conn.execute("PRAGMA table_info(pedido_items)")}
        if "presentacion" not in columnas_items:
            conn.execute("ALTER TABLE pedido_items ADD COLUMN presentacion TEXT")


# ---------------------------------------------------------------------------
# Datos iniciales — menú real de Alitas Mix (Colombia)
# ---------------------------------------------------------------------------
def _seed_si_vacio():
    with conexion() as conn:
        ya_tiene_productos = conn.execute("SELECT COUNT(*) FROM productos").fetchone()[0]
        if not ya_tiene_productos:
            _seed_menu(conn)

        ya_tiene_mesas = conn.execute("SELECT COUNT(*) FROM mesas").fetchone()[0]
        if not ya_tiene_mesas:
            _seed_mesas(conn)


def _seed_menu(conn):
        from theme import SALSAS

        conn.executemany(
            "INSERT INTO salsas (nombre, color_hex) VALUES (?, ?)",
            list(SALSAS.items()),
        )

        categorias = [
            "Combos de Alitas",
            "Combos Familiares",
            "Combos Mixtos (Alitas y Costillas)",
            "Acompañamientos",
            "Bebidas",
            "Malteadas",
            "Limonadas y Micheladas",
        ]
        conn.executemany(
            "INSERT INTO categorias (nombre, orden) VALUES (?, ?)",
            [(nombre, i) for i, nombre in enumerate(categorias)],
        )

        # (categoria, nombre, descripcion, precio, piezas_alitas, codigo_barras)
        productos = [
            ("Combos de Alitas", "Combo 5 Alitas", "5 alitas + 1 acompañamiento + gaseosa personal", 22000, 5, "750000000011"),
            ("Combos de Alitas", "Combo 7 Alitas", "7 alitas + 1 acompañamiento + gaseosa personal", 28000, 7, "750000000012"),
            ("Combos de Alitas", "Combo 9 Alitas", "9 alitas + 1 acompañamiento + gaseosa personal", 34000, 9, "750000000013"),
            ("Combos de Alitas", "Combo 12 Alitas", "12 alitas + 1 acompañamiento + gaseosa personal", 42000, 12, "750000000014"),
            ("Combos de Alitas", "Combo 7 Alitas de Coliflor (veggie)", "Opción vegetariana, mismas salsas", 26000, 7, "750000000015"),

            ("Combos Familiares", "Familiar 20 Alitas", "20 alitas + 2 acompañamientos + gaseosa 1.5L", 68000, 20, "750000000021"),
            ("Combos Familiares", "Familiar 30 Alitas", "30 alitas + 2 acompañamientos + gaseosa 1.5L", 96000, 30, "750000000022"),
            ("Combos Familiares", "Familiar 40 Alitas", "40 alitas + 3 acompañamientos + gaseosa 1.5L", 124000, 40, "750000000023"),
            ("Combos Familiares", "Familiar 50 Alitas", "50 alitas + 3 acompañamientos + gaseosa 1.5L", 150000, 50, "750000000024"),

            ("Combos Mixtos (Alitas y Costillas)", "Mixto Costillas 200g + 4 Alitas", "2 salsas a elegir + acompañamiento", 38000, 4, "750000000031"),
            ("Combos Mixtos (Alitas y Costillas)", "Mixto Costillas 300g + 10 Alitas", "3 salsas a elegir + acompañamiento + bebida 1.5L", 52000, 10, "750000000032"),
            ("Combos Mixtos (Alitas y Costillas)", "Mixto Costillas 700g + 16 Alitas", "4 salsas a elegir + acompañamiento + bebida 1.5L", 89000, 16, "750000000033"),

            ("Acompañamientos", "Papas a la francesa", "Porción individual", 8000, 0, "750000000041"),
            ("Acompañamientos", "Papas criollas", "Porción individual", 9000, 0, "750000000042"),
            ("Acompañamientos", "Arepitas de choclo", "Porción de 4", 7000, 0, "750000000043"),
            ("Acompañamientos", "Yuca frita", "Porción individual", 8000, 0, "750000000044"),
            ("Acompañamientos", "Ensalada mix", "Porción individual", 8000, 0, "750000000045"),

            ("Bebidas", "Coca-Cola", "350ml", 4500, 0, "750000000051"),
            ("Bebidas", "Coca-Cola Zero", "350ml", 4500, 0, "750000000055"),
            ("Bebidas", "Sprite", "350ml", 4500, 0, "750000000056"),
            ("Bebidas", "Fanta", "350ml", 4500, 0, "750000000057"),
            ("Bebidas", "Manzana Postobón", "350ml", 4500, 0, "750000000058"),
            ("Bebidas", "Colombiana", "350ml", 4500, 0, "750000000059"),
            ("Bebidas", "Gaseosa 1.5L", "Para compartir, sabores surtidos", 9000, 0, "750000000052"),
            ("Bebidas", "Agua sin gas", "600ml", 3500, 0, "750000000053"),
            ("Bebidas", "Jugo natural", "Del día, 400ml", 6000, 0, "750000000054"),

            ("Malteadas", "Malteada de Oreo", "Grande, 500ml", 12000, 0, "750000000061"),
            ("Malteadas", "Malteada de Fresa", "Grande, 500ml", 12000, 0, "750000000062"),
            ("Malteadas", "Malteada de Chocolate", "Grande, 500ml", 12000, 0, "750000000063"),

            ("Limonadas y Micheladas", "Limonada Natural", "Jarra personal", 6000, 0, "750000000071"),
            ("Limonadas y Micheladas", "Limonada de Coco", "Jarra personal", 8500, 0, "750000000072"),
            ("Limonadas y Micheladas", "Michelada Clásica", "Con cerveza, 500ml", 14000, 0, "750000000073"),
            ("Limonadas y Micheladas", "Michelada de Mango", "Con cerveza, 500ml", 15000, 0, "750000000074"),
        ]
        conn.executemany(
            """INSERT INTO productos
               (categoria_id, nombre, descripcion, precio, piezas_alitas, codigo_barras)
               VALUES ((SELECT id FROM categorias WHERE nombre = ?), ?, ?, ?, ?, ?)""",
            [(c, n, d, p, pa, cb) for c, n, d, p, pa, cb in productos],
        )

        # Las gaseosas arrancan con inventario activado (a diferencia de
        # las alitas, que se preparan al momento y no se rastrean por
        # unidad) — así el reporte de WhatsApp tiene algo real que mostrar
        # desde el primer arranque.
        codigos_gaseosas = [
            "750000000051", "750000000055", "750000000056",
            "750000000057", "750000000058", "750000000059",
        ]
        conn.executemany(
            "UPDATE productos SET existencias = 24 WHERE codigo_barras = ?",
            [(c,) for c in codigos_gaseosas],
        )


def _seed_mesas(conn):
        mesas = [
            ("Mesa 1", "Salón"), ("Mesa 2", "Salón"), ("Mesa 3", "Salón"), ("Mesa 4", "Salón"),
            ("Mesa 5", "Terraza"), ("Mesa 6", "Terraza"),
            ("Barra 1", "Barra"), ("Barra 2", "Barra"),
        ]
        conn.executemany("INSERT INTO mesas (nombre, zona) VALUES (?, ?)", mesas)
# ---------------------------------------------------------------------------
def _codificar_salsas(salsas):
    return json.dumps(salsas or [])


def _decodificar_salsas(valor):
    """Soporta el formato nuevo (JSON con piezas) y, por compatibilidad
    con pedidos viejos, el formato anterior ('BBQ,Búfalo' sin cantidades)."""
    if not valor:
        return []
    try:
        datos = json.loads(valor)
        if isinstance(datos, list):
            return datos
    except (ValueError, TypeError):
        pass
    return [{"salsa": s, "piezas": None} for s in valor.split(",") if s]


# ---------------------------------------------------------------------------
# Catálogo
# ---------------------------------------------------------------------------
def listar_categorias():
    with conexion() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM categorias ORDER BY orden")]


def listar_productos(categoria_id=None, solo_activos=True):
    q = "SELECT * FROM productos"
    condiciones, params = [], []
    if categoria_id is not None:
        condiciones.append("categoria_id = ?")
        params.append(categoria_id)
    if solo_activos:
        condiciones.append("activo = 1")
    if condiciones:
        q += " WHERE " + " AND ".join(condiciones)
    q += " ORDER BY id"
    with conexion() as conn:
        return [dict(r) for r in conn.execute(q, params)]


def producto_por_id(producto_id):
    with conexion() as conn:
        fila = conn.execute("SELECT * FROM productos WHERE id = ?", (producto_id,)).fetchone()
        return dict(fila) if fila else None


def producto_por_codigo_barras(codigo):
    with conexion() as conn:
        fila = conn.execute("SELECT * FROM productos WHERE codigo_barras = ?", (codigo,)).fetchone()
        return dict(fila) if fila else None


def buscar_productos_por_texto(texto):
    with conexion() as conn:
        filas = conn.execute(
            "SELECT * FROM productos WHERE activo = 1 AND nombre LIKE ?",
            (f"%{texto}%",),
        ).fetchall()
        return [dict(r) for r in filas]


def productos_stock_bajo(umbral=5):
    with conexion() as conn:
        filas = conn.execute(
            "SELECT * FROM productos WHERE existencias IS NOT NULL AND existencias <= ? ORDER BY existencias",
            (umbral,),
        ).fetchall()
        return [dict(r) for r in filas]


def crear_producto(categoria_id, nombre, descripcion, precio, piezas_alitas=0, codigo_barras=None):
    with conexion() as conn:
        cur = conn.execute(
            """INSERT INTO productos (categoria_id, nombre, descripcion, precio, piezas_alitas, codigo_barras)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (categoria_id, nombre, descripcion, precio, piezas_alitas, codigo_barras),
        )
        return cur.lastrowid


def actualizar_producto(producto_id, **campos):
    permitidos = {"nombre", "descripcion", "precio", "piezas_alitas", "codigo_barras", "activo",
                  "categoria_id", "existencias"}
    campos = {k: v for k, v in campos.items() if k in permitidos}
    if not campos:
        return
    set_clause = ", ".join(f"{k} = ?" for k in campos)
    with conexion() as conn:
        conn.execute(f"UPDATE productos SET {set_clause} WHERE id = ?", (*campos.values(), producto_id))


def ajustar_existencias(producto_id, delta):
    """Suma (o resta, con delta negativo) unidades al stock de un
    producto. Si el producto no tenía control de stock (NULL), lo activa
    empezando en 0 antes de aplicar el ajuste."""
    with conexion() as conn:
        conn.execute(
            "UPDATE productos SET existencias = COALESCE(existencias, 0) + ? WHERE id = ?",
            (delta, producto_id),
        )


def quitar_control_stock(producto_id):
    with conexion() as conn:
        conn.execute("UPDATE productos SET existencias = NULL WHERE id = ?", (producto_id,))


def listar_salsas():
    with conexion() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM salsas ORDER BY nombre")]


def salsas_permitidas(piezas_alitas):
    """Cuántas salsas DISTINTAS se pueden mezclar: 1 por cada 5 alitas
    (mínimo 1) — luego, dentro del diálogo, se reparten las piezas entre
    las salsas elegidas."""
    if not piezas_alitas:
        return 0
    return max(1, -(-piezas_alitas // 5))  # redondeo hacia arriba


# ---------------------------------------------------------------------------
# Usuarios (login con Google en la versión web) — cada correo tiene un rol
# fijo por la administración; no hay auto-registro.
# ---------------------------------------------------------------------------
def crear_usuario(email, nombre=None, rol="empleado"):
    if rol not in ROLES_USUARIO:
        raise ValueError(f"Rol inválido: {rol}")
    with conexion() as conn:
        cur = conn.execute(
            "INSERT INTO usuarios (email, nombre, rol, fecha_creacion) VALUES (?, ?, ?, ?)",
            (email.lower().strip(), nombre, rol, datetime.now().isoformat(timespec="seconds")),
        )
        return cur.lastrowid


def listar_usuarios():
    with conexion() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM usuarios ORDER BY rol, email")]


def usuario_por_email(email):
    with conexion() as conn:
        fila = conn.execute(
            "SELECT * FROM usuarios WHERE email = ?", (email.lower().strip(),)
        ).fetchone()
        return dict(fila) if fila else None


def actualizar_usuario(usuario_id, **campos):
    permitidos = {"nombre", "rol", "activo"}
    campos = {k: v for k, v in campos.items() if k in permitidos}
    if "rol" in campos and campos["rol"] not in ROLES_USUARIO:
        raise ValueError(f"Rol inválido: {campos['rol']}")
    if not campos:
        return
    set_clause = ", ".join(f"{k} = ?" for k in campos)
    with conexion() as conn:
        conn.execute(f"UPDATE usuarios SET {set_clause} WHERE id = ?", (*campos.values(), usuario_id))


def eliminar_usuario(usuario_id):
    with conexion() as conn:
        conn.execute("DELETE FROM usuarios WHERE id = ?", (usuario_id,))


def registrar_acceso(email, nombre=None):
    with conexion() as conn:
        conn.execute(
            "UPDATE usuarios SET ultimo_acceso = ?, nombre = COALESCE(?, nombre) WHERE email = ?",
            (datetime.now().isoformat(timespec="seconds"), nombre, email.lower().strip()),
        )


def asegurar_admins_iniciales(correos):
    """Crea como administrador cualquier correo de la lista que todavía
    no exista como usuario — para no quedar sin poder entrar la primera
    vez. Los correos que ya existen no se tocan (no pisa un rol que el
    propio administrador ya haya cambiado)."""
    for correo in correos:
        if not usuario_por_email(correo):
            crear_usuario(correo, rol="administrador")


# ---------------------------------------------------------------------------
# Mesas
# ---------------------------------------------------------------------------
def crear_mesa(nombre, zona="Salón"):
    with conexion() as conn:
        cur = conn.execute("INSERT INTO mesas (nombre, zona) VALUES (?, ?)", (nombre, zona))
        return cur.lastrowid


def listar_mesas():
    with conexion() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM mesas ORDER BY zona, id")]


def mesa_por_id(mesa_id):
    with conexion() as conn:
        fila = conn.execute("SELECT * FROM mesas WHERE id = ?", (mesa_id,)).fetchone()
        return dict(fila) if fila else None


def actualizar_mesa(mesa_id, **campos):
    permitidos = {"nombre", "zona"}
    campos = {k: v for k, v in campos.items() if k in permitidos}
    if not campos:
        return
    set_clause = ", ".join(f"{k} = ?" for k in campos)
    with conexion() as conn:
        conn.execute(f"UPDATE mesas SET {set_clause} WHERE id = ?", (*campos.values(), mesa_id))


def eliminar_mesa(mesa_id):
    with conexion() as conn:
        fila = conn.execute("SELECT estado FROM mesas WHERE id = ?", (mesa_id,)).fetchone()
        if fila and fila["estado"] != "libre":
            raise ValueError("No se puede eliminar una mesa que está en uso")
        conn.execute("DELETE FROM mesas WHERE id = ?", (mesa_id,))


def ocupar_mesa(mesa_id, pedido_id):
    with conexion() as conn:
        conn.execute("UPDATE mesas SET estado = 'ocupada', pedido_id = ? WHERE id = ?", (pedido_id, mesa_id))


def marcar_mesa_por_cobrar(mesa_id):
    with conexion() as conn:
        conn.execute("UPDATE mesas SET estado = 'por_cobrar' WHERE id = ?", (mesa_id,))


def liberar_mesa(mesa_id):
    with conexion() as conn:
        conn.execute("UPDATE mesas SET estado = 'libre', pedido_id = NULL WHERE id = ?", (mesa_id,))


def cambiar_mesa(pedido_id, mesa_nueva_id):
    """Mueve el pedido activo de su mesa actual a otra mesa libre. Lo
    pueden hacer los empleados: es operativo, no requiere modo admin."""
    with conexion() as conn:
        pedido = conn.execute("SELECT mesa_id FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
        if not pedido:
            raise ValueError("El pedido no existe")
        mesa_nueva = conn.execute("SELECT estado FROM mesas WHERE id = ?", (mesa_nueva_id,)).fetchone()
        if not mesa_nueva:
            raise ValueError("La mesa destino no existe")
        if mesa_nueva["estado"] != "libre":
            raise ValueError("La mesa destino no está libre")
        mesa_actual_id = pedido["mesa_id"]
        if mesa_actual_id:
            conn.execute("UPDATE mesas SET estado='libre', pedido_id=NULL WHERE id = ?", (mesa_actual_id,))
        conn.execute("UPDATE mesas SET estado='ocupada', pedido_id=? WHERE id = ?", (pedido_id, mesa_nueva_id))
        conn.execute("UPDATE pedidos SET mesa_id = ? WHERE id = ?", (mesa_nueva_id, pedido_id))


# ---------------------------------------------------------------------------
# Pedidos
# ---------------------------------------------------------------------------
def crear_pedido(canal, items, cliente_nombre=None, cliente_telefono=None,
                  direccion=None, metodo_pago=None, notas=None, estado="nuevo",
                  mesa_id=None, propina=0, descuento=0, descuento_motivo=None, pagado=True):
    """
    items: lista de dicts:
        {"producto_id": int, "cantidad": int,
         "salsas": [{"salsa": str, "piezas": int}, ...], "presentacion": str|None, "notas": str}
    Devuelve el id del pedido creado.
    """
    if canal not in CANALES:
        raise ValueError(f"Canal inválido: {canal}")

    subtotal = 0
    filas_items = []
    for item in items:
        prod = producto_por_id(item["producto_id"])
        if not prod:
            raise ValueError(f"Producto {item['producto_id']} no existe")
        cantidad = item.get("cantidad", 1)
        subtotal += prod["precio"] * cantidad
        filas_items.append(
            (
                prod["id"], cantidad, _codificar_salsas(item.get("salsas", [])),
                item.get("presentacion"), prod["precio"], item.get("notas", ""),
            )
        )

    total = subtotal - (descuento or 0) + (propina or 0)

    with conexion() as conn:
        cur = conn.execute(
            """INSERT INTO pedidos
               (fecha_hora, canal, estado, cliente_nombre, cliente_telefono, direccion,
                metodo_pago, notas, mesa_id, subtotal, propina, descuento, descuento_motivo,
                pagado, total)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                datetime.now().isoformat(timespec="seconds"),
                canal, estado, cliente_nombre, cliente_telefono, direccion,
                metodo_pago, notas, mesa_id, subtotal, propina or 0, descuento or 0,
                descuento_motivo, 1 if pagado else 0, total,
            ),
        )
        pedido_id = cur.lastrowid
        conn.executemany(
            """INSERT INTO pedido_items
               (pedido_id, producto_id, cantidad, salsas, presentacion, precio_unitario, notas)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [(pedido_id, *fila) for fila in filas_items],
        )
        # Descuenta existencias solo de los productos que SÍ llevan control
        # de stock (existencias no es NULL) — alitas/combos preparados no
        # se rastrean por unidad, pero una gaseosa o una malteada sí puede.
        for item in items:
            conn.execute(
                "UPDATE productos SET existencias = existencias - ? "
                "WHERE id = ? AND existencias IS NOT NULL",
                (item.get("cantidad", 1), item["producto_id"]),
            )
    return pedido_id


def obtener_pedido(pedido_id):
    with conexion() as conn:
        pedido = conn.execute("SELECT * FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
        if not pedido:
            return None
        items = conn.execute(
            """SELECT pi.*, p.nombre AS producto_nombre
               FROM pedido_items pi JOIN productos p ON p.id = pi.producto_id
               WHERE pi.pedido_id = ?""",
            (pedido_id,),
        ).fetchall()
        pedido = dict(pedido)
        pedido["items"] = []
        for i in items:
            i = dict(i)
            i["salsas"] = _decodificar_salsas(i["salsas"])
            pedido["items"].append(i)
        if pedido.get("mesa_id"):
            mesa = conn.execute("SELECT nombre, zona FROM mesas WHERE id = ?", (pedido["mesa_id"],)).fetchone()
            pedido["mesa_nombre"] = mesa["nombre"] if mesa else None
        return pedido


def listar_pedidos(estado=None, canal=None, pagado=None, limite=100):
    q = "SELECT * FROM pedidos"
    condiciones, params = [], []
    if estado:
        condiciones.append("estado = ?")
        params.append(estado)
    if canal:
        condiciones.append("canal = ?")
        params.append(canal)
    if pagado is not None:
        condiciones.append("pagado = ?")
        params.append(1 if pagado else 0)
    if condiciones:
        q += " WHERE " + " AND ".join(condiciones)
    q += " ORDER BY id DESC LIMIT ?"
    params.append(limite)
    with conexion() as conn:
        return [dict(r) for r in conn.execute(q, params)]


def actualizar_estado_pedido(pedido_id, nuevo_estado):
    if nuevo_estado not in ESTADOS:
        raise ValueError(f"Estado inválido: {nuevo_estado}")
    with conexion() as conn:
        conn.execute("UPDATE pedidos SET estado = ? WHERE id = ?", (nuevo_estado, pedido_id))


def marcar_devuelto(pedido_id, motivo):
    """Pedido que sí se cobró pero hubo que devolver (mal cobrado, error
    en el pedido, etc.). Se distingue de 'cancelado' porque sí llegó a
    facturarse — queda visible en reportes para que el admin lo revise."""
    with conexion() as conn:
        pedido = conn.execute("SELECT mesa_id FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
        conn.execute(
            "UPDATE pedidos SET estado = 'devuelto', motivo_devolucion = ? WHERE id = ?",
            (motivo, pedido_id),
        )
        if pedido and pedido["mesa_id"]:
            conn.execute("UPDATE mesas SET estado='libre', pedido_id=NULL WHERE id = ?", (pedido["mesa_id"],))


def cobrar_pedido(pedido_id, metodo_pago, propina=0, descuento=0, descuento_motivo=None):
    """Cierra el cobro de un pedido (típicamente uno de mesa que se envió
    a cocina sin cobrar todavía): fija el método de pago y el total
    final, marca pagado=1 y libera la mesa si tenía una asignada."""
    with conexion() as conn:
        pedido = conn.execute("SELECT * FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
        if not pedido:
            raise ValueError("El pedido no existe")
        nuevo_total = pedido["subtotal"] - (descuento or 0) + (propina or 0)
        conn.execute(
            """UPDATE pedidos SET metodo_pago = ?, propina = ?, descuento = ?,
               descuento_motivo = ?, pagado = 1, total = ? WHERE id = ?""",
            (metodo_pago, propina or 0, descuento or 0, descuento_motivo, nuevo_total, pedido_id),
        )
        if pedido["mesa_id"]:
            conn.execute("UPDATE mesas SET estado='libre', pedido_id=NULL WHERE id = ?", (pedido["mesa_id"],))
    return obtener_pedido(pedido_id)


# ---------------------------------------------------------------------------
# Reportes
# ---------------------------------------------------------------------------
def resumen_ventas_dia(fecha=None):
    fecha = fecha or datetime.now().strftime("%Y-%m-%d")
    with conexion() as conn:
        fila = conn.execute(
            """SELECT COUNT(*) AS pedidos, COALESCE(SUM(total), 0) AS total
               FROM pedidos
               WHERE date(fecha_hora) = ? AND estado NOT IN ('cancelado', 'devuelto') AND pagado = 1""",
            (fecha,),
        ).fetchone()
        por_canal = conn.execute(
            """SELECT canal, COUNT(*) AS pedidos, COALESCE(SUM(total), 0) AS total
               FROM pedidos
               WHERE date(fecha_hora) = ? AND estado NOT IN ('cancelado', 'devuelto') AND pagado = 1
               GROUP BY canal""",
            (fecha,),
        ).fetchall()
        devueltos = conn.execute(
            """SELECT COUNT(*) AS cantidad, COALESCE(SUM(total), 0) AS total
               FROM pedidos WHERE date(fecha_hora) = ? AND estado = 'devuelto'""",
            (fecha,),
        ).fetchone()
        return {
            "fecha": fecha,
            "pedidos": fila["pedidos"],
            "total": fila["total"],
            "por_canal": [dict(r) for r in por_canal],
            "devueltos": {"cantidad": devueltos["cantidad"], "total": devueltos["total"]},
        }


def resumen_pagos_dia(fecha=None):
    """Total cobrado por cada método de pago — la base del cuadre de caja."""
    fecha = fecha or datetime.now().strftime("%Y-%m-%d")
    with conexion() as conn:
        filas = conn.execute(
            """SELECT COALESCE(metodo_pago, 'Sin especificar') AS metodo_pago,
                      COUNT(*) AS pedidos, COALESCE(SUM(total), 0) AS total
               FROM pedidos
               WHERE date(fecha_hora) = ? AND estado NOT IN ('cancelado', 'devuelto') AND pagado = 1
               GROUP BY metodo_pago ORDER BY total DESC""",
            (fecha,),
        ).fetchall()
        return [dict(r) for r in filas]


def ventas_ultimos_n_dias(n=7):
    hoy = datetime.now().date()
    resultado = []
    for i in range(n - 1, -1, -1):
        fecha = (hoy - timedelta(days=i)).strftime("%Y-%m-%d")
        resumen = resumen_ventas_dia(fecha)
        resultado.append({"fecha": fecha, "total": resumen["total"]})
    return resultado


def productos_mas_vendidos(limite=5):
    with conexion() as conn:
        filas = conn.execute(
            """SELECT p.nombre, SUM(pi.cantidad) AS unidades
               FROM pedido_items pi
               JOIN productos p ON p.id = pi.producto_id
               JOIN pedidos pe ON pe.id = pi.pedido_id
               WHERE pe.estado NOT IN ('cancelado', 'devuelto')
               GROUP BY p.id ORDER BY unidades DESC LIMIT ?""",
            (limite,),
        ).fetchall()
        return [dict(r) for r in filas]


# ---------------------------------------------------------------------------
# Cuadre de caja
# ---------------------------------------------------------------------------
def registrar_cierre_caja(fecha, fondo_inicial, efectivo_contado, notas=None):
    fecha = fecha or datetime.now().strftime("%Y-%m-%d")
    pagos = resumen_pagos_dia(fecha)
    total_efectivo_sistema = sum(p["total"] for p in pagos if p["metodo_pago"] == "Efectivo")
    efectivo_esperado = (fondo_inicial or 0) + total_efectivo_sistema
    diferencia = (efectivo_contado or 0) - efectivo_esperado
    with conexion() as conn:
        conn.execute(
            """INSERT INTO cierres_caja
               (fecha, fecha_hora_cierre, fondo_inicial, efectivo_esperado, efectivo_contado,
                diferencia, totales_por_metodo, notas)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                fecha, datetime.now().isoformat(timespec="seconds"), fondo_inicial or 0,
                efectivo_esperado, efectivo_contado or 0, diferencia, json.dumps(pagos), notas,
            ),
        )
    return {"efectivo_esperado": efectivo_esperado, "diferencia": diferencia, "pagos": pagos}


def listar_cierres_caja(limite=30):
    with conexion() as conn:
        filas = conn.execute("SELECT * FROM cierres_caja ORDER BY id DESC LIMIT ?", (limite,)).fetchall()
        resultado = []
        for r in filas:
            d = dict(r)
            d["totales_por_metodo"] = json.loads(d["totales_por_metodo"]) if d["totales_por_metodo"] else []
            resultado.append(d)
        return resultado
