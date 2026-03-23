import { expect, test } from "@playwright/test";

test("upload flow works with mocked backend and reaches detail view", async ({ page }) => {
  await page.context().setExtraHTTPHeaders({ "x-e2e-bypass-auth": "1" });

  await page.route("**/api/v1/analyses", async (route) => {
    if (route.request().method() === "POST") {
      await route.fulfill({
        status: 202,
        contentType: "application/json",
        body: JSON.stringify({
          id: "123e4567-e89b-12d3-a456-426614174000",
          filename: "resultado.pdf",
          mime_type: "application/pdf",
          status: "uploaded",
          created_at: "2026-03-22T18:00:00Z",
          updated_at: "2026-03-22T18:00:00Z",
          warnings: [],
          output: null,
        }),
      });
      return;
    }

    await route.continue();
  });

  await page.route("**/api/v1/analyses/123e4567-e89b-12d3-a456-426614174000", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        id: "123e4567-e89b-12d3-a456-426614174000",
        filename: "resultado.pdf",
        mime_type: "application/pdf",
        status: "completed",
        created_at: "2026-03-22T18:00:00Z",
        updated_at: "2026-03-22T18:00:10Z",
        warnings: [],
        output: {
          status: "success",
          document_type: "lab_result",
          summary: "Resultado de laboratorio correspondiente a glucosa.",
          extracted_data: {
            patient_name: "Juan Perez",
            exam_date: "2026-03-12",
            laboratory_name: "Lab Central",
            exam_name: "Glucosa",
            reported_values: [
              {
                parameter: "Glucosa",
                value: "110",
                unit: "mg/dL",
                reference_range: "70-100",
                out_of_range: true,
                interpretation: "high",
              },
            ],
            observations: ["Documento legible."],
            raw_text_excerpt: "Glucosa 110 mg/dL",
            confidence: 0.93,
          },
          warnings: [],
          needs_clarification: false,
          clarifying_questions: [],
          tool_trace: [
            {
              tool: "extract_text_or_ocr",
              reason: "Extraccion correcta",
              success: true,
            },
          ],
        },
      }),
    });
  });

  await page.goto("/analyses/new");
  await page.setInputFiles('input[type="file"]', {
    name: "resultado.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("fake-pdf-content"),
  });
  await page.getByRole("button", { name: "Analizar" }).click();

  await expect(page).toHaveURL(/\/analyses\/123e4567-e89b-12d3-a456-426614174000/);
  await expect(page.getByRole("heading", { level: 1 })).toContainText("resultado.pdf");
  await expect(page.getByText("Resultado de laboratorio correspondiente a glucosa.")).toBeVisible();
  await expect(page.getByRole("cell", { name: "Glucosa" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "high" })).toBeVisible();
});

test("upload flow shows API error message when backend rejects file", async ({ page }) => {
  await page.context().setExtraHTTPHeaders({ "x-e2e-bypass-auth": "1" });

  await page.route("**/api/v1/analyses", async (route) => {
    await route.fulfill({
      status: 400,
      contentType: "application/json",
      body: JSON.stringify({ detail: "Unsupported file extension." }),
    });
  });

  await page.goto("/analyses/new");
  await page.setInputFiles('input[type="file"]', {
    name: "malicioso.exe",
    mimeType: "application/octet-stream",
    buffer: Buffer.from("fake-binary"),
  });
  await page.getByRole("button", { name: "Analizar" }).click();

  await expect(page.getByText("No se pudo crear el analisis.")).toBeVisible();
});
