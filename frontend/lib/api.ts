export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

export async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    cache: "no-store",
  });
  if (!response.ok) {
    throw new Error(`API request failed with status ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export type ReportedValue = {
  parameter: string;
  value: string;
  unit?: string | null;
  reference_range?: string | null;
  out_of_range: boolean;
  interpretation: "low" | "normal" | "high" | "unknown";
};

export type AnalysisJob = {
  id: string;
  filename: string;
  mime_type: string;
  status: string;
  created_at: string;
  updated_at: string;
  warnings: string[];
  clarification_responses?: { question: string; answer: string }[];
  output?: {
    status: string;
    document_type: string;
    summary: string;
    extracted_data: {
      patient_name?: string | null;
      exam_date?: string | null;
      laboratory_name?: string | null;
      exam_name?: string | null;
      reported_values: ReportedValue[];
      observations: string[];
      raw_text_excerpt: string;
      confidence: number;
    };
    warnings: string[];
    needs_clarification: boolean;
    clarifying_questions: string[];
    tool_trace: { tool: string; reason: string; success: boolean }[];
  } | null;
};
