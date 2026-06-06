import sqlite3
from typing import Any

from flask import Flask, current_app, g


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_: Any = None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(app: Flask) -> None:
    with app.app_context():
        db = sqlite3.connect(app.config["DATABASE"])
        db.row_factory = sqlite3.Row
        cur = db.cursor()
        cur.executescript(
            """
            PRAGMA foreign_keys = ON;

            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                apellido TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                balance REAL NOT NULL DEFAULT 5000.0,
                medical_plan_discount REAL NOT NULL DEFAULT 0.0,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS catalog_products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                catalog_code TEXT NOT NULL CHECK (catalog_code IN ('A','B','C','D','E','F','G')),
                name TEXT NOT NULL,
                price REAL NOT NULL,
                description TEXT,
                image_path TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                product_id INTEGER REFERENCES catalog_products(id),
                catalog_code TEXT NOT NULL,
                product_name TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 1,
                unit_price REAL NOT NULL,
                amount REAL NOT NULL,
                payment_method TEXT NOT NULL CHECK (payment_method IN ('tarjeta','transferencia')),
                payment_detail TEXT,
                status TEXT NOT NULL DEFAULT 'completada',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS tickets_soporte (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                subject TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'abierto',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            """
        )
        _migrate_users_username_to_nombre_apellido(cur)
        cur.execute("SELECT COUNT(*) AS c FROM catalog_products")
        if cur.fetchone()["c"] == 0:
            _seed_catalog(cur)
        db.commit()
        db.close()

    app.teardown_appcontext(close_db)


def _migrate_users_username_to_nombre_apellido(cur: sqlite3.Cursor) -> None:
    """Migra tabla `users` antigua (columna `username`) al esquema con nombre y apellido."""
    cur.execute("PRAGMA table_info(users)")
    cols = {r[1] for r in cur.fetchall()}
    if not cols or "nombre" in cols:
        return
    if "username" not in cols:
        return
    has_mpd = "medical_plan_discount" in cols
    mpd_sql = "COALESCE(medical_plan_discount, 0)" if has_mpd else "0.0"
    cur.execute("PRAGMA foreign_keys=OFF")
    cur.executescript(
        f"""
        CREATE TABLE users_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            apellido TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            balance REAL NOT NULL DEFAULT 5000.0,
            medical_plan_discount REAL NOT NULL DEFAULT 0.0,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        );
        INSERT INTO users_new (id, nombre, apellido, email, password_hash, balance, medical_plan_discount, created_at)
        SELECT id, TRIM(username), '-', email, password_hash,
               COALESCE(balance, 5000.0), {mpd_sql}, created_at
        FROM users;
        DROP TABLE users;
        ALTER TABLE users_new RENAME TO users;
        """
    )
    cur.execute("PRAGMA foreign_keys=ON")


def _seed_catalog(cur: sqlite3.Cursor) -> None:
    rows = [
        ("A", "Kit gripal básico", 45.0, "Alivio sintomático", "/static/img/cat-a-1.svg"),
        ("A", "Vitaminas multimineral", 120.0, "30 tabletas", "/static/img/cat-a-2.svg"),
        ("A", "Analgésico suelto (unidad)", 8.5, "Compra fraccionada", "/static/img/cat-a-3.svg"),
        ("B", "Jabón antibacterial 3 pack", 35.0, "PH balanceado", "/static/img/cat-b-1.svg"),
        ("B", "Cepillo dental premium", 28.0, "Cerda suave", "/static/img/cat-b-2.svg"),
        ("C", "Detergente ecológico 2L", 55.0, "Biodegradable", "/static/img/cat-c-1.svg"),
        ("C", "Desinfectante multiuso", 42.0, "Superficies", "/static/img/cat-c-2.svg"),
        ("D", "Aceite motor sintético 4L", 210.0, "Alto rendimiento", "/static/img/cat-d-1.svg"),
        ("D", "Filtro de aire universal", 95.0, "Compatible varios modelos", "/static/img/cat-d-2.svg"),
        ("E", "Control gaming RGB", 450.0, "Baja latencia", "/static/img/cat-e-1.svg"),
        ("E", "Auriculares 7.1", 320.0, "Inmersión total", "/static/img/cat-e-2.svg"),
        ("F", "Cargador rápido 65W", 180.0, "USB-C PD", "/static/img/cat-f-1.svg"),
        ("F", "Funda protectora", 45.0, "Antigolpes", "/static/img/cat-f-2.svg"),
        ("G", "Licuadora 1200W", 380.0, "Jarra vidrio", "/static/img/cat-g-1.svg"),
        ("G", "Microondas digital 20L", 520.0, "Funciones preprogramadas", "/static/img/cat-g-2.svg"),
    ]
    cur.executemany(
        """
        INSERT INTO catalog_products (catalog_code, name, price, description, image_path)
        VALUES (?,?,?,?,?)
        """,
        rows,
    )
