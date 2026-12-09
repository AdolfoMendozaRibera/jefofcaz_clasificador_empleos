"""Construcción, registro en logging y serialización de la traza del agente."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import logging
import time
from typing import Any, Dict, List, Optional
import uuid

from api.agente.schemas_agente import (
    EstadoFinalAgente,
    IntencionAgente,
    PasoTraza,
    TipoPasoTraza,
    TrazaEjecucion,
)

logger = logging.getLogger("api.agente.traza")


def resumir_entrada(texto: str, max_chars: int = 120) -> str:
    """Trunca el texto de entrada para no registrar ofertas íntegras en logs.

    Ejemplo:
        >>> resumir_entrada("Hola mundo", max_chars=4)
        'Hola...'
    """
    limpio = " ".join((texto or "").split())
    if len(limpio) <= max_chars:
        return limpio
    return f"{limpio[:max_chars]}..."


class GestorTraza:
    """Acumula pasos, herramientas, errores y tiempos durante una ejecución."""

    def __init__(self, texto_entrada: str, max_chars_log: int = 120) -> None:
        self.id_ejecucion: str = uuid.uuid4().hex[:12]
        self.marca_tiempo: str = datetime.now(timezone.utc).isoformat()
        self.entrada_resumida: str = resumir_entrada(texto_entrada, max_chars=max_chars_log)
        self.ruta_seleccionada: Optional[IntencionAgente] = None
        self.pasos: List[PasoTraza] = []
        self.herramientas_ejecutadas: List[str] = []
        self.errores: List[str] = []
        self.estado_final: EstadoFinalAgente = EstadoFinalAgente.ERROR_LLM
        self.pasos_usados: int = 0
        self.llamadas_llm: int = 0
        self._inicio_perf: float = time.perf_counter()

    def agregar_paso(
        self,
        tipo: TipoPasoTraza,
        motivo: Optional[str] = None,
        herramienta: Optional[str] = None,
        argumentos: Optional[Dict[str, Any]] = None,
        resultado: Optional[Any] = None,
        error: Optional[str] = None,
        duracion_ms: float = 0.0,
    ) -> None:
        """Agrega un paso numerado a la traza de ejecución."""
        numero = len(self.pasos) + 1
        self.pasos.append(
            PasoTraza(
                numero=numero,
                tipo=tipo,
                motivo=motivo,
                herramienta=herramienta,
                argumentos=argumentos,
                resultado=resultado,
                error=error,
                duracion_ms=round(duracion_ms, 2),
            )
        )
        if herramienta and error is None and herramienta not in self.herramientas_ejecutadas:
            self.herramientas_ejecutadas.append(herramienta)
        if error:
            self.errores.append(error)

    def registrar_error(self, mensaje_error: str) -> None:
        """Añade un error controlado a la lista de errores de la traza."""
        if mensaje_error:
            self.errores.append(mensaje_error)

    def construir_y_loguear(self, estado_final: Optional[EstadoFinalAgente] = None) -> TrazaEjecucion:
        """Construye la `TrazaEjecucion` final y la escribe en el log estructurado.

        Diseñado para invocarse siempre dentro de un bloque `finally`.
        """
        if estado_final is not None:
            self.estado_final = estado_final

        duracion_total = round((time.perf_counter() - self._inicio_perf) * 1000, 2)
        traza = TrazaEjecucion(
            id_ejecucion=self.id_ejecucion,
            marca_tiempo=self.marca_tiempo,
            entrada_resumida=self.entrada_resumida,
            ruta_seleccionada=self.ruta_seleccionada,
            pasos=self.pasos,
            herramientas_ejecutadas=self.herramientas_ejecutadas,
            errores=self.errores,
            estado_final=self.estado_final,
            pasos_usados=self.pasos_usados,
            llamadas_llm=self.llamadas_llm,
            duracion_ms=duracion_total,
        )

        payload_log = json.dumps(traza.model_dump(mode="json"), ensure_ascii=False)
        if self.errores or self.estado_final in {
            EstadoFinalAgente.ERROR_MODELO,
            EstadoFinalAgente.ERROR_CUOTA,
            EstadoFinalAgente.ERROR_LLM,
            EstadoFinalAgente.ERROR_CONFIGURACION,
        }:
            logger.error("traza_agente=%s", payload_log)
        elif self.estado_final == EstadoFinalAgente.LIMITE_PASOS:
            logger.warning("traza_agente=%s", payload_log)
        else:
            logger.info("traza_agente=%s", payload_log)

        return traza
