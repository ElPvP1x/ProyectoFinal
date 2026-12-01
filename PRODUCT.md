# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Una contadora mexicana y su despacho (uso interno, no es un producto a la venta). Hoy depura a mano, en Excel y dato por dato, las facturas (CFDI) que el SAT entrega en descargas masivas para cada uno de sus clientes (contribuyentes). Los clientes no entran al sistema: reciben de ella un Excel depurado.

El sistema corre en la computadora de la contadora (servidor local, `http://127.0.0.1:5000`); quien lo construye es su hijo, junto con un compañero de equipo, como proyecto académico que además se usa de verdad.

## Product Purpose

El Sistema Contable (Auditor de CFDI 4.0, carpeta `sistema_contable/`) reemplaza el proceso manual de depurar facturas. Pide al SAT las facturas del mes de todos los clientes con su e.firma, las descarga, aplica las reglas fiscales (LISR, LIVA, CFF) y entrega un Excel depurado con totales y el motivo de cada factura que no suma.

Éxito, según quien lo encargó:
- Ahorrar horas de captura: el cierre del mes toma mucho menos que hacerlo a mano.
- Que no se le escape nada: cancelaciones, gastos no deducibles y facturas dudosas se marcan antes de declarar.
- Entregar algo listo al cliente: un Excel limpio que se puede mandar sin retocar.
- Proteger los datos: las e.firma y las facturas de los clientes siempre seguras.

## Positioning

Una sola herramienta local que junta la bóveda cifrada de e.firma, la descarga masiva del SAT, la verificación de cancelaciones y las reglas fiscales de la contadora, en lugar de una cadena de pasos manuales entre portal del SAT, Excel y revisión a ojo.

## Operating Context

- Flujo en cuatro pasos: claves y e.firma de los clientes (bóveda cifrada) → descarga masiva del SAT (solicitar, verificar, descargar; tarda de minutos a horas) → ZIP de XML → auditor → Excel depurado.
- «Procesar el mes» (cierre mensual) corre el flujo completo para todos los clientes con la app abierta; con 5 o más clientes se ofrece descargar todos los Excel en un ZIP.
- Pantallas: `/` (auditar archivos subidos) y `/contribuyentes` (bóveda, cierre del mes, descarga manual).
- Servidor Flask con plantillas HTML y JavaScript sin framework; las rutas de bóveda y SAT solo aceptan peticiones locales con una cabecera propia.
- Cada mes y cada cliente generan un Excel con hojas: Resumen General, Emitidas, Recibidas, Pagos, Nóminas, Notas de Crédito, No Sumados y Detalle Completo.

## Capabilities and Constraints

- Lee XML y ZIP del SAT, y Excel del portal contable; clasifica en emitidas, recibidas, pagos, nóminas y egresos.
- Reglas implementadas: efectivo mayor a $2,000, combustible en efectivo, notas de crédito, PPD con su REP, restaurantes, inversiones, proveedores 69-B, público en general, otro ejercicio, topes de deducciones personales.
- Consulta el estatus de cancelación en el SAT (servicio público de consulta).
- La bóveda guarda `.cer`, `.key` y contraseña de cada cliente cifrados con una frase maestra; la frase no se guarda y no se recupera.
- Los XML descargados y los Excel generados **no** están cifrados y no deben subirse a Git ni a una nube sin cifrar.
- La descarga masiva contra el SAT real depende de los tiempos y límites del SAT; la contadora no puede acelerarlos.
- Decisión abierta: cómo respaldar y sincronizar la bóveda entre computadoras (una nube cifrada de extremo a extremo, o OneDrive con la bóveda ya cifrada por la app).

## Brand Commitments

- **No cambiar los colores actuales del sistema.** El usuario lo pidió de forma expresa; cualquier trabajo de diseño debe conservar la paleta existente (`sistema_contable/static/estilo.css`).
- Lenguaje de hoja de cálculo en la interfaz (tablas tipo Excel, cinta de color en los diálogos), que vino de la versión actual.
- Español de México, claro y directo, sin jerga técnica en los mensajes que ve la contadora.

## Evidence on Hand

- El código y las pruebas de `sistema_contable/` (todas pasan con un SAT simulado).
- Una corrida real contra el SAT con un cliente (octubre 2026): la autenticación y la descarga de Metadata funcionaron.
- Los archivos reales de clientes no están en el repositorio ni deben estarlo; no se dispone de capturas, testimonios ni cifras públicas. No inventar ninguno.

## Product Principles

1. **Primero la confianza en las cifras.** Cada total debe poderse rastrear hasta la factura y la regla que lo produjo.
2. **Los datos de los clientes no salen de la computadora de la contadora** sin cifrar.
3. **El sistema marca, la contadora decide.** Lo que requiere criterio se señala; no se resuelve en silencio.
4. **El cierre del mes debe poder dejarse corriendo.** Que sobreviva a esperas del SAT y cortes de red, y que retome sin duplicar solicitudes.
5. **Un error siempre dice qué pasó y qué hacer.**
