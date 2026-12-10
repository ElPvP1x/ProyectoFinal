# Ficha de entrega técnica — E3

| Campo | Valor |
|---|---|
| Equipo / integrantes | Cristopher Amaro Granero, Yerik Monroy García |
| Repositorio | https://github.com/ElPvP1x/ProyectoFinal |
| Tag | `e3` |
| Línea base de la comparativa | tag `e2` |
| Dataset publicado | carpeta [`publicacion/`](../../publicacion/) · GitHub Release `dataset-v1.0.0` |
| Corrida de GitHub Actions | [corrida 46457821712](https://github.com/ElPvP1x/ProyectoFinal/actions/runs/46457821712) (30-nov-2026): descargó el DENUE, generó `publicacion/` con las 3 tablas y pasó las 28 pruebas |

## Resumen en tres líneas

Se optimizó el pipeline con mejoras medidas contra el tag `e2` (−47.6 % de tiempo con insumos sin cambios, −21.8 % de memoria, 0 de 12 fallas inyectadas sin contener) y se publicó el dataset con licencia abierta y datasheet.
El análisis multivariado de 213 municipios (PCA y MANOVA) muestra perfiles regionales significativos pero pequeños.
Se autoevaluó el proceso contra MoProSoft y CMMI y se hizo la retrospectiva PSP; el análisis multivariado y los documentos de calidad se completaron el 9 de diciembre.

## Ingeniería de Datos

| Criterio de la rúbrica | Evidencia (enlace) | Nota del equipo |
|---|---|---|
| Optimización medida (50) | `bench/benchmark.py`, `docs/E3/benchmark.png`, `docs/E3/benchmark_resumen.csv`, `docs/E3/inyeccion_fallas.csv`, [`docs/E3/ENTREGA.md`](ENTREGA.md) | Desde cero el tiempo no mejora (−2.6 %); se reporta |
| Dataset publicado (40) | `publicacion/`, `docs/E3/datasheet.md`, `publicacion/LICENCIA.md`, `publicacion/datapackage.json` | CC BY 4.0 y ODbL 1.0; hashes en `SHA256SUMS` |

## Análisis Estadístico

| Criterio de la rúbrica | Evidencia (enlace) | Nota del equipo |
|---|---|---|
| Matriz y normalidad multivariada (15) | `laboratorio/E3_multivariado_despachos.ipynb`, `laboratorio/figuras/e3_qq_mahalanobis.png`, `e3_correlaciones.png` | Seis variables; Mardia y Henze-Zirkler rechazan normalidad |
| Componentes principales (35) | `laboratorio/figuras/e3_sedimentacion.png`, `e3_biplot.png`, `laboratorio/resultados/e3_pca_cargas.csv` | Dos componentes con 66 % de varianza, con nombre de negocio |
| MANOVA (25) | `laboratorio/resultados/e3_manova.csv`, `laboratorio/figuras/e3_permutaciones.png` | Wilks 0.833 y Pillai 0.176 (p = 0.004); permutaciones p = 0.002 |
| Mapa en el tablero (15) | `tablero/app.py`, `laboratorio/resultados/e3_scores.csv` | Tablero local; sin URL pública |

## Calidad en los Sistemas de Información

| Criterio de la rúbrica | Evidencia (enlace) | Nota del equipo |
|---|---|---|
| Cierre de la auditoría (30) | `docs/calidad/auditoria.md` (sección 4) | 0 críticos; 4 mayores cerrados y 3 mayores y 4 menores abiertos |
| Modelos de proceso (25) | `docs/calidad/modelos-proceso.md` | MoProSoft y CMMI con brechas; madurez estimada: 2 |
| Retrospectiva PSP (25) | `docs/calidad/retrospectiva-psp.md`, `calidad/*.csv` | **Los registros de Cristopher están vacíos**; solo hay datos de Yerik (E2 y E3) |
| Tendencias (10) | `docs/calidad/informe-calidad.md` |  |

## Relatoría de etapa

[`docs/relatoria-E3.md`](../relatoria-E3.md)

## Issues de la entrega anterior

No hay issues abiertos ni cerrados en el repositorio (consultado en GitHub el 9 de diciembre de 2026): los docentes no dejaron observaciones como issues, así que no hay commits que los cierren.

## Entregables

| Entregable | Ubicación | Estado |
|---|---|---|
| Comparativa de tiempo de ejecución | `bench/benchmark.py` · `docs/E3/benchmark_resumen.csv`, `benchmark_corridas.csv`, `benchmark.png` | [x] 5 repeticiones por versión |
| Comparativa de uso de memoria | mismos archivos (RSS del proceso y pico por etapa con `tracemalloc`) | [x] |
| Comparativa de reducción de errores | `bench/inyeccion_fallas.py` · `docs/E3/inyeccion_fallas.csv` | [x] 12 fallas inyectadas por versión |
| Optimizaciones | `src/capturas.py`, `src/incremental.py`, `src/denue.py`, `src/geo.py`, `src/oro.py`, `src/linaje.py` | [x] |
| Dataset limpio con licencia abierta | `publicacion/` (CSV y Parquet) · `publicacion/LICENCIA.md` | [x] CC BY 4.0 y ODbL 1.0 |
| Descripción legible por máquina | `publicacion/datapackage.json` (Frictionless Data Package) · `publicacion/SHA256SUMS` | [x] |
| Datasheet for Datasets | `docs/E3/datasheet.md` | [x] motivación, composición, recolección, preprocesamiento, usos, distribución y mantenimiento |
| Pruebas | `tests/test_e3.py` (10 nuevas) | [x] 28 de 28 pasan |
| Relatoría de etapa | `docs/relatoria-E3.md` | [x] |
| Registros PSP | `calidad/tiempo-yerik.csv`, `calidad/defectos-yerik.csv` | [x] Yerik · [ ] Cristopher |

## 1. Qué se optimizó y por qué

Antes de optimizar se perfiló el pipeline con `cProfile` y `tracemalloc` (5 corridas). Hallazgos: la etapa geo concentraba el tiempo y casi toda la memoria; la lectura del DENUE descomprimía el CSV completo (63 MB) en memoria, y cada lunes se repetía el mismo trabajo aunque el DENUE sólo cambia cada semestre. Y al probar con el DENUE publicado el 20 de noviembre de 2026, el pipeline del E2 **se caía**: el INEGI cambió los nombres de las columnas a MAYÚSCULAS.

| # | Optimización | Dónde | Qué ataca |
|---|---|---|---|
| 1 | Lectura del DENUE por bloques de 50 mil filas directo del zip, filtrando cada bloque al llegar; columnas sin distinguir mayúsculas | `denue.leer_csv` | memoria y el error real del INEGI |
| 2 | Procesamiento incremental: cada etapa tiene una huella (hash de sus archivos de Bronce + su código); si no cambió y las salidas existen, se reutilizan | `incremental.py`, `plata.ejecutar`, `geo._denue` | tiempo de las corridas sin datos nuevos |
| 3 | Mapas: se dibujan con polígonos simplificados (500 m) y sólo si cambió la tabla que los alimenta | `geo.para_dibujar`, `geo.mapa_vigente` | tiempo de la etapa geo |
| 4 | Linaje mensual con sumas vectorizadas en lugar de `groupby().apply(lambda)` | `linaje.tabla_mensual` | tiempo de Oro |
| 5 | Respaldo de capturas: se usa la más reciente que cumpla el contrato de su fuente; si llega dañada, la anterior, con aviso | `capturas.elegir` | caídas del pipeline |
| 6 | Contrato de Oro: rangos y saltos máximos por mes; el mes que no cumple no se publica y va a cuarentena | `oro.contrato` | errores silenciosos |
| 7 | Integridad: un archivo de Bronce alterado detiene el flujo con un mensaje claro (código 2), sin respaldo | `linaje.ErrorIntegridad`, `pipeline.principal` | detenciones sin explicación |

## 2. Antes vs. después: tiempo y memoria

**Método.** `python bench/benchmark.py --datos <copia con el DENUE>`. Las dos versiones corren sobre la misma copia de Bronce (Banxico, OSM, geoBoundaries y el DENUE del 20-nov-2026), cada una en su carpeta temporal y en procesos separados. Se descarta una corrida de calentamiento y se reporta la **mediana de 5 repeticiones**. "Desde cero" borra Plata y Oro antes de cada corrida; "insumos sin cambios" es la segunda corrida con los mismos datos, lo que pasa cada lunes con el DENUE y geoBoundaries. A la línea base se le aplicó un parche de una línea para que lea las columnas en mayúsculas; sin él no termina.
Equipo: Windows 11, Intel Core de 12.ª generación, Python 3.12.12.

![Tiempo y memoria por etapa](benchmark.png)

| Medida | Antes (e2) | Después, desde cero | Cambio | Después, insumos sin cambios | Cambio |
|---|---|---|---|---|---|
| Tiempo total (s) | 13.60 | 13.25 | −2.6 % | 7.13 | **−47.6 %** |
| Etapa Plata (s) | 0.94 | 1.07 | +14.2 % | 0.07 | **−92.3 %** |
| Etapa Oro (s) | 0.32 | 0.33 | +2.2 % | 0.23 | −27.6 % |
| Etapa geo (s) | 5.24 | 4.98 | −4.9 % | 0.47 | **−91.0 %** |
| Memoria del proceso, pico RSS (MiB) | 404 | 316 | **−21.8 %** | 243 | **−39.9 %** |
| Memoria de la etapa geo, pico `tracemalloc` (MiB) | 175.4 | 37.0 | **−78.9 %** | 12.9 | **−92.7 %** |
| Memoria de la etapa Plata (MiB) | 7.7 | 7.9 | +3.5 % | 2.9 | −62.0 % |

**Lectura honesta.**
- Desde cero, el tiempo casi no cambia: las diferencias de Plata, Oro y geo (±15 %) están dentro de la variación entre repeticiones. Unos 6.3 s de los 13 son de importar pandas, scipy, scikit-learn y GeoPandas, que no se pueden evitar.
- La ganancia de tiempo está en las corridas sin datos nuevos, que son la mayoría para el DENUE (cambia cada semestre y el workflow corre cada semana): la etapa geo pasa de 5.2 s a 0.5 s.
- La ganancia de memoria sí aparece siempre: leer el DENUE por bloques bajó el pico de la etapa geo de 175 a 37 MiB.

## 3. Antes vs. después: reducción de errores

**Método.** `python bench/inyeccion_fallas.py`. Cada escenario agrega a Bronce **una** captura defectuosa, más nueva que las demás y registrada en el manifiesto, como si la fuente la hubiera entregado así. Se corre el pipeline completo de cada versión y se compara contra una corrida limpia.

| Falla inyectada | Antes (e2) | Después |
|---|---|---|
| denue columnas en mayusculas (cambio real del INEGI, 20-nov-2026) | se cae | contenida |
| denue sin columna latitud | se cae | contenida |
| denue zip incompleto (descarga cortada) | se cae | contenida |
| banxico json cortado | se cae | contenida |
| banxico serie sin datos | se cae | contenida |
| banxico respuesta de error (token vencido) | error silencioso | contenida |
| overpass sin elementos (timeout del servidor) | error silencioso | contenida |
| geoboundaries con 31 entidades | error silencioso | contenida |
| inpc mal capturado dentro de rango (jun-2024 x1.5) | error silencioso | contenida |
| banxico valores no disponibles (N/E) | contenida | contenida |
| banxico registros duplicados | contenida | contenida |
| bronce alterado despues de capturar | se detiene con motivo | se detiene con motivo |

| Resultado | Antes (e2) | Después |
|---|---|---|
| se cae | 5 | 0 |
| error silencioso | 4 | 0 |
| se detiene con motivo | 1 | 1 |
| contenida | 2 | 11 |

En los ocho casos que antes terminaban en caída o error silencioso, la versión E3 descarta la captura dañada y usa la anterior (con un `AVISO` que dice cuál y por qué) o, en el INPC mal capturado, saca de Oro los meses afectados y los manda a `datos/cuarentena/oro_cuarentena.csv`. Con el DENUE en mayúsculas, la versión E3 simplemente lo lee bien. La columna `ultima_linea` de `docs/E3/inyeccion_fallas.csv` muestra el mensaje con el que terminó cada corrida.

**Corridas que terminan mal (caída o error silencioso): 9 de 12 antes y 0 de 12 después.** Una caída significa que esa semana no se generan datos; un error silencioso, que llega a Oro un dato equivocado sin aviso. Que el archivo alterado detenga el flujo es lo esperado en las dos versiones; la diferencia es que ahora el mensaje lo dice en una línea en lugar de un traceback.

## 4. Dataset publicado

| Archivo | Filas | Licencia | Contenido |
|---|---|---|---|
| `observatorio_fiscal_mensual` | 190 | CC BY 4.0 | FIX, TIIE, UDIS, INPC, inflación y tasa real por mes (ene-2011 a oct-2026), con linaje |
| `despachos_contables_municipios` | 992 | CC BY 4.0 | establecimientos de contabilidad del DENUE por municipio |
| `infraestructura_fiscal_entidades` | 32 | ODbL 1.0 | DENUE, bancos, SAT y recaudadoras de OSM por entidad; cobertura de OSM |

- Formatos: CSV UTF-8 y Parquet. El Parquet del observatorio pesa 26 KB contra 74 KB del CSV (−65 %).
- `datapackage.json` describe cada columna (tipo y significado), la clave primaria, la licencia y las fuentes; una prueba verifica que coincide con los archivos y que no hay campos personales.
- Se regenera en cada corrida del workflow y se valida antes de escribirse (clave única y sin nulos, nada fuera del esquema documentado).
- La licencia de cada archivo depende de sus fuentes: OSM obliga a ODbL en lo que deriva de él. Detalle y forma de citar en `publicacion/LICENCIA.md`; ficha técnica completa en `docs/E3/datasheet.md`.

## Cómo reproducir

```
pip install -r requirements.txt
python src/extractor_geo.py                 # DENUE, OSM y geoBoundaries
python src/pipeline.py                      # Bronce -> Plata -> Oro -> publicacion/
python -m pytest -q tests
python bench/benchmark.py --datos .         # comparativa de tiempo y memoria contra el tag e2
python bench/inyeccion_fallas.py --datos .  # comparativa de errores contra el tag e2
FORZAR=1 python src/pipeline.py             # recalcula todo aunque los insumos no hayan cambiado
```
