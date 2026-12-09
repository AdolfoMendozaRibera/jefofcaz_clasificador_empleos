# Avances de la Fase 2 — Herramientas e Interfaz LLM

Este documento resume los cambios realizados en la **Fase 2 (Incrementos 3 y 4)** sobre la rama `feat/agente-ia`.

---

## 1. Qué se logró en la Fase 2
1. **SDK de Gemini fijado:** Se instaló `google-genai==3.8.0` y se fijó en `requirements.txt`.
2. **Registro cerrado de herramientas:** Se conectó `model_service` (`predict_single` y `get_metrics`) detrás de una lista blanca estricta con validación Pydantic de argumentos.
3. **Capa LLM desacoplada:** Se definió la interfaz `ClienteLLMBase`, el limitador de cuota local en memoria, `ClienteLLMFalso` (para pruebas sin gastar cuota) y `ClienteGemini` (único módulo que toca el SDK oficial).
4. **Plantilla de secretos segura:** Se creó `.env.example` sin credenciales reales (`.env` permanece ignorado por `.gitignore`).

---

## 2. Archivos Creados y Modificados

| Archivo | Estado | Qué se hizo en él |
|---|---|---|
| `requirements.txt` | **Modificado** | Se fijó `google-genai==3.8.0`. |
| `api/agente/herramientas.py` | **Nuevo** | Implementa `RegistroHerramientas` con lista blanca (`predict_single`, `get_metrics`), validación con `validar_texto_oferta` y traducción de `RuntimeError` a `ErrorModeloNoDisponible`. |
| `api/agente/cliente_llm.py` | **Nuevo** | Implementa `LimitadorCuotaLocal`, `ClienteLLMBase`, `ClienteLLMFalso` y `ClienteGemini` (con timeout, manejo de `429` y 1 reintento de reparación ante JSON mal formado). |
| `.env.example` | **Nuevo** | Plantilla con las variables `GEMINI_API_KEY=` y `GEMINI_MODEL=gemini-2.5-flash` sin valores secretos. |
| `tests/test_agente_fase2.py` | **Nuevo** | Pruebas unitarias de herramientas, bloqueo de acciones no autorizadas, limitador local, `ClienteLLMFalso` y reparación de `ClienteGemini`. |

---

## 3. Cómo es el Flujo en esta Fase

```text
1. Herramientas (herramientas.py)
   └─► RegistroHerramientas.ejecutar(nombre, args, permitidas)
   └─► Verifica que la herramienta esté en la lista blanca y autorizada
   └─► Valida argumentos con Pydantic (reutiliza validar_texto_oferta)
   └─► Ejecuta model_service.predict_single o get_metrics

2. Cliente LLM (cliente_llm.py)
   └─► En pruebas: ClienteLLMFalso devuelve respuestas programadas (0 cuota real)
   └─► En producción: ClienteGemini
       ├─► Verifica GEMINI_API_KEY (si falta -> ErrorConfiguracionLLM)
       ├─► Pasa por LimitadorCuotaLocal (si excede RPM -> ErrorCuotaLLM: limite_local)
       ├─► Llama a Google Gemini con response_schema (JSON estructurado)
       └─► Si hay 429 -> ErrorCuotaLLM: cuota_proveedor | Si JSON falla -> 1 reintento
```

---

## 4. Validación Ejecutada
Se ejecutó `pytest -q` sobre `tests/`:
- **Resultado:** `94 passed, 4 warnings in 47.42s` (88 previas + 6 nuevas de Fase 2).
