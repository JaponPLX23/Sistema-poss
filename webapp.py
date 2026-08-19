"""
Alitas Mix — versión web.

Corre esto con:  python webapp.py
Se abre en http://localhost:8080 (o la IP del computador en tu red
Wi-Fi/LAN para que meseros y administrador entren desde el celular).

Reutiliza TODA la lógica de negocio de database.py (la misma que usa la
app de escritorio) — solo cambia cómo se presenta: páginas web en vez
de ventanas, con login de Google en vez de un PIN compartido.

Nada de esto reemplaza a main.py (la app de escritorio) — ambas leen
la misma alitas_mix.db, así que puedes usar la que te sirva mejor en
cada momento mientras terminas de migrar del todo.
"""

from functools import wraps

from flask import Flask, jsonify, redirect, render_template, request, session, url_for

import config
import database as db
from theme import COLOR, SALSAS
from web_auth import (
    admin_requerido, google_configurado, init_oauth, login_requerido,
    oauth, procesar_login_google, usuario_actual,
)

app = Flask(__name__)
app.secret_key = config.FLASK_SECRET_KEY
init_oauth(app)


@app.context_processor
def inyectar_globales():
    return {"usuario": usuario_actual(), "negocio": config.NEGOCIO, "color": COLOR}


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------
@app.route("/login")
def login():
    if usuario_actual():
        return redirect(url_for("inicio"))
    return render_template("login.html", google_listo=google_configurado(), error=request.args.get("error"))


@app.route("/login/google")
def login_google():
    if not google_configurado():
        return redirect(url_for("login", error="Falta configurar GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET en tu .env"))
    redirect_uri = url_for("auth_callback", _external=True)
    return oauth.google.authorize_redirect(redirect_uri)


@app.route("/auth/callback")
def auth_callback():
    token = oauth.google.authorize_access_token()
    userinfo = token.get("userinfo")
    usuario, error = procesar_login_google(userinfo)
    if error:
        return redirect(url_for("login", error=error))
    return redirect(url_for("inicio"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Páginas
# ---------------------------------------------------------------------------
@app.route("/")
def raiz():
    return redirect(url_for("inicio") if usuario_actual() else url_for("login"))


@app.route("/inicio")
@login_requerido
def inicio():
    mesas = db.listar_mesas()
    pendientes = [p for p in db.listar_pedidos(limite=200) if p["estado"] in ("nuevo", "en_preparacion", "listo")]
    resumen = db.resumen_ventas_dia()
    return render_template(
        "inicio.html", mesas=mesas, pendientes=pendientes[:8], total_pendientes=len(pendientes), resumen=resumen,
    )


@app.route("/pos")
@login_requerido
def pos():
    mesa_id = request.args.get("mesa_id", type=int)
    mesa_pendiente = db.mesa_por_id(mesa_id) if mesa_id else None
    return render_template(
        "pos.html", categorias=db.listar_categorias(), metodos_pago=db.METODOS_PAGO,
        mesa_pendiente=mesa_pendiente,
    )


@app.route("/pedidos")
@login_requerido
def pedidos():
    return render_template("pedidos.html")


@app.route("/mesas")
@login_requerido
def mesas():
    return render_template("mesas.html", es_admin=usuario_actual()["rol"] == "administrador")


@app.route("/usuarios")
@admin_requerido
def usuarios():
    return render_template("usuarios.html", usuarios=db.listar_usuarios(), roles=db.ROLES_USUARIO)


@app.route("/inventario")
@admin_requerido
def inventario():
    return render_template("inventario.html", categorias=db.listar_categorias())


@app.route("/reportes")
@admin_requerido
def reportes():
    return render_template("reportes.html")


@app.route("/cuadre")
@admin_requerido
def cuadre():
    return render_template("cuadre.html")


# ---------------------------------------------------------------------------
# API — catálogo
# ---------------------------------------------------------------------------
def _requiere_sesion():
    if not usuario_actual():
        return jsonify({"error": "No autenticado"}), 401
    return None


def _requiere_admin():
    u = usuario_actual()
    if not u:
        return jsonify({"error": "No autenticado"}), 401
    if u["rol"] != "administrador":
        return jsonify({"error": "Necesitas ser administrador"}), 403
    return None


@app.route("/api/categorias")
@login_requerido
def api_categorias():
    return jsonify(db.listar_categorias())


@app.route("/api/productos")
@login_requerido
def api_productos():
    categoria_id = request.args.get("categoria_id", type=int)
    return jsonify(db.listar_productos(categoria_id=categoria_id))


@app.route("/api/salsas")
@login_requerido
def api_salsas():
    return jsonify([{"nombre": n, "color": c} for n, c in SALSAS.items()])


@app.route("/api/buscar")
@login_requerido
def api_buscar():
    texto = request.args.get("q", "").strip()
    if not texto:
        return jsonify([])
    prod = db.producto_por_codigo_barras(texto)
    if prod and prod["activo"]:
        return jsonify([prod])
    return jsonify([p for p in db.buscar_productos_por_texto(texto) if p["activo"]][:8])


# ---------------------------------------------------------------------------
# API — pedidos
# ---------------------------------------------------------------------------
@app.route("/api/pedidos", methods=["GET"])
@login_requerido
def api_listar_pedidos():
    canal = request.args.get("canal")
    estado = request.args.get("estado")
    pedidos_ = db.listar_pedidos(canal=canal, estado=estado, limite=200)
    return jsonify([db.obtener_pedido(p["id"]) for p in pedidos_])


@app.route("/api/pedidos/<int:pedido_id>", methods=["GET"])
@login_requerido
def api_obtener_pedido(pedido_id):
    pedido = db.obtener_pedido(pedido_id)
    if not pedido:
        return jsonify({"error": "No existe"}), 404
    return jsonify(pedido)


@app.route("/api/pedidos", methods=["POST"])
@login_requerido
def api_crear_pedido():
    datos = request.get_json(force=True)
    try:
        mesa_id = datos.get("mesa_id")
        pagado = not mesa_id  # con mesa: se cobra después; sin mesa: mostrador, se cobra ya
        pedido_id = db.crear_pedido(
            canal="local",
            items=datos["items"],
            cliente_nombre=datos.get("cliente_nombre"),
            notas=datos.get("notas"),
            mesa_id=mesa_id,
            pagado=pagado,
            metodo_pago=datos.get("metodo_pago") if pagado else None,
            propina=datos.get("propina", 0) if pagado else 0,
            descuento=datos.get("descuento", 0) if pagado else 0,
        )
    except (ValueError, KeyError) as e:
        return jsonify({"error": str(e)}), 400

    if mesa_id:
        db.ocupar_mesa(mesa_id, pedido_id)

    pedido = db.obtener_pedido(pedido_id)
    from integrations.printer_integration import impresora_pos
    impresora_pos.imprimir_comanda_cocina(pedido)
    if pagado:
        impresora_pos.imprimir_ticket_cliente(pedido)
    return jsonify(pedido), 201


@app.route("/api/pedidos/<int:pedido_id>/avanzar", methods=["POST"])
@login_requerido
def api_avanzar_pedido(pedido_id):
    siguiente = {"nuevo": "en_preparacion", "en_preparacion": "listo", "listo": "entregado"}
    pedido = db.obtener_pedido(pedido_id)
    if not pedido or pedido["estado"] not in siguiente:
        return jsonify({"error": "No se puede avanzar este pedido"}), 400
    db.actualizar_estado_pedido(pedido_id, siguiente[pedido["estado"]])
    return jsonify(db.obtener_pedido(pedido_id))


@app.route("/api/pedidos/<int:pedido_id>/cancelar", methods=["POST"])
@login_requerido
def api_cancelar_pedido(pedido_id):
    db.actualizar_estado_pedido(pedido_id, "cancelado")
    return jsonify(db.obtener_pedido(pedido_id))


@app.route("/api/pedidos/<int:pedido_id>/devolver", methods=["POST"])
@login_requerido
def api_devolver_pedido(pedido_id):
    motivo = (request.get_json(force=True) or {}).get("motivo", "").strip()
    if not motivo:
        return jsonify({"error": "Falta el motivo de la devolución"}), 400
    db.marcar_devuelto(pedido_id, motivo)
    return jsonify(db.obtener_pedido(pedido_id))


@app.route("/api/pedidos/<int:pedido_id>/reimprimir", methods=["POST"])
@login_requerido
def api_reimprimir(pedido_id):
    from integrations.printer_integration import impresora_pos
    pedido = db.obtener_pedido(pedido_id)
    if not pedido:
        return jsonify({"error": "No existe"}), 404
    impresora_pos.imprimir_ticket_cliente(pedido)
    impresora_pos.imprimir_comanda_cocina(pedido)
    return jsonify({"status": "ok"})


# ---------------------------------------------------------------------------
# API — mesas
# ---------------------------------------------------------------------------
@app.route("/api/mesas", methods=["GET"])
@login_requerido
def api_listar_mesas():
    return jsonify(db.listar_mesas())


@app.route("/api/mesas", methods=["POST"])
def api_crear_mesa():
    err = _requiere_admin()
    if err:
        return err
    datos = request.get_json(force=True)
    if not datos.get("nombre"):
        return jsonify({"error": "Falta el nombre de la mesa"}), 400
    mesa_id = db.crear_mesa(datos["nombre"], datos.get("zona") or "Salón")
    return jsonify(db.mesa_por_id(mesa_id)), 201


@app.route("/api/mesas/<int:mesa_id>", methods=["DELETE"])
def api_eliminar_mesa(mesa_id):
    err = _requiere_admin()
    if err:
        return err
    try:
        db.eliminar_mesa(mesa_id)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"status": "ok"})


@app.route("/api/mesas/<int:mesa_id>/cambiar", methods=["POST"])
@login_requerido
def api_cambiar_mesa(mesa_id):
    datos = request.get_json(force=True)
    try:
        db.cambiar_mesa(datos["pedido_id"], mesa_id)
    except (ValueError, KeyError) as e:
        return jsonify({"error": str(e)}), 400
    return jsonify(db.mesa_por_id(mesa_id))


@app.route("/api/mesas/<int:mesa_id>/pedir-cuenta", methods=["POST"])
@login_requerido
def api_pedir_cuenta(mesa_id):
    db.marcar_mesa_por_cobrar(mesa_id)
    return jsonify(db.mesa_por_id(mesa_id))


@app.route("/api/mesas/<int:mesa_id>/cobrar", methods=["POST"])
@login_requerido
def api_cobrar_mesa(mesa_id):
    datos = request.get_json(force=True)
    mesa = db.mesa_por_id(mesa_id)
    if not mesa or not mesa["pedido_id"]:
        return jsonify({"error": "Esta mesa no tiene un pedido activo"}), 400
    pedido = db.cobrar_pedido(
        mesa["pedido_id"], metodo_pago=datos.get("metodo_pago", "Efectivo"),
        propina=datos.get("propina", 0), descuento=datos.get("descuento", 0),
    )
    from integrations.printer_integration import impresora_pos
    impresora_pos.imprimir_ticket_cliente(pedido)
    return jsonify(pedido)


# ---------------------------------------------------------------------------
# API — usuarios (solo administrador)
# ---------------------------------------------------------------------------
@app.route("/api/usuarios_lista")
def api_listar_usuarios():
    err = _requiere_admin()
    if err:
        return err
    return jsonify(db.listar_usuarios())


@app.route("/api/usuarios", methods=["POST"])
def api_crear_usuario():
    err = _requiere_admin()
    if err:
        return err
    datos = request.get_json(force=True)
    email = (datos.get("email") or "").strip()
    if not email or "@" not in email:
        return jsonify({"error": "Correo inválido"}), 400
    try:
        usuario_id = db.crear_usuario(email, rol=datos.get("rol", "empleado"))
    except Exception as e:
        return jsonify({"error": f"No se pudo crear (¿ya existe?): {e}"}), 400
    return jsonify({"id": usuario_id}), 201


@app.route("/api/usuarios/<int:usuario_id>", methods=["POST"])
def api_actualizar_usuario(usuario_id):
    err = _requiere_admin()
    if err:
        return err
    datos = request.get_json(force=True)
    try:
        db.actualizar_usuario(usuario_id, **datos)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"status": "ok"})


@app.route("/api/usuarios/<int:usuario_id>", methods=["DELETE"])
def api_eliminar_usuario(usuario_id):
    err = _requiere_admin()
    if err:
        return err
    if usuario_actual()["email"] == next((u["email"] for u in db.listar_usuarios() if u["id"] == usuario_id), None):
        return jsonify({"error": "No puedes eliminarte a ti mismo"}), 400
    db.eliminar_usuario(usuario_id)
    return jsonify({"status": "ok"})


# ---------------------------------------------------------------------------
# API — inventario (solo administrador)
# ---------------------------------------------------------------------------
@app.route("/api/inventario/productos")
def api_inventario_productos():
    err = _requiere_admin()
    if err:
        return err
    return jsonify(db.listar_productos(solo_activos=False))


@app.route("/api/inventario/productos", methods=["POST"])
def api_inventario_crear_producto():
    err = _requiere_admin()
    if err:
        return err
    d = request.get_json(force=True)
    if not d.get("nombre") or not d.get("categoria_id") or d.get("precio") is None:
        return jsonify({"error": "Falta categoría, nombre o precio"}), 400
    try:
        producto_id = db.crear_producto(
            d["categoria_id"], d["nombre"], d.get("descripcion", ""), int(d["precio"]),
            int(d.get("piezas_alitas") or 0), d.get("codigo_barras") or None,
        )
    except Exception as e:
        return jsonify({"error": f"No se pudo crear (¿código repetido?): {e}"}), 400
    return jsonify(db.producto_por_id(producto_id)), 201


@app.route("/api/inventario/productos/<int:producto_id>", methods=["POST"])
def api_inventario_actualizar_producto(producto_id):
    err = _requiere_admin()
    if err:
        return err
    db.actualizar_producto(producto_id, **request.get_json(force=True))
    return jsonify(db.producto_por_id(producto_id))


@app.route("/api/inventario/productos/<int:producto_id>/stock", methods=["POST"])
def api_inventario_ajustar_stock(producto_id):
    err = _requiere_admin()
    if err:
        return err
    delta = (request.get_json(force=True) or {}).get("delta", 0)
    db.ajustar_existencias(producto_id, int(delta))
    return jsonify(db.producto_por_id(producto_id))


@app.route("/api/inventario/enviar-whatsapp", methods=["POST"])
def api_inventario_enviar_whatsapp():
    err = _requiere_admin()
    if err:
        return err
    from integrations.whatsapp_notificaciones import enviar_reporte_inventario
    telefono = (request.get_json(silent=True) or {}).get("telefono")
    exito, texto, detalle = enviar_reporte_inventario(telefono)
    return jsonify({"exito": exito, "detalle": detalle, "vista_previa": texto})


# ---------------------------------------------------------------------------
# API — reportes y cuadre de caja (solo administrador)
# ---------------------------------------------------------------------------
@app.route("/api/reportes/resumen")
def api_reportes_resumen():
    err = _requiere_admin()
    if err:
        return err
    return jsonify({
        "hoy": db.resumen_ventas_dia(),
        "ultimos_7_dias": db.ventas_ultimos_n_dias(7),
        "mas_vendidos": db.productos_mas_vendidos(6),
    })


@app.route("/api/cuadre/pagos")
def api_cuadre_pagos():
    err = _requiere_admin()
    if err:
        return err
    return jsonify(db.resumen_pagos_dia())


@app.route("/api/cuadre/cierres", methods=["GET"])
def api_cuadre_listar():
    err = _requiere_admin()
    if err:
        return err
    return jsonify(db.listar_cierres_caja())


@app.route("/api/cuadre/cierres", methods=["POST"])
def api_cuadre_registrar():
    err = _requiere_admin()
    if err:
        return err
    from datetime import datetime
    d = request.get_json(force=True)
    resultado = db.registrar_cierre_caja(
        fecha=datetime.now().strftime("%Y-%m-%d"),
        fondo_inicial=int(d.get("fondo_inicial") or 0),
        efectivo_contado=int(d.get("efectivo_contado") or 0),
        notas=d.get("notas"),
    )
    return jsonify(resultado)


# ---------------------------------------------------------------------------
# API — resumen para Inicio (recarga parcial sin refrescar toda la página)
# ---------------------------------------------------------------------------
@app.route("/api/resumen")
@login_requerido
def api_resumen():
    mesas_ = db.listar_mesas()
    pendientes = [p for p in db.listar_pedidos(limite=200) if p["estado"] in ("nuevo", "en_preparacion", "listo")]
    resumen = db.resumen_ventas_dia()
    return jsonify({
        "mesas_libres": sum(1 for m in mesas_ if m["estado"] == "libre"),
        "mesas_total": len(mesas_),
        "pedidos_pendientes": len(pendientes),
        "ventas_hoy": resumen["total"],
    })


# ---------------------------------------------------------------------------
# Webhook de WhatsApp (Meta Cloud API) — antes vivía en whatsapp_server.py
# como proceso aparte; ahora es parte del mismo servidor web, así que solo
# hay UNA cosa corriendo. Sigue leyendo/escribiendo la misma base de datos.
# ---------------------------------------------------------------------------
@app.route("/webhook", methods=["GET"])
def whatsapp_verificar():
    modo = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if modo == "subscribe" and token == config.WHATSAPP_VERIFY_TOKEN:
        return challenge, 200
    return "Token de verificación inválido", 403


@app.route("/webhook", methods=["POST"])
def whatsapp_recibir():
    from integrations.whatsapp_ai import procesar_pedido_whatsapp
    from integrations.whatsapp_notificaciones import enviar_mensaje_whatsapp
    from integrations.printer_integration import impresora_pos

    payload = request.get_json(silent=True) or {}
    try:
        cambios = payload["entry"][0]["changes"][0]["value"]
        mensajes = cambios.get("messages", [])
        if not mensajes:
            return jsonify({"status": "sin mensajes de texto, ignorado"}), 200
        mensaje = mensajes[0]
        telefono = mensaje["from"]
        texto = mensaje.get("text", {}).get("body", "")
        nombre = cambios.get("contacts", [{}])[0].get("profile", {}).get("name")
    except (KeyError, IndexError):
        return jsonify({"status": "payload no reconocido, ignorado"}), 200

    if not texto:
        return jsonify({"status": "mensaje sin texto (imagen/audio), ignorado"}), 200

    pedido, respuesta = procesar_pedido_whatsapp(telefono, texto, nombre_cliente=nombre)
    enviar_mensaje_whatsapp(telefono, respuesta)
    if pedido:
        impresora_pos.imprimir_comanda_cocina(pedido)
    return jsonify({"status": "ok"}), 200


# ---------------------------------------------------------------------------
# Pantalla de Cocina (KDS) — antes era kds_server.py aparte; ahora vive aquí
# mismo. Sin login a propósito: es una pantalla compartida en la cocina,
# no una cuenta de una persona — igual que antes.
# ---------------------------------------------------------------------------
ESTADOS_COCINA = ("nuevo", "en_preparacion", "listo")
SIGUIENTE_COCINA = {"nuevo": "en_preparacion", "en_preparacion": "listo", "listo": "entregado"}


@app.route("/cocina")
def cocina():
    from flask import send_from_directory
    from pathlib import Path
    return send_from_directory(Path(__file__).resolve().parent / "kds", "index.html")


@app.route("/api/cocina/pedidos")
def api_cocina_pedidos():
    from datetime import datetime
    pedidos_ = [p for p in db.listar_pedidos(limite=200) if p["estado"] in ESTADOS_COCINA]
    pedidos_.sort(key=lambda p: p["fecha_hora"])
    resultado = []
    for p in pedidos_:
        detalle = db.obtener_pedido(p["id"])
        items = []
        for it in detalle["items"]:
            salsas = [{"salsa": s["salsa"], "piezas": s.get("piezas"), "color": SALSAS.get(s["salsa"], "#332424")}
                      for s in it["salsas"]]
            items.append({"cantidad": it["cantidad"], "producto_nombre": it["producto_nombre"],
                          "salsas": salsas, "presentacion": it.get("presentacion"), "notas": it.get("notas") or ""})
        resultado.append({
            "id": detalle["id"], "canal": detalle["canal"], "mesa_nombre": detalle.get("mesa_nombre"),
            "fecha_hora": detalle["fecha_hora"], "estado": detalle["estado"],
            "notas": detalle.get("notas") or "", "items": items,
        })
    return jsonify({"servidor_hora": datetime.now().isoformat(timespec="seconds"), "pedidos": resultado})


@app.route("/api/cocina/pedidos/<int:pedido_id>/avanzar", methods=["POST"])
def api_cocina_avanzar(pedido_id):
    pedido = db.obtener_pedido(pedido_id)
    if not pedido:
        return jsonify({"error": "Pedido no existe"}), 404
    siguiente = SIGUIENTE_COCINA.get(pedido["estado"])
    if not siguiente:
        return jsonify({"error": f"No se puede avanzar desde '{pedido['estado']}'"}), 400
    db.actualizar_estado_pedido(pedido_id, siguiente)
    return jsonify({"id": pedido_id, "estado": siguiente})


if __name__ == "__main__":
    db.init_db()
    db.asegurar_admins_iniciales(config.ADMIN_EMAILS_INICIALES)
    print(f"Alitas Mix (web) en http://localhost:{config.WEBAPP_PORT}")
    if not google_configurado():
        print("⚠ Falta GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET en tu .env — /login lo va a avisar.")
    if not config.ADMIN_EMAILS_INICIALES:
        print("⚠ ADMIN_EMAILS_INICIALES vacío — agrega tu correo ahí para poder entrar la primera vez.")
    app.run(host="0.0.0.0", port=config.WEBAPP_PORT, debug=False)
