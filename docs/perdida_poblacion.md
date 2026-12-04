# Municipios que perdieron población: ¿por violencia o por economía? (1995-2018)

Decisión 111 en `research/decisions.csv`.
- **Código:** `panel/population_loss.py`.
- **Resultados:**
  - `research/population_loss/territories.csv`: cada municipio en cada periodo;
  - `research/population_loss/summary.txt`: el resumen por clase.

## 1. La pregunta

¿Qué municipios perdieron población? De esos, ¿cuáles la perdieron por la violencia y cuáles por razones económicas
(gente que se va a buscar trabajo o estudio)?

## 2. Datos

| Dato | Fuente | Tabla |
|---|---|---|
| Población por municipio, edad y sexo | DANE, series ajustadas al censo 2018 | `RelationsAndConclusions.Population`, `PopulationBySexAge`, `PopulationByArea` |
| Personas expulsadas por desplazamiento forzado | Registro Único de Víctimas (RUV), corte 31-10-2026 | `structural_violence.DisplacementRegistry` |
| Víctimas del conflicto: asesinatos selectivos, masacres, desaparición, secuestro, combates, minas, reclutamiento y violencia sexual | CNMH | `physical_violence.ViolenceEvents` |

- **Periodos.** Solo se usan los que están anclados en censos:
  - **1995-2005:** 1995 está al lado del censo de 1993;
  - **2005-2018:** censos de 2005 y 2018.

  Después de 2018 la serie es proyección, no observación, y no se usa.
- **Territorio constante.** Si un municipio se dividió (nació uno nuevo de su territorio), se suman los dos. Así una
  división no parece una pérdida.

## 3. Lo que se encontró primero: la población total esconde la violencia

Los municipios con más desplazamiento **no** perdieron más población total que los demás. La razón es que son, sobre
todo, zonas de frontera con muchos nacimientos. Los bebés que nacen tapan a la gente que huye. Es otro sesgo del
superviviente: si solo se mira quién sigue ahí, la violencia no se ve.

Por eso se calcula también la **migración neta**:
- se siguen las mismas personas, por grupos de edad, durante 10 años;
- se comparan con lo que habría quedado si solo hubieran muerto al ritmo del país;
- lo que falta se fue. Los nacimientos no cuentan.

Con esta medida, el desplazamiento sí se relaciona con la salida de gente.

Además, **no toda persona registrada como desplazada sale del municipio para siempre.** Algunas:
- se van del campo al casco urbano del mismo municipio;
- regresan;
- son desplazadas más de una vez.

Por cada 100 personas registradas, el municipio pierde en neto entre 6 y 18. Por eso la clasificación usa la
intensidad del desplazamiento, no una resta.

## 4. Cómo se clasifica

Las reglas se fijaron antes de mirar qué municipios caían en cada grupo.

| Clase | Regla |
|---|---|
| **Violencia** | Perdió población y las expulsiones registradas son el 10 % o más de su población inicial |
| **Economía** | Perdió población, con expulsiones por debajo del 3 % y menos de 2 víctimas del conflicto por cada 1.000 habitantes |
| **Mixto** | Perdió población, en medio de las dos |
| **Pérdida oculta** | Creció, pero se fue el 10 % o más de su gente en neto y las expulsiones son el 10 % o más |
| **Creció** | No perdió población |

**Prueba independiente: quién se fue.** Se mira qué edades se fueron:
- cuando la gente se va a buscar trabajo, se van sobre todo los jóvenes de 15 a 24 años, y los adultos se quedan;
- cuando huye de la violencia, se van familias enteras: adultos y niños.

## 5. Resultados

| Clase | 1995-2005 | 2005-2018 |
|---|---|---|
| Violencia | 176 municipios (182.000 personas menos) | 98 (147.000) |
| Mixto | 175 (184.000) | 113 (150.000) |
| Economía | 95 (70.000) | 126 (99.000) |
| Pérdida oculta | 81 | 84 |
| Creció | 521 | 628 |

**Las dos causas dejan huellas distintas** (valores típicos de cada grupo; 1 = igual que el país):

| | Violencia 1995-2005 | Economía 1995-2005 | Violencia 2005-2018 | Economía 2005-2018 |
|---|---|---|---|---|
| Niños que siguen | 0,78 | 0,82 | 0,84 | 0,87 |
| Jóvenes que siguen | 0,75 | 0,74 | 0,76 | 0,75 |
| Adultos que siguen | **0,86** | **0,93** | **0,89** | **0,94** |

Donde la causa es económica, los adultos se quedan y se van los jóvenes. Donde es violencia, se van también los
adultos con sus hijos. La prueba confirma la clasificación sin haberse usado para hacerla.

**Dónde está cada uno:**

- **Violencia.**
  - 1995-2005: Antioquia (oriente: San Carlos, Granada, Cocorná, Argelia, San Francisco), Rionegro y Medina en
    Cundinamarca, Tolima, Santander, Norte de Santander, Caquetá, Meta.
  - 2005-2018: Tolima, Antioquia, Nariño y Caquetá (Albania, Solita).
- **Economía.**
  - Sobre todo Boyacá: 51 municipios en 1995-2005 y 67 en 2005-2018. Almeida perdió el 60 % de su población;
    La Uvita, el 51 %.
  - Luego Cundinamarca, Santander y el Eje Cafetero (Caldas, Quindío, Risaralda).

  Es el patrón conocido: campo de minifundio y café que envejece porque los jóvenes se van.
- **Pérdida oculta.** Bojayá, El Carmen de Bolívar, Chalán, Mapiripán, Dabeiba, Ituango, Vigía del Fuerte, Lloró,
  Roberto Payán… Son lugares emblemáticos del conflicto que, en el total, aparecen creciendo.

### Contra la población esperada

Esta vista no pregunta si el municipio bajó, sino cuánta gente que vivía allí se fue, sin contar los nacimientos. Se
toman todos los municipios de donde se fue el 10 % o más de su gente en neto, hayan bajado en el total o no, y se les
aplica la misma regla de causa.

| | 1995-2005 | 2005-2018 |
|---|---|---|
| Municipios de donde se fue el 10 % o más | 543 de 1.048 | 381 de 1.049 |
| Personas que se fueron, por violencia | 710.000 (236.000 en municipios que "crecieron") | 505.000 (250.000 en municipios que "crecieron") |
| Personas que se fueron, en medio de las dos | 406.000 | 238.000 |
| Personas que se fueron, por economía | 140.000 | 121.000 |

- Medida así, contra lo esperado, **la violencia pesa unas cuatro o cinco veces más que la economía.**
- En 2005-2018, **la mitad de la salida por violencia ocurrió en municipios que en el total parecían crecer.**
- Estas cifras son un piso: no cuentan a los niños que nacieron en esos años y se fueron con sus padres.

### Ajuste por la tendencia nacional

Hay dos ajustes:

1. **Lo que le pasa a todo el país.** La salida de cada municipio se mide frente a lo que pasa con las mismas edades
   en todo el país. Así se descuentan las muertes y la emigración al exterior.
2. **La salida normal del campo.** En todo el país la gente se va del campo, haya o no violencia. A cada municipio se
   le resta lo que perdieron, en el mismo periodo, los municipios **tranquilos** del mismo departamento con la misma
   proporción de población rural (la mediana de al menos 5; si no hay 5, la de todo el país). Tranquilos quiere decir
   con menos del 3 % expulsado y menos de 2 víctimas por cada 1.000. Un municipio rural tranquilo típico perdió:
   - 8 % de su gente en 1995-2005;
   - 3 % en 2005-2018.

**Personas que se fueron, en los municipios de donde salió el 10 % o más:**

| | 1995-2005: total | 1995-2005: por encima de lo normal | 2005-2018: total | 2005-2018: por encima de lo normal |
|---|---|---|---|---|
| Violencia | 710.000 | **439.000** | 505.000 | **388.000** |
| En medio | 406.000 | 251.000 | 238.000 | 184.000 |
| Economía | 140.000 | 65.000 | 121.000 | 73.000 |

**Cómo leerlo:**
- En los municipios golpeados por la violencia, entre el 60 % y el 75 % de los que se fueron se habrían quedado. El
  resto se habría ido de todos modos, como en cualquier pueblo rural.
- Aun descontando la salida normal del campo, **la violencia sacó unas tres veces más gente que la economía.**
- Los municipios de "economía" pierden más que sus vecinos tranquilos, pero menos. Son el extremo de la misma
  tendencia, sobre todo en Boyacá.

**Sensibilidad.** Con umbrales de 5 % y 2 %, o de 15 % y 5 %, cambia cuántos municipios caen en cada grupo, pero no
dónde están ni la huella por edades (`summary.txt`).

## 6. Límites

- **Series del DANE entre censos.** Son estimadas y suavizan los años intermedios. Los extremos (2005 y 2018) son los
  confiables; 1995 es estimación al lado del censo de 1993.
- **El censo de 2005 tuvo dificultades de cobertura en zonas de conflicto.**
- **El RUV registra poco antes de 1997.** Lo de 1995-1997 se declaró después, y no todo.
- **"Economía" quiere decir "sin violencia registrada".** No se ha medido aún la causa económica directa: precios del
  café, área sembrada, empleo. El siguiente paso es cruzarlo con el área sembrada (2006-2025) y con la estructura
  productiva del mapa del sistema.
