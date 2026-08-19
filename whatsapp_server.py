"""
Servidor de WhatsApp para Alitas Mix.

Este proceso es el que de verdad habla con Meta (WhatsApp Cloud API). Se
ejecuta aparte de la app de escritorio — normalmente en una máquina o
servicio con una URL pública, porque Meta necesita poder "tocarle la
puerta" (POST) a tu webhook cuando llega un mensaje.

Requisitos antes de que esto funcione con clientes reales:
  1. Una cuenta de Meta Business + WhatsApp Business Account (WABA)
     verificada, con un número de teléfono conectado.
  2. Las variables de entorno WHATSAPP_TOKEN, WHATSAPP_PHONE_ID y
     ANTHROPIC_API_KEY configuradas (ver config.py).
  3. Una URL pública para este servidor. Para probar en tu computador,
     la forma más rápida es exponer el puerto 5000 con ngrok:
         ngrok http 5000
     y registrar la URL que te da (https://xxxx.ngrok.app/webhook) como
     webhook en la configuración de tu app de Meta for Developers.

Mientras tanto, para probar la IA sin nada de esto, usa la pestaña
"WhatsApp IA" dentro de la app de escritorio (views/whatsapp_view.py):
usa exactamente la misma función `procesar_pedido_whatsapp`.
"""

from flask import Flask, request, jsonify

import config
from integrations.whatsapp_ai import procesar_pedido_whatsapp
from integrations.whatsapp_notificaciones import enviar_mensaje_whatsapp
from integrations.printer_integration import impresora_pos

app = Flask(__name__)


@app.route("/webhook", methods=["GET"])
def verificar_webhook():
    """Meta llama esto una sola vez, al momento de configurar el webhook,
    para confirmar que el servidor es tuyo."""
    modo = request.args.get("hub.mode")
    token = request.args.get("hub.verify_token")
    challenge = request.args.get("hub.challenge")
    if modo == "subscribe" and token == config.WHATSAPP_VERIFY_TOKEN:
        return challenge, 200
    return "Token de verificación inválido", 403


@app.route("/webhook", methods=["POST"])
def recibir_mensaje():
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
        # El pedido ya quedó montado en el POS — se manda derecho a cocina.
        impresora_pos.imprimir_comanda_cocina(pedido)
        print(f"[WhatsApp] Pedido #{pedido['id']} creado y enviado a cocina.")

    return jsonify({"status": "ok"}), 200


@app.route("/", methods=["GET"])
def salud():
    return jsonify({"servicio": "Alitas Mix - servidor de WhatsApp", "estado": "activo"})


if __name__ == "__main__":
    print(f"Servidor de WhatsApp escuchando en http://localhost:{config.WHATSAPP_SERVER_PORT}/webhook")
    if not config.WHATSAPP_TOKEN:
        print("⚠ WHATSAPP_TOKEN no configurado — las respuestas solo se mostrarán en esta consola.")
    if not config.ANTHROPIC_API_KEY:
        print("⚠ ANTHROPIC_API_KEY no configurado — la IA no podrá interpretar mensajes todavía.")
    app.run(host="0.0.0.0", port=config.WHATSAPP_SERVER_PORT)
