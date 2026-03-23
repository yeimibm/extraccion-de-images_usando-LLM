import base64
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from app.config import get_settings


@dataclass
class ExtractionResult:
    text: str
    metadata: dict[str, Any]
    confidence: float


@dataclass
class ClassificationResult:
    document_type: str
    confidence: float
    reasons: list[str]


class Toolset:
    def __init__(self) -> None:
        self.settings = get_settings()

    def extract_text_or_ocr(self, file_path: Path, mime_type: str) -> ExtractionResult:
        if not self.settings.anthropic_api_key:
            return ExtractionResult(
                text="",
                metadata={"mode": "ocr_unavailable", "mime_type": mime_type},
                confidence=0.0,
            )

        prompt = (
            "Extrae el texto clinico visible del documento. "
            "Preserva nombres, fechas, examenes, resultados, unidades, rangos de referencia, "
            "observaciones y cualquier encabezado importante. "
            "Devuelve solo texto plano util para procesamiento posterior."
        )
        try:
            text = self._request_text_response(
                content_blocks=[self._build_document_block(file_path, mime_type), {"type": "text", "text": prompt}],
                max_tokens=2200,
            )
        except Exception:
            return ExtractionResult(
                text="",
                metadata={"mode": "claude_multimodal_ocr_failed", "mime_type": mime_type},
                confidence=0.0,
            )

        cleaned = text.strip()
        return ExtractionResult(
            text=cleaned,
            metadata={"mode": "claude_multimodal_ocr", "mime_type": mime_type},
            confidence=0.92 if cleaned else 0.0,
        )

    def analyze_clinical_document(
        self,
        file_path: Path,
        mime_type: str,
        extracted_text: str,
        clarification_answers: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        if self.settings.anthropic_api_key:
            try:
                return self._analyze_with_claude(file_path, mime_type, extracted_text, clarification_answers or [])
            except Exception:
                pass
        return self._heuristic_analysis(extracted_text, clarification_answers or [])

    def classify_document_type(self, extracted_text: str) -> ClassificationResult:
        normalized = extracted_text.lower()
        if any(
            token in normalized
            for token in [
                "laboratorio",
                "resultado",
                "valores de referencia",
                "mg/dl",
                "mmol/l",
                "hematologia",
                "gasometria",
                "gases venosos",
            ]
        ):
            return ClassificationResult(
                document_type="lab_result",
                confidence=0.93,
                reasons=["Contiene terminologia de laboratorio y resultados medibles."],
            )
        if any(token in normalized for token in ["receta", "prescripcion", "orden medica"]):
            return ClassificationResult(
                document_type="medical_document",
                confidence=0.74,
                reasons=["Parece documento medico, pero no un resultado de laboratorio."],
            )
        return ClassificationResult(
            document_type="unknown",
            confidence=0.4,
            reasons=["No se pudo clasificar con suficiente certeza como resultado de laboratorio."],
        )

    def normalize_dates(self, text: str) -> str | None:
        iso_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", text)
        if iso_match:
            return iso_match.group(1)

        slash_match = re.search(r"\b(\d{2})/(\d{2})/(\d{2,4})\b", text)
        if slash_match:
            day, month, year = slash_match.groups()
            if len(year) == 2:
                year = f"20{year}"
            return f"{year}-{month}-{day}"

        return None

    def validate_lab_ranges(self, parameter: str, value: str, reference_range: str | None) -> tuple[bool, str]:
        del parameter
        if not reference_range:
            return False, "unknown"

        range_match = re.match(r"^\s*(-?\d+(?:\.\d+)?)\s*-\s*(-?\d+(?:\.\d+)?)\s*$", reference_range)
        if not range_match:
            return False, "unknown"

        try:
            low, high = map(float, range_match.groups())
            numeric_value = float(str(value).replace(",", "."))
        except ValueError:
            return False, "unknown"

        if numeric_value < low:
            return True, "low"
        if numeric_value > high:
            return True, "high"
        return False, "normal"

    def consistency_checker(self, extracted: dict[str, Any]) -> list[str]:
        warnings: list[str] = []
        if not extracted.get("patient_name"):
            warnings.append("No se pudo confirmar el nombre del paciente.")
        if not extracted.get("exam_date"):
            warnings.append("No se pudo confirmar la fecha del examen.")
        if not extracted.get("exam_name"):
            warnings.append("No se pudo identificar el nombre del examen.")
        if not extracted.get("reported_values"):
            warnings.append("No se detectaron valores reportados validos.")

        for item in extracted.get("reported_values", []):
            parameter = item.get("parameter", "desconocido")
            if not item.get("unit"):
                warnings.append(f"El parametro {parameter} no tiene unidad.")
            if not item.get("reference_range"):
                warnings.append(f"El parametro {parameter} no tiene rango de referencia.")
        return self._dedupe(warnings)

    def clarification_question_generator(self, warnings: list[str]) -> list[str]:
        questions: list[str] = []
        for warning in warnings:
            lowered = warning.lower()
            if "paciente" in lowered:
                questions.append("Puede confirmar el nombre completo del paciente?")
            elif "fecha" in lowered:
                questions.append("Puede confirmar la fecha exacta del examen?")
            elif "unidad" in lowered:
                questions.append("Puede indicar la unidad reportada para ese valor?")
            elif "rango" in lowered:
                questions.append("Puede confirmar el rango de referencia informado por el laboratorio?")
            elif "examen" in lowered:
                questions.append("Puede confirmar el nombre del examen reportado?")
            elif "valores reportados" in lowered or "valores validos" in lowered:
                questions.append("Puede confirmar al menos uno de los resultados visibles del documento?")

        if len(questions) < 2:
            questions.extend(
                [
                    "Hay alguna zona del documento que deba revisarse manualmente porque no fue legible?",
                    "Puede confirmar si el documento corresponde efectivamente a un resultado de laboratorio?",
                ]
            )
        return self._dedupe(questions)[:4]

    def apply_clarification_answers(
        self,
        extracted: dict[str, Any],
        warnings: list[str],
        answers: list[dict[str, str]],
    ) -> tuple[dict[str, Any], list[str]]:
        if not answers:
            return extracted, warnings

        updated = dict(extracted)
        resolved_warnings = list(warnings)
        for item in answers:
            question = item.get("question", "").lower()
            answer = item.get("answer", "").strip()
            if not answer:
                continue

            if "paciente" in question and not updated.get("patient_name"):
                updated["patient_name"] = answer
                resolved_warnings = [warning for warning in resolved_warnings if "paciente" not in warning.lower()]
            elif "fecha" in question and not updated.get("exam_date"):
                normalized = self.normalize_dates(answer)
                updated["exam_date"] = normalized or answer
                resolved_warnings = [warning for warning in resolved_warnings if "fecha" not in warning.lower()]
            elif "examen" in question and not updated.get("exam_name"):
                updated["exam_name"] = answer
                resolved_warnings = [warning for warning in resolved_warnings if "examen" not in warning.lower()]

        return updated, self._dedupe(resolved_warnings)

    def _analyze_with_claude(
        self,
        file_path: Path,
        mime_type: str,
        extracted_text: str,
        clarification_answers: list[dict[str, str]],
    ) -> dict[str, Any]:
        answers_block = "\n".join(
            f"- Pregunta: {item.get('question', '').strip()} | Respuesta: {item.get('answer', '').strip()}"
            for item in clarification_answers
            if item.get("answer", "").strip()
        )
        if not answers_block:
            answers_block = "Sin respuestas del usuario."

        prompt = (
            "Analiza este documento clinico como resultado de laboratorio. "
            "Extrae datos visibles y respeta estas reglas:\n"
            "1. Si el documento es claro y suficiente, needs_clarification debe ser false.\n"
            "2. Si faltan datos clave o hay ambiguedad, needs_clarification debe ser true y debe incluir al menos 2 preguntas.\n"
            "3. Si no parece un resultado de laboratorio o es inutilizable, marca document_type como medical_document o unknown.\n"
            "4. No inventes datos no visibles.\n"
            "5. Incluye solo advertencias reales y preguntas concretas.\n\n"
            f"Texto extraido preliminar:\n{extracted_text[:8000]}\n\n"
            f"Respuestas del usuario:\n{answers_block}"
        )

        schema = {
            "type": "object",
            "properties": {
                "document_type": {"type": "string", "enum": ["lab_result", "medical_document", "unknown"]},
                "summary": {"type": "string"},
                "patient_name": {"type": ["string", "null"]},
                "exam_date": {"type": ["string", "null"]},
                "laboratory_name": {"type": ["string", "null"]},
                "exam_name": {"type": ["string", "null"]},
                "reported_values": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "parameter": {"type": "string"},
                            "value": {"type": "string"},
                            "unit": {"type": ["string", "null"]},
                            "reference_range": {"type": ["string", "null"]},
                            "interpretation": {
                                "type": "string",
                                "enum": ["low", "normal", "high", "unknown"],
                            },
                        },
                        "required": ["parameter", "value", "unit", "reference_range", "interpretation"],
                    },
                },
                "observations": {"type": "array", "items": {"type": "string"}},
                "warnings": {"type": "array", "items": {"type": "string"}},
                "needs_clarification": {"type": "boolean"},
                "clarifying_questions": {"type": "array", "items": {"type": "string"}},
                "confidence": {"type": "number"},
            },
            "required": [
                "document_type",
                "summary",
                "patient_name",
                "exam_date",
                "laboratory_name",
                "exam_name",
                "reported_values",
                "observations",
                "warnings",
                "needs_clarification",
                "clarifying_questions",
                "confidence",
            ],
        }

        payload = {
            "model": self.settings.anthropic_model,
            "max_tokens": 2200,
            "system": (
                "Eres un analista clinico riguroso. "
                "Devuelve la respuesta mediante la tool submit_analysis. "
                "No escribas explicaciones fuera de la tool."
            ),
            "messages": [
                {
                    "role": "user",
                    "content": [self._build_document_block(file_path, mime_type), {"type": "text", "text": prompt}],
                }
            ],
            "tools": [
                {
                    "name": "submit_analysis",
                    "description": "Entrega el analisis estructurado del documento clinico.",
                    "input_schema": schema,
                }
            ],
            "tool_choice": {"type": "tool", "name": "submit_analysis"},
        }

        data = self._anthropic_post(payload)
        for block in data.get("content", []):
            if block.get("type") == "tool_use" and block.get("name") == "submit_analysis":
                return block.get("input", {})

        text = "\n".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
        parsed = self._extract_json(text)
        if isinstance(parsed, dict):
            return parsed
        raise ValueError("Claude no devolvio una estructura util.")

    def _heuristic_analysis(
        self,
        extracted_text: str,
        clarification_answers: list[dict[str, str]],
    ) -> dict[str, Any]:
        lines = [line.strip() for line in extracted_text.splitlines() if line.strip()]
        patient_name = self._capture_field(extracted_text, [r"paciente\s*:\s*(.+)", r"nombre\s*:\s*(.+)"])
        exam_date = self.normalize_dates(
            self._capture_field(extracted_text, [r"fecha\s*:\s*([0-9/\-]+)"]) or extracted_text
        )
        laboratory_name = lines[0] if lines else None
        exam_name = self._guess_exam_name(extracted_text)
        reported_values = self._parse_reported_values(extracted_text)
        warnings: list[str] = []
        if not reported_values:
            warnings.append("No se detectaron valores reportados validos.")

        extracted = {
            "patient_name": patient_name,
            "exam_date": exam_date,
            "laboratory_name": laboratory_name,
            "exam_name": exam_name,
            "reported_values": reported_values,
            "observations": [],
            "warnings": warnings,
            "needs_clarification": False,
            "clarifying_questions": [],
            "summary": "Analisis generado por heuristica de respaldo.",
            "document_type": "lab_result" if reported_values else "unknown",
            "confidence": 0.45 if reported_values else 0.18,
        }
        updated, resolved_warnings = self.apply_clarification_answers(extracted, warnings, clarification_answers)
        extracted.update(updated)
        extracted["warnings"] = resolved_warnings
        return extracted

    def _build_document_block(self, file_path: Path, mime_type: str) -> dict[str, Any]:
        encoded = base64.b64encode(file_path.read_bytes()).decode("utf-8")
        if mime_type == "application/pdf":
            return {
                "type": "document",
                "source": {
                    "type": "base64",
                    "media_type": "application/pdf",
                    "data": encoded,
                },
            }
        return {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": mime_type,
                "data": encoded,
            },
        }

    def _request_text_response(self, content_blocks: list[dict[str, Any]], max_tokens: int) -> str:
        payload = {
            "model": self.settings.anthropic_model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": content_blocks}],
        }
        data = self._anthropic_post(payload)
        return "\n".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")

    def _anthropic_post(self, payload: dict[str, Any]) -> dict[str, Any]:
        with httpx.Client(timeout=90.0) as client:
            response = client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": self.settings.anthropic_api_key or "",
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
            return response.json()

    def _guess_exam_name(self, text: str) -> str | None:
        upper = text.upper()
        for candidate in [
            "GASES VENOSOS",
            "HEMATOLOGIA",
            "HEMOGRAMA",
            "INFORME DE RESULTADOS",
            "GLUCOSA",
            "QUIMICA SANGUINEA",
        ]:
            if candidate in upper:
                return candidate.title()
        return None

    def _parse_reported_values(self, text: str) -> list[dict[str, Any]]:
        values: list[dict[str, Any]] = []
        pattern = re.compile(
            r"(?P<parameter>[A-Za-z0-9()+/%\-. ]{3,}?)\s+(?P<value>-?\d+(?:[.,]\d+)?)"
            r"(?:\s+(?P<unit>[A-Za-z/%]+(?:/[A-Za-z]+)?))?"
            r"(?:\s+(?P<range>-?\d+(?:[.,]\d+)?\s*-\s*-?\d+(?:[.,]\d+)?))?",
            re.IGNORECASE,
        )
        for match in pattern.finditer(text):
            parameter = re.sub(r"\s+", " ", match.group("parameter")).strip(" -:")
            if len(parameter) < 3 or parameter.lower() in {"fecha", "paciente", "nombre", "edad"}:
                continue
            value = match.group("value").replace(",", ".")
            unit = match.group("unit")
            reference_range = match.group("range")
            out_of_range, interpretation = self.validate_lab_ranges(parameter, value, reference_range)
            values.append(
                {
                    "parameter": parameter,
                    "value": value,
                    "unit": unit,
                    "reference_range": reference_range,
                    "out_of_range": out_of_range,
                    "interpretation": interpretation,
                }
            )
        deduped: list[dict[str, Any]] = []
        seen: set[tuple[str, str]] = set()
        for item in values:
            key = (item["parameter"].lower(), item["value"])
            if key in seen:
                continue
            seen.add(key)
            deduped.append(item)
        return deduped[:25]

    def _capture_field(self, text: str, patterns: list[str]) -> str | None:
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                value = re.sub(r"\s+", " ", match.group(1)).strip(" .,:;")
                return value or None
        return None

    def _extract_json(self, text: str) -> dict[str, Any] | None:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return None

    def _dedupe(self, items: list[str]) -> list[str]:
        ordered: list[str] = []
        seen: set[str] = set()
        for item in items:
            cleaned = item.strip()
            if not cleaned:
                continue
            key = cleaned.lower()
            if key in seen:
                continue
            seen.add(key)
            ordered.append(cleaned)
        return ordered
