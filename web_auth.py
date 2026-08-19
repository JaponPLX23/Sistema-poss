"""
Login con Google para la versión web de Alitas Mix.

No hay auto-registro: un correo solo puede entrar si un administrador
ya lo agregó antes en la pestaña Usuarios (o si está en
ADMIN_EMAILS_INICIALES la primera vez que se levanta la app). Google
solo se usa para CONFIRMAR quién es la persona (su correo real) — el
rol y el permiso de entrar siempre los decide este sistema, no Google.

Requiere credenciales OAuth propias (ver config.py) — mientras no las
tengas configuradas, /login muestra las instrucciones en vez de tronar.
"""

from functools import wraps

from authlib.integrations.flask_client import OAuth
from flask import abort, redirect, session, url_for

import config
import database as db

oauth = OAuth()


def init_oauth(app):
    oauth.init_app(app)
    if config.GOOGLE_CLIENT_ID and config.GOOGLE_CLIENT_SECRET:
        oauth.register(
            name="google",
            client_id=config.GOOGLE_CLIENT_ID,
            client_secret=config.GOOGLE_CLIENT_SECRET,
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )


def google_configurado():
    return bool(config.GOOGLE_CLIENT_ID and config.GOOGLE_CLIENT_SECRET)


def usuario_actual():
    return session.get("usuario")  # dict: email, nombre, rol — o None


def procesar_login_google(userinfo):
    """Recibe el userinfo que devuelve Google (email, name) y decide si
    puede entrar. Devuelve (usuario_dict, error) — solo uno de los dos
    trae contenido."""
    email = (userinfo or {}).get("email")
    nombre = (userinfo or {}).get("name")
    if not email:
        return None, "No pude confirmar tu correo con Google. Intenta de nuevo."

    registro = db.usuario_por_email(email)
    if not registro or not registro["activo"]:
        return None, (
            f"{email} no tiene acceso todavía. "
            f"Pídele a un administrador que te agregue desde la pestaña Usuarios."
        )

    db.registrar_acceso(email, nombre)
    usuario = {"email": email, "nombre": nombre or registro["nombre"] or email, "rol": registro["rol"]}
    session["usuario"] = usuario
    return usuario, None


def login_requerido(vista):
    @wraps(vista)
    def envoltorio(*args, **kwargs):
        if not usuario_actual():
            return redirect(url_for("login"))
        return vista(*args, **kwargs)
    return envoltorio


def admin_requerido(vista):
    @wraps(vista)
    def envoltorio(*args, **kwargs):
        usuario = usuario_actual()
        if not usuario:
            return redirect(url_for("login"))
        if usuario["rol"] != "administrador":
            abort(403)
        return vista(*args, **kwargs)
    return envoltorio
