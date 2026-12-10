# Auditoría del observatorio

Equipo: Cristopher Amaro Granero y Yerik Monroy García · Calidad, unidad 4

## 1. Auditoría cruzada: estado

**No se realizó.** En el repositorio no hay registro de un reporte de otro equipo sobre este observatorio, ni de uno nuestro sobre otro observatorio, durante la ventana del 19 al 23 de noviembre. Tampoco hay issues de auditoría. Este documento no sustituye esa auditoría y no presenta como externa ninguna revisión hecha por nosotros.

**Actualización del 9 de diciembre de 2026.** El equipo Hadas (Antonio Efraín Arellano Verduzco y Oscar Emiliano Ramírez García) registró una auditoría cruzada de nuestra entrega `e4` (anexo «Registro de auditoría cruzada», fuera del repositorio). Según ese registro, nuestro observatorio recibió una valoración general favorable sin hallazgos específicos, y las pruebas de Hadas al sistema de facturas encontraron un hallazgo **Mayor** (una factura sin UUID entra al total deducible) y uno **Menor** (el Excel no incluye el nombre del XML). Los dos se reprodujeron en [`auditoria-sistema-e4.md`](auditoria-sistema-e4.md) (AS-01 y AS-04), junto con dos hallazgos nuevos propios. Esa auditoría no ocurrió en la ventana del 19 al 23 de noviembre, y no tenemos el reporte de nuestro equipo sobre el observatorio de Hadas.

**Qué hace falta para completarla:**

1. Que la coordinación asigne un equipo auditor.
2. Que ese equipo audite el observatorio con el protocolo de la sección 2 y entregue su reporte.
3. Que nosotros atendamos cada hallazgo con una acción correctiva, su evidencia y su estado (sección 4).

## 2. Protocolo de auditoría

El mismo protocolo sirve para el equipo que nos audite y para auditar a otro equipo.

- **Criterios:** ISO/IEC 25010 e ISO/IEC 25012 ([evaluacion-iso.md](evaluacion-iso.md)) y los requerimientos verificables ([requerimientos.md](requerimientos.md)).
- **Evidencia válida:** solo lo que está en el repositorio en la etiqueta auditada (commits, pruebas, bitácoras, datos) o lo que el auditor reproduce al clonarlo. Una opinión sin evidencia no es un hallazgo.
- **Severidad:**
  - **Crítico:** invalida una cifra publicada, expone datos personales o secretos, o impide reproducir el resultado.
  - **Mayor:** incumple un requerimiento o un umbral del Sello TDL sin invalidar las cifras.
  - **Menor:** desviación de un estándar o una buena práctica, sin efecto en las cifras.
- **Formato de cada hallazgo:** ID, severidad, criterio incumplido, evidencia (enlace), descripción y recomendación.
- **Cierre:** cada hallazgo recibe una acción correctiva y su evidencia (commit o prueba). Ningún hallazgo crítico puede quedar abierto.

## 3. Autoauditoría interna (no sustituye la cruzada)

Se aplicó el protocolo anterior al propio observatorio el 9 de diciembre de 2026, sobre el estado de `main`, con evidencia medida. Los dos integrantes son parte interesada, así que esta revisión **no tiene la independencia** de una auditoría externa.

| ID | Severidad | Criterio | Evidencia | Hallazgo | Recomendación |
|---|---|---|---|---|---|
| AI-01 | Mayor | RF-03 (captura diaria) | `captura.yml` antes del 9-dic: cron `0 14 * * 1` | La captura era semanal; el proyecto exige al menos una diaria | Programar diario |
| AI-02 | Mayor | Sello TDL (cobertura ≥ 60 %) | `pytest --cov=src` → 42 % | Extractor, pipeline y oro sin pruebas | Pruebas de integración y del extractor |
| AI-03 | Mayor | Puerta de calidad 2 | Solo existía `captura.yml` | Sin integración continua: el linter, la cobertura y los secretos no se revisaban en cada push | Workflow de CI |
| AI-04 | Mayor | Componente 5 (observatorio público) | Ausencia de `tablero/` | No había tablero | Tablero en Streamlit |
| AI-05 | Mayor | Componente 5 | Sin URL pública | El tablero corre solo localmente | Publicarlo (Streamlit Community Cloud u otro servicio) |
| AI-06 | Mayor | PSP (registros individuales) | `calidad/tiempo-cristopher.csv` y `defectos-cristopher.csv` vacíos | Un integrante no tiene registros, así que la retrospectiva PSP de equipo no es posible | Registrar tiempo y defectos en cada sesión |
| AI-07 | Mayor | E0 (pregunta y cliente) | `docs/E0/ENTREGA.md`: entrevista pendiente | No hay evidencia de la entrevista de 15 minutos con alguien del sector | Hacerla y documentarla |
| AI-08 | Menor | ISO/IEC 25010, capacidad de interacción | Sin pruebas con usuarios | El tablero no se ha probado con usuarios | Prueba de tareas con al menos 3 usuarios |
| AI-09 | Menor | Objetivo de calidad 3 (E0) | 1.33 defectos por 100 líneas | Densidad de defectos sobre la meta | Revisión de diseño de interfaces con fuentes externas antes de codificar |
| AI-10 | Menor | ISO/IEC 25012, exactitud | `dias_fix_imputados` = 148 | El FIX mensual incluye días imputados (hasta 0.038 pesos de diferencia contra el promedio simple) | Publicar también el promedio sin imputar |
| AI-11 | Menor | Minimización de datos (LFPDPPP) | `datos/bronce/inegi_denue/*.zip` | Bronce conserva el zip completo del DENUE, con columnas personales públicas | Guardar en bronce solo las clases de contabilidad |
| AI-12 | Menor | Plan de recopilación | `INEGI_TOKEN` no configurado | La serie del INPC del INEGI no se captura; solo la de Banxico | Configurar el secreto o retirar la fuente de `fuentes.yml` |

## 4. Cierre de hallazgos

| ID | Acción correctiva | Evidencia | Estado |
|---|---|---|---|
| AI-01 | Cron diario; la fuente geoespacial pesada solo corre los lunes | `.github/workflows/captura.yml` | ✅ Cerrado (la bitácora diaria acumula evidencia desde el 10-dic) |
| AI-02 | `tests/test_integracion.py` y `tests/test_extractor.py` (13 pruebas nuevas) | Cobertura 77 % | ✅ Cerrado |
| AI-03 | `.github/workflows/ci.yml`: ruff, pytest con cobertura ≥ 60 %, puerta de datos, pip-audit, gitleaks y respaldo semanal | Workflow | ✅ Cerrado (primera corrida verde: 48404038667) |
| AI-04 | `tablero/app.py` (6 pestañas) | Tablero local | ✅ Cerrado |
| AI-05 | — | — | ⏳ Abierto: requiere crear la cuenta del servicio de hospedaje |
| AI-06 | — | — | ⏳ Abierto |
| AI-07 | — | — | ⏳ Abierto |
| AI-08 | — | — | ⏳ Abierto |
| AI-09 | Lista de comprobación de diseño de interfaces en el plan SQA | `plan-sqa.md`, sección 5 | 🔄 En curso (se medirá en la siguiente entrega) |
| AI-10 | — | — | ⏳ Abierto |
| AI-11 | — | — | ⏳ Abierto |
| AI-12 | — | — | ⏳ Abierto |

**Resumen:** 0 hallazgos críticos, 7 mayores y 5 menores. Están cerrados 4 mayores, 1 menor está en curso y quedan abiertos 3 mayores y 4 menores. Ningún hallazgo invalida una cifra publicada.
