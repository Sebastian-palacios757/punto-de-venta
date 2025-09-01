# screens/cashier_screen.py
# Compatible con KivyMD 1.2.0

from functools import partial
from datetime import datetime

from kivy.metrics import dp
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.uix.screenmanager import Screen
from kivy.properties import StringProperty, NumericProperty
from kivy.core.window import Window

from kivymd.app import MDApp
from kivymd.toast import toast
from kivymd.uix.list import MDList, TwoLineListItem
from kivymd.uix.dialog import MDDialog
from kivymd.uix.button import MDFlatButton, MDRaisedButton
from kivymd.uix.menu import MDDropdownMenu
from kivymd.uix.datatables import MDDataTable

from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.gridlayout import MDGridLayout
from kivymd.uix.label import MDLabel
from kivymd.uix.textfield import MDTextField
from kivymd.uix.scrollview import MDScrollView
from kivymd.uix.widget import MDWidget

import database


class CashierScreen(Screen):
    # diálogos
    dialog = None
    confirmation_dialog = None
    history_dialog = None
    client_picker_dialog = None
    _cashier_menu = None

    # estado de pago
    payment_method = StringProperty("Efectivo")
    card_type = None
    installments = 1

    # contexto de cliente/venta (desde historial o selección)
    selected_client_id = NumericProperty(0)
    selected_client_name = StringProperty("Sin cliente")

    # modo “nuevo cliente”
    new_client_mode = False
    pending_new_client_name = ""

    # carrito
    cart = None

    # ---------------- Ciclo de vida ----------------
    def on_enter(self):
        self.cart = {}
        self.card_type = None
        self.installments = 1

        self._bind_payment_buttons_once()
        self.setup_menus()
        self.set_payment_method("Efectivo", initial_load=True)

        self.update_cart_display()
        self.update_daily_total()

        self._clear_history_banner()

    # ---------------- Menús / Totales ----------------
    def setup_menus(self):
        # ---- Menú de tarjetas ----
        card_types = ["Visa", "Mastercard", "NaranjaX"]
        items_cards = [
            {
                "viewclass": "OneLineListItem",
                "text": c,
                "height": dp(48),
                "on_release": (lambda x=c: (self.card_menu.dismiss(), self.set_card_type(x))),
            }
            for c in card_types
        ]
        self.card_menu = MDDropdownMenu(
            caller=self.ids.card_type_item,
            items=items_cards,
            width_mult=4,
        )
        self.ids.card_type_item.bind(on_release=lambda *_: self.card_menu.open())

        # ---- Menú de cuotas ----
        installments_options = [1, 3, 6, 12]
        items_inst = [
            {
                "viewclass": "OneLineListItem",
                "text": f"{i} cuota" if i == 1 else f"{i} cuotas",
                "height": dp(48),
                "on_release": (lambda x=i: (self.installments_menu.dismiss(), self.set_installments(int(x)))),
            }
            for i in installments_options
        ]
        self.installments_menu = MDDropdownMenu(
            caller=self.ids.installments_item,
            items=items_inst,
            width_mult=4,
        )
        self.ids.installments_item.bind(on_release=lambda *_: self.installments_menu.open())

    def update_daily_total(self):
        try:
            daily_total = database.get_daily_sales_total()
        except Exception:
            daily_total = 0.0
        self.ids.daily_total_label.text = f"${daily_total:.2f}"

    # ---------------- Métodos de pago ----------------
    def _bind_payment_buttons_once(self):
        if getattr(self, "_payment_binds_done", False):
            return
        btns = {
            "Efectivo": self.ids.efectivo_btn,
            "Débito": self.ids.debito_btn,
            "Crédito": self.ids.credito_btn,
            "Mercado Pago": self.ids.mp_btn,
        }
        self._payment_buttons = btns

        for method, btn in btns.items():
            btn.bind(on_press=lambda _w, m=method: self.set_payment_method(m))
            if not btn.size_hint_y:
                btn.height = max(btn.height, dp(42))
            btn.padding = (dp(12), dp(10))

        self._payment_binds_done = True

    def _apply_payment_button_styles(self, active_method: str):
        app = MDApp.get_running_app()
        primary = app.theme_cls.primary_color
        bg_darker = app.theme_cls.bg_darkest
        text_on = (1, 1, 1, 1)
        text_off = (1, 1, 1, 0.9)

        for method, btn in self._payment_buttons.items():
            if method == active_method:
                btn.md_bg_color = primary
                btn.text_color = text_on
                btn.elevation = 2
            else:
                btn.md_bg_color = bg_darker
                btn.text_color = text_off
                btn.elevation = 0

    def set_payment_method(self, method: str, initial_load: bool = False):
        self.payment_method = method
        self._apply_payment_button_styles(method)

        credit_options = self.ids.credit_card_options
        duration = 0 if initial_load else 0.18

        if method == "Crédito":
            credit_options.disabled = False
            Animation(height=dp(120), opacity=1, duration=duration).start(credit_options)
        else:
            credit_options.disabled = True
            credit_options.height = 0
            credit_options.opacity = 0
            Clock.schedule_once(lambda _dt: setattr(credit_options, "height", 0), 0)
            Clock.schedule_once(lambda _dt: setattr(credit_options, "opacity", 0), 0)
            self.installments = 1

        self.update_cart_display()

    def set_card_type(self, card_type):
        self.card_type = card_type
        self.ids.card_type_item.set_item(card_type)
        if getattr(self, "card_menu", None):
            self.card_menu.dismiss()

    def set_installments(self, installments: int):
        self.installments = installments
        self.ids.installments_item.set_item(
            f"{installments} cuota" if installments == 1 else f"{installments} cuotas"
        )
        if getattr(self, "installments_menu", None):
            self.installments_menu.dismiss()
        self.update_cart_display()

    # ---------------- Búsqueda / Carrito ----------------
    def search_product(self, query):
        if not query:
            self.ids.search_results.clear_widgets()
            return
        products = database.execute_query(
            "SELECT * FROM Products WHERE UPPER(name) LIKE ? LIMIT 5",
            (f'%{query.upper()}%',), fetch='all'
        )
        self.ids.search_results.clear_widgets()
        if products:
            for p in products:
                item = TwoLineListItem(
                    text=p['name'],
                    secondary_text=f"${p['price']:.2f}/kg · Stock: {p['stock']}kg",
                    on_press=partial(self.show_weight_dialog, p),
                )
                self.ids.search_results.add_widget(item)

    def focus_next_widget(self):
        if self.ids.search_results.children:
            self.ids.search_results.children[-1].focus = True

    # ---------------- Diálogo de Peso (compacto) ----------------
    def show_weight_dialog(self, product, *args):
        def auto_label(text, *, font_style="Body1", font_size=None,
                       halign="center", theme_text_color="Primary"):
            lbl = MDLabel(
                text=text, halign=halign,
                theme_text_color=theme_text_color,
                font_style=font_style,
                size_hint_y=None, markup=True,
            )
            if font_size:
                lbl.font_size = font_size

            def _fit(*_):
                h = (lbl.texture_size[1] or 0) + dp(2)
                if h < dp(18):
                    h = dp(18)
                lbl.height = h

            lbl.bind(texture_size=_fit)
            _fit()
            return lbl

        body = MDBoxLayout(orientation="vertical", spacing=dp(10),
                           padding=(dp(12), dp(12)), adaptive_height=True)
        body.add_widget(auto_label(f"Ingresar Peso para [b]{product['name']}[/b]", font_style="H6"))
        body.add_widget(auto_label("Seleccione un peso rápido o ingrese personalizado",
                                   font_style="Caption", theme_text_color="Secondary"))
        body.add_widget(MDWidget(size_hint_y=None, height=dp(6)))

        cols = 3 if Window.width >= dp(900) else 2
        grid = MDGridLayout(cols=cols, spacing=dp(8), padding=(0, 0, 0, 0), adaptive_height=True)
        body.add_widget(grid)

        def add_quick(label, kg):
            btn = MDRaisedButton(text=label, size_hint_y=None, height=dp(40))
            btn.bind(on_press=lambda *_: self._quick_add(product, kg))
            grid.add_widget(btn)

        for lb, kg in [("1/4 kg", 0.25), ("1/2 kg", 0.50), ("1 kg", 1.00), ("2 kg", 2.00), ("5 kg", 5.00)]:
            add_quick(lb, kg)

        field = MDTextField(
            hint_text="Peso personalizado (ej: 0.750)",
            helper_text="Presione Aceptar o Enter para confirmar",
            helper_text_mode="on_focus",
            input_filter="float",
            mode="fill",
            size_hint_y=None,
            height=dp(52),
            font_size=dp(14),
        )
        field.bind(on_text_validate=lambda *_: self._add_custom_weight(product, field))
        body.add_widget(field)

        content_height = min(Window.height * 0.65, dp(420))
        content = MDScrollView(do_scroll_x=False, do_scroll_y=True,
                               size_hint=(1, None), height=content_height, bar_width=dp(3))
        content.add_widget(body)

        dialog_width = min(Window.width * 0.92, dp(520))
        self.dialog = MDDialog(type="custom", content_cls=content, auto_dismiss=False,
                               radius=[16, 16, 16, 16], elevation=12, shadow_softness=8,
                               size_hint=(None, None), width=dialog_width)

        self.dialog.buttons = [
            MDFlatButton(text="CANCELAR", on_press=lambda *_: self.dialog.dismiss()),
            MDRaisedButton(text="ACEPTAR", on_press=lambda *_: self._add_custom_weight(product, field)),
        ]
        self.dialog.bind(on_open=lambda *_: setattr(field, "focus", True))
        self.dialog.open()

    def _quick_add(self, product, weight):
        self.add_to_cart(product, float(weight))
        if self.dialog:
            self.dialog.dismiss()

    def _add_custom_weight(self, product, field: MDTextField):
        txt = (field.text or "").strip().replace(",", ".")
        if not txt:
            toast("Ingrese un peso (ej: 0.750)")
            return
        try:
            kg = float(txt)
            if kg <= 0:
                toast("Peso inválido")
                return
            self.add_to_cart(product, kg)
            if self.dialog:
                self.dialog.dismiss()
        except ValueError:
            toast("Formato inválido. Use número (ej: 0.750)")

    # ---------------- Carrito / Venta ----------------
    def add_to_cart(self, product, quantity_to_add: float):
        pid = product['id']
        if pid in self.cart:
            self.cart[pid]['quantity'] += quantity_to_add
        else:
            self.cart[pid] = {
                'name': product['name'],
                'quantity': quantity_to_add,
                'price': product['price'],
            }
        self.ids.search_results.clear_widgets()
        self.ids.search_field.text = ""
        self.update_cart_display()

    def update_cart_display(self):
        cart_list = self.ids.cart_list
        cart_list.clear_widgets()

        subtotal = sum(d['quantity'] * d['price'] for d in self.cart.values())
        surcharge = 0.0
        if self.payment_method == "Crédito" and self.installments > 1:
            surcharge = subtotal * 0.35
            self.ids.surcharge_label.text = f"Recargo (35%): ${surcharge:.2f}"
        else:
            self.ids.surcharge_label.text = ""

        total = subtotal + surcharge

        for d in self.cart.values():
            item_total = d['quantity'] * d['price']
            cart_list.add_widget(
                TwoLineListItem(
                    text=f"{d['name']} ({d['quantity']:.3f} kg)",
                    secondary_text=f"Subtotal: ${item_total:.2f}",
                )
            )

        self.ids.total_label.text = f"Total: ${total:.2f}"

    def confirm_sale(self):
        if not self.cart:
            toast("El carrito está vacío")
            return

        subtotal = sum(i['quantity'] * i['price'] for i in self.cart.values())
        surcharge = 0.0
        if self.payment_method == "Crédito" and self.installments > 1:
            surcharge = subtotal * 0.05  # tu lógica original
        total = subtotal + surcharge

        items_text = "".join([f"- {i['name']} ({i['quantity']:.3f} kg)\n" for i in self.cart.values()])
        client_line = "" if (self.selected_client_id == 0 and not self.new_client_mode) \
            else f"Cliente: {self.selected_client_name if not self.new_client_mode else 'Nuevo (a confirmar)'}\n"
        txt = f"{client_line}Resumen de Compra:\n\n{items_text}\nSubtotal: ${subtotal:.2f}"
        if surcharge > 0:
            txt += f"\nRecargo: ${surcharge:.2f}"
        txt += f"\n\nTotal a Pagar: ${total:.2f}\nMétodo: {self.payment_method}"

        if self.confirmation_dialog:
            self.confirmation_dialog.dismiss()

        self.confirmation_dialog = MDDialog(
            title="Confirmar Venta",
            text=txt,
            buttons=[
                MDFlatButton(text="CANCELAR", on_release=lambda *_: self.confirmation_dialog.dismiss()),
                MDRaisedButton(text="CONFIRMAR", on_release=lambda *_: self.finalize_sale(total, surcharge)),
            ],
        )
        self.confirmation_dialog.open()

    # Finalización con soporte de “nuevo cliente”
    def finalize_sale(self, total, surcharge, *_):
        if self.new_client_mode and not self.selected_client_id:
            return self._ask_new_client_name_and_finalize(total, surcharge)
        return self._really_finalize_sale(total, surcharge)

    def _really_finalize_sale(self, total, surcharge):
        if self.confirmation_dialog:
            self.confirmation_dialog.dismiss()
        app = MDApp.get_running_app()
        sale_details = {
            "method": self.payment_method,
            "total": total,
            "surcharge": surcharge,
            "card_type": self.card_type if self.payment_method == "Crédito" else None,
            "installments": self.installments if self.payment_method == "Crédito" and self.installments > 1 else 1,
            "user_id": app.current_user['id'] if getattr(app, "current_user", None) else None,
            "client_id": int(self.selected_client_id) if self.selected_client_id else None,
        }
        ok = database.record_sale(self.cart, sale_details)
        if ok:
            row = database.execute_query("SELECT MAX(id) AS last_id FROM Sales", fetch="one")
            last_id = (row or {}).get("last_id") if isinstance(row, dict) else (row[0] if row else None)
            self._show_history_banner(last_id or "–", self.selected_client_name or "Sin cliente")
            self.cart.clear()
            self.update_cart_display()
            self.update_daily_total()
            self.new_client_mode = False
        else:
            toast("Hubo un error al finalizar la venta.")

    def _ask_new_client_name_and_finalize(self, total, surcharge):
        box = MDBoxLayout(orientation="vertical", padding=(dp(12), dp(12)),
                          spacing=dp(10), size_hint_y=None)
        box.height = dp(56) + dp(10)
        name_field = MDTextField(hint_text="Nombre del nuevo cliente *",
                                 mode="fill", size_hint_y=None, height=dp(56))
        box.add_widget(name_field)

        dlg = MDDialog(
            title="Nuevo cliente",
            type="custom",
            content_cls=box,
            auto_dismiss=False,
            buttons=[
                MDFlatButton(text="CANCELAR", on_release=lambda *_: dlg.dismiss()),
                MDFlatButton(
                    text="GUARDAR",
                    on_release=lambda *_: self._create_client_then_finalize(name_field.text, dlg, total, surcharge),
                ),
            ],
        )
        dlg.open()

    def _create_client_then_finalize(self, name_text, dlg, total, surcharge):
        name = (name_text or "").strip()
        if not name:
            toast("Ingrese un nombre válido.")
            return
        database.execute_query("INSERT INTO Clients (name) VALUES (?)", (name,))
        row = database.execute_query("SELECT MAX(id) AS last_id FROM Clients", fetch="one")
        new_id = (row or {}).get("last_id") if isinstance(row, dict) else (row[0] if row else None)

        self.selected_client_id = int(new_id) if new_id else 0
        self.selected_client_name = name
        self.new_client_mode = False
        dlg.dismiss()
        self._really_finalize_sale(total, surcharge)

    # ---------------- Menú ⋮ (historial / cliente / limpiar / logout) ----------------
    def open_cashier_menu(self, caller_button):
        if getattr(self, "_cashier_menu", None):
            try:
                self._cashier_menu.dismiss()
            except Exception:
                pass
            self._cashier_menu = None

        items = [
            {
                "viewclass": "OneLineListItem",
                "text": "Historial de ventas",
                "height": dp(48),
                "on_release": lambda *_: (self._dismiss_menu(), self.open_sales_history()),
            },
            {
                "viewclass": "OneLineListItem",
                "text": "Seleccionar cliente (tabla)",
                "height": dp(48),
                "on_release": lambda *_: (self._dismiss_menu(), self.open_client_selector_table()),
            },
            {
                "viewclass": "OneLineListItem",
                "text": "Venta a NUEVO cliente",
                "height": dp(48),
                "on_release": lambda *_: (self._dismiss_menu(), self.set_new_client_mode(True)),
            },
            {
                "viewclass": "OneLineListItem",
                "text": "Limpiar selección",
                "height": dp(48),
                "on_release": lambda *_: (self._dismiss_menu(), self._clear_client_selection()),
            },
            {
                "viewclass": "OneLineListItem",
                "text": "Cerrar sesión",
                "height": dp(48),
                "on_release": lambda *_: (self._dismiss_menu(), self.logout()),
            },
        ]

        self._cashier_menu = MDDropdownMenu(
            caller=caller_button,
            items=items,
            width_mult=4,
            position="auto",
            border_margin=dp(8),
            max_height=dp(320),
        )
        self._cashier_menu.bind(on_dismiss=lambda *_: setattr(self, "_cashier_menu", None))
        self._cashier_menu.open()

    def _dismiss_menu(self):
        if getattr(self, "_cashier_menu", None):
            try:
                self._cashier_menu.dismiss()
            except Exception:
                pass
            self._cashier_menu = None

    def _clear_client_selection(self):
        self.selected_client_id = 0
        self.selected_client_name = "Sin cliente"
        self.new_client_mode = False
        self.pending_new_client_name = ""
        self._clear_history_banner()

    def set_new_client_mode(self, flag: bool):
        self.new_client_mode = bool(flag)
        if flag:
            self._show_history_banner("–", "Nuevo cliente (se pedirá nombre al finalizar)")
        else:
            self._clear_history_banner()

    # ---------------- Tabla de clientes (existentes) ----------------
    def open_client_selector_table(self):
        rows = database.execute_query(
            "SELECT id, name, COALESCE(phone,'') AS phone, COALESCE(email,'') AS email FROM Clients ORDER BY name",
            fetch="all"
        ) or []
        row_data = [(r["id"], r["name"], r["phone"], r["email"]) for r in rows]

        self.client_table = MDDataTable(
            use_pagination=True,
            rows_num=8,
            pagination_menu_pos="center",
            pagination_menu_height=dp(40),
            column_data=[
                ("ID", dp(30)),
                ("Nombre", dp(70)),
                ("Teléfono", dp(60)),
                ("Email", dp(90)),
            ],
            row_data=row_data,
            size_hint=(1, 1),
        )
        self.client_table.bind(on_row_press=self._on_client_row_press)

        content = MDBoxLayout(orientation="vertical", padding=(dp(12), dp(12)))
        content.add_widget(self.client_table)

        self.client_picker_dialog = MDDialog(
            title="Seleccionar cliente",
            type="custom",
            content_cls=content,
            size_hint=(None, None),
            width=min(Window.width * 0.92, dp(700)),
            auto_dismiss=True,
            buttons=[MDFlatButton(text="CERRAR", on_release=lambda *_: self.client_picker_dialog.dismiss())],
        )
        self.client_picker_dialog.open()

    def _on_client_row_press(self, table, row):
        try:
            index = row.index
        except Exception:
            return
        data = table.row_data[index]
        cid, name = int(data[0]), str(data[1])

        self.selected_client_id = cid
        self.selected_client_name = name
        self.new_client_mode = False
        self._show_history_banner(f"cliente #{cid}", name)

        if getattr(self, "client_picker_dialog", None):
            self.client_picker_dialog.dismiss()

    # ---------------- Historial de ventas ----------------
    def open_sales_history(self):
        rows = database.execute_query(
            """
            SELECT s.id AS id,
                   s.total AS total,
                   s.timestamp AS fecha,
                   c.name AS cliente,
                   s.client_id AS client_id
            FROM Sales s
            LEFT JOIN Clients c ON c.id = s.client_id
            ORDER BY s.id DESC
            LIMIT 30
            """,
            fetch="all"
        ) or []

        lst = MDList()
        for r in rows:
            titulo = f"Venta #{r.get('id')}"
            sub = f"${r.get('total', 0):.2f}"
            # cliente
            if r.get('cliente'):
                sub += f"  ·  {r['cliente']}"
            # fecha
            if r.get('fecha'):
                try:
                    nice = datetime.fromisoformat(str(r['fecha'])).strftime("%Y-%m-%d %H:%M")
                except Exception:
                    nice = str(r['fecha'])
                sub += f"  ·  {nice}"
            item = TwoLineListItem(text=titulo, secondary_text=sub)
            item.bind(on_release=lambda _w, row=r: self._pick_history(row))
            lst.add_widget(item)

        scroller = MDScrollView(size_hint=(1, None),
                                height=min(Window.height * 0.6, dp(520)),
                                do_scroll_x=False, do_scroll_y=True, bar_width=dp(3))
        scroller.add_widget(lst)

        self.history_dialog = MDDialog(
            title="Historial de ventas",
            type="custom",
            content_cls=scroller,
            size_hint=(None, None),
            width=min(Window.width * 0.92, dp(560)),
            auto_dismiss=True,
        )
        self.history_dialog.open()

    def _pick_history(self, row):
        if hasattr(self, "history_dialog") and self.history_dialog:
            self.history_dialog.dismiss()

        sale_id = row.get("id")
        client_name = row.get("cliente") or "Sin cliente"
        client_id = row.get("client_id") or 0

        self.selected_client_id = int(client_id) if client_id else 0
        self.selected_client_name = client_name
        self.new_client_mode = False

        self._show_history_banner(sale_id, client_name)

    # ---------------- Banner historial ----------------
    def _show_history_banner(self, sale_id, client_name):
        label = self.ids.history_label
        label.text = f"Venta seleccionada: #{sale_id} · Cliente: {client_name}"
        banner = self.ids.history_banner
        banner.height = dp(40)
        banner.opacity = 1

    def _clear_history_banner(self):
        banner = self.ids.history_banner
        self.ids.history_label.text = ""
        banner.height = 0
        banner.opacity = 0

    # ---------------- Salir ----------------
    def logout(self):
        self.manager.current = "login"
