"""Contratos Pydantic v2 y enums cerrados para la capa de agente de IA."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

from api.schemas import MAX_CHARS, SECTORES_VALIDOS, validar_texto_oferta


class IntencionAgente(str, Enum):
    """Intenciones cerradas soportadas por el enrutador del agente."""

    CLASIFICAR_OFERTA = "clasificar_oferta"
    CONSULTAR_METRICAS = "consultar_metricas"
    FUERA_DE_ALCANCE = "fuera_de_alcance"


class AccionReAct(str, Enum):
    """Acciones cerradas permitidas dentro del bucle ReAct de clasificación."""

    LLAMAR_HERRAMIENTA = "llamar_herramienta"
    PEDIR_INFORMACION = "pedir_informacion"
    RESPONDER = "responder"


class EstadoFinalAgente(str, Enum):
    """Estados finales cerrados de toda ejecución del agente."""

    RESPONDIDO = "respondido"
    PIDE_INFORMACION = "pide_informacion"
    FUERA_DE_ALCANCE = "fuera_de_alcance"
    ENTRADA_INVALIDA = "entrada_invalida"
    ERROR_MODELO = "error_modelo"
    ERROR_CUOTA = "error_cuota"
    ERROR_LLM = "error_llm"
    ERROR_CONFIGURACION = "error_configuracion"
    LIMITE_PASOS = "limite_pasos"


class TipoPasoTraza(str, Enum):
    """Tipos cerrados de pasos dentro de la traza estructurada."""

    ROUTER = "router"
    DECISION = "decision"
    HERRAMIENTA = "herramienta"
    RESPUESTA = "respuesta"


class SolicitudAgente(BaseModel):
    """Entrada del usuario al agente (stateless).

    Ejemplo:
        >>> req = SolicitudAgente(texto="Conductor de camión con carnet C+E para ruta nacional.")
        >>> req.texto_efectivo
        'Conductor de camión con carnet C+E para ruta nacional.'
    """

    model_config = ConfigDict(extra="forbid")

    texto: str = Field(..., description="Mensaje actual o descripción de la oferta laboral.")
    texto_acumulado: Optional[str] = Field(
        default=None,
        description="Texto previo acumulado cuando el usuario complementa una vacante incompleta.",
    )

    @model_validator(mode="after")
    def validar_entrada_acumulada(self) -> "SolicitudAgente":
        """Valida la entrada con `validar_texto_oferta` (15..5000 caracteres) incluyendo acumulado."""
        combinado = (
            f"{self.texto_acumulado.strip()} {self.texto.strip()}".strip()
            if self.texto_acumulado and self.texto_acumulado.strip()
            else self.texto
        )
        validar_texto_oferta(combinado)
        return self

    @property
    def texto_efectivo(self) -> str:
        """Retorna el texto limpio combinado (acumulado + actual) para procesar."""
        if self.texto_acumulado and self.texto_acumulado.strip():
            return f"{self.texto_acumulado.strip()} {self.texto.strip()}".strip()
        return self.texto.strip()


class PasoTraza(BaseModel):
    """Registro estructurado de un paso individual de ejecución."""

    numero: int = Field(..., ge=1)
    tipo: TipoPasoTraza
    motivo: Optional[str] = None
    herramienta: Optional[str] = None
    argumentos: Optional[Dict[str, Any]] = None
    resultado: Optional[Any] = None
    error: Optional[str] = None
    duracion_ms: float = Field(default=0.0, ge=0.0)


class TrazaEjecucion(BaseModel):
    """Traza completa y reproducible de una ejecución del agente."""

    id_ejecucion: str
    marca_tiempo: str
    entrada_resumida: str
    ruta_seleccionada: Optional[IntencionAgente] = None
    pasos: List[PasoTraza] = Field(default_factory=list)
    herramientas_ejecutadas: List[str] = Field(default_factory=list)
    errores: List[str] = Field(default_factory=list)
    estado_final: EstadoFinalAgente
    pasos_usados: int = Field(default=0, ge=0)
    llamadas_llm: int = Field(default=0, ge=0)
    duracion_ms: float = Field(default=0.0, ge=0.0)


class ResultadoVerificable(BaseModel):
    """Datos reales copiados por el código desde las herramientas (cero invención del LLM)."""

    sector_predicho: Optional[str] = None
    probabilidad: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    probabilidades: Optional[Dict[str, float]] = None
    es_hibrido_o_baja_confianza: bool = False
    categorias_candidatas: List[str] = Field(default_factory=list)
    raices_clave: List[str] = Field(default_factory=list)
    metricas: Optional[Dict[str, Any]] = None
    sectores_oficiales: List[str] = Field(default_factory=lambda: list(SECTORES_VALIDOS))


class RespuestaAgente(BaseModel):
    """Contrato de respuesta HTTP de `POST /api/agent/run`."""

    estado_final: EstadoFinalAgente
    mensaje: str
    explicacion: Optional[str] = None
    resultado_verificable: Optional[ResultadoVerificable] = None
    codigo_error: Optional[str] = None
    espera_sugerida_s: Optional[int] = None
    texto_acumulado_sugerido: Optional[str] = None
    traza: TrazaEjecucion


class SaludAgenteResponse(BaseModel):
    """Estado de salud propio del agente (`GET /api/agent/health`)."""

    estado: str
    llm_configurado: bool
    modelo_llm: str
    modelo_ml_cargado: bool
    max_steps: int
    limite_texto_maximo: int = MAX_CHARS


# Esquemas de salida estructurada esperada del LLM
class SalidaRouterLLM(BaseModel):
    """Salida estructurada del enrutador de intenciones."""

    intencion: IntencionAgente
    motivo: str = Field(..., min_length=1, max_length=240)


class SalidaReActLLM(BaseModel):
    """Salida estructurada de cada paso en el bucle ReAct de clasificación."""

    accion: AccionReAct
    motivo: str = Field(..., min_length=1, max_length=240)
    herramienta: Optional[str] = None
    texto_oferta: Optional[str] = None
    pregunta_usuario: Optional[str] = None
    explicacion: Optional[str] = None


class SalidaMetricasLLM(BaseModel):
    """Salida estructurada del especialista de métricas."""

    motivo: str = Field(..., min_length=1, max_length=240)
    explicacion: str = Field(..., min_length=1)
