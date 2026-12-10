# Relatoría de etapa — E3

**Observatorio Contabilidad y Cumplimiento Fiscal** · Cristopher Amaro Granero y Yerik Monroy García

## 1. ¿Qué nos propusimos?

Optimizar formalmente el pipeline con mejoras medibles (tiempo, memoria y errores, antes contra después) y publicar el dataset curado con licencia abierta y su ficha técnica para terceros.

## 2. ¿Qué hicimos?

### Cronología

| Fecha | Quién | Qué | Tiempo |
|---|---|---|---|
| 26 nov | Cristopher | Agrega el Sistema Contable (auditor de CFDI 4.0) ([88bab37](https://github.com/ElPvP1x/ProyectoFinal/commit/88bab37)); estatus de cancelación, bóveda cifrada y descarga masiva ([f05c201](https://github.com/ElPvP1x/ProyectoFinal/commit/f05c201)) | sin registro |
| 30 nov | Yerik | Integra la captura del 24-nov y el Sistema Contable con E2 ([0583ee8](https://github.com/ElPvP1x/ProyectoFinal/commit/0583ee8)) | 10 min |
| 30 nov | Yerik | Optimización medida del pipeline y dataset publicado con datasheet ([524a8b9](https://github.com/ElPvP1x/ProyectoFinal/commit/524a8b9)); fichas con el enlace a Actions ([78f5bd4](https://github.com/ElPvP1x/ProyectoFinal/commit/78f5bd4)); etiqueta `e3` a las 10:10 | 45 min |
| 30 nov | Cristopher | Documenta la bóveda, la descarga del SAT y las cancelaciones ([1351313](https://github.com/ElPvP1x/ProyectoFinal/commit/1351313)) | sin registro |
| 30 nov | Yerik | Sistema Contable: corrida contra el Excel hecho a mano, cierre del mes en un solo paso e interfaz ([9cb9e27](https://github.com/ElPvP1x/ProyectoFinal/commit/9cb9e27), [0326846](https://github.com/ElPvP1x/ProyectoFinal/commit/0326846), [28285e3](https://github.com/ElPvP1x/ProyectoFinal/commit/28285e3)) | sin registro |
| 9 dic | Yerik | Análisis multivariado (PCA y MANOVA) y tablero ([23b1892](https://github.com/ElPvP1x/ProyectoFinal/commit/23b1892)); retrospectiva PSP y modelos de proceso ([f8ef030](https://github.com/ElPvP1x/ProyectoFinal/commit/f8ef030)) | sin registro |

El tiempo sale de `calidad/tiempo-yerik.csv`: 7 sesiones, **55 minutos** en total el 30 de noviembre. Ese número no es el esfuerzo real: ahí se usó un asistente de IA para escribir el código y el registro solo capturó la supervisión (ver `docs/calidad/retrospectiva-psp.md`). El análisis multivariado, la retrospectiva PSP y los modelos de proceso se completaron el 9 de diciembre, después de la entrega.

### Piezas construidas

| Pieza | Archivo | Decisión principal |
|---|---|---|
| Perfilado | `cProfile` y `tracemalloc` sobre cada etapa | medir antes de tocar código |
| Respaldo de capturas | `src/capturas.py` | usar la captura más reciente que cumpla su contrato; un archivo alterado sí detiene todo |
| DENUE por bloques | `src/denue.py` | leer del zip por bloques y filtrar al llegar; columnas sin distinguir mayúsculas |
| Incremental | `src/incremental.py` | huella = hashes de Bronce + código; si no cambió, se reutiliza |
| Mapas | `src/geo.py` | polígonos simplificados para dibujar; sólo se redibuja si cambió la tabla |
| Contrato de Oro | `src/oro.py` | rangos y saltos máximos por mes; lo que no cumple va a cuarentena |
| Benchmark | `bench/benchmark.py` | mismo Bronce, dos versiones, procesos separados, mediana de 5 |
| Inyección de fallas | `bench/inyeccion_fallas.py` | 12 defectos realistas, clasificados igual para las dos versiones |
| Publicación | `src/publicar.py`, `publicacion/` | CSV y Parquet, Data Package, licencias por archivo, hashes |
| Datasheet | `docs/E3/datasheet.md` | las siete secciones de Gebru et al. |
| Pruebas | `tests/test_e3.py` | 10 nuevas; 28 en total |

### Resultados

- Tiempo: igual desde cero (13.6 s contra 13.2 s); 7.1 s cuando los insumos no cambiaron (−47.6 %); etapa geo de 5.2 s a 0.5 s.
- Memoria: pico del proceso de 404 a 316 MiB (−21.8 %); etapa geo de 175 a 37 MiB (−78.9 %).
- Errores: 9 de 12 fallas inyectadas terminaban en caída o error silencioso con el código de E2; con el de E3, 0 de 12.
- Dataset: 3 tablas en CSV y Parquet con su `datapackage.json`, licencias y hashes; 190 meses en la tabla mensual.
- Pruebas: 28 de 28.

## 3. ¿Qué decidimos y por qué?

1. **Perfilar primero.** La intuición decía que Plata (Isolation Forest, Pandera) era lo lento. El perfil mostró otra cosa: Plata tarda alrededor de un segundo, la etapa geo cinco, y casi la mitad del tiempo total se va en importar bibliotecas. Optimizar Plata habría sido trabajo sin efecto.
2. **Medir contra el tag e2, no contra una versión inventada.** La línea base es el código entregado en E2, extraído con `git archive`. Sólo se le aplicó un parche de una línea (columnas del DENUE en mayúsculas) porque sin él no termina; el parche está en el código del benchmark.
3. **Reportar el tiempo desde cero aunque casi no mejore.** Desde cero, el tiempo quedó igual (−2.6 %, dentro del ruido). La ganancia está en las corridas sin datos nuevos (−48 % total, −91 % en geo) y en memoria (−22 % del proceso, −79 % en geo). Preferimos decirlo así que elegir sólo la cifra favorable.
4. **Incremental por huella y no por fecha.** Comparar fechas de archivos falla en GitHub Actions, donde cada corrida es un checkout nuevo. La huella usa los hashes que ya guardábamos desde E0, y el código de la etapa: si cambia el código, se recalcula aunque los datos sean los mismos.
5. **Respaldo sí, pero no ante un archivo alterado.** Si una captura llega dañada desde la fuente, usar la anterior es razonable y queda el aviso. Si un archivo cambió después de capturarse, alguien lo editó: ahí no hay respaldo, el pipeline se detiene con un mensaje claro.
6. **Contrato de Oro además de la puerta de Plata.** La puerta de Plata revisa cada dato contra un rango amplio por serie. Un INPC mal capturado pero dentro de ese rango pasaba y deformaba la inflación de 13 meses. Revisar los valores ya integrados (saltos mensuales, inflación plausible) atrapa ese caso.
7. **Dos licencias.** Lo que viene de Banxico y del INEGI se publica con CC BY 4.0, que pide lo mismo que sus términos: citar la fuente. La tabla por entidad lleva conteos de OpenStreetMap y la ODbL exige compartir lo derivado con la misma licencia, así que va con ODbL 1.0.
8. **Data Package además del datasheet.** El datasheet es para personas; `datapackage.json` es para programas: tipos, clave primaria, licencias y fuentes de cada tabla. Una prueba verifica que describe exactamente lo publicado.
9. **Publicar agregados, no establecimientos.** El DENUE por establecimiento ya existe en el INEGI; publicarlo de nuevo no agrega valor y sí expone a personas físicas. Se publica por municipio y por entidad.

## 4. ¿Qué salió mal y cómo lo corregimos?

Los siete defectos de abajo están en `calidad/defectos-yerik.csv` con el mismo número (E3-01 a E3-07); sumaron 62 minutos de corrección. El más caro fue **E3-01** (20 min): el INEGI cambió las columnas del DENUE a mayúsculas el 20 de noviembre y la lectura se caía.

| # | Defecto | Cómo se detectó | Corrección |
|---|---|---|---|
| E3-01 | El INEGI publicó el DENUE del 20-nov-2026 con columnas en MAYÚSCULAS y `denue.leer` se caía | Perfilado con la descarga nueva | Columnas sin distinguir mayúsculas y contrato con mensaje claro |
| E3-02 | `verificar_bronce.py` leía siempre la última captura: un JSON cortado detenía el workflow antes del pipeline | Revisión del workflow | Usa la misma captura que elige Plata |
| E3-03 | El contrato de Oro marcaba los 12 meses de 2010 como "inflación implausible" porque la inflación es NaN | Primera corrida con el contrato | Los NaN no cuentan como falla |
| E3-04 | El `main` remoto y el local divergieron (captura del 24-nov y Sistema Contable contra los commits de E2) | `git status` al iniciar | Merge; manifiesto unido y capas regeneradas |
| E3-05 | La primera repetición del benchmark incluía la compilación de `.pyc` y salía más lenta | Comparar repeticiones | Corrida de calentamiento que no se mide |
| E3-06 | La inyección de fallas comparaba sólo las columnas de `oro_mensual.csv` y no veía que se perdían las UDIS | Revisión de un resultado "contenida" sospechoso | Se compara `integrado_mensual.csv` con todas las series |
| E3-07 | Un salto de línea dentro de un f-string se rompió al escribir la prueba desde la terminal | Error de sintaxis de pytest | Se corrigió en el archivo |

## 5. ¿Qué aprendimos?

### Ingeniería de Datos

Perfilar antes de optimizar cambió el plan: la intuición decía que Plata era la etapa lenta, pero tarda cerca de un segundo y casi la mitad del tiempo total se va en importar bibliotecas. La optimización real fue no repetir trabajo (−47.6 % cuando los insumos no cambian, −91 % en la etapa geo) y no caerse cuando una fuente cambia: con el código de E2, 9 de 12 fallas inyectadas terminaban en caída o error silencioso; con el de E3, 0 de 12.

### Análisis Estadístico

Con 213 municipios y seis variables, Mardia y Henze-Zirkler rechazan la normalidad multivariada, así que el MANOVA se interpreta con la traza de Pillai (0.176, p = 0.004) y se confirma con una prueba de permutaciones (p = 0.002). Aprendimos que una diferencia significativa puede ser pequeña (la región explica cerca del 6 % del perfil) y que seis ANOVA separados subirían el riesgo de falso positivo a 26 %: por eso la recomendación al cliente es decidir por municipio y no por región.

### Calidad en los Sistemas de Información

La autoevaluación contra MoProSoft y CMMI (nivel de madurez estimado: 2, Gestionado) y la retrospectiva PSP salieron de los registros reales, y mostraron lo que falta: los registros de Cristopher están vacíos y no hay datos de E0 ni de E1. La auditoría interna dejó 12 hallazgos (0 críticos), con 4 mayores cerrados. Aprendimos que un criterio de calidad se declara con su resultado aunque no se cumpla: el objetivo de 1 defecto por 100 líneas quedó en 1.33.

### Balance de la etapa

**Lo que funcionó.** Haber guardado Bronce crudo con hash desde E0 volvió a pagar: el procesamiento incremental y el respaldo de capturas se construyeron sobre esos hashes casi sin código nuevo. Y probar con datos frescos encontró un error real (el cambio de columnas del INEGI) que ninguna prueba sintética habría encontrado.

**Lo que cambiaríamos.** Debimos escribir contratos de entrada desde E1: cada fuente tiene una forma esperada y hasta ahora sólo la suponíamos. También conviene que el benchmark corra en el mismo entorno que producción (Linux en Actions); los números de una laptop con otros programas abiertos varían más.

**Lo que aprendimos.** Que "optimizar" no siempre es hacer algo más rápido: en un pipeline semanal, lo que más importa es no repetir trabajo y no caerse cuando una fuente cambia. Y que una mejora se debe reportar con su contexto: la misma optimización da −91 % o −5 % según el escenario.

## 6. Evidencias

- Commits: [524a8b9](https://github.com/ElPvP1x/ProyectoFinal/commit/524a8b9) y [78f5bd4](https://github.com/ElPvP1x/ProyectoFinal/commit/78f5bd4) (etapa), [23b1892](https://github.com/ElPvP1x/ProyectoFinal/commit/23b1892) y [f8ef030](https://github.com/ElPvP1x/ProyectoFinal/commit/f8ef030) (completado después).
- Optimización y dataset: `bench/benchmark.py`, `docs/E3/benchmark.png`, `docs/E3/benchmark_resumen.csv`, `docs/E3/inyeccion_fallas.csv`, `publicacion/`, `docs/E3/datasheet.md`, `src/publicar.py`, `tests/test_e3.py`.
- Multivariado: `laboratorio/E3_multivariado_despachos.ipynb`, `laboratorio/figuras/e3_*.png`, `laboratorio/resultados/e3_*`.
- Calidad: `docs/calidad/modelos-proceso.md`, `docs/calidad/retrospectiva-psp.md`, `docs/calidad/auditoria.md`, `docs/calidad/informe-calidad.md`, `calidad/defectos-yerik.csv`, `calidad/tiempo-yerik.csv`.

## Uso de IA generativa

Herramienta: **Claude Code** (Anthropic), usada como asistente de programación y de redacción.

- **Para qué:** escribir y depurar código (extractores, pipeline, pruebas, notebooks, tablero y Sistema Contable), revisar errores y redactar borradores de esta relatoría a partir del historial de Git y de los registros de `calidad/`.
- **Qué no hizo:** no inventó cifras. Los números salen de las salidas de los notebooks, de `calidad/metricas.json` y de los registros PSP; cuando un texto no coincidía con un número, se corrigió el texto.
- **Responsabilidad:** ambos integrantes deben poder explicar cualquier parte de lo que se entrega.

## Pendiente

- Cristopher: registrar sus tiempos y defectos de E3 en `calidad/tiempo-cristopher.csv` y `calidad/defectos-cristopher.csv`.
- Mejora: correr el benchmark en Actions (Linux) y densidad por habitante con el Censo 2020.
