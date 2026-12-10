# Reporte de inteligencia · Observatorio Fiscal de Despachos Contables

**Para:** contadores independientes, despachos contables y PyMEs que facturan o pagan en dólares. **Fecha de corte:** 9 de diciembre de 2026 (último mes completo: octubre de 2026).

## En una frase

El dólar no tiene temporada y su mejor pronóstico es el nivel de hoy, así que conviene planear con un **rango**, no con una cifra. Para crecer como despacho, la decisión de dónde hacerlo se toma **por municipio**, no por región. Las dos conclusiones se pueden verificar: cada cifra se rastrea hasta la fuente oficial de la que salió.

## Hallazgo 1. El dólar promediará cerca de $18.75 en noviembre, pero a seis meses el rango va de $15.92 a $22.09

**Qué encontramos.** En octubre, el FIX promedió **$18.43**, 6.8 % más que en septiembre ($17.26). Comparamos cinco modelos de pronóstico con 15 años de datos de Banxico. El que menos se equivocó con datos que no había visto fue el más sencillo, ARIMA(0,1,1), con un error medio de 6.1 % a seis meses. El modelo con estacionalidad perdió, porque **el dólar no sube ni baja según el mes del año**.

| Mes | Pronóstico | Rango probable (80 %) | Rango amplio (95 %) |
|---|---|---|---|
| Noviembre 2026 | $18.75 | $18.10 a $19.43 | $17.77 a $19.79 |
| Enero 2027 | $18.75 | $17.43 a $20.17 | $16.77 a $20.97 |
| Abril 2027 | $18.75 | $16.85 a $20.87 | $15.92 a $22.09 |

![](../../laboratorio/figuras/e1_pronostico.png){width=10cm}

**Qué tan seguros estamos.** El pronóstico es plano porque el FIX se comporta casi como un volado diario: nadie anticipa sus choques (petróleo 2015, elección de EUA 2016, COVID 2020). Un rango calculado con los errores reales observados da casi lo mismo (abril 2027: $16.94 a $22.00).

**Qué hacer.**

- Preparar los cierres y presupuestos con **tres escenarios** (bajo $17, central $18.75 y alto $20.5) en lugar de una sola cifra.
- Para efectos fiscales, usar siempre el FIX que publica el **DOF**. El de este observatorio es un promedio mensual para planear, no sustituye al oficial.

## Hallazgo 2. Hay 16,988 despachos contables en el país; el Norte tiene despachos más grandes y el Sur microdespachos, pero la región explica poco

**Qué encontramos.**

- **Concentración:** la Ciudad de México (1,258), Jalisco (1,247), Veracruz (1,031) y el Estado de México (1,028) suman el 27 % de los despachos.
- **Tamaño:** solo **1 de cada 10** despachos tiene 11 personas o más (1,701). La Ciudad de México concentra el 17 % de ellos.
- **Perfil multivariado:** analizamos 213 municipios con seis variables a la vez (tamaño, personal, altas recientes, dispersión y despachos en el mismo edificio).
  - En el **Norte** hay despachos más grandes (9.3 % con 11 personas o más) y mercados más dispersos.
  - En el **Sur** predominan los microdespachos (5.5 % con 11 personas o más; 4.5 personas en promedio).

**Qué tan seguros estamos.** La diferencia entre regiones es real: se confirmó con una prueba que no depende de supuestos (p = 0.002). Pero es **pequeña**, porque la región explica cerca del 6 % del perfil de un municipio. Además, el DENUE cuenta establecimientos, no ingresos ni clientes.

**Qué hacer.**

- Para abrir una sucursal, ofrecer servicios o vender software contable, decidir **municipio por municipio** con el mapa del tablero, no con promedios regionales.
- **Municipios con muchos microdespachos:** oportunidad para servicios compartidos o software de bajo costo.
- **Municipios con despachos grandes:** mercados competidos, donde el diferenciador es la especialización.

## Hallazgo 3. Las cifras del observatorio son verificables y se actualizan solas

**Qué encontramos.** El observatorio descarga sus datos de Banxico, el INEGI y OpenStreetMap con un proceso automático que ahora corre **a diario**.

- **Disponibilidad medida de 99.99 %:** de 9 ejecuciones, 2 fallaron en la primera semana y se repararon en menos de 3 minutos.
- **Trazabilidad:** el 100 % de las filas publicadas se rastrea hasta el archivo original de su fuente, protegido con una huella digital (SHA-256).
- **Consistencia:** la inflación y los promedios publicados coinciden al 100 % cuando se recalculan desde su fuente.
- **Privacidad:** ningún dato personal de los establecimientos (nombres, teléfonos ni correos) sale de la primera capa de captura.

**Qué tan seguros estamos.** El observatorio cumple los seis criterios medibles del Sello TDL: disponibilidad, completitud, pruebas, cero secretos expuestos, cero hallazgos críticos y reproducibilidad. Hay dos límites:

- **El sello aún no está otorgado,** porque falta la auditoría de otro equipo.
- **El tablero no se ha probado con usuarios.**

Tampoco olvidamos un detalle: 148 días inhábiles del FIX se rellenan por interpolación, lo que mueve el promedio mensual hasta 4 centavos frente al promedio simple.

**Qué hacer.** Usar el dataset publicado (CSV y Parquet, licencia abierta) como fuente para los reportes del despacho. Si una cifra no cuadra, el linaje permite ver de qué archivo salió.

**Siguiente paso del observatorio:** auditoría externa para el sello, prueba del tablero con contadores y alerta cuando un dato tenga más de 45 días de rezago. Fuentes: Banxico SIE, INEGI DENUE, geoBoundaries y OpenStreetMap; datos y código en github.com/ElPvP1x/ProyectoFinal.
