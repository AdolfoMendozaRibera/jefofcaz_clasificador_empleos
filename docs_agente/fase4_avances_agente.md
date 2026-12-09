# Avances de la Fase 4 — Frontend React (`Agent`) y Despliegue Docker/Nginx

Este documento resume los cambios realizados en la **Fase 4 (Incrementos 9 y 10)** sobre la rama `feat/agente-ia`.

---

## 1. Qué se logró en la Fase 4
1. **Integración en el cliente HTTP:** Se extendió `frontend/src/api.js` con soporte para timeout configurable (45 s para el agente) y funciones dedicadas para `/api/agent/run` y `/api/agent/health`.
2. **Nueva vista `Agent` en React:** Se implementó una interfaz presentacional completa con los 4 estados de borde (Empty con ejemplos rápidos, Loading, Error con Reintentar y Overflow con scroll en traza), *anti-double submit* y flujo interactivo de aclaración (`pide_informacion`).
3. **Navegación aditiva:** Se añadió la 4ª pestaña `Asistente Agente` en `App.jsx` sin modificar `Analyze`, `Batch` ni `Metrics`.
4. **Despliegue seguro Docker + Nginx:** Se ajustó `proxy_read_timeout 60s` en Nginx, se retiró la exposición pública del puerto `8000` del backend y se inyectaron `GEMINI_API_KEY` y `GEMINI_MODEL` por variables de entorno.

---

## 2. Archivos Creados y Modificados

| Archivo | Estado | Qué se hizo en él |
|---|---|---|
| `frontend/src/api.js` | **Modificado** | Se añadieron `TIMEOUT_ESTANDAR_MS` (20 s), `TIMEOUT_AGENTE_MS` (45 s), `obtenerSaludAgente()` y `ejecutarAgente({ texto, textoAcumulado })`. |
| `frontend/src/components/Agent.jsx` | **Nuevo** | Vista presentacional del agente: 5 ejemplos rápidos para demo, formulario principal, formulario de aclaración acumulada (`pide_informacion`), visualización de `resultado_verificable` (sector, probabilidades, alerta híbrida, raíces NLP y métricas) y panel colapsable de traza. |
| `frontend/src/App.jsx` | **Modificado** | Se añadió la pestaña `"agent"` (`🤖 Asistente Agente`) en `tabs-nav` y su renderizado en `<main>`. |
| `frontend/src/styles.css` | **Modificado** | Se añadieron las clases `.agent-*` usando únicamente los tokens CSS existentes del sistema de diseño. |
| `frontend/nginx.conf` | **Modificado** | Se agregaron `proxy_connect_timeout 10s`, `proxy_send_timeout 60s` y `proxy_read_timeout 60s` en `location /api/`. |
| `docker-compose.yml` | **Modificado** | Se retiró `ports` del servicio `api` (solo accesible vía Nginx en el puerto 8080) y se añadieron `GEMINI_API_KEY` y `GEMINI_MODEL` en `environment`. |

---

## 3. Cómo es el Flujo en esta Fase

```text
Navegador (http://localhost:8080) -> Pestaña "Asistente Agente" (Agent.jsx)
  └─► clienteApi.ejecutarAgente() en api.js (timeout 45s)
        └─► Nginx Reverse Proxy (/api/*, proxy_read_timeout 60s)
              └─► FastAPI interno (api:8000) -> POST /api/agent/run
                    └─► Devuelve RespuestaAgente + traza
                          ├─► pide_informacion -> habilita campo para complementar texto acumulado
                          └─► respondido -> muestra resultado_verificable + explicacion + traza colapsable
```

---

## 4. Validación Ejecutada
1. **Build + Arranque Docker:** `docker compose up --build -d` (Vite compiló el bundle en 8.65 s; `api` saludable y `frontend` iniciado).
2. **Verificación HTTP vía Nginx (`localhost:8080`):**
   - `GET /api/health` → `200 OK` (`modelo_cargado: true`)
   - `GET /api/agent/health` → `200 OK` (`estado: "ok"`, `llm_configurado: true`, `modelo_llm: "gemini-2.5-flash"`)
