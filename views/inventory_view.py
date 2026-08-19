"""
Pestaña "Inventario" — el menú de Alitas Mix (precios, disponibilidad,
productos nuevos). Esta es la misma tabla `productos` que usa el POS,
el catálogo que ve la IA de WhatsApp y el simulador de Rappi: cambiar un
precio aquí lo cambia en todas partes a la vez.
"""

import tkinter as tk

import customtkinter as ctk

import database as db
from theme import COLOR, FUENTE, RADIO_ESQUINA
from views.componentes import boton_primario, tarjeta


class VistaInventario(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            self, text="Inventario", font=(FUENTE["display"], FUENTE["display_size_xl"]),
            text_color=COLOR["texto"],
        ).grid(row=0, column=0, sticky="w", pady=(0, 12))

        self._construir_form_nuevo()

        self.frame_lista = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.frame_lista.grid(row=2, column=0, sticky="nsew", pady=(12, 0))

    def _construir_form_nuevo(self):
        panel = tarjeta(self)
        panel.grid(row=1, column=0, sticky="ew")
        for i in range(7):
            panel.grid_columnconfigure(i, weight=1)

        ctk.CTkLabel(
            panel, text="Agregar producto", font=(FUENTE["display"], 14), text_color=COLOR["texto"],
        ).grid(row=0, column=0, columnspan=7, sticky="w", padx=14, pady=(12, 6))

        self.var_categoria = tk.StringVar()
        self.menu_categoria = ctk.CTkOptionMenu(
            panel, values=["Cargando..."], variable=self.var_categoria,
            fg_color=COLOR["surface_alta"], button_color=COLOR["borde"], button_hover_color=COLOR["primario"],
        )
        self.menu_categoria.grid(row=1, column=0, columnspan=2, sticky="ew", padx=(14, 6), pady=(0, 12))

        self.entry_nombre = ctk.CTkEntry(panel, placeholder_text="Nombre del producto")
        self.entry_nombre.grid(row=1, column=2, sticky="ew", padx=6, pady=(0, 12))

        self.entry_precio = ctk.CTkEntry(panel, placeholder_text="Precio (COP)")
        self.entry_precio.grid(row=1, column=3, sticky="ew", padx=6, pady=(0, 12))

        self.entry_piezas = ctk.CTkEntry(panel, placeholder_text="Piezas alitas (0 si no aplica)")
        self.entry_piezas.grid(row=1, column=4, sticky="ew", padx=6, pady=(0, 12))

        self.entry_codigo_nuevo = ctk.CTkEntry(panel, placeholder_text="Código de barras (opcional)")
        self.entry_codigo_nuevo.grid(row=1, column=5, sticky="ew", padx=6, pady=(0, 12))

        boton_primario(panel, "+ Agregar", self._agregar_producto, height=28).grid(
            row=1, column=6, sticky="ew", padx=(6, 14), pady=(0, 12)
        )

    def refrescar(self):
        self.categorias = db.listar_categorias()
        nombres = [c["nombre"] for c in self.categorias] or ["Sin categorías"]
        self.menu_categoria.configure(values=nombres)
        if not self.var_categoria.get() and nombres:
            self.var_categoria.set(nombres[0])

        for w in self.frame_lista.winfo_children():
            w.destroy()

        for cat in self.categorias:
            ctk.CTkLabel(
                self.frame_lista, text=cat["nombre"], font=(FUENTE["display"], 15),
                text_color=COLOR["secundario"],
            ).pack(fill="x", pady=(16, 6), anchor="w")
            productos = db.listar_productos(categoria_id=cat["id"], solo_activos=False)
            for prod in productos:
                self._fila_producto(prod).pack(fill="x", pady=3)

    def _fila_producto(self, prod):
        fila = tarjeta(self.frame_lista, fg_color=COLOR["surface"] if prod["activo"] else COLOR["bg"])
        fila.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            fila, text=prod["nombre"], font=(FUENTE["cuerpo"], 13, "bold"),
            text_color=COLOR["texto"] if prod["activo"] else COLOR["texto_apagado"], anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=14, pady=10)

        entry_precio = ctk.CTkEntry(fila, width=100)
        entry_precio.insert(0, str(prod["precio"]))
        entry_precio.grid(row=0, column=1, padx=6, pady=10)

        ctk.CTkButton(
            fila, text="Guardar", width=70, height=28, corner_radius=RADIO_ESQUINA,
            fg_color=COLOR["surface_alta"], hover_color=COLOR["primario"], text_color=COLOR["texto"],
            font=(FUENTE["cuerpo"], 11),
            command=lambda p=prod, e=entry_precio: self._guardar_precio(p, e),
        ).grid(row=0, column=2, padx=6, pady=10)

        self._control_stock(fila, prod).grid(row=0, column=3, padx=6, pady=10)

        var_activo = tk.BooleanVar(value=bool(prod["activo"]))
        ctk.CTkSwitch(
            fila, text="Disponible", variable=var_activo, onvalue=True, offvalue=False,
            progress_color=COLOR["exito"], font=(FUENTE["cuerpo"], 11), text_color=COLOR["texto_secundario"],
            command=lambda p=prod, v=var_activo: self._alternar_activo(p, v),
        ).grid(row=0, column=4, padx=14, pady=10)

        return fila

    def _control_stock(self, parent, prod):
        cont = ctk.CTkFrame(parent, fg_color="transparent")
        if prod["existencias"] is None:
            ctk.CTkButton(
                cont, text="Rastrear stock", width=110, height=26, corner_radius=RADIO_ESQUINA,
                fg_color="transparent", hover_color=COLOR["surface_alta"], text_color=COLOR["texto_apagado"],
                font=(FUENTE["cuerpo"], 11), border_width=1, border_color=COLOR["borde"],
                command=lambda p=prod: self._iniciar_stock(p),
            ).pack()
            return cont

        bajo = prod["existencias"] <= 5
        color_texto = COLOR["peligro"] if bajo else COLOR["texto"]
        ctk.CTkButton(
            cont, text="−", width=24, height=24, corner_radius=999,
            fg_color=COLOR["surface_alta"], hover_color=COLOR["borde"], text_color=COLOR["texto"],
            command=lambda p=prod: self._ajustar_stock(p, -1),
        ).pack(side="left")
        texto = f"⚠ {prod['existencias']}" if bajo else str(prod["existencias"])
        ctk.CTkLabel(
            cont, text=texto, width=40, font=(FUENTE["numeros"], 13, "bold"), text_color=color_texto,
        ).pack(side="left")
        ctk.CTkButton(
            cont, text="+", width=24, height=24, corner_radius=999,
            fg_color=COLOR["surface_alta"], hover_color=COLOR["borde"], text_color=COLOR["texto"],
            command=lambda p=prod: self._ajustar_stock(p, 1),
        ).pack(side="left")
        return cont

    def _iniciar_stock(self, prod):
        db.ajustar_existencias(prod["id"], 0)
        self.app.refrescar_todo()

    def _ajustar_stock(self, prod, delta):
        db.ajustar_existencias(prod["id"], delta)
        self.app.refrescar_todo()

    def _guardar_precio(self, prod, entry):
        try:
            nuevo_precio = int(entry.get())
        except ValueError:
            return
        db.actualizar_producto(prod["id"], precio=nuevo_precio)
        self.app.refrescar_todo()

    def _alternar_activo(self, prod, var):
        db.actualizar_producto(prod["id"], activo=1 if var.get() else 0)
        self.app.refrescar_todo()

    def _agregar_producto(self):
        nombre = self.entry_nombre.get().strip()
        if not nombre or not self.var_categoria.get():
            return
        try:
            precio = int(self.entry_precio.get())
        except ValueError:
            return
        try:
            piezas = int(self.entry_piezas.get() or 0)
        except ValueError:
            piezas = 0

        categoria = next((c for c in self.categorias if c["nombre"] == self.var_categoria.get()), None)
        if not categoria:
            return

        codigo = self.entry_codigo_nuevo.get().strip() or None
        try:
            db.crear_producto(categoria["id"], nombre, "", precio, piezas, codigo)
        except Exception:
            self.entry_codigo_nuevo.delete(0, "end")
            self.entry_codigo_nuevo.insert(0, "(código ya en uso)")
            return
        self.entry_nombre.delete(0, "end")
        self.entry_precio.delete(0, "end")
        self.entry_piezas.delete(0, "end")
        self.entry_codigo_nuevo.delete(0, "end")
        self.app.refrescar_todo()
