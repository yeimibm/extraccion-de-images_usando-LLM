"use client";

import { FormEvent, useEffect, useMemo, useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { useSession } from "next-auth/react";

import { type AnalysisJob, API_BASE_URL } from "@/lib/api";
import { authFetch } from "@/lib/auth-fetch";
import { isE2EBypassAuthEnabled } from "@/lib/e2e";

const PIPELINE_STEPS = [
  { id: "uploaded", label: "Archivo recibido", detail: "El archivo se registra y se prepara para analisis." },
  { id: "validating", label: "Validacion", detail: "Se revisan formato, tamano y consistencia inicial." },
  { id: "extracting", label: "Extraccion", detail: "El sistema lee texto, tablas e imagen clinica." },
  { id: "classifying", label: "Clasificacion", detail: "Se confirma si el archivo es un resultado de laboratorio." },
  { id: "analyzing", label: "Analisis con IA", detail: "Se estructuran datos clinicos y se detectan faltantes." },
  { id: "validating_output", label: "Validacion final", detail: "Se valida el contrato y se decide el estado final." },
];

const FINAL_STATES = new Set(["completed", "needs_review", "failed"]);

function getStepState(jobStatus: string | undefined, stepId: string) {
  const currentIndex = PIPELINE_STEPS.findIndex((step) => step.id === jobStatus);
  const stepIndex = PIPELINE_STEPS.findIndex((step) => step.id === stepId);
  if (jobStatus && FINAL_STATES.has(jobStatus) && stepId === "validating_output") {
    return "completed";
  }
  if (currentIndex === -1) {
    return stepIndex === 0 ? "active" : "pending";
  }
  if (stepIndex < currentIndex) return "completed";
  if (stepIndex === currentIndex) return "active";
  return "pending";
}

export default function NewAnalysisPage() {
  const router = useRouter();
  const { data: session, status } = useSession();
  const [pending, startTransition] = useTransition();
  const [sheetOpen, setSheetOpen] = useState(false);
  const [selectedFileName, setSelectedFileName] = useState<string>("Sin archivo seleccionado");
  const [selectedFileType, setSelectedFileType] = useState<string>("Documento clinico");
  const [createdJob, setCreatedJob] = useState<AnalysisJob | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const accessToken = session?.accessToken;
    const jobId = createdJob?.id;
    if (!sheetOpen || !jobId || (!accessToken && !isE2EBypassAuthEnabled)) return;

    const load = () =>
      authFetch<AnalysisJob>(`/analyses/${jobId}`, accessToken ?? "")
        .then((job) => setCreatedJob(job))
        .catch(() => undefined);

    load();
    const interval = window.setInterval(load, 1800);
    return () => window.clearInterval(interval);
  }, [createdJob?.id, session?.accessToken, sheetOpen]);

  useEffect(() => {
    if (!createdJob || !FINAL_STATES.has(createdJob.status)) return;
    const timeout = window.setTimeout(() => {
      startTransition(() => router.push(`/analyses/${createdJob.id}`));
    }, 2200);
    return () => window.clearTimeout(timeout);
  }, [createdJob, router, startTransition]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    const form = event.currentTarget;
    const input = form.elements.namedItem("file") as HTMLInputElement | null;
    const file = input?.files?.[0];
    if (!file) {
      setError("Selecciona un archivo antes de comenzar.");
      return;
    }

    setSelectedFileName(file.name);
    setSelectedFileType(file.type || "Documento clinico");
    setSheetOpen(true);

    const formData = new FormData(form);
    try {
      const response = await fetch(`${API_BASE_URL}/analyses`, {
        method: "POST",
        body: formData,
        headers: {
          Authorization: `Bearer ${session?.accessToken ?? ""}`,
        },
      });
      if (!response.ok) throw new Error("No se pudo crear el analisis.");
      const job = (await response.json()) as AnalysisJob;
      setCreatedJob(job);
    } catch (submissionError) {
      setError(submissionError instanceof Error ? submissionError.message : "Error inesperado.");
      setSheetOpen(false);
    }
  }

  const currentStageLabel = createdJob ? PIPELINE_STEPS.find((step) => step.id === createdJob.status)?.label : null;
  const finalMessage = useMemo(() => {
    if (!createdJob) return null;
    if (createdJob.status === "completed") return "Analisis finalizado. Abriendo el resultado estructurado...";
    if (createdJob.status === "needs_review") return "El documento necesita revision. Abriendo el espacio de aclaraciones...";
    if (createdJob.status === "failed") return "El analisis termino con error controlado. Abriremos el detalle para revisarlo.";
    return null;
  }, [createdJob]);

  if (status === "loading") {
    return (
      <section className="panel">
        <h1>Cargando sesion...</h1>
      </section>
    );
  }

  return (
    <>
      <div className="analysis-upload-layout">
        <section className="panel upload-stage">
          <div className="eyebrow">Nuevo analisis</div>
          <h1>Subir documento clinico</h1>
          <p className="lead">
            Carga el archivo y deja que el sistema vaya leyendo el documento, clasificando su tipo
            y preparando el resultado estructurado en segundo plano.
          </p>

          <form onSubmit={handleSubmit} className="upload-card">
            <div className="upload upload-dropzone">
              <div className="stack">
                <strong>{selectedFileName}</strong>
                <p className="muted">Formatos admitidos: PDF, JPG, JPEG y PNG.</p>
                <input
                  name="file"
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png"
                  required
                  onChange={(event) => {
                    const file = event.target.files?.[0];
                    setSelectedFileName(file?.name ?? "Sin archivo seleccionado");
                    setSelectedFileType(file?.type || "Documento clinico");
                  }}
                />
              </div>
            </div>
            <div className="upload-meta-grid">
              <div className="card mini-card">
                <span className="eyebrow">Archivo</span>
                <strong>{selectedFileName}</strong>
              </div>
              <div className="card mini-card">
                <span className="eyebrow">Tipo</span>
                <strong>{selectedFileType}</strong>
              </div>
            </div>
            <div className="hero-actions">
              <button type="submit" disabled={pending}>
                {pending ? "Preparando..." : "Analizar ahora"}
              </button>
            </div>
            {error && <p className="danger">{error}</p>}
          </form>
        </section>

        <section className="panel pipeline-preview">
          <div className="eyebrow">Experiencia</div>
          <h2>Tu analisis se abre como una sala de seguimiento clara.</h2>
          <p className="muted">
            Cuando pulses analizar, aparecerá un panel deslizante con el avance real del pipeline y
            el sistema te llevará al resultado apenas esté listo.
          </p>
          <div className="pipeline-preview-stack">
            {PIPELINE_STEPS.map((step, index) => (
              <div key={step.id} className={`pipeline-tile ${index === 2 ? "featured" : ""}`}>
                <span className="pipeline-index">{String(index + 1).padStart(2, "0")}</span>
                <div>
                  <strong>{step.label}</strong>
                  <p className="muted">{step.detail}</p>
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>

      <div className={`sheet-backdrop ${sheetOpen ? "visible" : ""}`} onClick={() => setSheetOpen(false)} />
      <aside className={`progress-sheet ${sheetOpen ? "open" : ""}`} aria-hidden={!sheetOpen}>
        <div className="progress-sheet-header">
          <div>
            <span className="eyebrow">Analisis en curso</span>
            <h2>{selectedFileName}</h2>
          </div>
          <button type="button" className="button secondary" onClick={() => setSheetOpen(false)}>
            Ocultar
          </button>
        </div>

        <div className="progress-sheet-body">
          <div className="card progress-summary">
            <div className="stack">
              <span className="muted">Estado actual del documento</span>
              <strong>{currentStageLabel ?? "Preparando job..."}</strong>
              <p className="muted">
                {createdJob ? STATUS_COPY[createdJob.status] ?? "Procesando documento..." : "Registrando archivo..."}
              </p>
            </div>
            {createdJob && (
              <div className={`status ${createdJob.status === "needs_review" ? "neutral" : ""}`}>
                {createdJob.status}
              </div>
            )}
          </div>

          <div className="progress-track">
            {PIPELINE_STEPS.map((step) => {
              const state = getStepState(createdJob?.status, step.id);
              return (
                <div key={step.id} className={`progress-step progress-step-${state}`}>
                  <div className="progress-bullet" />
                  <div className="progress-copy">
                    <strong>{step.label}</strong>
                    <p>{step.detail}</p>
                  </div>
                </div>
              );
            })}
          </div>

          {finalMessage && (
            <div className="card progress-complete-card">
              <strong>{finalMessage}</strong>
              <button
                type="button"
                onClick={() => createdJob && router.push(`/analyses/${createdJob.id}`)}
              >
                Abrir resultado
              </button>
            </div>
          )}
        </div>
      </aside>
    </>
  );
}

const STATUS_COPY: Record<string, string> = {
  uploaded: "El archivo ya fue recibido por la API y se agrego a la cola de trabajo.",
  validating: "Estamos revisando formato, MIME, tamano y consistencia de entrada.",
  extracting: "El motor multimodal esta leyendo texto, tablas y zonas visuales del documento.",
  classifying: "Se esta confirmando si corresponde a un resultado de laboratorio.",
  analyzing: "La IA estructura los datos, valida rangos y detecta faltantes.",
  validating_output: "Se esta validando el JSON final y aplicando reglas de negocio.",
  completed: "El resultado quedo listo para consulta.",
  needs_review: "Se detectaron ambiguedades y preparé algunas preguntas para afinar el resultado contigo.",
  failed: "Hubo un error controlado y el detalle mostrara la causa.",
};
