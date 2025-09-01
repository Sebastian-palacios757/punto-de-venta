from kivy.uix.screenmanager import Screen
from kivymd.app import MDApp
from kivymd.uix.dialog import MDDialog
from kivymd.uix.button import MDFlatButton
import database
import hashlib

class LoginScreen(Screen):
    _error_dialog = None
    _logging_in = False

    def _show_error(self, message: str):
        if self._error_dialog:
            try:
                self._error_dialog.dismiss()
            except Exception:
                pass
            self._error_dialog = None

        self._error_dialog = MDDialog(
            title="No se pudo iniciar sesión",
            text=message,
            buttons=[MDFlatButton(text="OK", on_release=lambda *_: self._error_dialog.dismiss())],
            auto_dismiss=True,
        )
        self._error_dialog.open()

    def _set_ui_busy(self, busy: bool):
        self._logging_in = busy
        # proteger por si algún id no existe en el .kv
        for k in ("login_button", "username_field", "password_field"):
            try:
                self.ids[k].disabled = busy
            except Exception:
                pass

    def try_login_on_enter(self, *_):
        self.login()

    def login(self):
        if self._logging_in:
            return

        username = (getattr(self.ids.get("username_field"), "text", "") or "").strip()
        password = getattr(self.ids.get("password_field"), "text", "") or ""

        if not username or not password:
            self._show_error("Ingresá usuario y contraseña.")
            try:
                (self.ids.username_field if not username else self.ids.password_field).focus = True
            except Exception:
                pass
            return

        self._set_ui_busy(True)
        try:
            hashed_password = hashlib.sha256(password.encode()).hexdigest()
            user = database.execute_query(
                "SELECT * FROM Users WHERE username = ? AND password = ?",
                (username, hashed_password),
                fetch='one'
            )

            if user:
                MDApp.get_running_app().current_user = user
                self.manager.current = 'admin_dashboard' if user.get('role') == 'admin' else 'cashier'
                return  # éxito; no hace falta re-habilitar porque cambiamos de pantalla

            # credenciales inválidas
            self._show_error("Usuario o contraseña incorrectos.")
            try:
                self.ids.password_field.text = ""
                self.ids.password_field.focus = True
            except Exception:
                pass

        except Exception as e:
            # error de DB u otro
            self._show_error(f"Error al validar credenciales.\n{e}")
        finally:
            # si no navegamos, re-habilitamos controles
            if self.manager.current == 'login':
                self._set_ui_busy(False)
