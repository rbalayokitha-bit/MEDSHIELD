from flask import Flask, render_template, request, redirect, flash
import sqlite3
from datetime import date, datetime

app = Flask(__name__)
app.secret_key = "medshield_secret_key"


# 1. Database Connection
def get_db_connection():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn


# 2. Create Database Tables
def create_table():

    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS medicines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            expiry_date TEXT NOT NULL,
            start_date TEXT NOT NULL,
            notes TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS stock_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_id INTEGER,
            medicine_name TEXT,
            previous_quantity INTEGER,
            updated_quantity INTEGER,
            update_date TEXT
        )
    """)

    conn.commit()
    conn.close()


# 3. Dashboard
@app.route("/")
def index():

    conn = get_db_connection()

    medicines = conn.execute(
        "SELECT * FROM medicines"
    ).fetchall()

    conn.close()

    today = date.today()

    total = len(medicines)
    expired = 0
    expiring_soon = 0
    safe = 0
    low_stock = 0

    available_stock = 0
    low_stock_count = 0
    out_of_stock = 0

    for medicine in medicines:

        expiry = date.fromisoformat(medicine["expiry_date"])
        days_left = (expiry - today).days

        if days_left < 0:
            expired += 1

        elif days_left <= 30:
            expiring_soon += 1

        else:
            safe += 1

        if medicine["quantity"] < 5:
            low_stock += 1

        if medicine["quantity"] == 0:
            out_of_stock += 1

        elif medicine["quantity"] < 5:
            low_stock_count += 1

        else:
            available_stock += 1

    return render_template(
        "index.html",
        total=total,
        expired=expired,
        expiring_soon=expiring_soon,
        safe=safe,
        low_stock=low_stock,
        available_stock=available_stock,
        low_stock_count=low_stock_count,
        out_of_stock=out_of_stock,
        medicines=medicines
    )


# 4. Add Medicine
@app.route("/add-medicine", methods=["GET", "POST"])
def add_medicine():

    if request.method == "POST":

        name = request.form["name"].strip()
        category = request.form["category"]
        quantity = request.form["quantity"]
        expiry_date = request.form["expiry_date"]
        start_date = request.form["start_date"]
        notes = request.form.get("notes", "")

        try:

            quantity = int(quantity)

            if not name:
                flash("Medicine name cannot be empty!", "error")
                return redirect("/add-medicine")

            if quantity < 0:
                flash("Quantity cannot be negative!", "error")
                return redirect("/add-medicine")

            date.fromisoformat(expiry_date)
            date.fromisoformat(start_date)

            conn = get_db_connection()

            conn.execute("""
                INSERT INTO medicines
                (name, category, quantity, expiry_date, start_date, notes)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                name,
                category,
                quantity,
                expiry_date,
                start_date,
                notes
            ))

            conn.commit()
            conn.close()

            flash("Medicine added successfully!", "success")

            return redirect("/medicines")

        except (ValueError, TypeError):

            flash("Please enter valid medicine details!", "error")

            return redirect("/add-medicine")

    return render_template("add_medicine.html")


# 5. View All Medicines
@app.route("/medicines")
def medicines():

    selected_category = request.args.get("category", "")

    conn = get_db_connection()

    categories = conn.execute("""
        SELECT DISTINCT category
        FROM medicines
        ORDER BY category
    """).fetchall()

    if selected_category:

        medicine_list = conn.execute("""
            SELECT *
            FROM medicines
            WHERE category = ?
            ORDER BY id DESC
        """, (selected_category,)).fetchall()

    else:

        medicine_list = conn.execute("""
            SELECT *
            FROM medicines
            ORDER BY id DESC
        """).fetchall()

    conn.close()

    return render_template(
        "medicines.html",
        medicines=medicine_list,
        categories=categories,
        selected_category=selected_category
    )


# 6. Smart Medicine Expiry Checker
@app.route("/expiry")
def expiry():

    conn = get_db_connection()

    medicines = conn.execute("""
        SELECT *
        FROM medicines
        ORDER BY expiry_date
    """).fetchall()

    conn.close()

    today = date.today()

    updated_medicines = []

    for medicine in medicines:

        expiry_date = date.fromisoformat(
            medicine["expiry_date"]
        )

        days_left = (expiry_date - today).days

        if days_left < 0:
            status = "Expired"

        elif days_left <= 30:
            status = "Expiring Soon"

        else:
            status = "Safe"

        medicine_data = dict(medicine)

        medicine_data["days_left"] = days_left
        medicine_data["status"] = status

        updated_medicines.append(medicine_data)

    return render_template(
        "expiry.html",
        medicines=updated_medicines
    )


# 7. Duplicate Medicine Detection
@app.route("/duplicates")
def duplicates():

    conn = get_db_connection()

    duplicate_medicines = conn.execute("""
        SELECT *
        FROM medicines
        WHERE LOWER(TRIM(name)) IN (
            SELECT LOWER(TRIM(name))
            FROM medicines
            GROUP BY LOWER(TRIM(name))
            HAVING COUNT(*) > 1
        )
        ORDER BY name
    """).fetchall()

    conn.close()

    return render_template(
        "duplicates.html",
        medicines=duplicate_medicines
    )


# 8. Medicine Search
@app.route("/search")
def search():

    query = request.args.get("q", "").strip()

    conn = get_db_connection()

    if query:

        medicines = conn.execute("""
            SELECT *
            FROM medicines
            WHERE name LIKE ?
            ORDER BY name
        """, ("%" + query + "%",)).fetchall()

    else:
        medicines = []

    conn.close()

    return render_template(
        "search.html",
        medicines=medicines,
        query=query
    )


# 9. Delete Medicine
@app.route("/delete/<int:medicine_id>", methods=["POST"])
def delete_medicine(medicine_id):

    conn = get_db_connection()

    conn.execute("""
        DELETE FROM medicines
        WHERE id = ?
    """, (medicine_id,))

    conn.commit()
    conn.close()

    flash("Medicine deleted successfully!", "success")

    return redirect("/medicines")


# 10. Low Stock Alert
@app.route("/low-stock")
def low_stock():

    conn = get_db_connection()

    medicines = conn.execute("""
        SELECT *
        FROM medicines
        WHERE quantity < 5
        ORDER BY quantity ASC
    """).fetchall()

    conn.close()

    return render_template(
        "low_stock.html",
        medicines=medicines
    )


# 11. Edit / Update Medicine
@app.route("/edit/<int:medicine_id>", methods=["GET", "POST"])
def edit_medicine(medicine_id):

    conn = get_db_connection()

    medicine = conn.execute("""
        SELECT *
        FROM medicines
        WHERE id = ?
    """, (medicine_id,)).fetchone()

    if medicine is None:

        conn.close()

        flash("Medicine not found!", "error")

        return redirect("/medicines")

    if request.method == "POST":

        name = request.form["name"].strip()
        category = request.form["category"]
        quantity = request.form["quantity"]
        expiry_date = request.form["expiry_date"]
        start_date = request.form["start_date"]
        notes = request.form.get("notes", "")

        try:

            quantity = int(quantity)

            if not name:
                flash("Medicine name cannot be empty!", "error")
                conn.close()
                return redirect(f"/edit/{medicine_id}")

            if quantity < 0:
                flash("Quantity cannot be negative!", "error")
                conn.close()
                return redirect(f"/edit/{medicine_id}")

            date.fromisoformat(expiry_date)
            date.fromisoformat(start_date)

            previous_quantity = medicine["quantity"]

            # Update Medicine Details
            conn.execute("""
                UPDATE medicines
                SET name = ?,
                    category = ?,
                    quantity = ?,
                    expiry_date = ?,
                    start_date = ?,
                    notes = ?
                WHERE id = ?
            """, (
                name,
                category,
                quantity,
                expiry_date,
                start_date,
                notes,
                medicine_id
            ))

            # Record Stock History
            if previous_quantity != quantity:

                conn.execute("""
                    INSERT INTO stock_history (
                        medicine_id,
                        medicine_name,
                        previous_quantity,
                        updated_quantity,
                        update_date
                    )
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    medicine_id,
                    name,
                    previous_quantity,
                    quantity,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                ))

            conn.commit()
            conn.close()

            flash("Medicine updated successfully!", "success")

            return redirect("/medicines")

        except (ValueError, TypeError):

            conn.close()

            flash("Please enter valid medicine details!", "error")

            return redirect(f"/edit/{medicine_id}")

        except sqlite3.Error:

            conn.rollback()
            conn.close()

            flash("Database error while updating medicine!", "error")

            return redirect(f"/edit/{medicine_id}")

    conn.close()

    return render_template(
        "edit_medicine.html",
        medicine=medicine
    )


# 12. Stock History Page
@app.route("/stock-history")
def stock_history():

    conn = get_db_connection()

    history = conn.execute("""
        SELECT *
        FROM stock_history
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "stock_history.html",
        history=history
    )


# 13. Run Application
if __name__ == "__main__":

    create_table()

    app.run(debug=True)