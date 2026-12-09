---
title: "Trusted Data Lab · Laboratorio estadístico del Observatorio Fiscal de Despachos Contables"
---

# Introducción

Este documento es la parte de **Análisis Estadístico para Ciencia de Datos** del proyecto integrador Trusted Data Lab. Corresponde a las unidades 3, 4 y 5 de la materia. El observatorio captura datos públicos de Banxico, del INEGI (DENUE) y de OpenStreetMap, los limpia por capas (bronce, plata y oro) y los certifica con una puerta de calidad. La pregunta que toca a esta materia es **¿cómo sabemos que lo que dice el observatorio es cierto?** Para responderla se hicieron tres análisis, uno por cada técnica del proyecto:

| Etapa | Técnica | Pregunta | Notebook |
|---|---|---|---|
| E1 | Series de tiempo | ¿Cuánto valdrá el dólar FIX en los próximos 6 meses y con qué margen? | `laboratorio/E1_pronostico_fix.ipynb` |
| E2 | Diseño de experimentos | ¿Qué configuración lee el DENUE más rápido sin errores? | `laboratorio/E2_experimento_factorial.ipynb` |
| E3 | Análisis multivariado | ¿El perfil del mercado de despachos contables difiere entre regiones? | `laboratorio/E3_multivariado_despachos.ipynb` |

Los tres notebooks leen solo archivos del repositorio y se pueden volver a ejecutar completos. Cada hallazgo pasa por la **puerta de calidad 3 (supuestos estadísticos)**: si un supuesto no se cumple, el resultado se publica con un método que no dependa de él, o no se publica.

# E1 · Pronóstico del tipo de cambio FIX

**Datos.** Promedio mensual del FIX (Banxico SIE, serie SF43718) de enero de 2011 a octubre de 2026: 190 periodos, sin huecos, tomados de la capa oro publicada.

**Caracterización y descomposición.** La serie tiene tramos de tendencia y choques visibles (petróleo en 2014-2015, elección de EUA en 2016-2017, COVID-19 en 2020), pero no tiene estacionalidad.

- La fuerza estacional de STL es de 0.02, contra 0.92 de la tendencia.
- Kruskal-Wallis por mes del año da p = 0.13.
- Se eligió una **descomposición aditiva**, porque la amplitud estacional no crece con el nivel (Spearman ρ = 0.44, p = 0.09).

**Estacionariedad y autocorrelación.**

- En nivel, la serie no es estacionaria (ADF p = 0.31; KPSS rechaza estacionariedad). Con una diferencia sí lo es (ADF p < 0.001), así que **d = 1**.
- En la variación mensual, la ACF se corta después del rezago 1 y la PACF decae. Eso apunta a un MA(1).
- La correlación cruzada con la TIIE y con la inflación no sale de la banda de ±0.14 en ningún rezago de 0 a 6. No se usan como regresores.

**Cuatro modelos y selección por error.** Se ajustaron suavizamiento exponencial simple, Holt (normal y amortiguado), Holt-Winters aditivo y ARIMA. El orden del ARIMA se eligió por AIC en una malla de p, q ∈ {0, 1, 2} y P, Q ∈ {0, 1}: ganó **ARIMA(0,1,1) sobre log FIX** (AIC = −764.2), lo mismo que sugerían la ACF y la PACF. Los modelos se compararon en datos que no vieron, de dos formas: los últimos 12 meses y 36 orígenes móviles.

| Modelo | MAPE prueba 12 m | MAPE móvil 1 mes | MAPE móvil 6 meses |
|---|---|---|---|
| **ARIMA(0,1,1) log** | 4.64 % | 1.90 % | **6.10 %** |
| Suavizamiento simple / ingenuo | 4.63 % | 1.78 % | 6.23 % |
| Holt amortiguado | 5.09 % | 1.80 % | 6.40 % |
| Holt | 5.95 % | 1.84 % | 6.64 % |
| Holt-Winters | 5.67 % | 1.89 % | 6.68 % |

El criterio se fijó antes de ver los resultados: el menor MAPE a 6 meses, que es el horizonte de la pregunta. Gana ARIMA(0,1,1), que además es el único de los mejores con un intervalo de predicción fundamentado. **Holt-Winters, el modelo más sofisticado, pierde**, porque modela una estacionalidad que no existe.

**Residuos.** Los residuos no tienen autocorrelación (Ljung-Box p = 0.98 en el rezago 12) y su varianza es estable (ARCH-LM p = 0.99). No son normales: tienen colas pesadas (Jarque-Bera p < 0.001). Por eso se publica también un intervalo empírico, construido con los errores reales del origen móvil, que no depende de la normalidad.

![Pronóstico del FIX a seis meses con intervalos de 80 % y 95 %](figuras/e1_pronostico.png){width=15.5cm}

**Para el cliente:** lo más probable es que el dólar promedie alrededor de **18.75 pesos** en noviembre de 2026; con 95 % de confianza estará entre 17.77 y 19.79. A seis meses (abril de 2027) el intervalo se abre a **15.92 a 22.09**. El pronóstico es plano porque el FIX se comporta casi como una caminata aleatoria: su valor para el despacho está en el rango, que sirve para preparar escenarios de los CFDI en dólares.

# E2 · Experimento factorial sobre la lectura del DENUE

**Ruta ingeniería.** Se intervino en la etapa más pesada del pipeline: leer el DENUE desde bronce, un zip de 12 MB con un CSV de 63 MB y 112 mil establecimientos, del que se extraen 16,988 despachos contables. La propuesta E0 planteaba experimentar con las reglas fiscales sobre el Total Deducible, pero esa respuesta es determinista: las réplicas no varían y el ANOVA no tendría error que estimar. Por eso se cambió a una respuesta de desempeño.

- **Factores:** A, motor (`c` o `pyarrow`); B, columnas (todas o lista blanca de 10); C, origen (zip o CSV descomprimido); y D, tipos (texto o inferidos), solo en el 2⁴.
- **Respuestas:** tiempo de lectura, memoria pico y tasa de error. La tasa de error se mide con la huella SHA-256 de las filas resultantes.
- **Principios:** orden aleatorio con semilla fija, réplicas, bloques (cada réplica del 2³ se corre completa en un momento distinto) y un proceso nuevo por corrida, después de una corrida de calentamiento.

**Tasa de error: 0 %.** Las 94 corridas, incluidas las de confirmación, produjeron exactamente las mismas filas.

**Factorial 2³ con 3 réplicas en bloques (24 corridas).** El ANOVA de efectos fijos se hizo sobre log(segundos), porque los efectos sobre un tiempo de cómputo son multiplicativos. El modelo explica R² = 0.999.

- **Efectos principales**, todos con p < 0.001: el motor pyarrow reduce el tiempo **64 %**, el CSV descomprimido **40 %** y la lista blanca **39 %**.
- **Interacciones significativas:** AB (+35 %), porque la lista blanca ayuda mucho con `c` y poco con pyarrow; AC (−21 %) y BC (−7 %). ABC no es significativa (p = 0.07).
- **Supuestos:** normalidad (Shapiro p = 0.38), varianza constante (Levene p = 0.83) e independencia (Durbin-Watson = 1.6). El ANOVA es válido.

![Pareto de efectos y gráfica normal de efectos del diseño 2³ (azul = significativo)](figuras/e2_efectos.png){width=15.5cm}

**Dos factores con tres niveles (18 corridas).** Se cruzó el formato (zip, CSV o Parquet) con las columnas, con el motor fijo en pyarrow y análisis por ANOVA de dos vías con interacción.

- **Una corrida atípica** (0.47 s contra 0.07 s de sus réplicas) tiene causa asignable: fue la primera lectura del Parquet, con el archivo fuera de la caché del sistema.
- **Con esa corrida** fallan los supuestos. Se contrastó con un ANOVA sobre rangos: el **formato** es significativo en todos los análisis (p < 0.01). Columnas y la interacción solo lo son sin la corrida atípica (p < 0.001, Shapiro p = 0.98).
- **La interacción:** la lista blanca ahorra cerca de 25 % en CSV y Parquet, pero solo 13 % en zip, donde domina la descompresión.
- **Mejor combinación:** Parquet con lista blanca (0.07 s).

**2⁴ completo contra 2⁴⁻¹ fraccionado.**

- La media fracción se construyó con el generador D = ABC (I = ABCD, resolución IV). Ahorra 50 % de las corridas.
- **Alias:** los efectos principales quedan confundidos con interacciones triples (A = BCD…), y las dobles entre sí (AB = CD, AC = BD, AD = BC).
- Como se corrió el diseño completo, se comprobó con datos que la fracción estima "efecto + alias". Acierta en los efectos principales (A = −0.64 contra −0.67) pero **engaña en las interacciones**: AC se estima en −0.05 cuando en realidad vale −0.16, porque BD la compensa.
- Inferir tipos acelera la lectura solo con el motor `c` (AD = +0.37), pero pierde los ceros de las claves (`"01"` se vuelve 1). Por calidad, se descarta.

**Óptimo y confirmación.** El modelo predijo **0.126 s** (IP 95 %: 0.117 a 0.135) para pyarrow + lista blanca + CSV. Diez corridas nuevas dieron **0.127 s**, dentro del intervalo. Frente a la configuración actual (0.487 s), es **74 % menos tiempo** (IC 95 %: 73 % a 75 %, Welch p < 0.001), con la memoria de 132 a 69 MB y cero errores. Esta es la evidencia de eficiencia de desempeño para la evaluación ISO/IEC 25010 y la base de la optimización de la captura.

# E3 · Mapa multivariado del mercado de despachos contables

**Datos y grupos.** Se usaron los 213 municipios con 15 despachos o más, que concentran el 82 % de los 16,988 despachos del DENUE (capa plata, sin datos personales). Los grupos son las cuatro regiones de Banxico: Norte (42 municipios), Centro Norte (51), Centro (74) y Sur (46). La propuesta E0 planteaba perfiles con los CFDI de los clientes. Esos datos no se pueden publicar, y datos inventados darían un hallazgo falso, así que se usaron datos públicos reales.

**Matriz de seis variables por municipio:** log del número de despachos, % con 11 personas o más, personal medio, % incorporado al DENUE desde 2024, log de la dispersión territorial (km) y % de despachos que comparten inmueble. El notebook incluye el vector de medias y las matrices de covarianzas y de correlaciones: `pct_11_mas` y `personal_medio` tienen r = 0.87.

**Normalidad multivariada.** Mardia rechaza la asimetría (χ² = 1165.6, gl = 56) y la curtosis (b₂ = 88.6 contra 48 esperado; z = 30.2), ambas con p < 0.001. Henze-Zirkler también rechaza. La Q-Q de distancias de Mahalanobis muestra 7 municipios extremos: alcaldías corporativas de la Ciudad de México, San Pedro Garza García, Boca del Río y Mulegé. Son reales y se conservan.

**Componentes principales** (sobre variables estandarizadas). Kaiser y el codo coinciden en dos componentes, que explican el 66 % de la varianza.

| Componente | Varianza | Nombre de negocio | Cargas principales |
|---|---|---|---|
| CP1 | 47.8 % | Tamaño y profesionalización del mercado | % 11 o más (0.89), personal medio (0.84), log despachos (0.73) |
| CP2 | 18.4 % | Dispersión territorial frente a concentración en edificios | log dispersión (+0.69), mismo inmueble (−0.58) |
| CP3 | 13.3 % | Renovación del mercado | altas desde 2024 (+0.60), mismo inmueble (+0.53) |

![Biplot de municipios y variables en los dos primeros componentes](figuras/e3_biplot.png){width=15cm}

**MANOVA.**

- **Resultado:** las regiones difieren en el perfil multivariado. Lambda de Wilks = 0.833 (F(18, 577) = 2.14, p = 0.004) y traza de Pillai = 0.176 (F(18, 618) = 2.14, p = 0.004).
- **Supuestos:** la M de Box rechaza la igualdad de covarianzas (p < 0.001) y los datos no son normales. Por eso la referencia es Pillai, el estadístico más robusto, y una **prueba de permutaciones** con 5,000 repeticiones la confirma (p = 0.002).
- **Tamaño del efecto: pequeño.** La región explica cerca del 6 % del perfil (Pillai / s ≈ 0.06).
- **Por qué no seis ANOVA:** con seis pruebas al 5 %, el riesgo de al menos un falso positivo sube a 26 %, y las variables correlacionadas se contarían dos veces. En los ANOVA de Welch de seguimiento con Bonferroni, solo la dispersión resulta significativa por sí sola (Norte contra Sur, Games-Howell p < 0.001). La diferencia está en la *combinación* de variables, que solo el MANOVA detecta.

**Para el cliente:** el Norte tiene despachos más grandes y mercados más dispersos (CP1 = +0.37), y el Sur tiene mercados de microdespachos (CP1 = −0.45). Como la región explica poco, la decisión de dónde abrir una sucursal o vender software debe tomarse **por municipio**, con el mapa publicado en el tablero.

# Puerta de calidad 3: supuestos verificados

| Hallazgo | Supuestos revisados | Resultado | Cómo se publica |
|---|---|---|---|
| Pronóstico del FIX | Estacionariedad, Ljung-Box, ARCH, normalidad | Normalidad ❌ | Intervalo del modelo más intervalo empírico |
| Factorial 2³ | Normalidad, homocedasticidad, independencia | Todos ✅ | ANOVA de efectos fijos |
| Dos factores | Normalidad, homocedasticidad | ❌ por una corrida atípica con causa asignable | Formato confirmado con ANOVA sobre rangos |
| MANOVA | Normalidad multivariada, igualdad de covarianzas | Ambos ❌ | Pillai más prueba de permutaciones |

# Conclusiones

1. **El dólar no tiene temporada.** El mejor pronóstico es prácticamente su nivel actual, y lo útil para el despacho es el rango. Un modelo más complejo no siempre es mejor: Holt-Winters perdió contra ARIMA(0,1,1) en datos que no vio.
2. **El experimento produjo una mejora medida y confirmada:** 74 % menos tiempo de lectura sin un solo error. También mostró el costo real de un diseño fraccionado, que es confundir interacciones.
3. **El mercado de despachos contables tiene perfiles regionales significativos pero pequeños.** El mapa de componentes es la herramienta de decisión, no la región.

**Limitaciones.**

- El pronóstico no anticipa choques.
- El experimento mide a escala de un solo sector del DENUE.
- El DENUE registra establecimientos, no ingresos.

**Reproducibilidad.**

- Notebooks: `jupyter nbconvert --execute laboratorio/*.ipynb`.
- Experimento: `python laboratorio/experimento/ejecutar.py`.
- Tablero: `streamlit run tablero/app.py`.
- Las dependencias están en `requirements.txt`.

**Uso de IA generativa.** Se usó Claude Code como asistente para escribir el código de los notebooks, del ejecutor del experimento y del tablero, y para redactar este documento. Las decisiones de modelado se revisaron con las salidas de cada prueba. Cuando un texto no coincidía con un número, se corrigió el texto.
