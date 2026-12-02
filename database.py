import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "tauro_boots.db"

def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db() -> None:
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS articulos (
            codigo TEXT PRIMARY KEY,
            descripcion TEXT NOT NULL,
            tipo TEXT NOT NULL CHECK (tipo IN ('PT', 'PP', 'MP')),
            unidad TEXT NOT NULL,
            stock_actual REAL NOT NULL DEFAULT 0,
            stock_seguridad REAL NOT NULL DEFAULT 0,
            lead_time_sem INTEGER NOT NULL DEFAULT 0,
            participacion_ventas REAL DEFAULT 0,
            multiplo_lote INTEGER NOT NULL DEFAULT 1
        );
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS bom (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            padre_codigo TEXT NOT NULL REFERENCES articulos(codigo),
            hijo_codigo TEXT NOT NULL REFERENCES articulos(codigo),
            cantidad_por_padre REAL NOT NULL CHECK (cantidad_por_padre > 0)
        );
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS centros_trabajo (
            codigo TEXT PRIMARY KEY,
            horas_por_par REAL NOT NULL,
            cap_real_semanal REAL NOT NULL
        );
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS pedidos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha_hora TEXT NOT NULL,
            cliente TEXT NOT NULL,
            estado TEXT NOT NULL DEFAULT 'DESPACHADO'
        );
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS pedido_detalle (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pedido_id INTEGER NOT NULL REFERENCES pedidos(id) ON DELETE CASCADE,
            articulo_codigo TEXT NOT NULL REFERENCES articulos(codigo),
            cantidad INTEGER NOT NULL CHECK (cantidad > 0),
            precio_unitario REAL NOT NULL DEFAULT 0
        );
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS ordenes_produccion (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha_hora TEXT NOT NULL,
            semana INTEGER NOT NULL,
            articulo_codigo TEXT NOT NULL REFERENCES articulos(codigo),
            cantidad INTEGER NOT NULL CHECK (cantidad > 0),
            escenario TEXT NOT NULL,
            estado TEXT NOT NULL DEFAULT 'EJECUTADA'
        );
        """)
        cur.execute("""
        CREATE TABLE IF NOT EXISTS movimientos_inventario (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha_hora TEXT NOT NULL,
            articulo_codigo TEXT NOT NULL REFERENCES articulos(codigo),
            tipo_mov TEXT NOT NULL CHECK (tipo_mov IN ('ENTRADA', 'SALIDA')),
            cantidad REAL NOT NULL,
            stock_resultante REAL NOT NULL,
            referencia TEXT NOT NULL
        );
        """)
        conn.commit()
        seed_initial_data(conn)

def seed_initial_data(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    if cur.execute("SELECT COUNT(*) FROM articulos").fetchone()[0] == 0:
        articulos = [
            ("PT-01", "Zapato Clásico de Cuero (A)", "PT", "Par", 800, 0, 1, 0.50, 1),
            ("PT-02", "Botín Casual / Trabajo de Cuero (B)", "PT", "Par", 600, 0, 1, 0.30, 1),
            ("PT-03", "Mocasín Ejecutivo de Cuero (C)", "PT", "Par", 400, 0, 1, 0.20, 1),
            ("PP-01", "Capellada de cuero (B)", "PP", "Par", 600, 500, 2, 0.0, 200),
            ("PP-02", "Suela (C)", "PP", "Par", 800, 500, 2, 0.0, 100),
            ("PP-03", "Plantilla (D)", "PP", "Par", 550, 500, 1, 0.0, 200),
            ("MP-01", "Cuero curtido (E)", "MP", "m2", 1000, 800, 3, 0.0, 50),
            ("MP-02", "Forro interior (F)", "MP", "m2", 600, 500, 2, 0.0, 50),
            ("MP-03", "Base de caucho (G)", "MP", "Metro", 400, 400, 1, 0.0, 1),
            ("MP-04", "Entresuela (H)", "MP", "Par", 800, 400, 1, 0.0, 1),
            ("MP-05", "Material acolchado (I)", "MP", "Metro", 600, 400, 1, 0.0, 1),
            ("MP-06", "Recubrimiento textil (J)", "MP", "Metro", 800, 600, 2, 0.0, 1),
        ]
        cur.executemany("INSERT INTO articulos VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", articulos)

    if cur.execute("SELECT COUNT(*) FROM bom").fetchone()[0] == 0:
        bom_items = [
            ("PT-01", "PP-01", 1),
            ("PT-01", "PP-02", 1),
            ("PT-01", "PP-03", 1),
            ("PP-01", "MP-01", 2),
            ("PP-01", "MP-02", 2),
            ("PP-02", "MP-03", 2),
            ("PP-02", "MP-04", 1),
            ("PP-03", "MP-05", 2),
            ("PP-03", "MP-06", 2),
        ]
        cur.executemany("INSERT INTO bom (padre_codigo, hijo_codigo, cantidad_por_padre) VALUES (?, ?, ?)", bom_items)

    if cur.execute("SELECT COUNT(*) FROM centros_trabajo").fetchone()[0] == 0:
        centros = [
            ("CT-01", 0.08, 164.2),
            ("CT-02", 0.15, 310.8),
            ("CT-03", 0.10, 225.6),
            ("CT-04", 0.10, 73.4),
            ("CT-05", 0.05, 241.2),
            ("CT-06", 0.05, 75.0),
            ("CT-07", 0.08, 78.0),
            ("CT-08", 0.02, 36.6),
            ("CT-09", 0.03, 36.0),
            ("CT-10", 0.03, 76.2),
        ]
        cur.executemany("INSERT INTO centros_trabajo VALUES (?, ?, ?)", centros)

    conn.commit()
