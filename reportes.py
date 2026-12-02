import csv
from datetime import datetime
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from database import get_connection
from servicios import explosionar_bom_pt01, verificar_capacidad_crp

EXPORT_DIR = Path(__file__).resolve().parent / "reportes_exportados"

def _asegurar_carpeta() -> Path:
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    return EXPORT_DIR

def exportar_kardex_csv() -> Path:
    carpeta = _asegurar_carpeta()
    sello = datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta = carpeta / f"kardex_tauro_boots_{sello}.csv"

    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, fecha_hora, articulo_codigo, tipo_mov, cantidad, stock_resultante, referencia "
            "FROM movimientos_inventario ORDER BY id DESC"
        ).fetchall()

    with open(ruta, mode="w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["ID", "Fecha_Hora", "Codigo", "Tipo_Mov", "Cantidad", "Stock_Resultante", "Referencia"])
        for r in rows:
            writer.writerow([r["id"], r["fecha_hora"], r["articulo_codigo"], r["tipo_mov"], r["cantidad"], r["stock_resultante"], r["referencia"]])

    return ruta

def exportar_reporte_operativo_excel(pares_mps: int = 1652, escenario: str = "E3") -> Path:
    carpeta = _asegurar_carpeta()
    sello = datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta = carpeta / f"reporte_operativo_tauro_{sello}.xlsx"

    wb = Workbook()
    header_fill = PatternFill("solid", fgColor="1F3864")
    header_font = Font(color="FFFFFF", bold=True)
    alert_fill = PatternFill("solid", fgColor="FCE4D6")
    ok_fill = PatternFill("solid", fgColor="E2EFDA")

    with get_connection() as conn:
        articulos = conn.execute(
            "SELECT codigo, descripcion, tipo, unidad, stock_actual, stock_seguridad, lead_time_sem, multiplo_lote "
            "FROM articulos ORDER BY tipo, codigo"
        ).fetchall()
        kardex = conn.execute(
            "SELECT id, fecha_hora, articulo_codigo, tipo_mov, cantidad, stock_resultante, referencia "
            "FROM movimientos_inventario ORDER BY id DESC"
        ).fetchall()

    # Hoja 1: Inventario
    ws_inv = wb.active
    ws_inv.title = "Inventario"
    headers_inv = ["Codigo", "Descripcion", "Tipo", "Unidad", "Stock_Actual", "Stock_Seguridad", "LT_Sem", "Multiplo_Lote", "Estado"]
    ws_inv.append(headers_inv)
    for cell in ws_inv[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for r in articulos:
        estado = "ALERTA REPOSICION" if r["stock_actual"] <= r["stock_seguridad"] else "OK"
        ws_inv.append([r["codigo"], r["descripcion"], r["tipo"], r["unidad"], r["stock_actual"], r["stock_seguridad"], r["lead_time_sem"], r["multiplo_lote"], estado])
        fila_idx = ws_inv.max_row
        fill_row = alert_fill if estado != "OK" else ok_fill
        ws_inv.cell(row=fila_idx, column=9).fill = fill_row

    # Hoja 2: BOM PT-01
    bom = explosionar_bom_pt01(pares_mps)
    ws_bom = wb.create_sheet("Explosion_BOM_PT01")
    ws_bom.append(["Nivel", "Codigo", "Descripcion", "Unidad", "Req_Bruto", "Stock_Actual", "Stock_Seguridad", "Req_Neto", "Orden_Planeada", "LT_Sem"])
    for cell in ws_bom[1]:
        cell.fill = header_fill
        cell.font = header_font

    for item in bom["nivel_1"]:
        ws_bom.append(["Nivel 1 (PP)", item["codigo"], item["descripcion"], item["unidad"], item["req_bruto"], item["stock_actual"], item["stock_seguridad"], item["req_neto"], item["orden_planeada"], item["lead_time_sem"]])
    for item in bom["nivel_2"]:
        ws_bom.append(["Nivel 2 (MP)", item["codigo"], item["descripcion"], item["unidad"], item["req_bruto"], item["stock_actual"], item["stock_seguridad"], item["req_neto"], item["orden_compra"], item["lead_time_sem"]])

    # Hoja 3: CRP
    crp = verificar_capacidad_crp(pares_mps, escenario)
    ws_crp = wb.create_sheet("Capacidad_CRP")
    ws_crp.append(["Centro", "Escenario", "MPS_Pares", "Horas_Req", "Horas_Disp", "Utilizacion_%", "Deficit_h", "Cap_Max_Pares", "Estado"])
    for cell in ws_crp[1]:
        cell.fill = header_fill
        cell.font = header_font

    for c in crp["detalle"]:
        ws_crp.append([c["codigo"], crp["escenario"], pares_mps, c["horas_req"], c["horas_disp"], c["utilizacion_pct"], c["deficit_h"], c["cap_pares_sem"], c["estado"]])
        fila_idx = ws_crp.max_row
        ws_crp.cell(row=fila_idx, column=9).fill = alert_fill if c["estado"] != "OK" else ok_fill

    # Hoja 4: Kardex
    ws_k = wb.create_sheet("Kardex")
    ws_k.append(["ID", "Fecha_Hora", "Codigo", "Tipo_Mov", "Cantidad", "Stock_Resultante", "Referencia"])
    for cell in ws_k[1]:
        cell.fill = header_fill
        cell.font = header_font
    for m in kardex:
        ws_k.append([m["id"], m["fecha_hora"], m["articulo_codigo"], m["tipo_mov"], m["cantidad"], m["stock_resultante"], m["referencia"]])

    for ws in wb.worksheets:
        ws.freeze_panes = "A2"
        for col in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 42)

    wb.save(ruta)
    return ruta
