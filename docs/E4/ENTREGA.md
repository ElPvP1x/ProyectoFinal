# Ficha de entrega técnica — E4

| Campo | Valor |
|---|---|
| Equipo / integrantes | Cristopher Amaro Granero, Yerik Monroy García |
| Repositorio | https://github.com/ElPvP1x/ProyectoFinal |
| Tag | `e4` |
| Demo Day | miércoles 2 de diciembre de 2026 |

## Resumen en tres líneas

Se entregan el reporte técnico final, la documentación integral con capturas del Sistema Contable y la relatoría final del proyecto.
El observatorio responde las tres preguntas del cliente con evidencia: de dónde salen los datos (Banxico, INEGI y OpenStreetMap con linaje), cómo se sabe que es cierto (pronóstico, experimento y multivariado con supuestos revisados) y por qué se puede confiar (CI, fiabilidad medida y auditoría).
Faltan en el repositorio el reporte de inteligencia de 2 páginas para el cliente, el video de 2 minutos, el enlace al tablero público y la carta de un cliente real.

## Ingeniería de Datos

| Criterio de la rúbrica | Evidencia (enlace) | Nota del equipo |
|---|---|---|
| Optimización medida (50) | `docs/E3/ENTREGA.md`, `docs/E3/benchmark.png`, `bench/` | Medida antes y después en tiempo, memoria y errores |
| Dataset publicado (40) | `publicacion/`, `docs/E3/datasheet.md` | Licencia abierta y ficha técnica; etiqueta `dataset-v1.0.0` |

## Análisis Estadístico

| Criterio de la rúbrica | Evidencia (enlace) | Nota del equipo |
|---|---|---|
| Hallazgos con su evidencia | `laboratorio/reporte-estadistico.md`, `laboratorio/*.ipynb` | Pronóstico, experimento y multivariado con la puerta de supuestos |

## Calidad en los Sistemas de Información

| Criterio de la rúbrica | Evidencia (enlace) | Nota del equipo |
|---|---|---|
| Reporte técnico y relatoría final (20) | `docs/reporte-final.pdf`, `docs/documentacion-tecnica.pdf` | Operación, arquitectura, mantenimiento y relatoría (sección 10) |
| Modelo de negocio (10) | `docs/reporte-final.pdf` (sección 9) | Cliente, precio y costo de operación |
| Sello TDL (bono) | `docs/calidad/informe-calidad.md`, `calidad/metricas.json` | Disponibilidad 100 % en 14 días, completitud 100 %, 0 secretos (gitleaks), CI en verde; 0 hallazgos críticos abiertos |
| Pitch, demo y preguntas cruzadas (50) | — | Se presentan el 2 de diciembre; no hay evidencia en el repositorio |
| Reporte de inteligencia (20) | — | **Pendiente:** no está en el repositorio |
| Video de 2 minutos | — | **Pendiente:** no está en el repositorio |
| Tablero público | — | **Pendiente:** `tablero/app.py` existe, pero no hay URL pública (AI-05 de `docs/calidad/auditoria.md`) |

## Relatoría final

Sección 10 de [`docs/reporte-final.pdf`](../reporte-final.pdf) (fuente: `docs/reporte-final.md`). Las relatorías de etapa están en `docs/relatoria-E1.md`, `docs/relatoria-E2.md` y `docs/relatoria-E3.md`.

## Issues de la entrega anterior

No hay issues abiertos ni cerrados en el repositorio (consultado en GitHub el 9 de diciembre de 2026): los docentes no dejaron observaciones como issues, así que no hay commits que los cierren.

## Entregables

| Entregable | Ubicación | Estado |
|---|---|---|
| Reporte técnico ejecutivo | [`docs/reporte-final.pdf`](../reporte-final.pdf) (fuente: `docs/reporte-final.md`) | [x] resumen, arquitectura, operación, resultados por etapa, modelo de negocio y relatoría final |
| Documentación integral del observatorio | [`docs/documentacion-tecnica.pdf`](../documentacion-tecnica.pdf) (fuente: `docs/E4/documentacion.html`, `docs/E4/portada.html`) | [x] arquitectura, fuentes y ética, capas de datos, Actions, instalación, operación, manual del Sistema Contable con capturas, calidad, seguridad, mantenimiento y diccionario de datos |
| Capturas del sistema | `docs/E4/img/` | [x] Sistema Contable con datos sintéticos y GitHub Actions |
| Relatoría final de aprendizaje | `docs/reporte-final.pdf`, sección 10 | [x] |
| Modelo de negocio y sostenibilidad | `docs/reporte-final.pdf`, sección 9 | [x] |

## Cómo regenerar los documentos

```
# Reporte (pandoc + portada TecNM)
uv run --script herramientas/generar_doc.py docs/reporte-final.md reporte-final --alumno "Cristopher Amaro Granero|Yerik Monroy García"

# Documentación (HTML impreso con Edge)
pip install playwright pypdf
python docs/E4/generar_pdf.py
```

Las capturas del Sistema Contable se tomaron con un lote sintético de CFDI de agosto de 2026 y una bóveda de demostración con e.firma generadas para la prueba; ningún RFC corresponde a un contribuyente real.

## Detalle de calidad

Evidencia en [`docs/calidad/`](../calidad/): informe y solicitud del Sello TDL (`informe-calidad.md`), requerimientos verificables, plan SQA (IEEE 730), fiabilidad y seguridad medidas, evaluación ISO/IEC 25010 y 25012, MoProSoft/CMMI, retrospectiva PSP y auditoría. Las métricas se regeneran con `calidad/medir.py`, `calidad/evaluar.py` y `calidad/respaldo.py`; el CI (`.github/workflows/ci.yml`) aplica linter, cobertura ≥ 60 %, pip-audit y gitleaks en cada push.

## Reporte de inteligencia para el cliente

[`reporte-inteligencia.md`](reporte-inteligencia.md) y [`Reporte_Inteligencia_Amaro_Monroy.pdf`](Reporte_Inteligencia_Amaro_Monroy.pdf): dos páginas con los tres hallazgos principales (pronóstico del dólar con su rango, perfil municipal de los despachos y confiabilidad de las cifras), la incertidumbre de cada uno y las recomendaciones.

## Optimización aplicada (resultado del experimento E2 de Análisis Estadístico)

`src/denue.py` lee ahora el DENUE con el motor pyarrow y lista blanca de columnas, los dos factores del óptimo que no exigen modificar Bronce. Medición con `bench/optimizacion_denue.py` (10 corridas por versión, procesos separados, orden aleatorio): de 1.06 s a 0.67 s (−36 %, IC 95 % de 21 % a 48 %, Welch p < 0.001), mismas 16,988 filas con huella idéntica; la memoria sube de 48 a 136 MB porque ya no se lee por bloques. La inyección de fallas da el mismo resultado que en E3 (11 contenidas, 1 detenida con motivo). Datos: [`optimizacion_denue.csv`](optimizacion_denue.csv) y [`optimizacion_denue.json`](optimizacion_denue.json).

## Relatoría final

[`docs/relatoria-final.md`](../relatoria-final.md) y su PDF: historia de E0 a E4 con las seis preguntas; la reflexión de cada integrante queda para que la escriba cada uno.
