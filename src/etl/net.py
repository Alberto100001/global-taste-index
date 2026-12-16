"""Capa HTTP compartida: timeout, reintentos con backoff y errores tipados.

Toda llamada de red del ETL pasa por acá. El motivo es concreto: durante el
relevamiento de fuentes, el endpoint de datos del Banco Mundial se colgó por
completo mientras su endpoint de metadata respondía en 50 ms. Un pipeline que
asume que la red responde se rompe en la demo, no en el desarrollo.
"""
from __future__ import annotations

import hashlib
import logging
import time
from typing import Any, Mapping

import requests

from src import config

log = logging.getLogger(__name__)


class SourceUnavailable(RuntimeError):
    """La fuente no respondió después de agotar los reintentos."""

    def __init__(self, url: str, motivo: str):
        self.url = url
        self.motivo = motivo
        super().__init__(f"Fuente no disponible ({motivo}): {url}")


def get(
    url: str,
    *,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
    timeout: int = config.HTTP_TIMEOUT,
    retries: int = config.HTTP_RETRIES,
    backoff: float = 1.6,
) -> requests.Response:
    """GET con reintentos. Reintenta ante error de red y ante 5xx/429, no ante 4xx."""
    base_headers = {"User-Agent": config.USER_AGENT}
    if headers:
        base_headers.update(headers)

    ultimo = "desconocido"
    for intento in range(1, retries + 1):
        try:
            resp = requests.get(
                url, params=params, headers=base_headers, timeout=timeout
            )
        except requests.RequestException as exc:
            ultimo = type(exc).__name__
            log.warning("intento %d/%d falló en %s: %s", intento, retries, url, ultimo)
        else:
            if resp.status_code < 400:
                return resp
            # 4xx (salvo 429) es un problema de la petición: no insistir.
            if resp.status_code != 429 and resp.status_code < 500:
                raise SourceUnavailable(url, f"HTTP {resp.status_code}")
            ultimo = f"HTTP {resp.status_code}"
            log.warning("intento %d/%d devolvió %s en %s", intento, retries, ultimo, url)

        if intento < retries:
            time.sleep(backoff ** intento)

    raise SourceUnavailable(url, ultimo)


def get_json(url: str, **kwargs: Any) -> Any:
    resp = get(url, **kwargs)
    try:
        return resp.json()
    except ValueError as exc:
        raise SourceUnavailable(url, f"respuesta no es JSON ({exc})") from exc


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
