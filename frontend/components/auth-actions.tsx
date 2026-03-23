"use client";

import Link from "next/link";
import { signIn, signOut, useSession } from "next-auth/react";

export function AuthActions() {
  const { data: session, status } = useSession();

  async function handleLogout() {
    const keycloakBaseUrl = process.env.NEXT_PUBLIC_KEYCLOAK_URL ?? "http://localhost:8080";
    const realm = process.env.NEXT_PUBLIC_KEYCLOAK_REALM ?? "laboratorio";
    const postLogoutRedirectUri = typeof window !== "undefined" ? window.location.origin : "http://localhost:3000";
    const idTokenHint = session?.idToken;

    await signOut({ redirect: false });

    const logoutUrl = new URL(
      `${keycloakBaseUrl}/realms/${realm}/protocol/openid-connect/logout`,
    );
    logoutUrl.searchParams.set("post_logout_redirect_uri", postLogoutRedirectUri);
    if (idTokenHint) {
      logoutUrl.searchParams.set("id_token_hint", idTokenHint);
    }

    window.location.href = logoutUrl.toString();
  }

  if (status === "loading") {
    return <span className="muted">Verificando acceso...</span>;
  }

  if (!session) {
    return (
      <div className="nav auth-banner">
        <span className="muted">Sesion no iniciada.</span>
        <Link href="/login" className="button secondary">Ir a login</Link>
      </div>
    );
  }

  return (
    <div className="nav auth-banner">
      <span className="muted">
        Sesion activa: {session.user?.name ?? "Usuario"} | {session.user?.roles?.join(", ") || "sin roles"}
      </span>
      <Link href="/dashboard" className="button secondary">Panel</Link>
      <button type="button" onClick={handleLogout}>Salir</button>
    </div>
  );
}
