# Requerimientos verificables del observatorio

Equipo: Cristopher Amaro Granero y Yerik Monroy García · Calidad en los Sistemas de Información, unidad 3

Cada requerimiento se revisó contra las cuatro características de un buen requerimiento:

- **Necesario:** si se quita, falla un objetivo del observatorio.
- **No ambiguo:** tiene una sola lectura y un número cuando aplica.
- **Verificable:** existe una prueba o medición que dice sí o no.
- **Rastreable:** tiene identificador, origen y evidencia.

La columna *Estado* es el resultado de la última verificación, del 9 de diciembre de 2026.

## Funcionales

| ID | Requerimiento | Origen | Cómo se verifica | Estado |
|---|---|---|---|---|
| RF-01 | La captura descarga del SIE de Banxico las series FIX (SF43718), INPC (SP1), TIIE 28 días (SF43783) y UDIS (SP68257) desde 2010-01-01 y guarda la respuesta cruda sin modificar en `datos/bronce/<fuente>/<serie>/<AAAAMMDDTHHMMSSZ>.json` | Propuesta E0 | `tests/test_extractor.py::test_guarda_crudo_con_hash_en_manifiesto`; inspección de `datos/bronce/` | ✅ Cumple |
| RF-02 | Cada archivo de bronce queda registrado en `datos/bronce/manifiesto.csv` con su SHA-256 | Objetivo de calidad 2 (E0) | `calidad/medir.py` → `obj2_pct` = 100 % (31 de 31 archivos) | ✅ Cumple |
| RF-03 | La captura corre sola al menos una vez al día con GitHub Actions | Proyecto integrador, componente 1 | `.github/workflows/captura.yml` (cron `0 14 * * *`); `calidad/bitacora_capturas.csv` | ⚠️ Programada a diario desde el 9-dic-2026; antes era semanal |
| RF-04 | Todo registro que no cumpla esquema, tipo, rango, unicidad o regla de negocio va a `datos/cuarentena/` con su motivo; ningún registro se borra en silencio | Puerta de calidad 1 | `tests/test_pipeline.py::test_nada_se_pierde_en_silencio` y `::test_cada_registro_en_cuarentena_tiene_motivo` | ✅ Cumple |
| RF-05 | El pipeline se detiene con código 2 si un archivo de bronce no coincide con su hash | Integridad (E3) | `tests/test_e2.py::test_archivo_alterado_se_detecta`; `bench/inyeccion_fallas.py` | ✅ Cumple |
| RF-06 | La capa oro publica al menos 36 meses completos | Proyecto integrador (serie de 36 periodos) | `tests/test_integracion.py::test_oro_tiene_serie_suficiente` (190 meses) | ✅ Cumple |
| RF-07 | Cada fila de la capa oro identifica el archivo de bronce del que salió | Linaje (E2) | `calidad/evaluar.py` → trazabilidad 100 % en los tres recursos; `tests/test_integracion.py::test_linaje_de_un_mes` | ✅ Cumple |
| RF-08 | El tablero muestra el pronóstico del FIX con su intervalo de 95 %, el resultado del experimento, el mapa de componentes, el mapa por entidad y el estado de la puerta de calidad | Componente 5 | Revisión del tablero `streamlit run tablero/app.py` (6 pestañas, sin excepciones) | ✅ Cumple (local; falta URL pública) |
| RF-09 | El dataset se publica en `publicacion/` en CSV y Parquet con `datapackage.json`, licencia y SHA256SUMS | E3 Ingeniería de Datos | `tests/test_e3.py::test_dataset_publicado_coincide_con_su_descripcion` | ✅ Cumple |

## No funcionales

| ID | Requerimiento | Característica ISO/IEC 25010 | Cómo se verifica | Estado |
|---|---|---|---|---|
| RNF-01 | Disponibilidad de la captura ≥ 95 % en los últimos 14 días, con A = MTBF / (MTBF + MTTR) | Fiabilidad | `calidad/medir.py` → 100 % (3 de 3 intentos exitosos) | ✅ Cumple |
| RNF-02 | Cuarentena ≤ 5 % de los registros de bronce por corrida | Fiabilidad / exactitud de datos | `src/pipeline.py` (`MAX_PCT_CUARENTENA`); `datos/plata/reporte.json` → 0 % | ✅ Cumple |
| RNF-03 | Cero secretos en el historial del repositorio | Seguridad | gitleaks en `.github/workflows/ci.yml` sobre todo el historial | ⏳ Se verifica en la primera corrida del CI |
| RNF-04 | Cero vulnerabilidades conocidas en las dependencias | Seguridad | `pip-audit -r requirements.txt -r sistema_contable/requirements.txt` → 0 de 97 | ✅ Cumple |
| RNF-05 | Ninguna columna con datos personales (nombre, razón social, teléfono, correo, sitio web, domicilio) pasa de bronce | Seguridad / LFPDPPP | `tests/test_integracion.py::test_geo_sin_datos_personales`; `calidad/evaluar.py` → `columnas_personales` vacío | ✅ Cumple |
| RNF-06 | Cobertura de pruebas automáticas de `src/` ≥ 60 % | Mantenibilidad | `pytest --cov=src --cov-fail-under=60` → 77 % | ✅ Cumple |
| RNF-07 | El código pasa el linter con el estándar de `ruff.toml` sin errores | Mantenibilidad | `ruff check` en el CI → 0 errores | ✅ Cumple |
| RNF-08 | Un tercero que clone el repositorio obtiene la misma capa oro desde bronce | Portabilidad / reproducibilidad | `tests/test_integracion.py::test_oro_es_reproducible` | ✅ Cumple |
| RNF-09 | Leer el DENUE desde bronce tarda ≤ 0.5 s en la máquina de referencia | Eficiencia de desempeño | `laboratorio/experimento/ejecutar.py` → 0.487 s (actual), 0.127 s (configuración óptima) | ✅ Cumple |
| RNF-10 | Completitud de la capa oro ≥ 95 % | Calidad de datos (ISO/IEC 25012) | `tests/test_integracion.py::test_completitud_de_oro`; `calidad/evaluar.py` → 100 % | ✅ Cumple |

## Requerimientos que se reescribieron en la revisión

| Antes | Problema | Después |
|---|---|---|
| "El sistema debe ser rápido" | Ambiguo y no verificable | RNF-09, con umbral y método |
| "Los datos deben ser confiables" | No dice qué medir | RF-04, RNF-02 y RNF-10 |
| "La captura debe funcionar siempre" | Imposible de cumplir; no tiene ventana | RNF-01: 95 % en 14 días, con fórmula |
| "Proteger la privacidad" | No dice qué columnas | RNF-05, con la lista de columnas prohibidas |

**Resultado:** 17 de 19 requerimientos se cumplen y están verificados. RF-03 se corrigió hoy y su evidencia se acumulará en la bitácora diaria. RNF-03 depende de la primera corrida de gitleaks en el CI.
