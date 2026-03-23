import { expect, test } from "@playwright/test";

test("home page shows product positioning and primary actions", async ({ page }) => {
  await page.goto("/");

  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "Analisis clinico con criterio agentic y salida validada.",
  );
  await expect(page.getByRole("link", { name: "Subir documento" })).toBeVisible();
  await expect(page.getByText("tool_trace")).toBeVisible();
});

test("protected dashboard redirects unauthenticated users to login", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login/);
  await expect(page.locator("form").getByRole("button", { name: "Ingresar con Keycloak" })).toBeVisible();
});
