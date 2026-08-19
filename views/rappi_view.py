"""
Pestaña "Simulador Rappi".

Rappi no da una API abierta para conectarse por tu cuenta (ver el
comentario en integrations/rappi_integration.py) — así que mientras
llega ese acceso, este botón genera pedidos de Rappi realistas, con el
menú real, para poder probar y hacer demos de todo el flujo: el pedido
cae en la pestaña "Pedidos" igual que uno de mostrador o de WhatsApp, y
se manda derecho a la impresora de cocina, tal como pasaría en el local.
"""

import customtkinter as ctk

import database as db
from theme import COLOR, FUENTE
from integrations.rappi_integration import rappi
from integrations.printer_integration import impresora_pos
from views.componentes import badge_estado, boton_primario, fila_chips_salsas, tarjeta


class VistaRappi(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            self, text="Simulador Rappi", font=(FUENTE["display"], FUENTE["display_size_xl"]),
            text_color=COLOR["texto"],
        ).grid(row=0, column=0, sticky="w", pady=(0, 4))
        ctk.CTkLabel(
            self,
            text="Genera un pedido de Rappi de ejemplo con el menú real. Útil para probar\n"
                 "el flujo completo mientras se activa el acceso oficial de aliado en Rappi.",
            font=(FUENTE["cuerpo"], 12), text_color=COLOR["texto_secundario"], justify="left", anchor="w",
        ).grid(row=1, column=0, sticky="w", pady=(0, 14))

        panel_boton = tarjeta(self)
        panel_boton.grid(row=1, column=0, sticky="ew", pady=(46, 14))
        boton_primario(
            panel_boton, "🛵  Simular pedido nuevo de Rappi", self._simular,
            fg_color=COLOR["canal_rappi"], hover_color="#D93A18", height=52,
        ).pack(fill="x", padx=16, pady=16)

        self.frame_lista = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.frame_lista.grid(row=2, column=0, sticky="nsew")

    def refrescar(self):
        for w in self.frame_lista.winfo_children():
            w.destroy()
        pedidos = db.listar_pedidos(canal="rappi", limite=15)
        if not pedidos:
            ctk.CTkLabel(
                self.frame_lista, text="Todavía no ha llegado ningún pedido de Rappi.",
                text_color=COLOR["texto_apagado"], font=(FUENTE["cuerpo"], 12),
            ).pack(pady=30)
            return
        for pedido in pedidos:
            self._tarjeta_pedido(pedido).pack(fill="x", pady=5)

    def _tarjeta_pedido(self, pedido):
        detalle = db.obtener_pedido(pedido["id"])
        card = tarjeta(self.frame_lista)
        enc = ctk.CTkFrame(card, fg_color="transparent")
        enc.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(
            enc, text=f"#{pedido['id']} · {pedido['cliente_nombre'] or 'Cliente Rappi'}",
            font=(FUENTE["cuerpo"], 13, "bold"), text_color=COLOR["texto"],
        ).pack(side="left")
        badge_estado(enc, pedido["estado"]).pack(side="left", padx=8)
        ctk.CTkLabel(
            enc, text=f"${pedido['total']:,}", font=(FUENTE["numeros"], 13), text_color=COLOR["secundario"],
        ).pack(side="right")

        for item in detalle["items"]:
            fila = ctk.CTkFrame(card, fg_color="transparent")
            fila.pack(fill="x", padx=14, pady=1, anchor="w")
            ctk.CTkLabel(
                fila, text=f"{item['cantidad']}x {item['producto_nombre']}",
                font=(FUENTE["cuerpo"], 12), text_color=COLOR["texto_secundario"],
            ).pack(side="left")
            if item["salsas"]:
                fila_chips_salsas(fila, item["salsas"]).pack(side="left", padx=6)

        if pedido.get("direccion"):
            ctk.CTkLabel(
                card, text=f"📍 {pedido['direccion']}", font=(FUENTE["cuerpo"], 11),
                text_color=COLOR["texto_apagado"], anchor="w",
            ).pack(fill="x", padx=14, pady=(4, 12), anchor="w")
        return card

    def _simular(self):
        pedido = rappi.simular_pedido_entrante()
        impresora_pos.imprimir_comanda_cocina(pedido)
        self.app.refrescar_todo()
