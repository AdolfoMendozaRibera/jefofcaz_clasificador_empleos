# Avances de la Fase 1 — Capa Agéntica de JobScope AI

Este documento resume los cambios realizados en la **Fase 1 (Incrementos 1 y 2)** sobre la rama `feat/agente-ia`.

---

## 1. Qué se logró en la Fase 1
1. **Blindaje del primer parcial:** Se crearon pruebas de regresión para asegurar que `/api/health`, `/api/predict`, `/api/predict/batch` y `/api/metrics` sigan funcionando exactamente igual.
2. **Configuración centralizada:** Se añadieron los parámetros del agente en `params.yaml` con tope duro de `max_steps <= 4` y manejo de excepciones específicas.
3. **Contratos estrictos (Pydantic v2):** Se definieron los esquemas de entrada, salida, enums cerrados y separación entre `resultado_verificable` y `explicacion`.
4. **Observabilidad base:** Se implementó `GestorTraza` para registrar cada ejecución de forma estructurada (truncando el texto de entrada).

---

## 2. Archivos Creados y Modificados

| Archivo | Estado | Qué se hizo en él |
|---|---|---|
| `tests/test_regresion_base.py` | **Nuevo** | Verifica que los 4 endpoints del primer parcial mantengan sus rutas, códigos HTTP (200 y 422) y llaves de respuesta. |
| `params.yaml` | **Modificado** | Se agregó la sección `agent:` (`max_steps`, `umbral_confianza_baja`, `margen_hibrido`, `rpm_limite_local`, `timeout_llm_s`, `max_chars_log`, `modelo_defecto`). |
| `api/agente/__init__.py` | **Nuevo** | Inicializa el paquete `api.agente`. |
| `api/agente/configuracion.py` | **Nuevo** | Carga `params.yaml` y variables de entorno (`GEMINI_API_KEY`, `GEMINI_MODEL`), recorta `max_steps` si supera 4 (con `warning`) y define excepciones (`ErrorConfiguracionLLM`, `ErrorCuotaLLM`, `ErrorTiempoLLM`, `ErrorSalidaLLM`, `ErrorModeloNoDisponible`). |
| `api/agente/schemas_agente.py` | **Nuevo** | Define enums cerrados (`IntencionAgente`, `AccionReAct`, `EstadoFinalAgente`, `TipoPasoTraza`), `SolicitudAgente` (reutilizando `validar_texto_oferta` sobre texto acumulado), `RespuestaAgente`, `TrazaEjecucion` y esquemas de salida estructurada del LLM (`SalidaRouterLLM`, `SalidaReActLLM`, `SalidaMetricasLLM`). |
| `api/agente/traza.py` | **Nuevo** | Implementa `resumir_entrada` (trunca texto) y `GestorTraza` para acumular pasos, herramientas y errores y emitir el log JSON estructurado. |
| `tests/test_agente_fase1.py` | **Nuevo** | Pruebas unitarias para el recorte de `max_steps`, validación de `SolicitudAgente` (incluyendo texto acumulado) y generación de traza. |

---

## 3. Cómo es el Flujo en esta Fase

```text
1. Carga de configuración (configuracion.py)
   └─► Lee params.yaml (sección agent) + GEMINI_API_KEY / GEMINI_MODEL
   └─► Si max_steps > 4, recorta a 4 y registra warning

2. Entrada del usuario (SolicitudAgente en schemas_agente.py)
   └─► Combina texto_acumulado + texto (si existe)
   └─► Valida con validar_texto_oferta() (15..5000 chars y letras válidas)

3. Registro de ejecución (GestorTraza en traza.py)
   └─► Trunca entrada con resumir_entrada()
   └─► Acumula pasos (router, decision, herramienta, respuesta)
   └─► Al finalizar (try/finally), construye TrazaEjecucion y la registra en logging JSON
```

---

## 4. Validación Ejecutada
Se ejecutó `pytest -q` sobre `tests/`:
- **Resultado:** `88 passed, 5 warnings in 116.34s` (81 pruebas base + 4 de regresión + 3 de Fase 1).
