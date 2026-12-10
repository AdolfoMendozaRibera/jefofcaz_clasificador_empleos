# Clasificador Inteligente de Ofertas Laborales (JobScope AI)

Sistema integral de Machine Learning y Procesamiento del Lenguaje Natural (NLP) para la clasificación automática de ofertas de empleo en español por sector profesional.

Desarrollado como Proyecto Integrador para la materia **Tópicos y Programación Avanzada**.

---

## 🎯 Problema de Negocio

Portales de empleo y áreas de Recursos Humanos reciben cientos de ofertas laborales redactadas en texto libre sin categorización estandarizada. Este sistema procesa la descripción textual de la vacante mediante un pipeline de NLP y predice con alta precisión a qué sector profesional pertenece, facilitando su enrutamiento y catalogación automática.

### Sectores Clasificados (5 Clases Principales)
1. 🚚 **Transporte y Logística:** Conductores, repartidores, mozos de almacén.
2. 🍕 **Hostelería y Gastronomía:** Cocineros, camareros, pizzeros.
3. 💼 **Ventas y Comercial:** Asesores de venta, agentes comerciales, teleoperadores.
4. 🩺 **Salud y Servicios Sociales:** Cuidadores, enfermeros, educadores.
5. 🛠️ **Construcción y Mantenimiento:** Albañiles, fontaneros, electricistas.

---

## 🏗️ Arquitectura y Tecnologías

El sistema sigue una arquitectura desacoplada en 5 capas:

```mermaid
flowchart LR
    subgraph ENT["Entrenamiento Reproducible"]
        A["Dataset EURES<br/>MiguelGP-13/JobOffers_ESP"] --> B["Pipeline NLP<br/>Normalización a TF-IDF"]
        B --> C["Modelos ML<br/>Naive Bayes vs Regresión Logística"]
        C --> D["Artefacto Serializado<br/>model.joblib"]
    end
    subgraph APP["Servicio y Uso Web"]
        F["Frontend<br/>React + Vite"] <--> G["Backend API<br/>FastAPI"]
        G <--> D
    end
```

* **Dataset:** [`MiguelGP-13/JobOffers_ESP`](https://huggingface.co/datasets/MiguelGP-13/JobOffers_ESP) (Red EURES España/Europa, 2025).
* **NLP & Modelado:** Scikit-Learn, spaCy (`es_core_news_sm`), NLTK, TF-IDF con sublinear scaling.
* **Backend:** FastAPI + Uvicorn + Pydantic v2 (patrón `lifespan` para carga única del modelo).
* **Frontend:** React 18 + Vite + Vanilla CSS moderno (tokens semánticos).
* **Contenedores:** Docker & Docker Compose para ejecución unificada y reproducible.

---

## 📁 Estructura del Proyecto

```text
jefofcaz_clasificador_empleos/
├── data/
│   ├── raw/             # Dataset original inmutable (EURES)
│   └── processed/       # Dataset preparado y agrupado por sector
├── notebooks/           # Análisis exploratorio (EDA) y experimentos
├── src/
│   ├── nlp/             # Preprocesamiento y transformador Scikit-Learn
│   ├── models/          # Entrenamiento, comparación y métricas
│   └── pipeline.py      # Script único de entrenamiento reproducible
├── api/                 # Backend FastAPI (schemas, service, main)
├── frontend/            # Interfaz de usuario (React + Vite)
├── artifacts/           # model.joblib y metrics.json generados
├── tests/               # Pruebas automatizadas con pytest
├── docs/                # Informe técnico y notas de diseño
├── params.yaml          # Parámetros centrales del pipeline
├── Dockerfile           # Imagen Docker base para backend/trainer
├── docker-compose.yml   # Orquestación de servicios (API, Frontend, DB)
└── requirements.txt     # Dependencias fijadas con versiones exactas
```

---

## 🚀 Despliegue Rápido con Docker

```bash
# Construir y levantar todos los servicios
docker compose up --build
```

Una vez iniciado:
* **Frontend:** `http://localhost:8080` (o `http://localhost:5173` en modo dev)
* **Backend API:** `http://localhost:8000`
* **Swagger Docs:** `http://localhost:8080/docs`

---

## 🤖 Capa de Agente de IA (Proyecto Final)

Sobre el proyecto base (etiquetas `entrega-final` / `v1.0-primer-parcial`) se añadió un **Copiloto Inteligente de Calidad, Triaje y Clasificación de Vacantes** en `api/agente/` y la pestaña **Asistente Agente** en React (`frontend/src/components/Agent.jsx`).

### Patrones de Diseño Agéntico Implementados
1. **Router y especialistas (`api/agente/enrutador.py`):** Clasifica la intención en `clasificar_oferta`, `consultar_metricas` o `fuera_de_alcance`.
2. **Tool use (`api/agente/herramientas.py`):** Registro cerrado (*allowlist*) que expone únicamente `model_service.predict_single` y `model_service.get_metrics` del primer parcial.
3. **ReAct (`api/agente/especialistas.py`):** Bucle acotado (`max_steps <= 4`) que detecta vacantes incompletas (`pide_informacion` sin gastar modelo) y puestos híbridos o de baja confianza (`< 0.70` o margen `< 0.15`), respaldado por un verificador anti-alucinaciones (`api/agente/verificador.py`) y traza estructurada (`api/agente/traza.py`).

### Configuración del Agente (`.env`)
1. Copia `.env.example` a `.env` (ignorado por Git):
   ```env
   GEMINI_API_KEY=tu_clave_de_google_ai_studio
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```
2. Levanta todo el stack con Docker Compose + Nginx:
   ```bash
   docker compose up --build -d
   ```
   * **Salud del agente:** `GET http://localhost:8080/api/agent/health`
   * **Ejecución del agente:** `POST http://localhost:8080/api/agent/run`

### Pruebas y Documentación del Agente
* **Ejecutar toda la suite (`100 passed`, sin consumir cuota real gracias a `ClienteLLMFalso`):**
  ```bash
  pytest -q
  ```
* **Documentación técnica y guion de demo:** [docs/arquitectura_agente.md](docs/arquitectura_agente.md)
* **Matriz de 5 escenarios reproducibles:** [docs/matriz_pruebas.md](docs/matriz_pruebas.md)
