"""Registro cerrado de herramientas (allowlist) sobre `model_service`.

Solo expone `predict_single` y `get_metrics` con esquemas Pydantic estrictos
de argumentos y traducción de `RuntimeError` a `ErrorModeloNoDisponible`.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, Iterable, Optional, Type

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from api.agente.configuracion import ErrorModeloNoDisponible
from api.schemas import validar_texto_oferta

logger = logging.getLogger("api.agente.herramientas")


class ArgsPredictSingle(BaseModel):
    """Esquema de argumentos para la herramienta `predict_single`."""

    model_config = ConfigDict(extra="forbid")

    texto: str = Field(..., description="Descripción de la oferta laboral a clasificar.")

    @field_validator("texto")
    @classmethod
    def validar_texto(cls, valor: str) -> str:
        """Reutiliza el validador oficial de la API (15..5000 caracteres)."""
        return validar_texto_oferta(valor)


class ArgsGetMetrics(BaseModel):
    """Esquema de argumentos vacío para la herramienta `get_metrics`."""

    model_config = ConfigDict(extra="forbid")


class RegistroHerramientas:
    """Lista blanca cerrada de herramientas ejecutables por el agente."""

    def __init__(self, servicio_modelo: Any) -> None:
        """Inicializa el registro inyectando la instancia de `model_service`."""
        self._servicio_modelo = servicio_modelo
        self._catalogo: Dict[str, tuple[Type[BaseModel], Callable[[BaseModel], Dict[str, Any]]]] = {
            "predict_single": (ArgsPredictSingle, self._ejecutar_predict_single),
            "get_metrics": (ArgsGetMetrics, self._ejecutar_get_metrics),
        }

    def _ejecutar_predict_single(self, args: ArgsPredictSingle) -> Dict[str, Any]:
        """Ejecuta `model_service.predict_single` capturando fallos del modelo."""
        try:
            return self._servicio_modelo.predict_single(args.texto)
        except RuntimeError as exc:
            logger.error("Fallo del modelo en predict_single: %s", exc)
            raise ErrorModeloNoDisponible(
                "El servicio de clasificación no está disponible en este momento; intenta más tarde."
            ) from exc

    def _ejecutar_get_metrics(self, _args: ArgsGetMetrics) -> Dict[str, Any]:
        """Ejecuta `model_service.get_metrics` capturando archivos faltantes o fallos."""
        try:
            return self._servicio_modelo.get_metrics()
        except (FileNotFoundError, RuntimeError) as exc:
            logger.error("Fallo al obtener métricas del modelo: %s", exc)
            raise ErrorModeloNoDisponible(
                "Las métricas del modelo no están disponibles en este momento."
            ) from exc

    def ejecutar(
        self,
        nombre_herramienta: str,
        argumentos: Optional[Dict[str, Any]] = None,
        permitidas: Optional[Iterable[str]] = None,
    ) -> Dict[str, Any]:
        """Valida y ejecuta una herramienta de la lista blanca.

        Ejemplo:
            >>> # registro.ejecutar("predict_single", {"texto": "Conductor con carnet C+E para ruta nacional."})
            >>> # {"sector_predicho": "transporte_logistica", ...}

        Raises:
            ValueError: Si la herramienta no existe, no está permitida o sus argumentos no validan.
            ErrorModeloNoDisponible: Si el modelo ML falla o no está cargado.
        """
        if nombre_herramienta not in self._catalogo:
            raise ValueError(f"Herramienta '{nombre_herramienta}' no registrada en el catálogo.")

        if permitidas is not None and nombre_herramienta not in set(permitidas):
            raise ValueError(
                f"Herramienta '{nombre_herramienta}' no está autorizada para este especialista."
            )

        schema_cls, manejador = self._catalogo[nombre_herramienta]
        try:
            args_validados = schema_cls(**(argumentos or {}))
        except ValidationError as exc:
            raise ValueError(f"Argumentos inválidos para '{nombre_herramienta}': {exc}") from exc

        return manejador(args_validados)
