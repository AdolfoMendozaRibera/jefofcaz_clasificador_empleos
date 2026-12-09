"""Verificador posterior anti-alucinaciones para respuestas del agente."""

from __future__ import annotations

import logging
import re
from typing import Iterable, Set

from api.agente.schemas_agente import ResultadoVerificable
from api.schemas import SECTORES_VALIDOS

logger = logging.getLogger("api.agente.verificador")

_PATRON_IDENTIFICADOR_SECTOR = re.compile(r"\b[a-z]+_[a-z_]+\b")


def _plantilla_segura(resultado: ResultadoVerificable) -> str:
    """Genera una explicación determinista cuando la explicación del LLM no supera verificación."""
    if resultado.sector_predicho and resultado.probabilidad is not None:
        porcentaje = round(resultado.probabilidad * 100, 2)
        if resultado.es_hibrido_o_baja_confianza and len(resultado.categorias_candidatas) >= 2:
            c1, c2 = resultado.categorias_candidatas[:2]
            p1 = round((resultado.probabilidades or {}).get(c1, 0.0) * 100, 2)
            p2 = round((resultado.probabilidades or {}).get(c2, 0.0) * 100, 2)
            return (
                f"La oferta presenta señales híbridas o de baja confianza entre '{c1}' ({p1}%) "
                f"y '{c2}' ({p2}%). Precisa las funciones principales del puesto para aclararla."
            )
        return (
            f"Clasificación verificada por el modelo: '{resultado.sector_predicho}' "
            f"con una confianza de {porcentaje}%."
        )

    if resultado.metricas is not None:
        return "Métricas oficiales del modelo obtenidas directamente desde el servicio."

    return "Resultado verificado sin clasificación de sector ejecutada."


def verificar_explicacion(
    explicacion: str,
    resultado: ResultadoVerificable,
    hubo_prediccion_real: bool,
    sectores_oficiales: Iterable[str] = SECTORES_VALIDOS,
) -> tuple[str, bool]:
    """Comprueba que `explicacion` no invente categorías ni contradiga a `resultado`.

    Retorna `(texto_final, fue_reemplazada)`.

    Ejemplo:
        >>> res = ResultadoVerificable(sector_predicho="transporte_logistica", probabilidad=0.91)
        >>> verificar_explicacion("Pertenece a transporte_logistica.", res, True)
        ('Pertenece a transporte_logistica.', False)
    """
    texto = (explicacion or "").strip()
    if not texto:
        return _plantilla_segura(resultado), True

    oficiales: Set[str] = set(sectores_oficiales)
    mencionados = set(_PATRON_IDENTIFICADOR_SECTOR.findall(texto.lower()))

    # Si no se ejecutó predict_single, no puede mencionar ningún sector como predicción
    if not hubo_prediccion_real:
        if any(tok in oficiales for tok in mencionados):
            logger.warning("Verificador descartó explicación por afirmar sector sin ejecutar predict_single.")
            return _plantilla_segura(resultado), True
        return texto, False

    permitidos: Set[str] = set()
    if resultado.sector_predicho:
        permitidos.add(resultado.sector_predicho)
    if resultado.es_hibrido_o_baja_confianza:
        permitidos.update(resultado.categorias_candidatas[:2])

    # Cualquier identificador con guion bajo que parezca categoría oficial o inventada fuera de permitidos
    for token in mencionados:
        if token in oficiales and token not in permitidos:
            logger.warning("Verificador descartó explicación: sector '%s' no coincide con '%s'.", token, permitidos)
            return _plantilla_segura(resultado), True
        if token not in oficiales and any(
            raiz in token for raiz in ("sector", "tecnolog", "informatic", "finanz", "educac", "ingenier", "marketing")
        ):
            logger.warning("Verificador descartó explicación por posible categoría inventada: '%s'.", token)
            return _plantilla_segura(resultado), True

    return texto, False
