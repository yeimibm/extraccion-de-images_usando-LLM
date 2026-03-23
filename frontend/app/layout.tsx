import "./globals.css";
import Link from "next/link";
import type { ReactNode } from "react";

import { auth } from "@/auth";
import { Providers } from "@/app/providers";
import { AuthActions } from "@/components/auth-actions";

export const metadata = {
  title: "Laboratorio Clinico AI",
  description: "Analisis agentic de documentos clinicos",
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  const session = await auth();

  return (
    <html lang="es">
      <body>
        <Providers session={session}>
          <main>
            <div className="shell">
              <div className="nav-shell">
                <div className="nav">
                  <Link href="/" className="button secondary">Inicio</Link>
                  <Link href="/login" className="button secondary">Login</Link>
                  <Link href="/dashboard" className="button secondary">Dashboard</Link>
                  <Link href="/analyses/new" className="button secondary">Nuevo analisis</Link>
                  <Link href="/history" className="button secondary">Historial</Link>
                </div>
                <span className="eyebrow">Clinical AI Workspace</span>
              </div>
              <div style={{ marginBottom: 20 }}>
                <AuthActions />
              </div>
              {children}
            </div>
          </main>
        </Providers>
      </body>
    </html>
  );
}
