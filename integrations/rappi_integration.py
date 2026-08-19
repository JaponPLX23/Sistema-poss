"""
Integración con Rappi.

Aviso importante y honesto: Rappi no tiene una API pública de autoservicio
a la que cualquier restaurante pueda conectarse por su cuenta. Cuando un
local ya está dado de alta como aliado, Rappi entrega credenciales y
documentación propia (o, en muchos casos, los pedidos simplemente llegan
a una tablet que Rappi instala en el local). Por eso este módulo trabaja
en dos modos, controlados por config.RAPPI_MODO:

  "simulador" (por defecto) -> genera pedidos de ejemplo, realistas, con
      el menú real de la base de datos, para que puedas probar y hacer
      demos de todo el flujo (POS, cocina, impresión) sin depender de
      Rappi todavía.

  "api" -> punto de entrada ya armado (`RappiIntegration.obtener_pedidos_nuevos`)
      para cuando tengas tus credenciales reales: solo hay que reemplazar
      el cuerpo de `_consultar_api_real` con la llamada a los endpoints
      que Rappi te entregue en su documentación de aliados.

En ambos modos, un pedido de Rappi termina como una fila más en la tabla
`pedidos` (canal='rappi') — así aparece junto a los pedidos del mostrador
y de WhatsApp en la misma pantalla, el mismo reporte y la misma cocina.
"""

import random
from datetime import datetime

import config
import database as db

_CLIENTES_EJEMPLO = [
    "Andrés Rodríguez", "Camila Torres", "Julián Herrera", "Valentina Ríos",
    "Santiago Molina", "Laura Cárdenas", "Felipe Ospina", "Daniela Salazar",
]
_DIRECCIONES_EJEMPLO = [
    "Cra 15 #93-47, Bogotá", "Cl 10 #43-12, Medellín", "Av 6N #28-50, Cali",
    "Cra 51A Mnz 81-13, Barranquilla", "Cl 21 #21-114, Dosquebradas",
    "Cra 13 #83-51, Pereira",
]
_NOTAS_EJEMPLO = [
    "", "Sin cebolla en las papas, porfa", "Tocar el timbre, no llamar",
    "Dejar en portería", "Extra salsa aparte", "Apto 501, torre 2",
]


class RappiIntegration:
    def __init__(self, modo=None):
        self.modo = modo or config.RAPPI_MODO

    # -----------------------------------------------------------------
    # Modo simulador — arma un pedido con productos reales del menú
    # -----------------------------------------------------------------
    def simular_pedido_entrante(self):
        productos = db.listar_productos()
        combos = [p for p in productos if p["piezas_alitas"] > 0]
        adicionales = [p for p in productos if p["piezas_alitas"] == 0]
        salsas_disponibles = [s["nombre"] for s in db.listar_salsas()]

        combo = random.choice(combos)
        n_salsas = db.salsas_permitidas(combo["piezas_alitas"])
        nombres_elegidos = random.sample(salsas_disponibles, k=min(n_salsas, len(salsas_disponibles)))
        salsas_elegidas = self._repartir_piezas(nombres_elegidos, combo["piezas_alitas"])

        items = [{
            "producto_id": combo["id"], "cantidad": 1, "salsas": salsas_elegidas,
            "presentacion": random.choice(["bañadas", "aparte"]),
        }]
        if random.random() < 0.6 and adicionales:
            extra = random.choice(adicionales)
            items.append({"producto_id": extra["id"], "cantidad": 1, "salsas": []})

        pedido_id = db.crear_pedido(
            canal="rappi",
            items=items,
            cliente_nombre=random.choice(_CLIENTES_EJEMPLO),
            direccion=random.choice(_DIRECCIONES_EJEMPLO),
            metodo_pago="Rappi (pagado en la app)",
            notas=random.choice(_NOTAS_EJEMPLO),
        )
        return db.obtener_pedido(pedido_id)

    @staticmethod
    def _repartir_piezas(nombres, total_piezas):
        """Reparte total_piezas entre los nombres de salsa elegidos, lo
        más parejo posible (igual que hace el diálogo de la app)."""
        if not nombres:
            return []
        base = total_piezas // len(nombres)
        resto = total_piezas % len(nombres)
        return [
            {"salsa": nombre, "piezas": base + (1 if i < resto else 0)}
            for i, nombre in enumerate(nombres)
        ]

    # -----------------------------------------------------------------
    # Modo API real — placeholder listo para cuando tengas credenciales
    # -----------------------------------------------------------------
    def obtener_pedidos_nuevos(self):
        if self.modo == "simulador":
            return []  # en simulador, los pedidos se generan bajo demanda, no se "consultan"
        return self._consultar_api_real()

    def _consultar_api_real(self):
        if not config.RAPPI_API_URL or not config.RAPPI_API_KEY:
            print("[Rappi] Falta RAPPI_API_URL / RAPPI_API_KEY — configúralas cuando Rappi te las entregue.")
            return []
        import requests
        try:
            resp = requests.get(
                f"{config.RAPPI_API_URL}/pedidos/nuevos",
                headers={"Authorization": f"Bearer {config.RAPPI_API_KEY}"},
                timeout=10,
            )
            resp.raise_for_status()
            pedidos_rappi = resp.json()
        except Exception as e:
            print(f"[Rappi] Error consultando la API: {e}")
            return []

        pedidos_creados = []
        for pr in pedidos_rappi:
            # Adapta este mapeo al formato real que te entregue Rappi:
            # aquí se asume una lista de {producto_nombre, cantidad, salsas, cliente, direccion}.
            items = []
            for it in pr.get("items", []):
                prod = db.buscar_productos_por_texto(it["producto_nombre"])
                if prod:
                    items.append({
                        "producto_id": prod[0]["id"],
                        "cantidad": it.get("cantidad", 1),
                        "salsas": it.get("salsas", []),
                    })
            if items:
                pedido_id = db.crear_pedido(
                    canal="rappi",
                    items=items,
                    cliente_nombre=pr.get("cliente"),
                    direccion=pr.get("direccion"),
                    metodo_pago="Rappi (pagado en la app)",
                    notas=pr.get("notas", ""),
                )
                pedidos_creados.append(db.obtener_pedido(pedido_id))
        return pedidos_creados


rappi = RappiIntegration()
