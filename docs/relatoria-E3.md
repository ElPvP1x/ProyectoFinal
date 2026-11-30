# Relatoría de etapa — E3

**Observatorio Contabilidad y Cumplimiento Fiscal** · Cristopher Amaro Granero y Yerik Monroy García

## 1. Qué se pidió

Optimizar formalmente el pipeline con mejoras medibles (tiempo, memoria y errores, antes contra después) y publicar el dataset curado con licencia abierta y su ficha técnica para terceros.

## 2. Qué se hizo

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

## 3. Decisiones y su razón

1. **Perfilar primero.** La intuición decía que Plata (Isolation Forest, Pandera) era lo lento. El perfil mostró otra cosa: Plata tarda alrededor de un segundo, la etapa geo cinco, y casi la mitad del tiempo total se va en importar bibliotecas. Optimizar Plata habría sido trabajo sin efecto.
2. **Medir contra el tag e2, no contra una versión inventada.** La línea base es el código entregado en E2, extraído con `git archive`. Sólo se le aplicó un parche de una línea (columnas del DENUE en mayúsculas) porque sin él no termina; el parche está en el código del benchmark.
3. **Reportar el tiempo desde cero aunque casi no mejore.** Desde cero, el tiempo quedó igual (−2.6 %, dentro del ruido). La ganancia está en las corridas sin datos nuevos (−48 % total, −91 % en geo) y en memoria (−22 % del proceso, −79 % en geo). Preferimos decirlo así que elegir sólo la cifra favorable.
4. **Incremental por huella y no por fecha.** Comparar fechas de archivos falla en GitHub Actions, donde cada corrida es un checkout nuevo. La huella usa los hashes que ya guardábamos desde E0, y el código de la etapa: si cambia el código, se recalcula aunque los datos sean los mismos.
5. **Respaldo sí, pero no ante un archivo alterado.** Si una captura llega dañada desde la fuente, usar la anterior es razonable y queda el aviso. Si un archivo cambió después de capturarse, alguien lo editó: ahí no hay respaldo, el pipeline se detiene con un mensaje claro.
6. **Contrato de Oro además de la puerta de Plata.** La puerta de Plata revisa cada dato contra un rango amplio por serie. Un INPC mal capturado pero dentro de ese rango pasaba y deformaba la inflación de 13 meses. Revisar los valores ya integrados (saltos mensuales, inflación plausible) atrapa ese caso.
7. **Dos licencias.** Lo que viene de Banxico y del INEGI se publica con CC BY 4.0, que pide lo mismo que sus términos: citar la fuente. La tabla por entidad lleva conteos de OpenStreetMap y la ODbL exige compartir lo derivado con la misma licencia, así que va con ODbL 1.0.
8. **Data Package además del datasheet.** El datasheet es para personas; `datapackage.json` es para programas: tipos, clave primaria, licencias y fuentes de cada tabla. Una prueba verifica que describe exactamente lo publicado.
9. **Publicar agregados, no establecimientos.** El DENUE por establecimiento ya existe en el INEGI; publicarlo de nuevo no agrega valor y sí expone a personas físicas. Se publica por municipio y por entidad.

## 4. Resultados

- Tiempo: igual desde cero (13.6 s contra 13.2 s); 7.1 s cuando los insumos no cambiaron (−47.6 %); etapa geo de 5.2 s a 0.5 s.
- Memoria: pico del proceso de 404 a 316 MiB (−21.8 %); etapa geo de 175 a 37 MiB (−78.9 %).
- Errores: 9 de 12 fallas inyectadas terminaban en caída o error silencioso con el código de E2; con el de E3, 0 de 12.
- Dataset: 3 tablas en CSV y Parquet con su `datapackage.json`, licencias y hashes; 190 meses en la tabla mensual.
- Pruebas: 28 de 28.

## 5. Defectos detectados durante la etapa

También están en `calidad/defectos-yerik.csv`.

| # | Defecto | Cómo se detectó | Corrección |
|---|---|---|---|
| 1 | El INEGI publicó el DENUE del 20-nov-2026 con columnas en MAYÚSCULAS y `denue.leer` se caía | Perfilado con la descarga nueva | Columnas sin distinguir mayúsculas y contrato con mensaje claro |
| 2 | `verificar_bronce.py` leía siempre la última captura: un JSON cortado detenía el workflow antes del pipeline | Revisión del workflow | Usa la misma captura que elige Plata |
| 3 | El contrato de Oro marcaba los 12 meses de 2010 como "inflación implausible" porque la inflación es NaN | Primera corrida con el contrato | Los NaN no cuentan como falla |
| 4 | El `main` remoto y el local divergieron (captura del 24-nov y Sistema Contable contra los commits de E2) | `git status` al iniciar | Merge; manifiesto unido y capas regeneradas |
| 5 | La primera repetición del benchmark incluía la compilación de `.pyc` y salía más lenta | Comparar repeticiones | Corrida de calentamiento que no se mide |
| 6 | La inyección de fallas comparaba sólo las columnas de `oro_mensual.csv` y no veía que se perdían las UDIS | Revisión de un resultado "contenida" sospechoso | Se compara `integrado_mensual.csv` con todas las series |
| 7 | Un salto de línea dentro de un f-string se rompió al escribir la prueba desde la terminal | Error de sintaxis de pytest | Se corrigió en el archivo |

## 6. Reflexión

**Lo que funcionó.** Haber guardado Bronce crudo con hash desde E0 volvió a pagar: el procesamiento incremental y el respaldo de capturas se construyeron sobre esos hashes casi sin código nuevo. Y probar con datos frescos encontró un error real (el cambio de columnas del INEGI) que ninguna prueba sintética habría encontrado.

**Lo que cambiaríamos.** Debimos escribir contratos de entrada desde E1: cada fuente tiene una forma esperada y hasta ahora sólo la suponíamos. También conviene que el benchmark corra en el mismo entorno que producción (Linux en Actions); los números de una laptop con otros programas abiertos varían más.

**Lo que aprendimos.** Que "optimizar" no siempre es hacer algo más rápido: en un pipeline semanal, lo que más importa es no repetir trabajo y no caerse cuando una fuente cambia. Y que una mejora se debe reportar con su contexto: la misma optimización da −91 % o −5 % según el escenario.

## 7. Pendiente

- Cristopher: registrar sus tiempos y defectos de E3 en `calidad/tiempo-cristopher.csv` y `calidad/defectos-cristopher.csv`.
- Anotar en `docs/E3/ENTREGA.md` el enlace a la corrida de Actions que genere la publicación con el DENUE.
- Mejora: correr el benchmark en Actions (Linux) y densidad por habitante con el Censo 2020.
