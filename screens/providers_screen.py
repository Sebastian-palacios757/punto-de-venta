from kivy.uix.screenmanager import Screen
from kivymd.uix.list import TwoLineAvatarIconListItem, IconLeftWidget
from kivymd.uix.dialog import MDDialog
from kivymd.uix.button import MDFlatButton
from gui.dialogs import ProviderDialogContent
import database

class ProvidersScreen(Screen):
    dialog = None
    def on_enter(self): self.load_providers()

    def load_providers(self):
        provider_list = self.ids.provider_list
        provider_list.clear_widgets()
        providers = database.execute_query("SELECT * FROM Providers ORDER BY name", fetch='all')
        if not providers: return
        for provider in providers:
            item = TwoLineAvatarIconListItem(
                text=f"{provider['name']}",
                secondary_text=f"Tel: {provider['phone'] or 'N/A'}",
                on_release=lambda x, prov_id=provider['id']: self.open_provider_dialog(prov_id)
            )
            item.add_widget(IconLeftWidget(icon="truck-delivery"))
            provider_list.add_widget(item)

    def open_provider_dialog(self, provider_id=None):
        content = ProviderDialogContent()
        if provider_id:
            provider = database.execute_query("SELECT * FROM Providers WHERE id = ?", (provider_id,), fetch='one')
            content.ids.name.text = provider['name']
            content.ids.contact.text = provider['contact_person'] or ""
            content.ids.phone.text = provider['phone'] or ""
            content.ids.email.text = provider['email'] or ""
        self.dialog = MDDialog(
            title="Añadir/Editar Proveedor",
            type="custom",
            content_cls=content,
            buttons=[
                MDFlatButton(text="ELIMINAR", on_release=lambda x: self.delete_provider(provider_id)),
                MDFlatButton(text="CANCELAR", on_release=lambda x: self.dialog.dismiss()),
                MDFlatButton(text="GUARDAR", on_release=lambda x: self.save_provider(provider_id, content)),
            ]
        )
        if not provider_id: self.dialog.buttons[0].disabled = True
        self.dialog.open()

    def save_provider(self, provider_id, content):
        params = (content.ids.name.text, content.ids.contact.text, content.ids.phone.text, content.ids.email.text)
        if provider_id:
            database.execute_query("UPDATE Providers SET name=?, contact_person=?, phone=?, email=? WHERE id=?", params + (provider_id,))
        else:
            database.execute_query("INSERT INTO Providers (name, contact_person, phone, email) VALUES (?,?,?,?)", params)
        self.load_providers()
        self.dialog.dismiss()

    def delete_provider(self, provider_id):
        if provider_id:
            database.execute_query("DELETE FROM Providers WHERE id = ?", (provider_id,))
            self.load_providers()
            self.dialog.dismiss()
