# Auditoría del Sistema Contable, versión e4

Fecha: 9 de diciembre de 2026 · Observatorio Contabilidad y Cumplimiento Fiscal · Entrega e4 (commit `883b61e`).

**Qué es este documento.** Es una auditoría interna, hecha con apoyo de Claude, con el mismo método que usó Hadas en su registro de auditoría cruzada: XML sintéticos en moneda nacional, sin credenciales fiscales y sin consultas al SAT. **No sustituye la auditoría de otro equipo.** Los casos se reproducen con `python calidad/auditoria_xml.py`.

## 1. Resultado resumido

| Clase | Casos | Resultado |
|---|---|---|
| Conforme | 9 | Duplicados, XML mal formado, regla de efectivo, receptor ajeno, fecha fuera del ejercicio, moneda extranjera, entidades externas XML, rutas `../` en el ZIP, UUID repetido en mayúsculas y minúsculas |
| Mayor | 2 | Factura sin UUID dentro del deducible; Total o IVA que no cuadran con el subtotal |
| Menor | 2 | UUID con formato inválido; falta la columna «Archivo XML» en el Excel |
| Crítico | 0 | — |

## 2. Hallazgos

**Mayor · AS-01 · Identificador ausente.** Al quitar el UUID de un XML, esa fila entró al total deducible sin ninguna alerta. Con una factura de $1,000 + IVA y otra válida de $500 + IVA, el deducible fue **$1,740** y debía ser **$580** si se separa la fila sin identificar. Coincide con el hallazgo que Hadas reportó sobre el commit `883b61e`: queda **confirmado**.
- Recomendación: separar las filas sin UUID del total y listarlas en «No sumados» con el motivo «sin UUID» y el archivo que las originó.
- Dónde: la llave de duplicados deja pasar las filas sin UUID (`procesador_cfdi.py`, bloque de duplicados de `procesar_archivos`).

**Mayor · AS-02 · No se comprueba la aritmética del CFDI.** El sistema toma el `Total` y el IVA tal como vienen en el XML.
- Con `Total="9999"` en una factura de subtotal 1,000 + IVA 160, el deducible fue **$10,579** en lugar de $1,740, sin alerta.
- Con IVA declarado de $500 sobre un subtotal de $1,000, el IVA acreditable reportado fue **$500** y el 16 % sería $160, también sin alerta.
- Recomendación: marcar con alerta, y no sumar, el CFDI cuyo `Total` difiere de `Subtotal − Descuento + Traslados − Retenciones` más de $0.01, o cuyo IVA no corresponde a la tasa declarada.

**Menor · AS-03 · UUID con formato inválido.** Un CFDI con `UUID="NO-ES-UN-UUID"` entró como gasto deducible. Recomendación: validar el formato de 36 caracteres (8-4-4-4-12 hexadecimal) y tratar los inválidos como los que no tienen UUID (AS-01).

**Menor · AS-04 · Trazabilidad en Excel.** La hoja «Detalle Completo» exporta `UUID` y `Archivo Origen` (nombre del ZIP), pero no el nombre del XML dentro del ZIP. Coincide con el hallazgo de Hadas: **confirmado**. Recomendación: agregar la columna «Archivo XML».

## 3. Casos conformes (evidencia)

| Caso | Entrada sintética | Resultado |
|---|---|---|
| A | Factura, su copia exacta y un XML mal formado en el mismo ZIP | Una sola fila, $1,160 de deducible, avisos de la copia eliminada y del archivo ignorado |
| C | Pago en efectivo de $2,500 | Rechazado por la regla 1, deducible $0 |
| D | Receptor distinto del contribuyente | Rechazado, no suma |
| E | Fecha de 2024 con ejercicio 2026 | Rechazado, no suma |
| G | 100 USD a tipo de cambio 18.50 | $2,146, igual al cálculo manual con IVA |
| H | DOCTYPE con entidad externa que apunta a un archivo local | No se leyó el archivo; el XML se ignoró |
| I | Entrada del ZIP con ruta `../../` | No escribió fuera de la carpeta |
| K | Mismo UUID en minúsculas y mayúsculas | Contado una sola vez |

## 4. Alcance y límites

- No se probaron la descarga masiva ni la consulta de estatus: requieren la e.firma y el SAT reales.
- No se probó el tamaño máximo de un ZIP ni el rendimiento con decenas de miles de CFDI.
- Los casos usan facturas de ingreso en pesos y un contribuyente sintético (`AAA010101AAA`). No cubren nómina ni complementos de comercio exterior.
- Esta revisión la hizo la misma parte que mantiene el sistema; los hallazgos AS-01 y AS-04 coinciden con los de un equipo externo, y AS-02 y AS-03 son nuevos.

## 5. Estado

| Hallazgo | Severidad | Estado |
|---|---|---|
| AS-01 | Mayor | Abierto |
| AS-02 | Mayor | Abierto |
| AS-03 | Menor | Abierto |
| AS-04 | Menor | Abierto |

Ningún hallazgo crítico está abierto, que es el umbral del Sello TDL.
