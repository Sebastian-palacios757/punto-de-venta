import os
import shutil
from datetime import datetime
from kivy.core.window import Window
from kivy.lang import Builder
from kivy.uix.screenmanager import ScreenManager
from kivymd.app import MDApp
from kivymd.uix.dialog import MDDialog
from kivymd.uix.button import MDFlatButton, MDRaisedButton
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.label import MDLabel
from kivy.utils import platform

from screens.login_screen import LoginScreen
from screens.admin_dashboard import AdminDashboardScreen
from screens.cashier_screen import CashierScreen
from screens.product_manager import ProductManagerScreen
from screens.clients_screen import ClientsScreen 
from screens.providers_screen import ProvidersScreen
from screens.reports_screen import ReportsScreen
from screens.settings_screen import SettingsScreen
from gui.dialogs import UpdatePricesDialog
import database

class ElBuenChorizoApp(MDApp):
    current_user = None

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.update_prices_dialog = None
        self.restore_dialog = None

    def build(self):
        if platform in ('win', 'linux', 'macosx'):
            Window.maximize()
            
        self.theme_cls.primary_palette = "Red"
        self.theme_cls.primary_hue = "800"
        self.theme_cls.theme_style = "Dark"
        
        for kv_file in os.listdir("gui"):
            if kv_file.endswith(".kv"):
                Builder.load_file(f"gui/{kv_file}")

        self.sm = ScreenManager()
        self.sm.add_widget(LoginScreen(name='login'))
        self.sm.add_widget(AdminDashboardScreen(name='admin_dashboard'))
        self.sm.add_widget(ClientsScreen(name='clients'))
        self.sm.add_widget(CashierScreen(name='cashier'))
        self.sm.add_widget(ProductManagerScreen(name='product_manager'))
        self.sm.add_widget(ProvidersScreen(name='providers_manager'))
        self.sm.add_widget(ReportsScreen(name='reports'))
        self.sm.add_widget(SettingsScreen(name='settings'))
        return self.sm

    def on_start(self):
        database.setup_database()

    def backup_db(self):
        backup_folder = "backups"
        if not os.path.exists(backup_folder): os.makedirs(backup_folder)
        source_db = database.DB_NAME
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        backup_file_name = f"backup-{timestamp}.db"
        destination = os.path.join(backup_folder, backup_file_name)
        try:
            shutil.copyfile(source_db, destination)
            print(f"Copia de seguridad creada con éxito en: {destination}")
        except Exception as e:
            print(f"Error al crear la copia de seguridad: {e}")

    def restore_db(self):
        backup_folder = "backups"
        if not os.path.exists(backup_folder) or not os.listdir(backup_folder):
            print("No hay copias de seguridad para restaurar."); return
        backups = sorted([f for f in os.listdir(backup_folder) if f.endswith(".db")], reverse=True)
        if not backups:
            print("No se encontraron archivos de backup válidos."); return
        latest_backup = backups[0]
        if self.restore_dialog: self.restore_dialog.dismiss()
        self.restore_dialog = MDDialog(
            title="¿Restaurar Copia de Seguridad?",
            text=f"Se restaurará la última copia: '{latest_backup}'.\n\n¡ADVERTENCIA! Se perderán todos los datos actuales y la aplicación podría necesitar un reinicio.",
            buttons=[
                MDFlatButton(text="CANCELAR", on_release=lambda x: self.restore_dialog.dismiss()),
                MDRaisedButton(text="RESTAURAR", on_release=lambda x: self.perform_restore(latest_backup)),
            ]
        )
        self.restore_dialog.open()

    def perform_restore(self, backup_file_name):
        self.restore_dialog.dismiss()
        backup_path = os.path.join("backups", backup_file_name)
        destination_db = database.DB_NAME
        try:
            shutil.copyfile(backup_path, destination_db)
            print(f"Base de datos restaurada con éxito desde: {backup_file_name}")
        except Exception as e:
            print(f"Error al restaurar la base de datos: {e}")

    def show_update_prices_dialog(self):
        if self.update_prices_dialog is None:
            self.update_prices_dialog = MDDialog(
                title="Actualización Masiva de Precios", type="custom",
                content_cls=UpdatePricesDialog(),
                buttons=[
                    MDFlatButton(text="CANCELAR", on_release=lambda x: self.update_prices_dialog.dismiss()),
                    MDFlatButton(text="APLICAR", on_release=self.apply_price_update),
                ],
            )
        self.update_prices_dialog.open()

    def apply_price_update(self, *args):
        try:
            percentage_text = self.update_prices_dialog.content_cls.ids.percentage_field.text
            if percentage_text:
                percentage = float(percentage_text)
                database.update_all_prices_by_percentage(percentage)
                if self.sm.current == 'admin_dashboard':
                    product_screen = self.sm.get_screen('admin_dashboard').ids.screen_manager.get_screen('product_manager')
                    if hasattr(product_screen, 'load_products_into_list'):
                         product_screen.load_products_into_list()
        except ValueError:
            print("Error: El porcentaje debe ser un número.")
        except Exception as e:
            print(f"Ocurrió un error: {e}")
        finally:
            self.update_prices_dialog.dismiss()

if __name__ == '__main__':
    for folder in ["gui", "assets", "screens", "backups"]:
        if not os.path.exists(folder):
            os.makedirs(folder)
    ElBuenChorizoApp().run()