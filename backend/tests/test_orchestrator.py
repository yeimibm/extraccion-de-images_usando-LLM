from pathlib import Path

from app.models.jobs import AnalysisJob
from app.services.orchestrator import AnalysisOrchestrator
from app.services.tools import ClassificationResult, ExtractionResult


def test_orchestrator_returns_success_for_clear_lab_document(tmp_path: Path):
    job = AnalysisJob(filename="resultado.jpg", mime_type="image/jpeg", storage_path=str(tmp_path / "resultado.jpg"))
    Path(job.storage_path).write_bytes(b"fake")
    orchestrator = AnalysisOrchestrator()

    orchestrator.tools.extract_text_or_ocr = lambda **_: ExtractionResult(  # type: ignore[method-assign]
        text="Paciente: Tomas Juarez\nFecha: 21/03/2026\nGases venosos\nGlucosa 500 mg/dL 70-100",
        metadata={"mode": "test"},
        confidence=0.91,
    )
    orchestrator.tools.classify_document_type = lambda _: ClassificationResult(  # type: ignore[method-assign]
        document_type="lab_result",
        confidence=0.95,
        reasons=["Clasificacion clara."],
    )
    orchestrator.tools.analyze_clinical_document = lambda **_: {  # type: ignore[method-assign]
        "document_type": "lab_result",
        "summary": "Resultado de laboratorio claro.",
        "patient_name": "Tomas Juarez",
        "exam_date": "2026-03-21",
        "laboratory_name": "Hospital Nacional de San Marcos",
        "exam_name": "Gases Venosos",
        "reported_values": [
            {
                "parameter": "Glucosa",
                "value": "500",
                "unit": "mg/dL",
                "reference_range": "70-100",
                "interpretation": "high",
            }
        ],
        "observations": ["Documento legible."],
        "warnings": [],
        "needs_clarification": False,
        "clarifying_questions": [],
        "confidence": 0.95,
    }

    result = orchestrator.run(job=job, file_path=Path(job.storage_path))

    assert result.status == "success"
    assert result.needs_clarification is False
    assert result.clarifying_questions == []
    assert result.extracted_data.patient_name == "Tomas Juarez"
    assert result.extracted_data.reported_values[0].parameter == "Glucosa"


def test_orchestrator_returns_needs_review_for_missing_core_fields(tmp_path: Path):
    job = AnalysisJob(filename="resultado.jpg", mime_type="image/jpeg", storage_path=str(tmp_path / "resultado.jpg"))
    Path(job.storage_path).write_bytes(b"fake")
    orchestrator = AnalysisOrchestrator()

    orchestrator.tools.extract_text_or_ocr = lambda **_: ExtractionResult(  # type: ignore[method-assign]
        text="Resultado de laboratorio parcialmente legible",
        metadata={"mode": "test"},
        confidence=0.72,
    )
    orchestrator.tools.classify_document_type = lambda _: ClassificationResult(  # type: ignore[method-assign]
        document_type="lab_result",
        confidence=0.8,
        reasons=["Tiene forma de laboratorio."],
    )
    orchestrator.tools.analyze_clinical_document = lambda **_: {  # type: ignore[method-assign]
        "document_type": "lab_result",
        "summary": "Faltan datos del documento.",
        "patient_name": None,
        "exam_date": None,
        "laboratory_name": "Hospital Nacional de San Marcos",
        "exam_name": "Gases Venosos",
        "reported_values": [
            {
                "parameter": "pCO2",
                "value": "35",
                "unit": "mm Hg",
                "reference_range": "38-52",
                "interpretation": "low",
            }
        ],
        "observations": [],
        "warnings": ["No se pudo confirmar el nombre del paciente."],
        "needs_clarification": True,
        "clarifying_questions": ["Puede confirmar el nombre completo del paciente?"],
        "confidence": 0.68,
    }

    result = orchestrator.run(job=job, file_path=Path(job.storage_path))

    assert result.status == "needs_review"
    assert result.needs_clarification is True
    assert len(result.clarifying_questions) >= 2
    assert any("paciente" in item.lower() for item in result.warnings)


def test_orchestrator_returns_error_when_extraction_is_empty(tmp_path: Path):
    job = AnalysisJob(filename="resultado.jpg", mime_type="image/jpeg", storage_path=str(tmp_path / "resultado.jpg"))
    Path(job.storage_path).write_bytes(b"fake")
    orchestrator = AnalysisOrchestrator()

    orchestrator.tools.extract_text_or_ocr = lambda **_: ExtractionResult(  # type: ignore[method-assign]
        text="",
        metadata={"mode": "test"},
        confidence=0.0,
    )

    result = orchestrator.run(job=job, file_path=Path(job.storage_path))

    assert result.status == "error"
    assert result.needs_clarification is False
    assert "contenido util" in result.summary.lower()
