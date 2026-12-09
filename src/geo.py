"""Fuente especializada geoespacial (E2): Bronce -> Plata -> Oro con GeoPandas.

Bronce  osm_overpass/infraestructura_contable_mx/<captura>.json   (puntos OSM, ODbL)
        geoboundaries/entidades_mx_adm1/<captura>.json             (32 entidades, CC BY 3.0 IGO)
Plata   datos/plata/geo_puntos.csv     un punto por elemento OSM: categoria, lon, lat, entidad + linaje
Oro     datos/oro/geo_entidades.csv    conteos y densidad por entidad + linaje
        docs/E2/mapa_infraestructura.png

Privacidad: de OSM sólo se conservan id, tipo, categoría y coordenadas. Nombres, teléfonos,
correos y direcciones se descartan al leer Bronce, y el producto final está agregado por entidad.
"""
import json
import pathlib
import re

import geopandas as gpd
import pandas as pd

import capturas
import denue
import incremental
import linaje
from capturas import ErrorContrato

RAIZ = pathlib.Path(__file__).resolve().parents[1]
CRS_MX = "EPSG:6372"  # Mexico ITRF2008 / LCC: áreas en metros
CAJA_MX = (-118.6, 14.3, -86.5, 32.8)  # lon_min, lat_min, lon_max, lat_max
CATEGORIAS = ["despacho_contable", "asesor_fiscal", "oficina_sat", "recaudacion_local", "banco"]


def categoria(tags: dict) -> str | None:
    if tags.get("office") == "accountant":
        return "despacho_contable"
    if tags.get("office") == "tax_advisor":
        return "asesor_fiscal"
    nombre = tags.get("name", "").lower()
    if "administración tributaria" in nombre or "administracion tributaria" in nombre or re.match(r"sat\b", nombre):
        return "oficina_sat"          # federal
    if tags.get("government") == "tax":
        return "recaudacion_local"    # recaudadoras y tesorerías estatales o municipales
    if tags.get("amenity") == "bank":
        return "banco"
    return None


def _ultima(raiz, fuente, serie, patron="*.json"):
    snaps = sorted((raiz / "datos" / "bronce" / fuente / serie).glob(patron))
    if not snaps:
        raise FileNotFoundError(f"no hay captura de {fuente}/{serie}: correr src/extractor_geo.py")
    return snaps[-1]


def leer_puntos(ruta: pathlib.Path, ficha: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Devuelve (validos, cuarentena). Sólo se leen campos no personales."""
    d = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(d.get("elements"), list) or not d["elements"]:
        raise ErrorContrato("la respuesta de Overpass no trae elementos")
    elems = d["elements"]
    filas = []
    for e in elems:
        lon, lat = (e.get("lon"), e.get("lat")) if e["type"] == "node" else \
                   (e.get("center", {}).get("lon"), e.get("center", {}).get("lat"))
        filas.append({"osm_tipo": e["type"], "osm_id": e["id"], "categoria": categoria(e.get("tags", {})),
                      "lon": lon, "lat": lat})
    df = pd.DataFrame(filas, columns=["osm_tipo", "osm_id", "categoria", "lon", "lat"])
    motivo = pd.Series("", index=df.index)
    motivo[df["categoria"].isna()] += "categoria_no_reconocida; "
    motivo[df["lon"].isna() | df["lat"].isna()] += "sin_coordenadas; "
    fuera = ~(df["lon"].between(CAJA_MX[0], CAJA_MX[2]) & df["lat"].between(CAJA_MX[1], CAJA_MX[3]))
    motivo[fuera & df["lon"].notna()] += "fuera_de_mexico; "
    motivo[df.duplicated(["osm_tipo", "osm_id"])] += "duplicado; "
    df = df.assign(**{k: v for k, v in ficha.items() if k not in ("fuente", "serie")})
    mal = motivo.ne("")
    return df[~mal].reset_index(drop=True), df[mal].assign(motivo=motivo[mal].str.rstrip("; ")).reset_index(drop=True)


def leer_entidades(ruta: pathlib.Path, ficha: dict | None = None) -> gpd.GeoDataFrame:
    g = gpd.read_file(ruta)
    faltan = {"shapeName", "shapeISO", "geometry"} - set(g.columns)
    if faltan or len(g) != 32 or not g.geometry.is_valid.all():
        raise ErrorContrato(f"geoBoundaries: se esperaban 32 entidades válidas con shapeName y shapeISO "
                            f"(hay {len(g)}, faltan columnas {sorted(faltan)})")
    g = g[["shapeName", "shapeISO", "geometry"]]
    g = g.rename(columns={"shapeName": "entidad", "shapeISO": "clave_iso"})
    g["entidad"] = g["entidad"].replace({"Distrito Federal": "Ciudad de México"})  # nombre oficial desde 2016
    g.loc[g["entidad"] == "Ciudad de México", "clave_iso"] = "MX-CMX"  # geoBoundaries le pone MX-MEX, igual que al Edomex
    return g.set_crs("EPSG:4326", allow_override=True)


def asignar_entidad(puntos: pd.DataFrame, entidades: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Unión espacial punto-en-polígono. Los puntos en la costa que caen fuera del polígono
    simplificado se asignan a la entidad más cercana (máximo 5 km) y se marcan."""
    gp = gpd.GeoDataFrame(puntos, geometry=gpd.points_from_xy(puntos["lon"], puntos["lat"]), crs="EPSG:4326")
    dentro = gpd.sjoin(gp, entidades[["entidad", "clave_iso", "geometry"]], how="left", predicate="within")
    dentro = dentro[~dentro.index.duplicated()].drop(columns="index_right")
    dentro["asignacion"] = "dentro"
    faltan = dentro["entidad"].isna()
    if faltan.any():
        cerca = gpd.sjoin_nearest(gp[faltan].to_crs(CRS_MX), entidades.to_crs(CRS_MX)[["entidad", "clave_iso", "geometry"]],
                                  how="left", max_distance=5000)
        cerca = cerca[~cerca.index.duplicated()]
        dentro.loc[faltan, ["entidad", "clave_iso"]] = cerca[["entidad", "clave_iso"]].to_numpy()
        dentro.loc[faltan, "asignacion"] = "mas_cercana_5km"
    dentro.loc[dentro["entidad"].isna(), "asignacion"] = "sin_entidad"
    return dentro


def resumir(puntos: gpd.GeoDataFrame, entidades: gpd.GeoDataFrame, lin_puntos: dict, lin_ent: dict) -> gpd.GeoDataFrame:
    conteo = pd.crosstab(puntos["entidad"], puntos["categoria"]).reindex(columns=CATEGORIAS, fill_value=0)
    ent = entidades.copy()
    ent["area_km2"] = ent.to_crs(CRS_MX).area / 1e6
    ent = ent.merge(conteo, left_on="entidad", right_index=True, how="left")
    ent[CATEGORIAS] = ent[CATEGORIAS].fillna(0).astype(int)
    ent["total"] = ent[CATEGORIAS].sum(axis=1)
    ent["contables_y_fiscales"] = ent[["despacho_contable", "asesor_fiscal", "oficina_sat", "recaudacion_local"]].sum(axis=1)
    ent["bancos_por_1000km2"] = 1000 * ent["banco"] / ent["area_km2"]
    ent["pct_nacional_bancos"] = 100 * ent["banco"] / max(ent["banco"].sum(), 1)
    # Linaje: cada fila apunta a los dos archivos de Bronce que la formaron
    ent["archivo_bronce_puntos"], ent["sha256_bronce_puntos"] = lin_puntos["archivo_bronce"], lin_puntos["sha256_bronce"]
    ent["archivo_bronce_entidades"], ent["sha256_bronce_entidades"] = lin_ent["archivo_bronce"], lin_ent["sha256_bronce"]
    ent["fecha_ingesta"] = max(lin_puntos["fecha_ingesta"], lin_ent["fecha_ingesta"])
    return ent.sort_values("entidad").reset_index(drop=True)


TOLERANCIA_MAPA_M = 500   # a la escala del mapa nacional, 500 m no se distinguen


def para_dibujar(ent: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """E3: los polígonos de geoBoundaries tienen 88 mil vértices; dibujarlos era lo más lento de la etapa.
    Para el mapa (no para la unión espacial, que sigue usando la geometría completa) se simplifican."""
    e = ent.to_crs(CRS_MX)
    e["geometry"] = e.geometry.simplify(TOLERANCIA_MAPA_M, preserve_topology=True)
    return e


def mapa_vigente(raiz, nombre: str, datos: pd.DataFrame, ruta: pathlib.Path) -> tuple[bool, str]:
    """E3: si la tabla que alimenta el mapa y el código no cambiaron, la imagen ya está al día."""
    h = incremental.huella([str(pd.util.hash_pandas_object(datos, index=False).sum())], ["geo.py", "denue.py"])
    return incremental.vigente(raiz, nombre, h, [ruta]), h


def mapa(ent: gpd.GeoDataFrame, puntos: gpd.GeoDataFrame, ruta: pathlib.Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    e = para_dibujar(ent)
    p = puntos.to_crs(CRS_MX)
    fig, ax = plt.subplots(figsize=(11, 7.5))
    e.plot(column="bancos_por_1000km2", cmap="Blues", scheme="Quantiles", k=5, legend=True, ax=ax,
           edgecolor="white", linewidth=0.6,
           legend_kwds={"title": "Bancos por 1,000 km²", "loc": "lower left", "fontsize": 9, "title_fontsize": 9,
                        "fmt": "{:.1f}", "frameon": False})
    escala = ax.get_legend()
    estilos = {"despacho_contable": ("#d23a2a", "o", "Despacho contable"),
               "asesor_fiscal": ("#e08a1e", "s", "Asesor fiscal"),
               "oficina_sat": ("#111111", "^", "Oficina del SAT"),
               "recaudacion_local": ("#7a5cc2", "v", "Recaudación estatal o municipal")}
    for cat, (color, marca, etiqueta) in estilos.items():
        sub = p[p["categoria"] == cat]
        if len(sub):
            sub.plot(ax=ax, color=color, marker=marca, markersize=18, label=f"{etiqueta} ({len(sub)})",
                     edgecolor="white", linewidth=0.4)
    nombres = tuple(v[2] for v in estilos.values())
    hs = [(h, l) for h, l in zip(*ax.get_legend_handles_labels()) if l.startswith(nombres)]
    ax.legend(*zip(*hs), loc="upper right", fontsize=9, frameon=False)
    ax.add_artist(escala)  # conserva la leyenda de la escala de color
    ax.set_axis_off()
    ax.set_title("Infraestructura contable y fiscal en OpenStreetMap, por entidad", fontsize=13, loc="left")
    fecha = ent["fecha_ingesta"].iloc[0][:10]
    fig.text(0.01, 0.01, f"Fuente: © colaboradores de OpenStreetMap (ODbL), captura {fecha}; límites: geoBoundaries / INEGI "
             "(CC BY 3.0 IGO). Densidad en clases por quintiles.", fontsize=8, color="#555")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(ruta, dpi=150, bbox_inches="tight")
    plt.close(fig)


def _denue(raiz, entidades, ent, lin_e, dp, do, dq, con_mapa) -> dict:
    """Segunda fuente: DENUE. Si aun no hay captura (la baja GitHub Actions), se omite con aviso."""
    try:
        r = _ultima(raiz, "inegi_denue", "denue_sector54", "*.zip")
    except FileNotFoundError as e:
        print("AVISO denue:", e)
        return {"capturado": False}
    # E3: si el zip, los polígonos y el código son los mismos que en la corrida anterior,
    # se reutilizan los puntos ya procesados en lugar de releer el zip y repetir la unión espacial.
    salidas = [dp / "geo_denue_contables.csv", dq / "geo_denue_cuarentena.csv", do / "geo_municipios.csv"]
    h = incremental.huella([linaje.sha256(r), lin_e["sha256_bronce"]], ["denue.py", "geo.py", "capturas.py"])
    reutilizado = incremental.vigente(raiz, "denue", h, salidas)
    if reutilizado:
        pts = pd.read_csv(salidas[0], dtype={"cve_ent": str, "cve_mun": str, "codigo_act": str, "id": str})
        cuarentena = pd.read_csv(salidas[1], dtype=str)
        municipios = pd.read_csv(salidas[2], dtype={"cve_ent": str, "cve_mun": str, "cve_geo": str})
        lin_d = pts.iloc[0][["archivo_bronce", "sha256_bronce", "fecha_ingesta"]].to_dict()
        descartadas = []
        validos = pts
    else:
        try:
            lin_d, (validos, cuarentena), descartadas = capturas.elegir(
                raiz, "inegi_denue", "denue_sector54", denue.leer, "*.zip")
        except ErrorContrato as e:
            print("AVISO denue:", e)
            return {"capturado": False, "error": str(e)}
        pts = asignar_entidad(validos, entidades).rename(columns={"entidad": "entidad_geo"})
        pts = pts.rename(columns={"entidad_denue": "entidad"}) if "entidad_denue" in pts else pts
        pts = pts.drop(columns="geometry")
        pts.to_csv(salidas[0], index=False, encoding="utf-8")
        cuarentena.to_csv(salidas[1], index=False, encoding="utf-8")
        municipios = denue.por_municipio(pts, lin_d, lin_e)
        municipios.to_csv(salidas[2], index=False, encoding="utf-8")
        incremental.guardar(raiz, "denue", h)
    conteo = denue.por_entidad(pts[pts["entidad_geo"].notna()])
    for c in conteo.columns:
        ent[c] = ent["entidad"].map(conteo[c]).fillna(0).astype(int)
    ent["denue_por_1000km2"] = 1000 * ent["denue_contables"] / ent["area_km2"]
    ent["pct_nacional_denue"] = 100 * ent["denue_contables"] / max(ent["denue_contables"].sum(), 1)
    osm = ent["despacho_contable"] + ent["asesor_fiscal"]
    ent["cobertura_osm_pct"] = (100 * osm / ent["denue_contables"].where(ent["denue_contables"] > 0)).round(2)
    ent["archivo_bronce_denue"], ent["sha256_bronce_denue"] = lin_d["archivo_bronce"], lin_d["sha256_bronce"]
    ent["fecha_ingesta"] = ent["fecha_ingesta"].where(ent["fecha_ingesta"] > lin_d["fecha_ingesta"], lin_d["fecha_ingesta"])
    ent.drop(columns="geometry").to_csv(do / "geo_entidades.csv", index=False, encoding="utf-8")
    if con_mapa:
        ruta = raiz / "docs" / "E2" / "mapa_despachos_denue.png"
        cols = ["entidad", "denue_por_1000km2", "cobertura_osm_pct", "denue_contables", "despacho_contable", "asesor_fiscal"]
        listo, h = mapa_vigente(raiz, "mapa_denue", ent[cols], ruta)
        if not listo:
            denue.mapa(ent, ruta, lin_d["fecha_ingesta"])
            incremental.guardar(raiz, "mapa_denue", h)
    return {"capturado": True, "reutilizado": reutilizado, "capturas_descartadas": descartadas,
            "registros": int(len(validos) + len(cuarentena)), "validos": int(len(validos)),
            "cuarentena": int(len(cuarentena)),
            "por_clase": pts["clase"].value_counts().to_dict(),
            "de_11_o_mas_personas": int(pts["de_11_o_mas"].sum()),
            "concordancia_entidad_pct": denue.concordancia(pts),
            "asignacion": pts["asignacion"].value_counts().to_dict(),
            "osm_entre_denue_pct": round(100 * float(osm.sum()) / max(int(ent["denue_contables"].sum()), 1), 2),
            "municipios_con_despachos": int(len(municipios)),
            "linaje": lin_d}


def ejecutar(raiz=RAIZ, con_mapa=True) -> dict:
    # E3: se usa la captura más reciente que cumpla el contrato; si está dañada, la anterior
    lin_p, (validos, cuarentena), desc_p = capturas.elegir(raiz, "osm_overpass", "infraestructura_contable_mx", leer_puntos)
    lin_e, entidades, desc_e = capturas.elegir(raiz, "geoboundaries", "entidades_mx_adm1", leer_entidades)
    puntos = asignar_entidad(validos, entidades)
    ent = resumir(puntos[puntos["entidad"].notna()], entidades, lin_p, lin_e)

    dp, do, dq = (raiz / "datos" / c for c in ("plata", "oro", "cuarentena"))
    for d in (dp, do, dq):
        d.mkdir(parents=True, exist_ok=True)
    puntos.drop(columns="geometry").to_csv(dp / "geo_puntos.csv", index=False, encoding="utf-8")
    cuarentena.to_csv(dq / "geo_cuarentena.csv", index=False, encoding="utf-8")
    ent.drop(columns="geometry").to_csv(do / "geo_entidades.csv", index=False, encoding="utf-8")
    if con_mapa:
        ruta = raiz / "docs" / "E2" / "mapa_infraestructura.png"
        con_ent = puntos[puntos["entidad"].notna()]
        datos = pd.concat([ent[["entidad", "bancos_por_1000km2", "fecha_ingesta"]],
                           con_ent[["categoria", "lon", "lat"]]], ignore_index=True)
        listo, h = mapa_vigente(raiz, "mapa_infraestructura", datos, ruta)
        if not listo:
            mapa(ent, con_ent, ruta)
            incremental.guardar(raiz, "mapa_infraestructura", h)
    rep_denue = _denue(raiz, entidades, ent, lin_e, dp, do, dq, con_mapa)
    rep = {"elementos_bronce": int(len(validos) + len(cuarentena)), "validos": int(len(validos)),
           "cuarentena": int(len(cuarentena)),
           "motivos_cuarentena": cuarentena["motivo"].value_counts().to_dict() if len(cuarentena) else {},
           "por_categoria": puntos["categoria"].value_counts().to_dict(),
           "asignacion": puntos["asignacion"].value_counts().to_dict(),
           "entidades": int(len(ent)), "entidades_sin_despachos": int((ent["contables_y_fiscales"] == 0).sum()),
           "denue": rep_denue,
           "capturas_descartadas": desc_p + desc_e,
           "linaje": {"puntos": lin_p, "entidades": lin_e, "denue": rep_denue.get("linaje")}}
    (do / "geo_reporte.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    return rep


if __name__ == "__main__":
    r = ejecutar()
    print(json.dumps({k: v for k, v in r.items() if k != "linaje"}, indent=2, ensure_ascii=False))
