
import os
import secrets
import sqlite3
from datetime import datetime
from pathlib import Path

from flask import (
    Flask, abort, flash, redirect, render_template,
    request, session, url_for
)

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "shoemarkaz.db"

app = Flask(__name__)
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "change-this-development-key-before-deployment"
)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

PRODUCTS = [
    {"id": 1, "name": "Messi F50 El Último Tango", "category": "Football", "price": 28999, "image": "/static/Images/messi-f50.jpg", "tag": "SPECIAL EDITION", "description": "A standout football boot inspired by the beautiful game. Designed for a confident look on the pitch."},
    {"id": 2, "name": "Classic Red Sneakers", "category": "Casual", "price": 4500, "image": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=1000&q=85", "tag": "BESTSELLER", "description": "A bold everyday sneaker with a clean, versatile silhouette."},
    {"id": 3, "name": "Premium White Sneakers", "category": "Sneakers", "price": 6000, "image": "https://images.unsplash.com/photo-1549298916-b41d501d3772?auto=format&fit=crop&w=1000&q=85", "tag": "POPULAR", "description": "Minimal white sneakers that pair easily with everyday outfits."},
    {"id": 4, "name": "Sport Running Shoes", "category": "Sports", "price": 5500, "image": "https://images.unsplash.com/photo-1608231387042-66d1773070a5?auto=format&fit=crop&w=1000&q=85", "tag": "", "description": "A sporty everyday option for active days and casual wear."},
    {"id": 5, "name": "Everyday Casual Shoes", "category": "Casual", "price": 3800, "image": "https://images.unsplash.com/photo-1495555961986-6d4c1ecb7be3?auto=format&fit=crop&w=1000&q=85", "tag": "VALUE PICK", "description": "An easy-to-style casual pair for your daily rotation."},
    {"id": 6, "name": "Street Style Sneakers", "category": "Sneakers", "price": 7500, "image": "https://images.unsplash.com/photo-1552346154-21d32810aba3?auto=format&fit=crop&w=1000&q=85", "tag": "", "description": "Street-inspired sneakers with a modern, standout look."},
    {"id": 7, "name": "Classic Sports Shoes", "category": "Sports", "price": 4800, "image": "https://images.unsplash.com/photo-1460353581641-37baddab0fa2?auto=format&fit=crop&w=1000&q=85", "tag": "", "description": "A versatile sports shoe for everyday comfort and style."},
]

SIZES = ["39", "40", "41", "42", "43", "44", "45"]
SHIPPING_FEE = 250


def db_connect():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with db_connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                address TEXT NOT NULL,
                city TEXT NOT NULL,
                notes TEXT DEFAULT '',
                subtotal INTEGER NOT NULL,
                shipping INTEGER NOT NULL,
                total INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                product_name TEXT NOT NULL,
                size TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                unit_price INTEGER NOT NULL,
                FOREIGN KEY(order_id) REFERENCES orders(id)
            )
        """)


init_db()


def get_product(product_id):
    return next(
        (p for p in PRODUCTS if p["id"] == product_id),
        None
    )


def get_cart_details():
    cart = session.get("cart", {})
    items = []
    subtotal = 0

    for key, quantity in cart.items():
        try:
            product_id, size = key.split("|", 1)
            product = get_product(int(product_id))
            quantity = int(quantity)
        except (ValueError, TypeError):
            continue

        if product and size in SIZES and 1 <= quantity <= 10:
            line_total = product["price"] * quantity

            items.append({
                "product": product,
                "size": size,
                "quantity": quantity,
                "subtotal": line_total,
                "key": key
            })

            subtotal += line_total

    return items, subtotal


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)

    return session["csrf_token"]


@app.context_processor
def inject_globals():
    return {
        "cart_count": sum(
            int(q) for q in session.get("cart", {}).values()
        ),
        "csrf_token": csrf_token,
        "current_year": datetime.now().year
    }


@app.before_request
def protect_post_requests():
    if request.method == "POST":
        submitted = request.form.get("csrf_token", "")
        saved = session.get("csrf_token", "")

        if not submitted or not saved or not secrets.compare_digest(
            submitted, saved
        ):
            abort(
                400,
                description="Your form session expired. Please go back and try again."
            )


@app.route("/")
def home():
    return render_template(
        "index.html",
        products=PRODUCTS[:3],
        hero_product=PRODUCTS[2],
        messi=PRODUCTS[0]
    )


@app.route("/shop")
def shop():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()

    filtered = PRODUCTS

    if query:
        filtered = [
            p for p in filtered
            if query.casefold() in (
                p["name"] + " " + p["category"]
            ).casefold()
        ]

    if category and category in {p["category"] for p in PRODUCTS}:
        filtered = [
            p for p in filtered
            if p["category"] == category
        ]

    return render_template(
        "shop.html",
        products=filtered,
        query=query,
        category=category,
        categories=sorted({p["category"] for p in PRODUCTS})
    )


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = get_product(product_id)

    if not product:
        abort(404)

    return render_template(
        "product.html",
        product=product,
        sizes=SIZES
    )


@app.route("/add-to-cart/<int:product_id>", methods=["POST"])
def add_to_cart(product_id):
    product = get_product(product_id)

    if not product:
        abort(404)

    size = request.form.get("size", "")

    try:
        quantity = int(request.form.get("quantity", "1"))
    except ValueError:
        quantity = 0

    if size not in SIZES or not 1 <= quantity <= 10:
        flash(
            "Please choose a shoe size and a quantity from 1 to 10.",
            "error"
        )
        return redirect(request.referrer or url_for("shop"))

    cart = session.get("cart", {})
    key = f"{product_id}|{size}"

    cart[key] = min(
        10,
        int(cart.get(key, 0)) + quantity
    )

    session["cart"] = cart

    flash(
        f"{product['name']} was added to your cart.",
        "success"
    )

    return redirect(request.referrer or url_for("shop"))


@app.route("/cart")
def view_cart():
    items, subtotal = get_cart_details()

    return render_template(
        "cart.html",
        cart_items=items,
        subtotal=subtotal,
        shipping=SHIPPING_FEE if items else 0,
        total=subtotal + (SHIPPING_FEE if items else 0)
    )


@app.route("/update-cart/<path:cart_key>", methods=["POST"])
def update_cart(cart_key):
    cart = session.get("cart", {})

    try:
        quantity = int(request.form.get("quantity", "1"))
    except ValueError:
        quantity = 0

    if cart_key in cart and 1 <= quantity <= 10:
        cart[cart_key] = quantity
        flash("Cart updated.", "success")
    else:
        flash(
            "Please enter a quantity between 1 and 10.",
            "error"
        )

    session["cart"] = cart

    return redirect(url_for("view_cart"))


@app.route("/remove-from-cart/<path:cart_key>", methods=["POST"])
def remove_from_cart(cart_key):
    cart = session.get("cart", {})
    cart.pop(cart_key, None)

    session["cart"] = cart

    flash("Item removed from your cart.", "success")

    return redirect(url_for("view_cart"))


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    items, subtotal = get_cart_details()

    if not items:
        flash(
            "Your cart is empty. Add a pair before checking out.",
            "error"
        )
        return redirect(url_for("shop"))

    total = subtotal + SHIPPING_FEE

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        city = request.form.get("city", "").strip()
        notes = request.form.get("notes", "").strip()

        if not all([name, phone, address, city]):
            flash(
                "Please complete all required delivery details.",
                "error"
            )

            return render_template(
                "checkout.html",
                cart_items=items,
                subtotal=subtotal,
                shipping=SHIPPING_FEE,
                total=total,
                form=request.form
            )

        if (
            len(name) > 100
            or len(phone) > 30
            or len(address) > 300
            or len(city) > 80
            or len(notes) > 500
        ):
            flash(
                "One of the fields is too long. Please check your details.",
                "error"
            )

            return render_template(
                "checkout.html",
                cart_items=items,
                subtotal=subtotal,
                shipping=SHIPPING_FEE,
                total=total,
                form=request.form
            )

        with db_connect() as db:
            cursor = db.execute(
                """
                INSERT INTO orders (
                    customer_name, phone, address, city,
                    notes, subtotal, shipping, total, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    name,
                    phone,
                    address,
                    city,
                    notes,
                    subtotal,
                    SHIPPING_FEE,
                    total,
                    datetime.now().isoformat(timespec="seconds")
                )
            )

            order_id = cursor.lastrowid

            for item in items:
                db.execute(
                    """
                    INSERT INTO order_items (
                        order_id, product_name, size,
                        quantity, unit_price
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        item["product"]["name"],
                        item["size"],
                        item["quantity"],
                        item["product"]["price"]
                    )
                )

        session["cart"] = {}

        return redirect(
            url_for("order_success", order_id=order_id)
        )

    return render_template(
        "checkout.html",
        cart_items=items,
        subtotal=subtotal,
        shipping=SHIPPING_FEE,
        total=total,
        form={}
    )


@app.route("/order-success/<int:order_id>")
def order_success(order_id):
    with db_connect() as db:
        order = db.execute(
            "SELECT * FROM orders WHERE id = ?",
            (order_id,)
        ).fetchone()

        order_items = db.execute(
            "SELECT * FROM order_items WHERE order_id = ?",
            (order_id,)
        ).fetchall()

    if not order:
        abort(404)

    return render_template(
        "success.html",
        order=order,
        order_items=order_items
    )


# ADMIN ORDERS PAGE
@app.route("/admin/orders", methods=["GET", "POST"])
def admin_orders():

    # Admin login
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        correct_username = os.environ.get("ADMIN_USERNAME", "")
        correct_password = os.environ.get("ADMIN_PASSWORD", "")

        if (
            correct_username
            and correct_password
            and secrets.compare_digest(username, correct_username)
            and secrets.compare_digest(password, correct_password)
        ):
            session["is_admin"] = True
            return redirect(url_for("admin_orders"))

        flash("Invalid username or password.", "error")

    # Show login page if not logged in
    if not session.get("is_admin"):
        return render_template(
            "admin.html",
            logged_in=False,
            orders=[]
        )

    # Load orders from database
    with db_connect() as db:
        order_rows = db.execute(
            "SELECT * FROM orders ORDER BY id DESC"
        ).fetchall()

        orders = []

        for order in order_rows:
            order_data = dict(order)

            items = db.execute(
                """
                SELECT * FROM order_items
                WHERE order_id = ?
                """,
                (order["id"],)
            ).fetchall()

            order_data["items"] = [
                dict(item) for item in items
            ]

            orders.append(order_data)

    return render_template(
        "admin.html",
        logged_in=True,
        orders=orders
    )


# ADMIN LOGOUT
@app.route("/admin/logout", methods=["POST"])
def admin_logout():
    session.pop("is_admin", None)
    return redirect(url_for("admin_orders"))


@app.errorhandler(400)
def bad_request(error):
    return render_template(
        "error.html",
        code=400,
        message=getattr(error, "description", "Bad request.")
    ), 400


@app.errorhandler(404)
def not_found(error):
    return render_template(
        "error.html",
        code=404,
        message="The page you're looking for could not be found."
    ), 404


if __name__ == "__main__":
    app.run(debug=True)
