"""
Pestaña "Cuadre de Caja" (solo administrador).

Junta todo lo que entró por cada medio de pago (Efectivo, Nequi,
Daviplata, Bancolombia, Datáfono) y deja registrar el cierre del día:
cuánto efectivo debería haber según el sistema (fondo inicial + ventas
en efectivo) contra cuánto se contó de verdad en la caja.
"""

from datetime import datetime

import customtkinter as ctk

import database as db
from theme import COLOR, FUENTE
from views.componentes import boton_primario, tarjeta


class VistaCuadre(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        self.grid_columnconfigure((0, 1), weight=1)
        self.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(
            self, text="Cuadre de Caja", font=(FUENTE["display"], FUENTE["display_size_xl"]),
            text_color=COLOR["texto"],
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 12))

        self.frame_pagos = tarjeta(self)
        self.frame_pagos.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(0, 12))

        self._construir_form_cierre()

        self.frame_historial = tarjeta(self)
        self.frame_historial.grid(row=3, column=0, columnspan=2, sticky="nsew")

    def _construir_form_cierre(self):
        panel = tarjeta(self)
        panel.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(0, 12))
        panel.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkLabel(
            panel, text="Registrar cierre de hoy", font=(FUENTE["display"], 14), text_color=COLOR["texto"],
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=14, pady=(14, 8))

        self.entry_fondo = ctk.CTkEntry(panel, placeholder_text="Fondo inicial de caja $")
        self.entry_fondo.grid(row=1, column=0, columnspan=2, sticky="ew", padx=14, pady=4)

        self.entry_contado = ctk.CTkEntry(panel, placeholder_text="Efectivo contado en caja $")
        self.entry_contado.grid(row=2, column=0, columnspan=2, sticky="ew", padx=14, pady=4)

        self.entry_notas = ctk.CTkEntry(panel, placeholder_text="Notas (opcional)")
        self.entry_notas.grid(row=3, column=0, columnspan=2, sticky="ew", padx=14, pady=4)

        boton_primario(panel, "Registrar cierre", self._registrar_cierre).grid(
            row=4, column=0, columnspan=2, sticky="ew", padx=14, pady=(8, 6)
        )
        self.lbl_resultado = ctk.CTkLabel(panel, text="", font=(FUENTE["cuerpo"], 13), wraplength=280)
        self.lbl_resultado.grid(row=5, column=0, columnspan=2, padx=14, pady=(0, 14))

    def refrescar(self):
        for w in self.frame_pagos.winfo_children():
            w.destroy()
        ctk.CTkLabel(
            self.frame_pagos, text="Cobrado hoy por método de pago", font=(FUENTE["display"], 14),
            text_color=COLOR["texto"],
        ).pack(anchor="w", padx=14, pady=(14, 8))

        pagos = db.resumen_pagos_dia()
        if not pagos:
            ctk.CTkLabel(
                self.frame_pagos, text="Todavía no hay ventas cobradas hoy.",
                text_color=COLOR["texto_apagado"], font=(FUENTE["cuerpo"], 12),
            ).pack(padx=14, pady=(0, 14), anchor="w")
        else:
            total_dia = sum(p["total"] for p in pagos)
            for p in pagos:
                fila = ctk.CTkFrame(self.frame_pagos, fg_color="transparent")
                fila.pack(fill="x", padx=14, pady=3)
                ctk.CTkLabel(
                    fila, text=f"{p['metodo_pago']} ({p['pedidos']})", font=(FUENTE["cuerpo"], 13),
                    text_color=COLOR["texto"], anchor="w",
                ).pack(side="left")
                ctk.CTkLabel(
                    fila, text=f"${p['total']:,}", font=(FUENTE["numeros"], 13, "bold"),
                    text_color=COLOR["secundario"],
                ).pack(side="right")
            ctk.CTkFrame(self.frame_pagos, fg_color=COLOR["borde"], height=1).pack(fill="x", padx=14, pady=8)
            fila_total = ctk.CTkFrame(self.frame_pagos, fg_color="transparent")
            fila_total.pack(fill="x", padx=14, pady=(0, 14))
            ctk.CTkLabel(fila_total, text="Total del día", font=(FUENTE["cuerpo"], 13, "bold"),
                         text_color=COLOR["texto"]).pack(side="left")
            ctk.CTkLabel(fila_total, text=f"${total_dia:,}", font=(FUENTE["numeros"], 15, "bold"),
                         text_color=COLOR["texto"]).pack(side="right")

        self._poblar_historial()

    def _poblar_historial(self):
        for w in self.frame_historial.winfo_children():
            w.destroy()
        ctk.CTkLabel(
            self.frame_historial, text="Historial de cierres", font=(FUENTE["display"], 14),
            text_color=COLOR["texto"],
        ).pack(anchor="w", padx=14, pady=(14, 8))

        cierres = db.listar_cierres_caja(limite=10)
        if not cierres:
            ctk.CTkLabel(
                self.frame_historial, text="Todavía no se ha registrado ningún cierre.",
                text_color=COLOR["texto_apagado"], font=(FUENTE["cuerpo"], 12),
            ).pack(padx=14, pady=(0, 14), anchor="w")
            return

        for c in cierres:
            fila = ctk.CTkFrame(self.frame_historial, fg_color=COLOR["surface_alta"], corner_radius=8)
            fila.pack(fill="x", padx=14, pady=4)
            color_dif = COLOR["exito"] if c["diferencia"] == 0 else COLOR["peligro"]
            signo = "+" if c["diferencia"] > 0 else ""
            ctk.CTkLabel(
                fila,
                text=f"{c['fecha']} — esperado ${c['efectivo_esperado']:,} · "
                     f"contado ${c['efectivo_contado']:,} · dif. {signo}${c['diferencia']:,}",
                font=(FUENTE["cuerpo"], 12), text_color=color_dif, anchor="w", wraplength=700, justify="left",
            ).pack(padx=10, pady=8, anchor="w")

    def _leer_entero(self, entry):
        try:
            return max(0, int(entry.get() or 0))
        except ValueError:
            return 0

    def _registrar_cierre(self):
        fondo = self._leer_entero(self.entry_fondo)
        contado = self._leer_entero(self.entry_contado)
        resultado = db.registrar_cierre_caja(
            fecha=datetime.now().strftime("%Y-%m-%d"),
            fondo_inicial=fondo, efectivo_contado=contado,
            notas=self.entry_notas.get() or None,
        )
        dif = resultado["diferencia"]
        if dif == 0:
            texto, color = "✓ Caja cuadrada exacta.", COLOR["exito"]
        elif dif > 0:
            texto, color = f"Sobran ${dif:,} en caja respecto a lo esperado.", COLOR["advertencia"]
        else:
            texto, color = f"Faltan ${-dif:,} en caja respecto a lo esperado.", COLOR["peligro"]
        self.lbl_resultado.configure(text=texto, text_color=color)

        self.entry_fondo.delete(0, "end")
        self.entry_contado.delete(0, "end")
        self.entry_notas.delete(0, "end")
        self._poblar_historial()
