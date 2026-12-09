# Fiabilidad, disponibilidad y seguridad del observatorio

Equipo: Cristopher Amaro Granero y Yerik Monroy García · Calidad, unidad 3 (temas 3.1 a 3.3)

## 1. Fiabilidad y disponibilidad medidas, no supuestas

**Fuente de datos.** `calidad/medir.py` descarga de la API de GitHub cada *intento* del workflow `captura-bronce` (un mismo run puede reintentarse) y los guarda en [`calidad/bitacora_capturas.csv`](../../calidad/bitacora_capturas.csv).

**Definiciones:**

- **Falla:** un intento con resultado `failure`.
- **Reparación:** el tiempo desde el inicio del intento fallido hasta el final del siguiente intento exitoso.
- **MTBF:** el tiempo observado sin falla dividido entre el número de fallas.
- **Disponibilidad:** A = MTBF / (MTBF + MTTR).

### Bitácora (9 de noviembre a 9 de diciembre de 2026)

| Inicio (UTC) | Evento | Intento | Resultado | Duración |
|---|---|---|---|---|
| 2026-11-09 23:00 | manual | 1 | ❌ falla | 0.3 min |
| 2026-11-09 23:04 | manual | 2 | ✅ | 0.4 min |
| 2026-11-13 17:56 | manual | 3 | ❌ falla | 0.3 min |
| 2026-11-13 17:57 | manual | 1 | ✅ | 0.4 min |
| 2026-11-16 23:10 | programado | 1 | ✅ | 0.9 min |
| 2026-11-24 01:26 | programado | 1 | ✅ | 0.9 min |
| 2026-11-30 16:05 | manual | 1 | ✅ | 4.4 min |
| 2026-12-01 04:23 | programado | 1 | ✅ | 3.1 min |
| 2026-12-08 03:18 | programado | 1 | ✅ | 5.2 min |

### Resultados

| Métrica | Todo el periodo | Últimos 14 días | Objetivo |
|---|---|---|---|
| Intentos | 9 | 3 | — |
| Tasa de éxito por ejecución | 77.8 % | 100 % | ≥ 90 % |
| Fallas | 2 | 0 | — |
| MTBF | 357.7 h | sin fallas | — |
| MTTR | 0.044 h (2.6 min) | — | ≤ 24 h |
| **Disponibilidad A** | **99.99 %** | **100 %** | **≥ 95 %** (umbral del Sello TDL) |

**Comparación con los objetivos de calidad del E0:**

| Objetivo del E0 | Meta | Medido | Resultado |
|---|---|---|---|
| 1. Últimas 4 corridas programadas exitosas | 100 % | 100 % | ✅ |
| 2. Archivos de bronce con SHA-256 en el manifiesto | 100 % | 100 % (31 de 31, hash verificado) | ✅ |
| 3. Densidad de defectos | ≤ 1 por 100 líneas | 1.33 (18 defectos / 1,353 líneas de `src/`) | ❌ |

**Lectura honesta:**

- **Las dos fallas ocurrieron en corridas manuales de la primera semana** y se repararon en minutos. Ninguna corrida programada ha fallado.
- **La tasa de éxito histórica (77.8 %) está debajo de su meta de 90 %** por esas dos fallas tempranas.
- **La debilidad real es la frecuencia.** Hasta hoy la captura era semanal, así que una falla un lunes se habría detectado hasta el lunes siguiente. El MTTR medido es bajo porque las fallas ocurrieron con alguien mirando. Por eso, desde el 9 de diciembre la captura es diaria, como pide el proyecto.
- **La métrica no cubre la frescura de los datos:** con captura semanal, el dato podía tener hasta 7 días de antigüedad aunque la disponibilidad del proceso fuera 100 %.
- **El objetivo 3 no se cumple.** La meta de 1 por 100 líneas fue optimista para un pipeline que integra fuentes externas: 9 de los 18 defectos se originaron en diseño, por supuestos sobre las fuentes que resultaron falsos.

## 2. Seguridad del sistema de información

Se aplica la tríada confidencialidad, integridad y disponibilidad.

| Control | Qué se hizo | Resultado | Evidencia |
|---|---|---|---|
| **Secretos en el historial** | gitleaks revisa todo el historial (`fetch-depth: 0`) en cada push | 0 secretos en todo el historial | `.github/workflows/ci.yml`, corrida 48404038667 del CI, 9-dic-2026 |
| **Vulnerabilidades de dependencias** | `pip-audit` sobre `requirements.txt` y `sistema_contable/requirements.txt` | 0 vulnerabilidades en 97 dependencias | Corrida local del 9-dic-2026; repetida en cada push |
| **Tokens con el mínimo permiso** | `BANXICO_TOKEN` e `INEGI_TOKEN` solo como secretos de Actions. El token del INEGI va en la URL por diseño de su API, y el extractor nunca imprime la URL ni el mensaje completo del error | Prueba automática de que el token no aparece en la salida | `tests/test_extractor.py::test_inegi_no_imprime_el_token` |
| **Permisos de los workflows** | `ci.yml`: `contents: read`. `captura.yml`: `contents: write` (guardar capturas) y `actions: read` (bitácora) | Mínimo necesario para cada flujo | Workflows |
| **Confidencialidad de datos** | Lista blanca de columnas del DENUE: nombres, razones sociales, teléfonos, correos y domicilios no pasan de bronce | 0 columnas personales en plata, oro y publicación | `tests/test_integracion.py::test_geo_sin_datos_personales`; `calidad/evaluacion.json` |
| **Integridad de bronce** | Manifiesto SHA-256. Un archivo alterado detiene el pipeline con código 2 | 31 de 31 archivos íntegros | `tests/test_e2.py::test_archivo_alterado_se_detecta` |
| **Respaldo de bronce** | `calidad/respaldo.py` empaqueta, restaura en otra carpeta y compara los hashes. El CI lo corre cada lunes y guarda 90 días | **Probado:** 31 de 31 archivos restaurados con hash correcto; 13.8 MB; 2.1 s respaldo y 3.3 s restauración | [`calidad/respaldo_prueba.json`](../../calidad/respaldo_prueba.json) |

**Riesgo residual:**

- **Bronce contiene el zip completo del DENUE, con datos personales.** Es información publicada por el INEGI bajo sus términos de libre uso y nunca se procesa más allá de bronce. Aun así, se recomienda que una versión futura guarde en bronce solo las clases de contabilidad.
- **El Sistema Contable maneja e.firmas en una bóveda cifrada** (AES-256-GCM con clave derivada por scrypt). Ni la bóveda ni los CFDI de clientes entran al repositorio.
