"""
IA para tomar pedidos de WhatsApp y montarlos al POS.

Flujo:
  mensaje del cliente (texto libre, como habla la gente)
        -> Claude interpreta usando el menú REAL de la base de datos
        -> este módulo valida cada producto/salsa contra la base de datos
           (la IA nunca inventa un precio: siempre se usa el de la BD)
        -> si falta algo importante (dirección, o quedó ambiguo qué
           pidió), se le responde al cliente pidiendo esa aclaración
        -> si el pedido queda completo, se crea directo en la tabla
           `pedidos` con canal='whatsapp' — el mismo lugar donde caen
           los pedidos de mostrador y de Rappi.

Diseño clave: la IA solo entiende lenguaje natural. El catálogo, los
precios y las reglas de negocio (cuántas salsas caben en cada combo)
siempre se validan contra `database.py`, nunca contra lo que "dijo" el
modelo. Así un typo o una alucinación del modelo nunca termina siendo un
precio equivocado en un pedido real.
"""

import json
import re

import config
import database as db

try:
    from anthropic import Anthropic
    _ANTHROPIC_DISPONIBLE = True
except ImportError:
    _ANTHROPIC_DISPONIBLE = False

# Historial corto por número de teléfono, para poder resolver pedidos en
# varios mensajes ("Quiero un combo 9" / "BBQ y miel mostaza" / "Cra 45...").
# En memoria: se pierde si se reinicia el servidor. Para producción real
# conviene pasar esto a una tabla o a Redis.
_conversaciones = {}
_MAX_TURNOS_HISTORIAL = 8


def _cliente_anthropic():
    if not _ANTHROPIC_DISPONIBLE:
        raise RuntimeError(
            "El paquete 'anthropic' no está instalado. Corre: pip install anthropic"
        )
    if not config.ANTHROPIC_API_KEY:
        raise RuntimeError(
            "Falta ANTHROPIC_API_KEY. Configúrala como variable de entorno "
            "(ver las instrucciones en config.py)."
        )
    return Anthropic(api_key=config.ANTHROPIC_API_KEY)


def _construir_prompt_sistema():
    productos = db.listar_productos()
    salsas = [s["nombre"] for s in db.listar_salsas()]

    lineas_menu = []
    categoria_actual = None
    for p in productos:
        cat = db.producto_por_id(p["id"])  # noqa (mantiene lectura simple)
        if p["categoria_id"] != categoria_actual:
            categoria_actual = p["categoria_id"]
        piezas = f", {p['piezas_alitas']} alitas" if p["piezas_alitas"] else ""
        n_salsas = db.salsas_permitidas(p["piezas_alitas"])
        salsas_txt = f", incluye {n_salsas} salsa(s) a elegir" if n_salsas else ""
        lineas_menu.append(
            f"- {p['nombre']}: ${p['precio']:,} COP{piezas}{salsas_txt}. {p['descripcion']}"
        )

    menu_txt = "\n".join(lineas_menu)
    salsas_txt = ", ".join(salsas)

    return f"""Eres el asistente de pedidos por WhatsApp de Alitas Mix, un restaurante
de alitas de pollo en Colombia. Hablas como una persona colombiana real
que atiende domicilios: cálida, breve, sin formalismos ni emojis en exceso.

MENÚ DISPONIBLE (son los ÚNICOS productos que existen — nunca inventes otros):
{menu_txt}

SALSAS DISPONIBLES: {salsas_txt}
"Mix" significa que en un mismo combo el cliente puede combinar varias
salsas distintas, hasta el número indicado en cada producto.

TU TRABAJO en cada mensaje del cliente:
1. Identificar qué producto(s) del menú quiere y la cantidad.
2. Para las salsas: si el cliente reparte piezas explícitamente ("6 bbq y
   6 búfalo", "la mitad bbq y la mitad picante"), usa esos números exactos
   en "piezas". Si solo dice los nombres sin repartir, deja "piezas": null
   y el sistema las reparte parejo automáticamente. No superes el número
   de salsas distintas que permite cada producto.
3. Preguntar si las quiere bañadas en la salsa o la salsa aparte
   ("presentacion": "bañadas" o "aparte" — si no lo menciona, usa "bañadas").
4. Conseguir la dirección de entrega y, si la menciona, el método de pago.
5. Si algo es ambiguo o falta (producto que no existe, dirección, qué
   salsas), NO inventes: pide esa aclaración puntual en "pregunta_para_cliente".
6. Cuando ya tengas producto(s), cantidad, salsas y dirección, marca
   "listo_para_confirmar": true.

Responde SIEMPRE con un único bloque JSON válido, sin texto antes ni
después, sin backticks de markdown, con exactamente esta forma:

{{
  "listo_para_confirmar": true o false,
  "items": [
    {{"producto_nombre": "nombre EXACTO tal como aparece en el menú", "cantidad": 1,
      "salsas": [{{"nombre": "BBQ", "piezas": null}}], "presentacion": "bañadas", "notas": ""}}
  ],
  "direccion": "string o null",
  "metodo_pago": "string o null",
  "notas_generales": "string o null",
  "pregunta_para_cliente": "string o null (solo si falta algo)",
  "respuesta_para_cliente": "el mensaje de WhatsApp que se le responde al cliente ahora mismo"
}}"""


def _extraer_json(texto):
    texto = texto.strip()
    texto = re.sub(r"^```(json)?|```$", "", texto, flags=re.MULTILINE).strip()
    return json.loads(texto)


def _repartir_piezas(nombres, total_piezas):
    if not nombres:
        return []
    base = total_piezas // len(nombres)
    resto = total_piezas % len(nombres)
    return [
        {"salsa": nombre, "piezas": base + (1 if i < resto else 0)}
        for i, nombre in enumerate(nombres)
    ]


def _validar_y_enriquecer(datos):
    """Nunca confía en nombres/precios/repartos que 'dijo' el modelo: cruza
    cada item contra la base de datos real. Si un producto o una salsa no
    calzan, el pedido se marca como no listo y se pide aclarar. Si el
    reparto de piezas que dio el modelo no suma exacto, se recalcula un
    reparto parejo — nunca se manda a cocina un reparto que no cuadra."""
    items_validos = []
    problema = None

    for item in datos.get("items", []):
        coincidencias = db.buscar_productos_por_texto(item.get("producto_nombre", ""))
        if not coincidencias:
            problema = f"No encontré '{item.get('producto_nombre')}' en el menú."
            continue
        producto = coincidencias[0]

        salsas_validas_nombres = {s["nombre"] for s in db.listar_salsas()}
        salsas_pedidas = item.get("salsas", []) or []
        nombres_ok = []
        for s in salsas_pedidas:
            nombre = s.get("nombre") if isinstance(s, dict) else s
            if nombre in salsas_validas_nombres and nombre not in nombres_ok:
                nombres_ok.append(nombre)
        limite = db.salsas_permitidas(producto["piezas_alitas"])
        if limite and len(nombres_ok) > limite:
            nombres_ok = nombres_ok[:limite]

        salsas_final = []
        if nombres_ok:
            piezas_dadas = []
            for nombre in nombres_ok:
                fila = next((s for s in salsas_pedidas
                             if (s.get("nombre") if isinstance(s, dict) else s) == nombre), {})
                piezas_dadas.append(fila.get("piezas") if isinstance(fila, dict) else None)
            suma_dada = sum(p for p in piezas_dadas if isinstance(p, int))
            if all(isinstance(p, int) and p > 0 for p in piezas_dadas) and suma_dada == producto["piezas_alitas"]:
                salsas_final = [{"salsa": n, "piezas": p} for n, p in zip(nombres_ok, piezas_dadas)]
            else:
                salsas_final = _repartir_piezas(nombres_ok, producto["piezas_alitas"])

        presentacion = item.get("presentacion") if item.get("presentacion") in ("bañadas", "aparte") else "bañadas"

        items_validos.append({
            "producto_id": producto["id"],
            "producto_nombre": producto["nombre"],
            "cantidad": max(1, int(item.get("cantidad", 1))),
            "salsas": salsas_final,
            "presentacion": presentacion if producto["piezas_alitas"] else None,
            "notas": item.get("notas", "") or "",
            "precio_unitario": producto["precio"],  # SIEMPRE de la BD, nunca del modelo
        })

    return items_validos, problema


def interpretar_mensaje(telefono, texto_cliente):
    """Interpreta un mensaje (con memoria corta de la conversación) y
    devuelve un dict validado, listo para mostrar en la UI o crear el
    pedido. No escribe nada en la base de datos todavía."""
    historial = _conversaciones.setdefault(telefono, [])
    historial.append({"role": "user", "content": texto_cliente})

    client = _cliente_anthropic()
    respuesta = client.messages.create(
        model=config.ANTHROPIC_MODEL,
        max_tokens=1024,
        system=_construir_prompt_sistema(),
        messages=historial[-_MAX_TURNOS_HISTORIAL:],
    )
    texto_respuesta = respuesta.content[0].text
    historial.append({"role": "assistant", "content": texto_respuesta})

    datos = _extraer_json(texto_respuesta)
    items_validos, problema = _validar_y_enriquecer(datos)

    listo = bool(datos.get("listo_para_confirmar")) and bool(items_validos) and not problema
    if problema:
        datos["pregunta_para_cliente"] = problema
        datos["respuesta_para_cliente"] = problema + " ¿Me confirmas el producto?"

    return {
        "listo_para_confirmar": listo and bool(datos.get("direccion")),
        "items": items_validos,
        "direccion": datos.get("direccion"),
        "metodo_pago": datos.get("metodo_pago"),
        "notas_generales": datos.get("notas_generales"),
        "respuesta_para_cliente": datos.get("respuesta_para_cliente", "¿Me confirmas tu pedido, por favor?"),
    }


def procesar_pedido_whatsapp(telefono, texto_cliente, nombre_cliente=None):
    """Punto de entrada de alto nivel: interpreta y, si el pedido quedó
    completo, lo crea en el POS. Devuelve (pedido_o_None, mensaje_para_whatsapp)."""
    resultado = interpretar_mensaje(telefono, texto_cliente)

    if not resultado["listo_para_confirmar"]:
        return None, resultado["respuesta_para_cliente"]

    pedido_id = db.crear_pedido(
        canal="whatsapp",
        items=[
            {"producto_id": it["producto_id"], "cantidad": it["cantidad"],
             "salsas": it["salsas"], "presentacion": it["presentacion"], "notas": it["notas"]}
            for it in resultado["items"]
        ],
        cliente_nombre=nombre_cliente,
        cliente_telefono=telefono,
        direccion=resultado["direccion"],
        metodo_pago=resultado.get("metodo_pago") or "Por confirmar",
        notas=resultado.get("notas_generales"),
    )
    _conversaciones.pop(telefono, None)  # pedido cerrado, limpiar contexto
    pedido = db.obtener_pedido(pedido_id)

    total_fmt = f"${pedido['total']:,}"
    confirmacion = (
        f"¡Listo! Tu pedido #{pedido_id} quedó confirmado por {total_fmt}. "
        f"Ya lo enviamos a cocina 🐔🔥"
    )
    return pedido, confirmacion
