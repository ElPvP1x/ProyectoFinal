# Informe de calidad del Observatorio Fiscal de Despachos Contables

Calidad en los Sistemas de Información (IFC-1008) · Proyecto integrador Trusted Data Lab · 9 de diciembre de 2026

Equipo: Cristopher Amaro Granero y Yerik Monroy García

## 1. Resumen

El observatorio captura series de Banxico, el DENUE del INEGI y OpenStreetMap. Las procesa en tres capas (bronce, plata y oro), separadas por una puerta de calidad, y publica un dataset abierto y un tablero.

En esta etapa se midió todo con scripts del propio repositorio:

- la fiabilidad (`calidad/medir.py`),
- la calidad de los datos y del código (`calidad/evaluar.py`),
- el respaldo (`calidad/respaldo.py`).

También se agregó integración continua con linter, cobertura, pip-audit y gitleaks.

**Resultado:** el observatorio cumple 5 de los 6 criterios del Sello TDL con evidencia. El sexto (0 secretos) queda listo y se confirma en la primera corrida del CI. Los hallazgos abiertos son de proceso, no de las cifras:

- no hay registros PSP de un integrante,
- no hubo auditoría cruzada,
- el tablero no se ha probado con usuarios ni tiene URL pública.

## 2. Documentos de evidencia

| Tema del temario | Documento |
|---|---|
| 1.x Calidad y aseguramiento; 2.x Requerimientos | [requerimientos.md](requerimientos.md): 19 requerimientos verificables, 17 cumplidos |
| 2.x Plan de aseguramiento (IEEE 730) | [plan-sqa.md](plan-sqa.md) |
| 3.1 a 3.3 Fiabilidad, disponibilidad y seguridad | [fiabilidad-seguridad.md](fiabilidad-seguridad.md) |
| 4.1 y 4.2 ISO/IEC 25010, 25012, 9126, SQuaRE e ISO 9001 | [evaluacion-iso.md](evaluacion-iso.md) |
| 4.3 a 4.7 MoProSoft, CMMI, SPICE y comparativa | [modelos-proceso.md](modelos-proceso.md) |
| 4.5 PSP/TSP | [retrospectiva-psp.md](retrospectiva-psp.md) |
| Auditoría | [auditoria.md](auditoria.md) |

## 3. Solicitud del Sello TDL

| Criterio | Umbral | Medido | Evidencia | ¿Cumple? |
|---|---|---|---|---|
| Disponibilidad de la captura, últimos 14 días | ≥ 95 % | 100 % (3 de 3 intentos); 99.99 % en todo el periodo | `calidad/metricas.json`, `calidad/bitacora_capturas.csv` | ✅ |
| Completitud de la capa oro | ≥ 95 % | 100 % en los tres recursos publicados | `calidad/evaluacion.json` | ✅ |
| Cobertura de pruebas | ≥ 60 % | 77 % de `src/` (41 pruebas) | CI, paso de pytest | ✅ |
| Secretos en el repositorio | 0 | gitleaks sobre el historial completo en cada push | `.github/workflows/ci.yml` | ⏳ Primera corrida |
| Hallazgos críticos abiertos | 0 | 0 (7 mayores y 5 menores; 4 mayores cerrados) | [auditoria.md](auditoria.md) | ✅ |
| Reproducibilidad | Oro recalculado desde bronce = publicado | Igual | `tests/test_integracion.py::test_oro_es_reproducible` | ✅ |

## 4. Tendencias: qué sigue para la calidad de un observatorio de datos

- **DataOps y "datos como código."** Los contratos de datos (aquí, los esquemas Pandera y el `datapackage.json`) se versionan y prueban igual que el código. Una falla de contrato detiene el despliegue igual que una prueba roja. El observatorio ya lo hace en la puerta de calidad y en el CI.
- **Observabilidad de datos.** Va más allá de "¿corrió el job?": se vigilan frescura, volumen, esquema, distribución y linaje de cada tabla. Aquí ya se miden linaje y disponibilidad. Lo que falta es una alerta de *frescura*, por ejemplo cuando el último mes de oro tiene más de 45 días de rezago (hoy son 38).
- **Seguridad de la cadena de suministro.** El escaneo de dependencias (pip-audit) y de secretos (gitleaks) en cada push se volvió práctica estándar. El siguiente paso es fijar las versiones de las acciones de GitHub por hash, no por etiqueta.
- **ISO/IEC 42001 (2023), gestión de sistemas de IA.** Aplicaría si el observatorio incorporara modelos de aprendizaje automático (el pronóstico ARIMA es estadístico clásico). Pide inventario de modelos, evaluación de riesgos y supervisión humana. Partes de este proyecto ya se acercan: el pronóstico declara su intervalo y el tablero advierte que no sustituye al FIX del DOF.
- **Uso de asistentes de IA en el desarrollo.** Parte del código se escribió con un asistente de IA. PSP no lo contempla, así que se recomienda registrarlo como fase aparte y someterlo a la misma revisión y las mismas pruebas que el código propio (ver retrospectiva PSP).

## 5. Recomendaciones, en orden de prioridad

1. **Llenar los registros PSP de ambos integrantes** con estimaciones y la revisión como fase propia (CMMI PLAN/MC; MoProSoft APE). Es la brecha que impide subir de nivel 2 a 3.
2. **Hacer la auditoría cruzada** con otro equipo usando el protocolo de [auditoria.md](auditoria.md) (CMMI PR; independencia del revisor según IEEE 730).
3. **Probar el tablero con al menos 3 usuarios del sector** y publicarlo con URL pública (ISO/IEC 25010, capacidad de interacción). Es la única característica calificada D.
4. **Revisar el diseño de las interfaces con fuentes externas** antes de codificar, para bajar la densidad de defectos de 1.33 a ≤ 1 por 100 líneas. El 50 % de los defectos nacieron en diseño.
5. **Agregar una alerta de frescura** y publicar el FIX mensual con y sin días imputados (ISO/IEC 25012: actualidad y exactitud).
6. **Minimizar bronce del DENUE** a las clases de contabilidad (LFPDPPP, principio de minimización).

## 6. Conclusión

La calidad del producto y de los datos está **medida y es alta**:

- 100 % en las métricas inherentes de ISO/IEC 25012,
- 77 % de cobertura,
- 99.99 % de disponibilidad,
- reproducibilidad comprobada.

La calidad del proceso está en **nivel 2: gestionado, pero no estandarizado**. Las recomendaciones apuntan a cerrar esa diferencia con datos que hoy no existen (estimaciones, registros de los dos integrantes, revisión externa), no a mejorar cifras que ya cumplen.
