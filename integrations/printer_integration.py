"""
Impresora POS (ESC/POS) — tickets de cliente y comandas de cocina.

Compatible con la gran mayoría de impresoras térmicas que se consiguen en
Colombia (Epson TM-T20/T88, Xprinter, POS-58/80 genéricas) porque todas
hablan el mismo protocolo ESC/POS por USB, red o serial.

Si `config.IMPRESORA["tipo"]` es "ninguna" (o si la impresora configurada
no responde), el módulo NO truena la app: cae a "modo simulación" y
muestra en la terminal exactamente lo que habría salido en papel. Así
puedes probar todo el flujo de ventas sin tener el hardware conectado.
"""

from datetime import datetime

import config

try:
    from escpos.printer import Usb, Network, Serial
    ESCPOS_DISPONIBLE = True
except ImportError:
    ESCPOS_DISPONIBLE = False


class ImpresoraPOS:
    def __init__(self):
        self.tipo = config.IMPRESORA["tipo"]
        self._impresora = None

    def _conectar(self):
        """Se conecta de forma perezosa (solo al primer print) y nunca
        lanza una excepción hacia la interfaz: si falla, activa modo
        simulación para que el mesero pueda seguir cobrando."""
        if self._impresora is not None or self.tipo == "ninguna":
            return self._impresora
        if not ESCPOS_DISPONIBLE:
            print("[Impresora] python-escpos no está instalado — modo simulación.")
            self.tipo = "ninguna"
            return None
        try:
            cfg = config.IMPRESORA
            if self.tipo == "usb":
                self._impresora = Usb(cfg["usb_vendor_id"], cfg["usb_product_id"])
            elif self.tipo == "red":
                self._impresora = Network(cfg["ip"], port=cfg["puerto"])
            elif self.tipo == "serial":
                self._impresora = Serial(cfg["puerto_serial"], baudrate=cfg["baudrate"])
        except Exception as e:
            print(f"[Impresora] No se pudo conectar ({e}) — modo simulación.")
            self.tipo = "ninguna"
            self._impresora = None
        return self._impresora

    # -----------------------------------------------------------------
    # Construcción del contenido (texto plano) — separado del envío a la
    # impresora física para poder probarlo sin hardware.
    # -----------------------------------------------------------------
    @staticmethod
    def _linea_precio(nombre, precio, ancho):
        precio_txt = f"${precio:,}"
        espacio = ancho - len(nombre) - len(precio_txt)
        if espacio < 1:
            nombre = nombre[: ancho - len(precio_txt) - 1]
            espacio = 1
        return f"{nombre}{' ' * espacio}{precio_txt}"

    @staticmethod
    def _texto_salsas(salsas):
        """`salsas` es la lista ya decodificada [{'salsa','piezas'}, ...]."""
        partes = []
        for s in salsas or []:
            nombre = s.get("salsa", "")
            piezas = s.get("piezas")
            partes.append(f"{nombre} x{piezas}" if piezas else nombre)
        return ", ".join(partes)

    def texto_ticket_cliente(self, pedido):
        ancho = config.IMPRESORA["columnas"]
        neg = config.NEGOCIO
        L = []
        L.append(neg["nombre"].center(ancho))
        L.append(neg["eslogan"].center(ancho))
        L.append("-" * ancho)
        L.append(f"NIT {neg['nit']}")
        L.append(datetime.now().strftime("%d/%m/%Y %H:%M"))
        L.append(f"Pedido #{pedido['id']} · {pedido['canal'].upper()}")
        if pedido.get("mesa_nombre"):
            L.append(f"Mesa: {pedido['mesa_nombre']}")
        if pedido.get("cliente_nombre"):
            L.append(f"Cliente: {pedido['cliente_nombre']}")
        if pedido.get("direccion"):
            L.append(f"Dir: {pedido['direccion']}")
        L.append("-" * ancho)
        for item in pedido["items"]:
            nombre = f"{item['cantidad']}x {item['producto_nombre']}"
            L.append(self._linea_precio(nombre, item["precio_unitario"] * item["cantidad"], ancho))
            texto_salsas = self._texto_salsas(item.get("salsas"))
            if texto_salsas:
                sufijo = f" ({item['presentacion']})" if item.get("presentacion") else ""
                L.append(f"   Salsas: {texto_salsas}{sufijo}")
            if item.get("notas"):
                L.append(f"   Nota: {item['notas']}")
        L.append("-" * ancho)
        if pedido.get("descuento"):
            L.append(self._linea_precio("Subtotal", pedido["subtotal"], ancho))
            L.append(self._linea_precio("Descuento", -pedido["descuento"], ancho))
        if pedido.get("propina"):
            L.append(self._linea_precio("Propina", pedido["propina"], ancho))
        L.append(self._linea_precio("TOTAL", pedido["total"], ancho))
        if pedido.get("metodo_pago"):
            L.append(f"Pago: {pedido['metodo_pago']}")
        L.append("-" * ancho)
        L.append("¡Gracias por su compra!".center(ancho))
        L.append("Vuelva pronto".center(ancho))
        return "\n".join(L)

    def texto_comanda_cocina(self, pedido):
        """Comanda para cocina: letra grande, SIN precios, con salsas
        bien visibles porque ahí es donde más se equivocan en el afán."""
        ancho = config.IMPRESORA["columnas"]
        L = []
        L.append("*** COCINA ***".center(ancho))
        L.append(f"Pedido #{pedido['id']} - {pedido['canal'].upper()}".center(ancho))
        if pedido.get("mesa_nombre"):
            L.append(f"MESA: {pedido['mesa_nombre']}".center(ancho))
        if not pedido.get("pagado", True):
            L.append("(pendiente por cobrar)".center(ancho))
        L.append(datetime.now().strftime("%H:%M"))
        L.append("=" * ancho)
        for item in pedido["items"]:
            L.append(f"{item['cantidad']}x {item['producto_nombre']}".upper())
            texto_salsas = self._texto_salsas(item.get("salsas"))
            if texto_salsas:
                sufijo = f" - {item['presentacion'].upper()}" if item.get("presentacion") else ""
                L.append(f">> SALSA: {texto_salsas}{sufijo}")
            if item.get("notas"):
                L.append(f">> {item['notas']}")
            L.append("-" * ancho)
        return "\n".join(L)

    # -----------------------------------------------------------------
    # Envío a la impresora física (o a la terminal, en modo simulación)
    # -----------------------------------------------------------------
    def _imprimir_texto(self, texto, cortar=True):
        impresora = self._conectar()
        if impresora is None:
            print("\n" + "=" * 40)
            print("  MODO SIMULACIÓN — esto habría salido impreso:")
            print("=" * 40)
            print(texto)
            print("=" * 40 + "\n")
            return True
        try:
            impresora.text(texto + "\n")
            if cortar:
                impresora.cut()
            return True
        except Exception as e:
            print(f"[Impresora] Error al imprimir ({e}) — mostrando en pantalla.")
            print(texto)
            return False

    def imprimir_ticket_cliente(self, pedido):
        return self._imprimir_texto(self.texto_ticket_cliente(pedido))

    def imprimir_comanda_cocina(self, pedido):
        return self._imprimir_texto(self.texto_comanda_cocina(pedido))


impresora_pos = ImpresoraPOS()
