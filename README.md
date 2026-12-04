# Observatorio Contabilidad y Cumplimiento Fiscal (México)

Proyecto integrador. Equipo: Cristopher Amaro Granero y Yerik Monroy García.

El observatorio se construye alrededor del **Sistema Contable (Auditor de CFDI 4.0)**, una herramienta web local en Python/Flask que lee descargas masivas del SAT (Excel o XML), aplica las reglas fiscales y entrega los montos auditados.

- **Capa Bronce:** datos económicos crudos (tipo de cambio, inflación, tasas) que afectan el trabajo del contador. Se capturan solos con GitHub Actions.
- **Sistema Contable:** carpeta `sistema_contable/` (código, reglas fiscales y pruebas). Se arranca con `python app.py` dentro de esa carpeta. Los datos reales de clientes no se suben (ver su `.gitignore`).
- **Cancelaciones, e.firma y descarga del SAT:** el Sistema Contable consulta en línea si cada CFDI sigue vigente o se canceló, guarda las e.firma de los contribuyentes en una **bóveda cifrada** y descarga los CFDI con el servicio de Descarga Masiva del SAT. Se usa desde `/contribuyentes`; detalles y advertencias en `sistema_contable/README.md` y `docs/etica-datos.md`.
- **Capas Plata y Oro (E1):** limpieza, puerta de calidad con cuarentena e integración mensual. Se ejecutan solas después de cada captura.
- **Fuente geoespacial (E2):** establecimientos de contabilidad del DENUE (INEGI) y bancos, oficinas del SAT y recaudadoras de OpenStreetMap, cruzados con las 32 entidades (geoBoundaries / INEGI) usando GeoPandas. Mapas en `docs/E2/`.
- **Linaje (E2):** cada registro de Oro apunta a su archivo de Bronce, su hash y su fecha de ingesta (`datos/oro/linaje.csv`).
- **Optimización (E3):** respaldo automático cuando una captura llega dañada, contrato de Oro, procesamiento incremental y lectura del DENUE por bloques. La comparativa antes / después está en `docs/E3/ENTREGA.md` y se reproduce con `bench/`.
- **Dataset publicado (E3):** carpeta `publicacion/` (CSV y Parquet, CC BY 4.0 y ODbL 1.0) con su ficha técnica en `docs/E3/datasheet.md`.
- **Reporte técnico final (E4):** `docs/reporte-final.pdf` (fuente en `docs/reporte-final.md`): instalación, operación, guía de incidentes, modelo de negocio y relatoría final.
- **Documentación técnica (E4):** `docs/documentacion-tecnica.pdf` (fuente en `docs/E4/`, con capturas del sistema): arquitectura, capas de datos, instalación, operación, manual del Sistema Contable y mantenimiento. Ficha de entrega en `docs/E4/ENTREGA.md`.
- **Documentos:** `docs/E0/` (propuesta), `docs/E1/` (cuaderno y ficha), `docs/E2/` (ficha y mapas), `docs/E3/` (ficha, datasheet y benchmark), `docs/etica-datos.md` y las relatorías `docs/relatoria-E1.md` a `docs/relatoria-E3.md`.

Ejecutar la captura: `BANXICO_TOKEN=... INEGI_TOKEN=... python src/extractor.py`
Revisar que haya 36 o más periodos: `python src/verificar_bronce.py`
Captura geoespacial, DENUE, OSM y geoBoundaries (sin token): `python src/extractor_geo.py`
Bronce a Plata y Oro: `python src/pipeline.py` · Pruebas: `python -m pytest -q tests`
Rastrear un mes de Oro hasta Bronce: `python src/linaje.py 2024-06`
Comparativa antes / después: `python bench/benchmark.py --datos .` · Inyección de fallas: `python bench/inyeccion_fallas.py --datos .`

Fuentes citadas: Banco de México (SIE), INEGI (BIE y DENUE), © colaboradores de OpenStreetMap (ODbL) y geoBoundaries (CC BY 3.0 IGO).
