

# Guía de Exposición — Traza de Ejecución y Flujo Paso a Paso

> **Objetivo:** Explicar con claridad y seguridad qué ocurre por dentro en cada paso de la **Traza de Ejecución** (`#1 · router`, `#2 · decision`, `#3 · herramienta`, `#4 · respuesta`) para convencer al docente de que tu agente es transparente, controlado y 100% real.

---

## 1. ¿Qué es la Traza de Ejecución y por qué impresiona?

La mayoría de los proyectos con IA funcionan como una **caja negra**: envías texto, sale una respuesta y nadie sabe si la IA inventó el dato o si realmente usó el sistema.

Nuestro agente incluye un panel de **Observabilidad en vivo** que registra cada ejecución de principio a fin (incluso cuando ocurre un error). En la defensa, esto te permite **demostrar visualmente**:
1. Qué camino tomó el agente.
2. Qué decidió en cada vuelta.
3. Qué herramienta real del primer parcial ejecutó y qué devolvió.
4. Cuántas llamadas al LLM gastó y cuánto tardó en milisegundos.

---

## 2. Qué Hace Exactamente en Cada Paso

Cuando el usuario presiona **Consultar al Agente**, ocurren estos pasos en orden:

### Paso 0 (Antes de la traza): El Filtro de Seguridad (Guardrail de Entrada)
* **Qué hace:** Antes de gastar una sola llamada a Gemini, el backend valida el texto con `validar_texto_oferta` (deben ser entre **15 y 5.000 caracteres** con letras válidas).
* **Cómo convencer:** *"Si alguien manda 3 letras o un texto gigante de 20.000 caracteres, el sistema lo frena al instante con HTTP 422 sin gastar ni un centavo de cuota de IA."*

---

### `#1 · router` — El Recepcionista (Patrón Router y Especialistas)
* **Qué hace:** Hace la primera llamada a Gemini únicamente para clasificar la intención del mensaje en una de tres rutas cerradas:
  * `clasificar_oferta`
  * `consultar_metricas`
  * `fuera_de_alcance`
* **Qué muestra la traza:** La ruta elegida y el `motivo` corto (por ejemplo: *"El usuario envía una oferta de transporte para clasificar"*).
* **Cómo convencer:** *"En este paso el agente todavía no ejecuta herramientas; solo decide a qué especialista enviar la solicitud."*

---

### `#2 · decision` — El Criterio Inteligente (Patrón ReAct)
* **Qué hace:** El especialista evalúa el texto (delimitado contra *prompt injection*) y decide **una sola acción**:
  * **`pedir_informacion`:** Si la oferta está muy vaga (ej. *"Necesito personal urgente para mi negocio"*), frena aquí, **no** llama al modelo ML y le pregunta al usuario qué puesto y funciones busca.
  * **`llamar_herramienta`:** Si la oferta tiene contexto suficiente, solicita ejecutar `predict_single`.
* **Qué muestra la traza:** La acción elegida, el `motivo` y los milisegundos que tardó el LLM en decidir.
* **Cómo convencer:** *"Aquí se ve el patrón ReAct: el agente no dispara el clasificador a ciegas; primero razona si la información alcanza."*

---

### `#3 · herramienta` — La Ejecución Real (Patrón Tool Use)
* **Qué hace:** Nuestro código en Python (no el LLM) valida los argumentos y ejecuta la herramienta real del primer parcial:
  * `predict_single` (tu Regresión Logística entrenada) o `get_metrics` (tus métricas oficiales).
  * Luego **observa** el resultado: si la confianza es menor al 70% (`0.70`) o la diferencia entre los dos primeros sectores es menor al 15% (`0.15`), marca automáticamente **`es_hibrido_o_baja_confianza: true`**.
* **Qué muestra la traza:** El nombre exacto de la herramienta, la longitud del texto enviado y el resultado real devuelto por `model.joblib` (sector y probabilidad).
* **Cómo convencer:** *"El LLM nunca ejecuta código ni inventa números. Nuestro backend ejecuta el modelo real del primer parcial y le entrega la verdad al agente."*

---

### `#4 · respuesta` — El Verificador y Cierre (Cero Alucinaciones)
* **Qué hace:**
  1. El LLM redacta una explicación en español interpretando el resultado real.
  2. Antes de mostrarla en pantalla, nuestro **Verificador (`verificador.py`)** revisa que la explicación no mencione un sector inventado ni contradiga al modelo. Si llegara a alucinar, descarta el texto y usa una plantilla segura con los datos reales.
* **Qué muestra la traza:** El `estado_final` (`respondido`, `pide_informacion`, `fuera_de_alcance`, `limite_pasos` o `error_*`) y el tiempo total.
* **Cómo convencer:** *"Incluso si el modelo de lenguaje intentara equivocarse al redactar, el verificador garantiza que el usuario siempre reciba la categoría real de nuestro clasificador."*

---

## 3. Cómo Explicarlo en 20 Segundos Durante la Demo

Cuando abras el panel **Ver traza** en la pantalla, di simplemente:

> *"Como ven en la traza de observabilidad: en el paso 1 el **Router** identificó que es una oferta laboral; en el paso 2 **ReAct** decidió que tenía suficiente contexto; en el paso 3 **Tool Use** ejecutó realmente `predict_single` de mi primer parcial obteniendo `transporte_logistica` con 99.3%; y en el paso 4 el verificador validó la explicación antes de responder. Todo en menos de X segundos y con trazabilidad completa."*
