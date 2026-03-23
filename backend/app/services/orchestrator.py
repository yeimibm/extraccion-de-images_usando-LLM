from pathlib import Path

from app.config import get_settings
from app.models.contracts import (
    AnalysisResponse,
    AnalysisStatus,
    DocumentType,
    ExtractedData,
    ReportedValue,
    ToolTraceItem,
)
from app.models.jobs import AnalysisJob
from app.models.jobs import JobStage
from app.services.tools import Toolset


class AnalysisOrchestrator:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.tools = Toolset()

    def run(
        self,
        job: AnalysisJob,
        file_path: Path,
        clarification_answers: list[dict[str, str]] | None = None,
    ) -> AnalysisResponse:
        trace: list[ToolTraceItem] = []
        clarification_answers = clarification_answers or []

        job.status = JobStage.VALIDATING
        job.touch()
        if job.mime_type not in self.settings.allowed_mime_types:
            job.status = JobStage.FAILED
            return AnalysisResponse(
                status=AnalysisStatus.ERROR,
                document_type=DocumentType.MEDICAL_DOCUMENT,
                summary="El archivo no tiene un formato permitido.",
                extracted_data={},
                warnings=["Solo se permiten archivos PDF, JPG, JPEG o PNG."],
                needs_clarification=False,
                clarifying_questions=[],
                tool_trace=[ToolTraceItem(tool="input_validator", reason="Validacion MIME.", success=False)],
            )
        trace.append(ToolTraceItem(tool="input_validator", reason="Archivo valido.", success=True))

        job.status = JobStage.EXTRACTING
        extraction = self.tools.extract_text_or_ocr(file_path=file_path, mime_type=job.mime_type)
        trace.append(
            ToolTraceItem(
                tool="extract_text_or_ocr",
                reason=f"Extraccion usando {extraction.metadata.get('mode')}.",
                success=bool(extraction.text.strip()),
            )
        )
        if not extraction.text.strip():
            job.status = JobStage.FAILED
            return AnalysisResponse(
                status=AnalysisStatus.ERROR,
                document_type=DocumentType.MEDICAL_DOCUMENT,
                summary="No se pudo extraer contenido util del archivo.",
                extracted_data={},
                warnings=["OCR o extraccion de texto sin contenido util."],
                needs_clarification=False,
                clarifying_questions=[],
                tool_trace=trace,
            )

        job.status = JobStage.CLASSIFYING
        classification = self.tools.classify_document_type(extraction.text)
        trace.append(
            ToolTraceItem(
                tool="classify_document_type",
                reason="Clasificacion inicial del documento.",
                success=classification.document_type != "unknown",
            )
        )
        if classification.document_type == "unknown":
            job.status = JobStage.NEEDS_REVIEW
            questions = self.tools.clarification_question_generator(classification.reasons)
            trace.append(
                ToolTraceItem(
                    tool="clarification_question_generator",
                    reason="Preguntas generadas por clasificacion incierta.",
                    success=len(questions) >= 2,
                )
            )
            return AnalysisResponse(
                status=AnalysisStatus.NEEDS_REVIEW,
                document_type=DocumentType.MEDICAL_DOCUMENT,
                summary="No fue posible confirmar que el archivo corresponda a un resultado de laboratorio.",
                extracted_data={},
                warnings=classification.reasons,
                needs_clarification=True,
                clarifying_questions=questions,
                tool_trace=trace,
            )

        job.status = JobStage.ANALYZING
        structured = self.tools.analyze_clinical_document(
            file_path=file_path,
            mime_type=job.mime_type,
            extracted_text=extraction.text,
            clarification_answers=clarification_answers,
        )
        trace.append(
            ToolTraceItem(
                tool="claude_structured_analysis",
                reason="Extraccion multimodal y estructuracion del resultado.",
                success=bool(structured),
            )
        )

        raw_document_type = str(structured.get("document_type") or classification.document_type)
        resolved_document_type = (
            DocumentType.LAB_RESULT if raw_document_type == "lab_result" else DocumentType.MEDICAL_DOCUMENT
        )

        reported_values: list[ReportedValue] = []
        for item in structured.get("reported_values", []):
            parameter = str(item.get("parameter", "")).strip()
            value = str(item.get("value", "")).strip()
            if not parameter or not value:
                continue
            reference_range = item.get("reference_range")
            out_of_range, interpretation = self.tools.validate_lab_ranges(
                parameter=parameter,
                value=value,
                reference_range=reference_range,
            )
            reported_values.append(
                ReportedValue(
                    parameter=parameter,
                    value=value,
                    unit=item.get("unit"),
                    reference_range=reference_range,
                    out_of_range=out_of_range,
                    interpretation=interpretation if interpretation != "unknown" else item.get("interpretation", "unknown"),
                )
            )
        trace.append(ToolTraceItem(tool="validate_lab_ranges", reason="Validacion de rangos clinicos.", success=True))

        extracted_dict = {
            "patient_name": structured.get("patient_name"),
            "exam_date": self.tools.normalize_dates(str(structured.get("exam_date") or ""))
            or structured.get("exam_date"),
            "laboratory_name": structured.get("laboratory_name"),
            "exam_name": structured.get("exam_name"),
            "reported_values": [item.model_dump() for item in reported_values],
            "observations": structured.get("observations", []),
            "raw_text_excerpt": extraction.text[:1200],
            "confidence": min(1.0, max(0.0, float(structured.get("confidence", extraction.confidence or 0.0)))),
        }

        warnings = list(structured.get("warnings", []))
        consistency_warnings = self.tools.consistency_checker(extracted_dict)
        warnings.extend(consistency_warnings)
        trace.append(ToolTraceItem(tool="consistency_checker", reason="Chequeo de consistencia.", success=True))

        extracted_dict, warnings = self.tools.apply_clarification_answers(extracted_dict, warnings, clarification_answers)

        if resolved_document_type != DocumentType.LAB_RESULT:
            warnings.extend(classification.reasons)

        warnings = list(dict.fromkeys(warnings))
        needs_clarification = bool(structured.get("needs_clarification")) or self._needs_review(extracted_dict, warnings)
        questions = list(structured.get("clarifying_questions", []))
        if needs_clarification:
            questions = self.tools.clarification_question_generator(warnings + questions)
            trace.append(
                ToolTraceItem(
                    tool="clarification_question_generator",
                    reason="Preguntas por datos faltantes o ambiguos.",
                    success=len(questions) >= 2,
                )
            )
        else:
            questions = []

        extracted = ExtractedData(
            patient_name=extracted_dict.get("patient_name"),
            exam_date=extracted_dict.get("exam_date"),
            laboratory_name=extracted_dict.get("laboratory_name"),
            exam_name=extracted_dict.get("exam_name"),
            reported_values=reported_values,
            observations=extracted_dict.get("observations", []),
            raw_text_excerpt=extracted_dict.get("raw_text_excerpt", ""),
            confidence=extracted_dict.get("confidence", extraction.confidence),
        )

        if resolved_document_type != DocumentType.LAB_RESULT and not reported_values:
            job.status = JobStage.FAILED
            return AnalysisResponse(
                status=AnalysisStatus.ERROR,
                document_type=DocumentType.MEDICAL_DOCUMENT,
                summary="El archivo no pudo confirmarse como resultado de laboratorio utilizable.",
                extracted_data={},
                warnings=warnings or ["Documento no clinico o no interpretable."],
                needs_clarification=False,
                clarifying_questions=[],
                tool_trace=trace,
            )

        response = AnalysisResponse(
            status=AnalysisStatus.NEEDS_REVIEW if needs_clarification else AnalysisStatus.SUCCESS,
            document_type=resolved_document_type,
            summary=self._build_summary(structured.get("summary"), extracted, warnings, needs_clarification),
            extracted_data=extracted,
            warnings=warnings,
            needs_clarification=needs_clarification,
            clarifying_questions=questions,
            tool_trace=trace,
        )
        job.status = JobStage.NEEDS_REVIEW if needs_clarification else JobStage.COMPLETED
        return response

    def _needs_review(self, extracted: dict, warnings: list[str]) -> bool:
        missing_core_fields = not extracted.get("patient_name") or not extracted.get("exam_date") or not extracted.get("exam_name")
        missing_values = len(extracted.get("reported_values", [])) == 0
        low_confidence = float(extracted.get("confidence", 0.0)) < 0.55
        return missing_core_fields or missing_values or low_confidence or bool(warnings)

    def _build_summary(
        self,
        suggested_summary: str | None,
        extracted: ExtractedData,
        warnings: list[str],
        needs_clarification: bool,
    ) -> str:
        if suggested_summary:
            return suggested_summary

        exam_name = extracted.exam_name or "resultado de laboratorio"
        patient = extracted.patient_name or "paciente no confirmado"
        outliers = [item for item in extracted.reported_values if item.out_of_range]
        if needs_clarification:
            return f"Se detecto {exam_name} para {patient}, pero faltan datos o hay ambiguedades que requieren revision."
        if outliers:
            return f"Se extrajo {exam_name} para {patient} y se detectaron valores fuera de rango."
        if warnings:
            return f"Se extrajo {exam_name} para {patient} con advertencias operativas."
        return f"Documento de laboratorio procesado correctamente para {patient}."
