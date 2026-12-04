---
title: "Reporte técnico ejecutivo — Observatorio Contabilidad y Cumplimiento Fiscal (E4)"
---

# Resumen ejecutivo

**Equipo:** Cristopher Amaro Granero y Yerik Monroy García. **Repositorio:** https://github.com/ElPvP1x/ProyectoFinal (tag `e4`).

El observatorio junta dos cosas que necesita un contador en México: **datos económicos confiables** (tipo de cambio FIX, TIIE, UDIS, INPC e inflación) y **dónde está la infraestructura del sector** (despachos contables, oficinas del SAT, recaudadoras y bancos), alrededor de una herramienta que ya usan: el **Sistema Contable**, un auditor de CFDI 4.0 que lee la descarga masiva del SAT y entrega el total deducible, el IVA acreditable y un Excel depurado.

| Indicador | Valor al 4 de diciembre de 2026 |
|---|---|
| Fuentes automatizadas | 5: Banxico SIE, DENUE del INEGI, OpenStreetMap, geoBoundaries (y el BIE del INEGI, listo pero sin token) |
| Capturas de Bronce con hash SHA-256 | 26 archivos, captura semanal en GitHub Actions (última corrida exitosa: 1-dic-2026) |
| Serie mensual integrada | 190 meses completos (ene-2011 a oct-2026), cada uno rastreable hasta su archivo de Bronce |
| Establecimientos de contabilidad analizados | 16,936 del DENUE en 992 municipios; cobertura de OSM frente al DENUE: 0.52 % |
| Pruebas automáticas | 28 de 28 en el pipeline; 9 de 9 programas de prueba en el Sistema Contable |
| Corridas que terminan mal ante 12 fallas inyectadas | 9 de 12 en E2 → 0 de 12 en E3 |
| Dataset publicado | 3 tablas en CSV y Parquet, CC BY 4.0 y ODbL 1.0, con `datapackage.json` y datasheet |

Este documento permite a un tercero **instalar, operar y mantener** el observatorio (secciones 2 a 7), resume los resultados de cada etapa (sección 8), propone un modelo de negocio con su costo de operación (sección 9) y cierra con la relatoría final de aprendizaje (sección 10).

# 1. Problema, usuario y alcance

**Pregunta detonadora.** ¿Cómo se va a comportar el tipo de cambio USD/MXN y cuánto cambia el total deducible de un contribuyente según el criterio fiscal que use el contador?

**Usuario.** Contadores independientes, despachos pequeños y PyMEs que llevan su propia contabilidad, en especial los que facturan o pagan en dólares. Su trabajo mensual repite el mismo ciclo: bajar del SAT los CFDI de cada cliente, revisar a mano qué se deduce y qué no, convertir divisas y cuadrar contra el portal.

**Qué entrega el observatorio.**

- **Sistema Contable** (carpeta `sistema_contable/`): aplica las reglas fiscales (notas de crédito, PPD y REP, tope de efectivo de $2,000, lista 69-B, restaurantes al 8.5 %, inversiones, cancelados, duplicados), consulta el estatus de cada CFDI en el SAT, guarda las e.firma en una bóveda cifrada y hace el **cierre del mes de todos los clientes en un solo paso**.
- **Pipeline de datos** (carpeta `src/`): captura semanal de fuentes oficiales y abiertas, limpieza con puerta de calidad, integración mensual y análisis geoespacial.
- **Dataset abierto** (carpeta `publicacion/`): las tablas curadas para que cualquiera las reutilice.

**Fuera de alcance.** El tipo de cambio que usa el observatorio es de mercado y de Banxico; **no sustituye al publicado en el DOF** que exige el artículo 20 del CFF para declarar. El sistema tampoco decide lo que requiere criterio humano: si un gasto es estrictamente indispensable, la materialidad de la operación o el prorrateo de IVA con actividades exentas.

# 2. Arquitectura

```
          GitHub Actions (cada lunes, 14:00 UTC)
                          |
Banxico SIE, INEGI BIE,   v
DENUE, OSM, geoBoundaries -> extractor.py / extractor_geo.py
                          |
BRONCE   datos/bronce/<fuente>/<serie>/<fecha>.json|zip
         + manifiesto.csv (bytes y SHA-256)
                          |  capturas.py: última captura válida
                          v
PLATA    plata.py + calidad.py (Pandera) -> datos/cuarentena/
         series limpias, imputación, atípicos, linaje
                          |
                          v
ORO      oro.py (contrato de Oro), geo.py y denue.py (GeoPandas)
         oro_mensual, integrado, geo_entidades, linaje
                          |
                          v
PUBLICACIÓN  publicar.py -> publicacion/ (CSV, Parquet)

Sistema Contable (Flask, local): usa el FIX para convertir divisas
```

**Decisiones de arquitectura.**

| Decisión | Razón |
|---|---|
| Arquitectura medallón (Bronce, Plata, Oro) | Bronce nunca se modifica: si una fuente cambia de formato o se limpia mal, se puede reprocesar todo sin volver a descargar |
| Hash SHA-256 de cada captura en `manifiesto.csv` | Integridad (un archivo alterado detiene el flujo con código 2) y base del linaje y del procesamiento incremental |
| GitHub Actions en lugar de un servidor | Costo cero, historial público de cada corrida y los datos versionados en el mismo repositorio |
| Configuración de fuentes en `config/fuentes.yml` | Agregar o quitar una serie no exige tocar el código |
| Parametrización fiscal en `sistema_contable/config_reglas.json` | Las reglas cambian cada año (UMA, topes); se ajustan sin programar |
| Sistema Contable local, no en la nube | Maneja e.firma y CFDI de terceros: los datos del cliente no salen de la computadora del contador |

# 3. Fuentes, licencias y ética

| Fuente | Qué aporta | Acceso | Licencia y condición |
|---|---|---|---|
| Banxico SIE | FIX (SF43718), INPC (SP1), TIIE 28 días (SF43783), UDIS (SP68257), desde 2010 | API con token gratuito, 1 consulta por serie, pausa de 2 s | Uso libre citando la fuente |
| INEGI BIE | INPC del INEGI para contrastar | API con token; si falta, se omite con aviso | Términos de Libre Uso del INEGI |
| DENUE (INEGI) | Establecimientos SCIAN 541211 y 541219 | Descarga masiva del sector 54, sin token, como máximo cada 90 días | Términos de Libre Uso del INEGI |
| OpenStreetMap (Overpass) | Bancos, oficinas del SAT, recaudadoras, despachos | Una consulta semanal con reintentos de 30 a 240 s | ODbL 1.0 |
| geoBoundaries | Polígonos de las 32 entidades | API pública | CC BY 3.0 IGO |

El análisis completo de términos, robots.txt, sesgos y privacidad está en `docs/etica-datos.md`. Los puntos que un operador debe respetar:

- **Datos personales.** El DENUE trae nombre, teléfono, correo y domicilio de personas físicas. Sólo se leen las columnas de una lista blanca y lo publicado está agregado por municipio y entidad; dos pruebas lo verifican.
- **CFDI y e.firma de clientes.** Nunca se suben al repositorio: el `.gitignore` del Sistema Contable bloquea `*.cer`, `*.key`, `*.enc`, `boveda/`, `perfiles/`, `descargas/`, `cierres/` y `trabajo/`. La e.firma se usa sólo con autorización por escrito del contribuyente.
- **Atribución.** Cada mapa y cada tabla publicada citan sus fuentes; la forma de citar está en `publicacion/LICENCIA.md`.

# 4. Instalación

**Requisitos.** Python 3.12 (el mismo que usa Actions), Git y unos 600 MB libres para el entorno. Un token gratuito de Banxico (https://www.banxico.org.mx/SieAPIRest/service/v1/token) y, opcional, uno del INEGI.

```
git clone https://github.com/ElPvP1x/ProyectoFinal.git
cd ProyectoFinal
python -m venv .venv
.venv\Scripts\activate          # en Linux o macOS: source .venv/bin/activate
pip install -r requirements.txt pytest
python -m pytest -q tests       # 28 pruebas; deben pasar todas (alrededor de 1 minuto)
```

**Activar la captura automática en un repositorio propio (fork).**

1. En *Settings → Secrets and variables → Actions*, crear `BANXICO_TOKEN` (obligatorio) e `INEGI_TOKEN` (opcional).
2. En *Settings → Actions → General*, dar permiso de escritura al workflow (lo necesita para guardar las capturas).
3. En la pestaña *Actions*, abrir **captura-bronce** y pulsar *Run workflow* para la primera corrida. Después corre solo cada lunes.

**Sistema Contable.** En Windows basta con doble clic en `sistema_contable/iniciar.bat`, que crea su entorno, instala `sistema_contable/requirements.txt` y abre http://127.0.0.1:5000. Sólo escucha en la propia computadora.

# 5. Operación del pipeline

## 5.1 Ciclo semanal (automático)

El workflow `.github/workflows/captura.yml` ejecuta, en orden: `extractor.py` (Banxico e INEGI) → `extractor_geo.py` (DENUE, OSM, geoBoundaries; si falla, se usa la captura anterior) → `verificar_bronce.py` (36 meses o más) → `pipeline.py` (Plata, Oro, geo y publicación) → pruebas → commit de `datos/`, mapas y `publicacion/`. Una corrida típica tarda entre 1 y 4.5 minutos.

**Qué revisar cada semana (5 minutos).** Que la corrida esté en verde en *Actions*; que exista un commit "captura bronce AAAA-MM-DD"; y en el registro de la etapa *Bronce a Plata y Oro*, que no aparezcan líneas `AVISO captura descartada` ni `meses fuera del contrato de Oro`.

## 5.2 Comandos manuales

| Tarea | Comando |
|---|---|
| Captura de series | `BANXICO_TOKEN=... INEGI_TOKEN=... python src/extractor.py` |
| Captura geoespacial (sin token) | `python src/extractor_geo.py` |
| Verificar Bronce | `python src/verificar_bronce.py` |
| Bronce → Plata → Oro → publicación | `python src/pipeline.py` |
| Recalcular todo aunque nada haya cambiado | `FORZAR=1 python src/pipeline.py` |
| Rastrear un mes hasta Bronce | `python src/linaje.py 2024-06` |
| Comparativa de rendimiento contra `e2` | `python bench/benchmark.py --datos .` |
| Inyección de fallas | `python bench/inyeccion_fallas.py --datos .` |

**Códigos de salida de `pipeline.py`:** `0` todo bien; `1` puerta de calidad no superada (más de 5 % en cuarentena o menos de 36 meses completos); `2` un archivo de Bronce no coincide con su hash.

## 5.3 Salidas

| Archivo | Para qué sirve |
|---|---|
| `datos/plata/<serie>.csv` | serie diaria validada con `imputado`, banderas de atípicos y linaje |
| `datos/oro/oro_mensual.csv` | tabla mensual reducida, normalizada y discretizada (análisis y pronóstico) |
| `datos/oro/integrado_mensual.csv` | todas las variables mensuales antes de reducir |
| `datos/oro/geo_entidades.csv`, `geo_municipios.csv` | infraestructura del sector por entidad y municipio |
| `datos/oro/linaje.csv` | una fila por mes y serie con los archivos de Bronce que la formaron |
| `datos/cuarentena/*.csv` | todo lo rechazado, con su motivo; nada se pierde en silencio |
| `docs/E2/*.png` | mapas; se redibujan sólo si cambió su tabla |
| `publicacion/` | dataset abierto y `SHA256SUMS` |

## 5.4 Guía de incidentes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `Falta el secreto BANXICO_TOKEN` | Secreto no configurado o vencido | Renovar el token en Banxico y actualizar el secreto |
| `ERROR SF43718 ... serie vacia` | Banxico cambió o retiró el ID | Buscar el ID vigente en el catálogo SIE y corregir `config/fuentes.yml` |
| `AVISO captura descartada: ... (motivo)` | La fuente entregó un archivo dañado; se usó el anterior | Nada urgente; si se repite tres semanas, revisar la fuente |
| `AVISO geo: ...` | Falla de OSM, DENUE o geoBoundaries | Las series siguen; correr `python src/extractor_geo.py` a mano más tarde |
| `meses fuera del contrato de Oro` | Un valor integrado salta más de lo plausible | Revisar `datos/cuarentena/oro_cuarentena.csv`; si el dato es correcto, ajustar el rango en `src/oro.py` |
| Código 2, `DETENIDO por integridad de Bronce` | Alguien editó un archivo de Bronce | Restaurarlo con `git checkout -- datos/bronce/...`; Bronce no se edita nunca |
| Código 1, `PUERTA DE CALIDAD NO SUPERADA` | Captura masivamente inválida | Ver los motivos en `datos/cuarentena/cuarentena.csv` antes de reintentar |
| El push del workflow falla | Commits manuales simultáneos | `git pull --rebase` y relanzar con *Run workflow* |

# 6. Operación del Sistema Contable

**Uso puntual.** En la página principal se arrastran los archivos del SAT (Excel, XML sueltos o el `.zip` de la descarga masiva). El sistema detecta si son Emitidas, Recibidas, Egresos, Pagos o Nóminas, aplica las reglas y muestra el total deducible, los ingresos facturados, el IVA acreditable, lo que no suma y por qué, y las alertas. El Excel depurado trae una hoja por archivo, el resumen general, las notas de crédito, lo no sumado y el detalle completo.

**Cierre del mes en un solo paso** (página `/contribuyentes`):

1. Crear la bóveda una vez con una **frase maestra** (no se guarda; si se pierde, la bóveda no se recupera) y agregar la e.firma de cada cliente. El sistema valida vigencia, RFC, contraseña y que el `.key` corresponda al `.cer`.
2. Abrir la bóveda, elegir el mes y pulsar **Procesar el mes**.
3. Por cada contribuyente, el sistema solicita al SAT los recibidos, la Metadata de recibidos y los emitidos; consulta hasta que estén listos; descarga; procesa y deja `cierres/<mes>/<RFC>_<mes>.xlsx`. Al final se bajan todos los Excel en un ZIP.
4. Si algo se interrumpe, al volver a pulsar con el mismo mes se reutilizan las solicitudes vigentes (`descargas/solicitudes.json`) y no se vuelve a bajar lo descargado.

**Validación antes de usarlo con un cliente real.** `comparar_manual.py` compara factura por factura un mes ya cerrado contra el Excel que el contador hizo a mano y clasifica cada diferencia (error del sistema, regla nueva, error a mano, criterio). Las reglas nuevas se anotan en `plantillas/reglas_contadora.csv` y los tiempos en `plantillas/tiempos.csv`.

**Respaldo.** El archivo cifrado de la bóveda puede vivir en una carpeta sincronizada (`ruta_boveda` en `config_reglas.json`): el cifrado (AES-256-GCM con llave derivada por scrypt) ocurre antes de sincronizar, así que la nube sólo guarda un archivo ilegible.

**Pruebas.** `python pruebas/prueba_*.py` dentro de `sistema_contable/` (9 programas, con CFDI y e.firma sintéticos y un SAT simulado).

# 7. Calidad, linaje y mantenimiento

**Objetivos de calidad y su estado.**

| Objetivo | Medición | Estado |
|---|---|---|
| Cuarentena ≤ 5 % de Bronce | `pipeline.py` falla si se supera | 0 % con datos reales |
| Nada se pierde en silencio | válidos + cuarentena = entrada (`test_nada_se_pierde_en_silencio`) | cumple |
| 100 % de Oro con linaje | `test_cada_registro_de_oro_es_rastreable` | 190 de 190 meses, 32 de 32 entidades |
| Cero datos personales publicados | pruebas de lista blanca del DENUE y del Data Package | cumple |
| Concordancia geográfica ≥ 99 % | entidad del DENUE contra unión espacial | 99.99 % |
| Pruebas al 100 % | cada corrida del workflow | 28 de 28 |

**Mantenimiento programado.**

| Cuándo | Qué |
|---|---|
| Cada semana | Revisar la corrida de Actions (sección 5.1) |
| Cada semestre (mayo y noviembre) | El INEGI publica un DENUE nuevo: revisar que se descargue y que las columnas no hayan cambiado (en nov-2026 pasaron a mayúsculas) |
| Cada enero | Actualizar en `config_reglas.json` la UMA, los topes y el `ejercicio_fiscal`; revisar la lista 69-B |
| Al cambiar el código de una etapa | Correr las pruebas; el incremental recalcula solo, porque la huella incluye el código |
| Cada nueva versión del dataset | Subir la versión en `publicar.py` y crear un Release en GitHub |

# 8. Resultados por etapa

| Etapa | Qué se construyó | Resultado medible |
|---|---|---|
| E0 | Propuesta, Bronce con hash y captura automática en Actions | 4 series de Banxico desde 2010, captura semanal sin intervención |
| E1 | Limpieza (MAR e interpolación lineal), atípicos por consenso (IQR, Z robusto, Isolation Forest), normalización, discretización, puerta Pandera y cuarentena | 14,852 registros, 0 % en cuarentena; 157 días hábiles imputados (3.6 %); 4 variables descartadas por redundancia (\|r\| > 0.99) |
| E2 | Fuente geoespacial (DENUE + OSM + geoBoundaries con GeoPandas), linaje Bronce-Oro, declaración ética | 16,936 despachos en 992 municipios; las 5 primeras entidades concentran 32.1 % de los despachos contra 48.6 % de los bancos; OSM cubre 0.52 % de lo que registra el INEGI |
| E3 | Optimización medida, respaldo de capturas, contrato de Oro, incremental, dataset publicado | Corrida sin datos nuevos −47.6 % de tiempo; memoria de la etapa geo de 175 a 37 MiB (−78.9 %); fallas que terminan mal de 9/12 a 0/12 |
| Sistema Contable (en paralelo) | Reglas de la investigación de nov-2026, estatus en el SAT, bóveda de e.firma, descarga masiva, cierre mensual, comparación contra el trabajo a mano, bases por tasa de IVA | 9 de 9 programas de prueba; estatus del SAT probado contra el servicio real; descarga masiva probada sólo contra un SAT simulado |

![Mapa de establecimientos de contabilidad del DENUE y cobertura de OpenStreetMap por entidad](E2/mapa_despachos_denue.png){width=85%}

![Tiempo y memoria por etapa, antes (e2) y después (e3)](E3/benchmark.png){width=85%}

**Limitaciones conocidas.**

- La **entrevista de campo sigue pendiente**; la pregunta detonadora y los supuestos del modelo de negocio no están validados con un contador.
- La **descarga masiva y el cierre del mes no se han probado contra el SAT real**, porque exige una e.firma verdadera. El primer uso debe ser con un cliente pequeño y un mes.
- El **INPC del INEGI no se captura** porque falta `INEGI_TOKEN`; el código ya lo soporta.
- El benchmark corrió en una laptop con Windows; falta repetirlo en Linux, donde corre producción.
- El tiempo desde cero no mejoró (−2.6 %, dentro del ruido): unos 6 s se van en importar pandas, scikit-learn y GeoPandas.

# 9. Modelo de negocio y sostenibilidad

**Propuesta de valor.** El contador pierde horas cada mes revisando a mano las facturas de cada cliente, y un error (una nota de crédito sumada, un pago en efectivo de más de $2,000, un proveedor en la lista 69-B) se paga en multas o en deducciones rechazadas. El observatorio entrega el cierre del mes de todos los clientes en un paso, con cada rechazo explicado y su fundamento legal, y el contexto económico (tipo de cambio, inflación, tasas) ya limpio.

**Modelo propuesto: núcleo abierto (*open core*).**

| Capa | Para quién | Precio | Por qué |
|---|---|---|---|
| Dataset y pipeline | Cualquiera (estudiantes, periodistas, investigadores) | Gratuito, CC BY 4.0 / ODbL | Da visibilidad y credibilidad; las licencias de OSM e INEGI piden compartirlo así |
| Sistema Contable individual | Contador independiente | Gratuito (código en el repositorio) | Adopción; cada usuario que compara contra su trabajo a mano aporta reglas nuevas |
| Paquete para despachos | Despachos con 10 o más clientes | Suscripción mensual por RFC administrado | Lo que más tiempo ahorra (cierre masivo, bóveda compartida, actualización anual de reglas) escala con el número de clientes |
| Servicios | Despachos y PyMEs | Por proyecto | Instalación, migración de reglas propias del despacho y capacitación |

El precio de la suscripción **no está definido**: es la pregunta 5 de la entrevista pendiente. La hipótesis a probar es que el despacho paga si el sistema le ahorra más horas de las que cuesta; `plantillas/tiempos.csv` existe justamente para medir minutos por cliente a mano contra con el sistema en los primeros pilotos.

**Costo de operación actual.**

| Concepto | Costo |
|---|---|
| GitHub (repositorio público, Actions de 1 a 5 minutos por semana) | $0 |
| APIs de Banxico e INEGI, DENUE, OSM, geoBoundaries | $0 (tokens gratuitos) |
| Servidor | No hay: el Sistema Contable corre en la computadora del usuario |
| Mantenimiento | Unas 2 horas al mes (revisión semanal) más 1 día al año (reglas fiscales nuevas) |

**Riesgos de sostenibilidad y mitigación.**

| Riesgo | Mitigación |
|---|---|
| El SAT cambia el servicio de descarga masiva o el formato del CFDI | Reglas en `config_reglas.json`, pruebas con SAT simulado y lectura por alias de columnas; prioridad de mantenimiento |
| Una fuente abierta cambia de formato (ya pasó con el DENUE en nov-2026) | Contratos por fuente, respaldo con la captura anterior y aviso en el registro |
| Responsabilidad por un cálculo fiscal erróneo | El sistema explica cada rechazo y no sustituye el criterio del contador; aviso del tipo de cambio DOF en el dashboard |
| Fuga de e.firma | Bóveda cifrada local, cierre por inactividad, bitácora de uso y rutas que sólo aceptan peticiones locales |
| Dependencia de dos personas | Este reporte, las fichas por etapa y las pruebas permiten que un tercero lo opere |

**Siguientes pasos para validar el negocio.** (1) Hacer la entrevista con un contador; (2) correr un mes cerrado de un cliente real con `comparar_manual.py` y medir tiempos; (3) probar la descarga masiva con una e.firma real y un mes pequeño; (4) con esos datos, fijar el precio por RFC.

# 10. Relatoría final de aprendizaje

**Lo técnico.** Guardar Bronce crudo con hash desde la primera semana fue la decisión que más pagó: el linaje (E2), el procesamiento incremental y el respaldo de capturas (E3) se construyeron sobre esos hashes casi sin código nuevo. Aprendimos a **perfilar antes de optimizar**: suponíamos que Plata (Isolation Forest, Pandera) era lo lento y el perfil mostró que el costo estaba en la etapa geo y en importar bibliotecas. Y que una mejora se reporta con su contexto: la misma optimización dio −91 % o −5 % según el escenario.

**Los datos reales enseñan lo que las pruebas sintéticas no.** El cambio de columnas del DENUE a mayúsculas, la clave equivocada de la Ciudad de México en geoBoundaries o un INPC mal capturado pero dentro de rango sólo aparecieron al trabajar con descargas reales y al cruzar fuentes. Por eso cada fuente terminó con un contrato, y Oro con el suyo además de la puerta de Plata.

**Elegir fuentes por representatividad, no por comodidad.** Empezamos con OpenStreetMap porque no pide token; al medirlo contra el DENUE cubría el 0.52 % de los despachos. La pregunta correcta era qué tan bien representa la fuente al sector.

**Ética no es un apartado al final.** El DENUE es público, pero trae datos de personas físicas; el Sistema Contable maneja e.firma con el mismo valor que una firma autógrafa. Decidimos qué columnas leer antes de abrir el archivo, qué nunca se sube al repositorio y que la bóveda se cifre en la computadora del usuario.

**Proceso.** El registro PSP (`calidad/`) mostró que 10 de los 18 defectos registrados nacieron en diseño y no en codificación: supuestos equivocados sobre las fuentes (un servidor saturado, una etiqueta de OSM ambigua, un formato que cambió) más que errores de programación. Casi todos se atraparon en pruebas o en revisión, antes de llegar a Oro. Lo que haríamos distinto: escribir contratos de entrada desde E1, medir la cobertura de una fuente antes de adoptarla, hacer la entrevista de campo antes de construir y repartir de forma más pareja el registro del PSP entre los dos integrantes.

**Qué nos llevamos.** Un pipeline de datos no se termina cuando corre una vez, sino cuando sigue corriendo solo, avisa cuando algo cambia y otra persona puede operarlo leyendo un documento. Ese fue el objetivo de este reporte.

# Anexo: estructura del repositorio

| Ruta | Contenido |
|---|---|
| `.github/workflows/captura.yml` | captura y procesamiento semanal |
| `config/fuentes.yml` | fuentes, series y filtros |
| `src/` | extractores, `plata`, `calidad`, `oro`, `geo`, `denue`, `linaje`, `capturas`, `incremental`, `publicar`, `pipeline` |
| `datos/bronce/`, `plata/`, `oro/`, `cuarentena/` | capas de datos |
| `publicacion/` | dataset abierto, licencias y `datapackage.json` |
| `bench/` | benchmark e inyección de fallas |
| `tests/` | 28 pruebas del pipeline |
| `sistema_contable/` | auditor de CFDI, bóveda, descarga del SAT, cierre mensual y sus pruebas |
| `calidad/` | registros PSP de tiempo y defectos |
| `docs/E0` a `docs/E3`, `docs/relatoria-E*.md`, `docs/etica-datos.md` | fichas, relatorías, datasheet y ética |
