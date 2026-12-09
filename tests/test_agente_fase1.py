"""Pruebas unitarias para la Fase 1 del agente (configuración, esquemas y traza)."""

from __future__ import annotations

from pathlib import Path
import pytest
from pydantic import ValidationError

from api.agente.configuracion import TOPE_DURO_MAX_STEPS, cargar_configuracion_agente
from api.agente.schemas_agente import (
    EstadoFinalAgente,
    IntencionAgente,
    SolicitudAgente,
    TipoPasoTraza,
)
from api.agente.traza import GestorTraza, resumir_entrada


def test_configuracion_recorta_max_steps_sobre_tope(tmp_path: Path, caplog):
    """Si params.yaml configura max_steps > 4, se recorta al tope duro 4 con warning."""
    params_file = tmp_path / "params.yaml"
    params_file.write_text("agent:\n  max_steps: 10\n", encoding="utf-8")

    cfg = cargar_configuracion_agente(ruta_params=params_file)
    assert cfg.max_steps == TOPE_DURO_MAX_STEPS
    assert "supera el tope duro" in caplog.text


def test_solicitud_agente_valida_texto_y_acumulado():
    """Valida rango 15..5000 aplicando validar_texto_oferta al texto acumulado."""
    with pytest.raises(ValidationError):
        SolicitudAgente(texto="muy corto")

    with pytest.raises(ValidationError):
        SolicitudAgente(texto="a" * 3000, texto_acumulado="b" * 2005)

    req = SolicitudAgente(
        texto="para ruta nacional con carnet C+E",
        texto_acumulado="Se busca conductor",
    )
    assert req.texto_efectivo == "Se busca conductor para ruta nacional con carnet C+E"


def test_gestor_traza_completa_y_resumen():
    """La traza trunca entrada y construye estructura completa."""
    assert resumir_entrada("x" * 200, max_chars=10) == "xxxxxxxxxx..."

    gestor = GestorTraza("Oferta de prueba muy larga " * 10, max_chars_log=30)
    gestor.ruta_seleccionada = IntencionAgente.CLASIFICAR_OFERTA
    gestor.agregar_paso(tipo=TipoPasoTraza.ROUTER, motivo="Oferta laboral detectada", duracion_ms=12.5)
    traza = gestor.construir_y_loguear(EstadoFinalAgente.RESPONDIDO)

    assert len(traza.entrada_resumida) <= 33
    assert traza.ruta_seleccionada == IntencionAgente.CLASIFICAR_OFERTA
    assert traza.estado_final == EstadoFinalAgente.RESPONDIDO
    assert len(traza.pasos) == 1
    assert traza.duracion_ms >= 0.0
