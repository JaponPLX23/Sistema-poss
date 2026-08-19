"""
Pestaña "Inicio" — lo primero que se ve al abrir la app: un vistazo
rápido de cómo va el turno (mesas, pedidos que necesitan atención,
ventas de hoy) antes de meterse a una pestaña específica.
"""

import customtkinter as ctk

import database as db
from theme import COLOR, FUENTE
from views.componentes import badge_canal, badge_estado, tarjeta

ESTADOS_ATENCION = ("nuevo", "en_preparacion", "listo")


def _saludo():
    from datetime import datetime
    hora = datetime.now().hour
    if hora < 12:
        return "¡Buenos días!"
    if hora < 18:
        return "¡Buenas tardes!"
    return "¡Buenas noches!"


class VistaInicio(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        self.grid_columnconfigure((0, 1, 2, 3), weight=1)
        self.grid_rowconfigure(3, weight=1)

        self.lbl_saludo = ctk.CTkLabel(
            self, text="", font=(FUENTE["display"], FUENTE["display_size_xl"]), text_color=COLOR["texto"],
        )
        self.lbl_saludo.grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 4))
        self.lbl_sub = ctk.CTkLabel(
            self, text="Esto es lo que está pasando en Alitas Mix ahora mismo.",
            font=(FUENTE["cuerpo"], 13), text_color=COLOR["texto_secundario"],
        )
        self.lbl_sub.grid(row=1, column=0, columnspan=4, sticky="w", pady=(0, 16))

        self.tarjeta_mesas = self._tarjeta_metrica("Mesas")
        self.tarjeta_mesas.grid(row=2, column=0, sticky="nsew", padx=(0, 6), pady=(0, 12))
        self.tarjeta_pedidos = self._tarjeta_metrica("Pedidos que necesitan atención")
        self.tarjeta_pedidos.grid(row=2, column=1, sticky="nsew", padx=6, pady=(0, 12))
        self.tarjeta_ventas = self._tarjeta_metrica("Ventas de hoy")
        self.tarjeta_ventas.grid(row=2, column=2, sticky="nsew", padx=6, pady=(0, 12))
        self.tarjeta_stock = self._tarjeta_metrica("Stock bajo")
        self.tarjeta_stock.grid(row=2, column=3, sticky="nsew", padx=(6, 0), pady=(0, 12))

        self.frame_pendientes = tarjeta(self)
        self.frame_pendientes.grid(row=3, column=0, columnspan=4, sticky="nsew")

    def _tarjeta_metrica(self, titulo):
        card = tarjeta(self)
        ctk.CTkLabel(
            card, text=titulo, font=(FUENTE["cuerpo"], 12), text_color=COLOR["texto_secundario"],
            anchor="w", wraplength=220,
        ).pack(fill="x", padx=16, pady=(14, 0), anchor="w")
        lbl_valor = ctk.CTkLabel(
            card, text="—", font=(FUENTE["numeros"], FUENTE["numeros_size_xl"], "bold"),
            text_color=COLOR["texto"], anchor="w",
        )
        lbl_valor.pack(fill="x", padx=16, pady=(0, 14), anchor="w")
        card.lbl_valor = lbl_valor
        return card

    def refrescar(self):
        self.lbl_saludo.configure(text=_saludo())

        mesas = db.listar_mesas()
        libres = sum(1 for m in mesas if m["estado"] == "libre")
        self.tarjeta_mesas.lbl_valor.configure(text=f"{libres} libres de {len(mesas)}")

        pendientes = [p for p in db.listar_pedidos(limite=200) if p["estado"] in ESTADOS_ATENCION]
        self.tarjeta_pedidos.lbl_valor.configure(text=str(len(pendientes)))

        resumen = db.resumen_ventas_dia()
        self.tarjeta_ventas.lbl_valor.configure(text=f"${resumen['total']:,}")

        stock_bajo = db.productos_stock_bajo()
        self.tarjeta_stock.lbl_valor.configure(
            text=str(len(stock_bajo)),
            text_color=COLOR["peligro"] if stock_bajo else COLOR["texto"],
        )

        self._poblar_pendientes(pendientes)

    def _poblar_pendientes(self, pendientes):
        for w in self.frame_pendientes.winfo_children():
            w.destroy()
        ctk.CTkLabel(
            self.frame_pendientes, text="Pedidos activos", font=(FUENTE["display"], 14),
            text_color=COLOR["texto"],
        ).pack(anchor="w", padx=16, pady=(14, 8))

        if not pendientes:
            ctk.CTkLabel(
                self.frame_pendientes, text="No hay pedidos pendientes en este momento. 🎉",
                text_color=COLOR["texto_apagado"], font=(FUENTE["cuerpo"], 12),
            ).pack(padx=16, pady=(0, 16), anchor="w")
            return

        for p in pendientes[:8]:
            fila = ctk.CTkFrame(self.frame_pendientes, fg_color=COLOR["surface_alta"], corner_radius=8)
            fila.pack(fill="x", padx=16, pady=3)
            ctk.CTkLabel(
                fila, text=f"#{p['id']}", font=(FUENTE["numeros"], 12, "bold"), text_color=COLOR["texto"],
            ).pack(side="left", padx=(10, 8), pady=8)
            badge_canal(fila, p["canal"]).pack(side="left", padx=4)
            badge_estado(fila, p["estado"]).pack(side="left", padx=4)
            ctk.CTkLabel(
                fila, text=f"${p['total']:,}", font=(FUENTE["numeros"], 12), text_color=COLOR["secundario"],
            ).pack(side="right", padx=10)
        if len(pendientes) > 8:
            ctk.CTkLabel(
                self.frame_pendientes, text=f"+ {len(pendientes) - 8} más — ve a la pestaña Pedidos",
                text_color=COLOR["texto_apagado"], font=(FUENTE["cuerpo"], 11),
            ).pack(padx=16, pady=(4, 14), anchor="w")
        else:
            ctk.CTkLabel(self.frame_pendientes, text="", height=1).pack(pady=6)
