# Relatoría final del proyecto (E0 a E4)

**Observatorio Fiscal de Despachos Contables** · Cristopher Amaro Granero y Yerik Monroy García · Trusted Data Lab, noviembre y diciembre de 2026

Integra las relatorías de etapa ([E1](relatoria-E1.md), [E2](relatoria-E2.md), [E3](relatoria-E3.md)) y las cierra con E4 y los trabajos de Análisis Estadístico y Calidad.

## 1. ¿Qué nos propusimos?

Dar a contadores y despachos datos que se puedan demostrar. Las metas medibles eran tres:

- **Pronóstico:** el tipo de cambio FIX a 6 meses, con su rango de incertidumbre.
- **Mercado:** un mapa del mercado de despachos contables por municipio.
- **Confianza:** un sistema que lo certifique, con disponibilidad ≥ 95 %, completitud ≥ 95 %, cobertura de pruebas ≥ 60 %, cero secretos y reproducibilidad.

## 2. ¿Qué hicimos?

Las fechas salen de los commits y las etiquetas del repositorio. Los minutos salen de `calidad/tiempo-yerik.csv`, que solo cubre E2 y E3. De E0, E1 y E4 no hay registro de tiempo, y de Cristopher no hay registro en ninguna etapa.

| Fecha | Etapa | Qué se hizo | Tiempo registrado |
|---|---|---|---|
| 8 y 9 nov | E0 | Propuesta, extractor de Banxico, workflow de captura y manifiesto SHA-256 (etiqueta `e0`) | sin registro |
| 13 nov | E0 | Cambio de sector a contabilidad y cumplimiento fiscal; se amplían el extractor y el verificador | sin registro |
| 18 nov | E1 | Puerta de calidad con Pandera, limpieza, imputación, capas plata y oro; 9 pruebas | sin registro |
| 23 nov | E2 | Fuente geoespacial (OSM, geoBoundaries), DENUE del INEGI, linaje bronce → oro, ética de datos (etiqueta `e2`) | 335 min (Yerik) |
| 26 nov a 2 dic | — | Sistema Contable (auditor de CFDI 4.0), herramienta de la usuaria que motivó el sector | sin registro |
| 30 nov | E3 | Perfilado, procesamiento incremental, respaldo de capturas, contrato de oro, benchmark, inyección de fallas, dataset publicado (etiquetas `e3` y `dataset-v1.0.0`) | 55 min (Yerik, con asistente de IA) |
| 4 dic | E4 | Reporte técnico final, documentación técnica con capturas (etiqueta `e4`) | sin registro |
| 9 dic | E4 | Laboratorio estadístico (E1 a E3), tablero en Streamlit, sistema de calidad (CI, métricas, evaluación ISO), reporte de inteligencia y optimización aplicada a la lectura del DENUE | sin registro |

## 3. ¿Qué decidimos y por qué?

1. **Guardar bronce crudo con hash desde la primera semana.** La alternativa era guardar solo los datos ya limpios. Fue la decisión que más pagó: el linaje (E2), el procesamiento incremental y el respaldo (E3), la reproducibilidad del Sello y el respaldo probado se construyeron sobre esos hashes.
2. **Cambiar las preguntas de E2 y E3 cuando los datos no servían, y decirlo.** La propuesta planteaba un experimento sobre el Total Deducible y perfiles con CFDI de clientes:
   - El Total Deducible es determinista: sin variación entre réplicas, el ANOVA no tiene error que estimar.
   - Los CFDI no se pueden publicar, y datos inventados darían un hallazgo falso.

   Se cambiaron por el tiempo de lectura del DENUE y por el DENUE público por municipio. Los cambios están justificados en el reporte estadístico.
3. **Aplicar el óptimo del experimento sin romper la inmutabilidad de bronce.** El experimento factorial dijo que la lectura más rápida era pyarrow + lista blanca + CSV descomprimido. Descomprimir bronce cambiaría el archivo que el manifiesto protege. Por eso en E4 se aplicaron los dos factores que no lo tocan (pyarrow y lista blanca) y se descartó el tercero.

## 4. ¿Qué salió mal y cómo lo corregimos?

| Defecto | Registro | Costo | Corrección |
|---|---|---|---|
| El INEGI cambió las columnas del DENUE a MAYÚSCULAS el 20 de noviembre y el pipeline se caía | E3-01 | El más caro de E3 | Columnas sin distinguir mayúsculas y prueba de contrato; la inyección de fallas lo cubre |
| Git convertía los fines de línea de los JSON de bronce y su hash dejaba de coincidir | E2-07 | Habría invalidado el linaje | `.gitattributes` que protege bronce |
| OSM solo tenía 83 despachos: fuente insuficiente para el mapa | E2-08 | Cambio de fuente a mitad de etapa | DENUE del INEGI como segunda fuente |
| El choropleth del tablero pintaba todo el globo por la orientación de los polígonos | sin número (E4) | Mapa inservible | Reorientar polígonos con shapely |
| La captura era semanal y el proyecto pedía al menos una diaria | AI-01 (auditoría interna) | Incumplía un requisito desde E0 | Cron diario desde el 9 de diciembre |
| Los registros PSP de un integrante están vacíos | AI-06 | No hay retrospectiva de equipo | Pendiente (ver [retrospectiva PSP](calidad/retrospectiva-psp.md)) |

## 5. ¿Qué aprendimos de cada materia?

**Ingeniería de Datos.**

- **Perfilar antes de optimizar.** Suponíamos que plata era lo lento, y el perfil mostró que el costo estaba en la etapa geo y en importar bibliotecas.
- **Una mejora se reporta con su contexto.** La misma optimización dio −91 % o −5 % según el escenario.
- **El experimento puede tener razón y aun así no ser aplicable completo.** El óptimo pedía descomprimir bronce. Aplicado sin tocarlo, la lectura real del DENUE bajó de 1.06 a 0.67 s (−36 %, IC 95 % de 21 % a 48 %, mismas 16,988 filas). A cambio, la memoria subió de 48 a 136 MB, porque ya no se lee por bloques. En un runner de 7 GB ese costo se acepta (`docs/E4/optimizacion_denue.json`).

**Análisis Estadístico para Ciencia de Datos.**

- **Un modelo más sofisticado no siempre es mejor.** Holt-Winters perdió contra ARIMA(0,1,1) porque modela una estacionalidad que el FIX no tiene (fuerza estacional de STL de 0.02).
- **Revisar supuestos cambia cómo se publica un resultado.** Los residuos no eran normales, así que se publicó también un intervalo empírico. En el MANOVA, la M de Box rechazó la igualdad de covarianzas, así que se usó Pillai y una prueba de permutaciones.
- **Un diseño fraccionado ahorra corridas, pero confunde interacciones.** El 2⁴⁻¹ estimó AC en −0.05 cuando en el diseño completo valía −0.16.

**Calidad en los Sistemas de Información.**

- **Lo que no se mide se supone.** Creíamos tener la captura "siempre funcionando". Al medir con la API de GitHub salió 99.99 % de disponibilidad, pero también una tasa de éxito histórica de 77.8 % y una frecuencia que no cumplía el requisito.
- **La cobertura de 42 % nos obligó a probar el pipeline completo.** Esas pruebas atraparon una diferencia real entre el FIX de oro y el promedio simple, por los días imputados.
- **Medir el proceso deja ver que estamos en nivel 2 de CMMI.** Sin estimaciones ni registros de los dos, no podemos demostrar que mejoramos de una entrega a otra.

### Reflexión de cada integrante

**Cristopher Amaro Granero.** *(Pendiente: la escribe Cristopher. Qué aprendió de cada materia, con un ejemplo de su parte del proyecto, y qué haría distinto.)*

**Yerik Monroy García.** *(Pendiente: la escribe Yerik. Qué aprendió de cada materia, con un ejemplo de su parte del proyecto, y qué haría distinto.)*

## 6. Evidencias

| Qué | Dónde |
|---|---|
| Etiquetas por entrega | `e0`, `e2`, `e3`, `dataset-v1.0.0` y `e4` en GitHub |
| Pipeline y pruebas | `src/` y `tests/` (41 pruebas, cobertura de 77 %) |
| Laboratorio estadístico | `laboratorio/E1_pronostico_fix.ipynb`, `E2_experimento_factorial.ipynb`, `E3_multivariado_despachos.ipynb` y `Proyecto_Integrador_Estadistica_Amaro_Monroy.pdf` |
| Optimización aplicada | `src/denue.py`, `bench/optimizacion_denue.py`, `docs/E4/optimizacion_denue.csv` y `docs/E4/optimizacion_denue.json` |
| Tablero | `tablero/app.py` (`streamlit run tablero/app.py`) |
| Sistema de calidad | `docs/calidad/`, `.github/workflows/ci.yml`, `calidad/metricas.json`, `calidad/evaluacion.json` y `Proyecto_Integrador_Calidad_Amaro_Monroy.pdf` |
| Dataset publicado | `publicacion/` (CSV, Parquet, `datapackage.json`, licencias y SHA256SUMS) |
| Reportes de E4 | `docs/reporte-final.pdf`, `docs/documentacion-tecnica.pdf` y `docs/E4/Reporte_Inteligencia_Amaro_Monroy.pdf` |
| Registros PSP y defectos | `calidad/tiempo-*.csv` y `calidad/defectos-*.csv` |
