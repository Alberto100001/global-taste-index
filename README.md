# Global Taste Index

### ▶ **[Ver el tablero en vivo](https://albertofrancoprusza.shinyapps.io/produccion/)**

Tablero sobre el **Top 10 oficial de Netflix**: 94 países, 285 semanas de
historia y 12.791 títulos, para contestar una sola pregunta.

> ¿Cuánto del catálogo que ve un país lo ve también el resto del mundo, y
> cuánto es suyo?

Hecho con **Shiny para Python**. Bilingüe (español / inglés), con modo oscuro y
un panel de calidad de datos que declara de dónde sale cada número.

Cinco vistas:

| | Qué es |
|---|---|
| **Portada** | De qué va esto, para quien llega sin contexto. |
| **Tablero** | Los datos, con filtros de país, período y formato. |
| **Presentación** | Nueve láminas que se pasan, con los hallazgos. Se descarga como HTML. |
| **El modelo** | Un predictor de permanencia con sus diagnósticos: AUC, Brier, pseudo-R², calibración, coeficientes con p-valores. |
| **Seis preguntas** | Una trivia generada del dato. Ninguna respuesta está escrita a mano. |

---

## La métrica propia: índice de gusto local

Para cada país y semana:

> **1 − (alcance promedio ponderado de los títulos de su Top 10)**

donde el *alcance* de un título es en qué proporción de los países con datos
esa semana entró al Top 10. El peso baja linealmente del puesto 1 al 10: lo que
un país pone primero define su gusto más que lo que pone décimo.

- **0** = ese país ve exactamente lo que ve el mundo.
- **1** = ese país ve cosas que no ve nadie más.

El denominador son **los países con datos esa semana**, no 94: Netflix fue
sumando países con el tiempo, y dividir siempre por 94 inventaría una caída que
nunca ocurrió.

Medido sobre las 285 semanas completas:

| Gusto más propio | | Gusto más global | |
|---|---|---|---|
| Japón | 0,814 | Croacia | 0,388 |
| Corea del Sur | 0,765 | Bélgica | 0,388 |
| Taiwán | 0,693 | Suiza | 0,383 |
| Indonesia | 0,672 | Portugal | 0,382 |

Argentina 0,455 · España 0,464 · México 0,463 · Brasil 0,456 · EE.UU. 0,548.

Que los mercados asiáticos con industria audiovisual propia queden arriba y los
países europeos chicos abajo no estaba programado: sale del dato. Es la prueba
de olfato que cualquier métrica inventada tiene que pasar antes de ponerse en
un tablero.

---

## Fuentes

| Fuente | Qué aporta | Es imprescindible |
|---|---|---|
| **Netflix Tudum** — `all-weeks-countries.tsv` | Top 10 semanal por país. 530.800 filas, 94 países, 285 semanas (04/07/2021 → 13/12/2026) | **Sí.** Es la espina dorsal |
| **Netflix Tudum** — `all-weeks-global.tsv` | Ranking global **con horas vistas y vistas**. 11.400 filas, 199.852.920.000 horas acumuladas | No: sin esto hay orden pero no magnitud |
| **TMDB** | Género, año, idioma original, país de origen, reseñas | No: sólo agrega adjetivos |

El diseño sigue una regla: **un eje, un reloj, una geografía**. Netflix define
el grano (título × país × semana), el reloj (semanal) y la geografía (el país
es una columna, no una segunda fuente). TMDB entra después y es descartable: si
falla, el tablero cuenta la misma historia sin los géneros.

Netflix publica los martes. Último archivo leído: `Last-Modified` del 15/12/2026.

**Lo que hay que saber antes de leer el tablero:** es el Top 10, no el catálogo
entero; Netflix no detalla su metodología de "vistas"; y es Netflix, no
"streaming" — no están Disney+, Prime ni Max.

---

## Correrlo

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env   # y completar las keys que quieras usar
```

```powershell
.\.venv\Scripts\python.exe -m src.etl.pipeline --force
```

```powershell
.\.venv\Scripts\python.exe -m shiny run app.py --port 8000
```

Tests:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -q
```

### Cómo actualizar los datos

El ETL baja tres archivos y cruza los títulos contra TMDB. El cruce está
cacheado en `data/raw/tmdb/`, así que la primera corrida tarda varios minutos y
las siguientes son casi instantáneas.

Para iterar rápido sin esperar el cruce completo:

```powershell
.\.venv\Scripts\python.exe -m src.etl.pipeline --limite-tmdb 400
```

Cruza sólo los 400 títulos más frecuentes, que son los que el tablero muestra
casi siempre.

---

## Cobertura del cruce con TMDB

Medido el 2026-12-16 sobre dos muestras de 120 títulos:

| Muestra | Cruce |
|---|---|
| Los 120 títulos más frecuentes | **98,3%** |
| 120 al azar del resto | **93,3%** |

Los fallos que quedan son variantes de numeración (*Ice Age 4: Continental
Drift*) y títulos de catálogo regional muy chico. El tablero muestra la
cobertura real en el panel de calidad en vez de disimularla.

---

## Decisiones que vale la pena conocer

- **El manifest se escribe de forma atómica** (temporal + `os.replace`) y dos
  corridas del ETL no pueden pisarse (candado `O_EXCL`). Las dos cosas salen de
  un incidente real en el proyecto anterior: dos ETL simultáneos dejaron el
  manifest con una llave de más y el deploy murió con todos los datos sanos.
- **Ante la duda, no se cruza.** Un cruce malo le pone el género equivocado a un
  título y contamina todos los agregados; un cruce faltante sólo baja un número
  que el tablero muestra.
- **`requirements.txt` fija todo el árbol**, no sólo las dependencias directas.
  Un índice de paquetes que cambia de un día para el otro ya rompió un deploy
  con el código intacto.

---

## Lo que no se publicó

- **[Una correlación que no sobrevivió](docs/correlacion-que-no-sobrevivio.md)** —
  los países con gusto más propio miran contenido mejor valorado: `r = +0,687`,
  `p < 0,0001`. Exigiendo títulos con 5.000 votos o más, cae a `0,186` y deja
  de ser significativo; sacando once países de 93, a `0,208`. Era sesgo de
  quién vota más un puñado de mercados asiáticos. El documento registra las
  tres pruebas que lo rompieron y por qué no llegó al tablero.
- **Reseñas de TMDB como análisis de sentimiento.** De los 18 títulos más
  globales, sólo 6 tienen alguna reseña; «Bad Day», número uno en 90 países,
  tiene **cero**. Las reseñas se concentran en cine estadounidense de taquilla.
  Una capa de sentimiento estaría vacía justo donde el índice es interesante.

## Documentos

- [`docs/focus-groups.md`](docs/focus-groups.md) — nueve rondas de focus group
  simulados sobre lectura de datos, usabilidad y look and feel.
- [`docs/correlacion-que-no-sobrevivio.md`](docs/correlacion-que-no-sobrevivio.md)
  — un hallazgo descartado, con el detalle de cómo se descartó.
