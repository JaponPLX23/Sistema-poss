"""
Alitas Mix POS — punto de entrada.

Corre esto con:  python main.py
(la primera vez crea alitas_mix.db con el menú y las mesas ya cargados)

La app abre en modo Empleado (acceso restringido) por seguridad — desde
la barra lateral se entra a modo Administrador con el PIN configurado
en .env (ADMIN_PIN). Ver README.md para más detalle de qué puede hacer
cada modo.
"""

import customtkinter as ctk

import database as db
from theme import COLOR, FUENTE, RADIO_ESQUINA
from views.componentes import DialogoPIN
from views.inicio_view import VistaInicio
from views.pos_view import VistaPOS
from views.pedidos_view import VistaPedidos
from views.mesas_view import VistaMesas
from views.inventory_view import VistaInventario
from views.reports_view import VistaReportes
from views.cuadre_view import VistaCuadre
from views.rappi_view import VistaRappi
from views.whatsapp_view import VistaWhatsApp

ctk.set_appearance_mode("dark")

# (clave, etiqueta, clase, solo_admin)
NAV = [
    ("inicio", "🏠  Inicio", VistaInicio, False),
    ("pedido_nuevo", "🧾  Nuevo pedido", VistaPOS, False),
    ("pedidos", "📋  Pedidos", VistaPedidos, False),
    ("mesas", "🍽  Mesas", VistaMesas, False),
    ("inventario", "📦  Inventario", VistaInventario, True),
    ("reportes", "📊  Reportes", VistaReportes, True),
    ("cuadre", "💵  Cuadre de Caja", VistaCuadre, True),
    ("rappi", "🛵  Simulador Rappi", VistaRappi, False),
    ("whatsapp", "💬  WhatsApp IA", VistaWhatsApp, False),
]
ESTADOS_ATENCION = ("nuevo", "en_preparacion", "listo")


class AlitasMixApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Alitas Mix POS")
        self.geometry("1280x800")
        self.minsize(1024, 680)
        self.configure(fg_color=COLOR["bg"])

        db.init_db()

        self.modo = "empleado"
        self.mesa_pendiente = None
        self.vista_activa = "inicio"

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._construir_sidebar()

        self.contenedor = ctk.CTkFrame(self, fg_color=COLOR["bg"])
        self.contenedor.grid(row=0, column=1, sticky="nsew", padx=16, pady=16)
        self.contenedor.grid_rowconfigure(0, weight=1)
        self.contenedor.grid_columnconfigure(0, weight=1)

        self.vistas = {}
        for clave, _etiqueta, Clase, _solo_admin in NAV:
            vista = Clase(self.contenedor, app=self)
            vista.grid(row=0, column=0, sticky="nsew")
            self.vistas[clave] = vista

        self._refrescar_sidebar()
        self.mostrar_vista("inicio")

    # -------------------------------------------------------------
    def _construir_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, width=230, fg_color=COLOR["surface"], corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsw")
        self.sidebar.grid_propagate(False)

        ctk.CTkLabel(
            self.sidebar, text="🐔 Alitas Mix", font=(FUENTE["display"], FUENTE["display_size_l"]),
            text_color=COLOR["texto"],
        ).pack(pady=(28, 0), padx=20, anchor="w")
        ctk.CTkLabel(
            self.sidebar, text="Tus alitas, a tu manera", font=(FUENTE["cuerpo"], FUENTE["cuerpo_size_s"]),
            text_color=COLOR["texto_secundario"],
        ).pack(pady=(0, 20), padx=20, anchor="w")

        self.frame_botones = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.frame_botones.pack(fill="both", expand=True)
        self._botones_nav = {}

        self.frame_modo = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        self.frame_modo.pack(side="bottom", fill="x", padx=12, pady=16)
        self.lbl_modo = ctk.CTkLabel(
            self.frame_modo, text="", font=(FUENTE["cuerpo"], 11, "bold"), text_color=COLOR["texto_secundario"],
        )
        self.lbl_modo.pack(anchor="w", pady=(0, 6))
        self.btn_modo = ctk.CTkButton(
            self.frame_modo, text="", height=34, corner_radius=RADIO_ESQUINA,
            fg_color=COLOR["surface_alta"], hover_color=COLOR["primario"], text_color=COLOR["texto"],
            font=(FUENTE["cuerpo"], 12), command=self._alternar_modo,
        )
        self.btn_modo.pack(fill="x")

    def _refrescar_sidebar(self):
        for w in self.frame_botones.winfo_children():
            w.destroy()
        self._botones_nav = {}

        conteos = self._conteos_badges()

        for clave, etiqueta, _Clase, solo_admin in NAV:
            if solo_admin and self.modo != "administrador":
                continue
            texto = etiqueta
            if conteos.get(clave):
                texto += f"   ({conteos[clave]})"
            activo = clave == self.vista_activa
            btn = ctk.CTkButton(
                self.frame_botones, text=texto, anchor="w", corner_radius=RADIO_ESQUINA,
                font=(FUENTE["cuerpo"], FUENTE["cuerpo_size"]),
                fg_color=COLOR["primario"] if activo else "transparent",
                hover_color=COLOR["surface_alta"], text_color=COLOR["texto"], height=42,
                command=lambda c=clave: self.mostrar_vista(c),
            )
            btn.pack(fill="x", padx=12, pady=3)
            self._botones_nav[clave] = btn

        if self.modo == "administrador":
            self.lbl_modo.configure(text="🔓 MODO ADMINISTRADOR")
            self.btn_modo.configure(text="Volver a modo Empleado")
        else:
            self.lbl_modo.configure(text="🔒 modo empleado")
            self.btn_modo.configure(text="Entrar a modo Administrador")

    def _conteos_badges(self):
        """Números que se muestran junto a Pedidos y Mesas para que salte
        a la vista lo que necesita atención, sin tener que entrar a mirar."""
        try:
            pendientes = sum(
                1 for p in db.listar_pedidos(limite=200) if p["estado"] in ESTADOS_ATENCION
            )
            por_cobrar = sum(1 for m in db.listar_mesas() if m["estado"] == "por_cobrar")
        except Exception:
            return {}
        return {"pedidos": pendientes, "mesas": por_cobrar}

    def _alternar_modo(self):
        if self.modo == "administrador":
            self.modo = "empleado"
            if self.vista_activa in {c for c, _, _, solo_admin in NAV if solo_admin}:
                self.mostrar_vista("inicio")
            self._refrescar_sidebar()
        else:
            DialogoPIN(self, on_correcto=self._entrar_admin)

    def _entrar_admin(self):
        self.modo = "administrador"
        self._refrescar_sidebar()

    # -------------------------------------------------------------
    def mostrar_vista(self, clave):
        self.vista_activa = clave
        self._refrescar_sidebar()
        self.vistas[clave].tkraise()
        if hasattr(self.vistas[clave], "refrescar"):
            self.vistas[clave].refrescar()

    def refrescar_todo(self):
        self._refrescar_sidebar()
        for vista in self.vistas.values():
            if hasattr(vista, "refrescar"):
                vista.refrescar()


if __name__ == "__main__":
    app = AlitasMixApp()
    app.mainloop()
