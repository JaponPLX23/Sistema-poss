"""
Configuración central de Alitas Mix POS.

Nada de esto se sube a internet por su cuenta: son solo valores que el
resto del programa lee. Las claves NUNCA se escriben aquí directamente;
se leen de variables de entorno para que puedas compartir este proyecto
(o subirlo a GitHub) sin regalar tus credenciales.

Cómo poner tus claves en Windows (PowerShell), de forma permanente:
    setx ANTHROPIC_API_KEY "sk-ant-xxxxx"
    setx WHATSAPP_TOKEN "EAAxxxxx"
    setx WHATSAPP_PHONE_ID "123456789"
    setx WHATSAPP_VERIFY_TOKEN "alitasmix2026"

Cierra y vuelve a abrir la terminal / PyCharm / VSCode después de setx
para que tome los valores nuevos.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

# Si existe un archivo .env junto a este archivo, lo carga (más cómodo
# que usar setx). Si no existe, no pasa nada — se sigue leyendo de las
# variables de entorno normales del sistema.
load_dotenv(Path(__file__).resolve().parent / ".env")

# ---------------------------------------------------------------------------
# Datos del negocio
# ---------------------------------------------------------------------------
NEGOCIO = {
    "nombre": "Alitas Mix",
    "eslogan": "Tus alitas, a tu manera",
    "nit": "900.000.000-0",
    "direccion": "Cra 51A Mnz 81 - 13, Barrio Nuevo Bosque",
    "ciudad": "Colombia",
    "telefono": "+57 300 000 0000",
    "moneda": "COP",
}

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "alitas_mix.db"

# ---------------------------------------------------------------------------
# IA para pedidos de WhatsApp (Claude vía API de Anthropic)
# ---------------------------------------------------------------------------
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = "claude-sonnet-4-6"

# ---------------------------------------------------------------------------
# Modo administrador — PIN para desbloquear Inventario, Reportes, Cuadre de
# Caja y la organización de Mesas. Los empleados abren la app en modo
# restringido por defecto; con este PIN se pasa a modo administrador.
# ---------------------------------------------------------------------------
ADMIN_PIN = os.environ.get("ADMIN_PIN", "1234")

# ---------------------------------------------------------------------------
# Versión web (webapp.py) — login con Google y roles por cuenta
# ---------------------------------------------------------------------------
# Credenciales OAuth: se crean gratis en https://console.cloud.google.com
#   -> "APIs & Services" -> "Credentials" -> "Create OAuth client ID" ->
#   tipo "Web application" -> en "Authorized redirect URIs" agrega:
#   http://localhost:8080/auth/callback (o tu dominio real + /auth/callback)
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")

# Firma las cookies de sesión — pon cualquier texto largo y aleatorio propio.
FLASK_SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "cambia-esto-por-algo-propio-y-largo")

# La primera vez que alguno de estos correos inicia sesión, se crea
# automáticamente como administrador (para no quedar sin poder entrar).
# Después de eso, los administradores agregan/quitan gente desde la
# pestaña Usuarios — este valor ya no importa.
ADMIN_EMAILS_INICIALES = [
    e.strip() for e in os.environ.get("ADMIN_EMAILS_INICIALES", "").split(",") if e.strip()
]
WEBAPP_PORT = 8080

# ---------------------------------------------------------------------------
# WhatsApp Cloud API (Meta for Developers)
# Requiere: cuenta de Meta Business + WhatsApp Business Account (WABA)
# verificada, con un número de teléfono conectado.
# ---------------------------------------------------------------------------
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN", "")
WHATSAPP_PHONE_ID = os.environ.get("WHATSAPP_PHONE_ID", "")
WHATSAPP_VERIFY_TOKEN = os.environ.get("WHATSAPP_VERIFY_TOKEN", "alitasmix2026")
WHATSAPP_API_VERSION = "v21.0"
WHATSAPP_SERVER_PORT = 5000

# Número al que se manda el reporte de inventario (el del dueño/encargado
# de compras) — formato internacional sin signos, ej "573001234567".
WHATSAPP_NOTIFICACIONES_NUMERO = os.environ.get("WHATSAPP_NOTIFICACIONES_NUMERO", "")

# ---------------------------------------------------------------------------
# Rappi
# Rappi no ofrece una API pública de autoservicio: la integración real se
# habilita cuando el restaurante ya está dado de alta como aliado y Rappi
# entrega credenciales propias. RAPPI_MODO controla cómo se comporta este
# módulo mientras tanto:
#   "simulador" -> genera pedidos de ejemplo para probar el flujo completo
#   "api"       -> usa RAPPI_API_URL / RAPPI_API_KEY reales (cuando existan)
# ---------------------------------------------------------------------------
RAPPI_MODO = os.environ.get("RAPPI_MODO", "simulador")
RAPPI_API_URL = os.environ.get("RAPPI_API_URL", "")
RAPPI_API_KEY = os.environ.get("RAPPI_API_KEY", "")

# ---------------------------------------------------------------------------
# Impresora POS (ESC/POS térmica: USB, red o serial)
# ---------------------------------------------------------------------------
IMPRESORA = {
    # "usb", "red" (network) o "serial". "ninguna" = modo simulación en pantalla.
    "tipo": os.environ.get("IMPRESORA_TIPO", "ninguna"),
    # USB (revisar con `python -m usb.core` o Administrador de dispositivos):
    "usb_vendor_id": 0x04b8,
    "usb_product_id": 0x0202,
    # Red:
    "ip": os.environ.get("IMPRESORA_IP", "192.168.1.50"),
    "puerto": 9100,
    # Serial:
    "puerto_serial": "COM3",
    "baudrate": 9600,
    # Ancho del papel en caracteres (58mm ~32 cols, 80mm ~48 cols)
    "columnas": 32,
}
