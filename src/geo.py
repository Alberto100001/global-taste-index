"""Dónde va cada país en el mapa de mosaicos, y con qué sigla.

## Por qué no un coroplético

Plotly dibuja la geometría de Natural Earth, que no tiene a Hong Kong,
Martinica, Guadalupe, Reunión ni Nueva Caledonia —los cinco están en los
datos— y hace que Maldivas, Malta, Bahréin, Singapur y Mauricio midan un
píxel. Un mapa que se come quince de los noventa y tres rompe el número del
titular, y encima le da a Rusia cien veces el peso de Uruguay cuando los dos
valen un país.

## Por qué no la grilla calculada que había antes

La primera versión ponía cada país en el casillero que le tocaba por su
latitud y longitud, y corría al que chocaba al casillero libre más cercano.
Funcionaba como aproximación y se veía como lo que era: Europa tiene treinta
y cinco países en un pañuelo, así que la mitad terminaba empujada sobre el
Atlántico y el norte de África, y el resultado era una mancha. Alberto lo
dijo sin vueltas el 2026-12-18: *"no me gustó este tipo de mapa"*.

**Un mapa de mosaicos no se calcula, se dibuja.** Las posiciones de acá
están puestas a mano, país por país, como hacen los tile grid maps de la
prensa: se conserva la vecindad —quién está al norte de quién, qué toca con
qué— y se sacrifica la distancia exacta, que es justo lo que sobra cuando
cada país vale un cuadrado. Europa entra entera y legible, y el Caribe
también, que en la versión calculada se pisaba con Centroamérica.

Cada cuadrado lleva su sigla ISO adentro: sin eso el mapa es decorativo
—noventa y tres cuadrados anónimos— y no se puede contestar la única
pregunta que importa mirándolo, que es *cuál es cuál*.
"""

from __future__ import annotations

COLUMNAS = 26
FILAS = 15

# país -> (columna, fila). Fila 0 es el norte.
#
# Al agregar un mercado nuevo hay que darle acá su casillero y su sigla, o el
# mapa lo descarta en silencio. Hay un test que lo caza
# (`test_todo_pais_de_los_datos_tiene_lugar_en_el_mapa`).
CASILLEROS: dict[str, tuple[int, int]] = {
    # ---- América del Norte, Centroamérica y el Caribe ----
    "Canada": (2, 2),
    "United States": (2, 3),
    "Bahamas": (4, 4),
    "Mexico": (1, 4),
    "Guatemala": (1, 5),
    "Honduras": (2, 5),
    "Jamaica": (3, 5),
    "Dominican Republic": (4, 5),
    "Guadeloupe": (5, 5),
    "El Salvador": (1, 6),
    "Nicaragua": (2, 6),
    "Martinique": (5, 6),
    "Costa Rica": (2, 7),
    "Panama": (3, 7),
    "Trinidad and Tobago": (5, 7),
    # ---- Sudamérica ----
    "Colombia": (3, 8),
    "Venezuela": (4, 8),
    "Ecuador": (3, 9),
    "Brazil": (5, 9),
    "Peru": (3, 10),
    "Bolivia": (4, 10),
    "Paraguay": (4, 11),
    "Chile": (3, 12),
    "Argentina": (4, 12),
    "Uruguay": (5, 12),
    # ---- Europa ----
    "Norway": (10, 0),
    "Sweden": (11, 0),
    "Finland": (12, 0),
    "Iceland": (8, 1),
    "Denmark": (10, 1),
    "Estonia": (12, 1),
    "Latvia": (13, 1),
    "Russia": (16, 1),
    "Ireland": (8, 2),
    "United Kingdom": (9, 2),
    "Netherlands": (10, 2),
    "Germany": (11, 2),
    "Poland": (12, 2),
    "Lithuania": (13, 2),
    "Belgium": (9, 3),
    "Luxembourg": (10, 3),
    "Czech Republic": (11, 3),
    "Slovakia": (12, 3),
    "Ukraine": (13, 3),
    "Portugal": (8, 4),
    "Spain": (9, 4),
    "France": (10, 4),
    "Switzerland": (11, 4),
    "Austria": (12, 4),
    "Hungary": (13, 4),
    "Romania": (14, 4),
    "Italy": (11, 5),
    "Slovenia": (12, 5),
    "Croatia": (13, 5),
    "Serbia": (14, 5),
    "Bulgaria": (15, 5),
    "Turkey": (16, 5),
    "Malta": (11, 6),
    "Greece": (14, 6),
    "Cyprus": (16, 6),
    # ---- Medio Oriente ----
    "Lebanon": (15, 7),
    "Kuwait": (17, 7),
    "Bahrain": (18, 7),
    "Israel": (15, 8),
    "Jordan": (16, 8),
    "Saudi Arabia": (17, 8),
    "Qatar": (18, 8),
    "United Arab Emirates": (18, 9),
    "Oman": (18, 10),
    # ---- África ----
    "Morocco": (10, 7),
    "Egypt": (14, 8),
    "Nigeria": (12, 10),
    "Kenya": (15, 11),
    "Mauritius": (16, 12),
    "South Africa": (13, 13),
    "Réunion": (16, 13),
    # ---- Asia del Sur ----
    "Pakistan": (19, 8),
    "India": (20, 9),
    "Bangladesh": (21, 9),
    "Maldives": (19, 11),
    "Sri Lanka": (20, 11),
    # ---- Asia oriental y sudeste ----
    "South Korea": (24, 5),
    "Japan": (25, 5),
    "Hong Kong": (23, 7),
    "Taiwan": (24, 7),
    "Thailand": (22, 9),
    "Vietnam": (23, 9),
    "Philippines": (24, 9),
    "Malaysia": (22, 10),
    "Singapore": (23, 10),
    "Indonesia": (23, 11),
    # ---- Oceanía ----
    "Australia": (24, 12),
    "New Caledonia": (25, 12),
    "New Zealand": (25, 13),
}

# La sigla que va escrita adentro del cuadrado. Son los códigos ISO 3166-1
# alfa-2, que es lo que la gente ya leyó mil veces en una matrícula o en un
# dominio: no hay que explicarlos.
SIGLAS: dict[str, str] = {
    "Argentina": "AR", "Australia": "AU", "Austria": "AT", "Bahamas": "BS",
    "Bahrain": "BH", "Bangladesh": "BD", "Belgium": "BE", "Bolivia": "BO",
    "Brazil": "BR", "Bulgaria": "BG", "Canada": "CA", "Chile": "CL",
    "Colombia": "CO", "Costa Rica": "CR", "Croatia": "HR", "Cyprus": "CY",
    "Czech Republic": "CZ", "Denmark": "DK", "Dominican Republic": "DO",
    "Ecuador": "EC", "Egypt": "EG", "El Salvador": "SV", "Estonia": "EE",
    "Finland": "FI", "France": "FR", "Germany": "DE", "Greece": "GR",
    "Guadeloupe": "GP", "Guatemala": "GT", "Honduras": "HN",
    "Hong Kong": "HK", "Hungary": "HU", "Iceland": "IS", "India": "IN",
    "Indonesia": "ID", "Ireland": "IE", "Israel": "IL", "Italy": "IT",
    "Jamaica": "JM", "Japan": "JP", "Jordan": "JO", "Kenya": "KE",
    "Kuwait": "KW", "Latvia": "LV", "Lebanon": "LB", "Lithuania": "LT",
    "Luxembourg": "LU", "Malaysia": "MY", "Maldives": "MV", "Malta": "MT",
    "Martinique": "MQ", "Mauritius": "MU", "Mexico": "MX", "Morocco": "MA",
    "Netherlands": "NL", "New Caledonia": "NC", "New Zealand": "NZ",
    "Nicaragua": "NI", "Nigeria": "NG", "Norway": "NO", "Oman": "OM",
    "Pakistan": "PK", "Panama": "PA", "Paraguay": "PY", "Peru": "PE",
    "Philippines": "PH", "Poland": "PL", "Portugal": "PT", "Qatar": "QA",
    "Romania": "RO", "Russia": "RU", "Réunion": "RE",
    "Saudi Arabia": "SA", "Serbia": "RS", "Singapore": "SG",
    "Slovakia": "SK", "Slovenia": "SI", "South Africa": "ZA",
    "South Korea": "KR", "Spain": "ES", "Sri Lanka": "LK", "Sweden": "SE",
    "Switzerland": "CH", "Taiwan": "TW", "Thailand": "TH",
    "Trinidad and Tobago": "TT", "Turkey": "TR", "Ukraine": "UA",
    "United Arab Emirates": "AE", "United Kingdom": "GB",
    "United States": "US", "Uruguay": "UY", "Venezuela": "VE",
    "Vietnam": "VN",
}

# Nombre viejo, por compatibilidad con quien importe `geo.CENTROS`.
CENTROS = CASILLEROS


def mosaicos(paises) -> dict[str, tuple[int, int]]:
    """país -> (columna, fila), sin dos en el mismo casillero.

    Los que no tienen casillero quedan afuera: es preferible que falte uno a
    inventarle una posición en el mapa. El test lo caza antes que el usuario.
    """
    return {
        str(p): CASILLEROS[str(p)]
        for p in dict.fromkeys(str(x) for x in paises)
        if str(p) in CASILLEROS
    }


def sigla(pais: str) -> str:
    """La sigla del país, o sus dos primeras letras si no la tenemos."""
    return SIGLAS.get(str(pais), str(pais)[:2].upper())
