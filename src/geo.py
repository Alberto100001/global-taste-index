"""Con qué código se busca cada país en el mapa, y cuáles van como punto.

## Por qué un mapamundi, y por qué con puntos

Hubo un mapa de mosaicos —un cuadrado igual por país, con su sigla— porque el
planisferio esconde a los mercados chicos: Hong Kong, Martinica, Guadalupe,
Reunión y Nueva Caledonia no tienen geometría propia en Plotly, y Maldivas,
Malta, Bahréin, Singapur y Mauricio miden un píxel. Era correcto y no se
entendía. Alberto, el 2026-12-31: *"numéricamente está bien, pero para una
persona promedio no lo va a entender"*. Nadie reconoce el mundo en noventa y
tres cuadrados con siglas; todos lo reconocen en un planisferio.

Lo que el planisferio esconde se dibuja encima, como un punto del mismo color
y con el mismo cartel al pasar el mouse. Así no falta ninguno.
"""

from __future__ import annotations

# Códigos ISO 3166-1 alfa-2: con los que TMDB dice de dónde es un título.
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

# Alfa-3: con los que Plotly encuentra la geometría.
#
# Al agregar un mercado hay que darle los dos códigos acá, o el mapa lo
# descarta en silencio. Hay un test que lo caza
# (`test_todo_pais_de_los_datos_tiene_lugar_en_el_mapa`).
ISO3: dict[str, str] = {
    "Argentina": "ARG", "Australia": "AUS", "Austria": "AUT",
    "Bahamas": "BHS", "Bahrain": "BHR", "Bangladesh": "BGD", "Belgium": "BEL",
    "Bolivia": "BOL", "Brazil": "BRA", "Bulgaria": "BGR", "Canada": "CAN",
    "Chile": "CHL", "Colombia": "COL", "Costa Rica": "CRI", "Croatia": "HRV",
    "Cyprus": "CYP", "Czech Republic": "CZE", "Denmark": "DNK",
    "Dominican Republic": "DOM", "Ecuador": "ECU", "Egypt": "EGY",
    "El Salvador": "SLV", "Estonia": "EST", "Finland": "FIN", "France": "FRA",
    "Germany": "DEU", "Greece": "GRC", "Guadeloupe": "GLP",
    "Guatemala": "GTM", "Honduras": "HND", "Hong Kong": "HKG",
    "Hungary": "HUN", "Iceland": "ISL", "India": "IND", "Indonesia": "IDN",
    "Ireland": "IRL", "Israel": "ISR", "Italy": "ITA", "Jamaica": "JAM",
    "Japan": "JPN", "Jordan": "JOR", "Kenya": "KEN", "Kuwait": "KWT",
    "Latvia": "LVA", "Lebanon": "LBN", "Lithuania": "LTU",
    "Luxembourg": "LUX", "Malaysia": "MYS", "Maldives": "MDV", "Malta": "MLT",
    "Martinique": "MTQ", "Mauritius": "MUS", "Mexico": "MEX",
    "Morocco": "MAR", "Netherlands": "NLD", "New Caledonia": "NCL",
    "New Zealand": "NZL", "Nicaragua": "NIC", "Nigeria": "NGA",
    "Norway": "NOR", "Oman": "OMN", "Pakistan": "PAK", "Panama": "PAN",
    "Paraguay": "PRY", "Peru": "PER", "Philippines": "PHL", "Poland": "POL",
    "Portugal": "PRT", "Qatar": "QAT", "Romania": "ROU", "Russia": "RUS",
    "Réunion": "REU", "Saudi Arabia": "SAU", "Serbia": "SRB",
    "Singapore": "SGP", "Slovakia": "SVK", "Slovenia": "SVN",
    "South Africa": "ZAF", "South Korea": "KOR", "Spain": "ESP",
    "Sri Lanka": "LKA", "Sweden": "SWE", "Switzerland": "CHE",
    "Taiwan": "TWN", "Thailand": "THA", "Trinidad and Tobago": "TTO",
    "Turkey": "TUR", "Ukraine": "UKR", "United Arab Emirates": "ARE",
    "United Kingdom": "GBR", "United States": "USA", "Uruguay": "URY",
    "Venezuela": "VEN", "Vietnam": "VNM",
}

# país -> (latitud, longitud) de los que no se ven a escala mundial.
#
# Los vecinos están corridos un par de grados para que los puntos no se pisen:
# Bahréin y Catar, las dos islas del Caribe francés, Reunión y Mauricio.
PUNTOS: dict[str, tuple[float, float]] = {
    "Bahamas": (24.7, -77.0),
    "Guadeloupe": (18.0, -61.8),
    "Martinique": (14.2, -60.0),
    "Trinidad and Tobago": (10.0, -60.8),
    "Luxembourg": (49.7, 6.1),
    "Malta": (35.9, 14.4),
    "Bahrain": (27.6, 49.6),
    "Qatar": (24.6, 52.6),
    "Maldives": (3.5, 73.3),
    "Singapore": (1.3, 103.8),
    "Hong Kong": (22.3, 114.2),
    "Mauritius": (-19.4, 59.0),
    "Réunion": (-22.6, 54.4),
    "New Caledonia": (-21.3, 165.5),
}
