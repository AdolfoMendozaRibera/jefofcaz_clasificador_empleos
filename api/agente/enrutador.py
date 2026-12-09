"""Enrutador de intenciones del agente (Patrón Router y especialistas)."""

from __future__ import annotations

import time

from api.agente.cliente_llm import ClienteLLMBase
from api.agente.prompts import PROMPT_ROUTER, sanitizar_texto_entrada
from api.agente.schemas_agente import IntencionAgente, SalidaRouterLLM, TipoPasoTraza
from api.agente.traza import GestorTraza


def enrutar_solicitud(
    texto_usuario: str,
    cliente_llm: ClienteLLMBase,
    traza: GestorTraza,
) -> IntencionAgente:
    """Clasifica la intención del usuario sin ejecutar herramientas.

    Ejemplo:
        >>> # intencion = enrutar_solicitud("Se busca chofer...", cliente_falso, gestor_traza)
        >>> # IntencionAgente.CLASIFICAR_OFERTA
    """
    texto_seguro = sanitizar_texto_entrada(texto_usuario)
    prompt_usuario = (
        "Analiza la intención del siguiente texto de entrada:\n"
        f"<oferta_usuario>\n{texto_seguro}\n</oferta_usuario>"
    )

    t0 = time.perf_counter()
    salida = cliente_llm.generar_estructurado(
        prompt_sistema=PROMPT_ROUTER,
        prompt_usuario=prompt_usuario,
        schema_salida=SalidaRouterLLM,
    )
    duracion_ms = (time.perf_counter() - t0) * 1000
    traza.llamadas_llm += 1

    try:
        intencion = IntencionAgente(salida.intencion)
    except ValueError:
        intencion = IntencionAgente.FUERA_DE_ALCANCE

    traza.ruta_seleccionada = intencion
    traza.agregar_paso(
        tipo=TipoPasoTraza.ROUTER,
        motivo=salida.motivo,
        resultado={"intencion": intencion.value},
        duracion_ms=duracion_ms,
    )
    return intencion
