"""Dónde queda cada país, para el mapa de mosaicos.

Un mapa coroplético de verdad no sirve para esta lámina. Plotly dibuja la
geometría de Natural Earth, que no tiene a Hong Kong, Martinica, Guadalupe,
Reunión ni Nueva Caledonia —los cinco están en los datos— y hace que
Maldivas, Malta, Bahréin, Singapur y Mauricio midan un píxel. Un mapa que
se come quince de los noventa y tres rompe el número del titular, y encima
le da a Rusia cien veces el peso de Uruguay cuando los dos valen un país.

Un mapa de mosaicos resuelve las dos cosas: un cuadrado igual por país,
puesto donde queda. Se ve el mapa y se cuentan los países.

Las coordenadas son aproximadas a propósito: solo definen en qué casillero
cae cada uno, y el casillero mide varios grados de lado.
"""

from __future__ import annotations

# país -> (latitud, longitud)
CENTROS: dict[str, tuple[float, float]] = {
    "Argentina": (-38.0, -64.0), "Australia": (-25.0, 134.0),
    "Austria": (47.5, 14.0), "Bahamas": (25.0, -77.0),
    "Bahrain": (26.0, 50.5), "Bangladesh": (24.0, 90.0),
    "Belgium": (50.8, 4.5), "Bolivia": (-17.0, -65.0),
    "Brazil": (-10.0, -52.0), "Bulgaria": (42.7, 25.0),
    "Canada": (56.0, -106.0), "Chile": (-33.0, -71.0),
    "Colombia": (4.0, -73.0), "Costa Rica": (10.0, -84.0),
    "Croatia": (45.1, 15.5), "Cyprus": (35.0, 33.0),
    "Czech Republic": (49.8, 15.5), "Denmark": (56.0, 10.0),
    "Dominican Republic": (19.0, -70.7), "Ecuador": (-1.5, -78.0),
    "Egypt": (26.0, 30.0), "El Salvador": (13.8, -88.9),
    "Estonia": (59.0, 26.0), "Finland": (64.0, 26.0),
    "France": (46.6, 2.2), "Germany": (51.0, 10.4),
    "Greece": (39.0, 22.0), "Guadeloupe": (16.2, -61.6),
    "Guatemala": (15.5, -90.2), "Honduras": (15.0, -86.5),
    "Hong Kong": (22.3, 114.2), "Hungary": (47.2, 19.5),
    "Iceland": (65.0, -18.0), "India": (21.0, 78.0),
    "Indonesia": (-2.0, 118.0), "Ireland": (53.4, -8.0),
    "Israel": (31.5, 34.8), "Italy": (42.8, 12.6),
    "Jamaica": (18.1, -77.3), "Japan": (36.0, 138.0),
    "Jordan": (31.0, 36.2), "Kenya": (0.2, 37.9),
    "Kuwait": (29.3, 47.5), "Latvia": (56.9, 24.6),
    "Lebanon": (33.9, 35.9), "Lithuania": (55.2, 23.9),
    "Luxembourg": (49.8, 6.1), "Malaysia": (4.2, 102.0),
    "Maldives": (3.2, 73.0), "Malta": (35.9, 14.4),
    "Martinique": (14.6, -61.0), "Mauritius": (-20.3, 57.6),
    "Mexico": (23.6, -102.5), "Morocco": (31.8, -7.1),
    "Netherlands": (52.1, 5.3), "New Caledonia": (-21.3, 165.5),
    "New Zealand": (-41.0, 174.0), "Nicaragua": (12.9, -85.2),
    "Nigeria": (9.1, 8.7), "Norway": (61.0, 8.5),
    "Oman": (21.0, 57.0), "Pakistan": (30.4, 69.3),
    "Panama": (8.5, -80.8), "Paraguay": (-23.4, -58.4),
    "Peru": (-9.2, -75.0), "Philippines": (12.9, 121.8),
    "Poland": (51.9, 19.1), "Portugal": (39.4, -8.2),
    "Qatar": (25.3, 51.2), "Romania": (45.9, 25.0),
    "Russia": (61.5, 105.0), "R\u00e9union": (-21.1, 55.5),
    "Saudi Arabia": (24.0, 45.0), "Serbia": (44.0, 21.0),
    "Singapore": (1.35, 103.8), "Slovakia": (48.7, 19.7),
    "Slovenia": (46.2, 15.0), "South Africa": (-30.6, 22.9),
    "South Korea": (36.5, 127.8), "Spain": (40.5, -3.7),
    "Sri Lanka": (7.9, 80.8), "Sweden": (60.1, 18.6),
    "Switzerland": (46.8, 8.2), "Taiwan": (23.7, 121.0),
    "Thailand": (15.9, 101.0), "Trinidad and Tobago": (10.7, -61.2),
    "Turkey": (39.0, 35.2), "Ukraine": (48.4, 31.2),
    "United Arab Emirates": (24.0, 54.0), "United Kingdom": (55.4, -3.4),
    "United States": (39.8, -98.6), "Uruguay": (-32.5, -55.8),
    "Venezuela": (6.4, -66.6), "Vietnam": (14.1, 108.3),
}

COLUMNAS = 46
FILAS = 24


def mosaicos(paises) -> dict[str, tuple[int, int]]:
    """país -> (columna, fila) en la grilla, sin dos en el mismo casillero.

    Los países que no están en CENTROS quedan afuera: es preferible que
    falte uno a inventarle una posición en el mapa.
    """
    ocupados: dict[tuple[int, int], str] = {}
    salida: dict[str, tuple[int, int]] = {}
    # En orden de latitud y después longitud, para que el desempate sea
    # estable: si dependiera del orden de llegada, el mapa se reacomodaría
    # solo cada vez que cambia el filtro.
    conocidos = [p for p in paises if str(p) in CENTROS]
    conocidos.sort(key=lambda p: (-CENTROS[str(p)][0], CENTROS[str(p)][1]))
    for pais in conocidos:
        lat, lon = CENTROS[str(pais)]
        col = int(round((lon + 180.0) / 360.0 * (COLUMNAS - 1)))
        fil = int(round((90.0 - lat) / 180.0 * (FILAS - 1)))
        salida[str(pais)] = _casillero_libre(col, fil, ocupados, str(pais))
    return salida


def _casillero_libre(col, fil, ocupados, pais) -> tuple[int, int]:
    """El casillero pedido, o el más cercano que esté libre.

    Europa tiene treinta y pico de países en un pañuelo, así que chocan de
    a montones. Se busca en anillos crecientes para que el que se corre lo
    haga lo menos posible y el mapa siga siendo reconocible.
    """
    for radio in range(0, 9):
        candidatos = []
        for dc in range(-radio, radio + 1):
            for df in range(-radio, radio + 1):
                if max(abs(dc), abs(df)) != radio:
                    continue
                c, f = col + dc, fil + df
                if 0 <= c < COLUMNAS and 0 <= f < FILAS and (c, f) not in ocupados:
                    candidatos.append((dc * dc + df * df, c, f))
        if candidatos:
            _, c, f = min(candidatos)
            ocupados[(c, f)] = pais
            return c, f
    return col, fil
