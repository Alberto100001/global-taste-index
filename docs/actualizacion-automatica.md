# La actualización automática del dato

> Estado al 2026-12-18: **cerrado, automático y en producción. No queda nada
> que hacer a mano.**
>
> Un bot corre el ETL **todos los miércoles a las 12:00 UTC** y publica el
> paquete en el Release de tag `datos` de
> [Alberto100001/global-taste-index](https://github.com/Alberto100001/global-taste-index).
> La app lo baja al arrancar, le pasa seis controles y, ante cualquier falla,
> sigue con el dato del bundle y lo dice en el panel de calidad.
>
> Primera corrida: **2026-12-18 10:52 UTC**, 530.800 filas hasta la semana
> del 13-dic, verificada y en producción.
>
> Para adelantar una actualización: **Actions → "Actualizar el dato" → Run
> workflow**, desde cualquier navegador, el del celular incluido.
>
> ⚠️ Dos cosas que quedaron escritas para no repetirlas: el primer link que
> llegó era el de una **hoja de cálculo publicada** (`/pub?output=xlsx`) y no
> servía — el motivo está medido en la **sección 3.1**. Y el paquete **viaja
> como archivo binario, nunca como celdas**.

---

## 1. Qué hay que actualizar, exactamente

Netflix publica el Top 10 los **martes alrededor de las 20:00 GMT** (17:00
en Argentina). El tablero vive de cuatro archivos, todos en
`data/processed/`:

| Archivo | Qué trae | Tamaño |
|---|---|---|
| `ranking_paises.parquet` | Top 10 semanal por país — la espina dorsal | ~3,6 MB |
| `ranking_global.parquet` | ranking global con horas vistas | ~0,4 MB |
| `titulos.parquet` | un registro por título, enriquecido con TMDB | ~0,2 MB |
| `manifest.json` | trazabilidad: fuente, URL, hash, filas, hora | ~2 KB |

Los produce `python -m src.etl.pipeline --force` en **47 segundos** con la
caché de TMDB caliente. Entran 34 MB de TSV y salen 4,2 MB de parquet.

**Las imágenes no son un archivo.** Las tapas se sirven en vivo desde
`image.tmdb.org` usando el `poster_path` que el ETL guarda dentro de
`titulos.parquet`. Un título nuevo trae su tapa sola **si el ETL corrió con
la clave de TMDB**; si no la encuentra, la interfaz lo omite sin romperse
(`presentacion.py` y `inicio.py` filtran por `poster_path` no nulo). O sea:
no hay archivos de imagen que sincronizar, pero **sí hay que correr el ETL
con `TMDB_API_KEY` o el deck se va quedando sin tapas**.

---

## 2. Las tres arquitecturas posibles, y por qué gana la tercera

### A — Tarea programada en la PC: ETL + republicar

La PC corre el ETL el martes a la noche y después `publicar.ps1`.

- **A favor:** no hace falta ninguna credencial nueva en ningún lado; el
  token de rsconnect ya está en la máquina; es lo más corto de escribir.
- **En contra:** depende de que la PC esté prendida; cada actualización es
  un deploy de 3 minutos que reinicia la app; y no usa Drive para nada.

### B — GitHub Actions: ETL + republicar en la nube

- **A favor:** corre sin la PC.
- **En contra, y son tres de peso:**
  1. **No hay repositorio remoto.** El repo de `global-taste-index` no
     tiene remote, y la carpeta que lo contiene **no puede subirse**:
     tiene material personal que no va a un repositorio.
  2. **La caché de TMDB no viaja.** Son 67 MB y 24.324 JSON, y `data/`
     está en el `.gitignore`. Sin caché, el primer run le pide a TMDB
     doce mil títulos: horas de corrida y riesgo de rate-limit, cada vez
     que el runner arranca limpio.
  3. Metería la clave de TMDB **y** el token de shinyapps.io como secrets
     en un servicio más. Las claves de hoy todavía no están rotadas.

### C — El dato vive en Drive y la app lo lee al arrancar ← **ésta**

El ETL corre donde sea (hoy: la PC, el martes a la noche), empaqueta los
cuatro archivos en un `.zip` y **reemplaza el contenido de un único archivo
de Google Drive**. La app publicada, al despertar, lo baja, lo valida y lo
usa; si algo falla, sigue con la copia que vino en el bundle.

- **A favor:**
  - **Actualizar el dato deja de ser un deploy.** No hay token de
    shinyapps.io en ninguna automatización, no hay 3 minutos de subida, no
    se reinicia la app, y no hay riesgo de volver a mandar un `.env` a un
    servidor (que es exactamente lo que pasó el 2026-12-17).
  - El paso manual que queda —reemplazar un archivo en Drive— es de diez
    segundos y **se puede automatizar después sin cambiar nada de la app**.
  - Si Drive se cae, la app no se cae: sirve el dato del bundle.
- **En contra, y cómo se resuelve cada cosa:** la sección 4.

**Decisión: C, con A como mecanismo de corrida.** El ETL se dispara desde
la PC (es donde está la caché de TMDB y la clave), y el resultado se
distribuye por Drive. B queda descartada hasta que exista un repositorio
propio y las claves estén rotadas; y aun entonces, sólo cambiaría *quién
corre el ETL*, no el resto: la arquitectura C no se tira.

### 2.1 Lo que cambió el 2026-12-18: entra B, y C no se tira

Alberto pidió que el circuito fuera **enteramente web**, sin depender de que
la PC esté prendida. Las tres objeciones a B tenían respuesta:

| Objeción de B | Qué pasó |
|---|---|
| No hay repositorio remoto | Se publica el repo. Pesa **430 KB**, 51 commits, nunca versionó `data/` y **nunca tuvo una clave en la historia** (sólo `.env.example` con los campos vacíos). Verificado antes de publicar. |
| La caché de TMDB no viaja | `actions/cache` la guarda entre corridas: 67 MB contra un tope de 10 GB. En frío la corrida tarda ~25 min; con caché, ~2. |
| Metería dos claves en otro servicio más | **Sólo una.** El bot no publica en shinyapps.io, así que no necesita ese token; y Gemini es de runtime, no del ETL. Va únicamente `TMDB_API_KEY`. |

Y pasó exactamente lo que esta sección decía que iba a pasar: **cambia quién
corre el ETL, no la arquitectura.** El bot ocupa el lugar de la PC; la app
sigue bajando un paquete publicado y verificándolo al arrancar. Lo único que
se mueve es dónde vive el paquete: de un archivo de Drive a un **Release fijo
de GitHub**, con tag `datos`, cuya URL tampoco cambia nunca.

Drive queda como respaldo, no como parte del circuito: `actualizar.ps1` sigue
armando el mismo zip por si hace falta forzar una actualización desde la PC.

**Por qué miércoles y no todos los días.** Medido sobre la serie entera: 285
semanas, 284 intervalos, **todos de exactamente 7 días, cero excepciones**.
Netflix publica los martes a eso de las 20:00 GMT. Una corrida diaria bajaría
el mismo archivo seis días de cada siete. Lo único que se mueve más seguido es
el cruce con TMDB —tapas que aparecen días después del estreno, puntajes— y
sólo para títulos que ya están en el Top 10, que cambia semanalmente.

---

## 3. Lo único que falta: el link

> **Hay que pedirle a Drive el link de un ARCHIVO, no de una carpeta.**

Esto no es un detalle de forma. Un link de carpeta no es legible por una
máquina sin la API de Drive y sus credenciales; un link de archivo sí, con
un simple `GET`. Por eso el diseño usa **un solo archivo**:

1. Correr `actualizar.ps1` una vez (sección 5). Deja
   `data/publicar/gti-datos.zip`.
2. Subirlo a Drive.
3. Botón derecho → **Compartir** → *Cualquier persona con el enlace* →
   **Lector**. Copiar el link.
4. Pasármelo. Tiene esta forma:
   `https://drive.google.com/file/d/`**`1A2b3C4d5E6f7G8h9I0j`**`/view?usp=sharing`
   Lo que importa es el pedazo del medio: el **id del archivo**.

**De ahí en adelante el link no cambia nunca.** Para publicar una semana
nueva no se sube un archivo nuevo: se usa **botón derecho → Gestionar
versiones → Subir nueva versión**. Drive conserva el mismo id, así que la
app no se entera y el link de este documento sigue sirviendo dentro de un
año. *(Si se sube como archivo nuevo, el id cambia y hay que avisar.)*

Con el id, la app lo baja de
`https://drive.google.com/uc?export=download&id=<ID>`. Para 4,2 MB Drive lo
sirve directo, sin la pantalla intermedia de "no se puede analizar en busca
de virus" que aparece recién arriba de los 100 MB.

### 3.1 Por qué una hoja de cálculo publicada no sirve — medido

El 2026-12-18 el link que llegó fue el de un **Google Sheets publicado en la
web**:

```
https://docs.google.com/spreadsheets/d/e/2PACX-1v…/pub?output=xlsx
```

Está bien armado y es público: devuelve `200` y un `.xlsx` válido. El
problema no es el permiso, es el formato. Lo que se bajó eran **4.939 bytes
con la hoja vacía** (`<sheetData/>`), y no hay forma de que deje de estarlo.
Los números, todos medidos en esta máquina sobre el dato real:

| | Parquet (lo que hay) | `.xlsx` de una hoja publicada |
|---|---|---|
| Peso del paquete | **4,3 MB** (los cuatro archivos) | ~24 MB (sólo `ranking_paises`) |
| Leerlo al arrancar | **0,07 s** | ~40 s |
| Traerlo y verificarlo entero | **0,38 s** | — |
| RAM del dataframe | 12,6 MB (con `_aliviar`) | ~76 MB |

Y además:

1. **Nadie puede meter el dato ahí adentro.** Son 530.800 filas × 9 columnas
   = **4.777.200 celdas** en una sola pestaña (más 354.247 de las otras dos
   tablas). Está por debajo del tope de 10 millones de Google Sheets, así que
   *entrar* entra; lo que no existe es la forma de cargarlo. Copiar y pegar
   medio millón de filas en el navegador no es una operación que termine.
   Escribirlas por programa pide la **API de Sheets**, o sea una cuenta de
   servicio con sus credenciales — justo lo que esta arquitectura evita.
2. **Los 40 segundos son al arrancar, cada vez.** No es una espera de una
   vez: shinyapps.io recicla la instancia, así que cada arranque frío los
   paga. Una app que tarda 40 s en levantar, para quien la abre, está rota.
3. **El lector del `.xlsx` ni siquiera está instalado.** Haría falta agregar
   `openpyxl` a `requirements.txt`, y ese archivo arranca contando que el
   2026-12-16 dos deploys seguidos murieron por un árbol de dependencias que
   se movió. Agregar una dependencia para leer un formato peor es el peor
   canje posible.
4. **`modelo.json` no es una tabla.** Son los coeficientes de la regresión y
   sus diagnósticos. En una hoja de cálculo no tiene forma.
5. **Sheets convierte los tipos.** Las fechas se vuelven seriales, los
   códigos con ceros adelante pierden los ceros, las categorías se vuelven
   texto. Una conversión silenciosa es un error de dato silencioso: el
   tablero dibuja igual, con otros números.
6. **Tampoco se puede escribir desde acá.** "Publicado en la web" es una
   *salida* de sólo lectura; para editar la hoja haría falta el link de
   edición y un conector de Google Sheets, que esta sesión no tiene.

**Conclusión: el paquete viaja como archivo binario, no como celdas.** Lo que
hace falta es un archivo de Drive, con los pasos de la sección 3. La hoja
publicada queda sin uso.

Los controles de la sección 4.2 ya cazan este caso concreto: un `.xlsx` *es*
un zip, así que pasa el primer filtro y lo frena el segundo (no trae los
cuatro nombres). Hay un test con ese nombre:
`test_un_xlsx_no_sirve_como_paquete`.

---

## 4. Las cinco maneras en que esto se puede romper, y qué hace cada una

Esta sección es el motivo por el que esto se planifica en vez de escribirse
de una. Cada riesgo tiene una respuesta escrita **antes** de que pase.

### 4.1 Drive no contesta, o el archivo desapareció
Timeout de 10 segundos y una sola reintentada. Si no llega, la app usa los
parquet del bundle y **lo dice** en el panel de calidad: *"datos del
paquete, del 13/12/2026 — no se pudo leer la copia de Drive"*. Nunca una
pantalla vacía, y nunca un dato viejo haciéndose pasar por nuevo.

### 4.2 El zip llegó pero está corrupto o incompleto
No se confía en que haya bajado: se valida antes de usar. Los cuatro
archivos presentes, las columnas esperadas en cada parquet, y un piso de
filas (`ranking_paises` tiene que traer **más** filas que la copia del
bundle, nunca menos: el histórico de Netflix sólo crece). Si falla
cualquiera de las tres, se descarta y se usa el bundle.

### 4.3 Netflix cambia el formato del TSV
El ETL se cae con error **antes** de escribir nada —`pipeline.py` escribe
el manifest de forma atómica— y `actualizar.ps1` no arma el zip. La última
versión buena sigue en Drive y la app sigue andando. El silencio del
martes es la alarma: el panel de calidad ya avisa cuando pasan 10 días sin
semana nueva (`SENAL_FUENTE_VIEJA_DIAS`).

### 4.4 Netflix suma un mercado nuevo
Hoy son 94 países. Si aparece el 95, **el mapa de mosaicos lo descartaba en
silencio**: el titular diría "64 de 95" y el dibujo tendría 94 cuadrados,
sin un solo error en el camino. Esto ya está resuelto en dos capas:

- `tests/test_formas_presentacion.py::test_todo_pais_de_los_datos_tiene_lugar_en_el_mapa`
  lo caza acá, al correr los tests.
- y **desde hoy el mapa lo dice en pantalla**: si un país del dato no tiene
  casillero en `src/geo.py`, la lámina muestra *"⚠ N mercado(s) nuevo(s)
  sin lugar en el mapa"*. El test corre en esta máquina; el dato se
  actualiza en el servidor. Hacía falta que avisara de los dos lados.

Arreglarlo son dos líneas en `src/geo.py`: su casillero en `CASILLEROS` y su
sigla en `SIGLAS`.

### 4.5 La app arranca lenta porque baja 4,2 MB
shinyapps.io gratuito duerme la app seguido, así que esto pasa a menudo. Se
baja **una vez por proceso** y queda en el directorio temporal de la
instancia; los parquet se leen de ahí. Con el timeout de 10 s, el peor
arranque posible es 10 segundos más lento que hoy, y el caso normal son
uno o dos.

### 4.6 Lo que este diseño *no* resuelve
- **La narrativa con IA sigue muerta en producción.** El plan gratuito de
  shinyapps.io no tiene variables de entorno, así que no hay `GEMINI_API_KEY`
  y el tablero cae a la narrativa por reglas. Drive no cambia eso: es una
  decisión aparte (bajar la función, dejarla sólo local, o pagar).
- **Las claves de TMDB y Gemini siguen sin rotar** desde la filtración del
  2026-12-17. Es requisito antes de automatizar nada que las use.

---

## 5. Lo que ya está escrito y lo que falta escribir

### Ya está
- `actualizar.ps1` — corre el ETL, verifica el resultado contra el anterior
  y arma `data/publicar/gti-datos.zip` con **cuatro archivos y el modelo**
  (`modelo.json`, desde el 2026-12-30: antes el bot lo reentrenaba y la app
  seguía mostrando el del último deploy; si falta, usa el del bundle),
  por lista explícita y no por barrido de carpeta (un barrido es como
  viajó el `.env` la otra vez).
- El aviso en pantalla del mercado sin casillero (4.4).
- `src/datos_remotos.py`: baja, verifica los seis controles de 4.2, escribe
  en `data/remoto/` y cae al bundle ante cualquier falla.
- `src/config.py`: `DATOS_URL_POR_DEFECTO`, `GTI_DATOS_URL`,
  `GTI_DATOS_TIMEOUT` y `GTI_DATOS_REMOTOS`.
  **El interruptor se prende solo cuando hay link**, al revés que
  `GTI_ETL_EN_VIVO`, y por el motivo opuesto: el ETL es peligroso justo donde
  no puede correr, así que se pide explícitamente; esto es útil justo donde
  no hay `.env`, así que no puede depender de uno. Un interruptor olvidado
  prendido sin link no hace nada; uno olvidado apagado con link sirve dato
  viejo sin que nadie se entere.
- El panel de calidad dice de dónde salió el dato y, si cayó al bundle, por
  qué, en rojo. Textos `origen_remoto` / `origen_bundle`, en los dos idiomas.
- 19 tests en `tests/test_datos_remotos.py`, uno por modo de falla: HTML en
  vez de archivo, algo que no es un zip, un `.xlsx`, falta un archivo, sobra
  un archivo (el caso `.env`), un `..` en los nombres, manifest ilegible,
  menos filas que el bundle, el manifest y el parquet que no coinciden, una
  columna que desapareció, un parquet vacío, sin red, y una escritura que se
  corta a la mitad sin dejar media carpeta.
- `data/remoto` excluido del bundle en `publicar.ps1` y del repo en
  `.gitignore`.

**Probado de punta a punta el 2026-12-18**, sirviendo el zip real desde un
servidor local: baja 4.337.948 bytes, pasa los seis controles, escribe los
cuatro archivos y la app lee las 530.800 filas desde `data/remoto/`, todo en
**0,38 s**. La suite completa: 247 tests en verde.

- **El bot**, `.github/workflows/actualizar-datos.yml`, andando desde el
  2026-12-18. Primera corrida: 10:52 UTC, 530.800 filas, verificada en
  producción. Dejó además su primer commit de bitácora (`DATO.md`).
- `REPO_DATOS` y `DATOS_URL_POR_DEFECTO` en `src/config.py`, apuntando al
  Release. Esa línea no se vuelve a tocar: el tag `datos` es fijo.

### La rutina de cada semana, de acá en adelante
Ninguna. El bot corre solo los miércoles a las 12:00 UTC (9 de la mañana en
Argentina) y la app toma el dato nuevo en el siguiente arranque.

Para adelantar una corrida: **Actions → "Actualizar el dato" → Run
workflow**. Sirve desde el navegador del celular.

Si algo sale mal, el tablero sigue mostrando el dato anterior y lo dice en el
panel de calidad. Nunca se queda sin dato.

**El camino manual sigue existiendo como respaldo**, por si GitHub está caído
o hay que forzar algo desde la PC: `actualizar.ps1` arma el mismo zip, se sube
a Drive como nueva versión del archivo `1EC7UVAGxyFMLAALCQplfqr2fzwBaJdLr`
(está en `DATOS_RESPALDO_DRIVE`), y se apunta la app ahí con `GTI_DATOS_URL`.

### La rotación de claves: decidido no rotar
Las dos credenciales quedaron expuestas el 2026-12-17, cuando un barrido de
carpeta subió el `.env` al servidor de shinyapps.io. Se planteó dos veces como
requisito previo. **El 2026-12-18 Alberto decidió seguir con la clave actual.**
Queda registrado acá para no volver a plantearlo.

Lo que atenúa el riesgo, y es real: la de TMDB es un **token v4**, que viaja en
la cabecera `Authorization: Bearer` y nunca en una URL, así que no puede caer
en un log público del bot; y una clave de TMDB sólo sirve para leer un catálogo
abierto — no hay nada que cobrar ni que borrar con ella. La de Gemini no entra
al bot: es de runtime, y en shinyapps.io gratuito no hay dónde ponerla.

Si algún día se decide rotar, son dos lugares: el `.env` local y el secret
`TMDB_API_KEY` del repositorio.

### Lo que conviene mirar las primeras semanas
La automatización está completa, pero una automatización que publica dato
malo sin que nadie lo vea es peor que un paso manual de diez segundos. Las
primeras corridas vale la pena abrir la pestaña Actions el miércoles y
confirmar el verde. Qué querría decir cada rojo:

| Paso en rojo | Qué pasó |
|---|---|
| Instalar lo del ETL | Una versión fijada en `requirements-etl.txt` dejó de existir |
| Correr el ETL | El secret, o Netflix cambió el formato del TSV |
| Verificar y empaquetar | **No es una falla: es la red de seguridad.** El dato nuevo tenía menos filas y se negó a pisar lo bueno |
| Publicar el paquete | Permisos del `GITHUB_TOKEN` |
| Dejar la bitácora | Lo mismo, y **es el que importa a largo plazo**: sin ese commit, GitHub apaga el workflow a los 60 días |

Dos cosas más que conviene tener en el radar, ninguna urgente:

- **La caché de TMDB vive justo en el límite.** GitHub borra las que no se
  tocan en más de 7 días y la corrida es cada 7. Algunas semanas la corrida va
  a tardar ~25 min en vez de ~2. Es gratis igual; sólo tarda.
- **Un mercado nuevo** (si Netflix pasa de 93 a 94 países publicados) necesita
  su casillero y su sigla en `src/geo.py`. El mapa lo avisa en pantalla, pero
  el arreglo es a mano y requiere un deploy. Es lo único que la automatización
  no cubre.
