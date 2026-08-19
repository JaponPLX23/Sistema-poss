"""
Widgets compartidos por las distintas pestañas — sobre todo los "chips"
de salsa, que son el elemento visual que conecta todo el sistema (menú,
carrito, pedidos de Rappi/WhatsApp y el ticket impreso usan el mismo
color por salsa), y los diálogos reutilizables (salsas, PIN, motivo).
"""

import tkinter as tk

import customtkinter as ctk

import config
from theme import COLOR, SALSAS, FUENTE, RADIO_ESQUINA, color_texto_sobre

CANAL_INFO = {
    "local": ("🧾 Mostrador", COLOR["canal_local"]),
    "rappi": ("🛵 Rappi", COLOR["canal_rappi"]),
    "whatsapp": ("💬 WhatsApp", COLOR["canal_whatsapp"]),
}

ESTADO_INFO = {
    "nuevo": ("Nuevo", COLOR["info"]),
    "en_preparacion": ("En preparación", COLOR["advertencia"]),
    "listo": ("Listo", COLOR["exito"]),
    "entregado": ("Entregado", COLOR["texto_apagado"]),
    "cancelado": ("Cancelado", COLOR["peligro"]),
    "devuelto": ("Devuelto", COLOR["peligro"]),
}

ESTADO_MESA_INFO = {
    "libre": ("Libre", COLOR["mesa_libre"]),
    "ocupada": ("Ocupada", COLOR["mesa_ocupada"]),
    "por_cobrar": ("Por cobrar", COLOR["mesa_por_cobrar"]),
}


def _texto_salsa(salsa_dict):
    nombre = salsa_dict.get("salsa", "")
    piezas = salsa_dict.get("piezas")
    return f"{nombre} ×{piezas}" if piezas else nombre


def chip_salsa(parent, texto_o_dict):
    """Acepta un nombre de salsa (str) o un dict {'salsa','piezas'}."""
    if isinstance(texto_o_dict, dict):
        nombre = texto_o_dict.get("salsa", "")
        texto = _texto_salsa(texto_o_dict)
    else:
        nombre = texto_o_dict
        texto = texto_o_dict
    color = SALSAS.get(nombre, COLOR["surface_alta"])
    return ctk.CTkLabel(
        parent, text=f"  {texto}  ", fg_color=color, text_color=color_texto_sobre(color),
        corner_radius=999, font=(FUENTE["cuerpo"], 11), height=22,
    )


def fila_chips_salsas(parent, salsas):
    """`salsas` puede ser: lista de dicts {'salsa','piezas'} (formato
    actual), lista de nombres, o el string viejo 'BBQ,Búfalo'."""
    if isinstance(salsas, str):
        salsas = [{"salsa": s, "piezas": None} for s in salsas.split(",") if s]
    fila = ctk.CTkFrame(parent, fg_color="transparent")
    for s in salsas:
        chip_salsa(fila, s).pack(side="left", padx=(0, 4), pady=2)
    return fila


def badge(parent, texto, color):
    return ctk.CTkLabel(
        parent, text=f"  {texto}  ", fg_color=color, text_color=color_texto_sobre(color),
        corner_radius=999, font=(FUENTE["cuerpo"], 11, "bold"), height=22,
    )


def badge_canal(parent, canal):
    texto, color = CANAL_INFO.get(canal, (canal, COLOR["texto_apagado"]))
    return badge(parent, texto, color)


def badge_estado(parent, estado):
    texto, color = ESTADO_INFO.get(estado, (estado, COLOR["texto_apagado"]))
    return badge(parent, texto, color)


def badge_estado_mesa(parent, estado):
    texto, color = ESTADO_MESA_INFO.get(estado, (estado, COLOR["texto_apagado"]))
    return badge(parent, texto, color)


def boton_primario(parent, texto, comando, **kwargs):
    defaults = dict(
        fg_color=COLOR["primario"], hover_color=COLOR["primario_hover"],
        text_color=COLOR["texto"], corner_radius=RADIO_ESQUINA,
        font=(FUENTE["cuerpo"], FUENTE["cuerpo_size"], "bold"), height=40,
    )
    defaults.update(kwargs)
    return ctk.CTkButton(parent, text=texto, command=comando, **defaults)


def tarjeta(parent, **kwargs):
    defaults = dict(fg_color=COLOR["surface"], corner_radius=RADIO_ESQUINA)
    defaults.update(kwargs)
    return ctk.CTkFrame(parent, **defaults)


class DialogoSalsas(ctk.CTkToplevel):
    """Modal para armar las salsas de un producto: primero cuáles (hasta
    el límite del combo, la mecánica del 'mix'), y luego CUÁNTAS piezas
    de cada una — para poder pedir, por ejemplo, 'la mitad bbq y la
    mitad búfalo'. También pregunta si van bañadas o la salsa aparte.
    Llama a `on_confirmar(lista_salsas, presentacion)` al aceptar."""

    def __init__(self, parent, producto, limite, on_confirmar):
        super().__init__(parent)
        self.title(f"Salsas — {producto['nombre']}")
        self.geometry("380x600")
        self.configure(fg_color=COLOR["bg"])
        self.transient(parent)
        self.grab_set()

        self.limite = limite
        self.total_piezas = producto["piezas_alitas"]
        self.on_confirmar = on_confirmar
        self.checks = {}
        self.cantidades = {}
        self._labels_cantidad = {}
        self.presentacion = tk.StringVar(value="bañadas")

        ctk.CTkLabel(
            self, text=producto["nombre"], font=(FUENTE["display"], FUENTE["display_size_l"]),
            text_color=COLOR["texto"], wraplength=340,
        ).pack(pady=(20, 4), padx=20, anchor="w")
        ctk.CTkLabel(
            self, text=f"Elige hasta {limite} salsa(s) para mezclar entre las {self.total_piezas} piezas",
            font=(FUENTE["cuerpo"], FUENTE["cuerpo_size_s"]), text_color=COLOR["texto_secundario"],
            wraplength=340, justify="left",
        ).pack(padx=20, anchor="w")

        lista = ctk.CTkScrollableFrame(self, fg_color="transparent", height=140)
        lista.pack(fill="x", padx=16, pady=(10, 4))
        for nombre in SALSAS:
            fila = ctk.CTkFrame(lista, fg_color="transparent")
            fila.pack(fill="x", pady=3)
            var = tk.BooleanVar(value=False)
            self.checks[nombre] = var
            ctk.CTkCheckBox(
                fila, text="", variable=var, width=24, fg_color=COLOR["primario"],
                command=self._al_marcar,
            ).pack(side="left")
            chip_salsa(fila, nombre).pack(side="left", padx=6)

        ctk.CTkLabel(
            self, text="Reparte las piezas", font=(FUENTE["display"], 13), text_color=COLOR["texto"],
        ).pack(padx=20, pady=(10, 0), anchor="w")
        self.frame_reparto = ctk.CTkFrame(self, fg_color="transparent")
        self.frame_reparto.pack(fill="x", padx=16, pady=4)
        self.lbl_vacio_reparto = ctk.CTkLabel(
            self.frame_reparto, text="Marca al menos una salsa arriba",
            text_color=COLOR["texto_apagado"], font=(FUENTE["cuerpo"], 12),
        )
        self.lbl_vacio_reparto.pack(pady=8)

        ctk.CTkLabel(
            self, text="Presentación", font=(FUENTE["display"], 13), text_color=COLOR["texto"],
        ).pack(padx=20, pady=(10, 0), anchor="w")
        frame_presentacion = ctk.CTkFrame(self, fg_color="transparent")
        frame_presentacion.pack(fill="x", padx=16, pady=4)
        self.btn_banadas = self._boton_presentacion(frame_presentacion, "Bañadas", "bañadas")
        self.btn_banadas.pack(side="left", padx=(0, 6))
        self.btn_aparte = self._boton_presentacion(frame_presentacion, "Salsa aparte", "aparte")
        self.btn_aparte.pack(side="left")
        self._refrescar_botones_presentacion()

        self.lbl_aviso = ctk.CTkLabel(self, text="", text_color=COLOR["advertencia"],
                                       font=(FUENTE["cuerpo"], 12), wraplength=340)
        self.lbl_aviso.pack(pady=(8, 2))

        boton_primario(self, "Agregar al pedido", self._confirmar).pack(fill="x", padx=20, pady=(4, 20))

    def _boton_presentacion(self, parent, texto, valor):
        return ctk.CTkButton(
            parent, text=texto, height=32, corner_radius=999,
            font=(FUENTE["cuerpo"], 12), command=lambda: self._elegir_presentacion(valor),
        )

    def _elegir_presentacion(self, valor):
        self.presentacion.set(valor)
        self._refrescar_botones_presentacion()

    def _refrescar_botones_presentacion(self):
        activa = self.presentacion.get()
        self.btn_banadas.configure(
            fg_color=COLOR["primario"] if activa == "bañadas" else COLOR["surface_alta"],
        )
        self.btn_aparte.configure(
            fg_color=COLOR["primario"] if activa == "aparte" else COLOR["surface_alta"],
        )

    def _al_marcar(self):
        elegidas = [n for n, v in self.checks.items() if v.get()]
        if len(elegidas) > self.limite:
            for n in elegidas:
                if self.checks[n].get():
                    self.checks[n].set(False)
                    break
            self.lbl_aviso.configure(text=f"Máximo {self.limite} salsa(s) para este combo")
            elegidas = [n for n, v in self.checks.items() if v.get()]
        else:
            self.lbl_aviso.configure(text="")
        self._reconstruir_reparto(elegidas)

    def _reconstruir_reparto(self, elegidas):
        for w in self.frame_reparto.winfo_children():
            w.destroy()
        self.cantidades = {}
        self._labels_cantidad = {}

        if not elegidas:
            self.lbl_vacio_reparto = ctk.CTkLabel(
                self.frame_reparto, text="Marca al menos una salsa arriba",
                text_color=COLOR["texto_apagado"], font=(FUENTE["cuerpo"], 12),
            )
            self.lbl_vacio_reparto.pack(pady=8)
            return

        base = self.total_piezas // len(elegidas)
        resto = self.total_piezas % len(elegidas)
        for i, nombre in enumerate(elegidas):
            cantidad_inicial = base + (1 if i < resto else 0)
            self.cantidades[nombre] = cantidad_inicial

            fila = ctk.CTkFrame(self.frame_reparto, fg_color="transparent")
            fila.pack(fill="x", pady=3)
            chip_salsa(fila, nombre).pack(side="left")
            ctk.CTkButton(
                fila, text="−", width=26, height=26, corner_radius=999,
                fg_color=COLOR["surface_alta"], hover_color=COLOR["borde"], text_color=COLOR["texto"],
                command=lambda n=nombre: self._cambiar_cantidad(n, -1),
            ).pack(side="right", padx=(6, 0))
            lbl = ctk.CTkLabel(
                fila, text=str(cantidad_inicial), width=26, font=(FUENTE["numeros"], 13),
                text_color=COLOR["texto"],
            )
            lbl.pack(side="right")
            self._labels_cantidad[nombre] = lbl
            ctk.CTkButton(
                fila, text="+", width=26, height=26, corner_radius=999,
                fg_color=COLOR["surface_alta"], hover_color=COLOR["borde"], text_color=COLOR["texto"],
                command=lambda n=nombre: self._cambiar_cantidad(n, 1),
            ).pack(side="right")

        self.lbl_total_reparto = ctk.CTkLabel(
            self.frame_reparto, text="", font=(FUENTE["cuerpo"], 12), text_color=COLOR["texto_secundario"],
        )
        self.lbl_total_reparto.pack(pady=(4, 0))
        self._actualizar_total_reparto()

    def _cambiar_cantidad(self, nombre, delta):
        nuevo = max(0, self.cantidades[nombre] + delta)
        self.cantidades[nombre] = nuevo
        self._labels_cantidad[nombre].configure(text=str(nuevo))
        self._actualizar_total_reparto()

    def _actualizar_total_reparto(self):
        asignado = sum(self.cantidades.values())
        color = COLOR["texto_secundario"] if asignado == self.total_piezas else COLOR["advertencia"]
        self.lbl_total_reparto.configure(
            text=f"Repartidas: {asignado} / {self.total_piezas}", text_color=color,
        )

    def _confirmar(self):
        elegidas = [n for n, v in self.checks.items() if v.get()]
        if not elegidas:
            self.destroy()
            self.on_confirmar([], self.presentacion.get())
            return

        asignado = sum(self.cantidades.values())
        if asignado != self.total_piezas:
            self.lbl_aviso.configure(text=f"Reparte exactamente {self.total_piezas} piezas (llevas {asignado})")
            return

        resultado = [{"salsa": n, "piezas": self.cantidades[n]} for n in elegidas if self.cantidades[n] > 0]
        self.destroy()
        self.on_confirmar(resultado, self.presentacion.get())


class DialogoPIN(ctk.CTkToplevel):
    """Pide el PIN de administrador para desbloquear Inventario, Reportes,
    Cuadre de Caja y la organización de Mesas. Llama a `on_correcto()`
    solo si el PIN coincide con config.ADMIN_PIN."""

    def __init__(self, parent, on_correcto):
        super().__init__(parent)
        self.title("Modo Administrador")
        self.geometry("320x220")
        self.configure(fg_color=COLOR["bg"])
        self.transient(parent)
        self.grab_set()

        self.on_correcto = on_correcto

        ctk.CTkLabel(
            self, text="🔒 Ingresa el PIN de administrador", font=(FUENTE["display"], 15),
            text_color=COLOR["texto"], wraplength=280,
        ).pack(pady=(24, 10), padx=20)

        self.entry_pin = ctk.CTkEntry(self, show="•", width=140, justify="center",
                                       font=(FUENTE["numeros"], 18))
        self.entry_pin.pack(pady=4)
        self.entry_pin.bind("<Return>", lambda _e: self._validar())

        self.lbl_error = ctk.CTkLabel(self, text="", text_color=COLOR["peligro"], font=(FUENTE["cuerpo"], 12))
        self.lbl_error.pack(pady=(4, 8))

        boton_primario(self, "Entrar", self._validar).pack(fill="x", padx=20)

    def _validar(self):
        if self.entry_pin.get() == config.ADMIN_PIN:
            self.destroy()
            self.on_correcto()
        else:
            self.lbl_error.configure(text="PIN incorrecto")
            self.entry_pin.delete(0, "end")


class DialogoTexto(ctk.CTkToplevel):
    """Diálogo simple para pedir un texto corto (ej: motivo de una
    devolución). Llama a `on_confirmar(texto)` si el usuario no cancela."""

    def __init__(self, parent, titulo, etiqueta, on_confirmar, texto_boton="Confirmar"):
        super().__init__(parent)
        self.title(titulo)
        self.geometry("360x220")
        self.configure(fg_color=COLOR["bg"])
        self.transient(parent)
        self.grab_set()

        self.on_confirmar = on_confirmar

        ctk.CTkLabel(
            self, text=etiqueta, font=(FUENTE["cuerpo"], 13), text_color=COLOR["texto"],
            wraplength=320, justify="left",
        ).pack(pady=(20, 8), padx=20, anchor="w")

        self.entry = ctk.CTkEntry(self)
        self.entry.pack(fill="x", padx=20)
        self.entry.bind("<Return>", lambda _e: self._confirmar())

        boton_primario(self, texto_boton, self._confirmar, fg_color=COLOR["peligro"],
                        hover_color="#A62E22").pack(fill="x", padx=20, pady=20)

    def _confirmar(self):
        texto = self.entry.get().strip()
        if not texto:
            return
        self.destroy()
        self.on_confirmar(texto)


class DialogoConfirmacion(ctk.CTkToplevel):
    """Confirmación genérica antes de una acción que no se puede deshacer
    (cancelar un pedido, eliminar algo). Llama a `on_confirmar()` solo si
    el usuario le da a 'Sí' — el cierre normal (X, o 'No') no hace nada."""

    def __init__(self, parent, titulo, mensaje, on_confirmar, texto_boton="Sí, continuar"):
        super().__init__(parent)
        self.title(titulo)
        self.geometry("340x200")
        self.configure(fg_color=COLOR["bg"])
        self.transient(parent)
        self.grab_set()

        self.on_confirmar = on_confirmar

        ctk.CTkLabel(
            self, text=mensaje, font=(FUENTE["cuerpo"], 13), text_color=COLOR["texto"],
            wraplength=290, justify="left",
        ).pack(pady=(24, 16), padx=20)

        fila = ctk.CTkFrame(self, fg_color="transparent")
        fila.pack(fill="x", padx=20, pady=(0, 20))
        fila.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkButton(
            fila, text="No", height=38, corner_radius=RADIO_ESQUINA,
            fg_color=COLOR["surface_alta"], hover_color=COLOR["borde"], text_color=COLOR["texto"],
            command=self.destroy,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 4))
        ctk.CTkButton(
            fila, text=texto_boton, height=38, corner_radius=RADIO_ESQUINA,
            fg_color=COLOR["peligro"], hover_color="#A62E22", text_color=COLOR["texto"],
            command=self._confirmar,
        ).grid(row=0, column=1, sticky="ew", padx=(4, 0))

    def _confirmar(self):
        self.destroy()
        self.on_confirmar()
