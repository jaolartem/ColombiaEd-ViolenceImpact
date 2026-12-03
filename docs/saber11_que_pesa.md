# Qué pesa en el puntaje de Saber 11: todas las preguntas del ICFES, periodo por periodo (1996-2025)

Decisión 110 en `research/decisions.csv`.
- **Código:** `panel/saber11_drivers.py`.
- **Resultados:**
  - `research/saber11_drivers.csv`: cada pregunta en cada periodo;
  - `research/saber11_drivers_topics.csv`: las preguntas agrupadas por tema.

## 1. La pregunta

¿Cuál de los datos que el ICFES pide a cada estudiante se relaciona más con su puntaje, y cuál menos? Se responde
para cada uno de los 60 periodos, con todas las preguntas de ese periodo y antes de suponer nada. En particular,
sirve para verificar si la educación de la madre es lo más importante.

## 2. Qué entra

- **Preguntas.** Todas las columnas del archivo DataIcfes de cada periodo que son preguntas al estudiante o sobre su
  hogar (ESTU_, FAMI_, ECON_), tal como vienen. Cada respuesta es su propia categoría.
  - El blanco cuenta como una respuesta más ("sin respuesta"), porque no contestar también dice algo.
  - Una respuesta que da menos del 0,5 % de los estudiantes va a "otra".
  - **Edad:** año del examen menos año de nacimiento. En 1996-1999, donde no hay año de nacimiento, se usa la edad
    que trae el archivo.
- **Lo que no entra**, con su motivo, por periodo, en `output/saber11/drivers/columns_<periodo>.csv`:
  - identificadores, códigos y nombres;
  - lo que sale del propio examen (puntajes, niveles, percentiles, puesto, puntaje esperado);
  - los índices que calcula el ICFES (INSE, NSE);
  - **Ser Pilo Paga y Generación E**, que se otorgaban por el puntaje mismo: no pueden explicarlo;
  - preguntas que casi nadie contesta o que todos contestan igual.
- **Lo del colegio.** Los datos del colegio (sector, jornada, calendario…) y el valor de la pensión no son preguntas
  sobre el estudiante. Entran solo como un bloque al final, para ver cuánto agregan.
- **Puntaje.** Promedio de las cuatro pruebas que tienen todos los periodos: matemáticas, lectura, sociales y
  ciencias. Cada periodo se analiza solo, así que la escala de cada año no importa.

## 3. Cómo se mide

Para cada pregunta se calculan tres cosas:

| Medida | Qué dice |
|---|---|
| **Por sí sola** | Qué parte de las diferencias de puntaje explica ella sola (R²) |
| **Única** | Cuánto se pierde si se saca del modelo que tiene todas las demás |
| **Shapley (la que ordena)** | Su parte justa de lo que explican todas juntas |

Sobre Shapley:
- Es el promedio de lo que agrega cuando entra en 200 órdenes al azar.
- Las partes suman el total, así que se pueden sumar por tema.
- Dos preguntas que dicen lo mismo (educación de la madre y del padre) se reparten lo que comparten.

**Significancia.** Se calcula la prueba F de la parte única de cada pregunta. Con medio millón de estudiantes por
periodo, casi todas dan p prácticamente 0: estadísticamente "significativas" lo son casi todas. Por eso lo que
importa es **cuánto** explican, no si son significativas.

## 4. Resultados (segundo semestre de cada año)

**Cuánto explican todas las preguntas juntas:**
- entre 25 % y 37 % de las diferencias de puntaje entre estudiantes;
- desde 2014 sube a 33-37 %;
- el sector, la jornada y el calendario del colegio agregan solo 1 a 3 puntos más.

Lo del colegio que no está en estas variables (qué colegio es, sus profesores) y el municipio son el paso
siguiente, con modelos multinivel.

**Peso de cada tema por época** (% de lo que explican todas las preguntas juntas; promedio de los años de cada época):

| Tema | 1996-99 | 2000-05 | 2006-09 | 2010-14 | 2014-16 | 2017-25 |
|---|---|---|---|---|---|---|
| Edad | 27 | 15 | 12 | 15 | 16 | 11 |
| Educación de la madre | 12 | 16 | 14 | 11 | 13 | 8 |
| Educación del padre | 10 | 11 | 7 | 10 | 11 | 7 |
| **Educación de los padres (juntas)** | **22** | **27** | **21** | **21** | **24** | **15** |
| Bienes y servicios del hogar | 1 | 2 | 11 | 19 | 15 | 15 |
| Estrato y SISBEN | 0 | 7 | 21 | 16 | 12 | 3 |
| Ingreso del hogar | 19 | 15 | 8 | 8 | 0 | 4 |
| Tamaño del hogar y hermanos | 12 | 17 | 18 | 1 | 4 | 2 |
| Grado y trayectoria escolar | 0 | 0 | 3 | 9 | 13 | 9 |
| Planes y aspiraciones | 8 | 17 | 5 | 1 | 0 | 0 |
| Trabajo de los padres | 0 | 6 | 2 | 6 | 0 | 7 |
| Libros en el hogar | – | – | – | – | 10 | 6 |
| Hábitos (lectura, internet) | – | – | – | – | – | 8 |
| Alimentación | – | – | – | – | – | 6 |
| Etnia y comunidad | 0 | 1 | 1 | 2 | 4 | 6 |
| Sexo | 6 | 3 | 3 | 3 | 2 | 2 |
| Trabajo del estudiante | 3 | 2 | 1 | 2 | 0 | 4 |

Un 0 o una raya quiere decir que ese periodo no hizo la pregunta. Los pesos se reparten entre las preguntas que
existían, así que un tema "pesa" más en las épocas con menos preguntas.

### ¿Es la educación de la madre lo más importante?

**Por sí sola, sí.** Es la pregunta individual que más explica el puntaje en 20 de los 30 años (segundo semestre).
Explica por sí sola entre el 10 % y el 17 % de las diferencias.

**Junto con todo lo demás, queda entre el 1.º y el 6.º puesto**, con mediana 3.º, porque comparte mucho con:
- la educación del padre;
- el estrato;
- los bienes del hogar.

**La educación de los dos padres sumada es el tema que más pesa en casi todas las épocas.** La excepción es
1996-1999, donde la edad pesa más.

### Lo que no se esperaba

- **La edad pesa casi tanto como la educación de los padres.** No es la edad en sí: un estudiante mayor de lo
  esperado para el grado ha repetido, entrado tarde o interrumpido sus estudios. Es la huella de la trayectoria
  escolar, que también es desigual.
- **El grado** (desde 2014-2) separa a quienes presentan desde otros grados o ciclos (por ejemplo, educación de
  adultos) y pesa 9-13 %.
- **Lo que menos pesa:** las razones para escoger carrera o institución (2010-2014), las preguntas de reprobar cada
  grado (cada una menos del 0,1 %), discapacidad, nacionalidad y tiempo de la casa al colegio.

## 5. Advertencias

- **2007-2.** Los que dejaron el estrato en blanco (31 %) tienen otra distribución de puntaje: media 49,6 y
  desviación 6,3, frente a 42-43 y 3,7. Parece un grupo calificado en otra escala. El 53 % del "estrato" ese año es
  ese artefacto, no el estrato. **Hay que revisarlo.**
- **Primer semestre.** Es sobre todo calendario B y se analiza aparte: lo explicado sube a 55-60 %, y el grado y la
  educación de los padres pesan más.
- **Relación, no causa.** Esto mide qué se relaciona con el puntaje, no qué lo causa.

## 6. Relación con el índice socioeconómico (decisión 109)

El índice no se construye escogiendo las preguntas que más predicen el puntaje. Si así fuera, decir luego que "el
índice explica el puntaje" sería circular. Este análisis lo complementa:

- **Pesa en el puntaje, pero no es parte del nivel socioeconómico del hogar:**
  - la edad y la trayectoria escolar;
  - el sexo;
  - la etnia;
  - el trabajo del estudiante;
  - los hábitos.

  Son otras vías de la desigualdad y deben entrar junto al índice, no dentro de él.
- **Está en el índice y pesa poco en el puntaje:**
  - motocicleta;
  - vivienda propia;
  - hacinamiento.

  También pesaban poco en el índice mismo.
