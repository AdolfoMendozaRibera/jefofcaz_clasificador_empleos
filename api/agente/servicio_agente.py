"""Orquestador principal de la capa agéntica (`ServicioAgente`)."""

from __future__ import annotations

import logging
from typing import Optional

from api.agente.cliente_llm import ClienteGemini, ClienteLLMBase, LimitadorCuotaLocal
from api.agente.configuracion import (
    ConfiguracionAgente,
    ErrorConfiguracionLLM,
    ErrorCuotaLLM,
    ErrorModeloNoDisponible,
    ErrorSalidaLLM,
    ErrorTiempoLLM,
    cargar_configuracion_agente,
)
from api.agente.enrutador import enrutar_solicitud
from api.agente.especialistas import (
    ejecutar_especialista_clasificacion_react,
    ejecutar_especialista_fuera_de_alcance,
    ejecutar_especialista_metricas,
)
from api.agente.herramientas import RegistroHerramientas
from api.agente.schemas_agente import (
    EstadoFinalAgente,
    IntencionAgente,
    RespuestaAgente,
    SaludAgenteResponse,
    SolicitudAgente,
)
from api.agente.traza import GestorTraza

logger = logging.getLogger("api.agente.servicio")


class ServicioAgente:
    """Orquesta Router → Especialistas → ReAct → Herramientas → Verificador → Traza."""

    def __init__(
        self,
        servicio_modelo: object,
        cliente_llm: Optional[ClienteLLMBase] = None,
        configuracion: Optional[ConfiguracionAgente] = None,
    ) -> None:
        self._cfg = configuracion or cargar_configuracion_agente()
        self._servicio_modelo = servicio_modelo
        self._registro = RegistroHerramientas(servicio_modelo)
        self._limitador = LimitadorCuotaLocal(rpm_maximo=self._cfg.rpm_limite_local)
        self._cliente_llm = cliente_llm or ClienteGemini(
            api_key=self._cfg.gemini_api_key,
            modelo=self._cfg.modelo_llm,
            timeout_s=self._cfg.timeout_llm_s,
            limitador=self._limitador,
        )

    def salud(self) -> SaludAgenteResponse:
        """Reporta el estado operativo del agente sin tocar `/api/health`."""
        modelo_ml_cargado = bool(getattr(self._servicio_modelo, "loaded", False))
        llm_configurado = bool(self._cfg.gemini_api_key)
        estado = "ok" if (llm_configurado and modelo_ml_cargado) else "degradado"
        return SaludAgenteResponse(
            estado=estado,
            llm_configurado=llm_configurado,
            modelo_llm=self._cfg.modelo_llm,
            modelo_ml_cargado=modelo_ml_cargado,
            max_steps=self._cfg.max_steps,
        )

    def ejecutar(self, solicitud: SolicitudAgente) -> tuple[int, RespuestaAgente]:
        """Ejecuta una solicitud validada y retorna `(http_status, RespuestaAgente)`.

        Garantiza que toda ejecución (incluso las fallidas) genere y registre su traza
        en un bloque `try/finally`.

        Ejemplo:
            >>> # status_code, resp = servicio.ejecutar(SolicitudAgente(texto="..."))
        """
        texto_efectivo = solicitud.texto_efectivo
        traza = GestorTraza(texto_efectivo, max_chars_log=self._cfg.max_chars_log)
        respuesta: Optional[RespuestaAgente] = None
        http_status = 200

        try:
            intencion = enrutar_solicitud(texto_efectivo, self._cliente_llm, traza)

            if intencion == IntencionAgente.FUERA_DE_ALCANCE:
                respuesta = ejecutar_especialista_fuera_de_alcance(traza)
            elif intencion == IntencionAgente.CONSULTAR_METRICAS:
                respuesta = ejecutar_especialista_metricas(self._registro, self._cliente_llm, traza)
            else:
                respuesta = ejecutar_especialista_clasificacion_react(
                    texto_usuario=texto_efectivo,
                    registro=self._registro,
                    cliente_llm=self._cliente_llm,
                    cfg=self._cfg,
                    traza=traza,
                )
            return http_status, respuesta

        except ErrorConfiguracionLLM as exc:
            http_status = 503
            traza.registrar_error(exc.mensaje)
            traza_final = traza.construir_y_loguear(EstadoFinalAgente.ERROR_CONFIGURACION)
            respuesta = RespuestaAgente(
                estado_final=EstadoFinalAgente.ERROR_CONFIGURACION,
                mensaje="El agente no está configurado.",
                codigo_error="error_configuracion",
                traza=traza_final,
            )
            return http_status, respuesta

        except ErrorCuotaLLM as exc:
            http_status = 429
            traza.registrar_error(exc.mensaje)
            traza_final = traza.construir_y_loguear(EstadoFinalAgente.ERROR_CUOTA)
            respuesta = RespuestaAgente(
                estado_final=EstadoFinalAgente.ERROR_CUOTA,
                mensaje=exc.mensaje,
                codigo_error=exc.codigo_error or "cuota_proveedor",
                espera_sugerida_s=exc.espera_segundos,
                traza=traza_final,
            )
            return http_status, respuesta

        except ErrorModeloNoDisponible as exc:
            http_status = 503
            traza.registrar_error(exc.mensaje)
            traza_final = traza.construir_y_loguear(EstadoFinalAgente.ERROR_MODELO)
            respuesta = RespuestaAgente(
                estado_final=EstadoFinalAgente.ERROR_MODELO,
                mensaje=exc.mensaje,
                codigo_error="error_modelo",
                traza=traza_final,
            )
            return http_status, respuesta

        except ErrorTiempoLLM as exc:
            http_status = 504
            traza.registrar_error(exc.mensaje)
            traza_final = traza.construir_y_loguear(EstadoFinalAgente.ERROR_LLM)
            respuesta = RespuestaAgente(
                estado_final=EstadoFinalAgente.ERROR_LLM,
                mensaje=exc.mensaje,
                codigo_error="timeout_llm",
                traza=traza_final,
            )
            return http_status, respuesta

        except ErrorSalidaLLM as exc:
            http_status = 502
            traza.registrar_error(exc.mensaje)
            traza_final = traza.construir_y_loguear(EstadoFinalAgente.ERROR_LLM)
            respuesta = RespuestaAgente(
                estado_final=EstadoFinalAgente.ERROR_LLM,
                mensaje=exc.mensaje,
                codigo_error="salida_invalida_llm",
                traza=traza_final,
            )
            return http_status, respuesta

        except Exception as exc:
            logger.error("Error inesperado en ServicioAgente: %s", exc.__class__.__name__, exc_info=True)
            http_status = 502
            traza.registrar_error("Error interno inesperado en la capa agéntica.")
            traza_final = traza.construir_y_loguear(EstadoFinalAgente.ERROR_LLM)
            respuesta = RespuestaAgente(
                estado_final=EstadoFinalAgente.ERROR_LLM,
                mensaje="Ocurrió un error al procesar la solicitud con el asistente.",
                codigo_error="error_llm",
                traza=traza_final,
            )
            return http_status, respuesta

        finally:
            if respuesta is None:
                traza.construir_y_loguear(EstadoFinalAgente.ERROR_LLM)
