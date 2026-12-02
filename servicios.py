import math
from datetime import datetime
from database import get_connection

ESCENARIOS_CRP = {
    "E0": ("Capacidad actual (1 turno)", 1.00),
    "E1": ("1 turno + 25% horas extra", 1.25),
    "E2": ("2 turnos", 2.00),
    "E3": ("2 turnos + 25% horas extra (Recomendado)", 2.25),
    "E4": ("3 turnos", 3.00),
}

MESES_DRP = ["Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
BRUTOS_DRP = [3367, 3564, 3266, 3466, 3861, 4455]
REC_PROG_DRP = [1800, 0, 0, 0, 0, 0]


def ahora() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def redondear_lote(requerimiento_neto: float, multiplo: int) -> float:
    if requerimiento_neto <= 0:
        return 0.0
    if multiplo <= 1:
        return float(math.ceil(requerimiento_neto))
    return float(math.ceil(requerimiento_neto / multiplo) * multiplo)


def simular_drp(
    stock_seguridad: int = 500,
    lote_q: int = 3000,
    inventario_inicial: int = 2700,
    costo_almacen_mes: float = 1.50,
) -> dict:
    lote_efectivo = max(1, int(lote_q))
    inv_prev = float(inventario_inicial)
    filas = []
    total_reposicion = 0
    total_lotes = 0
    costo_drp = 0.0

    for mes, bruto, rec_prog in zip(MESES_DRP, BRUTOS_DRP, REC_PROG_DRP):
        req_neto = max(0.0, float(bruto) + float(stock_seguridad) - inv_prev - float(rec_prog))
        rep_plan = int(math.ceil(req_neto / lote_efectivo) * lote_efectivo) if req_neto > 0 else 0
        inv_proy = inv_prev + float(rec_prog) + float(rep_plan) - float(bruto)

        total_reposicion += rep_plan
        total_lotes += (rep_plan // lote_efectivo) if rep_plan > 0 else 0
        costo_drp += max(0.0, inv_proy) * costo_almacen_mes

        filas.append({
            "Mes": mes,
            "Req_Bruto": bruto,
            "Rec_Programada": rec_prog,
            "Req_Neto": int(round(req_neto)),
            "Reposicion_Planeada": rep_plan,
            "Inventario_Proyectado": int(round(inv_proy)),
            "Stock_Seguridad": int(stock_seguridad),
            "Cumple_SS": "Cumple" if inv_proy >= stock_seguridad else "Quiebre SS",
        })
        inv_prev = inv_proy

    inventarios = [f["Inventario_Proyectado"] for f in filas]
    inv_min = min(inventarios) if inventarios else 0
    mes_min = filas[inventarios.index(inv_min)]["Mes"] if inventarios else "-"
    inv_prom = sum(inventarios) / len(inventarios) if inventarios else 0.0
    dem_prom = sum(BRUTOS_DRP) / len(BRUTOS_DRP)
    cobertura_meses = inv_prom / dem_prom if dem_prom > 0 else 0.0
    mantiene_ss = all(f["Inventario_Proyectado"] >= stock_seguridad for f in filas)

    costo_anterior = float(inventario_inicial) * costo_almacen_mes * len(MESES_DRP)
    reduccion_pct = ((costo_anterior - costo_drp) / costo_anterior * 100.0) if costo_anterior > 0 else 0.0

    return {
        "filas": filas,
        "reposicion_total": total_reposicion,
        "num_lotes": total_lotes,
        "inv_minimo": inv_min,
        "mes_menor_inv": mes_min,
        "inv_promedio": round(inv_prom, 1),
        "cobertura_meses": round(cobertura_meses, 2),
        "mantiene_ss": mantiene_ss,
        "costo_anterior": round(costo_anterior, 2),
        "costo_drp": round(costo_drp, 2),
        "reduccion_pct": round(reduccion_pct, 1),
    }


def simular_eoq_mp01(
    demanda_anual: float = 600.0,
    costo_ordenar: float = 15.0,
    costo_mantener: float = 1.5,
    lead_time_dias: float = 18.0,
    dias_laborables_anio: float = 306.0,
) -> dict:
    d_anual = max(1.0, float(demanda_anual))
    s_ord = max(0.01, float(costo_ordenar))
    h_mant = max(0.01, float(costo_mantener))
    l_dias = max(0.0, float(lead_time_dias))
    dias_anio = max(1.0, float(dias_laborables_anio))

    q_exacto = math.sqrt((2.0 * d_anual * s_ord) / h_mant)
    q_redondeado = max(1, int(round(q_exacto)))
    pedidos_anio = d_anual / q_redondeado
    tiempo_entre_pedidos = dias_anio / pedidos_anio
    inv_promedio = q_redondeado / 2.0
    demanda_diaria = d_anual / dias_anio
    rop_exacto = demanda_diaria * l_dias
    rop_redondeado = int(round(rop_exacto))

    costo_anual_ordenar = pedidos_anio * s_ord
    costo_anual_mantener = inv_promedio * h_mant
    costo_total_anual = costo_anual_ordenar + costo_anual_mantener

    sensibilidad = []
    for q_val in [50, 80, q_redondeado, 140, 170, 200]:
        ped = d_anual / q_val
        c_ord = ped * s_ord
        c_mant = (q_val / 2.0) * h_mant
        sensibilidad.append({
            "Q_fardos": q_val,
            "Pedidos_anio": round(ped, 2),
            "Costo_ordenar": round(c_ord, 2),
            "Costo_mantener": round(c_mant, 2),
            "Costo_total": round(c_ord + c_mant, 2),
        })
    sensibilidad.sort(key=lambda x: x["Q_fardos"])

    return {
        "q_exacto": round(q_exacto, 2),
        "q_redondeado": q_redondeado,
        "pedidos_anio": round(pedidos_anio, 2),
        "tiempo_entre_pedidos_dias": round(tiempo_entre_pedidos, 1),
        "inv_promedio": round(inv_promedio, 1),
        "demanda_diaria": round(demanda_diaria, 2),
        "rop_exacto": round(rop_exacto, 1),
        "rop_redondeado": rop_redondeado,
        "costo_ordenar": round(costo_anual_ordenar, 2),
        "costo_mantener": round(costo_anual_mantener, 2),
        "costo_total": round(costo_total_anual, 2),
        "sensibilidad": sensibilidad,
    }


def explosionar_bom_pt01(pares_pt01: int) -> dict:
    with get_connection() as conn:
        cur = conn.cursor()
        articulos = {}
        for r in cur.execute("SELECT * FROM articulos").fetchall():
            articulos[r["codigo"]] = dict(r)
        relaciones = cur.execute("SELECT padre_codigo, hijo_codigo, cantidad_por_padre FROM bom").fetchall()

    hijos_por_padre = {}
    for r in relaciones:
        padre = r["padre_codigo"]
        hijos_por_padre.setdefault(padre, []).append((r["hijo_codigo"], r["cantidad_por_padre"]))

    pt = articulos["PT-01"]
    neto_pt = max(0.0, pares_pt01 + pt["stock_seguridad"] - pt["stock_actual"])
    orden_pt = redondear_lote(neto_pt, pt["multiplo_lote"])

    nivel_1 = []
    liberacion_pp = {}
    for cod_pp, cant_pp in hijos_por_padre.get("PT-01", []):
        art_pp = articulos[cod_pp]
        req_bruto = orden_pt * cant_pp
        req_neto = max(0.0, req_bruto + art_pp["stock_seguridad"] - art_pp["stock_actual"])
        orden_planeada = redondear_lote(req_neto, art_pp["multiplo_lote"])
        liberacion_pp[cod_pp] = orden_planeada
        nivel_1.append({
            "codigo": cod_pp,
            "descripcion": art_pp["descripcion"],
            "unidad": art_pp["unidad"],
            "req_bruto": req_bruto,
            "stock_actual": art_pp["stock_actual"],
            "stock_seguridad": art_pp["stock_seguridad"],
            "req_neto": req_neto,
            "orden_planeada": orden_planeada,
            "lead_time_sem": art_pp["lead_time_sem"],
        })

    bruto_mp = {}
    for cod_pp, orden_pp in liberacion_pp.items():
        for cod_mp, cant_mp in hijos_por_padre.get(cod_pp, []):
            bruto_mp[cod_mp] = bruto_mp.get(cod_mp, 0.0) + orden_pp * cant_mp

    nivel_2 = []
    for cod_mp in sorted(bruto_mp.keys()):
        art_mp = articulos[cod_mp]
        req_bruto = bruto_mp[cod_mp]
        req_neto = max(0.0, req_bruto + art_mp["stock_seguridad"] - art_mp["stock_actual"])
        orden_compra = redondear_lote(req_neto, art_mp["multiplo_lote"])
        nivel_2.append({
            "codigo": cod_mp,
            "descripcion": art_mp["descripcion"],
            "unidad": art_mp["unidad"],
            "req_bruto": req_bruto,
            "stock_actual": art_mp["stock_actual"],
            "stock_seguridad": art_mp["stock_seguridad"],
            "req_neto": req_neto,
            "orden_compra": orden_compra,
            "lead_time_sem": art_mp["lead_time_sem"],
        })

    return {
        "demanda_pt01": pares_pt01,
        "stock_pt01": pt["stock_actual"],
        "orden_fabricar_pt01": orden_pt,
        "nivel_1": nivel_1,
        "nivel_2": nivel_2,
    }


def verificar_capacidad_crp(pares_semanales: int, escenario: str = "E0") -> dict:
    esc = escenario.upper()
    if esc not in ESCENARIOS_CRP:
        esc = "E0"
    nombre_esc, factor = ESCENARIOS_CRP[esc]

    with get_connection() as conn:
        centros = conn.execute("SELECT * FROM centros_trabajo ORDER BY codigo").fetchall()

    detalle = []
    sobrecargados = 0
    for c in centros:
        horas_req = pares_semanales * c["horas_por_par"]
        horas_disp = c["cap_real_semanal"] * factor
        utilizacion = (horas_req / horas_disp) * 100.0 if horas_disp > 0 else 0.0
        deficit = max(0.0, horas_req - horas_disp)
        cap_pares = int(horas_disp / c["horas_por_par"])
        estado = "SOBRECARGA" if utilizacion > 100.0 else "OK"
        if estado == "SOBRECARGA":
            sobrecargados += 1
        detalle.append({
            "codigo": c["codigo"],
            "horas_req": round(horas_req, 1),
            "horas_disp": round(horas_disp, 1),
            "utilizacion_pct": round(utilizacion, 1),
            "deficit_h": round(deficit, 1),
            "cap_pares_sem": cap_pares,
            "estado": estado,
        })

    cap_cuello_botella = int(73.4 * factor / 0.10)
    return {
        "escenario": esc,
        "nombre_escenario": nombre_esc,
        "factor": factor,
        "pares_semanales": pares_semanales,
        "cuello_botella": "CT-04",
        "cap_max_planta_pares": cap_cuello_botella,
        "centros_sobrecargados": sobrecargados,
        "factible": sobrecargados == 0,
        "detalle": detalle,
    }


def ejecutar_orden_produccion_pt01(semana: int, pares_a_fabricar: int, escenario: str = "E3") -> tuple[bool, str]:
    crp = verificar_capacidad_crp(pares_a_fabricar, escenario)
    if not crp["factible"]:
        return (
            False,
            f"Orden rechazada por CRP ({crp['escenario']}): {crp['centros_sobrecargados']} centros sobrecargados. "
            f"Capacidad máxima sin sobrecarga en CT-04: {crp['cap_max_planta_pares']} pares/sem.",
        )

    consumos_mp = [
        ("MP-01", 2.0 * pares_a_fabricar),
        ("MP-02", 2.0 * pares_a_fabricar),
        ("MP-03", 2.0 * pares_a_fabricar),
        ("MP-04", 1.0 * pares_a_fabricar),
        ("MP-05", 2.0 * pares_a_fabricar),
        ("MP-06", 2.0 * pares_a_fabricar),
    ]

    with get_connection() as conn:
        try:
            cur = conn.cursor()
            for cod_mp, cant_req in consumos_mp:
                row = cur.execute("SELECT stock_actual FROM articulos WHERE codigo = ?", (cod_mp,)).fetchone()
                if row["stock_actual"] < cant_req:
                    return (
                        False,
                        f"Material insuficiente para producir {pares_a_fabricar} pares de PT-01: "
                        f"{cod_mp} tiene {row['stock_actual']} y requiere {cant_req}. ROLLBACK aplicado.",
                    )

            ts = ahora()
            cur.execute(
                "INSERT INTO ordenes_produccion (fecha_hora, semana, articulo_codigo, cantidad, escenario, estado) VALUES (?, ?, 'PT-01', ?, ?, 'EJECUTADA')",
                (ts, semana, pares_a_fabricar, escenario.upper()),
            )
            op_id = cur.lastrowid

            for cod_mp, cant_req in consumos_mp:
                stock_prev = cur.execute("SELECT stock_actual FROM articulos WHERE codigo = ?", (cod_mp,)).fetchone()["stock_actual"]
                nuevo_stock = stock_prev - cant_req
                cur.execute("UPDATE articulos SET stock_actual = ? WHERE codigo = ?", (nuevo_stock, cod_mp))
                cur.execute(
                    "INSERT INTO movimientos_inventario (fecha_hora, articulo_codigo, tipo_mov, cantidad, stock_resultante, referencia) VALUES (?, ?, 'SALIDA', ?, ?, ?)",
                    (ts, cod_mp, cant_req, nuevo_stock, f"OP-{op_id}"),
                )

            stock_pt = cur.execute("SELECT stock_actual FROM articulos WHERE codigo = 'PT-01'").fetchone()["stock_actual"]
            nuevo_pt = stock_pt + pares_a_fabricar
            cur.execute("UPDATE articulos SET stock_actual = ? WHERE codigo = 'PT-01'", (nuevo_pt,))
            cur.execute(
                "INSERT INTO movimientos_inventario (fecha_hora, articulo_codigo, tipo_mov, cantidad, stock_resultante, referencia) VALUES (?, ?, 'ENTRADA', ?, ?, ?)",
                (ts, "PT-01", pares_a_fabricar, nuevo_pt, f"OP-{op_id}"),
            )

            conn.commit()
            return True, f"Orden de Producción OP-{op_id} ejecutada (+{pares_a_fabricar} PT-01). Nuevo stock PT-01: {nuevo_pt}."
        except Exception as e:
            conn.rollback()
            return False, f"Error en OP (ROLLBACK): {e}"


def registrar_y_despachar_pedido(cliente: str, codigo_pt: str, cantidad: int, precio_unitario: float) -> tuple[bool, str]:
    with get_connection() as conn:
        try:
            cur = conn.cursor()
            art = cur.execute(
                "SELECT codigo, descripcion, stock_actual FROM articulos WHERE codigo = ? AND tipo = 'PT'",
                (codigo_pt.strip().upper(),),
            ).fetchone()
            if not art:
                return False, f"Producto '{codigo_pt}' no encontrado."
            if art["stock_actual"] < cantidad:
                return False, f"Stock insuficiente ({art['stock_actual']} disponibles). Pedido cancelado."

            ts = ahora()
            cur.execute("INSERT INTO pedidos (fecha_hora, cliente, estado) VALUES (?, ?, 'DESPACHADO')", (ts, cliente.strip()))
            pedido_id = cur.lastrowid
            cur.execute(
                "INSERT INTO pedido_detalle (pedido_id, articulo_codigo, cantidad, precio_unitario) VALUES (?, ?, ?, ?)",
                (pedido_id, art["codigo"], cantidad, precio_unitario),
            )
            nuevo_stock = art["stock_actual"] - cantidad
            cur.execute("UPDATE articulos SET stock_actual = ? WHERE codigo = ?", (nuevo_stock, art["codigo"]))
            cur.execute(
                "INSERT INTO movimientos_inventario (fecha_hora, articulo_codigo, tipo_mov, cantidad, stock_resultante, referencia) VALUES (?, ?, 'SALIDA', ?, ?, ?)",
                (ts, art["codigo"], cantidad, nuevo_stock, f"PED-{pedido_id}"),
            )
            conn.commit()
            return True, f"Pedido #{pedido_id} despachado. Nuevo stock de {art['codigo']}: {nuevo_stock}."
        except Exception as e:
            conn.rollback()
            return False, f"Error (ROLLBACK): {e}"


def registrar_entrada_almacen(codigo: str, cantidad: float, referencia: str) -> tuple[bool, str]:
    with get_connection() as conn:
        try:
            cur = conn.cursor()
            art = cur.execute("SELECT codigo, stock_actual FROM articulos WHERE codigo = ?", (codigo.strip().upper(),)).fetchone()
            if not art:
                return False, f"Artículo '{codigo}' no encontrado."
            ts = ahora()
            nuevo_stock = art["stock_actual"] + cantidad
            cur.execute("UPDATE articulos SET stock_actual = ? WHERE codigo = ?", (nuevo_stock, art["codigo"]))
            cur.execute(
                "INSERT INTO movimientos_inventario (fecha_hora, articulo_codigo, tipo_mov, cantidad, stock_resultante, referencia) VALUES (?, ?, 'ENTRADA', ?, ?, ?)",
                (ts, art["codigo"], cantidad, nuevo_stock, referencia.strip()),
            )
            conn.commit()
            return True, f"Entrada registrada en {art['codigo']}. Stock actual: {nuevo_stock}."
        except Exception as e:
            conn.rollback()
            return False, f"Error (ROLLBACK): {e}"


def obtener_alertas_reposicion() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT codigo, descripcion, tipo, unidad, stock_actual, stock_seguridad FROM articulos WHERE stock_actual <= stock_seguridad ORDER BY tipo, codigo"
        ).fetchall()
        return [dict(r) for r in rows]
    
