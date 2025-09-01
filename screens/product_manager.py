# screens/product_manager.py
from kivy.uix.screenmanager import Screen
from kivymd.uix.list import ThreeLineAvatarIconListItem, IconLeftWidget
from kivymd.uix.dialog import MDDialog
from kivymd.uix.button import MDRectangleFlatButton as MDFlatButton
from gui.dialogs import ProductDialog
import database

class ProductManagerScreen(Screen):
    dialog = None

    def on_enter(self):
        self.load_products_into_list()

    def load_products_into_list(self):
        product_list = self.ids.product_list
        product_list.clear_widgets()
        products = database.execute_query("SELECT * FROM Products ORDER BY name", fetch='all')
        if not products: return

        for product in products:
            icon = IconLeftWidget(icon="package-variant-closed")
            if product['stock'] < product['low_stock_threshold']:
                icon.icon = "alert-circle"
                icon.theme_text_color = "Error"

            item = ThreeLineAvatarIconListItem(
                text=f"{product['name']}",
                secondary_text=f"Precio Venta: ${product['price']:.2f}/kg",
                tertiary_text=f"Stock Actual: {product['stock']} kg",
                on_release=lambda x, prod_id=product['id']: self.open_product_dialog(prod_id)
            )
            item.add_widget(icon)
            product_list.add_widget(item)

    def open_product_dialog(self, product_id=None):
        content = ProductDialog()
        if product_id:
            product = database.execute_query("SELECT * FROM Products WHERE id = ?", (product_id,), fetch='one')
            content.ids.product_name.text = product['name']
            content.ids.product_price.text = str(product['price'])
            content.ids.product_stock.text = str(product['stock'])

        self.dialog = MDDialog(
            title="Añadir/Editar Producto",
            type="custom",
            content_cls=content,
            buttons=[
                MDFlatButton(text="ELIMINAR", on_release=lambda x: self.delete_product(product_id)),
                MDFlatButton(text="CANCELAR", on_release=lambda x: self.dialog.dismiss()),
                MDFlatButton(text="GUARDAR", on_release=lambda x: self.save_product(product_id, content)),
            ]
        )
        if not product_id:
            self.dialog.buttons[0].disabled = True
        self.dialog.open()

    def save_product(self, product_id, content):
        try:
            params = (
                content.ids.product_name.text,
                0.0,
                float(content.ids.product_price.text),
                float(content.ids.product_stock.text),
            )
            if not params[0]:
                print("El nombre del producto no puede estar vacío.")
                return

            if product_id:
                query = "UPDATE Products SET name=?, purchase_price=?, price=?, stock=? WHERE id=?"
                database.execute_query(query, params + (product_id,))
            else:
                query = "INSERT INTO Products (name, purchase_price, price, stock) VALUES (?,?,?,?)"
                database.execute_query(query, params)

            self.load_products_into_list()
            self.dialog.dismiss()
        except ValueError:
            print("Datos inválidos. Precios y stock deben ser números.")
        except Exception as e:
            print(f"Ocurrió un error inesperado: {e}")

    def delete_product(self, product_id):
        if product_id:
            database.execute_query("DELETE FROM Products WHERE id = ?", (product_id,))
            self.load_products_into_list()
            self.dialog.dismiss()
