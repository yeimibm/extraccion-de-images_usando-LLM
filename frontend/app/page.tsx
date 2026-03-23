import Link from "next/link";

export default function HomePage() {
  return (
    <div className="page-stack">
      <section className="hero hero-bright">
        <div className="headline">
          <div className="eyebrow">Plataforma multimodal para laboratorio</div>
          <h1 className="title">Analisis clinico claro, trazable y validado.</h1>
          <p className="lead">
            La plataforma integra extracción documental, razonamiento multimodal, validación
            estructurada y aclaraciones guiadas en una experiencia más limpia para el equipo del
            laboratorio.
          </p>
        </div>
        <div className="hero-actions">
          <Link href="/analyses/new" className="button">Subir documento</Link>
          <Link href="/dashboard" className="button ghost">Abrir dashboard</Link>
          <Link href="/history" className="button secondary">Ver historial</Link>
        </div>
      </section>

      <section className="feature-grid">
        <article className="panel soft-feature-card">
          <span className="eyebrow">Seguridad</span>
          <h2>Keycloak, JWT y roles</h2>
          <p className="muted">
            Acceso institucional con control por roles para administración, análisis y consulta.
          </p>
        </article>
        <article className="panel soft-feature-card">
          <span className="eyebrow">Orquestacion</span>
          <h2>Supervisor con tools y reglas</h2>
          <p className="muted">
            El backend decide si continuar, pedir aclaración o marcar error con trazabilidad.
          </p>
        </article>
        <article className="panel soft-feature-card">
          <span className="eyebrow">Contrato</span>
          <h2>Salida validada</h2>
          <p className="muted">
            La UI consume respuestas consistentes con advertencias y preguntas claras cuando faltan datos.
          </p>
        </article>
      </section>

      <section className="metric-grid">
        <article className="panel metric-card">
          <span className="eyebrow">Entrada</span>
          <span className="metric-value accent-aqua">PDF + Imagen</span>
          <span className="muted">Procesamiento unificado para archivos legibles y documentos escaneados.</span>
        </article>
        <article className="panel metric-card">
          <span className="eyebrow">Decision</span>
          <span className="metric-value accent-green">success / review / error</span>
          <span className="muted">El sistema clasifica, valida y decide con reglas visibles.</span>
        </article>
        <article className="panel metric-card">
          <span className="eyebrow">Trazabilidad</span>
          <span className="metric-value accent-purple">tool_trace</span>
          <span className="muted">Cada etapa queda disponible para auditoria y soporte operativo.</span>
        </article>
      </section>
    </div>
  );
}
