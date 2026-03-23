"use client";

import { FormEvent, useEffect, useMemo, useState, useTransition } from "react";
import { useParams } from "next/navigation";
import { useSession } from "next-auth/react";

import { type AnalysisJob } from "@/lib/api";
import { authFetch } from "@/lib/auth-fetch";
import { isE2EBypassAuthEnabled } from "@/lib/e2e";

const STATUS_LABELS: Record<string, string> = {
  uploaded: "Archivo recibido",
  validating: "Validando archivo",
  extracting: "Extrayendo contenido",
  classifying: "Clasificando documento",
  analyzing: "Analizando con IA",
  validating_output: "Validando salida",
  completed: "Completado",
  needs_review: "Requiere revision",
  failed: "Fallido",
};

const STAGE_ORDER = ["uploaded", "validating", "extracting", "classifying", "analyzing", "validating_output"];

export default function AnalysisDetailPage() {
  const params = useParams<{ id: string }>();
  const { data: session, status } = useSession();
  const [job, setJob] = useState<AnalysisJob | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [questionIndex, setQuestionIndex] = useState(0);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isSubmitting, startTransition] = useTransition();
  const jobId = params.id;

  useEffect(() => {
    const accessToken = session?.accessToken;
    if (!jobId || (!accessToken && !isE2EBypassAuthEnabled)) return;
    const load = () =>
      authFetch<AnalysisJob>(`/analyses/${jobId}`, accessToken ?? "")
        .then(setJob)
        .catch(() => setJob(null));
    load();
    const interval = window.setInterval(load, 2500);
    return () => window.clearInterval(interval);
  }, [jobId, session?.accessToken]);

  useEffect(() => {
    if (!job?.output?.clarifying_questions?.length) return;
    const seeded = Object.fromEntries(
      job.output.clarifying_questions.map((question) => {
        const existing = job.clarification_responses?.find((item) => item.question === question)?.answer ?? "";
        return [question, existing];
      }),
    );
    setAnswers((current) => {
      const merged = { ...seeded, ...current };
      for (const question of job.output?.clarifying_questions ?? []) {
        if (!(question in merged)) {
          merged[question] = seeded[question] ?? "";
        }
      }
      return merged;
    });
  }, [job?.id, job?.output?.clarifying_questions, job?.clarification_responses]);

  const output = job?.output;
  const summaryRows = useMemo(() => {
    if (!output) return [];
    return [
      { label: "Paciente", value: output.extracted_data.patient_name ?? "No confirmado" },
      { label: "Fecha", value: output.extracted_data.exam_date ?? "No confirmada" },
      { label: "Laboratorio", value: output.extracted_data.laboratory_name ?? "No identificado" },
      { label: "Examen", value: output.extracted_data.exam_name ?? "No identificado" },
    ];
  }, [output]);

  const outlierValues = output?.extracted_data.reported_values.filter((item) => item.out_of_range) ?? [];
  const currentQuestion = output?.clarifying_questions[questionIndex] ?? null;

  async function handleClarificationsSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!jobId) return;
    setSubmitError(null);

    const payload = {
      answers: Object.entries(answers).map(([question, answer]) => ({ question, answer })),
    };

    startTransition(async () => {
      try {
        const updated = await authFetch<AnalysisJob>(`/analyses/${jobId}/clarifications`, session?.accessToken ?? "", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        setJob(updated);
      } catch (error) {
        setSubmitError(error instanceof Error ? error.message : "No se pudieron enviar las aclaraciones.");
      }
    });
  }

  if (status === "loading" || !job) {
    return (
      <section className="panel">
        <h1>Cargando analisis...</h1>
      </section>
    );
  }

  if (!output) {
    return (
      <section className="panel processing-shell">
        <div className="processing-header">
          <div>
            <span className="eyebrow">Detalle del analisis</span>
            <h1>{job.filename}</h1>
            <p className="muted">El documento sigue avanzando por el pipeline. Actualizaremos esta vista automaticamente.</p>
          </div>
          <div className={`status ${job.status === "needs_review" ? "neutral" : ""}`}>
            {STATUS_LABELS[job.status] ?? job.status}
          </div>
        </div>
        <div className="processing-rail">
          {STAGE_ORDER.map((stageId, index) => {
            const stageIndex = STAGE_ORDER.indexOf(job.status);
            const state = index < stageIndex ? "completed" : index === stageIndex ? "active" : "pending";
            return (
              <div key={stageId} className={`processing-step ${state}`}>
                <div className="processing-step-number">{String(index + 1).padStart(2, "0")}</div>
                <div>
                  <strong>{STATUS_LABELS[stageId]}</strong>
                  <p className="muted">{stageId}</p>
                </div>
              </div>
            );
          })}
        </div>
      </section>
    );
  }

  return (
    <div className="analysis-detail-shell">
      <section className="panel analysis-hero-panel">
        <div className="analysis-hero-head">
          <div>
            <span className="eyebrow">Resultado estructurado</span>
            <h1>{output.summary}</h1>
            <p className="lead">
              El sistema consolidó los datos visibles del documento, evaluó consistencia y preparó
              una salida validada para revisión clínica.
            </p>
          </div>
          <div className="analysis-hero-statuses">
            <span className={`status ${output.status === "needs_review" ? "neutral" : ""}`}>{output.status}</span>
            <span className="status neutral">Confianza {output.extracted_data.confidence.toFixed(2)}</span>
            <span className="status neutral">{output.document_type}</span>
          </div>
        </div>

        <div className="analysis-summary-grid">
          {summaryRows.map((row) => (
            <article key={row.label} className="analysis-summary-card">
              <span className="muted">{row.label}</span>
              <strong>{row.value}</strong>
            </article>
          ))}
        </div>
      </section>

      <div className="analysis-content-grid">
        <section className="panel results-panel">
          <div className="section-head">
            <div>
              <span className="eyebrow">Valores clinicos</span>
              <h2>Datos extraidos</h2>
            </div>
            <p className="muted">Vista compacta de parametros, unidades, rangos e interpretacion.</p>
          </div>

          {outlierValues.length > 0 && (
            <div className="outlier-strip">
              {outlierValues.map((item) => (
                <div key={`${item.parameter}-${item.value}`} className="outlier-card">
                  <span className="muted">{item.parameter}</span>
                  <strong>{item.value} {item.unit ?? ""}</strong>
                  <span className="warning">{item.interpretation}</span>
                </div>
              ))}
            </div>
          )}

          <div className="table-shell">
            <table className="table">
              <thead>
                <tr>
                  <th>Parametro</th>
                  <th>Valor</th>
                  <th>Rango</th>
                  <th>Interpretacion</th>
                </tr>
              </thead>
              <tbody>
                {output.extracted_data.reported_values.map((item) => (
                  <tr key={`${item.parameter}-${item.value}`}>
                    <td>{item.parameter}</td>
                    <td>
                      {item.value} {item.unit ?? ""}
                    </td>
                    <td>{item.reference_range ?? "N/D"}</td>
                    <td className={item.out_of_range ? "warning" : ""}>{item.interpretation}</td>
                  </tr>
                ))}
                {output.extracted_data.reported_values.length === 0 && (
                  <tr>
                    <td colSpan={4} className="muted">
                      No se detectaron valores estructurados.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <div className="observations-grid">
            <article className="card">
              <span className="eyebrow">Observaciones</span>
              <ul className="list compact-list">
                {output.extracted_data.observations.map((item) => (
                  <li key={item}>{item}</li>
                ))}
                {output.extracted_data.observations.length === 0 && <li className="muted">Sin observaciones adicionales.</li>}
              </ul>
            </article>
            <article className="card">
              <span className="eyebrow">Texto util</span>
              <p className="raw-excerpt">{output.extracted_data.raw_text_excerpt || "No disponible."}</p>
            </article>
          </div>
        </section>

        <aside className="analysis-side-column">
          <section className="panel side-panel">
            <div className="section-head">
              <div>
                <span className="eyebrow">Advertencias</span>
                <h2>Revision y contexto</h2>
              </div>
            </div>
            <ul className="list">
              {output.warnings.map((warning) => (
                <li key={warning} className="card warning-card">
                  {warning}
                </li>
              ))}
              {output.warnings.length === 0 && <li className="card muted">Sin advertencias.</li>}
            </ul>
          </section>

          <section className="panel side-panel">
            <div className="section-head">
              <div>
                <span className="eyebrow">Trazabilidad</span>
                <h2>Pipeline ejecutado</h2>
              </div>
            </div>
            <div className="tool-trace-grid">
              {output.tool_trace.map((item) => (
                <article key={`${item.tool}-${item.reason}`} className="tool-trace-card">
                  <div className="tool-trace-head">
                    <strong>{item.tool}</strong>
                    <span className={`status ${item.success ? "" : "neutral"}`}>{item.success ? "ok" : "check"}</span>
                  </div>
                  <p className="muted">{item.reason}</p>
                </article>
              ))}
            </div>
          </section>

          <section className="panel side-panel">
            <div className="section-head">
              <div>
                <span className="eyebrow">Aclaraciones</span>
                <h2>Asistente de revision</h2>
              </div>
              {output.needs_clarification && output.clarifying_questions.length > 0 && (
                <span className="muted">
                  Pregunta {questionIndex + 1} de {output.clarifying_questions.length}
                </span>
              )}
            </div>

            {!output.needs_clarification && (
              <div className="card muted">No hacen falta aclaraciones para este resultado.</div>
            )}

            {output.needs_clarification && currentQuestion && (
              <form onSubmit={handleClarificationsSubmit} className="clarification-wizard">
                <p className="conversation-intro">
                  Te acompaño paso a paso para cerrar los datos que faltan. Responde una pregunta a la vez
                  y al final volveré a procesar el documento con tus aclaraciones.
                </p>

                <div className="clarification-progress">
                  {output.clarifying_questions.map((question, index) => (
                    <button
                      key={question}
                      type="button"
                      className={`clarification-dot ${index === questionIndex ? "active" : ""} ${answers[question]?.trim() ? "answered" : ""}`}
                      onClick={() => setQuestionIndex(index)}
                      aria-label={`Ir a la pregunta ${index + 1}`}
                    />
                  ))}
                </div>

                <article className="card clarification-card">
                  <span className="eyebrow">Asistente clinico</span>
                  <div className="assistant-bubble">
                    <strong>Necesito confirmar esto contigo:</strong>
                    <p style={{ margin: '8px 0 0 0' }}>{currentQuestion}</p>
                  </div>
                  {answers[currentQuestion]?.trim() && (
                    <div className="user-bubble">
                      <strong>Tu respuesta actual</strong>
                      <p style={{ margin: '8px 0 0 0' }}>{answers[currentQuestion]}</p>
                    </div>
                  )}
                  <textarea
                    value={answers[currentQuestion] ?? ""}
                    onChange={(event) =>
                      setAnswers((current) => ({ ...current, [currentQuestion]: event.target.value }))
                    }
                    rows={5}
                    placeholder="Escribe tu respuesta con el mayor detalle posible..."
                  />
                </article>

                <div className="clarification-actions">
                  <button
                    type="button"
                    className="button secondary"
                    onClick={() => setQuestionIndex((current) => Math.max(0, current - 1))}
                    disabled={questionIndex === 0}
                  >
                    Anterior
                  </button>
                  {questionIndex < output.clarifying_questions.length - 1 ? (
                    <button
                      type="button"
                      className="button ghost"
                      onClick={() =>
                        setQuestionIndex((current) => Math.min(output.clarifying_questions.length - 1, current + 1))
                      }
                    >
                      Siguiente pregunta
                    </button>
                  ) : (
                    <button type="submit" disabled={isSubmitting}>
                      {isSubmitting ? "Reprocesando..." : "Enviar aclaraciones"}
                    </button>
                  )}
                </div>

                <div className="clarification-answer-list">
                  {output.clarifying_questions.map((question, index) => (
                    <div key={question} className={`answer-chip ${answers[question]?.trim() ? "done" : ""}`}>
                      <span>{index + 1}</span>
                      <p>{answers[question]?.trim() ? "Respuesta lista" : "Pendiente"}</p>
                    </div>
                  ))}
                </div>

                {submitError && <p className="danger">{submitError}</p>}
              </form>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}
