import re
import sqlite3
from functools import wraps

from flask import Flask, jsonify, render_template, request, session

from app import bcrypt
from app.assistant_service import responder_asistente
from app.database import get_db
from app.privacy_proxy import tendencias_para_mercados

CATALOGOS = {
    "A": "Medicina",
    "B": "Higiene",
    "C": "Limpieza",
    "D": "Vehículos",
    "E": "Gaming",
    "F": "Móviles",
    "G": "Electrodomésticos",
}


def _hash_password(raw: str) -> str:
    h = bcrypt.generate_password_hash(raw)
    return h.decode("utf-8") if isinstance(h, bytes) else str(h)


def login_required(f):
    @wraps(f)
    def w(*args, **kwargs):
        if session.get("user_id") is None:
            return jsonify({"ok": False, "error": "Requiere sesión"}), 401
        return f(*args, **kwargs)

    return w


def register_routes(app: Flask) -> None:
    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/api/catalogos")
    def api_catalogos():
        return jsonify(
            {
                "catalogos": [
                    {"codigo": k, "nombre": v} for k, v in CATALOGOS.items()
                ]
            }
        )

    @app.route("/api/catalogo/<code>")
    def api_catalogo(code: str):
        code = code.upper()
        if code not in CATALOGOS:
            return jsonify({"ok": False, "error": "Catálogo inválido"}), 400
        db = get_db()
        cur = db.cursor()
        cur.execute(
            """
            SELECT id, catalog_code, name, price, description, image_path
            FROM catalog_products
            WHERE catalog_code = ?
            ORDER BY id
            """,
            (code,),
        )
        rows = [{k: r[k] for k in r.keys()} for r in cur.fetchall()]
        return jsonify(
            {
                "codigo": code,
                "nombre": CATALOGOS[code],
                "productos": rows,
            }
        )

    @app.route("/api/auth/register", methods=["POST"])
    def register():
        data = request.get_json(silent=True) or {}
        nombre = (data.get("nombre") or "").strip()
        apellido = (data.get("apellido") or "").strip()
        email = (data.get("email") or "").strip().lower()
        password = data.get("password") or ""
        if (
            len(nombre) < 1
            or len(apellido) < 1
            or len(email) < 5
            or len(password) < 6
        ):
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "Indica nombre, apellido, un correo válido y contraseña (≥6 caracteres).",
                    }
                ),
                400,
            )
        if not re.match(r"^[^@]+@[^@]+\.[^@]+$", email):
            return jsonify({"ok": False, "error": "Email no válido"}), 400
        db = get_db()
        cur = db.cursor()
        try:
            pw_hash = _hash_password(password)
            cur.execute(
                """
                INSERT INTO users (nombre, apellido, email, password_hash, balance)
                VALUES (?,?,?,?,5000.0)
                """,
                (nombre, apellido, email, pw_hash),
            )
            db.commit()
        except sqlite3.IntegrityError:
            db.rollback()
            return jsonify({"ok": False, "error": "Ese correo ya está registrado"}), 409
        uid = cur.lastrowid
        session["user_id"] = uid
        session["nombre"] = nombre
        session["apellido"] = apellido
        return jsonify(
            {
                "ok": True,
                "user_id": uid,
                "nombre": nombre,
                "apellido": apellido,
            }
        )

    @app.route("/api/auth/login", methods=["POST"])
    def login():
        data = request.get_json(silent=True) or {}
        email = (data.get("email") or data.get("username") or "").strip().lower()
        password = data.get("password") or ""
        if not email or not password:
            return jsonify({"ok": False, "error": "Correo y contraseña requeridos"}), 400
        db = get_db()
        cur = db.cursor()
        cur.execute(
            """
            SELECT id, nombre, apellido, password_hash FROM users
            WHERE lower(email) = lower(?)
            """,
            (email,),
        )
        row = cur.fetchone()
        if not row or not bcrypt.check_password_hash(row["password_hash"], password):
            return jsonify({"ok": False, "error": "Correo o contraseña incorrectos"}), 401
        session["user_id"] = row["id"]
        session["nombre"] = row["nombre"]
        session["apellido"] = row["apellido"]
        return jsonify(
            {
                "ok": True,
                "user_id": row["id"],
                "nombre": row["nombre"],
                "apellido": row["apellido"],
            }
        )

    @app.route("/api/auth/logout", methods=["POST"])
    def logout():
        session.clear()
        return jsonify({"ok": True})

    @app.route("/api/auth/me")
    def me():
        uid = session.get("user_id")
        if not uid:
            return jsonify({"ok": True, "logged_in": False})
        db = get_db()
        cur = db.cursor()
        cur.execute(
            """
            SELECT id, nombre, apellido, email, balance, medical_plan_discount
            FROM users WHERE id = ?
            """,
            (uid,),
        )
        r = cur.fetchone()
        row = {k: r[k] for k in r.keys()}
        row["logged_in"] = True
        row["ok"] = True
        return jsonify(row)

    @app.route("/api/checkout", methods=["POST"])
    @login_required
    def checkout():
        data = request.get_json(silent=True) or {}
        items = data.get("items") or []
        payment_method = (data.get("payment_method") or "").strip().lower()
        payment_detail = (data.get("payment_detail") or "").strip()
        if payment_method not in ("tarjeta", "transferencia"):
            return jsonify({"ok": False, "error": "Método: tarjeta o transferencia"}), 400
        if not payment_detail:
            return jsonify({"ok": False, "error": "Indica datos de pago simulado"}), 400
        if not isinstance(items, list) or not items:
            return jsonify({"ok": False, "error": "Carrito vacío"}), 400

        db = get_db()
        cur = db.cursor()
        uid = session["user_id"]
        cur.execute(
            "SELECT balance, medical_plan_discount FROM users WHERE id = ?",
            (uid,),
        )
        u = cur.fetchone()
        balance = float(u["balance"])
        discount_pct = float(u["medical_plan_discount"] or 0)

        line_totals: list[tuple] = []
        total = 0.0
        for it in items:
            pid = int(it.get("product_id"))
            qty = max(1, int(it.get("quantity", 1)))
            cur.execute(
                "SELECT * FROM catalog_products WHERE id = ?",
                (pid,),
            )
            p = cur.fetchone()
            if not p:
                return jsonify({"ok": False, "error": f"Producto {pid} no existe"}), 400
            unit = float(p["price"])
            if p["catalog_code"] == "A" and discount_pct > 0:
                unit = round(unit * (1 - discount_pct / 100.0), 2)
            sub = round(unit * qty, 2)
            total += sub
            line_totals.append(
                (
                    p["id"],
                    p["catalog_code"],
                    p["name"],
                    qty,
                    unit,
                    sub,
                )
            )

        total = round(total, 2)
        if total <= 0:
            return jsonify({"ok": False, "error": "Total inválido"}), 400
        if balance < total:
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": f"Saldo insuficiente. Necesitas ${total:,.2f}, tienes ${balance:,.2f}.",
                    }
                ),
                402,
            )

        try:
            new_balance = round(balance - total, 2)
            cur.execute(
                "UPDATE users SET balance = ? WHERE id = ?",
                (new_balance, uid),
            )
            for pid, cat, name, qty, unit, sub in line_totals:
                cur.execute(
                    """
                    INSERT INTO transactions (
                        user_id, product_id, catalog_code, product_name,
                        quantity, unit_price, amount, payment_method, payment_detail, status
                    ) VALUES (?,?,?,?,?,?,?,?,?,'completada')
                    """,
                    (uid, pid, cat, name, qty, unit, sub, payment_method, payment_detail[:120]),
                )
            db.commit()
        except Exception as e:
            db.rollback()
            return jsonify({"ok": False, "error": str(e)}), 500

        return jsonify(
            {
                "ok": True,
                "total_cobrado": total,
                "nuevo_saldo": new_balance,
                "lineas": len(line_totals),
            }
        )

    @app.route("/api/transacciones/mias")
    @login_required
    def mis_transacciones():
        db = get_db()
        cur = db.cursor()
        cur.execute(
            """
            SELECT id, catalog_code, product_name, quantity, unit_price, amount,
                   payment_method, created_at
            FROM transactions
            WHERE user_id = ? AND status = 'completada'
            ORDER BY datetime(created_at) DESC
            LIMIT 100
            """,
            (session["user_id"],),
        )
        return jsonify(
            {
                "ok": True,
                "transacciones": [{k: r[k] for k in r.keys()} for r in cur.fetchall()],
            }
        )

    @app.route("/api/soporte/tickets", methods=["GET", "POST"])
    @login_required
    def tickets():
        db = get_db()
        cur = db.cursor()
        if request.method == "GET":
            cur.execute(
                """
                SELECT id, subject, message, status, created_at
                FROM tickets_soporte
                WHERE user_id = ?
                ORDER BY datetime(created_at) DESC
                """,
                (session["user_id"],),
            )
            return jsonify(
                {
                    "ok": True,
                    "tickets": [{k: r[k] for k in r.keys()} for r in cur.fetchall()],
                }
            )
        data = request.get_json(silent=True) or {}
        subj = (data.get("subject") or "").strip()
        msg = (data.get("message") or "").strip()
        if len(subj) < 3 or len(msg) < 5:
            return jsonify({"ok": False, "error": "Asunto y mensaje requeridos"}), 400
        cur.execute(
            """
            INSERT INTO tickets_soporte (user_id, subject, message)
            VALUES (?,?,?)
            """,
            (session["user_id"], subj, msg),
        )
        db.commit()
        return jsonify({"ok": True, "ticket_id": cur.lastrowid})

    @app.route("/api/privacidad/mercados")
    def privacidad_mercados():
        """Proxy de privacidad: tendencias sin saldos ni identidad."""
        db = get_db()
        return jsonify({"ok": True, "tendencias": tendencias_para_mercados(db)})

    @app.route("/api/asistente", methods=["POST"])
    def asistente():
        data = request.get_json(silent=True) or {}
        mensaje = data.get("message") or ""
        uid = session.get("user_id")
        nom = session.get("nombre")
        ape = session.get("apellido")
        db = get_db()
        out = responder_asistente(db, mensaje, uid, nom, ape)
        return jsonify({"ok": True, **out})
