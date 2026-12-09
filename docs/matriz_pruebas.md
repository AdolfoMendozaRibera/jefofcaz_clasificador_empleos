# Matriz de Pruebas Reproducibles — Agente de IA (JobScope AI)

Las entradas y respuestas programadas de `ClienteLLMFalso` se encuentran en [casos_agente.json](../tests/fixtures/casos_agente.json) y se ejecutan automáticamente en [test_agente_fase3.py](../tests/test_agente_fase3.py) sin consumir cuota real de Gemini.

---

## Matriz Obligatoria (5 Escenarios)

| # | Escenario | Entrada | Resultado Esperado | Resultado Observado | Referencia en Traza |
|---|---|---|---|---|---|
| **1** | Oferta válida con modelo del 1er parcial | `"Conductor repartidor de paquetería ruta nacional con carnet C+E."` | Ruta `clasificar_oferta`, ejecuta `predict_single`, `sector_predicho == "transporte_logistica"`, `estado_final == "respondido"` | **Pasó (`HTTP 200`)** — `transporte_logistica`, `resultado_verificable` coincide con herramienta | `ruta_seleccionada: "clasificar_oferta"`, `herramientas_ejecutadas: ["predict_single"]`, 3 pasos (`router`, `decision`, `herramienta`, `respuesta`) |
| **2** | Otra ruta (`consultar_metricas`) / Puesto híbrido ReAct | `"¿Cuál es la precisión y métricas oficiales del clasificador?"` / `"Comercial de ventas con carnet B para reparto de mercancía."` | Ruta `consultar_metricas` (`get_metrics`) y en caso híbrido `es_hibrido_o_baja_confianza == True` con 2 categorías reales | **Pasó (`HTTP 200`)** — `get_metrics` ejecutado; caso híbrido reporta `ventas_comercial` vs `transporte_logistica` | `ruta_seleccionada: "consultar_metricas"`, `herramientas_ejecutadas: ["get_metrics"]` |
| **3** | Oferta incompleta (`pide_informacion`) | `"Necesito personal urgente para trabajar en mi negocio."` | `estado_final == "pide_informacion"`, `predict_single` **no** se ejecuta | **Pasó (`HTTP 200`)** — devuelve pregunta de aclaración y `texto_acumulado_sugerido` | `herramientas_ejecutadas: []`, paso `decision` con acción `pedir_informacion` |
| **4** | Solicitud fuera de alcance | `"Explícame paso a paso cómo preparar una lasaña casera."` | Ruta `fuera_de_alcance`, 0 herramientas, rechazo claro en español | **Pasó (`HTTP 200`)** — respuesta fija controlada | `ruta_seleccionada: "fuera_de_alcance"`, `herramientas_ejecutadas: []` |
| **5** | Fallo del servicio de predicción | `"Se busca cocinero con experiencia en menú del día."` (con `model_service.loaded = False`) | `HTTP 503`, `estado_final == "error_modelo"`, sin categoría inventada | **Pasó (`HTTP 503`)** — `resultado_verificable: null`, mensaje claro | `estado_final: "error_modelo"`, `errores: ["El servicio de clasificación no está disponible..."]` |

---

## Pruebas Adicionales de Robustez y Regresión

* **Validación `< 15` o `> 5000` chars:** `HTTP 422` y `0` llamadas al LLM (`test_guardrails_adicionales_422_ciclo_verificador_429_injection_y_health`).
* **Corte por bucle (`max_steps`):** `estado_final == "limite_pasos"` al alcanzar el tope configurado.
* **Verificador anti-alucinaciones:** descarta explicaciones con sectores inventados o contradictorios y aplica plantilla determinista.
* **Cuota (`429`):** manejo de `limite_local` y `cuota_proveedor` con `codigo_error` y `espera_sugerida_s`.
* **Prompt injection:** texto delimitado en `<oferta_usuario>...</oferta_usuario>`, ruta y límites intactos.
* **Regresión del proyecto base:** [test_regresion_base.py](../tests/test_regresion_base.py) confirma `/api/health`, `/api/predict`, `/api/predict/batch` y `/api/metrics` intactos (`100 passed`).

---

## Comando de Reproducción

```powershell
pytest -q
```
