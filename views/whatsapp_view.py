"""
Pestaña "WhatsApp IA".

Un simulador de chat para probar, sin depender de Meta ni de un número
real, exactamente la misma función que usa whatsapp_server.py cuando un
cliente escribe de verdad: `procesar_pedido_whatsapp`. Escribes como si
fueras el cliente, la IA responde y — cuando el pedido queda completo —
aparece de inmediato en la pestaña "Pedidos", con comanda enviada a
cocina, exactamente como pasaría con un mensaje real de WhatsApp.
"""

import itertools
import threading

import customtkinter as ctk

from theme import COLOR, FUENTE, RADIO_ESQUINA
from integrations.whatsapp_ai import procesar_pedido_whatsapp
from integrations.printer_integration import impresora_pos
from views.componentes import tarjeta

SUGERENCIAS = [
    "Hola, quiero 9 alitas mix bbq y mango habanero",
    "Un familiar de 20 alitas, mitad bbq mitad búfalo",
    "2 combos de 5 alitas picantes y una gaseosa 1.5L",
]

_contador_telefonos = itertools.count(1)


class VistaWhatsApp(ctk.CTkFrame):
    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.telefono_actual = self._nuevo_telefono()
        self._burbujas = {}
        self._contador_burbujas = itertools.count(1)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        encabezado = ctk.CTkFrame(self, fg_color="transparent")
        encabezado.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        ctk.CTkLabel(
            encabezado, text="💬 WhatsApp IA", font=(FUENTE["display"], FUENTE["display_size_xl"]),
            text_color=COLOR["texto"],
        ).pack(side="left")
        ctk.CTkButton(
            encabezado, text="Nueva conversación", height=30, width=150, corner_radius=RADIO_ESQUINA,
            fg_color=COLOR["surface"], hover_color=COLOR["surface_alta"], text_color=COLOR["texto"],
            font=(FUENTE["cuerpo"], 12), command=self._nueva_conversacion,
        ).pack(side="right")

        self.lbl_estado = ctk.CTkLabel(
            self, text=f"Simulando número {self.telefono_actual}", font=(FUENTE["cuerpo"], 11),
            text_color=COLOR["texto_apagado"],
        )
        self.lbl_estado.grid(row=1, column=0, sticky="w", pady=(0, 10))

        self.frame_chat = ctk.CTkScrollableFrame(self, fg_color=COLOR["bg"])
        self.frame_chat.grid(row=2, column=0, sticky="nsew")
        self.frame_chat.grid_columnconfigure(0, weight=1)

        pie = ctk.CTkFrame(self, fg_color="transparent")
        pie.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        pie.grid_columnconfigure(0, weight=1)

        chips = ctk.CTkFrame(pie, fg_color="transparent")
        chips.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        for sug in SUGERENCIAS:
            ctk.CTkButton(
                chips, text=sug[:40] + ("…" if len(sug) > 40 else ""), height=26, corner_radius=999,
                fg_color=COLOR["surface"], hover_color=COLOR["surface_alta"], text_color=COLOR["texto_secundario"],
                font=(FUENTE["cuerpo"], 11), command=lambda s=sug: self._usar_sugerencia(s),
            ).pack(side="left", padx=(0, 6))

        self.entry_mensaje = ctk.CTkEntry(
            pie, placeholder_text="Escribe como si fueras el cliente…", height=42,
        )
        self.entry_mensaje.grid(row=1, column=0, sticky="ew", padx=(0, 8))
        self.entry_mensaje.bind("<Return>", lambda _e: self._enviar())

        ctk.CTkButton(
            pie, text="Enviar", width=90, height=42, corner_radius=RADIO_ESQUINA,
            fg_color=COLOR["canal_whatsapp"], hover_color="#1EBE5A", text_color="#0B2B15",
            font=(FUENTE["cuerpo"], 13, "bold"), command=self._enviar,
        ).grid(row=1, column=1)

        self._mensaje_bienvenida()

    @staticmethod
    def _nuevo_telefono():
        return f"+57300{next(_contador_telefonos):07d}"

    def refrescar(self):
        pass  # el chat vive independiente del resto; no se re-dibuja al cambiar de pestaña

    def _nueva_conversacion(self):
        self.telefono_actual = self._nuevo_telefono()
        self.lbl_estado.configure(text=f"Simulando número {self.telefono_actual}")
        for w in self.frame_chat.winfo_children():
            w.destroy()
        self._mensaje_bienvenida()

    def _mensaje_bienvenida(self):
        self._agregar_burbuja(
            "ia", "¡Hola! 🐔 Bienvenido a Alitas Mix. Cuéntame qué se te antoja hoy "
                  "y a dónde te lo enviamos."
        )

    def _usar_sugerencia(self, texto):
        self.entry_mensaje.delete(0, "end")
        self.entry_mensaje.insert(0, texto)

    # ---------------- Envío / recepción ----------------
    def _enviar(self):
        texto = self.entry_mensaje.get().strip()
        if not texto:
            return
        self.entry_mensaje.delete(0, "end")
        self._agregar_burbuja("cliente", texto)
        id_escribiendo = self._agregar_burbuja("ia", "escribiendo…", provisional=True)
        threading.Thread(target=self._procesar_en_hilo, args=(texto, id_escribiendo), daemon=True).start()

    def _procesar_en_hilo(self, texto, id_escribiendo):
        try:
            pedido, respuesta = procesar_pedido_whatsapp(
                self.telefono_actual, texto, nombre_cliente="Cliente de prueba"
            )
            error = None
        except Exception as e:
            pedido, respuesta, error = None, None, str(e)
        self.after(0, lambda: self._recibir_resultado(pedido, respuesta, error, id_escribiendo))

    def _recibir_resultado(self, pedido, respuesta, error, id_escribiendo):
        burbuja_provisional = self._burbujas.pop(id_escribiendo, None)
        if burbuja_provisional:
            burbuja_provisional.destroy()

        if error:
            self._agregar_burbuja(
                "sistema",
                f"⚠ No pude llamar a la IA ({error}). Revisa que ANTHROPIC_API_KEY "
                f"esté configurada — instrucciones en config.py y README.md.",
            )
            return

        self._agregar_burbuja("ia", respuesta)
        if pedido:
            impresora_pos.imprimir_comanda_cocina(pedido)
            self._agregar_tarjeta_pedido(pedido)
            self.app.refrescar_todo()

    # ---------------- Render de burbujas ----------------
    def _agregar_burbuja(self, quien, texto, provisional=False):
        estilos = {
            "cliente": (COLOR["primario"], COLOR["texto"], "e"),
            "ia": (COLOR["surface_alta"], COLOR["texto"], "w"),
            "sistema": (COLOR["advertencia"], "#2A1D00", "w"),
        }
        color_fondo, color_texto, lado = estilos.get(quien, estilos["ia"])

        contenedor = ctk.CTkFrame(self.frame_chat, fg_color="transparent")
        contenedor.pack(fill="x", pady=3, padx=6)
        burbuja = ctk.CTkLabel(
            contenedor, text=f" {texto} ", fg_color=color_fondo, text_color=color_texto,
            corner_radius=RADIO_ESQUINA, font=(FUENTE["cuerpo"], 13), wraplength=420,
            justify="left", anchor="w",
        )
        burbuja.pack(anchor=lado, ipady=4)

        if provisional:
            clave = next(self._contador_burbujas)
            self._burbujas[clave] = contenedor
            self._desplazar_abajo()
            return clave
        self._desplazar_abajo()
        return None

    def _agregar_tarjeta_pedido(self, pedido):
        card = tarjeta(self.frame_chat, fg_color=COLOR["exito"])
        ctk.CTkLabel(
            card, text=f"✓ Pedido #{pedido['id']} montado al POS — ${pedido['total']:,}",
            font=(FUENTE["cuerpo"], 12, "bold"), text_color="#0B2B15",
        ).pack(padx=14, pady=8)
        card.pack(fill="x", pady=6, padx=6)
        self._desplazar_abajo()

    def _desplazar_abajo(self):
        self.frame_chat.update_idletasks()
        try:
            self.frame_chat._parent_canvas.yview_moveto(1.0)
        except Exception:
            pass  # el auto-scroll es cosmético; nunca debe tumbar el chat
