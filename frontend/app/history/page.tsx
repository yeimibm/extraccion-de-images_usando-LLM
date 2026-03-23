"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useSession } from "next-auth/react";

import { type AnalysisJob } from "@/lib/api";
import { authFetch } from "@/lib/auth-fetch";
import { isE2EBypassAuthEnabled } from "@/lib/e2e";

export default function HistoryPage() {
  const [jobs, setJobs] = useState<AnalysisJob[]>([]);
  const { data: session, status } = useSession();

  useEffect(() => {
    const accessToken = session?.accessToken;
    if (!accessToken && !isE2EBypassAuthEnabled) return;
    authFetch<AnalysisJob[]>("/analyses", accessToken ?? "").then(setJobs).catch(() => setJobs([]));
  }, [session?.accessToken]);

  if (status === "loading") {
    return <section className="panel"><h1>Cargando sesion...</h1></section>;
  }

  return (
    <div className="page-stack">
      <section className="panel section-hero">
        <div className="section-hero-copy">
          <span className="eyebrow">Historial clinico</span>
          <h1>Analisis registrados</h1>
          <p className="lead">
            Revisa el archivo procesado, el estado final y el acceso directo al detalle de cada
            análisis en una vista más ordenada y limpia.
          </p>
        </div>
      </section>

      <section className="panel table-page-panel">
        <div className="section-head">
          <div>
            <span className="eyebrow">Vista tabular</span>
            <h2>Registro completo</h2>
          </div>
          <p className="muted">Consulta rápida de archivo, estado, fecha y ruta de detalle.</p>
        </div>

        <div className="table-shell">
          <table className="table">
            <thead>
              <tr>
                <th>Archivo</th>
                <th>Estado</th>
                <th>Fecha</th>
                <th>Resultado</th>
                <th>Detalle</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((job) => (
                <tr key={job.id}>
                  <td>{job.filename}</td>
                  <td>
                    <span className={`status ${job.status === "needs_review" ? "neutral" : ""}`}>
                      {job.status}
                    </span>
                  </td>
                  <td>{new Date(job.created_at).toLocaleString()}</td>
                  <td>{job.output?.status ?? "en proceso"}</td>
                  <td>
                    <Link href={`/analyses/${job.id}`} className="accent-aqua">
                      Abrir detalle
                    </Link>
                  </td>
                </tr>
              ))}
              {jobs.length === 0 && (
                <tr>
                  <td colSpan={5} className="muted">No hay analisis todavia.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
