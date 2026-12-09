"""Tablero público del Observatorio Fiscal de Despachos Contables (Streamlit).

Lee sólo archivos del repositorio: la capa oro publicada (publicacion/), los reportes de la
puerta de calidad (datos/plata, datos/oro) y los resultados del laboratorio estadístico
(laboratorio/resultados). Cada vez que el workflow semanal captura y el pipeline corre, el
tablero muestra los datos nuevos sin tocar código.

Ejecutar:  streamlit run tablero/app.py
"""
import json
import pathlib

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

RAIZ = pathlib.Path(__file__).resolve().parents[1]
RES = RAIZ / "laboratorio" / "resultados"
AZUL, GRIS = "#1f4e79", "#8c8c8c"
COLORES = {"Norte": "#1f4e79", "Centro Norte": "#5b9bd5", "Centro": "#b03a2e", "Sur": "#2e7d32"}

st.set_page_config(page_title="Observatorio Fiscal de Despachos Contables", layout="wide")


@st.cache_data(ttl=3600)
def cargar():
    leer = lambda p: json.loads((RAIZ / p).read_text(encoding="utf-8"))
    obs = pd.read_csv(RAIZ / "publicacion" / "observatorio_fiscal_mensual.csv")
    obs["mes"] = pd.PeriodIndex(obs["mes"], freq="M").to_timestamp()
    # plotly (d3-geo) espera los anillos exteriores en sentido horario; geoBoundaries sigue RFC 7946 (antihorario)
    import geopandas as gpd
    from shapely.geometry.polygon import orient
    gdf = gpd.read_file(sorted((RAIZ / "datos/bronce/geoboundaries/entidades_mx_adm1").glob("*.json"))[-1])
    gdf["geometry"] = gdf.geometry.simplify(0.01).apply(
        lambda g: orient(g, sign=-1.0) if g.geom_type == "Polygon" else type(g)([orient(p, sign=-1.0) for p in g.geoms]))
    geojson = json.loads(gdf[["shapeISO", "geometry"]].to_json())
    return {
        "obs": obs,
        "pron": pd.read_csv(RES / "e1_pronostico.csv"),
        "sel": pd.read_csv(RES / "e1_seleccion_modelos.csv", header=[0, 1], index_col=0),
        "e1": leer("laboratorio/resultados/e1_resumen.json"),
        "e2": leer("laboratorio/resultados/e2_resumen.json"),
        "efectos": pd.read_csv(RES / "e2_efectos_2k3.csv", index_col=0),
        "f3": pd.read_csv(RES / "e2_factorial_2k3.csv"),
        "e3": leer("laboratorio/resultados/e3_resumen.json"),
        "scores": pd.read_csv(RES / "e3_scores.csv", dtype={"cve_ent": str, "cve_mun": str}),
        "cargas": pd.read_csv(RES / "e3_pca_cargas.csv", index_col=0),
        "regiones": pd.read_csv(RES / "e3_regiones.csv", index_col=0),
        "ent": pd.read_csv(RAIZ / "publicacion" / "infraestructura_fiscal_entidades.csv"),
        "geojson": geojson,
        "plata": leer("datos/plata/reporte.json"),
        "oro": leer("datos/oro/reporte.json"),
        "geo": leer("datos/oro/geo_reporte.json"),
    }


D = cargar()
obs, pron, e1, e2, e3 = D["obs"], D["pron"], D["e1"], D["e2"], D["e3"]
ultima = pd.to_datetime(obs["fecha_ingesta"]).max()

st.title("Observatorio Fiscal de Despachos Contables")
st.caption(f"Tipo de cambio, inflación y mercado de despachos contables en México · datos de Banxico, INEGI (DENUE) y OpenStreetMap · "
           f"última captura: {ultima:%d/%m/%Y %H:%M} UTC · equipo: Cristopher Amaro Granero y Yerik Monroy García")

t_inicio, t_pron, t_exp, t_mapa, t_geo, t_cal = st.tabs(
    ["Hallazgos", "Pronóstico del dólar", "Experimento", "Mapa de mercados", "Mapa geográfico", "Calidad de los datos"])

# ---------------------------------------------------------------- hallazgos
with t_inicio:
    p1 = pron.iloc[0]
    c1, c2, c3 = st.columns(3)
    c1.metric(f"Dólar FIX esperado en {p1['mes']}", f"${p1['pronostico']:.2f}", help="Pronóstico ARIMA(0,1,1); intervalo de 95 % en la pestaña Pronóstico")
    c2.metric("Lectura del DENUE más rápida", f"{e2['mejora_pct']:.0f} % menos tiempo", help="Experimento factorial 2³ con corrida de confirmación")
    c3.metric("Municipios en el mapa de mercados", f"{e3['municipios']}", help=f"Cubren {e3['despachos_cubiertos']:,} despachos contables")
    st.markdown(f"""
**1. El dólar no tiene temporada; lo que importa es el rango.** El mejor pronóstico para los próximos meses es prácticamente el nivel actual
(≈ ${p1['pronostico']:.2f}), pero a seis meses puede estar, con 95 % de confianza, entre ${pron.iloc[-1]['inf_95']:.2f} y ${pron.iloc[-1]['sup_95']:.2f}.
Un modelo más complejo (Holt-Winters) se equivoca más, porque supone una estacionalidad que no existe.

**2. Nuestro pipeline lee el DENUE {e2['mejora_pct']:.0f} % más rápido sin perder un solo dato.** De 74 corridas experimentales
y 20 de confirmación, ninguna cambió el resultado. La combinación ganadora: motor pyarrow, sólo las columnas no personales y archivo descomprimido una vez.

**3. El mercado de despachos contables tiene perfiles distintos por región, pero se decide por municipio.**
El Norte tiene despachos más grandes y mercados más dispersos; el Sur, mercados de microdespachos.
La región explica sólo ≈ 6 % del perfil (MANOVA, Pillai = {e3['pillai']:.3f}, p = {e3['pillai_p']:.3f}): la decisión de dónde abrir o vender debe tomarse con el mapa municipal.
""")
    st.info("Cómo leer las cifras: cada hallazgo viene de un notebook reproducible en `laboratorio/` y declara sus supuestos; "
            "cuando un supuesto falla, el resultado se publica con un método que no depende de él.")

# ---------------------------------------------------------------- pronóstico
with t_pron:
    st.subheader("Tipo de cambio FIX promedio mensual y pronóstico a 6 meses")
    desde = st.slider("Mostrar historia desde", 2011, 2025, 2020)
    h = obs[obs["mes"].dt.year >= desde]
    idx = pd.PeriodIndex(pron["mes"], freq="M").to_timestamp()
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=list(idx) + list(idx[::-1]), y=list(pron["sup_95"]) + list(pron["inf_95"][::-1]),
                             fill="toself", fillcolor="rgba(31,78,121,.15)", line=dict(width=0), name="Intervalo 95 %"))
    fig.add_trace(go.Scatter(x=list(idx) + list(idx[::-1]), y=list(pron["sup_80"]) + list(pron["inf_80"][::-1]),
                             fill="toself", fillcolor="rgba(31,78,121,.30)", line=dict(width=0), name="Intervalo 80 %"))
    fig.add_trace(go.Scatter(x=h["mes"], y=h["fix_prom"], line=dict(color="black"), name="FIX observado"))
    fig.add_trace(go.Scatter(x=idx, y=pron["pronostico"], line=dict(color=AZUL, width=3), mode="lines+markers", name="Pronóstico"))
    fig.update_layout(height=420, yaxis_title="pesos por dólar", margin=dict(t=10), legend=dict(orientation="h"))
    st.plotly_chart(fig, use_container_width=True)
    st.success(e1["frase_cliente"])
    c1, c2 = st.columns([3, 2])
    with c1:
        st.markdown("**Pronóstico mensual**")
        st.dataframe(pron.rename(columns={"pronostico": "pronóstico", "inf_95": "mín. 95 %", "sup_95": "máx. 95 %",
                                          "inf_80": "mín. 80 %", "sup_80": "máx. 80 %",
                                          "inf_95_empirico": "mín. empírico", "sup_95_empirico": "máx. empírico"}),
                     hide_index=True, use_container_width=True)
    with c2:
        st.markdown("**Cómo se eligió el modelo** (error a 6 meses en 36 cortes que el modelo no vio)")
        sel = D["sel"]["Origen móvil h=6"][["MAE", "MAPE %"]].sort_values("MAPE %")
        st.dataframe(sel.round(3), use_container_width=True)
    st.caption(f"Modelo: {e1['modelo']} · error medio a 6 meses: {e1['mape_movil_h6']:.1f} % · residuos sin autocorrelación "
               f"(Ljung-Box p = {e1['ljung_box_p12']:.2f}). Los residuos tienen colas pesadas: ante un choque (elección, crisis) "
               "el valor puede salir del rango; el intervalo empírico es la referencia conservadora. "
               "El tipo de cambio de mercado no sustituye al publicado en el DOF para efectos fiscales.")

# ---------------------------------------------------------------- experimento
with t_exp:
    st.subheader("¿Qué configuración lee el DENUE más rápido sin errores?")
    c1, c2, c3 = st.columns(3)
    c1.metric("Configuración actual", f"{e2['actual_media_seg']:.3f} s")
    c2.metric("Combinación óptima", f"{e2['media_observada_seg']:.3f} s", f"-{e2['mejora_pct']:.0f} %", delta_color="inverse")
    c3.metric("Errores en la confirmación", f"{e2['tasa_error']:.0%}")
    ef = D["efectos"].reset_index().rename(columns={"index": "efecto"})
    nombres = {"A": "A · motor pyarrow", "B": "B · sólo lista blanca", "C": "C · CSV descomprimido", "AB": "A×B", "AC": "A×C", "BC": "B×C", "ABC": "A×B×C"}
    ef["efecto"] = ef["efecto"].map(nombres)
    ef["significativo"] = np.where(ef["p"] < 0.05, "sí (p < 0.05)", "no")
    fig = px.bar(ef.iloc[::-1], x="cambio en tiempo %", y="efecto", color="significativo", orientation="h",
                 color_discrete_map={"sí (p < 0.05)": AZUL, "no": GRIS}, height=330)
    fig.update_layout(margin=dict(t=10), xaxis_title="cambio en el tiempo de lectura (%)", yaxis_title="")
    st.plotly_chart(fig, use_container_width=True)
    tr = D["f3"].groupby(["motor", "columnas", "origen"])[["segundos", "memoria_mb"]].mean().round(3).sort_values("segundos").reset_index()
    st.dataframe(tr, hide_index=True, use_container_width=True)
    st.caption(f"Diseño 2³ con 3 réplicas en bloques y orden aleatorio, ANOVA sobre log(tiempo); corrida de confirmación: "
               f"media observada {e2['media_observada_seg']:.3f} s dentro del intervalo predicho {e2['optimo']['pi95']}. "
               "Detalle en laboratorio/E2_experimento_factorial.ipynb.")

# ---------------------------------------------------------------- mapa PCA
with t_mapa:
    st.subheader("Mapa de mercados municipales de despachos contables")
    sc = D["scores"]
    regiones = st.multiselect("Regiones", list(COLORES), default=list(COLORES))
    s = sc[sc["region"].isin(regiones)]
    fig = px.scatter(s, x="CP1", y="CP2", color="region", size="n", size_max=28, color_discrete_map=COLORES,
                     hover_name="municipio", hover_data={"entidad": True, "n": True, "CP1": ":.2f", "CP2": ":.2f", "region": False},
                     labels={"CP1": "← mercados de microdespachos · Tamaño y profesionalización · mercados grandes y profesionalizados →",
                             "CP2": "← concentrado en edificios · Dispersión territorial · disperso →", "n": "despachos"}, height=560)
    fig.add_hline(y=0, line_color="#cccccc"); fig.add_vline(x=0, line_color="#cccccc")
    fig.update_layout(margin=dict(t=10))
    st.plotly_chart(fig, use_container_width=True)
    st.markdown(f"""
**Cómo leerlo.** Cada punto es un municipio con 15 despachos o más (tamaño = número de despachos). Los dos ejes resumen seis variables
y explican el {e3['varianza_cp1_cp2_pct']:.0f} % de las diferencias entre municipios:

* **Derecha:** plazas grandes con firmas medianas y grandes (Guadalajara, Monterrey, alcaldías corporativas de la Ciudad de México). Ahí está el cliente de un software para firmas.
* **Izquierda:** mercados de despachos de 1 a 5 personas, con menos competencia de firmas grandes.
* **Arriba / abajo:** mercados dispersos en el territorio contra mercados concentrados en edificios de oficinas.

Las regiones difieren de forma significativa (MANOVA: Pillai = {e3['pillai']:.3f}, p = {e3['pillai_p']:.3f}; permutaciones p = {e3['p_permutaciones']:.3f}),
pero la región explica poco: dentro de cada región hay municipios en todo el mapa.
""")
    st.dataframe(D["regiones"][["municipios", "CP1", "CP2", "CP3"]], use_container_width=True)

# ---------------------------------------------------------------- mapa geográfico
with t_geo:
    st.subheader("Despachos contables y bancos por entidad")
    ent = D["ent"]
    opciones = {"denue_contables": "Despachos contables (DENUE)", "denue_por_1000km2": "Despachos por 1,000 km²",
                "denue_contables_11_o_mas": "Despachos con 11 personas o más", "banco": "Sucursales bancarias (OSM)",
                "oficina_sat": "Oficinas del SAT (OSM)"}
    var = st.selectbox("Variable", list(opciones), format_func=opciones.get)
    fig = px.choropleth(ent, geojson=D["geojson"], locations="clave_iso", featureidkey="properties.shapeISO", color=var,
                        hover_name="entidad", color_continuous_scale="Blues", labels={var: opciones[var]}, height=560)
    fig.update_geos(fitbounds="locations", visible=False); fig.update_layout(margin=dict(t=10, b=0))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Fuente: DENUE del INEGI (sector 54, clases 541211 y 541219) y OpenStreetMap vía Overpass, unidos a los límites "
               "estatales de geoBoundaries con GeoPandas. OSM tiene baja cobertura de despachos; el DENUE es la fuente de referencia.")

# ---------------------------------------------------------------- calidad
with t_cal:
    st.subheader("Puerta de calidad: qué entró y qué se rechazó")
    pl, oro, geo = D["plata"], D["oro"], D["geo"]
    den = geo.get("denue", {})
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Registros Banxico validados", f"{pl['validos']:,}", f"{pl['cuarentena']} en cuarentena", delta_color="off")
    c2.metric("Puntos OSM validados", f"{geo['validos']:,}", f"{geo['cuarentena']} en cuarentena", delta_color="off")
    c3.metric("Despachos DENUE validados", f"{den.get('validos', 0):,}", f"{den.get('cuarentena', 0)} en cuarentena", delta_color="off")
    c4.metric("Meses completos en oro", f"{oro['meses_completos']}")
    filas = [{"serie": k, "registros": v.get("registros"), "faltantes": v["faltantes"]["faltantes"],
              "mecanismo de faltantes": v["faltantes"]["mecanismo"], "atípicos (consenso)": v["atipicos"]["consenso_2_o_mas"],
              "archivo de bronce": v["linaje"]["archivo_bronce"].split("/")[-1], "capturado": v["linaje"]["fecha_ingesta"]}
             for k, v in pl["series"].items()]
    st.dataframe(pd.DataFrame(filas), hide_index=True, use_container_width=True)
    st.markdown("""
Cada dato pasa por la puerta de calidad (Pandera) al ir de bronce a plata: esquema, tipos, rangos, unicidad y reglas de negocio.
Lo que no cumple va a `datos/cuarentena/` con su motivo; nunca se borra en silencio. Cada fila de la capa oro conserva el archivo
de bronce y su SHA-256 (linaje). La captura corre sola cada semana con GitHub Actions.
""")
    st.caption("Los meses parciales (inicio de 2010 y el mes en curso) se excluyen del análisis: " + ", ".join(oro["meses_parciales"][-2:]))
