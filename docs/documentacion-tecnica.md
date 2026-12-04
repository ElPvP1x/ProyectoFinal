---
title: "Documentación técnica — Observatorio Contabilidad y Cumplimiento Fiscal"
---

**Equipo:** Cristopher Amaro Granero y Yerik Monroy García. **Repositorio:** https://github.com/ElPvP1x/ProyectoFinal (tag `e4`).

Este documento explica cómo instalar, operar y mantener el observatorio sin ayuda de sus autores: la arquitectura, las fuentes y sus condiciones de uso, la instalación, la operación del pipeline y del Sistema Contable, la respuesta ante incidentes y el mantenimiento. Los resultados, el modelo de negocio y la relatoría están en `docs/reporte-final.pdf`.

# 1. Arquitectura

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

# 2. Fuentes, licencias y ética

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

# 3. Instalación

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

# 4. Operación del pipeline

## 4.1 Ciclo semanal (automático)

El workflow `.github/workflows/captura.yml` ejecuta, en orden: `extractor.py` (Banxico e INEGI) → `extractor_geo.py` (DENUE, OSM, geoBoundaries; si falla, se usa la captura anterior) → `verificar_bronce.py` (36 meses o más) → `pipeline.py` (Plata, Oro, geo y publicación) → pruebas → commit de `datos/`, mapas y `publicacion/`. Una corrida típica tarda entre 1 y 4.5 minutos.

**Qué revisar cada semana (5 minutos).** Que la corrida esté en verde en *Actions*; que exista un commit "captura bronce AAAA-MM-DD"; y en el registro de la etapa *Bronce a Plata y Oro*, que no aparezcan líneas `AVISO captura descartada` ni `meses fuera del contrato de Oro`.

## 4.2 Comandos manuales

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

## 4.3 Salidas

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

## 4.4 Guía de incidentes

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

# 5. Operación del Sistema Contable

**Uso puntual.** En la página principal se arrastran los archivos del SAT (Excel, XML sueltos o el `.zip` de la descarga masiva). El sistema detecta si son Emitidas, Recibidas, Egresos, Pagos o Nóminas, aplica las reglas y muestra el total deducible, los ingresos facturados, el IVA acreditable, lo que no suma y por qué, y las alertas. El Excel depurado trae una hoja por archivo, el resumen general, las notas de crédito, lo no sumado y el detalle completo.

**Cierre del mes en un solo paso** (página `/contribuyentes`):

1. Crear la bóveda una vez con una **frase maestra** (no se guarda; si se pierde, la bóveda no se recupera) y agregar la e.firma de cada cliente. El sistema valida vigencia, RFC, contraseña y que el `.key` corresponda al `.cer`.
2. Abrir la bóveda, elegir el mes y pulsar **Procesar el mes**.
3. Por cada contribuyente, el sistema solicita al SAT los recibidos, la Metadata de recibidos y los emitidos; consulta hasta que estén listos; descarga; procesa y deja `cierres/<mes>/<RFC>_<mes>.xlsx`. Al final se bajan todos los Excel en un ZIP.
4. Si algo se interrumpe, al volver a pulsar con el mismo mes se reutilizan las solicitudes vigentes (`descargas/solicitudes.json`) y no se vuelve a bajar lo descargado.

**Validación antes de usarlo con un cliente real.** `comparar_manual.py` compara factura por factura un mes ya cerrado contra el Excel que el contador hizo a mano y clasifica cada diferencia (error del sistema, regla nueva, error a mano, criterio). Las reglas nuevas se anotan en `plantillas/reglas_contadora.csv` y los tiempos en `plantillas/tiempos.csv`.

**Respaldo.** El archivo cifrado de la bóveda puede vivir en una carpeta sincronizada (`ruta_boveda` en `config_reglas.json`): el cifrado (AES-256-GCM con llave derivada por scrypt) ocurre antes de sincronizar, así que la nube sólo guarda un archivo ilegible.

**Pruebas.** `python pruebas/prueba_*.py` dentro de `sistema_contable/` (9 programas, con CFDI y e.firma sintéticos y un SAT simulado).

# 6. Calidad, linaje y mantenimiento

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
| Cada semana | Revisar la corrida de Actions (sección 4.1) |
| Cada semestre (mayo y noviembre) | El INEGI publica un DENUE nuevo: revisar que se descargue y que las columnas no hayan cambiado (en nov-2026 pasaron a mayúsculas) |
| Cada enero | Actualizar en `config_reglas.json` la UMA, los topes y el `ejercicio_fiscal`; revisar la lista 69-B |
| Al cambiar el código de una etapa | Correr las pruebas; el incremental recalcula solo, porque la huella incluye el código |
| Cada nueva versión del dataset | Subir la versión en `publicar.py` y crear un Release en GitHub |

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
