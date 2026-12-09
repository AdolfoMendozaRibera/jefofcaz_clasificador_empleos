"""Interfaz abstracta del LLM, limitador local, wrapper de Gemini y cliente falso."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
import logging
import re
from threading import Lock
import time
from typing import Any, Deque, Iterable, List, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

from api.agente.configuracion import (
    ErrorConfiguracionLLM,
    ErrorCuotaLLM,
    ErrorSalidaLLM,
    ErrorTiempoLLM,
)

logger = logging.getLogger("api.agente.cliente_llm")

T = TypeVar("T", bound=BaseModel)


class LimitadorCuotaLocal:
    """Limitador en memoria (ventana móvil de 60 s) para proteger la cuota del Free Tier."""

    def __init__(self, rpm_maximo: int = 10, ventana_segundos: float = 60.0) -> None:
        self._rpm_maximo = max(1, rpm_maximo)
        self._ventana_segundos = ventana_segundos
        self._marcas: Deque[float] = deque()
        self._lock = Lock()

    def verificar_y_registrar(self) -> None:
        """Verifica si hay cupo disponible; si se excede, lanza `ErrorCuotaLLM`.

        Ejemplo:
            >>> limitador = LimitadorCuotaLocal(rpm_maximo=2)
            >>> limitador.verificar_y_registrar()
        """
        ahora = time.monotonic()
        with self._lock:
            while self._marcas and (ahora - self._marcas[0]) >= self._ventana_segundos:
                self._marcas.popleft()

            if len(self._marcas) >= self._rpm_maximo:
                espera = max(1, int(self._ventana_segundos - (ahora - self._marcas[0])) + 1)
                raise ErrorCuotaLLM(
                    "Demasiadas solicitudes locales en poco tiempo; espera unos segundos.",
                    codigo_error="limite_local",
                    espera_segundos=espera,
                )

            self._marcas.append(ahora)


class ClienteLLMBase(ABC):
    """Interfaz desacoplada para cualquier proveedor de LLM estructurado."""

    @abstractmethod
    def generar_estructurado(
        self,
        prompt_sistema: str,
        prompt_usuario: str,
        schema_salida: Type[T],
    ) -> T:
        """Genera una salida JSON validada contra `schema_salida`."""


class ClienteLLMFalso(ClienteLLMBase):
    """Cliente determinista para pruebas automáticas sin consumo de cuota real."""

    def __init__(self, respuestas: Optional[Iterable[Any]] = None) -> None:
        self._cola: Deque[Any] = deque(respuestas or [])
        self.llamadas: List[dict] = []

    def generar_estructurado(
        self,
        prompt_sistema: str,
        prompt_usuario: str,
        schema_salida: Type[T],
    ) -> T:
        """Devuelve la siguiente respuesta programada validada contra `schema_salida`."""
        self.llamadas.append(
            {
                "prompt_sistema": prompt_sistema,
                "prompt_usuario": prompt_usuario,
                "schema": schema_salida.__name__,
            }
        )
        if not self._cola:
            raise ErrorSalidaLLM("ClienteLLMFalso no tiene más respuestas programadas.")

        item = self._cola.popleft()
        if isinstance(item, Exception):
            raise item
        if isinstance(item, schema_salida):
            return item
        if isinstance(item, BaseModel):
            return schema_salida.model_validate(item.model_dump())
        if isinstance(item, dict):
            return schema_salida.model_validate(item)
        if isinstance(item, str):
            try:
                return schema_salida.model_validate_json(item)
            except ValidationError as exc:
                raise ErrorSalidaLLM(f"Salida de prueba mal formada: {exc}") from exc

        raise ErrorSalidaLLM("Tipo de respuesta no soportado en ClienteLLMFalso.")


class ClienteGemini(ClienteLLMBase):
    """Wrapper único que interactúa con el SDK `google-genai`."""

    def __init__(
        self,
        api_key: Optional[str],
        modelo: str = "gemini-2.5-flash",
        timeout_s: int = 20,
        limitador: Optional[LimitadorCuotaLocal] = None,
    ) -> None:
        self._api_key = api_key
        self._modelo = modelo
        self._timeout_s = timeout_s
        self._limitador = limitador or LimitadorCuotaLocal()
        self._client: Any = None

    def _asegurar_cliente(self) -> Any:
        """Inicializa el cliente de Gemini solo si la clave está configurada."""
        if not self._api_key:
            raise ErrorConfiguracionLLM("El agente no está configurado.")
        if self._client is None:
            from google import genai
            from google.genai import types

            self._client = genai.Client(
                api_key=self._api_key,
                http_options=types.HttpOptions(timeout=self._timeout_s * 1000),
            )
        return self._client

    def _llamar_sdk(
        self,
        prompt_sistema: str,
        prompt_usuario: str,
        schema_salida: Type[T],
    ) -> str:
        """Ejecuta una llamada síncrona al SDK traduciendo errores de cuota y timeout."""
        from google.genai import types

        cliente = self._asegurar_cliente()
        self._limitador.verificar_y_registrar()

        try:
            respuesta = cliente.models.generate_content(
                model=self._modelo,
                contents=prompt_usuario,
                config=types.GenerateContentConfig(
                    system_instruction=prompt_sistema,
                    response_mime_type="application/json",
                    response_schema=schema_salida,
                    temperature=0.1,
                ),
            )
            return (respuesta.text or "").strip()
        except ErrorCuotaLLM:
            raise
        except Exception as exc:
            texto_err = str(exc)
            lower_err = texto_err.lower()

            if "429" in texto_err or "resource_exhausted" in lower_err or "quota" in lower_err:
                match = re.search(r"(\d+)\s*s", lower_err)
                espera = int(match.group(1)) if match else None
                logger.warning("Cuota del proveedor Gemini excedida (429).")
                raise ErrorCuotaLLM(
                    "Se alcanzó el límite del proveedor; espera e inténtalo de nuevo.",
                    codigo_error="cuota_proveedor",
                    espera_segundos=espera,
                ) from exc

            if isinstance(exc, TimeoutError) or "timeout" in lower_err or "timed out" in lower_err:
                logger.warning("Timeout al consultar Gemini tras %s s.", self._timeout_s)
                raise ErrorTiempoLLM("El asistente no respondió a tiempo.") from exc

            logger.error("Error inesperado al invocar Gemini: %s", exc.__class__.__name__)
            raise ErrorTiempoLLM("No fue posible obtener respuesta del asistente en este momento.") from exc

    def generar_estructurado(
        self,
        prompt_sistema: str,
        prompt_usuario: str,
        schema_salida: Type[T],
    ) -> T:
        """Invoca Gemini con salida JSON estructurada y un único reintento de reparación."""
        texto_crudo = self._llamar_sdk(prompt_sistema, prompt_usuario, schema_salida)
        try:
            return schema_salida.model_validate_json(texto_crudo)
        except ValidationError:
            logger.warning(
                "Salida mal formada para %s; ejecutando único reintento de reparación.",
                schema_salida.__name__,
            )
            prompt_reparacion = (
                f"{prompt_usuario}\n\n"
                f"La respuesta anterior no cumplió el JSON requerido:\n{texto_crudo[:400]}\n"
                "Devuelve únicamente un JSON válido que respete exactamente el esquema solicitado."
            )
            texto_reparado = self._llamar_sdk(prompt_sistema, prompt_reparacion, schema_salida)
            try:
                return schema_salida.model_validate_json(texto_reparado)
            except ValidationError as exc:
                raise ErrorSalidaLLM("El asistente generó una respuesta con formato inválido.") from exc
