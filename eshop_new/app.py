from flask import Flask, render_template, request, redirect, jsonify, session, flash
import sqlite3
import json
import logging
from datetime import datetime

app = Flask(__name__)
app.secret_key = "eshop_secret_2026"
logging.basicConfig(filename="ecommerce.log", level=logging.INFO)

# ================= DATABASE =================
def init_db():
    conn = sqlite3.connect("ecommerce.db")
    c = conn.cursor()

    c.execute("""CREATE TABLE IF NOT EXISTS stores(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT,
        banner_color TEXT DEFAULT '#6c63ff',
        logo_emoji TEXT DEFAULT '🏪',
        created_at TEXT
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        store_id INTEGER DEFAULT 1,
        name TEXT,
        price REAL,
        stock INTEGER,
        category TEXT DEFAULT 'Other',
        description TEXT,
        image_emoji TEXT DEFAULT '📦',
        FOREIGN KEY(store_id) REFERENCES stores(id)
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        store_id INTEGER DEFAULT 1,
        items TEXT,
        total REAL,
        status TEXT,
        created_at TEXT
    )""")

    # Migrations for existing DBs
    for col in [
        ("products", "store_id", "INTEGER DEFAULT 1"),
        ("products", "description", "TEXT"),
        ("products", "image_emoji", "TEXT DEFAULT '📦'"),
        ("products", "category", "TEXT DEFAULT 'Other'"),
        ("orders", "store_id", "INTEGER DEFAULT 1"),
        ("orders", "created_at", "TEXT"),
    ]:
        try:
            c.execute(f"ALTER TABLE {col[0]} ADD COLUMN {col[1]} {col[2]}")
            conn.commit()
        except:
            pass

    # Default store
    c.execute("SELECT COUNT(*) FROM stores")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO stores(name, description, banner_color, logo_emoji, created_at) VALUES(?,?,?,?,?)",
                  ("My E-Shop", "Pakistan's best online store!", "#6c63ff", "🛒", str(datetime.now())))
        conn.commit()

    # Seed products
    c.execute("SELECT COUNT(*) FROM products")
    if c.fetchone()[0] == 0:
        seed = [
            (1, "Samsung Galaxy A55",       89000,  15, "Phones",      "6.6\" Super AMOLED, 50MP camera", "📱"),
            (1, "iPhone 15",               299000,   8, "Phones",      "A16 Bionic chip, 48MP main camera", "📱"),
            (1, "Xiaomi Redmi Note 13",     62000,  20, "Phones",      "6.67\" AMOLED, 108MP camera", "📱"),
            (1, "Vivo V29",                 75000,  12, "Phones",      "50MP portrait camera, 80W charging", "📱"),
            (1, "Dell Laptop Core i5",     145000,  10, "Laptops",     "8GB RAM, 512GB SSD, 15.6\" FHD", "💻"),
            (1, "HP Laptop Core i3",        95000,  12, "Laptops",     "4GB RAM, 256GB SSD, Windows 11", "💻"),
            (1, "MacBook Air M2",          339000,   5, "Laptops",     "8GB RAM, 256GB SSD, 13.6\" Liquid Retina", "💻"),
            (1, "Lenovo IdeaPad Slim",      88000,   9, "Laptops",     "Ryzen 5, 8GB RAM, 512GB SSD", "💻"),
            (1, "Sony WH-1000XM5",          55000,  18, "Audio",       "Industry-leading noise canceling", "🎧"),
            (1, "JBL Bluetooth Speaker",    18500,  25, "Audio",       "20hr battery, waterproof IPX7", "🔊"),
            (1, "boAt Earbuds",              4500,  40, "Audio",       "True wireless, 40hr total battery", "🎵"),
            (1, "Samsung 4K Smart TV 43\"", 95000,   7, "TV & Home",   "Crystal UHD, HDR10+, Smart Hub", "📺"),
            (1, "Haier Refrigerator 14CFT", 85000,   6, "TV & Home",   "Inverter technology, twin cooling", "🧊"),
            (1, "Dawlance Microwave",        22000,  14, "TV & Home",   "30L, grill+microwave combo", "🍳"),
            (1, "Canon DSLR 200D",         145000,   4, "Cameras",     "24.1MP, 4K video, WiFi enabled", "📷"),
            (1, "DJI Mini 3 Drone",        175000,   3, "Cameras",     "4K/60fps, 38min flight time", "🚁"),
            (1, "GoPro Hero 12",            95000,   9, "Cameras",     "5.3K video, HyperSmooth 6.0", "🎥"),
            (1, "Logitech Wireless Mouse",   4200,  40, "Accessories", "2.4GHz, 18 month battery life", "🖱️"),
            (1, "Mechanical Keyboard",      12500,  22, "Accessories", "TKL layout, RGB backlit", "⌨️"),
            (1, "Anker USB-C Charger",       4500,  50, "Accessories", "65W GaN, foldable plug", "🔌"),
            (1, "Lenovo Gaming Chair",       35000,  11, "Accessories", "Lumbar support, 4D armrests", "🪑"),
        ]
        c.executemany(
            "INSERT INTO products(store_id, name, price, stock, category, description, image_emoji) VALUES(?,?,?,?,?,?,?)",
            seed
        )
        conn.commit()

    conn.close()

init_db()

# ================= PAYMENT =================
class CardPayment:
    def pay(self, amount): return f"Paid Rs {amount:,.0f} via Card ✅"
class JazzCash:
    def pay(self, amount): return f"Paid Rs {amount:,.0f} via JazzCash ✅"
class COD:
    def pay(self, amount): return f"Cash on Delivery Rs {amount:,.0f} 🚚"

class PaymentFactory:
    @staticmethod
    def get(method):
        return {"card": CardPayment(), "jazzcash": JazzCash(), "cod": COD()}.get(method, COD())

# ================= CART =================
class Cart:
    def __init__(self): self.items = []
    def add(self, pid, qty):
        conn = sqlite3.connect("ecommerce.db")
        c = conn.cursor()
        c.execute("SELECT * FROM products WHERE id=?", (pid,))
        p = c.fetchone()
        conn.close()
        if not p: return "Product not found"
        if p[3] < qty: return "Insufficient stock"
        for item in self.items:
            if item["id"] == p[0]:
                item["qty"] += qty
                return None
        self.items.append({"id": p[0], "name": p[1], "price": p[3], "qty": qty, "emoji": p[6] if len(p) > 6 else "📦"})
        return None
    def total(self): return sum(i["price"] * i["qty"] for i in self.items)
    def count(self): return sum(i["qty"] for i in self.items)

cart = Cart()

# ================= HELPERS =================
def get_db():
    conn = sqlite3.connect("ecommerce.db")
    conn.row_factory = sqlite3.Row
    return conn

# ================= ROUTES =================
@app.route("/")
def home():
    conn = get_db()
    store = conn.execute("SELECT * FROM stores WHERE id=1").fetchone()
    category = request.args.get("category", "All")
    search = request.args.get("q", "")
    if search:
        products = conn.execute("SELECT * FROM products WHERE name LIKE ? OR description LIKE ?",
                                (f"%{search}%", f"%{search}%")).fetchall()
    elif category != "All":
        products = conn.execute("SELECT * FROM products WHERE category=?", (category,)).fetchall()
    else:
        products = conn.execute("SELECT * FROM products").fetchall()
    categories = [r[0] for r in conn.execute("SELECT DISTINCT category FROM products ORDER BY category").fetchall()]
    # Category counts
    cat_counts = {r[0]: r[1] for r in conn.execute("SELECT category, COUNT(*) FROM products GROUP BY category").fetchall()}
    conn.close()
    return render_template("index.html", products=products, categories=categories,
                           active_cat=category, store=store, cart_count=cart.count(),
                           search=search, cat_counts=cat_counts)

@app.route("/store/setup", methods=["GET", "POST"])
def store_setup():
    conn = get_db()
    store = conn.execute("SELECT * FROM stores WHERE id=1").fetchone()
    if request.method == "POST":
        name = request.form["name"]
        desc = request.form.get("description", "")
        color = request.form.get("banner_color", "#6c63ff")
        emoji = request.form.get("logo_emoji", "🏪")
        conn2 = sqlite3.connect("ecommerce.db")
        conn2.execute("UPDATE stores SET name=?, description=?, banner_color=?, logo_emoji=? WHERE id=1",
                      (name, desc, color, emoji))
        conn2.commit()
        conn2.close()
        conn.close()
        return redirect("/")
    conn.close()
    return render_template("store_setup.html", store=store, cart_count=cart.count())

@app.route("/add_product", methods=["POST"])
def add_product():
    conn = sqlite3.connect("ecommerce.db")
    category = request.form.get("category") or request.form.get("custom_category") or "Other"
    desc = request.form.get("description", "")
    emoji = request.form.get("image_emoji", "📦")
    conn.execute("INSERT INTO products(store_id, name, price, stock, category, description, image_emoji) VALUES(?,?,?,?,?,?,?)",
                 (1, request.form["name"], float(request.form["price"]), int(request.form["stock"]), category, desc, emoji))
    conn.commit()
    conn.close()
    return redirect("/")

@app.route("/delete_product/<int:pid>", methods=["POST"])
def delete_product(pid):
    conn = sqlite3.connect("ecommerce.db")
    conn.execute("DELETE FROM products WHERE id=?", (pid,))
    conn.commit()
    conn.close()
    return redirect("/")

@app.route("/add_to_cart", methods=["POST"])
def add_to_cart():
    err = cart.add(int(request.form["id"]), int(request.form.get("qty", 1)))
    if err:
        return f"<script>alert('{err}');history.back();</script>"
    return redirect("/")

@app.route("/remove_from_cart/<int:idx>", methods=["POST"])
def remove_from_cart(idx):
    if 0 <= idx < len(cart.items):
        cart.items.pop(idx)
    return redirect("/cart")

@app.route("/cart")
def view_cart():
    store = get_db().execute("SELECT * FROM stores WHERE id=1").fetchone()
    return render_template("cart.html", cart=cart.items, total=cart.total(), store=store, cart_count=cart.count())

@app.route("/checkout", methods=["POST"])
def checkout():
    if not cart.items:
        return redirect("/cart")
    method = request.form["payment"]
    payment = PaymentFactory.get(method)
    result = payment.pay(cart.total())
    conn = sqlite3.connect("ecommerce.db")
    conn.execute("INSERT INTO orders(store_id, items, total, status, created_at) VALUES(?,?,?,?,?)",
                 (1, json.dumps(cart.items), cart.total(), "Processing", str(datetime.now())))
    conn.commit()
    order_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
    conn.close()
    invoice = {"order_id": order_id, "cart_items": list(cart.items), "total": cart.total(),
               "payment": result, "time": str(datetime.now())}
    with open(f"invoice_{order_id}.json", "w") as f:
        json.dump(invoice, f, indent=4)
    cart.items.clear()
    return render_template("order_success.html", order_id=order_id, result=result, invoice=invoice)

@app.route("/orders")
def orders():
    conn = get_db()
    store = conn.execute("SELECT * FROM stores WHERE id=1").fetchone()
    data = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("orders.html", orders=data, store=store, cart_count=cart.count())

@app.route("/ai_products")
def ai_products():
    conn = get_db()
    products = conn.execute("SELECT id, name, price, stock, category, description, image_emoji FROM products").fetchall()
    store = conn.execute("SELECT * FROM stores WHERE id=1").fetchone()
    conn.close()
    return jsonify({
        "store": {"name": store["name"], "description": store["description"]},
        "products": [{"id": p["id"], "name": p["name"], "price": p["price"],
                      "stock": p["stock"], "category": p["category"],
                      "description": p["description"], "emoji": p["image_emoji"]} for p in products]
    })

@app.route("/assistant")
def assistant():
    conn = get_db()
    store = conn.execute("SELECT * FROM stores WHERE id=1").fetchone()
    conn.close()
    return render_template("assistant.html", store=store, cart_count=cart.count())

if __name__ == "__main__":
    app.run(debug=True)
