"""
Sistema de diseño de Alitas Mix POS — rojo y negro, negro predominante.

La idea: esto no debía verse como un POS genérico de plantilla (blanco,
azul corporativo, ícono de carrito). Alitas Mix vive de las salsas, así
que la identidad completa gira en torno a ellas: cada salsa tiene su
propio color y ese "chip" de color aparece igual en el menú, en el
carrito, en el pedido que llega por WhatsApp/Rappi y en el ticket
impreso. Es el hilo visual que conecta todo el sistema.

Base casi negra de verdad (no el carbón cálido de antes), con un solo
acento: un rojo directo que se usa SOLO donde importa (cobrar, enviar,
alertas, urgencia) — para que cuando algo se ponga rojo en pantalla,
signifique algo, no sea decoración. Los colores de las salsas y de
estado de mesa (verde/amarillo/rojo) se mantienen tal cual: son
información, no marca, y cambiarlos le quitaría lectura rápida al
mesero.
"""

# ---------------------------------------------------------------------------
# Paleta base (negro dominante + rojo como único acento de marca)
# ---------------------------------------------------------------------------
COLOR = {
    "bg": "#0A0808",  # negro casi puro — dominante
    "surface": "#161010",  # tarjetas, paneles
    "surface_alta": "#221818",  # hover / elementos elevados
    "borde": "#332424",
    "texto": "#F5EDEB",  # blanco cálido, no gris frío
    "texto_secundario": "#B3A19D",
    "texto_apagado": "#6E5F5C",
    # Marca — un solo rojo, usado con intención
    "primario": "#E4121C",  # rojo directo — CTA principales (Cobrar, Enviar)
    "primario_hover": "#B60E16",
    "secundario": "#F5EDEB",  # precios en blanco cálido: el rojo no se diluye
    # Estado (se mantienen reconocibles: verde=ok, amarillo=atención, rojo=alerta)
    "exito": "#3FA55A",
    "advertencia": "#E0A526",
    "peligro": "#E4121C",
    "info": "#3B82A6",
    # Canales de pedido (para distinguir origen de un vistazo)
    "canal_local": "#B3A19D",
    "canal_rappi": "#FF441F",  # naranja Rappi (color real de la marca)
    "canal_whatsapp": "#25D366",  # verde WhatsApp (color real de la marca)
    # Estado de mesa (mismo código de colores que usan otros POS de
    # restaurante en Colombia: verde=libre, rojo=ocupada, amarillo=por cobrar)
    "mesa_libre": "#3FA55A",
    "mesa_ocupada": "#E4121C",
    "mesa_por_cobrar": "#E0A526",
}

# ---------------------------------------------------------------------------
# Salsas — el elemento firma del sistema. Mismo color en todas partes.
# Estos NO se tocan con el rediseño: son información (qué salsa es),
# no marca, y hace falta que seis salsas se distingan entre sí de un
# vistazo — meterlas todas en rojo/negro las volvería ilegibles.
# ---------------------------------------------------------------------------
SALSAS = {
    "BBQ": "#7A4419",
    "Búfalo": "#D6331B",
    "Miel Mostaza": "#E0A526",
    "Mango Habanero": "#F2790C",
    "Maracuyá": "#E8C547",
    "Parmesano Ranch": "#D9CBA8",
    "Teriyaki": "#5C3A1E",
    "Original (apanada)": "#C9A876",
}


def color_texto_sobre(hex_fondo: str) -> str:
    """Devuelve negro o blanco cálido según el contraste del fondo, para
    que el texto de un chip de salsa siempre se lea bien."""
    hex_fondo = hex_fondo.lstrip("#")
    r, g, b = (int(hex_fondo[i:i + 2], 16) for i in (0, 2, 4))
    luminancia = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    return "#0A0808" if luminancia > 0.6 else "#F5EDEB"


# ---------------------------------------------------------------------------
# Tipografía — tres roles, todos nativos de Windows (no requieren instalar
# nada extra en el computador del local).
# ---------------------------------------------------------------------------
FUENTE = {
    "display": "Bahnschrift SemiBold",  # títulos, nombres de producto
    "display_size_xl": 28,
    "display_size_l": 20,
    "cuerpo": "Segoe UI",  # botones, listas, texto general
    "cuerpo_size": 14,
    "cuerpo_size_s": 12,
    "numeros": "Consolas",  # precios y totales — textura de "cinta de caja"
    "numeros_size": 16,
    "numeros_size_xl": 26,
}

RADIO_ESQUINA = 10  # corner_radius estándar de la app (tarjetas, botones)
