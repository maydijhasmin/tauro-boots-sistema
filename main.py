from database import get_connection, init_db
from servicios import (
    ejecutar_orden_produccion_pt01,
    explosionar_bom_pt01,
    obtener_alertas_reposicion,
    registrar_entrada_almacen,
    registrar_y_despachar_pedido,
    verificar_capacidad_crp,
)

def ver_inventario() -> None:
    with get_connection() as conn:
        rows = conn.execute("SELECT codigo, descripcion, tipo, stock_actual, stock_seguridad, unidad FROM articulos ORDER BY tipo, codigo").fetchall()
        print("\n--- INVENTARIO ACTUAL (TAURO BOOTS) ---")
        for r in rows:
            print(f"{r['codigo']} | [{r['tipo']}] {r['descripcion']} | Stock: {r['stock_actual']} {r['unidad']} (SS: {r['stock_seguridad']})")

def ver_movimientos() -> None:
    with get_connection() as conn:
        rows = conn.execute("SELECT id, fecha_hora, articulo_codigo, tipo_mov, cantidad, stock_resultante, referencia FROM movimientos_inventario ORDER BY id DESC LIMIT 15").fetchall()
        print("\n--- ULTIMOS MOVIMIENTOS (KARDEX) ---")
        for r in rows:
            print(f"#{r['id']} | {r['fecha_hora']} | {r['articulo_codigo']} | {r['tipo_mov']} {r['cantidad']} -> Saldo: {r['stock_resultante']} | Ref: {r['referencia']}")

def mostrar_bom() -> None:
    pares = int(input("Ingresa requerimiento bruto de PT-01 (ej. 3800 para Semana 1): "))
    res = explosionar_bom_pt01(pares)
    print(f"\n=== EXPLOSION BOM / MRP PARA PT-01 ({pares} pares) ===")
    print(f"Stock PT-01: {res['stock_pt01']} | Orden planeada PT-01: {res['orden_fabricar_pt01']} pares")
    print("\n[NIVEL 1 - SUBENSAMBLES]")
    for item in res["nivel_1"]:
        print(
            f"{item['codigo']} ({item['descripcion']}) | Bruto: {item['req_bruto']} | "
            f"Stock: {item['stock_actual']} (SS {item['stock_seguridad']}) | "
            f"Neto: {item['req_neto']} -> Orden Planeada: {item['orden_planeada']} {item['unidad']} (LT: {item['lead_time_sem']} sem)"
        )
    print("\n[NIVEL 2 - MATERIAS PRIMAS]")
    for item in res["nivel_2"]:
        print(
            f"{item['codigo']} ({item['descripcion']}) | Bruto: {item['req_bruto']} | "
            f"Stock: {item['stock_actual']} (SS {item['stock_seguridad']}) | "
            f"Neto: {item['req_neto']} -> Orden Compra: {item['orden_compra']} {item['unidad']} (LT: {item['lead_time_sem']} sem)"
        )

def mostrar_crp() -> None:
    pares = int(input("Ingresa MPS semanal de PT-01 a evaluar (ej. 3800 o 1652): "))
    esc = input("Escenario [E0=1 turno, E1=1T+HE, E2=2T, E3=2T+HE (Rec.), E4=3T]: ").strip().upper() or "E0"
    res = verificar_capacidad_crp(pares, esc)
    n_sobre = res["centros_sobrecargados"]
    estado_global = "FACTIBLE SIN SOBRECARGA" if res["factible"] else f"SOBRECARGA EN {n_sobre} CENTROS"
    print(f"\n=== VERIFICACION CRP - {res['escenario']}: {res['nombre_escenario']} ===")
    print(f"MPS evaluado: {res['pares_semanales']} pares/sem | Cuello de botella: {res['cuello_botella']} (Cap. max planta: {res['cap_max_planta_pares']} pares/sem)")
    print(f"Diagnostico global: {estado_global}\n")
    for c in res["detalle"]:
        marca = " <-- CUELLO DE BOTELLA" if c["codigo"] == "CT-04" else ""
        print(
            f"{c['codigo']} | Req: {c['horas_req']:>5} h | Disp: {c['horas_disp']:>5} h | "
            f"Utiliz.: {c['utilizacion_pct']:>5}% | Deficit: {c['deficit_h']:>5} h | [{c['estado']}]{marca}"
        )

def menu() -> None:
    init_db()
    while True:
        print("\n=== SISTEMA TRANSACCIONAL - TAURO BOOTS (RUC 10404714908) ===")
        print("1. Ver inventario actual")
        print("2. Registrar y despachar pedido mayorista")
        print("3. Registrar entrada de almacen (Compra / Ajuste)")
        print("4. Simular explosion BOM / MRP (PT-01 -> PP -> MP)")
        print("5. Verificar capacidad CRP (CT-01..CT-10 y cuello de botella CT-04)")
        print("6. Ejecutar Orden de Produccion PT-01 (valida CRP y consume MP)")
        print("7. Ver alertas de reposicion (Stock <= Stock Seguridad)")
        print("8. Ver ultimos movimientos (Kardex)")
        print("0. Salir")
        op = input("Elige una opcion: ").strip()
        if op == "1":
            ver_inventario()
        elif op == "2":
            cli = input("Cliente mayorista: ")
            cod = input("Codigo PT (PT-01, PT-02, PT-03): ")
            cant = int(input("Cantidad (pares): "))
            prec = float(input("Precio unitario (S/): "))
            ok, msg = registrar_y_despachar_pedido(cli, cod, cant, prec)
            print(("OK: " if ok else "ERROR: ") + msg)
        elif op == "3":
            cod = input("Codigo articulo (ej. MP-01, PP-01): ")
            cant = float(input("Cantidad a ingresar: "))
            ref = input("Referencia (ej. OC-001): ")
            ok, msg = registrar_entrada_almacen(cod, cant, ref)
            print(("OK: " if ok else "ERROR: ") + msg)
        elif op == "4":
            mostrar_bom()
        elif op == "5":
            mostrar_crp()
        elif op == "6":
            sem = int(input("Semana de produccion (1 a 6): "))
            cant = int(input("Pares de PT-01 a fabricar (ej. 500): "))
            esc = input("Escenario CRP [E0, E1, E2, E3, E4] (Enter = E3): ").strip().upper() or "E3"
            ok, msg = ejecutar_orden_produccion_pt01(sem, cant, esc)
            print(("OK: " if ok else "ERROR: ") + msg)
        elif op == "7":
            alertas = obtener_alertas_reposicion()
            print("\n--- ALERTAS DE REPOSICION ---")
            for a in alertas:
                nota = " [EOQ Q*=110 fardos / ROP=36]" if a["codigo"] == "MP-01" else ""
                print(f"ALERTA {a['codigo']} - {a['descripcion']}: Stock {a['stock_actual']} <= SS {a['stock_seguridad']} {a['unidad']}{nota}")
        elif op == "8":
            ver_movimientos()
        elif op == "0":
            break
        else:
            print("Opcion no valida.")

if __name__ == "__main__":
    menu()
