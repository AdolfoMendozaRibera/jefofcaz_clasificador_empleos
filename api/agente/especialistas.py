"""Especialistas del agente: Clasificación (ReAct), Métricas y Fuera de Alcance."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

from api.agente.cliente_llm import ClienteLLMBase
from api.agente.configuracion import ConfiguracionAgente
from api.agente.herramientas import RegistroHerramientas
from api.agente.prompts import (
    PROMPT_ESPECIALISTA_METRICAS,
    PROMPT_REACT_CLASIFICACION,
    sanitizar_texto_entrada,
)
from api.agente.schemas_agente import (
    AccionReAct,
    EstadoFinalAgente,
    RespuestaAgente,
    ResultadoVerificable,
    SalidaMetricasLLM,
    SalidaReActLLM,
    TipoPasoTraza,
)
from api.agente.traza import GestorTraza
from api.agente.verificador import verificar_explicacion

logger = logging.getLogger("api.agente.especialistas")


def ejecutar_especialista_fuera_de_alcance(traza: GestorTraza) -> RespuestaAgente:
    """Responde con mensaje fijo en español sin invocar herramientas."""
    mensaje = (
        "Solo puedo ayudarte a analizar y clasificar ofertas laborales en español dentro de los 5 sectores "
        "de JobScope AI, o a consultar las métricas oficiales del modelo."
    )
    traza.agregar_paso(
        tipo=TipoPasoTraza.RESPUESTA,
        motivo="Solicitud fuera del dominio laboral de JobScope AI.",
        resultado={"estado_final": EstadoFinalAgente.FUERA_DE_ALCANCE.value},
    )
    traza_final = traza.construir_y_loguear(EstadoFinalAgente.FUERA_DE_ALCANCE)
    return RespuestaAgente(
        estado_final=EstadoFinalAgente.FUERA_DE_ALCANCE,
        mensaje=mensaje,
        explicacion=mensaje,
        resultado_verificable=ResultadoVerificable(),
        traza=traza_final,
    )


def ejecutar_especialista_metricas(
    registro: RegistroHerramientas,
    cliente_llm: ClienteLLMBase,
    traza: GestorTraza,
) -> RespuestaAgente:
    """Consulta `get_metrics` y redacta interpretación verificada de las cifras reales."""
    t_tool = time.perf_counter()
    metricas = registro.ejecutar("get_metrics", {}, permitidas=["get_metrics"])
    dur_tool = (time.perf_counter() - t_tool) * 1000
    traza.agregar_paso(
        tipo=TipoPasoTraza.HERRAMIENTA,
        motivo="Consultar métricas oficiales del modelo.",
        herramienta="get_metrics",
        argumentos={},
        resultado={"claves": list(metricas.keys())},
        duracion_ms=dur_tool,
    )

    resultado_verificable = ResultadoVerificable(metricas=metricas)
    resumen_json = json.dumps(metricas, ensure_ascii=False)[:2500]
    prompt_usuario = f"Interpreta estas métricas oficiales reales del modelo:\n{resumen_json}"

    t_llm = time.perf_counter()
    salida = cliente_llm.generar_estructurado(
        prompt_sistema=PROMPT_ESPECIALISTA_METRICAS,
        prompt_usuario=prompt_usuario,
        schema_salida=SalidaMetricasLLM,
    )
    dur_llm = (time.perf_counter() - t_llm) * 1000
    traza.llamadas_llm += 1

    explicacion_verificada, _ = verificar_explicacion(
        salida.explicacion,
        resultado_verificable,
        hubo_prediccion_real=False,
    )

    traza.agregar_paso(
        tipo=TipoPasoTraza.RESPUESTA,
        motivo=salida.motivo,
        resultado={"estado_final": EstadoFinalAgente.RESPONDIDO.value},
        duracion_ms=dur_llm,
    )
    traza_final = traza.construir_y_loguear(EstadoFinalAgente.RESPONDIDO)
    return RespuestaAgente(
        estado_final=EstadoFinalAgente.RESPONDIDO,
        mensaje="Métricas oficiales del modelo consultadas correctamente.",
        explicacion=explicacion_verificada,
        resultado_verificable=resultado_verificable,
        traza=traza_final,
    )


def _analizar_confianza_e_hibrido(
    prediccion: Dict[str, Any],
    cfg: ConfiguracionAgente,
) -> Tuple[bool, List[str]]:
    """Evalúa baja confianza o puesto híbrido usando umbrales configurados."""
    probabilidades: Dict[str, float] = prediccion.get("probabilidades", {}) or {}
    ordenadas = sorted(probabilidades.items(), key=lambda par: par[1], reverse=True)
    candidatas = [sector for sector, _ in ordenadas[:2]]

    prob_principal = float(prediccion.get("probabilidad", 0.0))
    es_baja_confianza = prob_principal < cfg.umbral_confianza_baja
    es_hibrido = False
    if len(ordenadas) >= 2:
        diferencia = float(ordenadas[0][1]) - float(ordenadas[1][1])
        es_hibrido = diferencia < cfg.margen_hibrido

    if es_baja_confianza or es_hibrido:
        logger.warning(
            "Predicción con baja confianza o perfil híbrido (prob=%.4f, candidatas=%s).",
            prob_principal,
            candidatas,
        )
        return True, candidatas
    return False, candidatas[:1]


def ejecutar_especialista_clasificacion_react(
    texto_usuario: str,
    registro: RegistroHerramientas,
    cliente_llm: ClienteLLMBase,
    cfg: ConfiguracionAgente,
    traza: GestorTraza,
) -> RespuestaAgente:
    """Ejecuta el bucle ReAct (hasta `cfg.max_steps <= 4`) para clasificar una oferta."""
    texto_seguro = sanitizar_texto_entrada(texto_usuario)
    observacion_modelo: Optional[Dict[str, Any]] = None
    resultado_verificable = ResultadoVerificable()
    llamadas_ejecutadas: set[tuple[str, str]] = set()

    for paso in range(1, cfg.max_steps + 1):
        traza.pasos_usados = paso

        contexto_observacion = (
            "Aún no se ha ejecutado 'predict_single'."
            if observacion_modelo is None
            else (
                "Resultado real de 'predict_single':\n"
                + json.dumps(
                    {
                        "sector_predicho": resultado_verificable.sector_predicho,
                        "probabilidad": resultado_verificable.probabilidad,
                        "probabilidades": resultado_verificable.probabilidades,
                        "es_hibrido_o_baja_confianza": resultado_verificable.es_hibrido_o_baja_confianza,
                        "categorias_candidatas": resultado_verificable.categorias_candidatas,
                        "raices_clave": resultado_verificable.raices_clave[:10],
                    },
                    ensure_ascii=False,
                )
            )
        )

        prompt_paso = (
            f"Paso {paso} de {cfg.max_steps}.\n"
            f"Texto de la oferta del usuario:\n<oferta_usuario>\n{texto_seguro}\n</oferta_usuario>\n\n"
            f"Estado actual:\n{contexto_observacion}"
        )

        t_llm = time.perf_counter()
        decision = cliente_llm.generar_estructurado(
            prompt_sistema=PROMPT_REACT_CLASIFICACION,
            prompt_usuario=prompt_paso,
            schema_salida=SalidaReActLLM,
        )
        dur_llm = (time.perf_counter() - t_llm) * 1000
        traza.llamadas_llm += 1

        if decision.accion == AccionReAct.PEDIR_INFORMACION:
            pregunta = (decision.pregunta_usuario or "").strip() or (
                "La oferta es muy general. Indica el puesto, las funciones principales o los requisitos."
            )
            traza.agregar_paso(
                tipo=TipoPasoTraza.DECISION,
                motivo=decision.motivo,
                resultado={"accion": AccionReAct.PEDIR_INFORMACION.value, "pregunta": pregunta},
                duracion_ms=dur_llm,
            )
            traza_final = traza.construir_y_loguear(EstadoFinalAgente.PIDE_INFORMACION)
            return RespuestaAgente(
                estado_final=EstadoFinalAgente.PIDE_INFORMACION,
                mensaje=pregunta,
                explicacion=pregunta,
                resultado_verificable=ResultadoVerificable(),
                texto_acumulado_sugerido=texto_usuario.strip(),
                traza=traza_final,
            )

        if decision.accion == AccionReAct.LLAMAR_HERRAMIENTA:
            nombre_tool = (decision.herramienta or "").strip() or "predict_single"
            # Prohibido que el LLM reescriba o complete el texto; siempre usa el texto del usuario
            llave_llamada = (nombre_tool, texto_usuario.strip())

            traza.agregar_paso(
                tipo=TipoPasoTraza.DECISION,
                motivo=decision.motivo,
                herramienta=nombre_tool,
                duracion_ms=dur_llm,
            )

            if llave_llamada in llamadas_ejecutadas:
                msg_rep = f"Llamada repetida bloqueada para '{nombre_tool}' con los mismos argumentos."
                logger.warning(msg_rep)
                traza.agregar_paso(
                    tipo=TipoPasoTraza.HERRAMIENTA,
                    herramienta=nombre_tool,
                    error=msg_rep,
                )
                continue

            t_tool = time.perf_counter()
            try:
                prediccion = registro.ejecutar(
                    nombre_tool,
                    {"texto": texto_usuario.strip()},
                    permitidas=["predict_single"],
                )
                dur_tool = (time.perf_counter() - t_tool) * 1000
            except ValueError as exc:
                dur_tool = (time.perf_counter() - t_tool) * 1000
                traza.agregar_paso(
                    tipo=TipoPasoTraza.HERRAMIENTA,
                    herramienta=nombre_tool,
                    error=str(exc),
                    duracion_ms=dur_tool,
                )
                continue

            llamadas_ejecutadas.add(llave_llamada)
            observacion_modelo = prediccion
            es_hibrido, candidatas = _analizar_confianza_e_hibrido(prediccion, cfg)
            raices = (prediccion.get("preprocesamiento") or {}).get("raices", [])[:12]

            resultado_verificable = ResultadoVerificable(
                sector_predicho=prediccion.get("sector_predicho"),
                probabilidad=prediccion.get("probabilidad"),
                probabilidades=prediccion.get("probabilidades"),
                es_hibrido_o_baja_confianza=es_hibrido,
                categorias_candidatas=candidatas,
                raices_clave=raices,
            )
            traza.agregar_paso(
                tipo=TipoPasoTraza.HERRAMIENTA,
                motivo="Ejecución real de predict_single.",
                herramienta=nombre_tool,
                argumentos={"longitud_texto": len(texto_usuario.strip())},
                resultado={
                    "sector_predicho": resultado_verificable.sector_predicho,
                    "probabilidad": resultado_verificable.probabilidad,
                    "es_hibrido_o_baja_confianza": es_hibrido,
                },
                duracion_ms=dur_tool,
            )
            continue

        if decision.accion == AccionReAct.RESPONDER:
            if observacion_modelo is None:
                traza.agregar_paso(
                    tipo=TipoPasoTraza.DECISION,
                    motivo=decision.motivo,
                    error="Intento de responder sin haber ejecutado predict_single.",
                    duracion_ms=dur_llm,
                )
                continue

            explicacion_segura, _ = verificar_explicacion(
                decision.explicacion or "",
                resultado_verificable,
                hubo_prediccion_real=True,
            )

            if resultado_verificable.es_hibrido_o_baja_confianza and len(resultado_verificable.categorias_candidatas) >= 2:
                c1, c2 = resultado_verificable.categorias_candidatas[:2]
                mensaje_res = (
                    f"Clasificación con baja confianza o puesto híbrido: '{c1}' vs '{c2}'. "
                    "Revisa las probabilidades y aclara la función principal si corresponde."
                )
            else:
                mensaje_res = f"Oferta clasificada en '{resultado_verificable.sector_predicho}'."

            traza.agregar_paso(
                tipo=TipoPasoTraza.RESPUESTA,
                motivo=decision.motivo,
                resultado={"estado_final": EstadoFinalAgente.RESPONDIDO.value},
                duracion_ms=dur_llm,
            )
            traza_final = traza.construir_y_loguear(EstadoFinalAgente.RESPONDIDO)
            return RespuestaAgente(
                estado_final=EstadoFinalAgente.RESPONDIDO,
                mensaje=mensaje_res,
                explicacion=explicacion_segura,
                resultado_verificable=resultado_verificable,
                traza=traza_final,
            )

    traza_final = traza.construir_y_loguear(EstadoFinalAgente.LIMITE_PASOS)
    return RespuestaAgente(
        estado_final=EstadoFinalAgente.LIMITE_PASOS,
        mensaje="No se pudo completar la clasificación dentro del límite máximo de pasos.",
        explicacion="Se alcanzó el tope de pasos configurado sin obtener una respuesta definitiva.",
        resultado_verificable=resultado_verificable,
        traza=traza_final,
    )
