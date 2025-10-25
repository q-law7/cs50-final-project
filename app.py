import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, session, url_for, jsonify, flash
from werkzeug.security import generate_password_hash, check_password_hash
from helpers import login_required, money

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-key")
app.config["DATABASE"] = os.environ.get("DATABASE", "budget.db")

# ========= DB =========
def get_db():
    conn = sqlite3.connect(app.config["DATABASE"])
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    schema = """
    PRAGMA foreign_keys = ON;
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        hash TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS groups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        owner_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(owner_id) REFERENCES users(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS group_members (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        group_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        UNIQUE(group_id, user_id),
        FOREIGN KEY(group_id) REFERENCES groups(id) ON DELETE CASCADE,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        group_id INTEGER,
        ttype TEXT CHECK(ttype IN ('income','expense')) NOT NULL,
        amount REAL NOT NULL CHECK(amount >= 0),
        category TEXT NOT NULL,
        description TEXT,
        tdate DATE DEFAULT (DATE('now')),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY(group_id) REFERENCES groups(id) ON DELETE SET NULL
    );
    """
    conn = get_db()
    conn.executescript(schema)
    conn.commit()
    conn.close()

# ========= Routes =========

@app.route("/")
def index():
    if session.get("user_id"):
        return redirect("/dashboard")
    return redirect("/login")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template("register.html")

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    confirm = request.form.get("confirm", "")

    if not username or not password or not confirm:
        flash("املأ جميع الحقول.", "danger")
        return render_template("register.html")
    if password != confirm:
        flash("كلمتا المرور غير متطابقتين.", "danger")
        return render_template("register.html")

    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO users (username, hash) VALUES (?, ?)",
                    (username, generate_password_hash(password)))
        conn.commit()
    except sqlite3.IntegrityError:
        flash("اسم المستخدم موجود.", "danger")
        return render_template("register.html")
    finally:
        conn.close()

    flash("تم إنشاء الحساب. سجّل الدخول الآن.", "success")
    return redirect("/login")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html")

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = cur.fetchone()
    conn.close()

    if not user or not check_password_hash(user["hash"], password):
        flash("بيانات الدخول غير صحيحة.", "danger")
        return render_template("login.html")

    session["user_id"] = user["id"]
    session["username"] = user["username"]
    return redirect("/dashboard")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/dashboard")
@login_required
def dashboard():
    uid = session["user_id"]
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, ttype, amount, category, description, tdate
        FROM transactions
        WHERE user_id = ? AND group_id IS NULL
        ORDER BY tdate DESC, id DESC
    """, (uid,))
    txs = cur.fetchall()

    cur.execute("SELECT COALESCE(SUM(amount),0) AS income FROM transactions WHERE user_id=? AND group_id IS NULL AND ttype='income'", (uid,))
    income = cur.fetchone()["income"]
    cur.execute("SELECT COALESCE(SUM(amount),0) AS expense FROM transactions WHERE user_id=? AND group_id IS NULL AND ttype='expense'", (uid,))
    expense = cur.fetchone()["expense"]
    balance = (income or 0) - (expense or 0)
    conn.close()

    return render_template("dashboard.html", transactions=txs, income=money(income), expense=money(expense), balance=money(balance))

@app.route("/add", methods=["GET", "POST"])
@login_required
def add():
    if request.method == "GET":
        return render_template("add.html")

    uid = session["user_id"]
    ttype = request.form.get("ttype")
    amount = request.form.get("amount")
    category = request.form.get("category", "Other").strip()
    description = request.form.get("description", "").strip()
    tdate = request.form.get("tdate") or datetime.now().strftime("%Y-%m-%d")

    try:
        amount_val = float(amount)
        if amount_val < 0:
            raise ValueError
    except Exception:
        flash("أدخل مبلغًا صحيحًا (موجب).", "danger")
        return render_template("add.html")

    if ttype not in ("income", "expense"):
        flash("نوع العملية غير صحيح.", "danger")
        return render_template("add.html")

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO transactions (user_id, group_id, ttype, amount, category, description, tdate)
        VALUES (?, NULL, ?, ?, ?, ?, ?)
    """, (uid, ttype, amount_val, category, description, tdate))
    conn.commit()
    conn.close()

    flash("تمت الإضافة.", "success")
    return redirect("/dashboard")

# ===== APIs for charts =====
@app.route("/api/summary")
@login_required
def api_summary():
    uid = session["user_id"]
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COALESCE(SUM(amount),0) AS s FROM transactions WHERE user_id=? AND group_id IS NULL AND ttype='income'", (uid,))
    income = cur.fetchone()["s"]
    cur.execute("SELECT COALESCE(SUM(amount),0) AS s FROM transactions WHERE user_id=? AND group_id IS NULL AND ttype='expense'", (uid,))
    expense = cur.fetchone()["s"]
    cur.execute("""
        SELECT category, COALESCE(SUM(amount),0) as total
        FROM transactions
        WHERE user_id=? AND group_id IS NULL AND ttype='expense'
        GROUP BY category
        ORDER BY total DESC
    """, (uid,))
    by_cat = [{"category": r["category"], "total": r["total"]} for r in cur.fetchall()]
    conn.close()

    return jsonify({
        "income": income or 0,
        "expense": expense or 0,
        "by_category": by_cat
    })

@app.route("/api/group/<int:gid>/summary")
@login_required
def api_group_summary(gid):
    uid = session["user_id"]
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM group_members WHERE group_id=? AND user_id=?", (gid, uid))
    if not cur.fetchone():
        conn.close()
        return jsonify({"error": "not member"}), 403

    cur.execute("SELECT COALESCE(SUM(amount),0) AS s FROM transactions WHERE group_id=? AND ttype='income'", (gid,))
    income = cur.fetchone()["s"]
    cur.execute("SELECT COALESCE(SUM(amount),0) AS s FROM transactions WHERE group_id=? AND ttype='expense'", (gid,))
    expense = cur.fetchone()["s"]
    cur.execute("""
        SELECT category, COALESCE(SUM(amount),0) as total
        FROM transactions
        WHERE group_id=? AND ttype='expense'
        GROUP BY category
        ORDER BY total DESC
    """, (gid,))
    by_cat = [{"category": r["category"], "total": r["total"]} for r in cur.fetchall()]
    conn.close()

    return jsonify({
        "income": income or 0,
        "expense": expense or 0,
        "by_category": by_cat
    })

# ===== Groups =====
@app.route("/groups")
@login_required
def groups():
    uid = session["user_id"]
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT g.id, g.name, u.username AS owner
        FROM groups g
        JOIN users u ON g.owner_id = u.id
        LEFT JOIN group_members m ON m.group_id = g.id
        WHERE g.owner_id = ? OR m.user_id = ?
        GROUP BY g.id
        ORDER BY g.created_at DESC
    """, (uid, uid))
    all_groups = cur.fetchall()
    conn.close()
    return render_template("groups.html", groups=all_groups)

@app.route("/groups/add", methods=["GET", "POST"])
@login_required
def add_group():
    if request.method == "GET":
        return render_template("add_group.html")

    name = request.form.get("name", "").strip()
    if not name:
        flash("يجب إدخال اسم المجموعة.", "danger")
        return render_template("add_group.html")

    uid = session["user_id"]
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO groups (name, owner_id) VALUES (?, ?)", (name, uid))
    conn.commit()
    conn.close()

    flash("تم إنشاء المجموعة بنجاح ✅", "success")
    return redirect("/groups")
@app.route("/delete/<int:tid>", methods=["POST"])
@login_required
def delete_transaction(tid):
    uid = session["user_id"]
    conn = get_db()
    cur = conn.cursor()
    # حذف العملية الخاصة بالمستخدم الحالي فقط
    cur.execute("DELETE FROM transactions WHERE id = ? AND user_id = ?", (tid, uid))
    conn.commit()
    conn.close()
    flash("تم حذف العملية بنجاح.", "success")
    return redirect("/dashboard")

if __name__ == "__main__":

    init_db()
    app.run(debug=True)
