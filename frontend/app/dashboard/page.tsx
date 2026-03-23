"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useSession } from "next-auth/react";

import { type AnalysisJob } from "@/lib/api";
import { authFetch } from "@/lib/auth-fetch";
import { isE2EBypassAuthEnabled } from "@/lib/e2e";

export default function DashboardPage() {
  const [jobs, setJobs] = useState<AnalysisJob[]>([]);
  const { data: session, status } = useSession();

  useEffect(() => {
    const accessToken = session?.accessToken;
    if (!accessToken && !isE2EBypassAuthEnabled) return;
    authFetch<AnalysisJob[]>("/analyses", accessToken ?? "").then(setJobs).catch(() => setJobs([]));
  }, [session?.accessToken]);

  const metrics = useMemo(() => {
    const reviewCount = jobs.filter((job) => job.status === "needs_review").length;
    const completedCount = jobs.filter((job) => job.status === "completed").length;
    const recentCount = jobs.filter((job) => {
      const created = new Date(job.created_at).getTime();
      return Date.now() - created < 1000 * 60 * 60 * 24;
    }).length;
    return { reviewCount, completedCount, recentCount };
  }, [jobs]);

  if (status === "loading") {
    return <section className="panel"><h1>Cargando sesion...</h1></section>;
  }

  return (
    <div className="page-stack">
      <section className="panel section-hero">
        <div className="section-hero-copy">
          <span className="eyebrow">Centro operativo</span>
          <h1>Dashboard del laboratorio</h1>
          <p className="lead">
            Supervisa el volumen de análisis, detecta revisiones pendientes y entra rápidamente a
            los documentos que necesitan contexto adicional.
          </p>
        </div>
        <div className="hero-actions">
          <Link href="/analyses/new" className="button">Nuevo analisis</Link>
          <Link href="/history" className="button secondary">Ver historial completo</Link>
        </div>
      </section>

      <section className="dashboard-shell">
        <div className="metric-grid">
          <article className="panel metric-card">
            <span className="eyebrow">Total</span>
            <strong className="metric-value">{jobs.length}</strong>
            <p className="muted">Documentos registrados en esta sesion de trabajo.</p>
          </article>
          <article className="panel metric-card">
            <span className="eyebrow">Requieren revision</span>
            <strong className="metric-value accent-purple">{metrics.reviewCount}</strong>
            <p className="muted">Casos con datos faltantes o preguntas de aclaracion.</p>
          </article>
          <article className="panel metric-card">
            <span className="eyebrow">Completados</span>
            <strong className="metric-value accent-green">{metrics.completedCount}</strong>
            <p className="muted">Resultados estructurados y listos para consulta.</p>
          </article>
          <article className="panel metric-card">
            <span className="eyebrow">Ultimas 24h</span>
            <strong className="metric-value accent-aqua">{metrics.recentCount}</strong>
            <p className="muted">Actividad reciente para seguimiento operativo.</p>
          </article>
        </div>

        <section className="panel activity-panel">
          <div className="section-head">
            <div>
              <span className="eyebrow">Actividad reciente</span>
              <h2>Ultimos analisis</h2>
            </div>
            <p className="muted">Acceso rapido a los casos que acaban de entrar al sistema.</p>
          </div>

          <div className="activity-list">
            {jobs.map((job) => (
              <article key={job.id} className="activity-card">
                <div className="activity-card-head">
                  <div className={`status ${job.status === "needs_review" ? "neutral" : ""}`}>{job.status}</div>
                  <span className="muted">{new Date(job.created_at).toLocaleString()}</span>
                </div>
                <h3>{job.filename}</h3>
                <p className="muted">
                  {job.output?.summary ?? "El documento sigue en proceso o aun no tiene resumen generado."}
                </p>
                <div className="hero-actions">
                  <Link href={`/analyses/${job.id}`} className="button secondary">Ver detalle</Link>
                </div>
              </article>
            ))}
            {jobs.length === 0 && <div className="card muted">Todavia no hay jobs registrados.</div>}
          </div>
        </section>
      </section>
    </div>
  );
}
