# Retrospectiva PSP

Equipo: Cristopher Amaro Granero y Yerik Monroy García · Calidad, unidad 4 (tema 4.5)

Fuente: `calidad/tiempo-*.csv` y `calidad/defectos-*.csv`, procesados por `calidad/evaluar.py`.

## 0. Qué datos hay (y cuáles no)

| Integrante | Registros de tiempo | Registros de defectos | Entregas cubiertas |
|---|---|---|---|
| Yerik Monroy García | 16 | 18 | E2 y E3 |
| Cristopher Amaro Granero | 0 | 0 | ninguna |

Se informa tal cual, sin rellenar. Hay cuatro límites:

- No hay registros de **E0 ni de E1**: los archivos se crearon en E0, pero se empezaron a llenar en E2.
- **Ningún registro tiene estimación**, así que no se puede medir la exactitud de las estimaciones de tiempo, que es la primera métrica que pide la retrospectiva.
- **Los registros de Cristopher están vacíos**, así que no hay retrospectiva de equipo (TSP), solo personal.
- **El tiempo de revisión no se registró como fase propia** en E2, aunque en esa fase se encontraron 6 defectos. La productividad de la revisión (defectos por hora) no se puede calcular.

Todo eso es el hallazgo principal de esta retrospectiva (ver AI-06 en [auditoria.md](auditoria.md)).

## 1. Tiempo por fase y entrega (Yerik, minutos netos)

| Entrega | Planeación | Diseño | Codificación | Pruebas | Postmortem | Total |
|---|---|---|---|---|---|---|
| E2 | 30 | 20 | 175 | 60 | 50 | **335** |
| E3 | 10 | 7 | 22 | 8 | 8 | **55** |

- **En E2, la codificación se llevó el 52 % del tiempo y el diseño solo el 6 %.** Esa proporción explica la siguiente sección: casi la mitad de los defectos nacieron en diseño.
- **El tiempo de E3 (55 min) no representa el esfuerzo real.** Ahí se usó intensivamente un asistente de IA para codificar, y el registro solo capturó la supervisión y revisión del integrante. PSP no tiene una fase para eso; conviene registrarla aparte ("asistida") para no distorsionar la productividad.

## 2. Defectos inyectados y eliminados por fase

| Entrega | Inyectados en Planeación | Inyectados en Diseño | Inyectados en Codificación | Eliminados en Revisión | Eliminados en Compilación | Eliminados en Pruebas | Total |
|---|---|---|---|---|---|---|---|
| E2 | 0 | 5 | 6 | 6 | 0 | 5 | 11 |
| E3 | 1 | 4 | 2 | 3 | 1 | 3 | 7 |
| **Total** | **1** | **9** | **8** | **9** | **1** | **8** | **18** |

**Tipos más frecuentes:** datos (3), función (3), interfaz (2), lógica (2), medición (2), presentación (2) y sintaxis (2).

**Patrón: los defectos caros vienen de supuestos sobre fuentes externas.** Ejemplos:

- Overpass respondía 502 y no había reintento (E2-01).
- `government=tax` clasificaba recaudadoras municipales como oficinas del SAT (E2-02).
- geoBoundaries asigna MX-MEX a la Ciudad de México (E2-10).
- El INEGI cambió las columnas del DENUE a mayúsculas (E3-01).

Todos son defectos de *diseño de interfaz con una fuente*, no de código.

## 3. Rendimiento de las revisiones

| Métrica | Valor | Lectura |
|---|---|---|
| Rendimiento (*yield*) antes de pruebas: defectos eliminados antes de la primera prueba / total | 10 de 18 = **55.6 %** | Un poco más de la mitad se atrapa revisando. PSP considera bueno un rendimiento de 70 % o más |
| Costo medio de corrección, defectos hallados en revisión | 13.3 min | Más alto que en pruebas, lo contrario de lo esperado: los defectos de diseño (los más caros) se encontraron en revisión, y los de sintaxis y función (baratos) en pruebas |
| Costo medio de corrección, defectos hallados en pruebas | 10.0 min | — |
| Costo medio de corrección por entrega | E2: 12.7 min · E3: 8.9 min | Bajó 30 % de E2 a E3 |
| Densidad de defectos | 1.33 por 100 líneas de `src/` | Arriba de la meta del E0 (≤ 1) |

## 4. Cómo cambió de E2 a E3

- **Mejoró el costo medio por defecto** (de 12.7 a 8.9 min). La causa: las pruebas de contrato agregadas en E3 atrapan los cambios de las fuentes en cuanto ocurren.
- **Subió la proporción de defectos de diseño** (de 5 en 11 a 4 en 7). Los defectos de codificación bajaron, pero los de diseño no.
- **No se puede decir si mejoró la productividad.** Las horas de E3 no son comparables (sección 1).

## 5. Acciones para el siguiente ciclo

1. **Cada sesión se registra, por los dos.** Los registros de Cristopher se empiezan en la siguiente sesión de trabajo. El Quality Lead no etiqueta una entrega sin registros de ambos.
2. **Agregar la columna `minutos_estimados`** al registro de tiempo, para medir la exactitud de las estimaciones a partir de la siguiente entrega.
3. **Registrar la revisión como fase propia**, para poder calcular defectos por hora de revisión.
4. **Agregar al plan SQA una revisión de diseño de interfaces con fuentes externas** antes de codificar: qué pasa si la fuente responde error, viene vacía, cambia columnas o cambia códigos. Ataca el 50 % de los defectos (los de diseño) y apunta a subir el rendimiento de 56 % a 70 %.
5. **Registrar el trabajo asistido por IA como fase separada**, para que las métricas de productividad no se distorsionen.
