from datetime import datetime, date
import csv
import os

from kivy.uix.screenmanager import Screen
from kivy.metrics import dp
from kivy.properties import BooleanProperty, StringProperty, ObjectProperty, NumericProperty

from kivymd.uix.datatables import MDDataTable
from kivymd.uix.menu import MDDropdownMenu
from kivymd.uix.pickers import MDDatePicker
from kivymd.toast import toast

import database  # usa execute_query, etc.


def _normalize_date(d: date, end: bool = False) -> str | None:
    if not d:
        return None
    return f"{d.isoformat()} {'23:59:59' if end else '00:00:00'}"


class ReportsScreen(Screen):
    """
    Reportes:
      - Ventas (método, cajero, fechas, orden, export)
      - Gastos a Proveedores (fechas, orden, export)
    Con anchos fijos en columnas.
    """

    # Estado
    report_generated = BooleanProperty(False)
    current_report = StringProperty("Ventas")  # "Ventas" | "Proveedores"

    # Rango de fechas
    date_from = ObjectProperty(allownone=True)  # date
    date_to = ObjectProperty(allownone=True)    # date

    # Filtros
    selected_payment = StringProperty("Todos")

    # 🔁 FIX: separar el id numérico (para SQL) del label mostrado en el botón
    selected_user_id = NumericProperty(0)          # 0 = Todos (ningún filtro)
    selected_user_label = StringProperty("Todos")  # para mostrar en el botón

    # Orden y tabla
    selected_sort = StringProperty("timestamp DESC")
    rows_per_page = NumericProperty(5)
    data_table = ObjectProperty(allownone=True)

    # ---------------- Ciclo de vida ----------------
    def on_pre_enter(self, *args):
        if not self.rows_per_page or self.rows_per_page < 1:
            self.rows_per_page = 5

    def on_enter(self, *args):
        if not hasattr(self, "menus_ready"):
            self._setup_menus()
            self.menus_ready = True
        if not self.report_generated:
            self.generate_report()

    # ---------------- Menús / Filtros ----------------
    def _setup_menus(self):
        # Tipo de reporte
        report_items = [
            {"text": "Ventas", "on_release": lambda *_: self.set_report_type("Ventas")},
            {"text": "Gastos a Proveedores", "on_release": lambda *_: self.set_report_type("Proveedores")},
        ]
        self.report_menu = MDDropdownMenu(caller=self.ids.report_filter, items=report_items, width_mult=5)
        self.ids.report_filter.set_item("Ventas")

        # Método de pago (Ventas)
        pm_items = ["Todos", "Efectivo", "Débito", "Crédito", "Mercado Pago"]
        self.payment_menu = MDDropdownMenu(
            caller=self.ids.payment_filter,
            items=[{"text": t, "on_release": (lambda _t=t: self.set_filter("payment", _t))} for t in pm_items],
            width_mult=4,
        )
        self.ids.payment_filter.set_item("Todos")

        # Usuario/Cajero (Ventas) — SOLO role='cajero'
        users = database.execute_query(
            "SELECT id, username FROM Users WHERE role = 'cajero' ORDER BY username",
            fetch="all"
        ) or []
        user_items = [{"text": "Todos", "on_release": (lambda *_: self.set_filter("user", 0, "Todos"))}]
        for u in users:
            uid, uname = int(u["id"]), str(u["username"])
            user_items.append({"text": uname, "on_release": (lambda _uid=uid, _uname=uname: self.set_filter("user", _uid, _uname))})
        self.user_menu = MDDropdownMenu(caller=self.ids.user_filter, items=user_items, width_mult=4)
        self.ids.user_filter.set_item("Todos")

        # Orden
        sort_items = [
            {"text": "Más recientes", "on_release": lambda *_: self.set_sort_order("timestamp DESC", "Más recientes")},
            {"text": "Más antiguos",  "on_release": lambda *_: self.set_sort_order("timestamp ASC", "Más antiguos")},
            {"text": "Total asc.",    "on_release": lambda *_: self.set_sort_order("total ASC", "Total asc.")},
            {"text": "Total desc.",   "on_release": lambda *_: self.set_sort_order("total DESC", "Total desc.")},
        ]
        self.sort_menu = MDDropdownMenu(caller=self.ids.sort_filter, items=sort_items, width_mult=4)
        self.ids.sort_filter.set_item("Más recientes")

        # Filas por página
        rows_items = [5, 10, 15, 20, 30, 50]
        self.rows_menu = MDDropdownMenu(
            caller=self.ids.rows_filter,
            items=[{"text": str(n), "on_release": (lambda _n=n: self.set_rows_per_page(_n))} for n in rows_items],
            width_mult=3,
        )
        self.ids.rows_filter.set_item(str(self.rows_per_page))

        # Botones de fechas
        self._update_date_buttons()

    def set_rows_per_page(self, n):
        self.rows_per_page = max(1, int(n))
        self.ids.rows_filter.set_item(str(self.rows_per_page))
        self.rows_menu.dismiss()
        self.generate_report()

    def set_report_type(self, value: str):
        self.current_report = value
        self.ids.report_filter.set_item("Ventas" if value == "Ventas" else "Gastos a Proveedores")
        self.report_menu.dismiss()
        self.generate_report()

    def set_filter(self, kind, value, label=None):
        if kind == "payment":
            self.selected_payment = value
            self.ids.payment_filter.set_item(value)
            self.payment_menu.dismiss()
        elif kind == "user":
            # value es el id del cajero; 0 = Todos
            self.selected_user_id = int(value) if value else 0
            self.selected_user_label = label or ("Todos" if self.selected_user_id == 0 else str(self.selected_user_id))
            self.ids.user_filter.set_item(self.selected_user_label)
            self.user_menu.dismiss()
        self.generate_report()

    def set_sort_order(self, sql_order, label):
        self.selected_sort = sql_order
        self.ids.sort_filter.set_item(label)
        self.sort_menu.dismiss()
        self.generate_report()

    # ---------------- Fechas ----------------
    def _update_date_buttons(self):
        self.ids.date_from_btn.text = self.date_from.isoformat() if self.date_from else "Desde"
        self.ids.date_to_btn.text = self.date_to.isoformat() if self.date_to else "Hasta"

    def open_date_picker(self, target="from"):
        picker = MDDatePicker(mode="picker")
        picker.bind(on_save=lambda inst, value, rng: self._on_date_selected(target, value))
        picker.open()

    def _on_date_selected(self, target, value):
        if target == "from":
            self.date_from = value
        else:
            self.date_to = value
        self._update_date_buttons()
        self.generate_report()

    def clear_dates(self):
        self.date_from = None
        self.date_to = None
        self._update_date_buttons()
        self.generate_report()

    # ---------------- Tabla ----------------
    def _build_table(self, column_data, row_data):
        self.ids.table_container.clear_widgets()
        self.data_table = None

        table = MDDataTable(
            size_hint=(1, 1),
            use_pagination=True,
            rows_num=self.rows_per_page,
            check=False,
            column_data=column_data,  # anchos fijos
            row_data=row_data,
        )
        self.ids.table_container.add_widget(table)
        self.data_table = table

    def _set_footer(self, count=0, total=0.0):
        self.ids.total_label.text = f"Registros: {count}"
        # Formato $ 1.234,56 estilo es-AR
        self.ids.sum_label.text = f"Suma: ${total:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")

    # ---------------- Generador central ----------------
    def generate_report(self):
        if self.current_report == "Ventas":
            self._generate_sales_report()
        else:
            self._generate_suppliers_report()
        self.report_generated = True

    # ---------------- Helpers SQL ----------------
    def _date_where_clause(self, column_alias: str):
        clauses, params = [], []
        if self.date_from:
            clauses.append(f"{column_alias} >= ?")
            params.append(_normalize_date(self.date_from, end=False))
        if self.date_to:
            clauses.append(f"{column_alias} <= ?")
            params.append(_normalize_date(self.date_to, end=True))
        return clauses, params

    # ---------------- Reporte: Ventas ----------------
    def _generate_sales_report(self):
        sql = """
            SELECT s.id, s.timestamp, u.username, s.payment_method, s.total
            FROM Sales s
            LEFT JOIN Users u ON u.id = s.user_id
        """
        where, params = [], []

        # Fechas
        c, p = self._date_where_clause("s.timestamp")
        where += c
        params += p

        # Método
        if self.selected_payment != "Todos":
            where.append("s.payment_method = ?")
            params.append(self.selected_payment)

        # Cajero (solo si se seleccionó uno; 0 = Todos)
        if self.selected_user_id > 0:
            where.append("s.user_id = ?")
            params.append(self.selected_user_id)

        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += f" ORDER BY s.{self.selected_sort}"

        rows = database.execute_query(sql, tuple(params), fetch="all") or []

        row_data, total_sum = [], 0.0
        for r in rows:
            try:
                ts = datetime.fromisoformat(r["timestamp"]).strftime("%Y-%m-%d %H:%M")
            except Exception:
                ts = str(r["timestamp"])
            total_sum += float(r["total"])
            row_data.append((
                f"#{r['id']}",
                ts,
                r.get("username") or "N/D",
                r.get("payment_method") or "N/D",
                f"${float(r['total']):.2f}",
            ))

        self._build_table(
            [("ID", dp(20)), ("Fecha y Hora", dp(60)), ("Cajero", dp(50)), ("Método", dp(50)), ("Total", dp(30))],
            row_data
        )
        self._set_footer(count=len(row_data), total=total_sum)

    # ---------------- Reporte: Gastos a Proveedores ----------------
    def _generate_suppliers_report(self):
        sql = """
            SELECT p.id,
                   p.timestamp,
                   pr.name AS provider_name,
                   (SELECT COUNT(*) FROM Purchase_Items pi WHERE pi.purchase_id = p.id) AS items_count,
                   p.total
            FROM Purchases p
            LEFT JOIN Providers pr ON pr.id = p.provider_id
        """
        where, params = [], []

        # Fechas
        c, p = self._date_where_clause("p.timestamp")
        where += c
        params += p

        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += f" ORDER BY p.{self.selected_sort}"

        rows = database.execute_query(sql, tuple(params), fetch="all") or []

        row_data, total_sum = [], 0.0
        for r in rows:
            try:
                ts = datetime.fromisoformat(r["timestamp"]).strftime("%Y-%m-%d %H:%M")
            except Exception:
                ts = str(r["timestamp"])
            total_sum += float(r["total"])
            row_data.append((
                f"#{r['id']}",
                ts,
                r.get("provider_name") or "N/D",
                str(r.get("items_count") or 0),
                f"${float(r['total']):.2f}",
            ))

        self._build_table(
            [("ID", dp(20)), ("Fecha y Hora", dp(60)), ("Proveedor", dp(60)), ("Ítems", dp(30)), ("Total", dp(30))],
            row_data
        )
        self._set_footer(count=len(row_data), total=total_sum)

    # ---------------- Exportar ----------------
    def export_csv(self):
        now_tag = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = f"export_{'ventas' if self.current_report=='Ventas' else 'proveedores'}_{now_tag}.csv"
        path = os.path.join(os.getcwd(), name)

        if not self.data_table:
            toast("No hay datos para exportar")
            return

        headers = [c[0] for c in self.data_table.column_data]
        rows = self.data_table.row_data

        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                for r in rows:
                    writer.writerow([str(x) for x in r])
            toast(f"Exportado: {name}")
        except Exception as e:
            toast(f"Error al exportar: {e}")
