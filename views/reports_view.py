"""
Pestaña "Reportes" — el cierre del día y una foto rápida de cómo va el
negocio, incluyendo el desglose por canal (mostrador / Rappi / WhatsApp).
"""

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import database as db
from theme import COLOR, FUENTE
from views.componentes import CANAL_INFO, tarjeta


class VistaReportes(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        self.grid_columnconfigure((0, 1, 2, 3), weight=1)
        self.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            self, text="Reportes", font=(FUENTE["display"], FUENTE["display_size_xl"]),
            text_color=COLOR["texto"],
        ).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 12))

        self.tarjeta_total = self._tarjeta_metrica("Ventas de hoy", "$0")
        self.tarjeta_total.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(0, 12))
        self.tarjeta_pedidos = self._tarjeta_metrica("Pedidos hoy", "0")
        self.tarjeta_pedidos.grid(row=1, column=1, sticky="nsew", padx=6, pady=(0, 12))
        self.tarjeta_canales = self._tarjeta_metrica("Por canal", "—")
        self.tarjeta_canales.grid(row=1, column=2, sticky="nsew", padx=6, pady=(0, 12))
        self.tarjeta_devueltos = self._tarjeta_metrica("Devoluciones hoy", "0")
        self.tarjeta_devueltos.grid(row=1, column=3, sticky="nsew", padx=(6, 0), pady=(0, 12))

        self.frame_grafico = tarjeta(self)
        self.frame_grafico.grid(row=2, column=0, columnspan=3, sticky="nsew", padx=(0, 6))

        self.frame_top = tarjeta(self)
        self.frame_top.grid(row=2, column=3, sticky="nsew", padx=(6, 0))

        self._canvas_grafico = None

    def _tarjeta_metrica(self, titulo, valor_inicial):
        card = tarjeta(self)
        ctk.CTkLabel(
            card, text=titulo, font=(FUENTE["cuerpo"], 12), text_color=COLOR["texto_secundario"], anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 0), anchor="w")
        lbl_valor = ctk.CTkLabel(
            card, text=valor_inicial, font=(FUENTE["numeros"], FUENTE["numeros_size_xl"], "bold"),
            text_color=COLOR["texto"], anchor="w",
        )
        lbl_valor.pack(fill="x", padx=16, pady=(0, 14), anchor="w")
        card.lbl_valor = lbl_valor
        return card

    def refrescar(self):
        resumen = db.resumen_ventas_dia()
        self.tarjeta_total.lbl_valor.configure(text=f"${resumen['total']:,}")
        self.tarjeta_pedidos.lbl_valor.configure(text=str(resumen["pedidos"]))

        if resumen["por_canal"]:
            texto_canales = "\n".join(
                f"{CANAL_INFO.get(c['canal'], (c['canal'], None))[0]}: ${c['total']:,}"
                for c in resumen["por_canal"]
            )
        else:
            texto_canales = "Sin ventas todavía"
        self.tarjeta_canales.lbl_valor.configure(text=texto_canales, font=(FUENTE["cuerpo"], 13))

        dev = resumen["devueltos"]
        self.tarjeta_devueltos.lbl_valor.configure(
            text=f"{dev['cantidad']}" + (f"  ·  ${dev['total']:,}" if dev["cantidad"] else ""),
            text_color=COLOR["peligro"] if dev["cantidad"] else COLOR["texto"],
        )

        self._dibujar_grafico()
        self._poblar_top_productos()

    def _dibujar_grafico(self):
        for w in self.frame_grafico.winfo_children():
            w.destroy()

        ctk.CTkLabel(
            self.frame_grafico, text="Ventas — últimos 7 días", font=(FUENTE["display"], 14),
            text_color=COLOR["texto"],
        ).pack(anchor="w", padx=16, pady=(14, 4))

        datos = db.ventas_ultimos_n_dias(7)
        dias = [d["fecha"][5:] for d in datos]  # MM-DD
        totales = [d["total"] for d in datos]

        fig = Figure(figsize=(5.2, 3.1), dpi=100, facecolor=COLOR["surface"])
        ax = fig.add_subplot(111)
        ax.set_facecolor(COLOR["surface"])
        barras = ax.bar(dias, totales, color=COLOR["primario"], width=0.55)
        if any(totales):
            idx_max = totales.index(max(totales))
            barras[idx_max].set_color(COLOR["secundario"])
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(COLOR["borde"])
        ax.tick_params(colors=COLOR["texto_secundario"], labelsize=9)
        ax.yaxis.set_visible(False)
        for i, v in enumerate(totales):
            if v > 0:
                ax.text(i, v, f"{v // 1000}k", ha="center", va="bottom",
                        color=COLOR["texto_secundario"], fontsize=8)
        fig.tight_layout()

        self._canvas_grafico = FigureCanvasTkAgg(fig, master=self.frame_grafico)
        self._canvas_grafico.draw()
        self._canvas_grafico.get_tk_widget().pack(fill="both", expand=True, padx=12, pady=(0, 12))

    def _poblar_top_productos(self):
        for w in self.frame_top.winfo_children():
            w.destroy()
        ctk.CTkLabel(
            self.frame_top, text="Más vendidos", font=(FUENTE["display"], 14), text_color=COLOR["texto"],
        ).pack(anchor="w", padx=16, pady=(14, 6))

        top = db.productos_mas_vendidos(6)
        if not top:
            ctk.CTkLabel(
                self.frame_top, text="Aún no hay ventas registradas.",
                text_color=COLOR["texto_apagado"], font=(FUENTE["cuerpo"], 12),
            ).pack(padx=16, pady=8, anchor="w")
            return

        maximo = max(p["unidades"] for p in top)
        for p in top:
            fila = ctk.CTkFrame(self.frame_top, fg_color="transparent")
            fila.pack(fill="x", padx=16, pady=4)
            ctk.CTkLabel(
                fila, text=f"{p['nombre']} · {p['unidades']}", font=(FUENTE["cuerpo"], 12),
                text_color=COLOR["texto"], anchor="w",
            ).pack(fill="x", anchor="w")
            barra = ctk.CTkProgressBar(
                fila, height=6, progress_color=COLOR["secundario"], fg_color=COLOR["surface_alta"],
            )
            barra.set(p["unidades"] / maximo)
            barra.pack(fill="x", pady=(2, 6))
