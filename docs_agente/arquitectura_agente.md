# Arquitectura del Agente de IA — JobScope AI

* **Versión del proyecto base:** Tag `entrega-final` (`756dd23`) / `v1.0-primer-parcial` (`1098592`).
* **Capa añadida:** Copiloto Inteligente de Calidad, Triaje y Clasificación de Vacantes (`api/agente/` + vista `Agent` en React).

---

## 1. Diagrama de Flujo

```mermaid
flowchart TD
    U["Solicitud del usuario (texto / texto_acumulado)"] --> V["Guardrail: validar_texto_oferta (15..5000)"]
    V -- "Inválida" --> E422["HTTP 422 · entrada_invalida (0 llamadas LLM)"]
    V -- "Válida" --> R{"Patrón 07 · Router<br/>(clasificar intención)"}
    R -- "clasificar_oferta" --> EA["Patrón 03 · ReAct<br/>(Especialista Clasificación, max_steps <= 4)"]
    R -- "consultar_metricas" --> EM["Especialista Métricas"]
    R -- "fuera_de_alcance" --> EF["Respuesta fija en español (0 tools)"]

    EA -- "Incompleta" --> PI["pide_informacion (sin llamar modelo)"]
    EA -- "Completa" --> T1["Patrón 01 · Tool use<br/>predict_single (model_service)"]
    T1 -- "RuntimeError" --> E503["HTTP 503 · error_modelo"]
    T1 -- "OK" --> OBS{"¿Confianza < 0.70 o margen < 0.15?"}
    OBS -- "Sí" --> VER["Verificador anti-alucinaciones<br/>(declara puesto híbrido + 2 categorías)"]
    OBS -- "No" --> VER
    EM --> T2["Patrón 01 · Tool use<br/>get_metrics (model_service)"] --> VER
    VER --> TR["Traza estructurada en try/finally + logging JSON"]
```

---

## 2. Justificación de los Tres Patrones Elegidos

1. **Router y especialistas (`api/agente/enrutador.py` y `especialistas.py`):**
   - *Dónde interviene:* En la entrada del flujo; una primera llamada estructurada clasifica la intención en `clasificar_oferta`, `consultar_metricas` o `fuera_de_alcance`.
   - *Por qué:* Separa las responsabilidades, evita ejecutar herramientas en consultas fuera de dominio y permite demostrar rutas diferenciadas.
2. **Tool use (`api/agente/herramientas.py`):**
   - *Dónde interviene:* Cuando los especialistas necesitan datos reales; expone una lista blanca cerrada con `predict_single` y `get_metrics` sobre `model_service`.
   - *Por qué:* Garantiza que las categorías, probabilidades y métricas provengan del modelo ML real del primer parcial y nunca sean inventadas por el LLM.
3. **ReAct (`api/agente/especialistas.py`):**
   - *Dónde interviene:* Dentro del especialista de clasificación (bucle acotado `max_steps <= 4`).
   - *Por qué:* Permite decidir dinámicamente si la vacante está incompleta (`pedir_informacion` sin gastar inferencia), ejecutar `predict_single`, y observar si la confianza es baja o el puesto es híbrido para alertar al usuario.

---

## 3. Instalación, Configuración y Ejecución

### Configuración
1. Copiar `.env.example` a `.env` (ignorado por Git):
   ```env
   GEMINI_API_KEY=tu_clave_de_google_ai_studio
   GEMINI_MODEL=gemini-2.5-flash
   ```
2. Instalar dependencias (si se ejecuta en local):
   ```powershell
   pip install -r requirements.txt
   ```

### Ejecución con Docker Compose + Nginx (Recomendado)
```powershell
docker compose up --build -d
```
* Abrir `http://localhost:8080` y entrar a la pestaña **Asistente Agente**.
* Salud del proyecto base: `GET http://localhost:8080/api/health`
* Salud del agente: `GET http://localhost:8080/api/agent/health`

### Pruebas automatizadas (sin consumir cuota real)
```powershell
pytest -q
```

---

## 4. Guion de Demo (≤ 2 Minutos)

1. **0:00 – 0:25 | Introducción y arquitectura:** Mostrar la pestaña **Asistente Agente** en `http://localhost:8080` y explicar que reutiliza `model_service` del primer parcial mediante Router + Tool Use + ReAct.
2. **0:25 – 0:55 | Flujo principal (Oferta clara):** Clic en el botón rápido **🚛 Oferta clara** → **Consultar al Agente**. Mostrar el sector real (`transporte_logistica`), probabilidades, raíces NLP y abrir el panel **Ver traza** (`router` → `predict_single` → `respuesta`).
3. **0:55 – 1:25 | Otra ruta / Caso ReAct:** Clic en **📊 Métricas del modelo** (o **⚖️ Puesto híbrido**) para evidenciar la ruta `consultar_metricas` (`get_metrics`) o la alerta de baja confianza/híbrido.
4. **1:25 – 1:55 | Caso de borde / Error:** Clic en **❓ Oferta incompleta** (muestra `pide_informacion` con 0 herramientas y campo para complementar) o **🚫 Fuera de alcance**. Mencionar que ante caída del modelo (`RuntimeError`) devuelve `HTTP 503` con traza registrada.

---

## 5. Declaración de Uso de Asistentes de IA
Se declara el uso de asistentes de IA (Antigravity / Gemini) como apoyo para estructuración modular del código, generación de pruebas unitarias con `ClienteLLMFalso`, estilos CSS y redacción de documentación técnica. Toda la arquitectura, decisiones de diseño y validación fueron revisadas y verificadas por el estudiante.
