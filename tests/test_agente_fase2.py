"""Pruebas unitarias de Fase 2: herramientas sobre model_service y cliente LLM."""

from __future__ import annotations

import pytest

from api.agente.cliente_llm import (
    ClienteGemini,
    ClienteLLMFalso,
    LimitadorCuotaLocal,
)
from api.agente.configuracion import (
    ErrorConfiguracionLLM,
    ErrorCuotaLLM,
    ErrorModeloNoDisponible,
    ErrorSalidaLLM,
)
from api.agente.herramientas import RegistroHerramientas
from api.agente.schemas_agente import IntencionAgente, SalidaRouterLLM
from api.service import ModelService


def test_herramientas_bloquea_desconocida_y_valida_argumentos():
    """El registro cerrado rechaza herramientas inexistentes o fuera de permiso."""
    servicio = ModelService()
    registro = RegistroHerramientas(servicio)

    with pytest.raises(ValueError, match="no registrada"):
        registro.ejecutar("borrar_todo", {})

    with pytest.raises(ValueError, match="no está autorizada"):
        registro.ejecutar("get_metrics", {}, permitidas=["predict_single"])

    with pytest.raises(ValueError, match="Argumentos inválidos"):
        registro.ejecutar("predict_single", {"texto": "corto"})


def test_herramientas_traduce_runtime_error_a_modelo_no_disponible():
    """Si model_service no está cargado, lanza ErrorModeloNoDisponible."""
    servicio_no_cargado = ModelService()
    registro = RegistroHerramientas(servicio_no_cargado)

    with pytest.raises(ErrorModeloNoDisponible):
        registro.ejecutar(
            "predict_single",
            {"texto": "Se busca conductor de camión tráiler para ruta nacional."},
        )


def test_herramientas_ejecuta_predict_y_metrics_reales():
    """Verifica ejecución real de predict_single y get_metrics con model_service cargado."""
    servicio = ModelService()
    servicio.load()
    registro = RegistroHerramientas(servicio)

    res_pred = registro.ejecutar(
        "predict_single",
        {"texto": "Conductor repartidor de paquetería con furgoneta y carnet B."},
        permitidas=["predict_single"],
    )
    assert res_pred["sector_predicho"] == "transporte_logistica"

    res_met = registro.ejecutar("get_metrics", {}, permitidas=["get_metrics"])
    assert isinstance(res_met, dict) and len(res_met) > 0


def test_limitador_cuota_local_lanza_429_propio():
    """Al superar rpm_maximo en la ventana local, lanza ErrorCuotaLLM(limite_local)."""
    limitador = LimitadorCuotaLocal(rpm_maximo=2, ventana_segundos=60.0)
    limitador.verificar_y_registrar()
    limitador.verificar_y_registrar()

    with pytest.raises(ErrorCuotaLLM) as exc_info:
        limitador.verificar_y_registrar()

    assert exc_info.value.codigo_error == "limite_local"
    assert exc_info.value.espera_segundos >= 1


def test_cliente_gemini_sin_clave_lanza_error_configuracion():
    """Sin GEMINI_API_KEY, ClienteGemini falla limpiamente con ErrorConfiguracionLLM."""
    cliente = ClienteGemini(api_key=None)
    with pytest.raises(ErrorConfiguracionLLM):
        cliente.generar_estructurado("sistema", "usuario", SalidaRouterLLM)


def test_cliente_llm_falso_y_reparacion_gemini(monkeypatch):
    """ClienteLLMFalso valida esquemas y ClienteGemini reintenta una sola vez ante JSON roto."""
    falso = ClienteLLMFalso(
        respuestas=[{"intencion": "clasificar_oferta", "motivo": "Describe un empleo"}]
    )
    salida = falso.generar_estructurado("sys", "usr", SalidaRouterLLM)
    assert salida.intencion == IntencionAgente.CLASIFICAR_OFERTA

    cliente = ClienteGemini(api_key="clave-falsa-test")
    respuestas_sdk = iter(
        [
            "{json invalido",
            '{"intencion": "consultar_metricas", "motivo": "Pregunta por F1"}',
        ]
    )
    monkeypatch.setattr(cliente, "_llamar_sdk", lambda *_args, **_kwargs: next(respuestas_sdk))
    reparada = cliente.generar_estructurado("sys", "usr", SalidaRouterLLM)
    assert reparada.intencion == IntencionAgente.CONSULTAR_METRICAS

    # Si falla también en el único reintento, lanza ErrorSalidaLLM
    monkeypatch.setattr(cliente, "_llamar_sdk", lambda *_args, **_kwargs: "{sigue roto")
    with pytest.raises(ErrorSalidaLLM):
        cliente.generar_estructurado("sys", "usr", SalidaRouterLLM)
