"""Pruebas de regresión del proyecto base (contratos congelados del primer parcial).

Garantiza que los endpoints existentes (/api/health, /api/predict, /api/predict/batch,
/api/metrics) conserven ruta, método y estructura de salida intactos al añadir el agente.
"""

from __future__ import annotations

import io
from fastapi.testclient import TestClient

from api.main import app


def test_regresion_contrato_health():
    """GET /api/health mantiene ruta, HTTP 200 y llaves obligatorias."""
    with TestClient(app) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert {"estado", "modelo_cargado", "modelo_nombre", "sectores_soportados", "version"}.issubset(
            data.keys()
        )
        assert data["modelo_cargado"] is True
        assert len(data["sectores_soportados"]) == 5


def test_regresion_contrato_predict():
    """POST /api/predict mantiene contrato de entrada/salida y validación 422."""
    with TestClient(app) as client:
        resp_ok = client.post(
            "/api/predict",
            json={"texto": "Conductor repartidor de paquetería con furgoneta y carnet B."},
        )
        assert resp_ok.status_code == 200
        data = resp_ok.json()
        assert {"sector_predicho", "probabilidad", "probabilidades", "preprocesamiento", "tiempo_ms"}.issubset(
            data.keys()
        )
        assert set(data["probabilidades"].keys()) == {
            "transporte_logistica",
            "hosteleria_gastronomia",
            "ventas_comercial",
            "salud_servicios_sociales",
            "construccion_mantenimiento",
        }
        assert {
            "texto_original",
            "texto_normalizado",
            "tokens",
            "sin_stopwords",
            "raices",
            "texto_procesado",
        }.issubset(data["preprocesamiento"].keys())

        resp_422 = client.post("/api/predict", json={"texto": "corto"})
        assert resp_422.status_code == 422
        assert resp_422.json()["status"] == "error"


def test_regresion_contrato_predict_batch():
    """POST /api/predict/batch mantiene contrato de carga CSV."""
    csv_contenido = (
        "descripcion\n"
        "Se necesita camarero para restaurante con experiencia en sala y barra.\n"
        "Comercial de ventas para atención al cliente y gestión de cartera.\n"
    ).encode("utf-8")

    with TestClient(app) as client:
        resp = client.post(
            "/api/predict/batch",
            files={"archivo": ("ofertas.csv", io.BytesIO(csv_contenido), "text/csv")},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert {"total_procesados", "distribucion_sectores", "resultados", "tiempo_total_ms"}.issubset(
            data.keys()
        )
        assert data["total_procesados"] == 2
        assert len(data["resultados"]) == 2
        assert {"id", "texto_resumen", "sector_predicho", "probabilidad"}.issubset(
            data["resultados"][0].keys()
        )


def test_regresion_contrato_metrics():
    """GET /api/metrics mantiene contrato de métricas oficiales."""
    with TestClient(app) as client:
        resp = client.get("/api/metrics")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, dict)
        assert len(data) > 0
