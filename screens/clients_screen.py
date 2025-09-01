# screens/clients_screen.py
from kivy.uix.screenmanager import Screen
from kivy.metrics import dp
from kivy.core.window import Window

from kivymd.uix.list import TwoLineAvatarIconListItem, IconLeftWidget
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.dialog import MDDialog
from kivymd.uix.button import MDFlatButton

from gui.dialogs import ClientDialogContent
import database


class ClientsScreen(Screen):
    dialog = None

    def on_enter(self):
        self.load_clients()

    # ---------- Listado ----------
    def load_clients(self):
        lst = self.ids.client_list
        lst.clear_widgets()
        rows = database.execute_query(
            "SELECT * FROM Clients ORDER BY name", fetch="all"
        ) or []

        for c in rows:
            item = TwoLineAvatarIconListItem(
                text=c["name"],
                secondary_text=f"Tel: {c.get('phone') or 'N/D'}",
                on_release=lambda _w, cid=c["id"]: self.open_client_dialog(cid),
            )
            item.add_widget(IconLeftWidget(icon="account"))
            lst.add_widget(item)

    # ---------- Crear / Editar ----------
    def open_client_dialog(self, client_id=None):
        content = ClientDialogContent()

        # Cargar datos si es edición
        if client_id:
            c = database.execute_query(
                "SELECT * FROM Clients WHERE id = ?", (client_id,), fetch="one"
            )
            if c:
                content.ids.name.text = c.get("name") or ""
                content.ids.phone.text = c.get("phone") or ""
                content.ids.email.text = c.get("email") or ""
                content.ids.notes.text = c.get("notes") or ""

        # Contenido con scroll y altura controlada
        max_height = min(Window.height * 0.55, dp(420))
        scroller = MDScrollView(
            do_scroll_x=False,
            do_scroll_y=True,
            size_hint=(1, None),
            height=max_height,
            bar_width=dp(3),
        )
        scroller.add_widget(content)

        dialog_width = min(Window.width * 0.92, dp(520))
        self.dialog = MDDialog(
            title="Añadir/Editar Cliente",
            type="custom",
            content_cls=scroller,
            auto_dismiss=False,
            size_hint=(None, None),
            width=dialog_width,
            radius=[16, 16, 16, 16],
            elevation=12,
        )

        self.dialog.buttons = [
            MDFlatButton(
                text="ELIMINAR",
                on_release=lambda _x: self.delete_client(client_id),
                disabled=not bool(client_id),
            ),
            MDFlatButton(text="CANCELAR", on_release=lambda _x: self.dialog.dismiss()),
            MDFlatButton(
                text="GUARDAR",
                on_release=lambda _x: self.save_client(client_id, content),
            ),
        ]

        # Foco al primer campo
        self.dialog.bind(on_open=lambda *_: setattr(content.ids.name, "focus", True))
        self.dialog.open()

    def save_client(self, client_id, content):
        params = (
            (content.ids.name.text or "").strip(),
            (content.ids.phone.text or "").strip(),
            (content.ids.email.text or "").strip(),
            (content.ids.notes.text or "").strip(),
        )
        if not params[0]:
            print("El nombre del cliente es requerido.")
            return

        if client_id:
            database.execute_query(
                "UPDATE Clients SET name=?, phone=?, email=?, notes=? WHERE id=?",
                params + (client_id,),
            )
        else:
            database.execute_query(
                "INSERT INTO Clients (name, phone, email, notes) VALUES (?,?,?,?)",
                params,
            )
        self.load_clients()
        self.dialog.dismiss()

    def delete_client(self, client_id):
        if client_id:
            database.execute_query("DELETE FROM Clients WHERE id=?", (client_id,))
            self.load_clients()
            self.dialog.dismiss()
