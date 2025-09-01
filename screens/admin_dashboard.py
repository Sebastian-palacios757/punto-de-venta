from kivy.uix.screenmanager import Screen
from kivy.properties import StringProperty
import database

class AdminDashboardScreen(Screen):
    total_sales_summary = StringProperty("$0.00")
    inventory_value_summary = StringProperty("$0.00")
    product_count_summary = StringProperty("0")

    def on_enter(self):
        self.update_summary_data()
        self._update_top_bar_actions()

    def update_summary_data(self):
        summary = database.get_dashboard_summary()
        self.total_sales_summary = f"${summary['total_sales']:.2f}"
        self.inventory_value_summary = f"${summary['inventory_value']:.2f}"
        self.product_count_summary = str(summary['product_count'])
        print("Datos del resumen actualizados.")

    def change_screen(self, screen_name):
        screen_titles = {
            "welcome": "Resumen General",
            "product_manager": "Gestión de Inventario",
            "providers_manager": "Gestión de Proveedores",
            "clients": "Gestión de Clientes",
            "reports": "Reportes",
            "settings": "Configuración y Respaldo",
        }
        self.ids.top_bar.title = screen_titles.get(screen_name, "Admin")
        self.ids.screen_manager.current = screen_name
        self._update_top_bar_actions()

    # ---------- Acciones contextuales en Top Bar ----------
    def _update_top_bar_actions(self):
        current = self.ids.screen_manager.current_screen
        actions = []

        if any(hasattr(current, fn) for fn in ["open_product_dialog", "open_provider_dialog", "open_client_dialog"]):
            actions.append(["plus", lambda x: self.on_add_pressed()])

        # Botón "refresh" solo en Resumen
        if self.ids.screen_manager.current == "welcome":
            actions.append(["refresh", lambda x: self.update_summary_data()])

        self.ids.top_bar.right_action_items = actions

    def on_add_pressed(self):
        current = self.ids.screen_manager.current_screen
        # Inventario → agrega producto
        if hasattr(current, "open_product_dialog"):
            current.open_product_dialog(None)
            return
        # Proveedores → agrega proveedor
        if hasattr(current, "open_provider_dialog"):
            current.open_provider_dialog(None)
            return
        
        if hasattr(current, "open_client_dialog"):
            current.open_client_dialog(None); return
    def logout(self):
        self.manager.current = 'login'
