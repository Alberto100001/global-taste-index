# La actualización automática del dato

> Estado al 2026-12-18: **decidido y listo para enchufar.** Falta una sola
> cosa, que la tiene Alberto: el **link del archivo de Google Drive**. Con
> ese link se encienden los dos interruptores que ya están previstos y el
> circuito queda cerrado.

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
     tiene remote, y el repo padre (`E:\Proyectos Claude`) **no puede
     subirse**: tiene el CV, la pretensión salarial, la lista negra y el
     pipeline de vacantes.
  2. **La caché de TMDB no viaja.** Son 122 MB y 12.791 JSON, y `data/`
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
  y arma `data/publicar/gti-datos.zip` con **exactamente cuatro archivos**,
  por lista explícita y no por barrido de carpeta (un barrido es como
  viajó el `.env` la otra vez).
- El aviso en pantalla del mercado sin casillero (4.4).
- El panel de calidad, que ya muestra la procedencia y la antigüedad del
  dato.

### Falta, y es media hora cuando llegue el link
- `src/datos_remotos.py`: bajar, validar (4.2) y cachear (4.5).
- Dos líneas en `src/config.py`: el id del archivo y el interruptor
  `GTI_DATOS_REMOTOS`, apagado por defecto —como `GTI_ETL_EN_VIVO`— para
  que lo peligroso se pida explícitamente.
- Que el panel de calidad diga de dónde salió el dato que está mostrando.
- Tests: que un zip corrupto no tumbe la app, que un zip con menos filas se
  descarte, y que sin red se use el bundle.
- **Un deploy final**, el único que hace falta: el que lleva este código al
  servidor. De ahí en más el dato se actualiza sin deploys.

### La automatización completa, cuando quiera
Hoy el martes son: correr `actualizar.ps1` y arrastrar el zip a Drive.
Para que no haya ni eso hacen falta credenciales de Drive (una cuenta de
servicio) y una tarea programada en Windows; el comando de registro está al
pie de `actualizar.ps1`. **No es urgente**, y conviene que las primeras
semanas tengan a alguien mirando: una automatización que publica dato malo
sin que nadie lo vea es peor que un paso manual de diez segundos.
