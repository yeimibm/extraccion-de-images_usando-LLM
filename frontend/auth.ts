import NextAuth from "next-auth";
import Keycloak from "next-auth/providers/keycloak";

function decodeJwtPayload(token: string): Record<string, unknown> {
  const [, payload = ""] = token.split(".");
  const decoded = Buffer.from(payload, "base64url").toString("utf-8");
  return JSON.parse(decoded) as Record<string, unknown>;
}

export const { handlers, signIn, signOut, auth } = NextAuth({
  secret: process.env.AUTH_SECRET,
  trustHost: process.env.AUTH_TRUST_HOST === "true",
  debug: true,
  session: { strategy: "jwt" },
  providers: [
    (() => {
      const realm = process.env.NEXT_PUBLIC_KEYCLOAK_REALM;
      const publicBaseUrl = process.env.NEXT_PUBLIC_KEYCLOAK_URL;
      const internalBaseUrl = process.env.KEYCLOAK_INTERNAL_URL ?? publicBaseUrl;
      const publicRealmUrl = `${publicBaseUrl}/realms/${realm}`;
      const internalRealmUrl = `${internalBaseUrl}/realms/${realm}`;

      return Keycloak({
        issuer: publicRealmUrl,
        wellKnown: `${internalRealmUrl}/.well-known/openid-configuration`,
        authorization: {
          url: `${publicRealmUrl}/protocol/openid-connect/auth`,
          params: { scope: "openid profile email" },
        },
        token: {
          url: `${internalRealmUrl}/protocol/openid-connect/token`,
        },
        userinfo: {
          url: `${internalRealmUrl}/protocol/openid-connect/userinfo`,
        },
        clientId: process.env.NEXT_PUBLIC_KEYCLOAK_CLIENT_ID,
        clientSecret: process.env.KEYCLOAK_CLIENT_SECRET,
      });
    })(),
  ],
  pages: {
    signIn: "/login",
  },
  callbacks: {
    async jwt({ token, account }) {
      if (account?.access_token) {
        token.accessToken = account.access_token;
        token.idToken = account.id_token;

        try {
          const payload = decodeJwtPayload(account.access_token);
          const realmAccess = (payload.realm_access as { roles?: string[] } | undefined)?.roles ?? [];
          token.roles = realmAccess;
        } catch {
          token.roles = [];
        }
      }
      return token;
    },
    async session({ session, token }) {
      session.accessToken = typeof token.accessToken === "string" ? token.accessToken : undefined;
      session.idToken = typeof token.idToken === "string" ? token.idToken : undefined;
      session.user.roles = Array.isArray(token.roles) ? (token.roles as string[]) : [];
      return session;
    },
    authorized({ auth, request }) {
      if (
        process.env.NODE_ENV !== "production" &&
        request.headers.get("x-e2e-bypass-auth") === "1"
      ) {
        return true;
      }

      const pathname = request.nextUrl.pathname;
      const protectedRoute =
        pathname.startsWith("/dashboard") ||
        pathname.startsWith("/history") ||
        pathname.startsWith("/analyses");

      if (!protectedRoute) {
        return true;
      }
      return !!auth;
    },
  },
});
