# invocify
import mysql.connector
from mysql.connector import errorcode
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime
import uuid
import hashlib
import random
import sys
import getpass
DB_HOST = "localhost"
DB_USER = "root"
DB_PASS = "123"
DB_NAME = "DemoStoreDB"

CURRENCY_SYMBOL = "₹"
DISCOUNT_CODES = {
    "SAVE5": Decimal("5.00"),
    "SAVE10": Decimal("10.00"),
    "WELCOME": Decimal("50.00")
}
def money(v):
    if v is None:
        v = Decimal("0.00")
    if not isinstance(v, Decimal):
        v = Decimal(str(v))
    return v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def hash_password(plain: str) -> str:
    return hashlib.sha256(plain.encode("utf-8")).hexdigest()

def generate_invoice_no(cursor):
    today = datetime.now().strftime("%Y%m%d")
    cursor.execute(
        "SELECT COUNT(*) FROM Sales WHERE DATE(sale_date) = CURDATE()"
    )
    count_today = cursor.fetchone()[0] or 0
    seq = f"{count_today + 1:04d}"
    return f"INV-{today}-{seq}"

def banner(title: str):
    line = "-" * 73
    print("\n" + line)
    print(title.center(73))
    print(line)
def connect_server():
    try:
        return mysql.connector.connect(
            host=DB_HOST, user=DB_USER, password=DB_PASS
        )
    except mysql.connector.Error as err:
        print(f"Error connecting to MySQL server: {err}")
        return None

def connect_db():
    try:
        return mysql.connector.connect(
            host=DB_HOST, user=DB_USER, password=DB_PASS, database=DB_NAME
        )
    except mysql.connector.Error as err:
        print(f"Error connecting to database '{DB_NAME}': {err}")
        return None

def create_database_if_needed():
    conn = connect_server()
    if not conn:
        sys.exit(1)
    cur = conn.cursor()
    cur.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
    conn.commit()
    cur.close()
    conn.close()

def create_tables_and_seed():
    conn = connect_db()
    if not conn:
        sys.exit(1)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS Users (
            user_id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(50) UNIQUE NOT NULL,
            password_hash VARCHAR(64) NOT NULL,
            role VARCHAR(20) DEFAULT 'admin',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS Customers (
            customer_id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            phone VARCHAR(20),
            email VARCHAR(100) UNIQUE,
            address VARCHAR(255),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS Products (
            product_id INT AUTO_INCREMENT PRIMARY KEY,
            sku VARCHAR(50) UNIQUE NOT NULL,
            name VARCHAR(150) NOT NULL,
            category VARCHAR(100),
            price DECIMAL(10,2) NOT NULL,
            tax_rate DECIMAL(5,2) DEFAULT 0.00, -- GST percentage
            stock INT DEFAULT 0,
            reorder_level INT DEFAULT 5,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS Sales (
            sale_id INT AUTO_INCREMENT PRIMARY KEY,
            invoice_no VARCHAR(30) UNIQUE NOT NULL,
            customer_id INT,
            sale_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            subtotal DECIMAL(10,2) NOT NULL,
            tax_total DECIMAL(10,2) NOT NULL,
            discount DECIMAL(10,2) NOT NULL,
            grand_total DECIMAL(10,2) NOT NULL,
            payment_method VARCHAR(20) NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES Customers(customer_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS SaleItems (
            sale_item_id INT AUTO_INCREMENT PRIMARY KEY,
            sale_id INT NOT NULL,
            product_id INT NOT NULL,
            quantity INT NOT NULL,
            unit_price DECIMAL(10,2) NOT NULL,
            tax_rate DECIMAL(5,2) NOT NULL,
            line_total DECIMAL(10,2) NOT NULL,
            FOREIGN KEY (sale_id) REFERENCES Sales(sale_id),
            FOREIGN KEY (product_id) REFERENCES Products(product_id)
        )
    """)

    cur.execute("SELECT COUNT(*) FROM Users")
    if (cur.fetchone()[0] or 0) == 0:
        cur.execute(
            "INSERT INTO Users (username, password_hash, role) VALUES (%s, %s, %s)",
            ("admin", hash_password("admin123"), "admin")
        )

    cur.execute("SELECT COUNT(*) FROM Products")
    if (cur.fetchone()[0] or 0) == 0:
        seed_products = [
            ("SKU-TEA-ASSAM-250", "Assam Tea 250g", "Grocery", Decimal("199.00"), Decimal("5.00"), 50, 10),
            ("SKU-SHMP-HAIR200", "Herbal Shampoo 200ml", "Personal Care", Decimal("149.00"), Decimal("18.00"), 40, 8),
            ("SKU-NB-1R-160", "Notebook Ruled 160pg", "Stationery", Decimal("79.00"), Decimal("12.00"), 100, 20),
            ("SKU-PEN-BLK-10", "Ball Pen Black (Pack of 10)", "Stationery", Decimal("99.00"), Decimal("12.00"), 60, 12),
            ("SKU-CHOC-55", "Dark Chocolate 55%", "Snacks", Decimal("120.00"), Decimal("18.00"), 35, 5),
        ]
        cur.executemany("""
            INSERT INTO Products (sku, name, category, price, tax_rate, stock, reorder_level)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, seed_products)

    cur.execute("SELECT COUNT(*) FROM Customers")
    if (cur.fetchone()[0] or 0) == 0:
        cur.execute("""
            INSERT INTO Customers (name, phone, email, address)
            VALUES (%s, %s, %s, %s)
        """, ("Walk-in Customer", None, None, "In-store"))

    conn.commit()
    cur.close()
    conn.close()

def admin_login():
    banner("Admin Login")
    username = input("Username: ").strip()
    password = getpass.getpass("Password: ").strip()

    conn = connect_db()
    cur = conn.cursor()
    cur.execute("SELECT password_hash FROM Users WHERE username = %s", (username,))
    row = cur.fetchone()
    cur.close()
    conn.close()

    if not row:
        print("Invalid credentials.")
        return False
    return hash_password(password) == row[0]

def add_product():
    banner("Add Product")
    sku = input("SKU: ").strip()
    name = input("Name: ").strip()
    category = input("Category: ").strip()
    try:
        price = money(input("Price: ").strip())
        tax_rate = money(input("GST % (e.g., 5 or 18): ").strip())
        stock = int(input("Opening Stock: ").strip())
        reorder_level = int(input("Reorder Level: ").strip())
    except Exception:
        print("Invalid input. Please enter numeric values for price, tax, stock, reorder.")
        return

    conn = connect_db()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO Products (sku, name, category, price, tax_rate, stock, reorder_level)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (sku, name, category, price, tax_rate, stock, reorder_level))
        conn.commit()
        print("Product added successfully.")
    except mysql.connector.Error as err:
        print(f"Error adding product: {err}")
    finally:
        cur.close()
        conn.close()

def view_products():
    banner("Products")
    conn = connect_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT product_id, sku, name, category, price, tax_rate, stock, reorder_level
        FROM Products ORDER BY name
    """)
    rows = cur.fetchall()
    if not rows:
        print("No products found.")
    else:
        print(f"{'ID':<4} {'SKU':<18} {'Name':<28} {'Cat':<12} {'Price':>8} {'GST%':>6} {'Stock':>7} {'Reord':>5}")
        print("-" * 93)
        for r in rows:
            pid, sku, name, cat, price, tax, stock, reorder = r
            print(f"{pid:<4} {sku:<18} {name:<28} {cat:<12} {money(price):>8} {money(tax):>6} {stock:>7} {reorder:>5}")
    cur.close()
    conn.close()
def add_customer():
    banner("Add Customer")
    name = input("Name: ").strip()
    phone = input("Phone: ").strip()
    email = input("Email: ").strip() or None
    address = input("Address: ").strip()
    conn = connect_db()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO Customers (name, phone, email, address)
            VALUES (%s, %s, %s, %s)
        """, (name, phone, email, address))
        conn.commit()
        print("Customer added.")
    except mysql.connector.Error as err:
        print(f"Error: {err}")
    finally:
        cur.close(); conn.close()

def list_customers():
    banner("Customers")
    conn = connect_db()
    cur = conn.cursor()
    cur.execute("SELECT customer_id, name, phone, email FROM Customers ORDER BY name")
    rows = cur.fetchall()
    if not rows:
        print("No customers found.")
    else:
        print(f"{'ID':<4} {'Name':<28} {'Phone':<14} {'Email':<28}")
        print("-" * 78)
        for r in rows:
            print(f"{r[0]:<4} {r[1]:<28} {str(r[2] or ''):<14} {str(r[3] or ''):<28}")
    cur.close(); conn.close()
def print_invoice(invoice, customer, items, totals):
    banner("INVOICE")
    print(f"Invoice No: {invoice['invoice_no']}")
    print(f"Date      : {invoice['date']}")
    print(f"Customer  : {customer['name']}  Phone: {customer.get('phone') or '-'}")
    print("-" * 73)
    print(f"{'Item':<28} {'Qty':>3} {'Price':>9} {'GST%':>6} {'Line Total':>12}")
    print("-" * 73)
    for it in items:
        print(f"{it['name']:<28} {it['qty']:>3} {CURRENCY_SYMBOL}{money(it['unit_price']):>8} {money(it['tax_rate']):>6}% {CURRENCY_SYMBOL}{money(it['line_total']):>11}")
    print("-" * 73)
    print(f"{'Subtotal':<45}{CURRENCY_SYMBOL}{money(totals['subtotal']):>12}")
    print(f"{'Tax Total':<45}{CURRENCY_SYMBOL}{money(totals['tax_total']):>12}")
    if totals['discount'] > 0:
        print(f"{'Discount':<45}-{CURRENCY_SYMBOL}{money(totals['discount']):>11}")
    print(f"{'Grand Total':<45}{CURRENCY_SYMBOL}{money(totals['grand_total']):>12}")
    print(f"{'Payment Method':<45}{invoice['payment_method']}")
    print("-" * 73)
    print("Thank you for shopping with us!")

def choose_customer(cur):
    print("\nSelect Customer:")
    cur.execute("SELECT customer_id, name FROM Customers ORDER BY name")
    rows = cur.fetchall()
    for r in rows:
        print(f"{r[0]}: {r[1]}")
    cid = input("Enter Customer ID (or leave blank for Walk-in): ").strip()
    if not cid:
        cur.execute("SELECT customer_id, name, phone FROM Customers WHERE name='Walk-in Customer' LIMIT 1")
        row = cur.fetchone()
        return row[0], {"name": row[1], "phone": row[2]}
    if not cid.isdigit():
        print("Invalid customer ID.")
        return None, None
    cur.execute("SELECT customer_id, name, phone FROM Customers WHERE customer_id = %s", (int(cid),))
    row = cur.fetchone()
    if not row:
        print("Customer not found.")
        return None, None
    return row[0], {"name": row[1], "phone": row[2]}

def new_sale():
    banner("New Sale")
    conn = connect_db()
    conn.start_transaction()
    try:
        cur = conn.cursor()

        customer_id, customer = choose_customer(cur)
        if not customer:
            conn.rollback()
            cur.close(); conn.close()
            return

        invoice_no = generate_invoice_no(cur)
        items = []
        subtotal = Decimal("0.00")
        tax_total = Decimal("0.00")

        while True:
            print("\nAdd Item")
            pid = input("Product ID (blank to finish): ").strip()
            if pid == "":
                break
            if not pid.isdigit():
                print("Invalid Product ID.")
                continue
            qty_s = input("Quantity: ").strip()
            if not qty_s.isdigit() or int(qty_s) <= 0:
                print("Quantity must be a positive integer.")
                continue
            qty = int(qty_s)

            cur.execute("""
                SELECT product_id, name, price, tax_rate, stock
                FROM Products WHERE product_id = %s
            """, (int(pid),))
            pr = cur.fetchone()
            if not pr:
                print("Product not found.")
                continue
            product_id, pname, unit_price, tax_rate, stock = pr
            if stock < qty:
                print(f"Insufficient stock. Available: {stock}")
                continue

            unit_price = money(unit_price)
            tax_rate = money(tax_rate)
            line_base = unit_price * qty
            line_tax = (line_base * tax_rate) / Decimal("100.00")
            line_total = line_base + line_tax

            items.append({
                "product_id": product_id,
                "name": pname,
                "qty": qty,
                "unit_price": unit_price,
                "tax_rate": tax_rate,
                "line_total": line_total
            })

            subtotal += line_base
            tax_total += line_tax

        if not items:
            print("No items added. Sale cancelled.")
            conn.rollback()
            cur.close(); conn.close()
            return

        discount_code = input("Discount code (optional): ").strip().upper()
        discount = DISCOUNT_CODES.get(discount_code, Decimal("0.00"))

        payment_method = input("Payment method (Cash/Card/UPI): ").strip().title()
        if payment_method not in {"Cash", "Card", "Upi", "UPI"}:
            print("Invalid payment method. Defaulting to Cash.")
            payment_method = "Cash"

        grand_total = (subtotal + tax_total) - discount
        if grand_total < 0:
            grand_total = Decimal("0.00")
        cur.execute("""
            INSERT INTO Sales (invoice_no, customer_id, subtotal, tax_total, discount, grand_total, payment_method)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (invoice_no, int(customer_id) if customer_id else None,
              money(subtotal), money(tax_total), money(discount), money(grand_total), payment_method))
        sale_id = cur.lastrowid
        for it in items:
            cur.execute("""
                INSERT INTO SaleItems (sale_id, product_id, quantity, unit_price, tax_rate, line_total)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (sale_id, it["product_id"], it["qty"], money(it["unit_price"]),
                  money(it["tax_rate"]), money(it["line_total"])))
            cur.execute("""
                UPDATE Products SET stock = stock - %s WHERE product_id = %s
            """, (it["qty"], it["product_id"]))

        conn.commit()
        invoice = {
            "invoice_no": invoice_no,
            "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "payment_method": payment_method
        }
        totals = {
            "subtotal": money(subtotal),
            "tax_total": money(tax_total),
            "discount": money(discount),
            "grand_total": money(grand_total)
        }
        print_invoice(invoice, customer, items, totals)
        cur.execute("""
            SELECT name, stock, reorder_level FROM Products
            WHERE stock <= reorder_level ORDER BY name
        """)
        alerts = cur.fetchall()
        if alerts:
            print("\nReorder Alerts:")
            for a in alerts:
                print(f"- {a[0]} | Stock: {a[1]} | Reorder Level: {a[2]}")
    except mysql.connector.Error as err:
        conn.rollback()
        print(f"Sale failed: {err}")
    finally:
        cur.close()
        conn.close()

def sales_report():
    banner("Sales Report (Recent)")
    conn = connect_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT s.invoice_no, s.sale_date, c.name, s.grand_total, s.payment_method
        FROM Sales s
        LEFT JOIN Customers c ON s.customer_id = c.customer_id
        ORDER BY s.sale_date DESC
        LIMIT 20
    """)
    rows = cur.fetchall()
    if not rows:
        print("No sales yet.")
    else:
        print(f"{'Invoice':<18} {'Date':<19} {'Customer':<24} {'Total':>10} {'Pay':>6}")
        print("-" * 80)
        for r in rows:
            inv, dt, cname, total, pm = r
            print(f"{inv:<18} {dt:%Y-%m-%d %H:%M:%S} {str(cname or 'Walk-in'):<24} {CURRENCY_SYMBOL}{money(total):>9} {pm:>6}")
    cur.close(); conn.close()

def menu():
    create_database_if_needed()
    create_tables_and_seed()

    if not admin_login():
        return

    while True:
        banner("Demo Store - Main Menu")
        print("1. Add Product")
        print("2. View Products")
        print("3. Add Customer")
        print("4. List Customers")
        print("5. New Sale")
        print("6. Sales Report")
        print("7. Exit")
        choice = input("Enter choice: ").strip()

        if choice == "1":
            add_product()
        elif choice == "2":
            view_products()
        elif choice == "3":
            add_customer()
        elif choice == "4":
            list_customers()
        elif choice == "5":
            new_sale()
        elif choice == "6":
            sales_report()
        elif choice == "7":
            print("Goodbye!")
            break
        else:
            print("Invalid choice. Please enter 1-7.")

if __name__ == "__main__":
    menu()
