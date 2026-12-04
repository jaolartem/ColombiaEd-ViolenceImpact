# Saber 11 sin el sesgo del superviviente: quién llega, la madre, el padre y quién rompe la herencia

Decisión 112 en `research/decisions.csv`.
- **Código:** `panel/saber11_survivors.py`.
- **Resultados:** `research/saber11_survivors/` (lo pequeño; el detalle por municipio y año queda en
  `output/saber11/survivors/`).

## 1. El problema

Quienes presentan Saber 11 son los que siguieron estudiando. Mirar solo sus puntajes describe a los sobrevivientes.
Donde la escuela expulsa a muchos jóvenes, los que llegan son los más fuertes, y el lugar puede parecer mejor de lo
que es.

**Regla de todo este análisis:** contar sobre **todos los jóvenes del municipio en edad de presentar** (la cohorte), no
solo sobre los que presentaron.

## 2. Datos y cómo se unen

- **Estudiantes:** `Education_Outcomes.Students` (solo colegios, decisión 108), por municipio de residencia. Donde
  falta (1996-2005), se usa el municipio del colegio.
- **Edad:** año del examen menos año de nacimiento. Esa resta suma hasta un año a quien nació a fin de año, así que la
  edad más común sale 17. Por eso:
  - a tiempo: 17 o menos;
  - un año atrasado: 18;
  - **extraedad: 19 o más**, es decir, dos años o más atrasado.
- **Cohorte:** población del DANE de 16 y 17 años en el municipio (promedio de las dos edades), con el mismo código
  DIVIPOLA.
- **Educación de la madre y del padre:** los 4 niveles del índice socioeconómico (decisión 109).
- **Puntaje:** promedio de las 4 pruebas comunes, en desviaciones estándar dentro de cada periodo.

## 3. Pregunta 1: ¿dónde está la extraedad?

Promedio de 2015-2019, municipio típico:
- llega al examen el 63 % de la cohorte;
- el 37 % de la cohorte llega a tiempo, el 12 % con un año de atraso y el 11 % con dos o más;
- **entre los que presentan**, el 19 % tiene extraedad.

**Cómo se relaciona cada medida con el contexto** (correlación de Spearman entre municipios):

| Contexto | No llegan al examen | Extraedad sobre la cohorte | Extraedad entre los que presentan |
|---|---|---|---|
| Pobreza (IPM) | **+0,54** | −0,11 | +0,31 |
| Conflicto | +0,23 | −0,02 | +0,19 |
| Crimen organizado | +0,25 | +0,14 | +0,35 |
| Minería e hidrocarburos | +0,18 | +0,05 | +0,20 |
| Coca | +0,12 | −0,04 | +0,07 |
| Desempeño del Estado | −0,33 | +0,10 | −0,15 |

**Por quintil de pobreza:**

| | Más rico | 2 | 3 | 4 | Más pobre |
|---|---|---|---|---|---|
| No llegan al examen | 26 % | 31 % | 35 % | 42 % | **55 %** |
| Extraedad sobre la cohorte | 12 % | 13 % | 12 % | 11 % | 11 % |
| Extraedad entre los que presentan | 17 % | 19 % | 20 % | 19 % | 25 % |

**Lectura:**
- Entre los que presentan, la extraedad parece ligada a pobreza, conflicto y minería.
- Contada sobre todos los jóvenes, casi desaparece esa relación: en los lugares pobres y violentos la extraedad no es
  mayor.
- **Lo que pasa allí es que muchos no llegan nunca.** El daño está en los que se quedaron por el camino, no en los
  que llegan tarde.

## 4. Pregunta 2: la educación de la madre dentro del mismo colegio

Diferencia de puntaje entre hijos de madre universitaria y de madre con primaria o menos, en desviaciones estándar.
Se mide de dos formas:
- en todo el país;
- **dentro del mismo colegio** (efectos fijos de colegio, colegios con 10 estudiantes o más).

| Época | En todo el país | Dentro del mismo colegio |
|---|---|---|
| 1996-2003 | 0,75 a 1,12 | 0,37 a 0,41 |
| 2008-2016 | 0,75 a 0,90 | 0,41 a 0,56 |
| 2017-2025 | 0,52 a 0,68 | 0,34 a 0,41 |

- Cerca de la mitad de la diferencia se explica por **a qué colegio va** cada estudiante. La otra mitad sigue dentro
  del colegio.
- **Sin sesgo del superviviente.** Se separaron los municipios en tres grupos según cuántos jóvenes llegan al examen.
  La diferencia dentro del colegio es casi igual en los tres (por ejemplo, en 2019: 0,39, 0,41 y 0,41). Donde llegan
  pocos, los que llegan no muestran una herencia distinta.
- **Conclusión:** el peso de la madre es real, pero es más o menos la mitad de lo que parece al mirar todo el país.

## 5. Pregunta 3: hogares sin padre (2017-2025)

Se toma como hogar sin padre el que responde "no aplica" a su educación o a su trabajo. Son cerca del 9 % de los
estudiantes.

- Sacan algo menos que los demás: alrededor de una décima de desviación.
- La ventaja de tener madre universitaria **dentro del mismo colegio** es la misma con padre o sin él: 0,34 a 0,41
  en los dos casos.
- En todo el país, la diferencia por la madre sale menor en hogares sin padre (0,36 a 0,53, frente a 0,53 a 0,69).
  Pero esa diferencia desaparece dentro del colegio.

## 6. Pregunta 4: ¿dónde se rompe la herencia?

Se cuentan, por municipio, los hijos de madres con primaria o menos que quedan por encima de la mitad del puntaje del
país. Se divide por cuántos hijos de esos hogares debería haber en la cohorte: cohorte por proporción de hogares con
bajo logro educativo en el censo de 2018. Se usan 2015-2019 y 2022-2025.

- **Arriba:** de los 50 primeros, 31 son de Boyacá (Tunja, Duitama, Sogamoso, Turmequé, Cerinza, Belén…), 12 de
  Santander y 6 de Nariño.
- **Abajo:** sobre todo Chocó (18 de los 50 últimos), Nariño, Cauca y Amazonas.
- **El orden casi no cambia** si se cuenta sobre todos los que presentaron en vez de sobre la cohorte (correlación
  0,90). Los lugares que rompen la herencia no lo hacen solo porque lleguen pocos.
- **Boyacá** es a la vez el lugar donde más gente se va por razones económicas (`docs/perdida_poblacion.md`) y donde
  más se rompe la herencia. Puede ser una relación real o un efecto de que se van los que se quedarían abajo. **Hay
  que estudiarlo.**

## 7. Advertencias

- **2004-2007.** La diferencia dentro del colegio sale casi igual a la del país (0,89-0,95). Es la época en que
  DataIcfes trae casi en blanco los datos del hogar (decisión 109), y la del grupo raro de 2007-2. **Hay que
  revisarlo** antes de usar esos años.
- **2020.** Solo el 1,5 % aparece sin padre, frente al 9 % de los otros años, y ese grupo saca más que el resto. Parece
  un cambio en el formulario. **No se debe usar 2020 para esta pregunta** hasta revisarlo.
- **Municipios que reciben estudiantes de otros lados** (como Boyacá, Boyacá, o Nariño, Nariño) pueden tener más
  estudiantes que cohorte. Están marcados con `inflow`.
- **Bajo logro educativo del censo.** Es de los adultos del hogar, no exactamente de la madre. Sirve como cálculo
  aproximado de cuántos hijos de madres con poca educación debería haber.
- **Relación, no causa.**
