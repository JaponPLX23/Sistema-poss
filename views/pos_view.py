"""
Pestaña "Nuevo pedido" — toma de pedidos en mostrador, para llevar, o
para una mesa (cuando viene de la pestaña Mesas, ver `app.mesa_pendiente`).

Si hay una mesa seleccionada, el pedido se manda a cocina SIN cobrar
todavía (pagado=False) — el cobro real se hace después, desde la
pestaña Mesas, cuando el cliente pide la cuenta. Sin mesa, funciona
como antes: se cobra de una vez (mostrador / para llevar).
"""

import tkinter as tk

import customtkinter as ctk

import database as db
from theme import COLOR, FUENTE, RADIO_ESQUINA
from integrations.printer_integration import impresora_pos
from views.componentes import DialogoSalsas, boton_primario, tarjeta, fila_chips_salsas


class VistaPOS(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.carrito = []
        self.categoria_activa = None
        self.mesa_seleccionada = None

        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=2, minsize=320)
        self.grid_rowconfigure(2, weight=1)

        self._construir_busqueda_codigo()

        self.frame_categorias = ctk.CTkFrame(self, fg_color="transparent")
        self.frame_categorias.grid(row=1, column=0, sticky="ew", padx=(0, 8), pady=(0, 12))

        self.frame_productos = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.frame_productos.grid(row=2, column=0, sticky="nsew", padx=(0, 8))
        for i in range(3):
            self.frame_productos.grid_columnconfigure(i, weight=1, uniform="prod")

        self._construir_carrito()

    def _construir_busqueda_codigo(self):
        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.grid(row=0, column=0, sticky="ew", padx=(0, 8), pady=(0, 10))
        fila.grid_columnconfigure(0, weight=1)

        self.entry_codigo = ctk.CTkEntry(
            fila, placeholder_text="📷 Nombre o código del producto, y Enter…", height=36,
        )
        self.entry_codigo.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.entry_codigo.bind("<Return>", lambda _e: self._buscar_codigo())
        ctk.CTkButton(
            fila, text="Buscar", width=90, height=36, corner_radius=RADIO_ESQUINA,
            fg_color=COLOR["surface_alta"], hover_color=COLOR["primario"], text_color=COLOR["texto"],
            font=(FUENTE["cuerpo"], 12), command=self._buscar_codigo,
        ).grid(row=0, column=1)
        self.lbl_codigo_aviso = ctk.CTkLabel(fila, text="", font=(FUENTE["cuerpo"], 11), text_color=COLOR["peligro"])
        self.lbl_codigo_aviso.grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 0))

        self.frame_resultados = ctk.CTkFrame(self, fg_color="transparent")
        self.frame_resultados.grid(row=0, column=0, sticky="new", padx=(0, 8), pady=(46, 0))

    def _limpiar_resultados(self):
        for w in self.frame_resultados.winfo_children():
            w.destroy()

    def _buscar_codigo(self):
        """Busca por código de barras exacto primero (lectora/escáner);
        si no hay coincidencia, busca por nombre — igual que 'Nombre o
        Código del producto' en la mayoría de los POS de restaurante."""
        texto = self.entry_codigo.get().strip()
        self.entry_codigo.delete(0, "end")
        self._limpiar_resultados()
        if not texto:
            return

        prod = db.producto_por_codigo_barras(texto)
        if prod and prod["activo"]:
            self.lbl_codigo_aviso.configure(text="")
            self._agregar_al_carrito(prod)
            return

        coincidencias = [p for p in db.buscar_productos_por_texto(texto) if p["activo"]]
        if not coincidencias:
            self.lbl_codigo_aviso.configure(text=f"No encontré ningún producto con '{texto}'")
            self.after(2500, lambda: self.lbl_codigo_aviso.configure(text=""))
        elif len(coincidencias) == 1:
            self.lbl_codigo_aviso.configure(text="")
            self._agregar_al_carrito(coincidencias[0])
        else:
            self.lbl_codigo_aviso.configure(text="")
            self._mostrar_resultados(coincidencias[:6])

    def _mostrar_resultados(self, productos):
        self._limpiar_resultados()
        panel = tarjeta(self.frame_resultados)
        panel.pack(fill="x")
        for prod in productos:
            fila = ctk.CTkButton(
                panel, text=f"{prod['nombre']}   ${prod['precio']:,}", anchor="w", height=32,
                fg_color="transparent", hover_color=COLOR["surface_alta"], text_color=COLOR["texto"],
                font=(FUENTE["cuerpo"], 12),
                command=lambda p=prod: self._elegir_resultado(p),
            )
            fila.pack(fill="x", padx=4, pady=2)

    def _elegir_resultado(self, prod):
        self._limpiar_resultados()
        self._agregar_al_carrito(prod)

    def refrescar(self):
        self.categorias = db.listar_categorias()
        if (self.categoria_activa is None or
                self.categoria_activa not in [c["id"] for c in self.categorias]) and self.categorias:
            self.categoria_activa = self.categorias[0]["id"]
        self._poblar_botones_categoria()
        self._poblar_productos()

        mesa_pendiente = getattr(self.app, "mesa_pendiente", None)
        if mesa_pendiente:
            self.mesa_seleccionada = mesa_pendiente
            self.app.mesa_pendiente = None
        self._actualizar_indicador_mesa()

    # ---------------- Categorías ----------------
    def _poblar_botones_categoria(self):
        for w in self.frame_categorias.winfo_children():
            w.destroy()
        for cat in self.categorias:
            activo = cat["id"] == self.categoria_activa
            btn = ctk.CTkButton(
                self.frame_categorias, text=cat["nombre"],
                fg_color=COLOR["primario"] if activo else COLOR["surface"],
                hover_color=COLOR["primario_hover"] if activo else COLOR["surface_alta"],
                text_color=COLOR["texto"], corner_radius=999, height=34,
                font=(FUENTE["cuerpo"], FUENTE["cuerpo_size_s"]),
                command=lambda c=cat["id"]: self._elegir_categoria(c),
            )
            btn.pack(side="left", padx=4, pady=4)

    def _elegir_categoria(self, categoria_id):
        self.categoria_activa = categoria_id
        self._poblar_botones_categoria()
        self._poblar_productos()

    # ---------------- Grid de productos ----------------
    def _poblar_productos(self):
        for w in self.frame_productos.winfo_children():
            w.destroy()
        productos = db.listar_productos(categoria_id=self.categoria_activa)
        for i, prod in enumerate(productos):
            fila, col = divmod(i, 3)
            self._tarjeta_producto(prod).grid(row=fila, column=col, padx=6, pady=6, sticky="nsew")

    def _tarjeta_producto(self, prod):
        card = tarjeta(self.frame_productos)
        ctk.CTkLabel(
            card, text=prod["nombre"], font=(FUENTE["display"], 15), text_color=COLOR["texto"],
            wraplength=180, justify="left", anchor="w",
        ).pack(fill="x", padx=14, pady=(14, 2), anchor="w")
        if prod["descripcion"]:
            ctk.CTkLabel(
                card, text=prod["descripcion"], font=(FUENTE["cuerpo"], 11),
                text_color=COLOR["texto_secundario"], wraplength=180, justify="left", anchor="w",
            ).pack(fill="x", padx=14, anchor="w")
        ctk.CTkLabel(
            card, text=f"${prod['precio']:,}", font=(FUENTE["numeros"], FUENTE["numeros_size"]),
            text_color=COLOR["secundario"], anchor="w",
        ).pack(fill="x", padx=14, pady=(6, 14), anchor="w")

        def click(_event=None):
            self._agregar_al_carrito(prod)

        card.bind("<Button-1>", click)
        for child in card.winfo_children():
            child.bind("<Button-1>", click)
        return card

    # ---------------- Mesa ----------------
    def _actualizar_indicador_mesa(self):
        if self.mesa_seleccionada:
            self.frame_mesa.grid()
            self.lbl_mesa.configure(text=f"🍽  Mesa: {self.mesa_seleccionada['nombre']}")
            self.frame_pago.grid_remove()
            self.btn_cobrar.configure(text="Enviar a cocina (se cobra después)")
        else:
            self.frame_mesa.grid_remove()
            self.frame_pago.grid()
            self.btn_cobrar.configure(text="Cobrar y enviar a cocina")

    def _quitar_mesa(self):
        self.mesa_seleccionada = None
        self._actualizar_indicador_mesa()

    # ---------------- Carrito ----------------
    def _agregar_al_carrito(self, prod):
        limite = db.salsas_permitidas(prod["piezas_alitas"])
        if limite > 0:
            DialogoSalsas(self, prod, limite, lambda salsas, pres: self._confirmar_agregar(prod, salsas, pres))
        else:
            self._confirmar_agregar(prod, [], None)

    def _confirmar_agregar(self, prod, salsas, presentacion):
        for item in self.carrito:
            if (item["producto"]["id"] == prod["id"] and item["salsas"] == salsas
                    and item["presentacion"] == presentacion):
                item["cantidad"] += 1
                self._poblar_carrito()
                return
        self.carrito.append({"producto": prod, "cantidad": 1, "salsas": salsas, "presentacion": presentacion})
        self._poblar_carrito()

    def _construir_carrito(self):
        panel = tarjeta(self)
        panel.grid(row=0, column=1, rowspan=2, sticky="nsew")
        panel.grid_rowconfigure(2, weight=1)
        panel.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            panel, text="Pedido actual", font=(FUENTE["display"], FUENTE["display_size_l"]),
            text_color=COLOR["texto"],
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(18, 4))

        self.frame_mesa = ctk.CTkFrame(panel, fg_color=COLOR["mesa_ocupada"], corner_radius=RADIO_ESQUINA)
        self.frame_mesa.grid(row=1, column=0, sticky="ew", padx=18, pady=(0, 8))
        self.frame_mesa.grid_columnconfigure(0, weight=1)
        self.lbl_mesa = ctk.CTkLabel(self.frame_mesa, text="", font=(FUENTE["cuerpo"], 12, "bold"),
                                      text_color=COLOR["texto"])
        self.lbl_mesa.grid(row=0, column=0, sticky="w", padx=10, pady=6)
        ctk.CTkButton(
            self.frame_mesa, text="✕ Quitar", width=60, height=22, fg_color="transparent",
            hover_color=COLOR["peligro"], text_color=COLOR["texto"], font=(FUENTE["cuerpo"], 11),
            command=self._quitar_mesa,
        ).grid(row=0, column=1, padx=8)
        self.frame_mesa.grid_remove()

        self.frame_items = ctk.CTkScrollableFrame(panel, fg_color="transparent")
        self.frame_items.grid(row=2, column=0, sticky="nsew", padx=10)

        pie = ctk.CTkFrame(panel, fg_color="transparent")
        pie.grid(row=3, column=0, sticky="ew", padx=18, pady=14)
        pie.grid_columnconfigure(0, weight=1)
        pie.grid_columnconfigure(1, weight=1)

        self.entry_cliente = ctk.CTkEntry(pie, placeholder_text="Cliente (opcional)")
        self.entry_cliente.grid(row=0, column=0, columnspan=2, sticky="ew", pady=3)

        self.frame_pago = ctk.CTkFrame(pie, fg_color="transparent")
        self.frame_pago.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.frame_pago.grid_columnconfigure(0, weight=1)
        self.frame_pago.grid_columnconfigure(1, weight=1)

        self.metodo_pago = tk.StringVar(value=db.METODOS_PAGO[0])
        ctk.CTkOptionMenu(
            self.frame_pago, values=db.METODOS_PAGO, variable=self.metodo_pago,
            fg_color=COLOR["surface_alta"], button_color=COLOR["borde"], button_hover_color=COLOR["primario"],
        ).grid(row=0, column=0, columnspan=2, sticky="ew", pady=3)

        self.entry_propina = ctk.CTkEntry(self.frame_pago, placeholder_text="Propina $")
        self.entry_propina.grid(row=1, column=0, sticky="ew", padx=(0, 3), pady=3)
        self.entry_descuento = ctk.CTkEntry(self.frame_pago, placeholder_text="Descuento $")
        self.entry_descuento.grid(row=1, column=1, sticky="ew", padx=(3, 0), pady=3)

        frame_propinas_rapidas = ctk.CTkFrame(self.frame_pago, fg_color="transparent")
        frame_propinas_rapidas.grid(row=2, column=0, columnspan=2, sticky="w", pady=(2, 0))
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

        self.entry_notas_pedido = ctk.CTkEntry(pie, placeholder_text="Notas del pedido (opcional)")
        self.entry_notas_pedido.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        self.lbl_total = ctk.CTkLabel(
            pie, text="Total: $0", font=(FUENTE["numeros"], FUENTE["numeros_size_xl"], "bold"),
            text_color=COLOR["texto"], anchor="w",
        )
        self.lbl_total.grid(row=3, column=0, columnspan=2, sticky="w", pady=(10, 6))

        self.btn_cobrar = boton_primario(pie, "Cobrar y enviar a cocina", self._cobrar)
        self.btn_cobrar.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(4, 0))
        self.lbl_confirmacion = ctk.CTkLabel(pie, text="", text_color=COLOR["exito"], font=(FUENTE["cuerpo"], 12),
                                              wraplength=280)
        self.lbl_confirmacion.grid(row=5, column=0, columnspan=2, pady=(6, 0))

        self._poblar_carrito()

    def _poblar_carrito(self):
        for w in self.frame_items.winfo_children():
            w.destroy()
        total = 0
        if not self.carrito:
            ctk.CTkLabel(
                self.frame_items, text="Toca un producto del menú para agregarlo",
                text_color=COLOR["texto_apagado"], font=(FUENTE["cuerpo"], 12), wraplength=260,
            ).pack(pady=30)
        for idx, item in enumerate(self.carrito):
            subtotal = item["producto"]["precio"] * item["cantidad"]
            total += subtotal
            fila = ctk.CTkFrame(self.frame_items, fg_color=COLOR["surface_alta"], corner_radius=RADIO_ESQUINA)
            fila.pack(fill="x", pady=4)
            top = ctk.CTkFrame(fila, fg_color="transparent")
            top.pack(fill="x", padx=10, pady=(8, 0))
            ctk.CTkLabel(
                top, text=f"{item['cantidad']}x {item['producto']['nombre']}",
                font=(FUENTE["cuerpo"], FUENTE["cuerpo_size"], "bold"), text_color=COLOR["texto"],
                anchor="w", wraplength=190, justify="left",
            ).pack(side="left", fill="x", expand=True)
            ctk.CTkButton(
                top, text="✕", width=24, height=24, fg_color="transparent",
                hover_color=COLOR["peligro"], text_color=COLOR["texto_secundario"],
                command=lambda i=idx: self._quitar_item(i),
            ).pack(side="right")
            if item["salsas"]:
                sub = ctk.CTkFrame(fila, fg_color="transparent")
                sub.pack(fill="x", padx=10, pady=(4, 0), anchor="w")
                fila_chips_salsas(sub, item["salsas"]).pack(side="left")
                if item.get("presentacion"):
                    ctk.CTkLabel(
                        sub, text=item["presentacion"], font=(FUENTE["cuerpo"], 10),
                        text_color=COLOR["texto_apagado"],
                    ).pack(side="left", padx=(6, 0))
            ctk.CTkLabel(
                fila, text=f"${subtotal:,}", font=(FUENTE["numeros"], FUENTE["cuerpo_size"]),
                text_color=COLOR["secundario"], anchor="w",
            ).pack(fill="x", padx=10, pady=(2, 8), anchor="w")

        self.lbl_total.configure(text=f"Total: ${total:,}")

    def _quitar_item(self, idx):
        del self.carrito[idx]
        self._poblar_carrito()

    def _leer_entero(self, entry):
        try:
            return max(0, int(entry.get() or 0))
        except ValueError:
            return 0

    def _aplicar_propina_sugerida(self, porcentaje):
        subtotal = sum(it["producto"]["precio"] * it["cantidad"] for it in self.carrito)
        self.entry_propina.delete(0, "end")
        self.entry_propina.insert(0, str(round(subtotal * porcentaje / 100)))

    def _cobrar(self):
        if not self.carrito:
            return
        items = [
            {"producto_id": it["producto"]["id"], "cantidad": it["cantidad"],
             "salsas": it["salsas"], "presentacion": it["presentacion"]}
            for it in self.carrito
        ]
        cliente = self.entry_cliente.get() or None
        notas_pedido = self.entry_notas_pedido.get() or None

        if self.mesa_seleccionada:
            pedido_id = db.crear_pedido(
                canal="local", items=items, cliente_nombre=cliente, notas=notas_pedido,
                mesa_id=self.mesa_seleccionada["id"], pagado=False,
            )
            db.ocupar_mesa(self.mesa_seleccionada["id"], pedido_id)
            pedido = db.obtener_pedido(pedido_id)
            impresora_pos.imprimir_comanda_cocina(pedido)
            mensaje = f"✓ Pedido #{pedido_id} enviado a cocina — Mesa {self.mesa_seleccionada['nombre']} (pendiente por cobrar)"
            self.mesa_seleccionada = None
        else:
            propina = self._leer_entero(self.entry_propina)
            descuento = self._leer_entero(self.entry_descuento)
            pedido_id = db.crear_pedido(
                canal="local", items=items, cliente_nombre=cliente, notas=notas_pedido,
                metodo_pago=self.metodo_pago.get(), propina=propina, descuento=descuento,
            )
            pedido = db.obtener_pedido(pedido_id)
            impresora_pos.imprimir_ticket_cliente(pedido)
            impresora_pos.imprimir_comanda_cocina(pedido)
            mensaje = f"✓ Pedido #{pedido_id} cobrado e impreso (${pedido['total']:,})"
            self.entry_propina.delete(0, "end")
            self.entry_descuento.delete(0, "end")

        self.carrito = []
        self.entry_cliente.delete(0, "end")
        self.entry_notas_pedido.delete(0, "end")
        self._poblar_carrito()
        self._actualizar_indicador_mesa()
        self.lbl_confirmacion.configure(text=mensaje)
        self.after(4000, lambda: self.lbl_confirmacion.configure(text=""))
        self.app.refrescar_todo()
