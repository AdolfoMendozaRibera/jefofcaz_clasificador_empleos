# Avances de la Fase 3 — Núcleo Agéntico y Endpoints REST

Este documento resume los cambios realizados en la **Fase 3 (Incrementos 5, 6, 7 y 8)** sobre la rama `feat/agente-ia`.

---

## 1. Qué se logró en la Fase 3
1. **Prompts seguros y sanitización:** Se implementó limpieza de HTML y caracteres de control, además de delimitadores `<oferta_usuario>...</oferta_usuario>` para mitigar *prompt injection*.
2. **Patrón Router y especialistas:** Se separó la clasificación de intención (`clasificar_oferta`, `consultar_metricas`, `fuera_de_alcance`) hacia tres especialistas aislados.
3. **Patrón ReAct acotado:** El especialista de clasificación alterna decisión, herramienta (`predict_single`) y observación hasta `max_steps <= 4`, detectando vacantes incompletas (`pide_informacion`) y puestos híbridos o de baja confianza.
4. **Verificador anti-alucinaciones:** Comprueba que ninguna explicación invente sectores ni contradiga el resultado real de `model_service`.
5. **Orquestación y Endpoints HTTP:** Se expusieron `GET /api/agent/health` y `POST /api/agent/run` en `api/main.py` sin alterar los endpoints del primer parcial.

---

## 2. Archivos Creados y Modificados

| Archivo | Estado | Para qué sirve |
|---|---|---|
| `api/agente/prompts.py` | **Nuevo** | Define `PROMPT_ROUTER`, `PROMPT_REACT_CLASIFICACION`, `PROMPT_ESPECIALISTA_METRICAS` y `sanitizar_texto_entrada()`, inyectando `SECTORES_VALIDOS` desde la fuente única. |
| `api/agente/enrutador.py` | **Nuevo** | Implementa `enrutar_solicitud()` (1 llamada estructurada al LLM, sin herramientas). |
| `api/agente/verificador.py` | **Nuevo** | Implementa `verificar_explicacion()`; si el LLM inventa o contradice un sector, descarta el texto y aplica una plantilla determinista con los datos reales. |
| `api/agente/especialistas.py` | **Nuevo** | Implementa `ejecutar_especialista_clasificacion_react()` (bucle ReAct), `ejecutar_especialista_metricas()` y `ejecutar_especialista_fuera_de_alcance()`. |
| `api/agente/servicio_agente.py` | **Nuevo** | Orquesta todo el flujo con inyección de dependencias (`model_service`, `cliente_llm`), `try/finally` para la traza y mapa completo de errores (422, 429, 502, 503, 504). |
| `api/agente/configuracion.py` | **Modificado** | Añade lectura automática de `.env` local (si existe) para `GEMINI_API_KEY` y `GEMINI_MODEL` sin dependencias adicionales. |
| `api/main.py` | **Modificado** | Registra únicamente `GET /api/agent/health` y `POST /api/agent/run` (endpoints `def` síncronos en threadpool). |
| `tests/test_agente_fase3.py` | **Nuevo** | Pruebas integrales con `ClienteLLMFalso` cubriendo los 5 escenarios obligatorios + 422, tope `max_steps`, verificador, 429, *prompt injection* y `/api/agent/health`. |

---

## 3. Cómo es el Flujo Completo en la Fase 3

```text
POST /api/agent/run (SolicitudAgente)
  ├─► 1. Validación Fail-Fast (validar_texto_oferta sobre texto acumulado)
  │      └─► Si falla (<15 o >5000 chars) -> HTTP 422 (0 llamadas LLM)
  │
  ├─► 2. Router (enrutador.py) -> 1 llamada LLM
  │      ├─► fuera_de_alcance -> respuesta fija en español (0 herramientas)
  │      ├─► consultar_metricas -> Tool get_metrics -> LLM interpreta -> verificador
  │      └─► clasificar_oferta -> Bucle ReAct (especialistas.py, max_steps <= 4):
  │            ├─► Incompleta -> pide_informacion (sin llamar predict_single)
  │            ├─► Completa -> Tool predict_single (solo con texto del usuario)
  │            │     └─► Observa probabilidad y margen -> marca híbrido/baja confianza si aplica
  │            └─► Responder -> verificador.py valida explicación contra resultado_verificable
  │
  └─► 3. try/finally (traza.py)
         └─► Construye TrazaEjecucion completa + log JSON (incluso en errores 429/502/503/504)
```

---

## 4. Validación Ejecutada
Se ejecutó `pytest -q` sobre `tests/`:
- **Resultado:** `100 passed, 5 warnings in 34.72s` (81 base + 4 regresión + 3 Fase 1 + 6 Fase 2 + 6 Fase 3).
