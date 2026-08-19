"""
Mensajes SALIENTES de WhatsApp — compartido entre whatsapp_server.py
(responde a clientes) y la app de escritorio (manda el inventario).

Importante: mandar un mensaje es solo una petición HTTP a la API de
Meta — NO hace falta que whatsapp_server.py esté corriendo para poder
enviar. Por eso esta función vive aparte: la app de escritorio la usa
directo, sin depender de que el servidor del webhook esté prendido.
"""

from datetime import datetime

import requests

import config
import database as db


def enviar_mensaje_whatsapp(telefono, texto):
    """Envía un mensaje de texto por WhatsApp Cloud API. Sin credenciales
    configuradas, no truena: solo lo muestra en consola (modo simulación),
    igual que el resto de integraciones de este proyecto."""
    if not telefono:
        print("[WhatsApp] Falta el número de destino — no se envió nada.")
        return False, "Falta configurar el número de destino."
    if not config.WHATSAPP_TOKEN or not config.WHATSAPP_PHONE_ID:
        print(f"[WhatsApp] (sin credenciales configuradas) le habría enviado a {telefono}:\n{texto}")
        return False, "Faltan WHATSAPP_TOKEN / WHATSAPP_PHONE_ID en tu .env — se mostró en consola en su lugar."

    url = f"https://graph.facebook.com/{config.WHATSAPP_API_VERSION}/{config.WHATSAPP_PHONE_ID}/messages"
    headers = {"Authorization": f"Bearer {config.WHATSAPP_TOKEN}"}
    payload = {
        "messaging_product": "whatsapp",
        "to": telefono,
        "type": "text",
        "text": {"body": texto},
    }
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=10)
        resp.raise_for_status()
        return True, "Enviado."
    except Exception as e:
        print(f"[WhatsApp] Error enviando a {telefono}: {e}")
        return False, f"Error enviando: {e}"


def construir_reporte_inventario(categoria_nombre=None):
    """Arma el texto del reporte con todos los productos que SÍ llevan
    control de stock (existencias no es NULL) — típicamente gaseosas y
    otras bebidas, ya que las alitas preparadas no se rastrean por unidad."""
    categorias = {c["id"]: c["nombre"] for c in db.listar_categorias()}
    productos = [p for p in db.listar_productos(solo_activos=False) if p["existencias"] is not None]
    if categoria_nombre:
        productos = [p for p in productos if categorias.get(p["categoria_id"]) == categoria_nombre]

    ahora = datetime.now().strftime("%d/%m/%Y %I:%M %p")
    lineas = [f"📦 *Inventario — Alitas Mix*", ahora, ""]

    if not productos:
        lineas.append("No hay productos con control de stock activado todavía.")
        return "\n".join(lineas)

    bajos = []
    for p in sorted(productos, key=lambda x: x["nombre"]):
        emoji = "⚠️" if p["existencias"] <= 5 else "🥤"
        lineas.append(f"{emoji} {p['nombre']}: {p['existencias']}")
        if p["existencias"] <= 5:
            bajos.append(p["nombre"])

    lineas.append("")
    if bajos:
        lineas.append(f"⚠️ Stock bajo en {len(bajos)}: {', '.join(bajos)} — toca reponer pronto.")
    else:
        lineas.append("✅ Todo por encima del mínimo.")

    return "\n".join(lineas)


def enviar_reporte_inventario(telefono=None, categoria_nombre=None):
    telefono = telefono or config.WHATSAPP_NOTIFICACIONES_NUMERO
    texto = construir_reporte_inventario(categoria_nombre)
    exito, detalle = enviar_mensaje_whatsapp(telefono, texto)
    return exito, texto, detalle
