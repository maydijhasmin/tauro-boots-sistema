import pandas as pd
import streamlit as st
from database import get_connection, init_db
from reportes import exportar_kardex_csv, exportar_reporte_operativo_excel
from servicios import (
    ESCENARIOS_CRP,
    ejecutar_orden_produccion_pt01,
    explosionar_bom_pt01,
    obtener_alertas_reposicion,
    registrar_entrada_almacen,
    registrar_y_despachar_pedido,
    simular_drp,
    simular_eoq_mp01,
    verificar_capacidad_crp,
)

st.set_page_config(page_title="TAURO BOOTS | Sistema Transaccional", layout="wide")
init_db()

st.title("Sistema Transaccional — TAURO BOOTS")
st.caption("RUC: 10404714908 · Cajamarca, Perú · Inventario, Pedidos, Producción (BOM/CRP), DRP, EOQ y Kardex")

with get_connection() as conn:
    df_art = pd.read_sql_query("SELECT * FROM articulos ORDER BY tipo, codigo", conn)
    df_kardex = pd.read_sql_query("SELECT * FROM movimientos_inventario ORDER BY id DESC", conn)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Stock PT-01 (Zapato Clásico)", f"{int(df_art.loc[df_art['codigo']=='PT-01', 'stock_actual'].iloc[0])} pares")
c2.metric("Cuello de botella CRP", "CT-04 (734 pares/sem · E0)")
c3.metric("Alertas reposición", len(obtener_alertas_reposicion()))
c4.metric("Movimientos Kardex", len(df_kardex))

st.divider()

tab_inv, tab_op, tab_bom_crp, tab_drp, tab_eoq, tab_rep = st.tabs([
    "1. Inventario y Kardex",
    "2. Transacciones",
    "3. Explosión BOM y CRP",
    "4. Simulador DRP",
    "5. Simulador EOQ (MP-01)",
    "6. Exportar Reportes",
])

with tab_inv:
    st.subheader("Inventario actual de planta y almacén")
    st.dataframe(df_art, use_container_width=True, hide_index=True)

    st.subheader("Historial de movimientos (Kardex)")
    st.dataframe(df_kardex.head(30), use_container_width=True, hide_index=True)

with tab_op:
    col_ped, col_ent, col_prod = st.columns(3)

    with col_ped:
        st.markdown("### Despachar pedido mayorista")
        cli = st.text_input("Cliente mayorista", value="Comercial Cajamarca S.A.C.")
        cod_pt = st.selectbox("Producto terminado", ["PT-01", "PT-02", "PT-03"])
        cant_ped = st.number_input("Cantidad (pares)", min_value=1, value=100, step=10)
        prec_ped = st.number_input("Precio unitario (S/)", min_value=0.0, value=85.0, step=5.0)
        if st.button("Registrar y despachar pedido", type="primary"):
            ok, msg = registrar_y_despachar_pedido(cli, cod_pt, int(cant_ped), float(prec_ped))
            (st.success if ok else st.error)(msg)
            st.rerun()

    with col_ent:
        st.markdown("### Entrada de almacén")
        cod_ent = st.selectbox("Artículo", df_art["codigo"].tolist(), key="sel_ent")
        cant_ent = st.number_input("Cantidad a ingresar", min_value=1.0, value=200.0, step=10.0)
        ref_ent = st.text_input("Referencia", value="OC-101")
        if st.button("Registrar entrada"):
            ok, msg = registrar_entrada_almacen(cod_ent, float(cant_ent), ref_ent)
            (st.success if ok else st.error)(msg)
            st.rerun()

    with col_prod:
        st.markdown("### Ejecutar Orden de Producción (PT-01)")
        sem_op = st.slider("Semana", min_value=1, max_value=6, value=1)
        cant_op = st.number_input("Pares PT-01 a fabricar", min_value=1, value=500, step=50)
        esc_op = st.selectbox("Escenario CRP", list(ESCENARIOS_CRP.keys()), index=3)
        if st.button("Ejecutar OP PT-01"):
            ok, msg = ejecutar_orden_produccion_pt01(int(sem_op), int(cant_op), esc_op)
            (st.success if ok else st.error)(msg)
            st.rerun()

with tab_bom_crp:
    pares_sim = st.number_input("Demanda / MPS semanal PT-01 (pares)", min_value=100, max_value=10000, value=1652, step=50)
    esc_sim = st.selectbox(
        "Escenario de capacidad CRP",
        list(ESCENARIOS_CRP.keys()),
        format_func=lambda k: f"{k} — {ESCENARIOS_CRP[k][0]}",
        index=3,
    )

    bom = explosionar_bom_pt01(int(pares_sim))
    crp = verificar_capacidad_crp(int(pares_sim), esc_sim)

    st.subheader("Explosión de materiales (BOM / MRP — PT-01)")
    st.write(f"Orden planeada PT-01: **{int(bom['orden_fabricar_pt01'])} pares** (Stock actual: {int(bom['stock_pt01'])})")
    st.markdown("**Nivel 1 — Subensambles (PP)**")
    st.dataframe(pd.DataFrame(bom["nivel_1"]), use_container_width=True, hide_index=True)
    st.markdown("**Nivel 2 — Materias primas (MP)**")
    st.dataframe(pd.DataFrame(bom["nivel_2"]), use_container_width=True, hide_index=True)

    st.subheader("Verificación de capacidad (CRP — CT-01 a CT-10)")
    st.info(
        f"Escenario **{crp['escenario']}** ({crp['nombre_escenario']}) · "
        f"Cuello de botella: **{crp['cuello_botella']}** · "
        f"Capacidad máxima sin sobrecarga: **{crp['cap_max_planta_pares']} pares/sem** · "
        f"Centros sobrecargados: **{crp['centros_sobrecargados']}**"
    )
    df_crp = pd.DataFrame(crp["detalle"])
    st.dataframe(df_crp, use_container_width=True, hide_index=True)
    st.bar_chart(df_crp.set_index("codigo")["utilizacion_pct"])

with tab_drp:
    st.subheader("Simulador DRP — Almacén Central de Cajamarca (Julio a Diciembre)")
    col_d1, col_d2, col_d3 = st.columns(3)
    with col_d1:
        ss_drp = st.number_input("Stock de seguridad (pares)", min_value=0, max_value=5000, value=500, step=50, key="drp_ss")
    with col_d2:
        lote_drp = st.number_input("Lote de reposición Q (pares)", min_value=500, max_value=15000, value=3000, step=500, key="drp_q")
    with col_d3:
        inv_ini_drp = st.number_input("Inventario inicial (pares)", min_value=0, max_value=15000, value=2700, step=100, key="drp_inv")

    res_drp = simular_drp(int(ss_drp), int(lote_drp), int(inv_ini_drp))

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Reposición total planeada", f"{res_drp['reposicion_total']:,} pares")
    m2.metric("Número de lotes", f"{res_drp['num_lotes']}")
    m3.metric("Inventario mínimo", f"{res_drp['inv_minimo']:,} pares ({res_drp['mes_menor_inv']})")
    m4.metric("Stock de seguridad", "Se mantiene" if res_drp["mantiene_ss"] else "En riesgo / Quiebre")

    st.caption(
        f"Inventario promedio: {res_drp['inv_promedio']:,} pares · Cobertura promedio: {res_drp['cobertura_meses']} meses · "
        f"Costo DRP: S/ {res_drp['costo_drp']:,.2f} vs base S/ {res_drp['costo_anterior']:,.2f} ({res_drp['reduccion_pct']}%)"
    )

    df_drp_sim = pd.DataFrame(res_drp["filas"])
    st.dataframe(df_drp_sim, use_container_width=True, hide_index=True)

    chart_drp = df_drp_sim.set_index("Mes")[["Inventario_Proyectado", "Stock_Seguridad"]]
    st.line_chart(chart_drp)

with tab_eoq:
    st.subheader("Simulador EOQ — Cuero Curtido (MP-01)")
    col_e1, col_e2, col_e3, col_e4, col_e5 = st.columns(5)
    with col_e1:
        d_eoq = st.number_input("Demanda anual D (fardos)", min_value=50.0, max_value=10000.0, value=600.0, step=25.0, key="eoq_d")
    with col_e2:
        s_eoq = st.number_input("Costo ordenar S (S/ pedido)", min_value=1.0, max_value=500.0, value=15.0, step=1.0, key="eoq_s")
    with col_e3:
        h_eoq = st.number_input("Costo mantener H (S/ und-año)", min_value=0.1, max_value=100.0, value=1.5, step=0.1, key="eoq_h")
    with col_e4:
        l_eoq = st.number_input("Lead time L (días laborables)", min_value=1.0, max_value=90.0, value=18.0, step=1.0, key="eoq_l")
    with col_e5:
        dias_eoq = st.number_input("Días laborables/año", min_value=100.0, max_value=365.0, value=306.0, step=1.0, key="eoq_dias")

    res_eoq = simular_eoq_mp01(float(d_eoq), float(s_eoq), float(h_eoq), float(l_eoq), float(dias_eoq))

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Q* redondeado", f"{res_eoq['q_redondeado']} fardos", f"Exacto: {res_eoq['q_exacto']}")
    k2.metric("Punto de reorden (ROP)", f"{res_eoq['rop_redondeado']} fardos", f"Demanda diaria: {res_eoq['demanda_diaria']}")
    k3.metric("Pedidos / año", f"{res_eoq['pedidos_anio']}", f"Cada {res_eoq['tiempo_entre_pedidos_dias']} días")
    k4.metric("Costo total anual", f"S/ {res_eoq['costo_total']:,.2f}", f"Ord S/ {res_eoq['costo_ordenar']:.2f} + Mant S/ {res_eoq['costo_mantener']:.2f}")

    df_sens = pd.DataFrame(res_eoq["sensibilidad"])
    st.markdown("**Sensibilidad del costo anual según tamaño de pedido Q (fardos)**")
    st.dataframe(df_sens, use_container_width=True, hide_index=True)
    st.line_chart(df_sens.set_index("Q_fardos")[["Costo_ordenar", "Costo_mantener", "Costo_total"]])

with tab_rep:
    st.subheader("Exportación de reportes operativos")
    pares_rep = st.number_input("MPS PT-01 para reporte Excel", min_value=100, max_value=10000, value=1652, step=50, key="rep_mps")
    esc_rep = st.selectbox("Escenario CRP para reporte Excel", list(ESCENARIOS_CRP.keys()), index=3, key="rep_esc")

    col_b1, col_b2 = st.columns(2)
    with col_b1:
        if st.button("Generar reporte Excel (.xlsx)", type="primary"):
            ruta_xlsx = exportar_reporte_operativo_excel(int(pares_rep), esc_rep)
            st.success(f"Excel generado en: {ruta_xlsx}")
            with open(ruta_xlsx, "rb") as f:
                st.download_button(
                    label="Descargar archivo .xlsx",
                    data=f.read(),
                    file_name=ruta_xlsx.name,
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )

    with col_b2:
        if st.button("Generar Kardex CSV (.csv)"):
            ruta_csv = exportar_kardex_csv()
            st.success(f"CSV generado en: {ruta_csv}")
            with open(ruta_csv, "rb") as f:
                st.download_button(
                    label="Descargar Kardex .csv",
                    data=f.read(),
                    file_name=ruta_csv.name,
                    mime="text/csv",
                )
                