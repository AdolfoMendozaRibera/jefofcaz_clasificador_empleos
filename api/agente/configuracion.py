"""Configuración centralizada y excepciones específicas del agente de IA.

Lee parámetros desde `params.yaml` (sección `agent`) y variables de entorno
(`GEMINI_API_KEY`, `GEMINI_MODEL`), aplicando el tope duro `max_steps <= 4`.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yaml

logger = logging.getLogger("api.agente.configuracion")

TOPE_DURO_MAX_STEPS = 4


class ErrorAgenteBase(Exception):
    """Excepción base para errores controlados del agente."""

    def __init__(self, mensaje: str, codigo_error: Optional[str] = None) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo_error = codigo_error


class ErrorConfiguracionLLM(ErrorAgenteBase):
    """Error cuando falta la clave de API o la configuración del LLM."""


class ErrorCuotaLLM(ErrorAgenteBase):
    """Error por límite de cuota local o del proveedor (HTTP 429)."""

    def __init__(
        self,
        mensaje: str,
        codigo_error: str = "cuota_proveedor",
        espera_segundos: Optional[int] = None,
    ) -> None:
        super().__init__(mensaje, codigo_error=codigo_error)
        self.espera_segundos = espera_segundos


class ErrorTiempoLLM(ErrorAgenteBase):
    """Error por timeout o fallo de comunicación con el proveedor LLM."""


class ErrorSalidaLLM(ErrorAgenteBase):
    """Error cuando la salida del LLM no cumple el esquema esperado."""


class ErrorModeloNoDisponible(ErrorAgenteBase):
    """Error cuando `model_service` no está cargado o falla al inferir (HTTP 503)."""


@dataclass(frozen=True)
class ConfiguracionAgente:
    """Parámetros inmutables de ejecución para el agente de ofertas laborales."""

    max_steps: int
    umbral_confianza_baja: float
    margen_hibrido: float
    rpm_limite_local: int
    timeout_llm_s: int
    max_chars_log: int
    modelo_llm: str
    gemini_api_key: Optional[str]


def _cargar_dotenv_si_existe(raiz: Path) -> None:
    """Carga variables de `.env` local si existen y no fueron definidas en el entorno."""
    ruta_env = raiz / ".env"
    if not ruta_env.exists():
        return
    with open(ruta_env, "r", encoding="utf-8") as f:
        for linea in f:
            limpia = linea.strip()
            if not limpia or limpia.startswith("#") or "=" not in limpia:
                continue
            clave, valor = limpia.split("=", 1)
            clave = clave.strip()
            valor = valor.strip().strip('"').strip("'")
            if clave and clave not in os.environ:
                os.environ[clave] = valor


def cargar_configuracion_agente(ruta_params: Optional[Path] = None) -> ConfiguracionAgente:
    """Carga la configuración del agente desde `params.yaml` y variables de entorno.

    Ejemplo:
        >>> cfg = cargar_configuracion_agente()
        >>> 1 <= cfg.max_steps <= 4
        True
    """
    raiz = Path(__file__).resolve().parent.parent.parent
    _cargar_dotenv_si_existe(raiz)
    archivo_params = ruta_params or (raiz / "params.yaml")

    datos_agente: dict = {}
    if archivo_params.exists():
        with open(archivo_params, "r", encoding="utf-8") as f:
            contenido = yaml.safe_load(f) or {}
            datos_agente = contenido.get("agent", {}) or {}

    max_steps_config = int(datos_agente.get("max_steps", TOPE_DURO_MAX_STEPS))
    if max_steps_config > TOPE_DURO_MAX_STEPS:
        logger.warning(
            "max_steps configurado (%s) supera el tope duro (%s); se recorta a %s.",
            max_steps_config,
            TOPE_DURO_MAX_STEPS,
            TOPE_DURO_MAX_STEPS,
        )
        max_steps_config = TOPE_DURO_MAX_STEPS
    elif max_steps_config < 1:
        logger.warning("max_steps configurado (%s) es menor a 1; se ajusta a 1.", max_steps_config)
        max_steps_config = 1

    modelo_defecto = str(datos_agente.get("modelo_defecto", "gemini-2.5-flash"))
    modelo_llm = os.getenv("GEMINI_MODEL", modelo_defecto).strip() or modelo_defecto
    gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip() or None

    return ConfiguracionAgente(
        max_steps=max_steps_config,
        umbral_confianza_baja=float(datos_agente.get("umbral_confianza_baja", 0.70)),
        margen_hibrido=float(datos_agente.get("margen_hibrido", 0.15)),
        rpm_limite_local=int(datos_agente.get("rpm_limite_local", 10)),
        timeout_llm_s=int(datos_agente.get("timeout_llm_s", 20)),
        max_chars_log=int(datos_agente.get("max_chars_log", 120)),
        modelo_llm=modelo_llm,
        gemini_api_key=gemini_api_key,
    )
