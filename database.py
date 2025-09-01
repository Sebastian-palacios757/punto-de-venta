import sqlite3
import hashlib
from datetime import datetime, timedelta

DB_NAME = 'elbuenchorizo.db'

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def setup_database():
    conn = get_db_connection()
    cursor = conn.cursor()

    # --- Tablas base ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin', 'cajero'))
        );
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        );
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            purchase_price REAL NOT NULL,
            price REAL NOT NULL,
            stock REAL NOT NULL,
            barcode TEXT,
            category_id INTEGER,
            low_stock_threshold REAL DEFAULT 5,
            FOREIGN KEY (category_id) REFERENCES Categories(id)
        );
    ''')

    # Incluye client_id en la definición actual
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            total REAL NOT NULL,
            user_id INTEGER,
            payment_method TEXT,
            client_id INTEGER,
            FOREIGN KEY (user_id) REFERENCES Users(id),
            FOREIGN KEY (client_id) REFERENCES Clients(id)
        );
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Sale_Items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity REAL NOT NULL,
            price_per_unit REAL NOT NULL,
            FOREIGN KEY (sale_id) REFERENCES Sales(id),
            FOREIGN KEY (product_id) REFERENCES Products(id)
        );
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Providers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            contact_person TEXT,
            phone TEXT,
            email TEXT
        );
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Purchases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            provider_id INTEGER NOT NULL,
            timestamp TEXT NOT NULL,
            total REAL NOT NULL,
            FOREIGN KEY (provider_id) REFERENCES Providers(id)
        );
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Purchase_Items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            purchase_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity REAL NOT NULL,
            cost_price REAL NOT NULL,
            FOREIGN KEY (purchase_id) REFERENCES Purchases(id),
            FOREIGN KEY (product_id) REFERENCES Products(id)
        );
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS Clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT,
            email TEXT,
            notes TEXT
        );
    ''')

    # --- MIGRACIÓN: agregar client_id a Sales si falta (por DBs ya creadas) ---
    try:
        cols = cursor.execute("PRAGMA table_info(Sales)").fetchall()
        colnames = {c[1] for c in cols}
        if "client_id" not in colnames:
            cursor.execute("ALTER TABLE Sales ADD COLUMN client_id INTEGER;")
    except Exception as e:
        print(f"[setup_database] migración client_id: {e}")

    # --- Seeds iniciales ---
    if cursor.execute("SELECT COUNT(id) FROM Users").fetchone()[0] == 0:
        universal_password = '12345678'
        hashed_password = hashlib.sha256(universal_password.encode()).hexdigest()
        initial_users = [
            ('admin', hashed_password, 'admin'),
            ('sebastian', hashed_password, 'cajero'),
            ('laion', hashed_password, 'cajero'),
            ('mateo', hashed_password, 'cajero')
        ]
        cursor.executemany(
            "INSERT INTO Users (username, password, role) VALUES (?, ?, ?)",
            initial_users
        )

    if cursor.execute("SELECT COUNT(id) FROM Categories").fetchone()[0] == 0:
        cats = ['Carne Vacuna', 'Cerdo', 'Pollo', 'Embutidos', 'Otros']
        cursor.executemany("INSERT INTO Categories (name) VALUES (?)", [(c,) for c in cats])

    if cursor.execute("SELECT COUNT(id) FROM Products").fetchone()[0] == 0:
        initial_products = [
            ('Milanesa de Nalga', 1500, 2200, 50),
            ('Asado', 1800, 2600, 30),
            ('Vacío', 2000, 2900, 25),
            ('Chorizo', 900, 1400, 100),
            ('Morcilla', 800, 1300, 80),
            ('Pollo Entero', 700, 1100, 40),
            ('Pata Muslo', 750, 1200, 60)
        ]
        cursor.executemany(
            "INSERT INTO Products (name, purchase_price, price, stock) VALUES (?, ?, ?, ?)",
            initial_products
        )

    if cursor.execute("SELECT COUNT(id) FROM Providers").fetchone()[0] == 0:
        initial_providers = [
            ('Frigorífico Pampa', 'Carlos Gutierrez', '11-3456-7890', 'compras@pampa.com'),
            ('Distribuidora del Sur', 'Ana Lopez', '11-9876-5432', 'ventas@delsur.com.ar'),
            ('Avícola Tres Arroyos', 'Juan Perez', '11-1234-5678', 'pedidos@avicola3a.com')
        ]
        cursor.executemany(
            "INSERT INTO Providers (name, contact_person, phone, email) VALUES (?, ?, ?, ?)",
            initial_providers
        )

    # Ventas demo
    if cursor.execute("SELECT COUNT(id) FROM Sales").fetchone()[0] == 0:
        prices = {1: 2200, 2: 2600, 3: 2900, 4: 1400, 5: 1300, 6: 1100, 7: 1200}
        sales_to_add = [
            {'user_id': 2, 'payment': 'Efectivo', 'days_ago': 1, 'items': [(1, 1.5), (4, 2.0)]},
            {'user_id': 3, 'payment': 'Débito', 'days_ago': 0, 'items': [(2, 3.2)]},
            {'user_id': 4, 'payment': 'Crédito', 'days_ago': 2, 'items': [(3, 2.5)]},
            {'user_id': 2, 'payment': 'Mercado Pago', 'days_ago': 3, 'items': [(6, 2.0), (7, 4.0)]},
            {'user_id': 4, 'payment': 'Efectivo', 'days_ago': 0, 'items': [(5, 1.0)]},
            {'user_id': 3, 'payment': 'Crédito', 'days_ago': 1, 'items': [(1, 2.0)]},
            {'user_id': 2, 'payment': 'Efectivo', 'days_ago': 4, 'items': [(4, 5.0)]},
            {'user_id': 3, 'payment': 'Mercado Pago', 'days_ago': 2, 'items': [(7, 3.0)]},
            {'user_id': 4, 'payment': 'Débito', 'days_ago': 0, 'items': [(2, 4.5), (3, 1.8)]},
            {'user_id': 1, 'payment': 'Efectivo', 'days_ago': 5, 'items': [(1, 10.0)]},
            {'user_id': 3, 'payment': 'Débito', 'days_ago': 7, 'items': [(5, 2.5), (4, 3.0)]},
            {'user_id': 4, 'payment': 'Efectivo', 'days_ago': 8, 'items': [(6, 5.0)]},
            {'user_id': 2, 'payment': 'Crédito', 'days_ago': 9, 'items': [(2, 1.5)]},
            {'user_id': 3, 'payment': 'Efectivo', 'days_ago': 6, 'items': [(7, 2.2)]},
            {'user_id': 4, 'payment': 'Mercado Pago', 'days_ago': 7, 'items': [(1, 3.0), (2, 2.0), (4, 1.0)]},
            {'user_id': 2, 'payment': 'Débito', 'days_ago': 15, 'items': [(3, 5.0)]},
            {'user_id': 3, 'payment': 'Efectivo', 'days_ago': 20, 'items': [(4, 10.0)]},
            {'user_id': 4, 'payment': 'Crédito', 'days_ago': 25, 'items': [(6, 8.0)]},
            {'user_id': 1, 'payment': 'Mercado Pago', 'days_ago': 30, 'items': [(1, 0.5)]},
            {'user_id': 2, 'payment': 'Efectivo', 'days_ago': 18, 'items': [(2, 2.8), (5, 1.5)]}
        ]

        for sale in sales_to_add:
            total = sum(qty * prices[prod_id] for prod_id, qty in sale['items'])
            timestamp = (datetime.now() - timedelta(days=sale['days_ago'])).isoformat()

            # client_id queda NULL en los seeds
            cursor.execute(
                "INSERT INTO Sales (timestamp, total, user_id, payment_method) VALUES (?, ?, ?, ?)",
                (timestamp, total, sale['user_id'], sale['payment'])
            )
            sale_id = cursor.lastrowid

            for prod_id, qty in sale['items']:
                cursor.execute(
                    "INSERT INTO Sale_Items (sale_id, product_id, quantity, price_per_unit) VALUES (?, ?, ?, ?)",
                    (sale_id, prod_id, qty, prices[prod_id])
                )

    conn.commit()
    conn.close()

def execute_query(query, params=(), fetch=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(query, params)
        if fetch == 'one':
            result = cursor.fetchone()
            return dict(result) if result else None
        elif fetch == 'all':
            results = cursor.fetchall()
            return [dict(row) for row in results]
        else:
            conn.commit()
            return cursor.lastrowid
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        return None
    finally:
        conn.close()

def get_dashboard_summary():
    summary = {'total_sales': 0.0, 'total_purchases': 0.0, 'inventory_value': 0.0, 'product_count': 0}
    try:
        sales_res = execute_query("SELECT SUM(total) as total FROM Sales", fetch='one')
        if sales_res and sales_res['total']:
            summary['total_sales'] = sales_res['total']
        purchases_res = execute_query("SELECT SUM(total) as total FROM Purchases", fetch='one')
        if purchases_res and purchases_res['total']:
            summary['total_purchases'] = purchases_res['total']
        inv_res = execute_query("SELECT SUM(stock * purchase_price) as value, COUNT(id) as count FROM Products", fetch='one')
        if inv_res:
            summary['inventory_value'] = inv_res['value'] or 0.0
            summary['product_count'] = inv_res['count'] or 0
    except Exception as e:
        print(f"Error al obtener el resumen del dashboard: {e}")
    return summary

def get_daily_sales_total():
    today = datetime.now().strftime("%Y-%m-%d")
    result = execute_query(
        "SELECT SUM(total) as daily_total FROM Sales WHERE date(timestamp) = ?",
        (today,),
        fetch='one'
    )
    return result['daily_total'] if result and result['daily_total'] else 0.0

def record_sale(cart_data, sale_details):
    """
    sale_details: {method, total, surcharge, card_type?, installments?, user_id?, client_id?}
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO Sales (timestamp, total, user_id, payment_method, client_id) VALUES (?, ?, ?, ?, ?)",
            (
                datetime.now().isoformat(),
                sale_details.get('total', 0.0),
                sale_details.get('user_id'),
                sale_details.get('method'),
                sale_details.get('client_id')
            )
        )
        sale_id = cursor.lastrowid
        if not sale_id:
            raise sqlite3.Error("No se pudo obtener el ID de la nueva venta.")

        for prod_id, data in cart_data.items():
            cursor.execute(
                "INSERT INTO Sale_Items (sale_id, product_id, quantity, price_per_unit) VALUES (?, ?, ?, ?)",
                (sale_id, prod_id, data['quantity'], data['price'])
            )
            cursor.execute(
                "UPDATE Products SET stock = stock - ? WHERE id = ?",
                (data['quantity'], prod_id)
            )

        conn.commit()
        return True
    except sqlite3.Error as e:
        print(f"Error en la transacción de la venta: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def record_purchase(provider_id, items):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        total_cost = sum(item['quantity'] * item['cost'] for item in items)
        cursor.execute(
            "INSERT INTO Purchases (provider_id, timestamp, total) VALUES (?, ?, ?)",
            (provider_id, datetime.now().isoformat(), total_cost)
        )
        purchase_id = cursor.lastrowid
        for item in items:
            cursor.execute(
                "INSERT INTO Purchase_Items (purchase_id, product_id, quantity, cost_price) VALUES (?, ?, ?, ?)",
                (purchase_id, item['product_id'], item['quantity'], item['cost'])
            )
            cursor.execute(
                "UPDATE Products SET stock = stock + ? WHERE id = ?",
                (item['quantity'], item['product_id'])
            )
        conn.commit()
        return True
    except sqlite3.Error as e:
        print(f"Error al registrar la compra: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def update_all_prices_by_percentage(percentage):
    multiplier = 1 + (percentage / 100.0)
    query = "UPDATE Products SET price = price * ?"
    execute_query(query, (multiplier,))

# ==========================
#  SEED: PROVEEDORES Y COMPRAS
# ==========================
def seed_purchases_demo():
    """
    Inserta compras de ejemplo en Providers y Products ya existentes.
    """
    prov_pampa = execute_query("SELECT id FROM Providers WHERE name = ?", ("Frigorífico Pampa",), fetch="one")["id"]
    prov_sur   = execute_query("SELECT id FROM Providers WHERE name = ?", ("Distribuidora del Sur",), fetch="one")["id"]
    prov_avic  = execute_query("SELECT id FROM Providers WHERE name = ?", ("Avícola Tres Arroyos",), fetch="one")["id"]

    prod_milanesa = execute_query("SELECT id FROM Products WHERE name = ?", ("Milanesa de Nalga",), fetch="one")["id"]
    prod_asado    = execute_query("SELECT id FROM Products WHERE name = ?", ("Asado",), fetch="one")["id"]
    prod_chorizo  = execute_query("SELECT id FROM Products WHERE name = ?", ("Chorizo",), fetch="one")["id"]
    prod_morcilla = execute_query("SELECT id FROM Products WHERE name = ?", ("Morcilla",), fetch="one")["id"]
    prod_pollo    = execute_query("SELECT id FROM Products WHERE name = ?", ("Pollo Entero",), fetch="one")["id"]
    prod_pata     = execute_query("SELECT id FROM Products WHERE name = ?", ("Pata Muslo",), fetch="one")["id"]

    record_purchase(prov_pampa, [
        {"product_id": prod_milanesa, "quantity": 10, "cost": 1500.00},
        {"product_id": prod_asado,    "quantity": 5,  "cost": 1800.00},
        {"product_id": prod_chorizo,  "quantity": 20, "cost": 900.00},
    ])

    record_purchase(prov_sur, [
        {"product_id": prod_pollo,    "quantity": 30, "cost": 700.00},
        {"product_id": prod_pata,     "quantity": 15, "cost": 750.00},
        {"product_id": prod_morcilla, "quantity": 10, "cost": 800.00},
    ])

    record_purchase(prov_avic, [
        {"product_id": prod_pollo,   "quantity": 20, "cost": 700.00},
        {"product_id": prod_pata,    "quantity": 10, "cost": 750.00},
        {"product_id": prod_chorizo, "quantity": 12, "cost": 900.00},
    ])

    print("✔ Compras demo insertadas en Purchases y Purchase_Items")

if __name__ == "__main__":
    try:
        setup_database()
    except Exception as e:
        print(f"[setup_database] Aviso: {e}")

    seed_purchases_demo()
