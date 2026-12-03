# Índice socioeconómico propio de Saber 11 (1996-2025)

Qué es, de dónde sale cada dato, qué se combina y por qué la combinación es válida. Decisión 109 en
`research/decisions.csv`.

## 1. Para qué

ICFES publica su propio índice (INSE) solo desde 2014-2, y lo cambia de cálculo entre épocas. Para contar la historia
del estudiante y de su hogar desde 1996 hace falta un índice:
- hecho con las respuestas de cada hogar (lavadora, computador, cuartos, educación de los padres…);
- comparable de un año a otro;
- llevado al municipio y ajustado a lo que dicen DANE y DNP.

## 2. Fuente única de las respuestas

- **Origen.** Las 60 copias por periodo de DataIcfes (decisión 108; `research/saber11_sources.csv`, con su SHA-256).
- **Copia de trabajo.** `panel.dataicfes` guarda las respuestas del hogar tal como vienen, en
  `output/saber11/answers/<periodo>.parquet`.
- **Exclusiones.** Ya están fuera los inscritos INDIVIDUAL.
- **Nada más entra al índice.**

## 3. De respuestas a ítems comunes: `research/ses_crosswalk.csv`

Cada fila dice:
- qué columna;
- en qué periodos;
- qué respuesta;
- a qué ítem y valor común pasa;
- de qué diccionario sale la regla.

Los diccionarios son: DN (diccionario DataIcfes, abril de 2026) y D3, D4 y D5 (diccionarios ICFES por época).

Reglas:
- **Respuesta sin regla = dato faltante.** Así pasa con el blanco, "no sabe", "no aplica" y los códigos sin
  documentar. Nunca se adivina.
- **Mismo ítem solo si es la misma pregunta.** Por ejemplo, tener automóvil, computador, internet, lavadora o TV
  cerrada, o la educación de los padres en cuatro niveles. Esos ítems compartidos son los **anclas** que hacen
  comparables los años.
- **Si la pregunta cambió, es otro ítem**, con sus propios parámetros:

  | Pregunta | Por qué es otro ítem |
  |---|---|
  | Horno microondas o a gas (2017+) | Junta dos aparatos que antes eran preguntas aparte |
  | Tamaño del hogar en rangos (2017+) | Desde 2017 se pregunta en rangos ("3 a 4"), no en número |
  | Ingreso de 1997-2 a 1999-1 y 2003-2 | Solo usa los códigos 0 a 4: otra escala sin documentar |

- **Educación de los padres.** De 1996 a 2009, DataIcfes la trae ya en 4 niveles: primaria, secundaria, técnico,
  universitario. Desde 2010 viene en detalle y se lleva a esos mismos 4 niveles: incompleta o completa van al
  mismo nivel, y "ninguno" va con primaria.
- **Ingreso.** Las bandas en salarios mínimos se juntan en 6: menos de 1, 1-2, 2-3, 3-5, 5-7 y 7 o más, que son
  las que todas las épocas pueden dar.
- **Estrato.** 1, 2, 3, y 4 a 6 juntos. "Sin estrato" queda faltante.
- **SISBEN 2006-2009.** El diccionario solo dice "Texto". Los códigos se **dedujeron** comparando la distribución
  con la de 2010-2014, que sí está rotulada:
  - 5 es "no clasificada" (34 % frente a 29 %);
  - 4 es "otro nivel", que queda faltante.

  Está marcado en la tabla como deducido.
- **Hacinamiento.** Personas del hogar sobre cuartos donde se duerme. Es la misma pregunta en 2006-2009
  (dormitorios) y desde 2010 ("¿en cuántos cuartos duermen?"). Se corta en 1, 2 y 3 personas por cuarto.

Cuántos estudiantes contestan cada ítem en cada periodo: `research/ses_index/item_coverage.csv`.

## 4. Modelo (`panel/ses_calibrate.R`, paquete mirt 1.48)

- **Tipo de modelo.** Modelo de respuesta graduada: logístico de dos parámetros para los ítems sí/no. Tiene un solo
  rasgo latente.
- **Parámetros de cada ítem.** Son iguales en todos los periodos. Eso es lo que hace comparable la escala.
- **Medias por periodo.** Cada periodo tiene su media, estimada por regresión latente sobre el periodo, con varianza 1.
- **Escala.** 2025-2 tiene media 0 y desviación 1.
- **Muestra para estimar.** 4.000 estudiantes al azar por periodo, con al menos 2 ítems respondidos: 240.000 en
  total, 36 ítems. Semilla 20261203.
- **Convergencia.** 63 iteraciones.
- **Puntaje de cada estudiante** (`panel/ses_index.py score`). Es la media posterior (EAP), con los parámetros fijos
  y la media de su periodo como previa.
  - Se calcula también su error.
  - Quedan con índice 15.693.539 de 15.833.739 estudiantes. El resto no contestó ninguna pregunta del hogar.

Lo que pesa más (carga factorial):

| Carga | Ítems |
|---|---|
| 0,80 a 0,87 | Internet, computador, alcantarillado (2008), SISBEN |
| 0,75 a 0,80 | Ingreso, educación de los padres, estrato, automóvil, nevera, lavadora, acueducto |
| Casi 0 | Vivienda propia (0,10) |
| Negativa | Motocicleta (-0,14) |

La moto en Colombia es un bien de hogares de ingreso medio-bajo.

## 5. Verificación

Desde 2014-2 el índice se compara con el INSE de ICFES, estudiante por estudiante: la correlación va de 0,90 a
0,97 por periodo (`research/ses_index/check_inse.csv`). El INSE no existe antes, así que **de 2014 hacia atrás el
índice propio es lo único comparable**.

## 6. Límites (para leer bien los resultados)

- **2004-2 a 2007-2.** DataIcfes trae casi en blanco los bienes del hogar. El índice se apoya en 2 o 3 ítems, con
  un error de 0,57 a 0,61, frente a 0,30-0,35 desde 2008. Sirve para promedios de colegio y municipio, no para
  comparar estudiantes uno a uno.
- **1996-2005.** Solo hay educación e ingreso de los padres, estrato (desde 2000), alfabetismo y vivienda propia.
  El enlace con los años siguientes descansa en la educación de los padres, el estrato y el ingreso.
- **Primer semestre.** Es sobre todo calendario B, con muchos colegios privados de élite, así que su media es mucho
  más alta (alrededor de +1). Comparar periodo con periodo solo dentro del mismo semestre.
- **Varianza.** El modelo supone la misma varianza en todos los periodos. Es una simplificación.
- **Tendencia.** En el segundo semestre la media baja de -0,24 (1996) a -0,57 (2010) y sube a 0 (2025). La caída es
  compatible con la ampliación de la cobertura: llegan al examen hogares más pobres. Aun así, debe leerse con
  cuidado, porque los ítems de 1996-2005 son pocos.

## 7. Municipio ajustado a DANE y DNP (`panel/ses_municipal.py`, `panel/ses_fayherriot.R`)

**Qué se une y por qué se puede unir:** todos usan el código DIVIPOLA del DANE para el municipio.

- **Estudiantes.** El índice se une a `Education_Outcomes.Students` por `id = ESTU_CONSECUTIVO` y periodo. En los
  archivos, el segundo semestre de 2019-2022 es 20194…20224.
- **Municipio.** Es el de residencia del estudiante. Cuando falta (todo 1996-2005), se toma el del colegio.
- **Estimación directa por municipio y año.** Media del índice, con varianza var/n más el error de medida medio / n.
- **DANE, censo 2018** (`structural_violence.Census2018Municipal`): IPM, viviendas en estrato 1-2, con internet,
  con piso de tierra y con alcantarillado.
- **DNP TerriData** (`territorial_context.MunicipalIndicators`), valor del mismo año:
  - ingresos tributarios por persona (log);
  - penetración de internet fijo;
  - cobertura neta en media;
  - cobertura de acueducto.

  Una variable entra un año solo si la tiene el 95 % de los municipios.
- **Modelo Fay-Herriot por año** (paquete sae, REML). El valor ajustado acerca la media directa a lo que predicen
  DANE y DNP, tanto más cuanto menos estudiantes tiene el municipio. Los municipios sin estudiantes ese año reciben
  la predicción.

**Resultado.** Las variables de DANE y DNP explican:
- del 34 al 56 % de la diferencia entre municipios en 1996-2007;
- del 68 al 75 % desde 2008.

En 2024:
- Bogotá queda igual (84.209 estudiantes).
- Los 76 municipios con menos de 30 estudiantes se mueven en promedio 0,13 hacia la predicción.

Archivos: `research/ses_index/municipal_ses.csv` y `municipal_fit.csv`, con las variables y los coeficientes de cada
año.

## 8. Siguiente

- Clasificar colegios por vulnerabilidad con el índice de sus estudiantes.
- Descomponer qué pesa en el puntaje: individuo, colegio y municipio.
- Cruzarlo con la estructura productiva (coca, cultivos, minería, hidrocarburos), en el mapa del sistema.
