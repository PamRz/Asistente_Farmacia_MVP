import sqlite3
import hashlib
import hmac
import uuid
from datetime import date
from contextlib import closing
import streamlit as st

@st.cache_resource
def obtener_sesiones_activas():
    return {}

def verificar_password(password: str, password_hash: str) -> bool:
    try:
        salt, hash_guardado = password_hash.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 100_000).hex()
        return hmac.compare_digest(dk, hash_guardado)
    except ValueError:
        return False

def buscar_usuario(db_path, usuario: str):
    with closing(sqlite3.connect(db_path)) as conn:
        return conn.execute(
            """
            SELECT usuario, password_hash, nombre_farmacia, activo, fecha_vencimiento
            FROM usuarios
            WHERE usuario = ?
            """,
            (usuario.strip().lower(),),
        ).fetchone()

def requerir_login(db_path):
    sesiones = obtener_sesiones_activas()

    if st.session_state.get("autenticado"):
        usuario = st.session_state["usuario"]
        token_local = st.session_state.get("session_token")

        if sesiones.get(usuario) != token_local:
            st.session_state.clear()
            st.warning("⚠️ Tu sesión se cerró porque se inició sesión con tu usuario en otro dispositivo.")
        else:
            col_info, col_salir = st.columns([5, 1])
            with col_info:
                st.caption(f"🏥 Sesión activa: **{st.session_state['nombre_farmacia']}** ({usuario})")
                dias_restantes = st.session_state.get("dias_restantes", 99)
                if 0 <= dias_restantes <= 5:
                    st.warning(f"⏳ Tu suscripción vence en **{dias_restantes} día(s)**. Recordá renovarla para no perder el acceso.")
            with col_salir:
                if st.button("Cerrar sesión", use_container_width=True):
                    if sesiones.get(usuario) == token_local:
                        sesiones.pop(usuario, None)
                    st.session_state.clear()
                    st.rerun()
            return True

    st.markdown("### 🔐 Acceso a FarmaCheck")
    with st.form("form_login"):
        usuario_input = st.text_input("Usuario")
        password_input = st.text_input("Contraseña", type="password")
        enviado = st.form_submit_button("Ingresar", use_container_width=True)

    if enviado:
        fila = buscar_usuario(db_path, usuario_input)
        if not fila or not verificar_password(password_input, fila[1]):
            st.error("❌ Usuario o contraseña incorrectos.")
            st.stop()

        usuario_db, _, nombre_farmacia, activo, fecha_venc_str = fila

        if activo != 1:
            st.error("🚫 Esta cuenta se encuentra suspendida. Contactá a soporte.")
            st.stop()

        fecha_venc = date.fromisoformat(fecha_venc_str)
        hoy = date.today()
        if hoy > fecha_venc:
            st.error(f"📅 Tu suscripción venció el {fecha_venc.strftime('%d/%m/%Y')}. Contactá a soporte para renovar.")
            st.stop()

        nuevo_token = str(uuid.uuid4())
        sesiones[usuario_db] = nuevo_token

        st.session_state["autenticado"] = True
        st.session_state["usuario"] = usuario_db
        st.session_state["nombre_farmacia"] = nombre_farmacia
        st.session_state["session_token"] = nuevo_token
        st.session_state["dias_restantes"] = (fecha_venc - hoy).days
        st.rerun()

    st.stop()