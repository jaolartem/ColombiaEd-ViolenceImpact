# Guía de los microdatos de Saber 11 (ICFES, Colombia)

Guía para investigadores. Explica cómo funciona el examen, qué datos hay en el disco, qué existe en ICFES y cuáles son las trampas al analizarlos. Elaborada el 2026-12-03.

**Fuentes y forma de citar.** Cada afirmación clave lleva su fuente entre corchetes, con el número de página impreso en el PDF.

| Sigla | Archivo (en `/datos/investigacion/Data/`) |
|---|---|
| D1 | `Diccionarios/1._Documentacion_Saber11.pdf` |
| D2 | `Diccionarios/2._Diccionario_Saber11_2000-1_a_2005-2.pdf` |
| D3 | `Diccionarios/3._Diccionario_Saber11_2006-1_a_2009-2.pdf` |
| D4 | `Diccionarios/4._Diccionario_Saber11_2010-1_a_2014-1.pdf` |
| D5 | `Diccionarios/5._Diccionario_Saber11_2014-2_a_2018-2.pdf` |
| D6 | `Diccionarios/6._Diccionario_Saber11_2019-1_a_2019-2.pdf` |
| D8 | `Diccionarios/8._Descriptores_NSE_Saber11.pdf` |
| DN | `dataicfes_saber11_2023_2025/Diccionario_Examen_Saber_11.pdf` (diccionario nuevo de DataIcfes, "última actualización a abril de 2026"; historial del 13 de mayo de 2026) |

"Verificado en archivos" significa que lo comprobé leyendo las cabeceras o contando filas de los archivos de datos (`SB11_*.txt` en `3. Resultados Saber11/` y `Examen_Saber_11_*.txt` en `dataicfes_saber11_2023_2025/`). Lo que digo sin fuente de PDF ni verificación va marcado como "fuera de los PDF". No se modificó nada en `/datos`. La numeración de los PDF salta del 6 al 8 (no hay `7._…` en el disco).

---

## 0. Lo esencial en diez líneas

1. El examen tiene **tres estructuras**: 2000-1 a 2004-2 (9 pruebas), 2005-1 a 2014-1 (8 pruebas) y 2014-2 en adelante (5 pruebas, global 0-500). Los puntajes **no son comparables entre estructuras** [D1 p.5].
2. Desde 2014-2 la estructura no cambia; lo que cambia entre 2014-2 y 2025-2 son los archivos y el cuestionario.
3. El archivo trae una fila por inscrito y periodo. La clave `estu_consecutivo` identifica al inscrito **en ese periodo**, no a la persona.
4. **No existe ninguna variable de exposición a violencia, victimización, conflicto armado ni clima escolar.** Lo más cercano es una prueba de conocimientos llamada "Violencia y Sociedad" (2000-2014-1), que no mide exposición (sección 3).
5. El cuestionario familiar **falta casi por completo en 2004-2 a 2007-2** y no hay archivo 2003-1 (sección 3.3).
6. En 2023-2025 los archivos incluyen a los **inscritos individuales** (graduados y validantes): entre 29.000 y 64.000 por periodo, y son 3 de cada 4 filas del semestre 1. Los archivos locales 2009-2022 casi no los traen. Hay que filtrar (sección 7).
7. 2025-2 agrega siete preguntas (hermanos, posición entre hermanos, comunidad campesina, hijos, trabajo no remunerado, tiempo y medio de transporte al colegio). **El archivo 2025-1 no las trae**, aunque el historial del diccionario dice que sí (sección 5).
8. Hoy el proyecto carga 2000-1 a 2025-2 (solo estudiantes de colegio) y usa unas 50 de las más de 300 columnas distintas que existen. Quedan sin cargar los percentiles, los niveles de desempeño, las notas recalificadas 2012-2014 y el calendario del colegio (sección 6).
9. Hay **tres municipios distintos** por estudiante: el del colegio, el de residencia y el del sitio de examen. Coinciden solo entre 83 % y 85 % (colegio contra sitio de examen) y entre 93 % y 96 % (colegio contra residencia).
10. `ESTU_ESTUDIANTE` no separa nada en los archivos viejos y `COLE_CALENDARIO` no coincide con el semestre. Ambos casos están en la sección 7.

---

## 1. Cómo funciona el examen y cómo cambió

### 1.1 Qué es

Saber 11 es una evaluación estandarizada de lápiz y papel con preguntas cerradas [D1 p.3]. Se aplica dos veces al año porque hay dos calendarios escolares. Por lo general, en el primer semestre lo presentan los colegios de calendario B y en el segundo los de calendario A. Hay excepciones: algunos estudiantes de calendario A lo presentan en el primer semestre [D1 p.3, nota 1].

Sus objetivos son servir de criterio de ingreso a la educación superior, monitorear la calidad de la educación media y producir información para estimar el valor agregado de la educación superior [D1 p.3]. Existe desde 1968. Desde el año 2000 evalúa competencias y no conocimientos, y los puntajes anteriores a 2000 no son comparables [D1 p.3 y p.5].

Hay tres tipos de evaluados [D1 p.4]:

- **Estudiantes:** presentan por medio de un colegio, en el último año de media.
- **Validantes:** presentan para validar el bachillerato.
- **Individuales:** presentan por su cuenta, en general graduados.

En los archivos esto se ve en `estu_estudiante` (`ESTUDIANTE` o `INDIVIDUAL`).

### 1.2 Estructura del examen y generaciones de archivo

| Periodo | Estructura del examen | Escala de la nota | Cómo vienen los archivos y el cuestionario |
|---|---|---|---|
| 2000-1 a 2004-2 | 9 pruebas del núcleo común: lenguaje, matemáticas, biología, física, química, historia, geografía, filosofía, idioma (inglés, francés o alemán). Más 1 prueba de profundización y 1 interdisciplinar elegidas por el estudiante [D1 p.5] | Por prueba: media 50 y desviación 10 fijadas en el año 2000, mínimo 0, sin tope superior [D1 p.5-6, tabla 2] | Separador `\|`. Municipio del colegio solo por **nombre**. No hay código DANE del colegio, solo el código ICFES. Cuestionario familiar en 2000-1 a 2004-1 |
| 2005-1 a 2014-1 | En 2005 el examen pasó a un solo día y bajó el número de preguntas por prueba [D1 p.6]. 8 pruebas: lenguaje, matemáticas, biología, física, química, ciencias sociales, filosofía, idioma. Antes de 2006-1 había historia y geografía en lugar de ciencias sociales. Idioma en tres lenguas hasta 2006-2 y solo inglés desde 2007-1 [D1 p.6, notas 4-5]. Mismo componente flexible | Por prueba: media 50 y desviación 10 (la tabla 3 dice base 2005 para la media y año 2000 para la desviación, lo cual es incoherente), mínimo 0, sin tope [D1 p.6]. No hay puntaje global. Se reportaba un **puesto** calculado con la suma de las 8 pruebas [D1 p.6] | Separador `¬`, cabecera en minúsculas hasta 2009-1. 2005-1 a 2007-2 casi sin cuestionario familiar. 2008-1 a 2009-1 con códigos numéricos. Desde 2009-2, etiquetas de texto, códigos DANE de sede y módulos de "antecedentes" y "expectativas" (muestra) |
| 2014-2 en adelante | 5 pruebas: lectura crítica, matemáticas (incluye razonamiento cuantitativo), ciencias naturales, sociales y ciudadanas (incluye competencias ciudadanas), inglés [D1 p.4 y p.7] | Por prueba 0-100, fijada en 2014-2 con media 50 y desviación 10. Global 0-500 con media 250 y desviación 50 [D1 p.7, tabla 4] | 2014-2 a 2018-2 [D5]: INSE y NSE, deciles y subpuntajes (2014-2 a 2015-2), percentiles y niveles (2016-1 en adelante), cambio de cuestionario en 2017-1. 2019-1 a 2022-2 [D6]: mismo examen, el segundo semestre se codifica `20194`. 2023-1 a 2025-2: archivos de DataIcfes, separador `;`, incluyen individuales |

**Una advertencia sobre los nombres de periodo.** El archivo `SB11_20192` contiene el periodo `20194` (calendario A, segundo semestre) [D6 p.1]. Lo mismo pasa con 2021 y 2022 (verificado en archivos) y, según el proyecto, con 2020. A partir de 2023 el segundo semestre vuelve a codificarse `...2`.

**Periodos recalificados.** Para clasificar planteles con la nueva estructura, ICFES recalificó los puntajes de 2012-2, 2013-1, 2013-2 y 2014-1 con el examen de cinco pruebas, y ambas versiones conviven en esos archivos [D1 p.8-9]. Verificado en archivos: las columnas `recaf_punt_*` están llenas desde **2012-1** (cinco periodos), no desde 2012-2. D4 p.10 también las marca en cinco periodos. Las notas recalificadas no tienen la misma media que las originales (en las primeras 30.000 filas de 2012-1, la media de matemáticas recalificada era 54 contra 50 de la original). El PDF no dice si están en la escala de 2014-2.

### 1.3 Puntaje global y ponderación

Solo existe desde 2014-2. La fórmula oficial es [D1 p.7]:

```
Puntaje global = 5 × IG
IG = (3·Matemáticas + 3·Lectura crítica + 3·Ciencias naturales + 3·Sociales y ciudadanas + 1·Inglés) / 13
```

Inglés pesa 1/13 y cada una de las otras cuatro pruebas pesa 3/13. Verifiqué la fórmula contra `punt_global` en las primeras 20.000 filas de 2014-2, 2018-2, 2022-2 y 2025-2: la diferencia máxima fue 0,46, que es redondeo.

La media global en los segundos semestres 2014-2 a 2025-2, calculada sobre los archivos completos, va de 246 a 258 y la desviación de 43 a 55. La escala se fijó en 2014-2 y no se reestandariza cada año.

### 1.4 Niveles de desempeño, percentiles, deciles, puesto

| Producto | Qué es | Periodos (verificado en archivos) | Fuente |
|---|---|---|---|
| `desemp_matematicas`, `desemp_lectura_critica`, `desemp_c_naturales`, `desemp_sociales_ciudadanas` | Nivel de desempeño de 1 a 4 | 2016-1 a 2025-2 | D5 p.14-15 |
| `desemp_ingles` | Bandas del Marco Común Europeo: A-, A1, A2, B1, B+ | 2007-2 a 2025-2 | D3 p.10, D5 p.14 |
| `percentil_*` (cinco pruebas y global) | Percentil de 1 a 100 | 2016-1 a 2025-2 | D5 p.14-15 |
| `decil_*` | Decil de 1 a 10 | Solo 2014-2 y 2015-2 | D5 p.14 |
| `punt_razona_cuantitativo`, `punt_comp_ciudadana` | Subpuntajes de matemáticas y de sociales | Solo 2014-2 y 2015-2 | D5 p.14 |
| `estu_puesto` | Puesto del inscrito, rango 1-1000, "no aplica para todos los años" | 2005-1 a 2015-2 | D1 p.6, D4 p.10, D5 p.15 |
| `desemp_profundizacion`, `desemp_profundiza_*` | Niveles GB, I, II, III de la prueba flexible | 2005-1 a 2014-1 | D3 p.11, D4 p.9-10 |

Los PDF **no** publican los puntos de corte de los niveles ni dicen contra qué población se calcula el percentil (nacional, del periodo, del calendario). Tampoco explican cómo se estiman el INSE y el NSE.

**Clasificación de planteles.** Desde 2001 ICFES clasifica colegios y sedes. Hubo siete categorías (Muy superior a Muy inferior) hasta 2014-1 y desde 2014-2 hay cinco (A+, A, B, C, D) [D1 p.7-8]. Las categorías no se corresponden de forma exacta entre sí. **La clasificación no es una columna de los microdatos.**

### 1.5 Calendarios A y B: tamaños del semestre 1 y del semestre 2

Los archivos se publican por semestre. El semestre 2 trae casi todo el universo de calendario A y el semestre 1 es pequeño:

| Archivo | Filas | De ellas, `ESTUDIANTE` | `INDIVIDUAL` |
|---|---:|---:|---:|
| 2010-1 (local) | 30.399 | 30.399 | 0 |
| 2016-1 / 2018-1 (local) | 13.064 / 12.527 | todas | 0 |
| 2022-1 (local) | 20.049 | todas | 0 |
| 2010-2 / 2018-2 / 2022-2 (local) | 540.545 / 549.934 / 532.792 | todas | casi 0 |
| 2023-1 / 2024-1 / 2025-1 | 77.555 / 84.072 / 85.678 | 20.652 / 20.630 / 21.793 | 56.903 / 63.442 / 63.885 |
| 2023-2 / 2024-2 / 2025-2 | 602.093 / 592.436 / 576.213 | 562.914 / 557.298 / 547.381 | 39.179 / 35.138 / 28.832 |

Con estudiantes de colegio, el calendario B (13.000 a 14.000 en el semestre 1) es cerca del 2,4 % del calendario A (unos 550.000 en el semestre 2).

El calendario del semestre no equivale al calendario del colegio (verificado en archivos con `cole_calendario`):

- En 2010-1, 17.143 de 30.399 filas son de colegios calendario A y 12.054 de calendario B.
- En 2019-1 son 6.367 A y 13.322 B.
- En 2023-1 hay 6.601 estudiantes de calendario A.
- En los archivos del semestre 2 aparecen también unos pocos colegios B.

D5 p.13 dice que "OTRO" aplica a la población individual. En los archivos locales no es así: "OTRO" aparece en filas `ESTUDIANTE` y los individuales de 2023 en adelante traen el calendario en blanco.

---

## 2. Qué evalúa cada prueba

### 2.1 Pruebas por generación

| Área | 2000-1 a 2004-2 | 2005-1 a 2014-1 | 2014-2 en adelante |
|---|---|---|---|
| Lenguaje, lectura | `punt_lenguaje` | `punt_lenguaje` | **Lectura crítica**: `punt_lectura_critica`. Absorbe lenguaje y filosofía [D1 p.4] |
| Filosofía | `punt_filosofia` | `punt_filosofia` | Desaparece como prueba aparte |
| Matemáticas | `punt_matematicas` | `punt_matematicas` | `punt_matematicas`, que incluye razonamiento cuantitativo [D1 p.4] |
| Naturales | `punt_biologia`, `punt_fisica`, `punt_quimica` | Las mismas tres | **Ciencias naturales**: `punt_c_naturales` |
| Sociales | `punt_historia`, `punt_geografia` | 2005-1 y 2005-2: historia y geografía. Desde 2006-1: `punt_c_sociales` (hasta 2009-1) y `punt_ciencias_sociales` (2009-2 a 2014-1) | **Sociales y ciudadanas**: `punt_sociales_ciudadanas`, incluye competencias ciudadanas [D1 p.4] |
| Idioma | `punt_idioma`: inglés, francés o alemán (código en `cod_idioma`) | `punt_idioma` hasta 2006-2. Desde 2007-1: `punt_ingles` | `punt_ingles`, con niveles A- a B+ |
| Parte flexible (el estudiante elige una de cada tipo) | 4 profundizaciones (lenguaje, matemática, sociales, biología) y 3 interdisciplinares: medio ambiente, violencia y sociedad, medios de comunicación y cultura [D2 p.4-5] | Profundizaciones iguales. Interdisciplinares: medio ambiente y violencia y sociedad [D3 p.11] | No existe |
| Puntaje global ponderado | No | No (solo el "puesto") | Sí, 0-500 |

La parte flexible es auto-seleccionada, así que no es comparable entre estudiantes. En 2012-2, 136.473 de 550.141 inscritos tienen nota en "Violencia y Sociedad" y 194.522 en "Medio Ambiente". Las cuatro profundizaciones suman entre 35.000 y 71.000 cada una.

### 2.2 Competencias evaluadas (fuera de los PDF)

Los ocho PDF **no describen las competencias** de cada prueba; solo dan nombres, escalas y niveles. Lo que sigue es conocimiento general de los marcos de referencia de ICFES y hay que confirmarlo en su "Guía de orientación Saber 11" antes de citarlo:

- **Lectura crítica:** comprensión literal, inferencial y crítica de textos.
- **Matemáticas:** interpretación y representación, formulación y ejecución, argumentación.
- **Ciencias naturales:** uso comprensivo del conocimiento científico, explicación de fenómenos, indagación.
- **Sociales y ciudadanas:** pensamiento social, análisis de perspectivas, pensamiento reflexivo y sistémico, más competencias ciudadanas.
- **Inglés:** bandas del Marco Común Europeo, de A- a B+ [D5 p.14].

---

## 3. Qué no evalúa ni recoge

### 3.1 Habilidades fuera de las pruebas

- Es un examen de preguntas **cerradas** de lápiz y papel [D1 p.3]. No mide expresión escrita, oralidad, producción en inglés, arte, educación física, habilidades socioemocionales ni contenidos de la especialidad técnica del colegio.
- Desde 2014-2 no hay filosofía como prueba. Desde 2014-2 tampoco existe la parte flexible, de modo que no se puede ver lo que el estudiante eligió profundizar.
- Mide el desempeño de un día. No mide logro previo: **no hay vínculo individual con Saber 3, 5 o 9** [D1 p.12 y nota 7]. Solo existen llaves de cruce con Saber Pro (desde 2012) [D1 p.11].

### 3.2 Contexto que no se pregunta: violencia y clima escolar

Revisé las 308 columnas distintas de los archivos 2000-1 a 2025-2 y los PDF. **No hay** ninguna variable de victimización, exposición a violencia, conflicto armado, desplazamiento forzado, acoso, convivencia, clima escolar, percepción de seguridad, calidad docente ni recursos del colegio. Lo más cercano es lo siguiente, y ninguna de estas variables sirve como medida de exposición:

| Variable | Qué es realmente | Cobertura |
|---|---|---|
| `punt_interdisc_violenciaysoc`, `nombre_interdisciplinar` | Una prueba de **conocimientos** sobre el tema, elegida por el estudiante. No mide exposición | 2000-1 a 2014-1 |
| `estu_razonretirocolegio`, `estu_seretirocolegio` | Si suspendió estudios y por qué. Incluye "dificultades con compañeros" y "con docentes o directivos" [D5 p.9-10] | Módulo de antecedentes (muestra de alrededor del 10 %), 2010-2 a 2015-1. `estu_razonretirocolegio` la contesta cerca del 1,8 % |
| `estu_vecesfaltocolegio`, `estu_promediosalon` | Faltas en las dos últimas semanas y autopercepción frente al salón [D5 p.10] | Solo 2015-1, contestado por el 24 % |
| `estu_totalalumnoscurso` | Tamaño del salón | Muestra de antecedentes, 2009-2 a 2015-1 |
| `estu_desplazacolegio` | Cómo se transporta al colegio (a pie, bus, transporte escolar, caballo o lancha). **No es desplazamiento forzado**, aunque el nombre lo sugiere [DN p.37] | Solo 2025-2 |
| `estu_privado_libertad`, `estu_pais_reside`, `estu_nacionalidad` | Privación de libertad, país de residencia, nacionalidad | Privación de libertad y nacionalidad desde 2009-2; país de residencia desde 2005-1 |

El propio proyecto lo anota: "los archivos no traen estado de víctima" (`panel/saber_origin.py`).

### 3.3 Periodos sin etiquetas o sin cuestionario

Usted dio por hecho que ICFES declara sin documentar los códigos de 2000-1 a 2004-2 y de 2008-1 a 2009-1. **No encontré esa frase en ninguno de los ocho PDF.** Sí comprobé lo siguiente, periodo por periodo:

| Periodo | Qué está documentado | Qué no lo está o es inconsistente |
|---|---|---|
| 1996-1 a 1999-2 | Hay diccionario en DN p.2-4. **No tenemos los datos** | No hay archivos en el disco |
| 2000-1 a 2004-2 | D2 da etiquetas: educación 0-8 (p.3), ocupación 0-12 (p.3-4), ingreso 0-9 (p.4), pensión en dos esquemas (p.4), etnia (p.2) | Los nombres del diccionario difieren de los de los archivos (`FAMI_COD_EDUCA_MADRE` contra `FAMI_EDUCA_MADRE`). En 2001-2 aparecen códigos `@` (348 filas en las primeras 50.000) y `*` (129) que ningún PDF define. DN p.7 da otra tabla para la educación de la madre (solo 1-4), que **contradice** a D2 y a los valores 1-8 de los archivos. La grilla de "X" por periodo de D2 no es legible al extraer el texto, así que no se puede saber qué periodos cubre cada variable. 2004-2 no trae preguntas familiares. No hay archivo 2003-1 |
| 2004-2 a 2007-2 | D3 describe las columnas de 2006-1 a 2007-2 | No hay cuestionario familiar útil. 2004-2 no tiene columnas `fami_*`. 2005-1 y 2005-2 las tienen **vacías** (0 % y 0,1 % de filas llenas en `fami_educa_madre`). 2006-1 a 2007-2 no las tienen. Solo traen datos personales, del colegio y puntajes |
| 2008-1 a 2009-1 | D3 describe las columnas (p.2-6) | `fami_computador` en D3 p.5-6 mezcla dos esquemas (0, 1, 2 y 3, 4) sin decir cuál rige en cada periodo. En archivos: 2008-1 usa 0/1/2, 2008-2 usa 0/3/4 y 2009-1 usa 0/3. Por eso el proyecto deja `has_computer` vacío en esos años. En D3 p.9, `cole_valor_pension` dice que los valores 1 a 7 "no deben tenerse en cuenta" porque son de periodos anteriores |
| 2009-2 a 2014-1 y 2014-2 en adelante | Etiquetas de texto en los archivos, y D4, D5, D6, DN | Sin lagunas importantes salvo las de la lista siguiente |

Variables que **ningún PDF documenta**: `percentil_especial_global` (2021-1 a 2022-2), qué significan los valores de `estu_grado` (11, 26, 25, 10…), el cálculo del INSE y del NSE, los puntos de corte de niveles y la población de referencia de los percentiles.

---

## 4. Cuestionario y variables de contexto por bloque

Los periodos salen de las cabeceras de los archivos, no de las grillas de los PDF, porque el texto extraído de las grillas pierde la alineación. "(vacío)" significa que la columna existe pero casi nadie contestó. Los nombres de columna cambian entre generaciones, así que cada fila lista las variantes.

### 4.1 Estudiante

| Concepto | Columnas | Periodos |
|---|---|---|
| Sexo | `estu_genero` | 2000-1 a 2025-2 |
| Nacimiento | `estu_nacimiento_anno/mes/dia`; después `estu_fechanacimiento`; `estu_edad` | Año, mes y día hasta 2009-1; fecha desde 2009-2; edad 2005-1 a 2009-1 |
| Documento, nacionalidad, país | `estu_tipo_documento` / `estu_tipodocumento`; `estu_nacionalidad`; `estu_pais_reside` | Documento desde 2000-1; nacionalidad desde 2009-2; país desde 2005-1 |
| Residencia | Nombres `estu_reside_depto/mpio` (2000-1 a 2009-1); `estu_cod_reside_mcpio` (2005-1 en adelante); área: `estu_area_reside` (2008-1 a 2009-1) y `estu_areareside` (2010-1 a 2016-2) | Ver columna anterior |
| Etnia | `estu_etnia` (nombre del grupo): 2000-2, 2005, 2014-2 a 2018-2, 2019-2 y 2023-1 en adelante; `estu_tieneetnia`: 2015-2 a 2023-1 y 2024-1 en adelante; `estu_grupoetnia`: 2023-2 en adelante | Hay tres codificaciones distintas (sección 5) |
| Discapacidad | `estu_limita_*` (2000-2 a 2005-2 y 2014-2 a 2015-2); `estu_discapacidad` S/N (2023-1 en adelante) | |
| Trabajo | `estu_trabaja` (2000-1 a 2004-1, 2008-1 a 2009-1); `estu_trabajaactualmente` (2009-2 a 2016-2); horas: `estu_horas_trabaja` (2008-1 a 2009-1) y `estu_horassemanatrabaja` (2017-1 en adelante); `estu_recibesalario` (2013-1 a 2016-2); `estu_tiporemuneracion` (2017-1 en adelante) | |
| Hábitos | `estu_dedicacionlecturadiaria`, `estu_dedicacioninternet` | 2017-1 en adelante |
| Veces que presentó | `estu_veces_estado` (2008-2 a 2009-1); `estu_vecespresentoexamen` (2009-2 a 2016-2); `estu_repite` | `estu_repite` solo en 2023-1 en adelante en nuestros archivos. D5.1 lo lista desde 2016-1 |
| Becas | `estu_pilopaga` (2014-2 a 2018-1); `estu_generacione` o `estu_generacion-e` (2018-2 a 2021-2) | |
| Población evaluada | `estu_estudiante`, `estu_agregado`, `estu_grado` | `estu_estudiante` desde 2006-1 en los archivos locales (2005 no la trae). `estu_agregado` y `estu_grado` solo en 2023-1 en adelante en nuestros archivos |
| Expectativas y antecedentes escolares | `estu_expectativas` (2013-1 a 2014-2); bloque `estu_anos*`, `estu_reprobo*`, `estu_seretiro*`, `estu_razonretiro*`, `estu_*desead*` | **Muestra de alrededor del 10 %**. Antecedentes: 2009-2 y 2010-2 a 2015-1 (en 2010-1 no hay). Expectativas: 2013-1 a 2014-2. D1 p.9-10 y tabla 5 |

### 4.2 Familia y hogar

| Concepto | Columnas | Periodos |
|---|---|---|
| Educación de madre y padre | `fami_educa_madre/padre` y `fami_educacionmadre/padre` | 2000-1 a 2004-1; (vacío en 2005); 2008-1 en adelante |
| Ocupación de los padres | `fami_ocupa_*`; `fami_ocup_*`; `fami_ocupacion*`; después `fami_trabajolabor*` | 2000-1 a 2004-1; 2008-1 a 2016-2; `fami_trabajolabor*` de 2017-1 en adelante |
| Alfabetismo de los padres | `fami_lee_escribe_*` | 2000-1 a 2004-1 y 2008-1 a 2008-2 |
| Hermanos | `fami_num_hermanos` (2000-1 a 2004-1, 2008-1 a 2008-2); `fami_numhermanos` (2015-1 a 2016-2 y 2025-2); `fami_posicion_hermanos` (2000-1 a 2004-1) y `fami_posicionhermanos` (2025-2) | |
| Hogar | `fami_personashogar`; `fami_cuartoshogar`; `fami_pisoshogar` | Personas: 2000-1 a 2004-1 y 2008-1 en adelante. Cuartos: 2008-1 en adelante. Pisos: 2008-1 a 2016-2 |
| Ingreso familiar mensual | `fami_ingreso_fmiliar_mensual`, `fami_ing_fmiliar_mensual`, `fami_ingresofmiliarmensual` | 2000-1 a 2004-1 (códigos 0-9, D2 p.4); 2008-1 a 2009-1 (códigos 1-7, D3 p.6); 2009-2 a 2016-2 (texto, siete bandas). **No se pregunta desde 2017-1** |
| Estrato (de la factura de energía) | `fami_estrato_vivienda`, `fami_estratovivienda` | 2004-1 y 2008-1 en adelante |
| SISBEN | `fami_nivel_sisben`, `fami_nivelsisben` | 2008-1 a 2016-2 |
| Bienes del hogar | Computador (2008-1 en adelante), internet (2008-2 en adelante), automóvil (2008-2 en adelante), lavadora (2009-1 en adelante), TV de pago, nevera, DVD, microondas y celular (cada uno entre 2009-2 y 2014-2 o 2016-2, según el bien), motocicleta, consola y horno o microondas (2017-1 en adelante) | |
| Servicios públicos del hogar | `fami_electricidad`, `fami_acueducto`, `fami_alcantarillado`, `fami_aseo`… | Solo 2009-1 |
| Vivienda propia y deuda | `fami_vivienda_propia`, `fami_deuda_vivienda` | 2000-1 a 2004-1 |
| Libros, alimentación, situación económica | `fami_numlibros` (2015-1 en adelante); `fami_come*` y `fami_situacioneconomica` (2017-1 en adelante) | |

### 4.3 Índices socioeconómicos

- `estu_inse_individual`: índice numérico del evaluado, rango 1-100 en D5 p.15, 2014-2 en adelante. En nuestros archivos locales falta en 2021-1. Mi cálculo sobre los archivos completos da media de 49,4 a 52,0 y desviación de 8,7 a 9,7 en **todos** los segundos semestres desde 2014-2. Eso sugiere que se normaliza en cada periodo, de modo que sirve para comparar posiciones dentro del periodo y no niveles entre años. El PDF no lo aclara.
- `estu_nse_individual`: nivel 1 a 4 (D5 p.15). Hasta 2018-2 los valores se escriben `NSE1` a `NSE4` y desde 2019-1 como dígito `1` a `4`. D8 p.1-2 lo describe así:
  - NSE 1: sin computador ni internet y madre con primaria como máximo nivel.
  - NSE 2: lavadora y TV de pago, madre con bachillerato.
  - NSE 3: microondas o gas y consumo diario de carne y lácteos.
  - NSE 4: computador, automóvil, internet, consola y padres con educación profesional o posgrado.
- `estu_nse_establecimiento`: nivel del colegio, 1-4 (D5 p.15), 2016-1 en adelante, ausente en 2021-1.
- Para los individuales de 2023 en adelante, INSE y NSE están en blanco, igual que todo el cuestionario (ver sección 5).

### 4.4 Colegio

| Concepto | Columnas | Periodos |
|---|---|---|
| Códigos | `cole_cod_icfes` (2000-1 a 2009-1) y `cole_codigo_icfes` (2009-2 en adelante), código ICFES de **sede-jornada** [D5 p.13]; `cole_cod_dane_institucion` (2005-1 a 2009-1); `cole_cod_dane_establecimiento` y `cole_cod_dane_sede` (2009-2 en adelante) | |
| Municipio del colegio | Nombre `cole_mcpio_ubicacion` (2000-1 a 2004-2 y 2009-2 en adelante); código `cole_cod_mcpio_ubicacion` (2006-1 en adelante). **En 2005-1 y 2005-2 no hay ninguno** | |
| Características | `cole_naturaleza` (oficial o no, 2005-1 en adelante); `cole_calendario` (2000-1 en adelante); `cole_caracter`; `cole_bilingue`; `cole_jornada`; `cole_genero` (2005-1 en adelante); `cole_area_ubicacion` (2005-2 y 2009-2 en adelante); `cole_sede_principal` (2009-2 en adelante) | |
| Pensión | `cole_valor_pension` (2000-1 a 2009-1); `estu_valorpensioncolegio` (2009-2 a 2016-2) | |

---

## 5. Qué hay de nuevo en 2023-2025

Los seis archivos de DataIcfes (descargados el 2026-12-03, con `SHA256SUMS`) tienen separador `;`, UTF-8 con BOM y cabecera en minúsculas. Tienen 84 columnas en 2023-1 y 2023-2, 85 en 2024-1 a 2025-1 y 92 en 2025-2 (verificado en cabeceras).

Comparación con nuestros archivos locales 2022-1 y 2022-2 (81 columnas):

**Columnas que dejan de venir:** `estu_estadoinvestigacion` (estado de investigación jurídica, valores "PUBLICAR" o "validez oficina jurídica", D5 p.15) y `percentil_especial_global` (no documentado).

**Columnas que aparecen frente a nuestros archivos 2022:** `estu_agregado`, `estu_discapacidad`, `estu_grado`, `estu_repite` y `estu_etnia`. Atención: DN p.43-44 las lista también para periodos anteriores (desde 2014-2 o 2016-1), así que no son novedad de ICFES sino que **nuestros archivos locales 2016-2022 son anteriores a esa actualización**. Habría que volver a bajarlos. DN p.46 dice que `estu_repite` se actualizó para 2016-1 a 2024-2 en mayo de 2026.

**Novedades reales:**

- `estu_agregado` (S/N): marca los evaluados que cuentan en el informe nacional [DN p.37]. En todos los archivos 2023-2025 es `N` para todos los individuales y también para el 2 % de los estudiantes del semestre 2 y cerca del 40 % de los del semestre 1. Es el mejor filtro de universo oficial.
- `estu_grado`: grado matriculado en SIMAT. Valores dominantes: `11` (cerca del 90 % de los estudiantes del semestre 2) y `26` (cerca del 10 %; en 2023-1 es el 26 %). El PDF no etiqueta los valores. Según SIMAT y el MEN (fuera de los PDF), 26 es un ciclo de educación de adultos, y el diccionario del proyecto también lo trata como "adult cycle 26". En archivos anteriores no se pueden separar.
- `estu_repite`: código del estudiante repetidor; "0" significa que no ha repetido [DN p.39]. Sirve para rastrear a la misma persona entre periodos. Las demás claves cambian en cada periodo.
- `estu_grupoetnia` desde 2023-2, agrupa la pertenencia étnica [DN p.46]. Valores en los archivos: `NINGUNO`, `NEGRO AFRODESCENDIENTE`, `INDIGENA`, `RAIZAL`, `PALENQUERO`, `COMUNIDAD ROM`.
- `cole_jornada`: DN p.46 dice que se incluye en 2024-1. En realidad la columna está en todos los archivos desde 2009-2 y el PDF no explica la diferencia.

**Cambios de codificación de la etnia (verificado en archivos completos):**

| Periodo | `estu_tieneetnia` | `estu_etnia` | `estu_grupoetnia` |
|---|---|---|---|
| 2023-1 | `Si` / `No` | Nombre del grupo (por ejemplo "Afrodescendiente", "Wayúu") | No existe |
| 2023-2 | No existe | Nombre del grupo | Sí |
| 2024-1 | Casi vacía (una sola fila con `Si`) | Nombre del grupo | Sí |
| 2024-2 a 2025-2 | Blanco o `S` (el "No" es el blanco) | Nombre del grupo | Sí |

El cargador del proyecto (`ALIASES["ethnic"]`) toma `ESTU_ETNIA` primero, así que obtendría el nombre del grupo y no la bandera. Para un indicador homogéneo conviene `estu_grupoetnia` desde 2023-2.

**Siete preguntas nuevas, solo en 2025-2** (`DN p.37-41`, `p.46`; verificado en el archivo completo de 576.213 filas):

| Columna | Pregunta | Valores | Vacías |
|---|---|---|---|
| `fami_numhermanos` | Hermanos | 0, 1, 2, 3, "4 o más" (118.663 con 0) | 32.389 |
| `fami_posicionhermanos` | Posición entre hermanos | El/La mayor, En medio, El/La menor | 151.210 (probablemente incluye a los hijos únicos; 118.663 declaran 0 hermanos) |
| `estu_comunidadcampesina` | ¿Usted o su comunidad es campesina? | `SI` 129.807, `NO` 414.017 | 32.389 |
| `estu_numhijos` | Hijos | 0 (529.248), 1, 2, 3, "4 o más" | 32.389 |
| `estu_horastrabnoremu` | Horas semanales de trabajo no remunerado | 0, "Menos de 10", "Entre 11 y 20", "Entre 21 y 30", "Más de 30" | 40.359 |
| `estu_tiempocasaacole` | Tiempo de la casa al colegio | "Menos de 15 minutos", "Entre 15 y 30", "Entre 30 minutos y una hora", "Más de una hora" | 32.427 |
| `estu_desplazacolegio` | Medio de transporte al colegio | A pie o en bicicleta; transporte escolar o particular; bus o transporte público; otro (burro, caballo, canoa, lancha) | 32.427 |

Los 28.832 individuales están en blanco en las siete. Entre los estudiantes, unos 3.500 no contestaron la mayoría; `estu_horastrabnoremu` tiene 11.527 en blanco y `fami_posicionhermanos` 122.378.

**Discrepancia dentro de ICFES.** El historial (DN p.46) dice que estas variables se agregan a 2025-1 **y** 2025-2, pero la grilla de disponibilidad (DN p.43-44) las marca en un solo periodo y el archivo **2025-1 no las trae** (85 columnas, igual que 2024). Verificado en la cabecera. Por ahora solo 2025-2 tiene las preguntas nuevas.

**Dos cambios que afectan cualquier serie:**

- `fami_educacionmadre/padre` incluyen la opción "No aplica" además de "No sabe" [DN p.39]; en D5 p.4 solo estaba "No sabe".
- Las preguntas familiares y el INSE están **en blanco para todos los individuales**. Un ejemplo: en 2023-1 solo 19.377 de 77.555 filas tienen INSE.

---

## 6. Qué tenemos y qué existe

### 6.1 Lo que carga el proyecto hoy

Salida de `panel/dataicfes.py` (diccionario `ALIASES`) y de los módulos que lo completan. Cubre 2000-1 a 2025-2: 13.548.349 estudiantes de colegio en `Students`. 2023-1 a 2025-2 se cargaron el 3 de diciembre de 2026 sin los 287.377 individuales.

| Tabla | Campos y columna de ICFES de donde salen |
|---|---|
| `Students` | `id` (`ESTU_CONSECUTIVO`); `exam_period_id` (`PERIODO`); `school_id` (`COLE_COD_DANE_ESTABLECIMIENTO` o `COLE_COD_DANE_INSTITUCION`, 2005-1 en adelante); `municipality_id` (código `COLE_COD_MCPIO_UBICACION` desde 2006-1; por nombre en 2000-2004 y 2009-2; por el código ICFES del colegio en otros casos; **si todo falla, por el municipio del sitio de examen**); `sex_id` (`ESTU_GENERO`); `birth_year` (`ESTU_NACIMIENTO_ANNO` o `ESTU_FECHANACIMIENTO`). Añadidos por otros módulos: `area` (`COLE_AREA_UBICACION`) y `site_code` (`COLE_COD_DANE_SEDE`) en `panel/schools.py`; `taker_type` (`ESTU_ESTUDIANTE`), `residence_municipality_id` (`ESTU_COD_RESIDE_MCPIO`), `inse` (`ESTU_INSE_INDIVIDUAL`), `school_nse` (`ESTU_NSE_ESTABLECIMIENTO`) en `panel/takers.py` |
| `StudentScores` | `math`; `critical_reading` (`PUNT_LECTURA_CRITICA` o `PUNT_LENGUAJE`); `social_citizenship` (`PUNT_SOCIALES_CIUDADANAS`, `PUNT_CIENCIAS_SOCIALES`, `PUNT_C_SOCIALES`, o el promedio de historia y geografía); `natural_sciences` (`PUNT_C_NATURALES` o el promedio de biología, química y física); `english` (`PUNT_INGLES` o `PUNT_IDIOMA`); `global_score` (`PUNT_GLOBAL`); `global_mean` (promedio simple de las cinco). Se anula `-1` y los exámenes con todas las pruebas en 0 |
| `StudentHousehold` | `stratum`, `persons_in_household`, `rooms`, `floor_type`, `has_internet`, `has_computer`, `has_car`, `has_washing_machine`, `mother_education`, `father_education`, `ethnic_group`, `work_hours_per_week`, `income_bracket_id` (solo 2009-2 a 2016-2) |
| `StudentPractices` | `books_at_home` (2015-1 en adelante), `reading_for_pleasure` e `internet_hours_per_day` (2017-1 en adelante) |
| `StudentOrigin` (`panel/saber_origin.py`) | `ESTU_NACIONALIDAD`, `ESTU_TIPODOCUMENTO`, `ESTU_PAIS_RESIDE` |
| `Schools` | DANE del establecimiento, nombre, municipio, `COLE_NATURALEZA`, `COLE_AREA_UBICACION` |
| `MunicipalScoresMicro` | Media y z de matemáticas y del global (`COALESCE(global_score, global_mean)`) por municipio del colegio y periodo |

Observaciones sobre lo que se carga:

- Varias columnas de `StudentHousehold` guardan el **texto o código crudo**: `mother_education`, `father_education`, `persons_in_household`, `rooms`, `floor_type`, `ethnic_group`, `work_hours_per_week`. Mezclan tres esquemas de códigos (números 0-8 hasta 2004-1, números 9-17 y 99 en 2008-2009, texto desde 2009-2) y no se pueden comparar entre generaciones sin una tabla de equivalencias.
- El comentario de `ALIASES["income"]` dice que 2000-2009 no tienen diccionario. Ya sí: D2 p.4 (códigos 0-9) y D3 p.6 (códigos 1-7). El ingreso quedó sin cargar para 2000-1 a 2004-1 y 2008-1 a 2009-1.
- `global_mean` incluye solo cinco pruebas. Antes de 2014-2 deja fuera filosofía, y en 2000-2006 mezcla puntajes de inglés, francés y alemán.
- `ExamPeriods.calendar` se calcula con la paridad del periodo (termina en 1 = B). Es el semestre, no el calendario del colegio.

### 6.2 Útil que existe en los archivos locales y no se carga

| Grupo | Columnas concretas | Periodos |
|---|---|---|
| Resultados | `percentil_global`, `percentil_matematicas`, `percentil_lectura_critica`, `percentil_c_naturales`, `percentil_sociales_ciudadanas`, `percentil_ingles` | 2016-1 a 2025-2 |
| Resultados | `desemp_matematicas`, `desemp_lectura_critica`, `desemp_c_naturales`, `desemp_sociales_ciudadanas`, `desemp_ingles` | Los cuatro primeros desde 2016-1; inglés desde 2007-2 |
| Resultados | `recaf_punt_matematicas`, `recaf_punt_lectura_critica`, `recaf_punt_c_naturales`, `recaf_punt_sociales_ciudadanas`, `recaf_punt_ingles`. **Es el único puente** entre la escala vieja y la nueva | 2012-1 a 2014-1 |
| Resultados | `punt_razona_cuantitativo`, `punt_comp_ciudadana`, `decil_*` | 2014-2 y 2015-2 |
| Resultados | `punt_filosofia`, `punt_interdisc_violenciaysoc`, `punt_interdisc_medioambiente`, `punt_profundiza_*`, `estu_puesto` | Hasta 2014-1 (el puesto hasta 2015-2) |
| Colegio | `cole_calendario` (el calendario real del colegio), `cole_jornada`, `cole_caracter`, `cole_bilingue`, `cole_genero`, `cole_sede_principal`, `cole_valor_pension` y `estu_valorpensioncolegio` | Según columna |
| Residencia | `estu_areareside` (cabecera o rural, 2010-1 a 2016-2), `estu_area_reside` (2008-1 a 2009-1) | |
| Hogar | `fami_ocupacionmadre/padre`, `fami_trabajolabormadre/padre`, `fami_nivelsisben`, `fami_situacioneconomica`, `fami_tienemotocicleta`, `fami_tieneconsolavideojuegos`, `fami_tienehornomicroogas`, `fami_tieneserviciotv`, `fami_comecarnepescadohuevo`, `fami_comecerealfrutoslegumbre`, `fami_comelechederivados`, `fami_numhermanos` | Según columna |
| Estudiante | `estu_tiporemuneracion`, `estu_recibesalario`, `estu_vecespresentoexamen`, `estu_pilopaga`, `estu_generacione`, `estu_privado_libertad` | Según columna |
| Muestra de antecedentes y expectativas (≈ 10 %) | `estu_reprobo*`, `estu_anospreescolar`, `estu_anoscolegioactual`, `estu_cuantoscolegioestudio`, `estu_seretirocolegio`, `estu_razonretirocolegio`, `estu_totalalumnoscurso`, `estu_cod_iesdeseada`, `estu_cod_programadeseado`, `estu_punt_esperado_*`, `estu_salario_esperado*` | 2009-2 a 2015-1; expectativas 2013-1 a 2014-2 |
| Solo en 2023-2025 | `estu_agregado`, `estu_estudiante` (ya leída), `estu_grado`, `estu_discapacidad`, `estu_repite`, `estu_grupoetnia`, y las siete de 2025-2 | |

2023-2025 ya están cargados (3 de diciembre de 2026). El cargador deja fuera las filas `INDIVIDUAL`, así que el municipio de los individuales no entra. Sigue pendiente la etnia (sección 5): `estu_grupoetnia` no se carga.

---

## 7. Trampas para el análisis

1. **Rupturas de escala.** Los puntajes solo son comparables dentro de la misma estructura [D1 p.5]. Hay dos rupturas: 2005-1 y 2014-2. Dentro de 2014-2 a 2025-2 la escala está fija, pero la media no queda en 50 ni en 250 (media global entre 246 y 258). Para periodos distintos hay que usar posiciones relativas o z-scores dentro del periodo, como ya hace el proyecto.
2. **Global ponderado.** `punt_global` existe solo desde 2014-2 y ponderado 3-3-3-3-1. El `global_mean` del proyecto es promedio simple y para años anteriores no lo reproduce. Ni el global original ni la fórmula existen para 2012-1 a 2014-1 salvo vía `recaf_punt_*`.
3. **Códigos de dato faltante.** Una celda en blanco significa "no contestó" y es distinta de "No", "Ninguno" o "No sabe" [D2 p.5]. Otros códigos: `-1` en idioma o inglés (no contestó ninguna pregunta [D2 p.5, DN p.42]); `0` en todas las pruebas (examen no presentado o anulado); `99` (no sabe); `@` y `*` sin definición (2001-2); "No aplica" (2023 en adelante); `99999` como municipio extranjero [D5 p.2]. En 2009-1 las notas usan coma decimal (`39,07`) y en 2004-2 punto (`41.46`). En 2005-2007 el `-1` marca una prueba sin calificar (nota del proyecto).
4. **Universo.** Los archivos locales 2009-2022 son casi solo `ESTUDIANTE` (entre 0 y 8 filas con `INDIVIDUAL`, verificado con búsqueda de texto). Los de 2023-2025 incluyen individuales y, en el semestre 1, son la mayoría. Para series comparables filtrar con `estu_estudiante = 'ESTUDIANTE'` o con `estu_agregado = 'S'`. Además, `estu_grado = 26` (ciclo de adultos) es cerca del 10 % de los estudiantes en los semestres 2 de 2023-2025, y más en el semestre 1. En 2006-2 todas las filas traen `estu_estudiante = 1`, que D3 p.1 etiqueta "Individual" (inconsistente). Por eso `Students.taker_type` casi no varía hasta 2022. Si `SaberSelection.outside_share` se calcula con él, conviene revisarlo (no lo verifiqué).
5. **Semestre contra calendario.** Ver 1.5: `ExamPeriods.calendar` es la paridad del periodo. El calendario del colegio está en `cole_calendario`, que no se carga.
6. **Códigos categóricos que cambian.** Educación de los padres (0-8 en 2000-2004, 9-17 y 99 en 2008-2009, texto después). Hogar: personas en número (2000-2009), en palabras (2009-2 a 2016-2) y en bandas "1 a 2, 3 a 4…" desde 2017-1 [D5 p.3]. Cuartos: de 1 a 10 o más y luego "Seis o más" desde 2017-1 [D5 p.4]. Ingreso: desaparece en 2017-1. NSE: `NSE2` hasta 2018-2 y `2` desde 2019-1. Etnia: tres esquemas (sección 5).
7. **INSE.** Se ve normalizado dentro de cada periodo (media ≈ 50 en todos). No sirve para medir ganancias de nivel socioeconómico entre años. No hay INSE ni NSE en 2021-1 local ni para individuales.
8. **Identificadores de la persona.** `estu_consecutivo` lleva el periodo adentro (por ejemplo `SB11202437197718`; en 2006-2 usa `SABER11…`). Es único dentro de cada archivo salvo en 2025-2, donde hay 2 ids duplicados, pero **no identifica a la persona** entre periodos: quien repite tiene un id nuevo. El nexo entre periodos está en `estu_repite` (código de repetidor). El vínculo con Saber Pro tiene llaves aparte en DataIcfes [D1 p.11].
9. **Identificadores del colegio.** Hay tres códigos: el ICFES (de **sede-jornada**, así que un colegio con jornada mañana y tarde tiene dos), el DANE del establecimiento y el DANE de la sede. Desde 2009-2 vienen los dos DANE; en 2005-1 a 2009-1 solo el de "institución"; en 2000-1 a 2004-2, ninguno. El DANE de establecimiento tiene 12 dígitos. En las filas que vi, los dígitos 2 a 6 coinciden con el municipio (por ejemplo `120238000896` con `20238`). Hay establecimientos con sedes urbanas y rurales (5.840 en el diccionario del proyecto).
10. **Tres municipios.** `cole_cod_mcpio_ubicacion` (colegio), `estu_cod_reside_mcpio` (residencia) y `estu_cod_mcpio_presentacion` (sitio de examen). Según archivos completos de cinco periodos (2010-2, 2012-2, 2015-2, 2018-2, 2022-2), el colegio coincide con el sitio de examen entre 83,0 % y 84,6 % de las filas y con la residencia entre 92,8 % y 96,3 %. En 2023-2, 84,7 % y 96,1 %. El proyecto usa el municipio del colegio y, si falta, **cae al del sitio de examen**: con los individuales de 2023-2025 (que no tienen colegio) esto asignaría su municipio de examen sin avisar.
11. **Formato de códigos de municipio.** Las filas de 2023-2025 escriben `5001` por `05001` (Medellín). El archivo 2006-2 mezcla `08758` y `8001`. Hay que rellenar a cinco dígitos antes de unir con DANE. En 2000-1 a 2004-2 y en 2009-2, el municipio del colegio va por nombre.
12. **Formato de archivo.** `SB11_20001.txt` termina las líneas con CR solo (sin LF): `wc -l` da 0 y `awk` ve una línea. Hay BOM al inicio en 2006-1 a 2009-1 y en los archivos nuevos. Las cabeceras vienen en mayúsculas o minúsculas según el periodo. Los archivos de 2000 a 2005 pueden estar en Latin-1. 2000-1 a 2005-2 usan `|`; 2006-1 a 2022-2 usan `¬` salvo 2019-1 (`|`); 2023-2025 usan `;`.
13. **Huecos y duplicados.** Falta el archivo 2003-1. Los archivos de la API (`datos.gov.co`) duplican los periodos `20194` y `20224` (nota del proyecto); en los archivos locales de ICFES no hay ids duplicados en 2000-2, 2005-2, 2006-2, 2009-2, 2012-2, 2016-2, 2018-2, 2019-2, 2021-2 y 2022-2.
14. **Archivos locales contra catálogo.** DN p.43-45 marca `estu_agregado` y `estu_grado` en 23 periodos (todos desde 2014-2) y `estu_discapacidad` y `estu_repite` en 20 (desde 2016-1, si son consecutivos; el texto no alinea las columnas). Nuestros archivos 2016-2022 no los traen. Antes de concluir "esa variable no existe en 2019", conviene volver a bajar el periodo de DataIcfes.

---

## Lo que no pude comprobar

- Dónde dice ICFES que 2000-1 a 2004-2 y 2008-1 a 2009-1 tienen códigos sin documentar (sección 3.3).
- Qué escala tienen las notas `recaf_punt_*` y contra qué población se calculan los percentiles.
- Qué significan los valores de `estu_grado` fuera de 11.
- Por qué DN p.46 dice que 2025-1 recibió las siete preguntas nuevas si el archivo no las trae.
- Si `Students` incluye 2000-1 (el archivo usa saltos de línea CR y no se verificó la carga en la base).
