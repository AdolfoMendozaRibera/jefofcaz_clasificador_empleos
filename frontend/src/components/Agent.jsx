import React, { useState, useEffect } from "react";
import { clienteApi } from "../api";
import { formatoPorcentaje, obtenerSectorInfo } from "../labels";
import {
  AlertError,
  Card,
  EmptyState,
  ProbabilityBars,
  SectorBadge,
  Skeleton,
  TokenList,
} from "./ui";

const EJEMPLOS_AGENTE = [
  {
    id: "valida",
    etiqueta: "🚛 Oferta clara",
    texto:
      "Se busca conductor de camión tráiler para ruta nacional con carnet C+E, CAP en vigor y tarjeta de tacógrafo.",
  },
  {
    id: "hibrida",
    etiqueta: "⚖️ Puesto híbrido",
    texto:
      "Comercial de ventas con carnet de conducir B para reparto de pedidos a clientes y gestión de ruta diaria.",
  },
  {
    id: "incompleta",
    etiqueta: "❓ Oferta incompleta",
    texto: "Necesito personal urgente para trabajar en mi negocio.",
  },
  {
    id: "metricas",
    etiqueta: "📊 Métricas del modelo",
    texto: "¿Qué sectores clasifica JobScope y cuál es su F1-Score oficial?",
  },
  {
    id: "fuera",
    etiqueta: "🚫 Fuera de alcance",
    texto: "Explícame paso a paso cómo preparar una lasaña casera.",
  },
];

const ETIQUETAS_ESTADO = {
  respondido: { texto: "Respondido", clase: "agent-badge-ok" },
  pide_informacion: { texto: "Requiere más información", clase: "agent-badge-warn" },
  fuera_de_alcance: { texto: "Fuera de alcance", clase: "agent-badge-neutral" },
  limite_pasos: { texto: "Límite de pasos alcanzado", clase: "agent-badge-warn" },
};

export function Agent() {
  const [texto, setTexto] = useState("");
  const [complemento, setComplemento] = useState("");
  const [textoAcumulado, setTextoAcumulado] = useState(null);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState(null);
  const [esperaCuota, setEsperaCuota] = useState(0);
  const [respuesta, setRespuesta] = useState(null);
  const [trazaAbierta, setTrazaAbierta] = useState(false);

  useEffect(() => {
    if (esperaCuota <= 0) return undefined;
    const timer = setInterval(() => {
      setEsperaCuota((prev) => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [esperaCuota]);

  async function enviarSolicitud(textoEnvio, acumuladoEnvio = null) {
    if (!textoEnvio.trim() || cargando || esperaCuota > 0) return;

    setCargando(true);
    setError(null);

    try {
      const data = await clienteApi.ejecutarAgente({
        texto: textoEnvio.trim(),
        textoAcumulado: acumuladoEnvio,
      });
      setRespuesta(data);
      if (data.estado_final === "pide_informacion") {
        setTextoAcumulado(data.texto_acumulado_sugerido || textoEnvio.trim());
        setComplemento("");
      } else {
        setTextoAcumulado(null);
        setComplemento("");
      }
    } catch (err) {
      if (err.datos && err.datos.traza) {
        setRespuesta(err.datos);
      }
      if (err.status === 429) {
        const espera = Math.min(Number(err.datos?.espera_sugerida_s) || 5, 15);
        setEsperaCuota(espera);
      }
      setError(err.message || "No se pudo completar la consulta al asistente.");
    } finally {
      setCargando(false);
    }
  }

  function manejarEnvioPrincipal(e) {
    e.preventDefault();
    enviarSolicitud(texto, null);
  }

  function manejarEnvioComplemento(e) {
    e.preventDefault();
    enviarSolicitud(complemento, textoAcumulado);
  }

  function usarEjemplo(ejemploTexto) {
    setTexto(ejemploTexto);
    setTextoAcumulado(null);
    setComplemento("");
    setError(null);
  }

  const verificable = respuesta?.resultado_verificable;
  const traza = respuesta?.traza;
  const infoEstado = ETIQUETAS_ESTADO[respuesta?.estado_final] || {
    texto: respuesta?.estado_final || "Estado",
    clase: "agent-badge-neutral",
  };

  return (
    <div className="agent-layout">
      <Card
        title="Asistente Inteligente de Vacantes (Agente IA)"
        subtitle="Combina Router + Tool Use (modelo real) + ReAct para auditar, clasificar o pedir datos faltantes."
      >
        <div className="agent-examples">
          <span className="agent-examples-label">Ejemplos rápidos:</span>
          <div className="agent-examples-list">
            {EJEMPLOS_AGENTE.map((ej) => (
              <button
                key={ej.id}
                type="button"
                className="btn-example"
                onClick={() => usarEjemplo(ej.texto)}
                disabled={cargando}
              >
                {ej.etiqueta}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={manejarEnvioPrincipal} className="agent-form">
          <label htmlFor="agent-input" className="agent-label">
            Escribe una oferta laboral o consulta sobre JobScope AI
          </label>
          <textarea
            id="agent-input"
            className="textarea-input"
            rows={4}
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            placeholder="Ej.: Se busca conductor de camión tráiler para ruta nacional con carnet C+E..."
            disabled={cargando}
          />

          <div className="agent-actions">
            <span className="agent-char-count">{texto.trim().length} / 5000 caracteres</span>
            <button
              type="submit"
              className="btn-primary"
              disabled={cargando || !texto.trim() || esperaCuota > 0}
            >
              {cargando
                ? "Analizando con el agente..."
                : esperaCuota > 0
                ? `Espera ${esperaCuota}s (cuota)`
                : "Consultar al Agente"}
            </button>
          </div>
        </form>
      </Card>

      {cargando && (
        <Card title="Ejecutando flujo agéntico..." icon="⏳">
          <div className="agent-skeleton-stack">
            <Skeleton height="22px" width="60%" />
            <Skeleton height="16px" width="90%" />
            <Skeleton height="16px" width="75%" />
          </div>
        </Card>
      )}

      {error && !cargando && (
        <AlertError
          mensaje={error}
          onRetry={
            esperaCuota > 0
              ? undefined
              : () =>
                  textoAcumulado && complemento.trim()
                    ? enviarSolicitud(complemento, textoAcumulado)
                    : enviarSolicitud(texto, null)
          }
        />
      )}

      {!cargando && !error && !respuesta && (
        <EmptyState
          icon="🤖"
          title="Listo para asistir"
          description="Elige uno de los ejemplos rápidos arriba o escribe una oferta laboral para ver el enrutamiento, la clasificación real del modelo y la traza de ejecución."
        />
      )}

      {!cargando && respuesta && (
        <Card
          title="Respuesta del Agente"
          icon="🤖"
          action={<span className={`agent-state-badge ${infoEstado.clase}`}>{infoEstado.texto}</span>}
        >
          <p className="agent-message-main">{respuesta.mensaje}</p>

          {respuesta.explicacion && respuesta.explicacion !== respuesta.mensaje && (
            <div className="agent-explanation">{respuesta.explicacion}</div>
          )}

          {respuesta.estado_final === "pide_informacion" && (
            <form onSubmit={manejarEnvioComplemento} className="agent-followup-form">
              <label htmlFor="agent-followup" className="agent-label">
                Completa los detalles del puesto (se sumará al texto anterior):
              </label>
              <input
                id="agent-followup"
                type="text"
                className="agent-input-line"
                value={complemento}
                onChange={(e) => setComplemento(e.target.value)}
                placeholder="Ej.: Para restaurante, atención en barra y servicio de mesas."
                disabled={cargando}
              />
              <div className="agent-actions">
                <span className="agent-char-count">
                  Acumulado: {(textoAcumulado || "").length} chars
                </span>
                <button
                  type="submit"
                  className="btn-primary"
                  disabled={cargando || !complemento.trim() || esperaCuota > 0}
                >
                  Enviar aclaración
                </button>
              </div>
            </form>
          )}

          {verificable?.sector_predicho && (
            <div className="agent-verificable">
              <div className="agent-verificable-header">
                <SectorBadge sectorKey={verificable.sector_predicho} />
                {typeof verificable.probabilidad === "number" && (
                  <span className="agent-prob-pill">
                    Confianza real: {formatoPorcentaje(verificable.probabilidad)}
                  </span>
                )}
              </div>

              {verificable.es_hibrido_o_baja_confianza &&
                verificable.categorias_candidatas?.length >= 2 && (
                  <div className="agent-hybrid-alert">
                    <strong>Puesto híbrido o baja confianza detectada:</strong> el modelo ve señales
                    cercanas entre{" "}
                    <code>{obtenerSectorInfo(verificable.categorias_candidatas[0]).nombre}</code> y{" "}
                    <code>{obtenerSectorInfo(verificable.categorias_candidatas[1]).nombre}</code>.
                  </div>
                )}

              {verificable.probabilidades && (
                <ProbabilityBars probabilidades={verificable.probabilidades} />
              )}

              {verificable.raices_clave?.length > 0 && (
                <div className="agent-tokens-wrap">
                  <span className="agent-label">Raíces NLP consideradas por el modelo:</span>
                  <TokenList items={verificable.raices_clave} />
                </div>
              )}
            </div>
          )}

          {verificable?.metricas && (
            <div className="agent-metrics-box">
              <strong>Métricas oficiales verificadas:</strong>{" "}
              <span>
                Modelo ganador:{" "}
                {verificable.metricas.modelo_ganador ||
                  verificable.metricas.nombre_modelo ||
                  "Regresión Logística"}
              </span>
              {typeof verificable.metricas.f1_macro === "number" && (
                <span> · F1-Macro: {formatoPorcentaje(verificable.metricas.f1_macro)}</span>
              )}
              {typeof verificable.metricas.accuracy === "number" && (
                <span> · Accuracy: {formatoPorcentaje(verificable.metricas.accuracy)}</span>
              )}
            </div>
          )}
        </Card>
      )}

      {traza && (
        <Card
          title="Traza de Ejecución (Observabilidad)"
          icon="🧭"
          action={
            <button
              type="button"
              className="btn-secondary"
              onClick={() => setTrazaAbierta((prev) => !prev)}
            >
              {trazaAbierta ? "Ocultar traza" : "Ver traza"}
            </button>
          }
        >
          <p className="agent-trace-subtitle">
            ID: <code>{traza.id_ejecucion}</code> · Ruta:{" "}
            <strong>{traza.ruta_seleccionada || "sin ruta"}</strong> · Llamadas LLM:{" "}
            <strong>{traza.llamadas_llm}</strong> · {traza.duracion_ms} ms
          </p>
          {trazaAbierta && (
            <div className="agent-trace-scroll">
              <div className="agent-trace-summary">
                <span>
                  <strong>Estado final:</strong> {traza.estado_final}
                </span>
                <span>
                  <strong>Herramientas:</strong>{" "}
                  {traza.herramientas_ejecutadas?.length
                    ? traza.herramientas_ejecutadas.join(", ")
                    : "ninguna"}
                </span>
                <span>
                  <strong>Pasos ReAct usados:</strong> {traza.pasos_usados}
                </span>
              </div>

              {traza.errores?.length > 0 && (
                <div className="agent-trace-errors">
                  <strong>Errores registrados:</strong>
                  <ul>
                    {traza.errores.map((errMsg, idx) => (
                      <li key={idx}>{errMsg}</li>
                    ))}
                  </ul>
                </div>
              )}

              <ol className="agent-trace-steps">
                {traza.pasos.map((paso) => (
                  <li key={paso.numero} className="agent-trace-step">
                    <div className="agent-step-head">
                      <span className="agent-step-type">
                        #{paso.numero} · {paso.tipo}
                      </span>
                      <span className="agent-step-time">{paso.duracion_ms} ms</span>
                    </div>
                    {paso.motivo && <p className="agent-step-motivo">{paso.motivo}</p>}
                    {paso.herramienta && (
                      <p className="agent-step-meta">
                        <strong>Herramienta:</strong> <code>{paso.herramienta}</code>
                      </p>
                    )}
                    {paso.argumentos && (
                      <pre className="agent-step-json">
                        Args: {JSON.stringify(paso.argumentos)}
                      </pre>
                    )}
                    {paso.resultado && (
                      <pre className="agent-step-json">
                        Resultado: {JSON.stringify(paso.resultado)}
                      </pre>
                    )}
                    {paso.error && <p className="agent-step-error">Error: {paso.error}</p>}
                  </li>
                ))}
              </ol>
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
