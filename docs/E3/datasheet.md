# Ficha técnica del dataset (Datasheet for Datasets)

**Observatorio Contabilidad y Cumplimiento Fiscal: dataset curado** · versión 1.0.0 · Cristopher Amaro Granero y Yerik Monroy García

Sigue las preguntas de *Datasheets for Datasets* (Gebru et al., 2021). Archivos: carpeta [`publicacion/`](../../publicacion/) del repositorio; esquema legible por máquina en `publicacion/datapackage.json`.

## 1. Motivación

**¿Para qué se creó?** Para dar contexto al trabajo contable de un despacho en México. El Sistema Contable del equipo audita CFDI 4.0 y necesita el tipo de cambio para facturas en dólares, la TIIE y la inflación para actualizaciones y recargos, y saber dónde está la infraestructura fiscal (oficinas del SAT, bancos, otros despachos). Los datos existen, pero dispersos en Banxico, el INEGI y OpenStreetMap, con formatos y frecuencias distintos.

**¿Qué hueco cubre?** Junta en tablas mensuales y territoriales los indicadores que antes había que consultar uno por uno. Cada registro dice de qué captura cruda salió.

**¿Quién lo creó y con qué financiamiento?** Dos estudiantes de Ingeniería Informática del TecNM campus Colima, como proyecto de la materia Ingeniería de Datos. No tuvo financiamiento.

## 2. Composición

| Archivo | Una fila es | Filas | Licencia |
|---|---|---|---|
| `observatorio_fiscal_mensual` | un mes completo (ene-2011 a oct-2026) | 190 | CC BY 4.0 |
| `despachos_contables_municipios` | un municipio con al menos un establecimiento de contabilidad | 992 | CC BY 4.0 |
| `infraestructura_fiscal_entidades` | una entidad federativa | 32 | ODbL 1.0 |

Cada tabla viene en CSV (UTF-8) y en Parquet. Las columnas, tipos y descripciones están en `datapackage.json`.

- **¿Es una muestra o el total?** Las series de Banxico son completas para el periodo. El DENUE es el directorio oficial de establecimientos y abarca todo el país, pero no es un censo actualizado al día (ver limitaciones). OpenStreetMap es una muestra voluntaria muy incompleta: cubre el 0.52 % de los despachos que registra el DENUE.
- **¿Faltan datos?** En `observatorio_fiscal_mensual` sólo hay meses completos: 2010 no se incluye porque la inflación anual necesita el mismo mes del año anterior, y el mes en curso tampoco. Los días hábiles sin FIX publicado se completaron por interpolación; la columna `dias_fix_imputados` dice cuántos hubo en cada mes.
- **¿Hay información de personas?** No. El DENUE trae nombre, razón social, teléfono, correo y domicilio de cada establecimiento, y muchos despachos son personas físicas. El pipeline sólo lee una lista blanca de columnas (id, clase, tamaño, entidad, municipio, coordenadas y fecha de alta), y lo publicado está agregado por municipio o entidad: no hay ninguna fila por establecimiento. De OpenStreetMap se descartan nombres, teléfonos y direcciones.
- **¿Hay datos sensibles?** No. No hay RFC, montos ni facturas: los CFDI que procesa el Sistema Contable no forman parte del dataset.
- **¿Hay redundancia?** `fix_cierre`, `tiie_cierre` y las UDIS tienen correlación mayor a 0.99 con otras columnas. Se conservan `fix_cierre` y `udis_prom` porque se usan en la práctica contable (tipo de cambio de cierre y UDI); la selección de variables para modelos está en la capa Oro del repositorio.

## 3. Proceso de recolección

| Fuente | Cómo se obtiene | Frecuencia |
|---|---|---|
| Banco de México, SIE API | API REST con token; FIX (SF43718), TIIE 28 días (SF43783), UDIS (SP68257), INPC (SP1) | cada lunes (GitHub Actions) |
| INEGI, DENUE | descarga masiva del sector 54 (zip), clases SCIAN 541211 y 541219 | cada lunes se revisa; se descarga si la captura tiene más de 90 días |
| OpenStreetMap | una consulta a Overpass API (`office=accountant`, `office=tax_advisor`, `government=tax`, `amenity=bank`, nombre "SAT") | cada lunes |
| geoBoundaries | polígonos de las 32 entidades (gbOpen MEX ADM1) | una sola vez |

- Las respuestas se guardan crudas en la capa Bronce (`datos/bronce/`), con su fecha de captura y su hash SHA-256 en `datos/bronce/manifiesto.csv`. Nada se edita a mano.
- **Periodo:** series desde enero de 2010; DENUE de noviembre de 2026; OSM con captura semanal.
- **Consentimiento:** no aplica; son datos públicos de instituciones y de un proyecto abierto. Las condiciones de uso y el análisis de robots.txt de cada fuente están en [`docs/etica-datos.md`](../etica-datos.md).

## 4. Preprocesamiento, limpieza y etiquetado

1. **Elección de captura (E3).** Se usa la captura más reciente que cumpla el contrato de su fuente; si llegó dañada (JSON cortado, respuesta de error, zip incompleto, columnas renombradas), se usa la anterior y queda el aviso en el reporte.
2. **Puerta de calidad (Pandera).** Esquema, tipos, rango plausible por serie y unicidad de (serie, fecha). Lo que no pasa va a cuarentena con su motivo; no se borra.
3. **Faltantes.** Se reindexan las series a su calendario (días hábiles, diario o mensual), se prueba el mecanismo de ausencia (MCAR/MAR) y se imputa con el método de menor error en una validación (interpolación lineal para FIX y TIIE).
4. **Atípicos.** Tres detectores (IQR, Z robusto e Isolation Forest) sobre las variaciones diarias. Se marcan, no se eliminan.
5. **Integración mensual.** Promedios, cierres y derivadas (variación del FIX, inflación anual, tasa real).
6. **Contrato de Oro (E3).** Rangos plausibles de los valores mensuales y saltos máximos (FIX ±25 % y INPC ±5 % mensual). Un mes que no cumple no se publica.
7. **Geoespacial.** Unión punto en polígono con GeoPandas; los puntos de costa que caen fuera del polígono se asignan a la entidad más cercana (máximo 5 km). La entidad que declara el DENUE coincide en un 99.99 % con la que da la unión espacial.
8. **Categorías de OSM.** Reglas explícitas (`geo.categoria()`); el SAT se distingue de las recaudadoras locales por nombre.

Los datos crudos se conservan en Bronce y el código está en `src/`, así que cualquier tabla se puede regenerar con `python src/pipeline.py`.

## 5. Usos

**Recomendados**
- Contexto macroeconómico para cálculos contables: conversión de facturas en dólares, actualización por inflación y comparación de tasas.
- Docencia de ingeniería de datos: el dataset tiene linaje completo y se puede rastrear hasta la respuesta cruda.
- Análisis territorial agregado: cuántos establecimientos de contabilidad hay por entidad o municipio y cuánto difiere OSM del registro oficial.

**No recomendados**
- **Decisiones fiscales individuales.** Para pagar impuestos o actualizar contribuciones se deben usar las publicaciones oficiales del DOF, el SAT y Banxico del día; este dataset es un promedio mensual derivado.
- **Contactar o perfilar despachos o personas.** El dataset no los identifica, y no debe cruzarse con el DENUE para hacerlo.
- **Medir la actividad económica de un municipio sólo con OSM.** Su cobertura es menor al 1 % y varía mucho entre entidades.
- **Contar despachos activos.** El DENUE puede conservar establecimientos que ya cerraron, sobre todo los pequeños.

**Riesgos.** La densidad por km² favorece a las entidades pequeñas y urbanas; para comparar entre entidades conviene usar los conteos y el porcentaje nacional. Aún no hay densidad por habitante.

## 6. Distribución

- **Dónde:** carpeta `publicacion/` del repositorio público https://github.com/ElPvP1x/ProyectoFinal, y como archivos adjuntos de la versión del dataset en GitHub Releases.
- **Licencias:** CC BY 4.0 para las tablas de Banxico y del DENUE; ODbL 1.0 para la tabla por entidad, porque contiene datos derivados de OpenStreetMap. El detalle y la forma de citar están en `publicacion/LICENCIA.md`.
- **Verificación:** `publicacion/SHA256SUMS`.

## 7. Mantenimiento

- **Quién:** el equipo del proyecto (issues en el repositorio de GitHub).
- **Actualización:** automática cada lunes con GitHub Actions. La versión semántica sube cuando cambia el esquema (mayor), cuando se agregan columnas o tablas (menor) o cuando sólo se agregan datos nuevos (parche).
- **Errores:** las correcciones se hacen en el código y se regenera todo desde Bronce; los meses o registros problemáticos quedan en `datos/cuarentena/` con su motivo.
- **Retiro de una fuente:** si una institución pide dejar de consultar su servicio, se desactiva con `activa: false` en `config/fuentes.yml` y se documenta aquí.
