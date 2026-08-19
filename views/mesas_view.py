"""
Pestaña "Mesas".

Todos los roles pueden USAR las mesas (abrir una, cambiar un pedido de
mesa, pedir la cuenta, cobrar). Solo el administrador puede ORGANIZARLAS
(crear, eliminar, mover de zona) — eso se controla con `app.modo`.
"""

from datetime import datetime

import tkinter as tk

import customtkinter as ctk

import database as db
from theme import COLOR, FUENTE, RADIO_ESQUINA
from integrations.printer_integration import impresora_pos
from views.componentes import badge_estado_mesa, boton_primario, tarjeta


def _tiempo_transcurrido(fecha_hora_iso):
    try:
        inicio = datetime.fromisoformat(fecha_hora_iso)
    except (TypeError, ValueError):
        return ""
    minutos = int((datetime.now() - inicio).total_seconds() // 60)
    if minutos < 60:
        return f"{minutos} min"
    return f"{minutos // 60}h {minutos % 60}min"


class VistaMesas(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        encabezado = ctk.CTkFrame(self, fg_color="transparent")
        encabezado.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        ctk.CTkLabel(
            encabezado, text="Mesas", font=(FUENTE["display"], FUENTE["display_size_xl"]),
            text_color=COLOR["texto"],
        ).pack(side="left")

        self.frame_admin = ctk.CTkFrame(self)
        self._construir_form_admin()

        self.frame_zonas = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.frame_zonas.grid(row=2, column=0, sticky="nsew", pady=(10, 0))

    def _construir_form_admin(self):
        self.frame_admin.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        for i in range(3):
            self.frame_admin.grid_columnconfigure(i, weight=1)
        ctk.CTkLabel(
            self.frame_admin, text="Organizar mesas (solo administrador)",
            font=(FUENTE["display"], 13), text_color=COLOR["texto"],
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=14, pady=(12, 6))
        self.entry_nombre_mesa = ctk.CTkEntry(self.frame_admin, placeholder_text="Nombre (ej: Mesa 7)")
        self.entry_nombre_mesa.grid(row=1, column=0, sticky="ew", padx=(14, 6), pady=(0, 12))
        self.entry_zona_mesa = ctk.CTkEntry(self.frame_admin, placeholder_text="Zona (ej: Salón)")
        self.entry_zona_mesa.grid(row=1, column=1, sticky="ew", padx=6, pady=(0, 12))
        boton_primario(self.frame_admin, "+ Agregar mesa", self._agregar_mesa, height=28).grid(
            row=1, column=2, sticky="ew", padx=(6, 14), pady=(0, 12)
        )

    def refrescar(self):
        es_admin = getattr(self.app, "modo", "empleado") == "administrador"
        if es_admin:
            self.frame_admin.grid()
        else:
            self.frame_admin.grid_remove()

        for w in self.frame_zonas.winfo_children():
            w.destroy()

        mesas = db.listar_mesas()
        if not mesas:
            ctk.CTkLabel(
                self.frame_zonas, text="No hay mesas creadas todavía.",
                text_color=COLOR["texto_apagado"], font=(FUENTE["cuerpo"], 12),
            ).pack(pady=30)
            return

        zonas = {}
        for m in mesas:
            zonas.setdefault(m["zona"], []).append(m)

        for zona, mesas_zona in zonas.items():
            ctk.CTkLabel(
                self.frame_zonas, text=zona, font=(FUENTE["display"], 15), text_color=COLOR["secundario"],
            ).pack(fill="x", pady=(14, 6), anchor="w")
            grid = ctk.CTkFrame(self.frame_zonas, fg_color="transparent")
            grid.pack(fill="x")
            for i in range(4):
                grid.grid_columnconfigure(i, weight=1, uniform="mesa")
            for i, mesa in enumerate(mesas_zona):
                fila, col = divmod(i, 4)
                self._tarjeta_mesa(grid, mesa, es_admin).grid(row=fila, column=col, padx=6, pady=6, sticky="nsew")

    def _tarjeta_mesa(self, parent, mesa, es_admin):
        card = tarjeta(parent)
        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(12, 4))
        ctk.CTkLabel(
            top, text=mesa["nombre"], font=(FUENTE["display"], 15), text_color=COLOR["texto"],
        ).pack(side="left")
        if es_admin and mesa["estado"] == "libre":
            ctk.CTkButton(
                top, text="🗑", width=24, height=24, fg_color="transparent",
                hover_color=COLOR["peligro"], text_color=COLOR["texto_secundario"],
                command=lambda m=mesa: self._eliminar_mesa(m),
            ).pack(side="right")

        badge_estado_mesa(card, mesa["estado"]).pack(padx=12, anchor="w")

        if mesa["estado"] != "libre" and mesa["pedido_id"]:
            pedido = db.obtener_pedido(mesa["pedido_id"])
            if pedido:
                ctk.CTkLabel(
                    card, text=f"${pedido['subtotal']:,} · {_tiempo_transcurrido(pedido['fecha_hora'])}",
                    font=(FUENTE["numeros"], 12), text_color=COLOR["texto_secundario"],
                ).pack(padx=12, pady=(4, 0), anchor="w")

        accion = "Abrir mesa" if mesa["estado"] == "libre" else "Gestionar"
        ctk.CTkButton(
            card, text=accion, height=30, corner_radius=RADIO_ESQUINA,
            fg_color=COLOR["surface_alta"], hover_color=COLOR["primario"], text_color=COLOR["texto"],
            font=(FUENTE["cuerpo"], 12),
            command=lambda m=mesa: self._click_mesa(m),
        ).pack(fill="x", padx=12, pady=12)
        return card

    def _click_mesa(self, mesa):
        if mesa["estado"] == "libre":
            self.app.mesa_pendiente = mesa
            self.app.mostrar_vista("pedido_nuevo")
        else:
            DialogoGestionMesa(self, self, mesa)

    def _agregar_mesa(self):
        nombre = self.entry_nombre_mesa.get().strip()
        zona = self.entry_zona_mesa.get().strip() or "Salón"
        if not nombre:
            return
        db.crear_mesa(nombre, zona)
        self.entry_nombre_mesa.delete(0, "end")
        self.entry_zona_mesa.delete(0, "end")
        self.app.refrescar_todo()

    def _eliminar_mesa(self, mesa):
        try:
            db.eliminar_mesa(mesa["id"])
        except ValueError:
            return
        self.app.refrescar_todo()


class DialogoGestionMesa(ctk.CTkToplevel):
    """Detalle de una mesa ocupada / por cobrar: ver el pedido, cambiarla
    de mesa, pedir la cuenta, o cobrar y liberarla."""

    def __init__(self, parent, vista_mesas, mesa):
        super().__init__(parent)
        self.vista = vista_mesas
        self.mesa = mesa
        self.pedido = db.obtener_pedido(mesa["pedido_id"]) if mesa["pedido_id"] else None

        self.title(f"Mesa — {mesa['nombre']}")
        self.geometry("380x560")
        self.configure(fg_color=COLOR["bg"])
        self.transient(parent)
        self.grab_set()

        ctk.CTkLabel(
            self, text=mesa["nombre"], font=(FUENTE["display"], FUENTE["display_size_l"]),
            text_color=COLOR["texto"],
        ).pack(pady=(20, 4), padx=20, anchor="w")

        if not self.pedido:
            ctk.CTkLabel(self, text="Esta mesa no tiene un pedido activo.",
                         text_color=COLOR["texto_secundario"]).pack(padx=20, pady=20)
            return

        ctk.CTkLabel(
            self, text=f"Pedido #{self.pedido['id']} · {_tiempo_transcurrido(self.pedido['fecha_hora'])}",
            font=(FUENTE["cuerpo"], 12), text_color=COLOR["texto_secundario"],
        ).pack(padx=20, anchor="w")

        lista = ctk.CTkScrollableFrame(self, fg_color="transparent", height=140)
        lista.pack(fill="x", padx=16, pady=(8, 4))
        for item in self.pedido["items"]:
            ctk.CTkLabel(
                lista, text=f"{item['cantidad']}x {item['producto_nombre']}",
                font=(FUENTE["cuerpo"], 12), text_color=COLOR["texto"], anchor="w",
            ).pack(fill="x", anchor="w")

        ctk.CTkLabel(
            self, text=f"Subtotal: ${self.pedido['subtotal']:,}",
            font=(FUENTE["numeros"], 16, "bold"), text_color=COLOR["secundario"],
        ).pack(padx=20, pady=(4, 12), anchor="w")

        ctk.CTkFrame(self, fg_color=COLOR["borde"], height=1).pack(fill="x", padx=20)

        # --- Cambiar de mesa ---
        ctk.CTkLabel(self, text="Cambiar a otra mesa", font=(FUENTE["display"], 13),
                     text_color=COLOR["texto"]).pack(padx=20, pady=(12, 4), anchor="w")
        mesas_libres = [m for m in db.listar_mesas() if m["estado"] == "libre"]
        frame_cambio = ctk.CTkFrame(self, fg_color="transparent")
        frame_cambio.pack(fill="x", padx=16)
        if mesas_libres:
            self.var_mesa_nueva = tk.StringVar(value=mesas_libres[0]["nombre"])
            self._mesas_libres = {m["nombre"]: m["id"] for m in mesas_libres}
            ctk.CTkOptionMenu(
                frame_cambio, values=list(self._mesas_libres.keys()), variable=self.var_mesa_nueva,
                fg_color=COLOR["surface_alta"], button_color=COLOR["borde"],
            ).pack(side="left", fill="x", expand=True, padx=(0, 6))
            ctk.CTkButton(
                frame_cambio, text="Mover", width=70, height=32, corner_radius=RADIO_ESQUINA,
                fg_color=COLOR["surface_alta"], hover_color=COLOR["primario"], text_color=COLOR["texto"],
                command=self._cambiar_mesa,
            ).pack(side="left")
        else:
            ctk.CTkLabel(frame_cambio, text="No hay otra mesa libre ahora mismo",
                         text_color=COLOR["texto_apagado"], font=(FUENTE["cuerpo"], 11)).pack(anchor="w")

        # --- Pedir la cuenta ---
        if mesa["estado"] == "ocupada":
            ctk.CTkButton(
                self, text="🧾 Pedir la cuenta", height=34, corner_radius=RADIO_ESQUINA,
                fg_color=COLOR["advertencia"], hover_color="#C4901F", text_color="#2A1D00",
                font=(FUENTE["cuerpo"], 12, "bold"), command=self._pedir_cuenta,
            ).pack(fill="x", padx=20, pady=(14, 6))

        # --- Cobrar ---
        ctk.CTkLabel(self, text="Cobrar", font=(FUENTE["display"], 13),
                     text_color=COLOR["texto"]).pack(padx=20, pady=(10, 4), anchor="w")
        frame_cobro = ctk.CTkFrame(self, fg_color="transparent")
        frame_cobro.pack(fill="x", padx=16)
        frame_cobro.grid_columnconfigure((0, 1), weight=1)

        self.metodo_pago = tk.StringVar(value=db.METODOS_PAGO[0])
        ctk.CTkOptionMenu(
            frame_cobro, values=db.METODOS_PAGO, variable=self.metodo_pago,
            fg_color=COLOR["surface_alta"], button_color=COLOR["borde"],
        ).grid(row=0, column=0, columnspan=2, sticky="ew", pady=3)
        self.entry_propina = ctk.CTkEntry(frame_cobro, placeholder_text="Propina $")
        self.entry_propina.grid(row=1, column=0, sticky="ew", padx=(0, 3), pady=3)
        self.entry_descuento = ctk.CTkEntry(frame_cobro, placeholder_text="Descuento $")
        self.entry_descuento.grid(row=1, column=1, sticky="ew", padx=(3, 0), pady=3)

        frame_propinas_rapidas = ctk.CTkFrame(self, fg_color="transparent")
        frame_propinas_rapidas.pack(fill="x", padx=16, pady=(4, 0))
        ctk.CTkLabel(
            frame_propinas_rapidas, text="Propina rápida:", font=(FUENTE["cuerpo"], 11),
            text_color=COLOR["texto_apagado"],
        ).pack(side="left", padx=(0, 6))
        for porcentaje in (10, 15, 20):
            ctk.CTkButton(
                frame_propinas_rapidas, text=f"{porcentaje}%", width=42, height=24, corner_radius=999,
                fg_color=COLOR["surface_alta"], hover_color=COLOR["primario"], text_color=COLOR["texto"],
                font=(FUENTE["cuerpo"], 11), command=lambda p=porcentaje: self._aplicar_propina_sugerida(p),
            ).pack(side="left", padx=2)

        boton_primario(self, "💳 Cobrar y liberar mesa", self._cobrar).pack(fill="x", padx=20, pady=(10, 20))

    def _cambiar_mesa(self):
        nueva_id = self._mesas_libres[self.var_mesa_nueva.get()]
        db.cambiar_mesa(self.pedido["id"], nueva_id)
        self.destroy()
        self.vista.app.refrescar_todo()

    def _pedir_cuenta(self):
        db.marcar_mesa_por_cobrar(self.mesa["id"])
        self.destroy()
        self.vista.app.refrescar_todo()

    def _leer_entero(self, entry):
        try:
            return max(0, int(entry.get() or 0))
        except ValueError:
            return 0

    def _aplicar_propina_sugerida(self, porcentaje):
        self.entry_propina.delete(0, "end")
        self.entry_propina.insert(0, str(round(self.pedido["subtotal"] * porcentaje / 100)))

    def _cobrar(self):
        propina = self._leer_entero(self.entry_propina)
        descuento = self._leer_entero(self.entry_descuento)
        pedido_pagado = db.cobrar_pedido(
            self.pedido["id"], metodo_pago=self.metodo_pago.get(),
            propina=propina, descuento=descuento,
        )
        impresora_pos.imprimir_ticket_cliente(pedido_pagado)
        self.destroy()
        self.vista.app.refrescar_todo()
