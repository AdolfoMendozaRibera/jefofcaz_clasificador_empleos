# Guía de Exposición — Los 3 Patrones de Nuestro Agente

> **Objetivo:** Explicar en palabras simples **qué hace cada patrón**, **dónde actúa** y **por qué los escogimos** para vender la aplicación en tu defensa de 2 minutos.

---

## La Idea Central para Vender el Proyecto

> *"En el primer parcial teníamos un clasificador rápido, pero ciego: si le dabas una oferta incompleta o confusa, igual te tiraba una categoría. Ahora nuestro Agente convierte ese modelo en un **Copiloto Inteligente de Vacantes**: primero entiende qué quieres, luego usa el modelo real sin inventar nada, y si detecta que la oferta está incompleta o ambigua, te avisa y te ayuda a mejorarla."*

---

## 1. Patrón: Router y Especialistas (*El Recepcionista*)

* **¿Qué es en palabras simples?**  
  Es como el recepcionista de una empresa: lee lo que pide el usuario y decide a qué área enviarlo, en vez de tratar todo igual.
* **¿Qué hace en nuestra app?**  
  Clasifica tu mensaje en **3 caminos**:
  1. **Si enviaste una oferta de trabajo** → te pasa con el *Especialista en Vacantes*.
  2. **Si preguntas por el rendimiento o sectores del sistema** → te pasa con el *Especialista en Métricas*.
  3. **Si pides algo que nada que ver** (ej. una receta de cocina) → te responde amablemente que está *Fuera de alcance*, sin gastar recursos.
* **¿Por qué lo escogimos? (Argumento de venta):**  
  Porque hace que el agente sea **ordenado, rápido y barato**: no gasta llamadas ni activa herramientas innecesarias cuando alguien pregunta algo fuera de tema o solo quiere ver métricas.

---

## 2. Patrón: Tool Use (*Las Manos Reales del Agente*)

* **¿Qué es en palabras simples?**  
  Un modelo de lenguaje (como Gemini) solo sabe conversar, pero **no puede** ejecutar tu modelo de Machine Learning por sí solo. *Tool use* le da herramientas reales y controladas para consultar datos verdaderos.
* **¿Qué hace en nuestra app?**  
  El agente tiene **únicamente 2 herramientas permitidas**:
  1. `predict_single`: llama a tu clasificador real del primer parcial (`model.joblib`) para obtener el sector y las probabilidades reales.
  2. `get_metrics`: consulta las métricas reales (`F1-Macro 91.55%`, `Accuracy 91.32%`).
* **¿Por qué lo escogimos? (Argumento de venta):**  
  **Cero alucinaciones.** El LLM tiene prohibido inventar categorías o porcentajes: los datos salen 100% de nuestro modelo entrenado en el primer parcial, y el LLM solo se encarga de explicarlos en español claro.

---

## 3. Patrón: ReAct (*El Criterio Inteligente*)

* **¿Qué es en palabras simples?**  
  Viene de *Razonar + Actuar + Observar*. En vez de responder a la primera, el agente piensa paso a paso según lo que va viendo.
* **¿Qué hace en nuestra app?**  
  Dentro del *Especialista en Vacantes*, el agente sigue este criterio (con un límite máximo de 4 pasos para nunca quedarse pegado):
  1. **Si la oferta está incompleta** (ej. *"Necesito personal urgente"*): **no** llama al modelo; frena y te pide qué puesto y funciones necesitas.
  2. **Si la oferta tiene datos**: llama a `predict_single` y **observa** las probabilidades.
  3. **Si el puesto es híbrido o hay baja confianza** (ej. *"Comercial con carnet de conducir"* donde compiten *Ventas* y *Transporte*): **no te engaña**; te alerta que hay ambigüedad, te muestra los 2 sectores más probables y te sugiere qué aclarar.
* **¿Por qué lo escogimos? (Argumento de venta):**  
  Es lo que diferencia a un simple chat conectado a un endpoint de un **verdadero agente**: toma decisiones en tiempo real según la calidad del texto y la confianza del modelo.

---

## Resumen en 15 Segundos (por si te preguntan directo)

> *"Escogimos **Router y especialistas** para separar intenciones y ahorrar recursos, **Tool use** para que el agente use nuestro modelo real del primer parcial sin inventar datos, y **ReAct** para que razone si una vacante está incompleta o es ambigua antes de dar una respuesta final."*
