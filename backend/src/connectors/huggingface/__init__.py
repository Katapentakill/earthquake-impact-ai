"""Hugging Face, por su servicio de Inference Providers."""

from __future__ import annotations

import logging
import time

import httpx

from src.core.config import AiSettings
from src.modules.impact.contracts import AiModel, AiUnavailable

log = logging.getLogger("monitor.ai")
URL = "https://router.huggingface.co/v1/chat/completions"
# Si el modelo se está cargando (503) se espera y se reintenta, pero no para siempre.
ATTEMPTS = 3
LOADING_PAUSE_S = 20.0


class HuggingFace(AiModel):
    """Le pasa una pregunta al modelo configurado y entrega su texto."""

    available = True

    def __init__(self, token: str, settings: AiSettings, transport: httpx.BaseTransport | None = None) -> None:
        self.model = settings.model
        self._headers = {"Authorization": f"Bearer {token}"}
        self._timeout = settings.timeout_s
        self._transport = transport

    def complete(self, system: str, user: str) -> str:
        """La respuesta del modelo, sin interpretar."""
        question = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_tokens": 2500,
            "temperature": 0.3,
            "top_p": 0.9,
        }
        try:
            with httpx.Client(timeout=self._timeout, headers=self._headers, transport=self._transport) as client:
                for attempt in range(1, ATTEMPTS + 1):
                    response = client.post(URL, json=question)
                    if response.status_code != 503 or attempt == ATTEMPTS:
                        break
                    log.warning("El modelo se está cargando (%s de %s)", attempt, ATTEMPTS)
                    time.sleep(LOADING_PAUSE_S)
                response.raise_for_status()
                choices = response.json().get("choices") or [{}]
                return choices[0].get("message", {}).get("content") or ""
        except httpx.HTTPStatusError as error:
            raise AiUnavailable(f"respondió {error.response.status_code}") from error
        except (httpx.HTTPError, ValueError) as error:
            raise AiUnavailable(type(error).__name__) from error
