import { redirect } from "next/navigation";

import { auth, signIn } from "@/auth";

export default async function LoginPage() {
  const keycloakUrl = process.env.NEXT_PUBLIC_KEYCLOAK_URL ?? "http://localhost:8080";
  const realm = process.env.NEXT_PUBLIC_KEYCLOAK_REALM ?? "laboratorio";
  const session = await auth();

  if (session) {
    redirect("/dashboard");
  }

  return (
    <section className="login-shell">
      <div className="login-intro panel">
        <span className="eyebrow">Acceso seguro</span>
        <h1 className="title">Ingresa al espacio de analisis clinico.</h1>
        <p className="lead">
          Esta plataforma organiza la lectura multimodal, la validación del contrato y la revisión
          de aclaraciones en una experiencia clara para el laboratorio.
        </p>

        <div className="login-feature-grid">
          <article className="card soft-feature-card">
            <span className="eyebrow">Seguridad</span>
            <h3>Sesion centralizada</h3>
            <p className="muted">Keycloak gestiona identidad, roles y acceso a rutas sensibles.</p>
          </article>
          <article className="card soft-feature-card">
            <span className="eyebrow">Seguimiento</span>
            <h3>Proceso visible</h3>
            <p className="muted">Cada analisis muestra pipeline, advertencias y salida estructurada.</p>
          </article>
          <article className="card soft-feature-card">
            <span className="eyebrow">Revision</span>
            <h3>Aclaraciones guiadas</h3>
            <p className="muted">El sistema pregunta lo justo para afinar documentos ambiguos.</p>
          </article>
        </div>
      </div>

      <div className="login-access panel">
        <span className="eyebrow">Tu cuenta</span>
        <h2>Continua con tu acceso institucional</h2>
        <p className="muted">
          Entrarás con OIDC contra Keycloak. Después podrás subir documentos, revisar estado y
          responder aclaraciones desde la misma aplicación.
        </p>

        <div className="card login-card login-card-bright">
          <div className="login-meta-grid">
            <div className="login-meta">
              <span className="muted">Servidor</span>
              <strong>{keycloakUrl}</strong>
            </div>
            <div className="login-meta">
              <span className="muted">Realm</span>
              <strong>{realm}</strong>
            </div>
          </div>

          <div className="divider" />

          <form
            action={async () => {
              "use server";
              await signIn("keycloak", { redirectTo: "/dashboard" });
            }}
          >
            <button type="submit">Ingresar ahora</button>
          </form>
        </div>
      </div>
    </section>
  );
}
