# Plan de aseguramiento de calidad del software (SQA)

**Observatorio Fiscal de Despachos Contables** · Estructura basada en IEEE 730 · Versión 1.0 del 9 de diciembre de 2026

Equipo: Cristopher Amaro Granero y Yerik Monroy García

## 1. Propósito y alcance

**Propósito.** Asegurar que las cifras del observatorio sean confiables. Para eso se definen las actividades, los estándares, las métricas y los controles que se aplican desde la captura hasta la publicación. Este plan es *aseguramiento*: previene defectos con estándares, revisiones y automatización. El *control* de calidad, que detecta defectos en el producto ya hecho con pruebas y la puerta de datos, es una de sus herramientas.

**Alcance:**

- **Dentro:**
  - Extractores (`src/extractor*.py`).
  - Pipeline bronce → plata → oro (`src/`).
  - Dataset publicado (`publicacion/`).
  - Laboratorio estadístico (`laboratorio/`).
  - Tablero (`tablero/`).
  - Workflows de GitHub Actions.
- **Fuera:** el Sistema Contable (`sistema_contable/`), que tiene su propio ciclo con la contadora usuaria. De él solo se audita aquí que sus dependencias no tengan vulnerabilidades conocidas.

## 2. Documentos de referencia

- IEEE 730-2014, *Software Quality Assurance Processes*.
- ISO/IEC 25010:2023 (calidad del producto) e ISO/IEC 25012:2008 (calidad de datos).
- ISO 9001:2015.
- Requerimientos verificables: [`requerimientos.md`](requerimientos.md).
- Propuesta y objetivos de calidad: `docs/E0/`.
- Declaración de ética y legalidad: `docs/etica-datos.md`.

## 3. Roles y responsabilidades

| Rol | Persona | Responsabilidades |
|---|---|---|
| Data Engineer | Yerik Monroy García | Captura, pipeline, puertas de calidad, workflows |
| Data Statistician | Cristopher Amaro Granero | Laboratorio estadístico, supuestos de la puerta 3 |
| Quality Lead (rota en cada entrega) | E1, E3: Cristopher · E2, E4: Yerik | Revisa con la lista de comprobación el trabajo del *otro* integrante antes de etiquetar la entrega. Nadie aprueba su propio trabajo (independencia del revisor) |
| Ambos | — | Registro individual de tiempo y defectos (PSP); explicar cualquier parte del proyecto |

La calidad no es un rol aparte. El Quality Lead no corrige: reporta, y el autor corrige.

## 4. Estándares, prácticas y métricas

| Área | Estándar | Herramienta | Dónde se revisa |
|---|---|---|---|
| Código | `ruff.toml`: pycodestyle, pyflakes, bugbear e imports ordenados, línea ≤ 140 | ruff | CI en cada push |
| Complejidad | Complejidad ciclomática ≤ 10 por función (se acepta hasta 15 con justificación) | `calidad/evaluar.py` | Cada entrega |
| Datos | Esquema Pandera por serie: tipo, rango, unicidad, reglas de negocio | `src/calidad.py` | Puerta 1, en cada corrida del pipeline |
| Linaje | Todo archivo de bronce en el manifiesto con SHA-256 | `src/linaje.py` | Cada corrida |
| Estadística | Supuestos verificados antes de publicar un hallazgo | Notebooks de `laboratorio/` | Puerta 3 |
| Mensajes de commit | Prefijo de la entrega o del componente (`E3:`, `Sistema Contable:`) | Revisión | Quality Lead |

**Métricas del plan:**

| Métrica | Meta | Valor al 9-dic-2026 | Fuente |
|---|---|---|---|
| Disponibilidad de la captura (14 días) | ≥ 95 % | 100 % | `calidad/metricas.json` |
| Tasa de éxito por ejecución (histórica) | ≥ 90 % | 77.8 % (7 de 9 intentos) | `calidad/bitacora_capturas.csv` |
| MTTR | ≤ 24 h | 0.04 h | `calidad/metricas.json` |
| Cobertura de pruebas de `src/` | ≥ 60 % | 77 % | CI |
| Errores del linter | 0 | 0 | CI |
| Vulnerabilidades en dependencias | 0 | 0 | pip-audit |
| Secretos en el historial | 0 | 0 | gitleaks (corrida 48404038667 del CI, 9-dic-2026) |
| Registros en cuarentena | ≤ 5 % | 0 % | `datos/plata/reporte.json` |
| Completitud de oro | ≥ 95 % | 100 % | `calidad/evaluacion.json` |
| Densidad de defectos | ≤ 1 por 100 líneas | 1.33 | `calidad/metricas.json` |

## 5. Revisiones y auditorías

| Revisión | Cuándo | Quién | Evidencia |
|---|---|---|---|
| Revisión de código con lista de comprobación | Antes de cada etiqueta (e0…e4) | Quality Lead | Defectos con fase de detección "Revision" en `calidad/defectos-*.csv` |
| Revisión de requerimientos | E1 y cada vez que cambia el alcance | Ambos | `requerimientos.md` (tabla de requerimientos reescritos) |
| Panel de medio término y Demo Day | 17-18 nov y 2 dic | Los tres docentes | Issues etiquetados `ing-datos`, `estadistica` y `calidad` |
| Auditoría cruzada | E2 (19 al 23 de noviembre) | Otro equipo | [`auditoria.md`](auditoria.md) |
| Autoevaluación de proceso | E3 | Ambos | [`modelos-proceso.md`](modelos-proceso.md) |

**Lista de comprobación del Quality Lead:**

1. ¿Las pruebas pasan y la cobertura sigue ≥ 60 %?
2. ¿Algún dato nuevo se lee sin pasar por la puerta de calidad?
3. ¿Entra alguna columna personal a plata?
4. ¿Hay un token o una ruta local en el código o en los documentos?
5. ¿Cada hallazgo estadístico declara sus supuestos?
6. ¿La ficha `ENTREGA.md` enlaza evidencia verificable?

## 6. Pruebas

| Nivel | Qué | Dónde |
|---|---|---|
| Unitarias | Puerta de calidad, limpieza, extractor con respuestas simuladas, linaje | `tests/test_pipeline.py`, `tests/test_extractor.py`, `tests/test_e2.py` |
| Contrato | Columnas del DENUE, contrato de oro, dataset publicado contra su `datapackage.json` | `tests/test_e3.py` |
| Integración | Pipeline completo sobre una copia de bronce; reproducibilidad de oro | `tests/test_integracion.py` |
| Robustez | Inyección de fallas en bronce (archivo alterado, JSON cortado, columnas cambiadas) | `bench/inyeccion_fallas.py` |
| Desempeño | Experimento factorial de lectura del DENUE | `laboratorio/experimento/` |

Total: 41 pruebas automáticas, que corren en cada push y en cada captura.

## 7. Reporte de problemas y acciones correctivas

- **Defectos propios:** se registran en `calidad/defectos-<nombre>.csv` con fase de origen, fase de detección, tipo PSP y minutos de corrección. Es el sistema de reporte de problemas del proyecto.
- **Observaciones de docentes y auditores:** llegan como issues de GitHub. Cada issue se cierra con el commit que lo atiende, y antes de la siguiente entrega no puede quedar ninguno sin respuesta.
- **Acción correctiva:** todo defecto que llegó a una entrega se convierte en una prueba automática para que no se repita. Por ejemplo, el cambio de columnas del DENUE (E3-01) quedó cubierto por una prueba de contrato.

## 8. Herramientas

pytest y pytest-cov, ruff, Pandera, gitleaks, pip-audit, GitHub Actions, statsmodels y pingouin (puerta 3), `calidad/medir.py` (fiabilidad), `calidad/evaluar.py` (ISO/IEC 25012, complejidad y PSP) y `calidad/respaldo.py` (respaldo).

## 9. Control de versiones y configuración

- **Repositorio único en GitHub** (`main`). Cada entrega se marca con una etiqueta (e0…e4) antes de las 23:59.
- **Bronce es inmutable:** solo se agregan archivos nuevos, y su integridad se verifica con el manifiesto.
- **Secretos** (`BANXICO_TOKEN`, `INEGI_TOKEN`): solo existen como secretos de GitHub Actions. `.env` está en `.gitignore`.
- **Permisos de los workflows:** `ci.yml` usa `contents: read`. `captura.yml` usa `contents: write`, solo para guardar capturas, y `actions: read`, para la bitácora.
- **Respaldo:** cada lunes `ci.yml` empaqueta bronce, prueba la restauración y guarda el paquete 90 días como artefacto. Además, cada clon del repositorio es una copia completa.

## 10. Riesgos

| Riesgo | Probabilidad | Impacto | Mitigación |
|---|---|---|---|
| Una fuente cambia su formato (pasó con el DENUE en noviembre de 2026) | Media | Alto | Contrato por fuente; la captura dañada se descarta y se usa la anterior |
| Un token se filtra en un commit | Baja | Alto | gitleaks en el CI; tokens solo en secretos; permisos mínimos |
| La captura falla y nadie se entera | Media | Medio | Captura diaria; bitácora y métricas en el repositorio; el workflow falla de forma visible |
| Pérdida de bronce | Baja | Muy alto | Repositorio distribuido, manifiesto SHA-256 y respaldo semanal con restauración probada |
| Un integrante no puede explicar la parte del otro | Media | Alto | Rotación del Quality Lead; registros PSP de ambos |
| Registros PSP incompletos (hoy los de Cristopher están vacíos) | Alta | Medio | Llenar registros en cada sesión de trabajo; el Quality Lead lo revisa antes de etiquetar |
