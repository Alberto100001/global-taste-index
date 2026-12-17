# Una correlación que no sobrevivió

**2026-12-17 · Alberto Franco Prusza**

Este documento registra un hallazgo que **no** llegó al tablero, y por qué.
Está acá porque la decisión de no publicar algo es parte del trabajo, y
porque el camino hasta descartarlo dice más que el número que lo empezó.

---

## La pregunta

El índice mide cuánto de lo que ve un país lo ve también el resto del
mundo. Netflix tiene una tesis explícita al respecto: que el catálogo
local es un activo, no una concesión. La pregunta natural es si el dato
la respalda.

Formulada para poder medirse:

> ¿Los países que miran cosas más propias miran también cosas **mejor
> valoradas**?

La valoración sale de TMDB (`vote_average`), que cubre el **89,2%** de los
12.791 títulos. Para cada país se promedió la nota de los títulos de su
Top 10, ponderando por puesto igual que el índice: el peso baja del puesto
1 al 10. Ventana de 52 semanas, 93 países.

## El número que apareció

**r = +0,687** (n = 93, p < 0,0001).

Es una correlación fuerte, con el signo "bueno" y un p-valor que invita a
escribir el titular. En las puntas:

| País | Índice | Nota media |
|---|---|---|
| Japón | 0,866 | 7,76 |
| Corea del Sur | 0,781 | 7,62 |
| Indonesia | 0,757 | 7,89 |
| … | | |
| Portugal | 0,404 | 7,20 |
| Luxemburgo | 0,404 | 7,17 |
| Serbia | 0,396 | 7,19 |

El titular se escribe solo: *"mirar lo propio no cuesta calidad: la
agrega"*. Y ahí es exactamente donde hay que parar.

## Las tres pruebas que lo rompieron

Un `r` alto sobre 93 observaciones agregadas es frágil por construcción.
Dos sospechas concretas, antes de mirar:

1. **Sesgo de quién vota.** Las notas de TMDB son autoseleccionadas. Quien
   busca una serie japonesa y se toma el trabajo de puntuarla es, casi por
   definición, alguien a quien le gusta. El contenido de nicho no se
   compara con el masivo en la misma cancha.
2. **Un puñado de mercados.** Japón, Corea, Indonesia y Taiwán están en lo
   más alto del índice *y* tienen industrias locales fuertes. Cuatro
   puntos pueden inclinar una recta de 93.

| Prueba | r | n | p |
|---|---|---|---|
| Como salió (50+ votos) | **+0,687** | 93 | < 0,0001 |
| Solo títulos con 1.000+ votos | +0,559 | 93 | < 0,0001 |
| **Solo títulos con 5.000+ votos** | **+0,186** | 93 | **0,075** |
| **Sin los 11 países de Asia** | **+0,208** | 82 | **0,061** |
| Sin los 10 países más propios | +0,270 | 83 | 0,013 |

Las dos sospechas eran correctas, y cada una sola alcanza para tumbarlo:

- Exigiendo **5.000 votos** —el umbral donde la nota deja de ser la
  opinión de un club—, el coeficiente cae a 0,186 y **deja de ser
  significativo**.
- Sacando **once países de 93**, cae a 0,208 y tampoco pasa el 0,05.

## Qué queda

Probablemente haya un efecto real, pero chico: en las versiones que
sobreviven, `r` ronda **0,2–0,3**, lo que explica entre el **4% y el 9%**
de la variación. Eso no es una lámina. Eso es una nota al pie.

Y hay una limitación que ninguna prueba arregla: con estos datos **no se
puede separar** "mirar lo propio mejora lo que se mira" de "algunos
mercados tienen industrias locales fuertes *y además* gusto propio". Son
dos historias distintas con el mismo gráfico, y el dato no elige entre
ellas. Haría falta una medida de calidad que no dependa de quién se tomó
el trabajo de votar.

## La decisión

**No se publica.** Ni como lámina, ni como KPI, ni como una línea en el
resumen.

La versión sin filtrar habría quedado muy bien en una presentación y
habría sido indefendible en la primera pregunta de alguien que supiera
mirar: *"¿chequeaste la cantidad de votos?"*. Un tablero cuya autoridad
viene de declarar de dónde sale cada número no puede permitirse publicar
el único que no resistiría esa pregunta.

La nota de TMDB se sigue guardando en `titulos.parquet` por si más
adelante aparece una forma honesta de usarla, descriptiva y por título,
sin convertirla en una afirmación sobre países.

---

### Reproducirlo

Los números salen de `data/processed/ranking_paises.parquet` y
`titulos.parquet`, con `metrics.ranking_paises_por_gusto` para el índice.
La correlación es de Pearson sobre los 93 pares (índice, nota ponderada
por puesto); el p-valor, por transformación de Fisher —`math.erfc`
alcanza, no hace falta scipy—.
