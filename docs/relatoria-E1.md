# Relatoría de etapa — E1

**Observatorio Contabilidad y Cumplimiento Fiscal** · Cristopher Amaro Granero y Yerik Monroy García

## 1. ¿Qué nos propusimos?

Automatizar el paso de Bronce a Plata y Oro con limpieza estadística y una puerta de calidad que mande a cuarentena, con motivo, los registros inválidos.

## 2. ¿Qué hicimos?

### Cronología

| Fecha | Quién | Qué | Tiempo |
|---|---|---|---|
| 8 nov | Cristopher | Estructura inicial del repositorio ([d5b3e22](https://github.com/ElPvP1x/ProyectoFinal/commit/d5b3e22)) | sin registro |
| 9 nov | Cristopher | Propuesta, guion de entrevista y workflow de captura ([8ff74d7](https://github.com/ElPvP1x/ProyectoFinal/commit/8ff74d7), [47fc3a4](https://github.com/ElPvP1x/ProyectoFinal/commit/47fc3a4)) | sin registro |
| 10 nov | Yerik | Amplía la propuesta: contexto, método, arquitectura y riesgos ([4d4bd0c](https://github.com/ElPvP1x/ProyectoFinal/commit/4d4bd0c)) | sin registro |
| 13 nov | Cristopher | Replantea el sector a contabilidad y cumplimiento fiscal; amplía extractor y verificador ([33cc454](https://github.com/ElPvP1x/ProyectoFinal/commit/33cc454)) | sin registro |
| 18 nov | Cristopher | Puerta de calidad, limpieza, capas Plata y Oro, cuaderno y documentos ([2700cba](https://github.com/ElPvP1x/ProyectoFinal/commit/2700cba)) | sin registro |
| 9 dic | Yerik | Pronóstico del FIX y tablero ([23b1892](https://github.com/ElPvP1x/ProyectoFinal/commit/23b1892)); pruebas, CI y métricas de fiabilidad ([f8ef030](https://github.com/ElPvP1x/ProyectoFinal/commit/f8ef030), [601937c](https://github.com/ElPvP1x/ProyectoFinal/commit/601937c)) | sin registro |

**Lo que no salió a tiempo.** La entrega de E1 vencía el 13 de noviembre; el commit de la etapa es del 18, y el pronóstico, las métricas de fiabilidad y el CI se completaron el 9 de diciembre. No existe la etiqueta `e1`. Tampoco hay registro de tiempo de esta etapa: los registros PSP de `calidad/` empiezan el 23 de noviembre.

### Piezas construidas

| Pieza | Archivo | Decisión principal |
|---|---|---|
| Puerta de calidad | `src/calidad.py` | Esquema estricto con Pandera; un registro inválido va a cuarentena con su motivo, un esquema roto detiene todo el lote |
| Limpieza | `src/limpieza.py`, `src/plata.py` | Diagnóstico de faltantes, imputación elegida por error de validación, atípicos marcados y no borrados |
| Integración y reducción | `src/oro.py` | Rejilla mensual común, selección por redundancia (|r| > 0.95), normalización y discretización |
| Orquestación | `src/pipeline.py` | Falla si la cuarentena pasa de 5 % o hay menos de 36 meses completos |
| Automatización | `.github/workflows/captura.yml` | Después de capturar, ejecuta pipeline y pruebas; guarda Plata, Oro y cuarentena en el repo |
| Evidencia | `docs/E1/limpieza.ipynb`, `tests/test_pipeline.py` | Cuaderno ejecutado y 9 pruebas |

### Resultados

Con la captura del 16 de noviembre de 2026: 14,852 registros de Bronce, todos válidos y 0 en cuarentena. Quedan 203 meses en Oro, 190 completos. Las 9 pruebas pasan. Los seis defectos del lote de prueba llegan a cuarentena con su motivo.

La cuarentena real quedó vacía, así que la prueba de que funciona es el lote sintético, no un caso real. Cuando Banxico o INEGI entreguen un dato defectuoso, aparecerá en `datos/cuarentena/cuarentena.csv`.

## 3. ¿Qué decidimos y por qué?

1. **Faltantes = MAR, no MCAR.** FIX y TIIE no publican en feriados bancarios. La ausencia depende del mes (χ², p ≈ 5×10⁻¹⁸) pero no del nivel previo (p ≈ 0.77 a 0.78) ni, de forma significativa, de la volatilidad previa (p ≈ 0.08 a 0.10). MNAR se descarta por origen, no por prueba.
2. **Interpolación lineal.** Con el 5 % de valores conocidos ocultos, tuvo el menor error: MAE 0.065 contra 0.088 del último valor en FIX, y 0.009 contra 0.015 en TIIE. La media global fue mucho peor (MAE > 2).
3. **Los atípicos se marcan, no se borran.** Los más fuertes del FIX coinciden con eventos (9-nov-2016, marzo de 2020, 7-jun-2024). Borrarlos sería quitar información real. Se ofrece `variacion_winsor` para modelado.
4. **UDIS fuera de la tabla final.** Su valor se calcula a partir del INPC (|r| ≈ 1), así que repetirla no agrega información.
5. **Meses parciales marcados, no eliminados.** Los primeros 12 meses no tienen inflación anual y el mes en curso no tiene INPC.
6. **Series escalonadas.** En la TIIE, el IQR y el MAD de las variaciones pueden ser cero; los detectores se calibran con las variaciones distintas de cero para no marcar cada cambio.

## 4. ¿Qué salió mal y cómo lo corregimos?

Los cinco defectos de abajo se encontraron y corrigieron al construir el pipeline, **pero no tienen número en `calidad/defectos-*.csv`**: los registros individuales se empezaron a llenar en E2. Es una carencia de la etapa y no se rellenó el registro después.

| # | Defecto | Cómo se detectó | Corrección |
|---|---|---|---|
| E1-01 | La puerta repetía el mismo rechazo una vez por columna | Prueba con lote de defectos | Un motivo por registro y por regla |
| E1-02 | El motivo salía vacío en algunos rechazos | Prueba con lote de defectos | Construcción explícita del texto del motivo |
| E1-03 | Un valor ausente (`N/E`) producía además un falso rechazo por rango | Prueba con lote de defectos | La regla de rango ignora los ausentes |
| E1-04 | La TIIE marcaba cientos de atípicos falsos | Revisión de los conteos | Calibración sobre variaciones distintas de cero |
| E1-05 | La tabla Oro traía la columna `mes` duplicada | Revisión del CSV | Se quita la copia de la jerarquía |

## 5. ¿Qué aprendimos?

### Ingeniería de Datos

Los faltantes del FIX y de la TIIE son MAR, no MCAR: los bancos no publican en feriados, y la ausencia depende del mes (χ², p ≈ 5×10⁻¹⁸). Elegimos la interpolación lineal midiendo el error sobre valores conocidos que se ocultaron: MAE 0.065 contra 0.088 del último valor en el FIX. Aprendimos que el tratamiento se decide con el error medido y que la puerta de calidad manda los registros a cuarentena con su motivo en vez de borrarlos.

### Análisis Estadístico

La serie del FIX no tiene estacionalidad (fuerza estacional de STL de 0.02 contra 0.92 de tendencia), por eso Holt-Winters, el modelo más sofisticado, perdió contra ARIMA(0,1,1): MAPE a seis meses de 6.68 % contra 6.10 %. Aprendimos a fijar el criterio de selección antes de ver los resultados y a publicar el intervalo de predicción explicado para el cliente (el dólar de abril de 2027 entre 15.92 y 22.09 pesos).

### Calidad en los Sistemas de Información

La puerta de calidad es, a la vez, código de Ingeniería de Datos, un control del plan SQA y la razón por la que el pronóstico se puede creer. Con la bitácora de capturas, la disponibilidad de los últimos 14 días es 100 %, pero la tasa de éxito acumulada es 77.78 % (7 de 9 intentos). Aprendimos a reportar las dos cifras: el promedio de disponibilidad por sí solo esconde las fallas.

## 6. Evidencias

- Commits: [2700cba](https://github.com/ElPvP1x/ProyectoFinal/commit/2700cba) (pipeline E1), [23b1892](https://github.com/ElPvP1x/ProyectoFinal/commit/23b1892) (laboratorio y tablero), [f8ef030](https://github.com/ElPvP1x/ProyectoFinal/commit/f8ef030) y [601937c](https://github.com/ElPvP1x/ProyectoFinal/commit/601937c) (calidad).
- Limpieza y puerta de calidad: `docs/E1/limpieza.ipynb`, `src/calidad.py`, `src/plata.py`, `src/oro.py`, `tests/test_pipeline.py`.
- Pronóstico: `laboratorio/E1_pronostico_fix.ipynb`, `laboratorio/figuras/e1_*.png`, `laboratorio/reporte-estadistico.md`.
- Calidad: `calidad/metricas.json`, `docs/calidad/fiabilidad-seguridad.md`, `docs/calidad/requerimientos.md`, `docs/calidad/plan-sqa.md`, `.github/workflows/ci.yml`.

## Uso de IA generativa

Herramienta: **Claude Code** (Anthropic), usada como asistente de programación y de redacción.

- **Para qué:** escribir y depurar código (extractores, pipeline, pruebas, notebooks, tablero y Sistema Contable), revisar errores y redactar borradores de esta relatoría a partir del historial de Git y de los registros de `calidad/`.
- **Qué no hizo:** no inventó cifras. Los números salen de las salidas de los notebooks, de `calidad/metricas.json` y de los registros PSP; cuando un texto no coincidía con un número, se corrigió el texto.
- **Responsabilidad:** ambos integrantes deben poder explicar cualquier parte de lo que se entrega.

## Pendiente

- Registrar tiempos (`calidad/tiempo-*.csv`) y defectos (`calidad/defectos-*.csv`) reales de E1.
- Reflexión: qué aprendió cada integrante y qué haría distinto.
- Realizar la entrevista de campo de E0, que sigue pendiente, y revisar si cambia alguna decisión de esta etapa.
- Crear el secreto `INEGI_TOKEN` y confirmar el indicador, para integrar la segunda fuente.
- Correr el workflow en Actions y anotar el enlace en `docs/E1/ENTREGA.md`.
