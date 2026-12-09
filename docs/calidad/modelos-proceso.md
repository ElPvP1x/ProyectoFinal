# Nuestro proceso frente a los modelos de calidad

Equipo: Cristopher Amaro Granero y Yerik Monroy García · Calidad, unidad 4 (temas 4.3 a 4.7)

## 1. Autoevaluación contra MoProSoft (NMX-I-059/02-NYCE)

MoProSoft organiza los procesos de una empresa de software en tres categorías: Alta Dirección, Gerencia y Operación. Cada proceso se evalúa con niveles de capacidad del 0 al 5 (EvalProSoft, basada en ISO/IEC 15504). Un equipo de dos personas no tiene alta dirección, así que se evalúan los procesos que sí aplican.

| Categoría | Proceso | Qué hacemos | Evidencia | Nivel | Qué falta para subir |
|---|---|---|---|---|---|
| Operación | **Desarrollo y Mantenimiento de Software (DMS)** | Ciclo por entregas (E0 a E4) con requerimientos, diseño por capas, código, pruebas automáticas, revisión y etiqueta | `docs/E*/`, `tests/`, etiquetas e0…e4 | **2: Gestionado** | Medir de forma sistemática y comparar entre entregas (nivel 3: proceso establecido y estandarizado) |
| Operación | **Administración de Proyectos Específicos (APE)** | Cronograma del proyecto integrador; ficha de entrega por etapa; registro de tiempo | `docs/E*/ENTREGA.md`, `calidad/tiempo-*.csv` | **1: Realizado** | Plan con estimaciones de esfuerzo y seguimiento planeado contra real (no hay estimaciones registradas) |
| Gerencia | **Gestión de Procesos (GPR)** | Plan SQA con estándares, métricas y revisiones | `docs/calidad/plan-sqa.md` | **1: Realizado** | Que el plan se revise y ajuste con los datos de cada entrega |
| Gerencia | **Gestión de Recursos: Bienes, Servicios e Infraestructura** | GitHub, Actions, fuentes gratuitas, costo $0 | README, workflows | **2: Gestionado** | Inventario y costos de operación documentados (se hace en el modelo de negocio) |
| Gerencia | **Conocimiento de la Organización** | Repositorio como base de conocimiento: relatorías, datasheet, documentación técnica | `docs/` | **2: Gestionado** | Lecciones aprendidas indexadas y reutilizadas en el siguiente proyecto |
| Alta Dirección | Gestión de Negocio | Modelo de negocio en el reporte final | `docs/reporte-final.md` | **1: Realizado** | Validarlo con un cliente real (entrevista pendiente) |

## 2. Áreas de práctica de CMMI (v2.0/v3.0) que aplican a un equipo de datos

| Área de práctica | Nivel alcanzado | Evidencia | Brecha concreta |
|---|---|---|---|
| Desarrollo y gestión de requisitos (RDM) | 2 | `requerimientos.md` con verificación por requerimiento | Matriz de trazabilidad requerimiento ↔ prueba ↔ commit mantenida automáticamente |
| Aseguramiento de calidad de proceso (PQA) | 2 | Plan SQA, Quality Lead rotativo, lista de comprobación | Evidencia de que la lista se aplicó en cada entrega (hoy solo hay defectos con fase "Revision") |
| Verificación y validación (VV) | 3 | 41 pruebas, CI, inyección de fallas, validación estadística de supuestos | Validación con el usuario final (entrevista y prueba de usabilidad) |
| Revisión entre pares (PR) | 1 | Revisiones internas | Revisión por otro equipo (la auditoría cruzada no ocurrió) |
| Gestión de configuración (CM) | 3 | Git, etiquetas por entrega, bronce inmutable con SHA-256, respaldo probado | — |
| Planeación (PLAN) y Monitoreo y control (MC) | 1 | Cronograma externo y registro de tiempo de un integrante | Estimaciones y seguimiento planeado contra real |
| Gestión de riesgos y oportunidades (RSK) | 2 | Matriz de riesgos del plan SQA; riesgos materializados y atendidos (cambio del DENUE) | Revisión periódica de la matriz |
| Medición y desempeño (MPM) | 2 | `calidad/medir.py` y `calidad/evaluar.py`; métricas en el repositorio | Tendencias de las métricas entre entregas |
| Análisis causal y resolución (CAR) | 2 | Cada defecto que llegó a una entrega se volvió una prueba | Análisis de causa raíz sistemático por tipo de defecto |

**Nivel de madurez estimado: 2 (Gestionado).** El trabajo se planea por entregas, se controla con versiones y se verifica con pruebas, pero la planeación y el seguimiento con estimaciones no están establecidos. La brecha más clara para el nivel 3 es **Planeación y Monitoreo**: sin estimaciones no hay contra qué comparar el tiempo real.

## 3. Tabla comparativa de modelos

| Aspecto | ISO 9001:2015 | MoProSoft (NMX-I-059-NYCE) | SPICE (ISO/IEC 15504 → ISO/IEC 33000) | CMMI (v2.0/v3.0) | PSP/TSP |
|---|---|---|---|---|---|
| Origen | ISO, internacional | Secretaría de Economía, México (2005) | ISO/IEC | SEI (Carnegie Mellon); hoy ISACA | Watts Humphrey, SEI |
| Ámbito | Cualquier organización | Pequeñas y medianas empresas de software | Evaluación de procesos de cualquier dominio | Organizaciones de desarrollo y servicios | El individuo (PSP) y el equipo (TSP) |
| Qué evalúa | El sistema de gestión de calidad | 9 procesos en 3 categorías | Capacidad de cada proceso | Madurez de la organización por áreas de práctica | Desempeño personal: tiempo, tamaño y defectos |
| Escala | Certificación sí/no | Capacidad 0 a 5 por proceso | Capacidad 0 a 5 por proceso | Madurez 1 a 5 (o capacidad por área) | Métricas personales (sin niveles) |
| Costo y esfuerzo | Medio a alto | Bajo (pensado para PyMEs) | Medio | Alto | Bajo (disciplina individual) |
| Aplicación en este proyecto | Enfoque a procesos y riesgos en el plan SQA | Autoevaluación de la sección 1 | Base de la escala de capacidad de MoProSoft | Autoevaluación de la sección 2 | Registros individuales y retrospectiva ([retrospectiva-psp.md](retrospectiva-psp.md)) |

**Cuál conviene a un equipo como el nuestro:**

- **PSP/TSP** para la disciplina diaria: cuesta minutos por sesión y genera los datos que todos los demás modelos piden.
- **MoProSoft** si el observatorio se convierte en empresa: es mexicano, está pensado para PyMEs y es la base de la certificación que piden programas como PROSOFT.
- **CMMI e ISO 9001** solo tendrían sentido con un equipo más grande y clientes que los exijan.
