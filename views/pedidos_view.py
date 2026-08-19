"""
Pestaña "Pedidos" — el hub unificado: aquí caen, en la MISMA lista, los
pedidos de mostrador, de mesa, los que llegan por Rappi y los que arma
la IA de WhatsApp. Es literalmente "montar los pedidos al sistema POS":
no son pantallas separadas, son distintos orígenes de una sola tabla.
"""

import tkinter as tk

import customtkinter as ctk

import database as db
from theme import COLOR, FUENTE, RADIO_ESQUINA
from integrations.printer_integration import impresora_pos
from views.componentes import (
    DialogoConfirmacion, DialogoTexto, badge_canal, badge_estado, fila_chips_salsas, tarjeta,
)

SIGUIENTE_ESTADO = {
    "nuevo": "en_preparacion",
    "en_preparacion": "listo",
    "listo": "entregado",
}
ETIQUETA_AVANZAR = {
    "nuevo": "Empezar a preparar",
    "en_preparacion": "Marcar listo",
    "listo": "Marcar entregado",
}


class VistaPedidos(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.filtro_canal = tk.StringVar(value="Todos")
        self.filtro_estado = tk.StringVar(value="Activos")

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self._construir_filtros()

        self.frame_lista = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.frame_lista.grid(row=1, column=0, sticky="nsew")
        self.frame_lista.grid_columnconfigure(0, weight=1)

    def _construir_filtros(self):
        barra = ctk.CTkFrame(self, fg_color="transparent")
        barra.grid(row=0, column=0, sticky="ew", pady=(0, 12))

        ctk.CTkLabel(
            barra, text="Pedidos", font=(FUENTE["display"], FUENTE["display_size_xl"]),
            text_color=COLOR["texto"],
        ).pack(side="left")

        ctk.CTkOptionMenu(
            barra, values=["Activos", "Todos", "Entregados", "Cancelados", "Devueltos"],
            variable=self.filtro_estado, command=lambda _v: self.refrescar(),
            fg_color=COLOR["surface"], button_color=COLOR["borde"], button_hover_color=COLOR["primario"],
            width=140,
        ).pack(side="right", padx=(6, 0))
        ctk.CTkOptionMenu(
            barra, values=["Todos", "Mostrador", "Rappi", "WhatsApp"],
            variable=self.filtro_canal, command=lambda _v: self.refrescar(),
            fg_color=COLOR["surface"], button_color=COLOR["borde"], button_hover_color=COLOR["primario"],
            width=140,
        ).pack(side="right", padx=(6, 0))

    def refrescar(self):
        for w in self.frame_lista.winfo_children():
            w.destroy()

        canal_map = {"Mostrador": "local", "Rappi": "rappi", "WhatsApp": "whatsapp"}
        canal = canal_map.get(self.filtro_canal.get())
        pedidos = db.listar_pedidos(canal=canal, limite=200)

        estado_sel = self.filtro_estado.get()
        if estado_sel == "Activos":
            pedidos = [p for p in pedidos if p["estado"] in ("nuevo", "en_preparacion", "listo")]
        elif estado_sel == "Entregados":
            pedidos = [p for p in pedidos if p["estado"] == "entregado"]
        elif estado_sel == "Cancelados":
            pedidos = [p for p in pedidos if p["estado"] == "cancelado"]
        elif estado_sel == "Devueltos":
            pedidos = [p for p in pedidos if p["estado"] == "devuelto"]

        if not pedidos:
            ctk.CTkLabel(
                self.frame_lista, text="No hay pedidos con este filtro todavía.",
                text_color=COLOR["texto_apagado"], font=(FUENTE["cuerpo"], 13),
            ).pack(pady=40)
            return

        for pedido in pedidos:
            self._tarjeta_pedido(pedido).pack(fill="x", pady=6)

    def _tarjeta_pedido(self, pedido):
        detalle = db.obtener_pedido(pedido["id"])
        card = tarjeta(self.frame_lista)

        encabezado = ctk.CTkFrame(card, fg_color="transparent")
        encabezado.pack(fill="x", padx=16, pady=(14, 6))
        ctk.CTkLabel(
            encabezado, text=f"Pedido #{pedido['id']}", font=(FUENTE["display"], 16),
            text_color=COLOR["texto"],
        ).pack(side="left")
        badge_canal(encabezado, pedido["canal"]).pack(side="left", padx=8)
        badge_estado(encabezado, pedido["estado"]).pack(side="left")
        if not pedido["pagado"]:
            ctk.CTkLabel(
                encabezado, text="  •  sin cobrar", font=(FUENTE["cuerpo"], 11),
                text_color=COLOR["advertencia"],
            ).pack(side="left")
        ctk.CTkLabel(
            encabezado, text=pedido["fecha_hora"].replace("T", "  ·  "),
            text_color=COLOR["texto_apagado"], font=(FUENTE["cuerpo"], 11),
        ).pack(side="right")

        datos_extra = list(filter(None, [
            f"Mesa {detalle['mesa_nombre']}" if detalle.get("mesa_nombre") else None,
            pedido.get("cliente_nombre"), pedido.get("cliente_telefono"), pedido.get("direccion"),
        ]))
        if datos_extra:
            ctk.CTkLabel(
                card, text=" · ".join(datos_extra), text_color=COLOR["texto_secundario"],
                font=(FUENTE["cuerpo"], 12), anchor="w", wraplength=900, justify="left",
            ).pack(fill="x", padx=16, anchor="w")

        if pedido["estado"] == "devuelto" and pedido.get("motivo_devolucion"):
            ctk.CTkLabel(
                card, text=f"Motivo de devolución: {pedido['motivo_devolucion']}",
                text_color=COLOR["peligro"], font=(FUENTE["cuerpo"], 12), anchor="w",
                wraplength=900, justify="left",
            ).pack(fill="x", padx=16, pady=(2, 0), anchor="w")

        for item in detalle["items"]:
            fila = ctk.CTkFrame(card, fg_color="transparent")
            fila.pack(fill="x", padx=16, pady=2, anchor="w")
            ctk.CTkLabel(
                fila, text=f"{item['cantidad']}x {item['producto_nombre']}",
                text_color=COLOR["texto"], font=(FUENTE["cuerpo"], 12),
            ).pack(side="left")
            if item["salsas"]:
                fila_chips_salsas(fila, item["salsas"]).pack(side="left", padx=8)

        pie = ctk.CTkFrame(card, fg_color="transparent")
        pie.pack(fill="x", padx=16, pady=(8, 14))
        texto_total = f"${pedido['total']:,}"
        if pedido["propina"]:
            texto_total += f" (incl. propina ${pedido['propina']:,})"
        ctk.CTkLabel(
            pie, text=texto_total, font=(FUENTE["numeros"], FUENTE["numeros_size"], "bold"),
            text_color=COLOR["secundario"],
        ).pack(side="left")

        if pedido["estado"] in SIGUIENTE_ESTADO:
            ctk.CTkButton(
                pie, text=ETIQUETA_AVANZAR[pedido["estado"]], height=30, corner_radius=RADIO_ESQUINA,
                fg_color=COLOR["exito"], hover_color=COLOR["primario_hover"], text_color=COLOR["texto"],
                font=(FUENTE["cuerpo"], 12),
                command=lambda p=pedido: self._avanzar_estado(p),
            ).pack(side="right", padx=(6, 0))
        ctk.CTkButton(
            pie, text="Reimprimir", height=30, corner_radius=RADIO_ESQUINA,
            fg_color=COLOR["surface_alta"], hover_color=COLOR["borde"], text_color=COLOR["texto"],
            font=(FUENTE["cuerpo"], 12),
            command=lambda p=detalle: self._reimprimir(p),
        ).pack(side="right", padx=(6, 0))

        if pedido["estado"] not in ("entregado", "cancelado", "devuelto"):
            ctk.CTkButton(
                pie, text="Cancelar", height=30, corner_radius=RADIO_ESQUINA,
                fg_color="transparent", hover_color=COLOR["peligro"], text_color=COLOR["texto_secundario"],
                font=(FUENTE["cuerpo"], 12),
                command=lambda p=pedido: self._confirmar_cancelar(p),
            ).pack(side="right", padx=(6, 0))
        if pedido["estado"] not in ("cancelado", "devuelto") and pedido["pagado"]:
            ctk.CTkButton(
                pie, text="Devolver", height=30, corner_radius=RADIO_ESQUINA,
                fg_color="transparent", hover_color=COLOR["peligro"], text_color=COLOR["texto_secundario"],
                font=(FUENTE["cuerpo"], 12),
                command=lambda p=pedido: self._pedir_motivo_devolucion(p),
            ).pack(side="right", padx=(6, 0))

        return card

    def _avanzar_estado(self, pedido):
        db.actualizar_estado_pedido(pedido["id"], SIGUIENTE_ESTADO[pedido["estado"]])
        self.app.refrescar_todo()

    def _confirmar_cancelar(self, pedido):
        DialogoConfirmacion(
            self, "Cancelar pedido",
            f"¿Cancelar el pedido #{pedido['id']}? Esta acción no se puede deshacer.",
            lambda p=pedido: self._cancelar(p),
        )

    def _cancelar(self, pedido):
        db.actualizar_estado_pedido(pedido["id"], "cancelado")
        self.app.refrescar_todo()

    def _pedir_motivo_devolucion(self, pedido):
        DialogoTexto(
            self, "Devolver pedido", f"¿Por qué se devuelve el pedido #{pedido['id']}?",
            lambda motivo, p=pedido: self._devolver(p, motivo), texto_boton="Devolver",
        )

    def _devolver(self, pedido, motivo):
        db.marcar_devuelto(pedido["id"], motivo)
        self.app.refrescar_todo()

    def _reimprimir(self, pedido_detalle):
        impresora_pos.imprimir_ticket_cliente(pedido_detalle)
        impresora_pos.imprimir_comanda_cocina(pedido_detalle)
