# Evaluación del observatorio con ISO/IEC 25010 e ISO/IEC 25012

Equipo: Cristopher Amaro Granero y Yerik Monroy García · Calidad, unidad 4 (temas 4.1 y 4.2)

Cada característica tiene una métrica, un umbral fijado antes de medir, el valor medido y una calificación:

- **A:** cumple con margen.
- **B:** cumple.
- **C:** cumple parcialmente.
- **D:** no cumple.

Los valores salen de `calidad/medir.py`, `calidad/evaluar.py`, el CI y el experimento E2; ninguno se escribió a mano. Fecha de medición: 9 de diciembre de 2026.

## 1. Calidad del producto: ISO/IEC 25010:2023

| Característica | Subcaracterística | Métrica | Umbral | Medido | Calif. |
|---|---|---|---|---|---|
| **Adecuación funcional** | Completitud funcional | % de requerimientos funcionales verificados que se cumplen ([requerimientos.md](requerimientos.md)) | ≥ 90 % | 8 de 9 (89 %); RF-03 recién corregido | B |
| | Corrección funcional | % de valores de oro que coinciden al recalcularlos desde su origen (inflación desde el INPC, FIX desde plata) | 100 % | 100 % | A |
| **Eficiencia de desempeño** | Comportamiento temporal | Tiempo de lectura del DENUE (experimento E2) | ≤ 0.5 s | 0.487 s actual; 0.127 s con la configuración óptima (−74 %) | A |
| | Utilización de recursos | Memoria pico de la lectura del DENUE | ≤ 150 MB | 132 MB actual; 69 MB óptima | A |
| | Capacidad | Corrida completa del workflow con 4 fuentes | ≤ 10 min | 5.2 min (máximo observado) | A |
| **Compatibilidad** | Interoperabilidad | Formatos abiertos con esquema publicado | CSV + Parquet + Data Package | Los tres, con SHA256SUMS | A |
| | Coexistencia | El pipeline y el Sistema Contable comparten repositorio sin interferir | 0 dependencias cruzadas | 0 imports cruzados; requirements separados | A |
| **Capacidad de interacción** | Reconocibilidad de adecuación | % de gráficas del tablero con una interpretación en texto para el cliente | 100 % | 100 % (6 de 6 pestañas) | B |
| | Protección contra errores | Avisos de incertidumbre y de uso indebido (el FIX de mercado no sustituye al del DOF) | Presentes | Presentes en pronóstico y calidad | B |
| | Aprendibilidad | Prueba con usuarios (SUS o tareas) | ≥ 3 usuarios | **No medido:** no se ha probado con usuarios externos | D |
| **Fiabilidad** | Disponibilidad | A = MTBF / (MTBF + MTTR), últimos 14 días | ≥ 95 % | 100 % (histórica: 99.99 %) | A |
| | Madurez | Tasa de éxito por ejecución, histórica | ≥ 90 % | 77.8 % (2 fallas tempranas de 9 intentos) | C |
| | Tolerancia a fallas | Fallas inyectadas que terminan "contenidas" o "detenidas con motivo" (`bench/inyeccion_fallas.py`) | 100 % | 100 % en la versión actual | A |
| | Recuperabilidad | Restauración del respaldo de bronce con hash verificado | 100 % | 31 de 31 archivos | A |
| **Seguridad** | Confidencialidad | Columnas personales fuera de bronce | 0 | 0 | A |
| | Integridad | Archivos de bronce con hash verificado | 100 % | 100 % | A |
| | Responsabilidad | Filas de oro rastreables hasta su archivo de bronce | 100 % | 100 % | A |
| | Resistencia | Vulnerabilidades en dependencias / secretos en el historial | 0 / 0 | 0 / se verifica en el CI | B |
| **Mantenibilidad** | Modularidad | Complejidad ciclomática media por función en `src/` | ≤ 5 | 4.18 (72 funciones) | A |
| | Analizabilidad | % de funciones con complejidad ≤ 10 | ≥ 90 % | 95.8 % (máx. 13 en `pipeline.main`) | B |
| | Capacidad de prueba | Cobertura de pruebas de `src/` | ≥ 60 % | 77 % (41 pruebas) | A |
| | Modificabilidad | Errores del linter con el estándar del proyecto | 0 | 0 | A |
| **Flexibilidad (portabilidad)** | Adaptabilidad | Plataformas donde pasan las pruebas | ≥ 2 | Windows 11 (local) y Ubuntu (Actions), Python 3.12 | A |
| | Instalabilidad | Pasos para reproducir desde un clon | ≤ 3 comandos | `pip install -r requirements.txt` → `python src/pipeline.py` → `streamlit run tablero/app.py` | A |
| | Reproducibilidad | Oro recalculado desde bronce igual al publicado | Igual | Igual (`test_oro_es_reproducible`) | A |

**Evidencia por característica:** la fiabilidad viene de la medición de E1 ([fiabilidad-seguridad.md](fiabilidad-seguridad.md)). La eficiencia de desempeño viene del experimento de ingeniería de Análisis Estadístico (`laboratorio/E2_experimento_factorial.ipynb`).

**Debilidades:**

- **Capacidad de interacción (D):** el tablero no se ha probado con usuarios. Es el hallazgo principal de esta evaluación.
- **Madurez (C):** se arrastran las dos fallas tempranas.
- **Completitud funcional (B):** el tablero todavía no tiene URL pública.

## 2. Calidad de los datos: ISO/IEC 25012 sobre la capa oro publicada

Se midió sobre los tres recursos de `publicacion/`: la serie mensual (190 filas), los municipios (992) y las entidades (32).

| Tipo | Característica | Métrica | Medido | Calif. |
|---|---|---|---|---|
| Inherente | **Exactitud** sintáctica | % de valores que cumplen tipo y rango del `datapackage.json` | 100 % en los tres recursos | A |
| Inherente | **Exactitud** semántica | Inflación publicada contra la recalculada desde el INPC publicado (tolerancia 0.01 pp) | 100 % (diferencia máxima 0.0 pp) | A |
| Inherente | **Completitud** | % de celdas no nulas | 100 % en los tres | A |
| Inherente | **Consistencia** | Tasa real = TIIE − inflación, fila por fila; FIX mensual = promedio de la serie diaria limpia de plata | 100 % y 100 % | A |
| Inherente | **Credibilidad** | % de filas cuyo origen es una fuente oficial (Banxico SIE, INEGI) registrada en el manifiesto | 100 % | A |
| Inherente | **Actualidad** | Días desde la última captura / rezago del último mes completo | 1 día / 38 días (octubre de 2026; noviembre espera el INPC) | B |
| Inherente y del sistema | **Accesibilidad** | Formatos abiertos sin registro ni token | CSV, Parquet, JSON | A |
| Inherente y del sistema | **Conformidad** | Dataset conforme a Frictionless Data Package; licencias CC BY 4.0 y ODbL | Conforme | A |
| Inherente y del sistema | **Confidencialidad** | Columnas con datos personales | 0 | A |
| Inherente y del sistema | **Eficiencia** | Tamaño de Parquet contra CSV | 26.8 KB contra 121.5 KB en municipios (−78 %); 25.2 contra 72.4 KB en la serie mensual (−65 %) | A |
| Inherente y del sistema | **Precisión** | Decimales conservados contra la fuente | 4 o más decimales en el FIX, igual que Banxico | A |
| Inherente y del sistema | **Trazabilidad** | % de filas con su archivo de bronce existente | 100 % en los tres | A |
| Inherente y del sistema | **Comprensibilidad** | % de columnas con descripción en el diccionario | 100 % | A |
| Del sistema | **Disponibilidad** | Disponibilidad de la captura (14 días) | 100 % | A |
| Del sistema | **Portabilidad** | Se lee sin el pipeline (pandas, R, Excel, DuckDB) | Sí | A |
| Del sistema | **Recuperabilidad** | Respaldo restaurado con hashes correctos | 31 de 31 | A |

**Hallazgo documentado: imputación.** 148 días del FIX (fines de semana largos e inhábiles) se imputan por interpolación en plata, y el promedio mensual de oro los incluye. Si se promedia solo lo observado, el FIX mensual cambia hasta 0.038 pesos en 109 de los 190 meses. Es una decisión documentada en E1 de Ingeniería de Datos (`docs/E1/limpieza.ipynb`) y declarada en la columna `dias_fix_imputados`. Sin embargo, un usuario que compare con el promedio simple de Banxico verá esa diferencia. **Recomendación:** publicar las dos columnas.

## 3. Antecedentes normativos

| Norma | Qué es | Situación | Relación con este proyecto |
|---|---|---|---|
| **ISO/IEC 9126** (1991; partes 1 a 4, 2001-2004) | Modelo de calidad del producto de software: 6 características (funcionalidad, fiabilidad, usabilidad, eficiencia, mantenibilidad y portabilidad) con métricas internas, externas y de uso | **Retirada.** La sustituyó la familia ISO/IEC 25000 | Es la que menciona el temario; su sucesora es la que se aplica aquí |
| **ISO/IEC 14598** | Proceso de evaluación del producto (complemento de 9126) | Retirada; la sustituye ISO/IEC 25040 | El proceso de esta evaluación (definir métrica, umbral y medición) sigue 25040 |
| **ISO/IEC 25000 (SQuaRE)** | Familia *Systems and software Quality Requirements and Evaluation*. Divisiones: 2500n gestión, 2501n modelos, 2502n medición, 2503n requisitos, 2504n evaluación | **Vigente** | Marco general |
| **ISO/IEC 25010** (2011; revisión 2023) | Modelo de calidad del producto. La versión 2023 tiene 9 características: agrega *seguridad física* (safety), renombra usabilidad como *capacidad de interacción* y portabilidad como *flexibilidad* | **Vigente** | Sección 1 de este documento |
| **ISO/IEC 25012** (2008) | Modelo de calidad de *datos*: 15 características, inherentes, dependientes del sistema o ambas | **Vigente** | Sección 2 |
| **ISO 9001:2015** | Sistema de gestión de calidad de *cualquier organización* (no es específica de software). Enfoque a procesos, ciclo PHVA (planificar, hacer, verificar, actuar), pensamiento basado en riesgos | **Vigente** | El plan SQA aplica su enfoque a procesos: captura → validación → publicación, con entradas, salidas, controles y responsables. La matriz de riesgos aplica el pensamiento basado en riesgos |

**La diferencia clave:**

- **ISO 9001 certifica a la organización y sus procesos.** Pregunta: "¿trabajan de forma controlada y mejoran?".
- **ISO/IEC 25010 y 25012 evalúan el producto y sus datos.** Preguntan: "¿el software y sus cifras tienen la calidad requerida?".

Un observatorio puede tener un proceso certificado y aun así publicar datos incompletos, o al revés. Por eso este proyecto mide las dos cosas. En lo que toca al proceso, el plan SQA es el equivalente a escala de equipo de lo que pide ISO 9001.
