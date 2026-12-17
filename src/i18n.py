"""Textos en español e inglés.

Una sola fuente para todo lo que se muestra. La regla que hace que esto no se
pudra: **ninguna cadena visible se escribe fuera de este archivo**. En el
proyecto anterior se filtraron cuatro textos en castellano al modo inglés
(géneros de TMDB, claves del ETL, una nota del manifest y una categoría dentro
del JSON que se le mandaba al modelo), y cada uno apareció en un lugar
distinto. Los tests verifican que no haya claves sin traducir ni claves
idénticas entre idiomas.
"""
from __future__ import annotations

IDIOMAS = {"es": "Español", "en": "English"}

TEXTOS: dict[str, dict[str, str]] = {
    "es": {
        # --- Marca y encabezado ---
        "app_titulo": "Índice de Gusto Global",
        "app_subtitulo": "Qué mira cada país en Netflix, y cuánto se parece al resto del mundo",
        "draft": "DRAFT",
        "meta_periodo": "Período",
        "meta_paises": "Países",
        "meta_semanas": "Semanas",
        "meta_datos_al": "Datos al",
        "meta_cierre_semana": "cierre de semana",
        "meta_fuente": "Fuente",

        # --- Barra lateral ---
        "idioma": "Idioma",
        "modo_oscuro": "Modo oscuro",
        "filtros": "Filtros",
        "actualizar": "Actualizar datos",
        "actualizando": "Actualizando…",
        "f_periodo": "Semanas",
        "f_categoria": "Tipo de contenido",
        "f_paises": "Países",
        "ajustes": "Ajustes",
        "sello_borrador": "Borrador",
        "barra_periodo": "Período",
        "barra_contenido": "Contenido",
        "barra_mercados": "Mercados",
        "cat_ambos": "Películas y series",
        "cat_solo_films": "Sólo películas",
        "cat_solo_tv": "Sólo series",
        "grupo_hispano": "Habla hispana",
        "grupo_asia": "Asia-Pacífico",
        "f_paises_agregar": "Agregar un país…",
        "banda_frase": "Esta semana el mundo vio lo mismo: «{titulo}» entró al Top 10 de {paises} de los {total} países con datos, el {pct} del mapa.",
        "f_paises_todos": "Todos",
        "f_mercado": "Mi mercado",
        "g_afinidad": "Qué rinde acá y qué no",
        "g_afinidad_sub": "Veces que el título rindió en {pais} lo que le tocaría si su éxito se repartiera parejo entre los {paises} países. El reparto parejo es una convención: el Top 10 no trae volumen por país.",
        "eje_afinidad": "Veces lo esperable",
        "af_semanas_aca": "Semanas acá",
        "af_semanas_mundo": "Semanas en todo el mundo",
        "g_gemelos": "Mercados que se programan juntos",
        "g_gemelos_sub": "Cuánto se solapa el Top 10 de {pais} con el de cada otro mercado, sobre el período elegido.",
        "eje_solapamiento": "Top 10 compartido",
        "mg_compartidos": "Títulos en común",
        "g_curva_vida": "Cuánto dura el envión",
        "g_curva_vida_sub": "De cada 100 títulos que entran al Top 10, cuántos siguen ahí N semanas después. El eje no es el calendario: es la edad del título.",
        "eje_semana_vida": "Semana desde que entró",
        "eje_supervivencia": "Siguen en el Top 10",
        "cv_titulos": "Títulos",
        "aviso_horas_globales": "Las horas vistas son el dato global que publica Netflix. No se desagregan por país y no responden al filtro.",
        "aviso_ranking": "El Top 10 es un puesto, no un volumen: el #1 de Uruguay y el #1 de Estados Unidos no son la misma cantidad de nada.",
        "meta_publicado": "Publicado",
        "banda_sub_honesta": "Qué mira cada país en Netflix —en Netflix, no en todo lo que se ve— y cuánto se parece al resto del mundo",
        "f_region": "Selección rápida",
        "ultima_actualizacion": "Última actualización",

        # --- Categorías ---
        "cat_films": "Películas",
        "cat_tv": "Series",
        "proc_local": "Local",
        "proc_importado": "Importado",
        "proc_sin_dato": "Sin dato",

        # --- Tacómetros ---
        "tablero_senales": "Tablero de señales",
        "med_gusto": "Gusto propio",
        "med_alcance": "Alcance del #1",
        "med_rotacion": "Rotación del Top 10",
        "med_cobertura": "Cobertura del dato",
        "medidores_pie": (
            "Gusto propio: cuánto se despega el Top 10 de lo que ve el mundo · "
            "Alcance del #1: en qué porcentaje de países lideró el título más "
            "extendido · Rotación: títulos nuevos respecto de la semana anterior · "
            "Cobertura: filas del ranking con género conocido"
        ),

        # --- Actos ---
        "tab_ahora": "Qué se está viendo",
        "tab_ahora_sub": "La foto de la última semana publicada",
        "tab_gusto": "Gusto global y gusto local",
        "tab_gusto_sub": "Cuánto se parece cada país al resto del mundo",
        "tab_titulos": "Vida de los títulos",
        "tab_titulos_sub": "Cuánto duran, hasta dónde llegan y qué tan sólido es el dato",
        "tab_calidad": "Calidad de datos",

        # --- KPIs ---
        "kpi_paises": "Países con datos",
        "kpi_titulos": "Títulos distintos",
        "kpi_horas": "Horas vistas (global)",
        "kpi_gusto": "Gusto propio promedio",
        "kpi_semanas": "Semanas cubiertas",
        "sin_comparable": "sin período previo comparable",
        "sin_cambios": "sin cambios",
        "vs_previo": "vs. ventana anterior",

        # --- Gráficos ---
        "g_top_global": "Top 10 global de la semana",
        "g_top_global_sub": "Horas vistas, según el dato que publica Netflix",
        "g_numero_uno": "Quién lidera en cada país",
        "g_numero_uno_sub": "Títulos que fueron #1 en al menos un país esta semana",
        "g_ranking_gusto": "Países ordenados por gusto propio",
        "g_ranking_gusto_sub": "1 = ve lo que no ve nadie · 0 = ve exactamente lo global",
        "g_evolucion": "Cómo evolucionó el gusto propio",
        "g_evolucion_sub": "Promedio móvil de las semanas filtradas",
        "g_cuota_local": "Qué parte del Top 10 es contenido del propio país",
        "g_cuota_local_sub": "Requiere el cruce con TMDB; se calcula sobre lo cruzado",
        "g_permanencia": "Los títulos que más aguantaron",
        "g_permanencia_sub": "Semanas distintas en el Top 10 de algún país",
        "g_alcance_horas": "Alcance frente a horas vistas",
        "g_alcance_horas_sub": "Cada punto es un título. Escala logarítmica en horas",
        "g_tabla_titulos": "Todos los títulos del filtro",

        # --- Ejes ---
        "eje_semana": "Semana",
        "eje_pais": "País",
        "eje_titulo": "Título",
        "eje_horas": "Horas vistas",
        "eje_vistas": "Vistas",
        "eje_puesto": "Puesto",
        "eje_indice": "Índice de gusto propio",
        "eje_paises": "Países",
        "eje_semanas": "Semanas",
        "eje_alcance": "Alcance (% de países)",
        "eje_categoria": "Tipo",
        "eje_genero": "Género",
        "eje_anio": "Año",
        "eje_cuota": "Cuota local (%)",

        # --- Narrativa ---
        "narrativa_titulo": "Insights y narrativa",
        "narrativa_ia": "Redactar con IA",
        "narrativa_ia_no_disp": "Sin GEMINI_API_KEY: el resumen se arma con reglas",
        "narrativa_sin_mejor": "Nada que destacar con este filtro.",
        "narrativa_sin_alerta": "Ninguna señal de alerta con este filtro.",
        "ver_pestana": "ver",
        "narrativa_mejor": "LO MÁS NOTABLE",
        "narrativa_alerta": "PARA MIRAR CON CUIDADO",
        "narrativa_fuente": "Fuente del texto",
        "fuente_reglas": "Generado por reglas deterministas",
        "fuente_llm": "Redactado por Gemini a partir de los agregados",
        "ver": "ver",

        # --- Calidad de datos ---
        "calidad_titulo": "Trazabilidad y cobertura",
        "calidad_intro": (
            "Cada número de esta app sale de una fuente pública identificada. "
            "Esta pestaña existe para que se pueda auditar sin leer el código."
        ),
        "calidad_fuentes": "De dónde sale cada cosa",
        "calidad_cobertura": "Cobertura del enriquecimiento",
        "calidad_candidatos": "Títulos candidatos",
        "calidad_cruzados": "Títulos cruzados",
        "calidad_limitaciones": "Limitaciones conocidas",
        "col_paso": "Paso",
        "col_fuente": "Fuente",
        "col_filas": "Filas",
        "col_obtenido": "Obtenido",
        "col_metrica": "Métrica",
        "col_valor": "Valor",
        "fuente_al_dia": "al día",
        "fuente_congelada": "sin actualizar",
        "fuente_sin_fecha": "sin fecha",

        # --- Avisos ---
        "aviso_top10": (
            "Esto es el Top 10, no el catálogo entero. Un título que no entró "
            "al Top 10 de un país no es un título que nadie vio: es un título "
            "del que no hay dato."
        ),
        "aviso_metodologia": (
            "Netflix no publica el detalle de cómo cuenta una «vista». Las "
            "horas vistas se usan tal como las publica, sin recalcular."
        ),
        "aviso_solo_netflix": (
            "Es Netflix, no «streaming». No están Disney+, Prime Video ni Max, "
            "así que esto no mide el consumo audiovisual de un país: mide el "
            "consumo dentro de una plataforma."
        ),
        "aviso_indice": (
            "El índice de gusto propio es una métrica construida para este "
            "tablero, no un estándar de industria. Sirve para comparar países "
            "entre sí y contra su propio pasado, no contra un umbral externo."
        ),
        "aviso_denominador": (
            "El alcance se divide por los países con datos esa semana, no por "
            "94: Netflix fue sumando países con el tiempo."
        ),
        "aviso_cruce": (
            "Género, año y país de origen vienen de TMDB y se cruzan por "
            "título. Lo que no cruzó queda sin esos campos y se cuenta aparte, "
            "en vez de imputarse."
        ),
        "aviso_fuente_vieja": (
            "Netflix publica los martes. El último archivo disponible es del "
            "{publicado}, hace {dias} días: puede haber un atraso en la fuente."
        ),

        # --- Estados vacíos ---
        "sin_datos": "No hay datos para este filtro.",
        "sin_datos_ayuda": "Probá ampliar el período o sumar países.",
        "sin_cruce": (
            "Todavía no hay suficiente cruce con TMDB para esta lectura. "
            "Cobertura actual: {cobertura}."
        ),
    },
    "en": {
        # --- Brand and header ---
        "app_titulo": "Global Taste Index",
        "app_subtitulo": "What each country watches on Netflix, and how much it matches the rest of the world",
        "draft": "DRAFT",
        "meta_periodo": "Period",
        "meta_paises": "Countries",
        "meta_semanas": "Weeks",
        "meta_datos_al": "Data through",
        "meta_cierre_semana": "week ending",
        "meta_fuente": "Source",

        # --- Sidebar ---
        "idioma": "Language",
        "modo_oscuro": "Dark mode",
        "filtros": "Filters",
        "actualizar": "Refresh data",
        "actualizando": "Refreshing…",
        "f_periodo": "Weeks",
        "f_categoria": "Content type",
        "f_paises": "Countries",
        "ajustes": "Settings",
        "sello_borrador": "Draft",
        "barra_periodo": "Period",
        "barra_contenido": "Content",
        "barra_mercados": "Markets",
        "cat_ambos": "Films and TV",
        "cat_solo_films": "Films only",
        "cat_solo_tv": "TV only",
        "grupo_hispano": "Spanish-speaking",
        "grupo_asia": "Asia-Pacific",
        "f_paises_agregar": "Add a country…",
        "banda_frase": "This week the world watched the same thing: \"{titulo}\" charted in {paises} of the {total} countries with data, {pct} of the map.",
        "f_paises_todos": "All",
        "f_mercado": "My market",
        "g_afinidad": "What works here and what doesn't",
        "g_afinidad_sub": "How many times the title did in {pais} what it would do if its success were spread evenly across the {paises} countries. The even spread is a convention: the Top 10 carries no per-country volume.",
        "eje_afinidad": "Times expected",
        "af_semanas_aca": "Weeks here",
        "af_semanas_mundo": "Weeks worldwide",
        "g_gemelos": "Markets to programme together",
        "g_gemelos_sub": "How much {pais}'s Top 10 overlaps each other market's, over the selected period.",
        "eje_solapamiento": "Shared Top 10",
        "mg_compartidos": "Titles in common",
        "g_curva_vida": "How long the push lasts",
        "g_curva_vida_sub": "Of every 100 titles entering the Top 10, how many are still there N weeks later. The axis is not the calendar: it is the title's age.",
        "eje_semana_vida": "Week since entering",
        "eje_supervivencia": "Still in the Top 10",
        "cv_titulos": "Titles",
        "aviso_horas_globales": "Hours viewed is the global figure Netflix publishes. It is not broken down by country and does not respond to the filter.",
        "aviso_ranking": "The Top 10 is a rank, not a volume: #1 in Uruguay and #1 in the United States are not the same amount of anything.",
        "meta_publicado": "Published",
        "banda_sub_honesta": "What each country watches on Netflix —on Netflix, not everything they watch— and how much it matches the rest of the world",
        "f_region": "Quick pick",
        "ultima_actualizacion": "Last updated",

        # --- Categories ---
        "cat_films": "Films",
        "cat_tv": "TV",
        "proc_local": "Local",
        "proc_importado": "Imported",
        "proc_sin_dato": "No data",

        # --- Gauges ---
        "tablero_senales": "Signal board",
        "med_gusto": "Own taste",
        "med_alcance": "Reach of the #1",
        "med_rotacion": "Top 10 turnover",
        "med_cobertura": "Data coverage",
        "medidores_pie": (
            "Own taste: how far a Top 10 drifts from what the world watches · "
            "Reach of the #1: share of countries led by the most widespread "
            "title · Turnover: titles new since last week · Coverage: ranking "
            "rows with a known genre"
        ),

        # --- Acts ---
        "tab_ahora": "What's being watched",
        "tab_ahora_sub": "A snapshot of the latest published week",
        "tab_gusto": "Global taste and local taste",
        "tab_gusto_sub": "How closely each country tracks the rest of the world",
        "tab_titulos": "The life of a title",
        "tab_titulos_sub": "How long they last, how far they travel, how solid the data is",
        "tab_calidad": "Data quality",

        # --- KPIs ---
        "kpi_paises": "Countries with data",
        "kpi_titulos": "Distinct titles",
        "kpi_horas": "Hours viewed (global)",
        "kpi_gusto": "Average own taste",
        "kpi_semanas": "Weeks covered",
        "sin_comparable": "no comparable prior period",
        "sin_cambios": "no change",
        "vs_previo": "vs. previous window",

        # --- Charts ---
        "g_top_global": "Global Top 10 of the week",
        "g_top_global_sub": "Hours viewed, as published by Netflix",
        "g_numero_uno": "Who leads in each country",
        "g_numero_uno_sub": "Titles that were #1 in at least one country this week",
        "g_ranking_gusto": "Countries ranked by own taste",
        "g_ranking_gusto_sub": "1 = watches what nobody else does · 0 = watches exactly the global list",
        "g_evolucion": "How own taste evolved",
        "g_evolucion_sub": "Rolling average over the filtered weeks",
        "g_cuota_local": "How much of the Top 10 is home-grown",
        "g_cuota_local_sub": "Needs the TMDB match; computed on matched titles only",
        "g_permanencia": "The titles that lasted longest",
        "g_permanencia_sub": "Distinct weeks inside some country's Top 10",
        "g_alcance_horas": "Reach against hours viewed",
        "g_alcance_horas_sub": "Each dot is a title. Log scale on hours",
        "g_tabla_titulos": "Every title in the filter",

        # --- Axes ---
        "eje_semana": "Week",
        "eje_pais": "Country",
        "eje_titulo": "Title",
        "eje_horas": "Hours viewed",
        "eje_vistas": "Views",
        "eje_puesto": "Rank",
        "eje_indice": "Own-taste index",
        "eje_paises": "Countries",
        "eje_semanas": "Weeks",
        "eje_alcance": "Reach (% of countries)",
        "eje_categoria": "Type",
        "eje_genero": "Genre",
        "eje_anio": "Year",
        "eje_cuota": "Local share (%)",

        # --- Narrative ---
        "narrativa_titulo": "Insights and narrative",
        "narrativa_ia": "Write with AI",
        "narrativa_ia_no_disp": "No GEMINI_API_KEY: the summary uses rules",
        "narrativa_sin_mejor": "Nothing to highlight with this filter.",
        "narrativa_sin_alerta": "No warning signals with this filter.",
        "ver_pestana": "see",
        "narrativa_mejor": "MOST NOTABLE",
        "narrativa_alerta": "WORTH A CLOSER LOOK",
        "narrativa_fuente": "Text source",
        "fuente_reglas": "Generated by deterministic rules",
        "fuente_llm": "Written by Gemini from the aggregates",
        "ver": "see",

        # --- Data quality ---
        "calidad_titulo": "Traceability and coverage",
        "calidad_intro": (
            "Every number in this app comes from an identified public source. "
            "This tab exists so it can be audited without reading the code."
        ),
        "calidad_fuentes": "Where each piece comes from",
        "calidad_cobertura": "Enrichment coverage",
        "calidad_candidatos": "Candidate titles",
        "calidad_cruzados": "Matched titles",
        "calidad_limitaciones": "Known limitations",
        "col_paso": "Step",
        "col_fuente": "Source",
        "col_filas": "Rows",
        "col_obtenido": "Fetched",
        "col_metrica": "Metric",
        "col_valor": "Value",
        "fuente_al_dia": "current",
        "fuente_congelada": "not updating",
        "fuente_sin_fecha": "undated",

        # --- Caveats ---
        "aviso_top10": (
            "This is the Top 10, not the full catalogue. A title missing from "
            "a country's Top 10 is not a title nobody watched: it is a title "
            "with no data."
        ),
        "aviso_metodologia": (
            "Netflix does not publish how it counts a \"view\". Hours viewed "
            "are used exactly as published, with no recalculation."
        ),
        "aviso_solo_netflix": (
            "This is Netflix, not \"streaming\". Disney+, Prime Video and Max "
            "are absent, so this does not measure a country's screen "
            "consumption: it measures consumption inside one platform."
        ),
        "aviso_indice": (
            "The own-taste index was built for this dashboard; it is not an "
            "industry standard. It compares countries with each other and with "
            "their own past, not against an external threshold."
        ),
        "aviso_denominador": (
            "Reach is divided by the countries with data that week, not by 94: "
            "Netflix added countries over time."
        ),
        "aviso_cruce": (
            "Genre, year and country of origin come from TMDB, matched by "
            "title. Whatever did not match is left without those fields and "
            "counted separately, rather than imputed."
        ),
        "aviso_fuente_vieja": (
            "Netflix publishes on Tuesdays. The latest available file is from "
            "{publicado}, {dias} days ago: the source may be lagging."
        ),

        # --- Empty states ---
        "sin_datos": "No data for this filter.",
        "sin_datos_ayuda": "Try widening the period or adding countries.",
        "sin_cruce": (
            "Not enough TMDB coverage for this view yet. Current coverage: "
            "{cobertura}."
        ),
    },
}

# Las categorías que publica Netflix, traducidas. La clave sigue siendo el
# valor crudo, así que filtrar por "Films" funciona en los dos idiomas.
CATEGORIA_ETIQUETA = {
    "es": {"Films": "Películas", "TV": "Series"},
    "en": {"Films": "Films", "TV": "TV"},
}

# Géneros de TMDB. Se piden en español (`language=es-ES`), así que el que hay
# que traducir es el inglés. Sin esta tabla, el modo inglés mostraba géneros en
# castellano: es el error exacto que se cometió en el proyecto anterior.
GENERO_EN = {
    "Acción": "Action", "Aventura": "Adventure", "Animación": "Animation",
    "Comedia": "Comedy", "Crimen": "Crime", "Documental": "Documentary",
    "Drama": "Drama", "Familia": "Family", "Fantasía": "Fantasy",
    "Historia": "History", "Terror": "Horror", "Música": "Music",
    "Misterio": "Mystery", "Romance": "Romance",
    "Ciencia ficción": "Science Fiction", "Película de TV": "TV Movie",
    "Suspense": "Thriller", "Suspenso": "Thriller", "Bélica": "War",
    "Guerra": "War", "Western": "Western",
    # Géneros que sólo existen del lado de series.
    "Action & Adventure": "Action & Adventure", "Kids": "Kids",
    "News": "News", "Reality": "Reality",
    "Sci-Fi & Fantasy": "Sci-Fi & Fantasy", "Soap": "Soap",
    "Talk": "Talk", "War & Politics": "War & Politics",
}

# Nombres de países: Netflix los publica en inglés. Sólo se traducen los que
# cambian de verdad; el resto se muestra tal cual, que es lo correcto.
PAIS_ES = {
    "Argentina": "Argentina", "Brazil": "Brasil", "Spain": "España",
    "Mexico": "México", "United States": "Estados Unidos", "France": "Francia",
    "Germany": "Alemania", "Italy": "Italia", "Japan": "Japón",
    "South Korea": "Corea del Sur", "United Kingdom": "Reino Unido",
    "Chile": "Chile", "Colombia": "Colombia", "Peru": "Perú",
    "Uruguay": "Uruguay", "Canada": "Canadá", "Australia": "Australia",
    "India": "India", "Indonesia": "Indonesia", "Thailand": "Tailandia",
    "Taiwan": "Taiwán", "Turkey": "Turquía", "Netherlands": "Países Bajos",
    "Belgium": "Bélgica", "Switzerland": "Suiza", "Portugal": "Portugal",
    "Poland": "Polonia", "Sweden": "Suecia", "Norway": "Noruega",
    "Denmark": "Dinamarca", "Finland": "Finlandia", "Greece": "Grecia",
    "Croatia": "Croacia", "Hungary": "Hungría", "Bulgaria": "Bulgaria",
    "Serbia": "Serbia", "Luxembourg": "Luxemburgo", "Malaysia": "Malasia",
    "Vietnam": "Vietnam", "Philippines": "Filipinas", "Singapore": "Singapur",
    "Egypt": "Egipto", "Morocco": "Marruecos", "South Africa": "Sudáfrica",
    "Saudi Arabia": "Arabia Saudita", "Czechia": "Chequia",
    "Romania": "Rumania", "Ukraine": "Ucrania", "Israel": "Israel",
    "New Zealand": "Nueva Zelanda", "Ireland": "Irlanda", "Austria": "Austria",
    "Bahamas": "Bahamas", "Bahrain": "Baréin", "Bangladesh": "Bangladés",
    "Bolivia": "Bolivia", "Costa Rica": "Costa Rica", "Cyprus": "Chipre",
    "Czech Republic": "Chequia", "Dominican Republic": "República Dominicana",
    "Ecuador": "Ecuador", "El Salvador": "El Salvador", "Estonia": "Estonia",
    "Guadeloupe": "Guadalupe", "Guatemala": "Guatemala", "Honduras": "Honduras",
    "Hong Kong": "Hong Kong", "Iceland": "Islandia", "Jamaica": "Jamaica",
    "Jordan": "Jordania", "Kenya": "Kenia", "Kuwait": "Kuwait",
    "Latvia": "Letonia", "Lebanon": "Líbano", "Lithuania": "Lituania",
    "Maldives": "Maldivas", "Malta": "Malta", "Martinique": "Martinica",
    "Mauritius": "Mauricio", "New Caledonia": "Nueva Caledonia",
    "Nicaragua": "Nicaragua", "Nigeria": "Nigeria", "Oman": "Omán",
    "Pakistan": "Pakistán", "Panama": "Panamá", "Paraguay": "Paraguay",
    "Qatar": "Catar", "Russia": "Rusia", "Réunion": "Reunión",
    "Slovakia": "Eslovaquia", "Slovenia": "Eslovenia", "Sri Lanka": "Sri Lanka",
    "Trinidad and Tobago": "Trinidad y Tobago",
    "United Arab Emirates": "Emiratos Árabes Unidos", "Venezuela": "Venezuela",
}

# Etiqueta de cada paso del manifest. Sin esto, la tabla de fuentes del panel
# de calidad mostraba la clave cruda del ETL en los dos idiomas.
PASO_ETIQUETA = {
    "es": {
        "ranking_paises": "Top 10 por país",
        "ranking_global": "Top 10 global",
        "enriquecimiento": "Género y origen",
    },
    "en": {
        "ranking_paises": "Top 10 by country",
        "ranking_global": "Global Top 10",
        "enriquecimiento": "Genre and origin",
    },
}


def t(clave: str, lang: str = "es", **fmt) -> str:
    """Devuelve el texto. Si falta la clave, lo dice en vez de romper."""
    idioma = TEXTOS.get(lang) or TEXTOS["es"]
    texto = idioma.get(clave)
    if texto is None:
        # Un KeyError acá tumbaría una salida entera de Shiny y dejaría la
        # tarjeta en blanco sin explicación. Es preferible que se vea.
        return f"⟨{clave}⟩"
    return texto.format(**fmt) if fmt else texto


def categoria_label(categoria: str | None, lang: str = "es") -> str:
    if categoria is None:
        return t("proc_sin_dato", lang)
    return CATEGORIA_ETIQUETA.get(lang, {}).get(str(categoria), str(categoria))


def genero_label(genero: str | None, lang: str = "es") -> str:
    if genero is None:
        return "—"
    if lang == "es":
        return str(genero)
    return GENERO_EN.get(str(genero), str(genero))


def pais_label(pais: str | None, lang: str = "es") -> str:
    if pais is None:
        return "—"
    if lang == "en":
        return str(pais)
    return PAIS_ES.get(str(pais), str(pais))


def paso_label(clave: str, lang: str = "es") -> str:
    return PASO_ETIQUETA.get(lang, {}).get(clave, clave)
