from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from pathlib import Path

from app.config import get_settings
from app.models.jobs import AnalysisJob, ClarificationSubmission, JobStage
from app.security import CurrentUser, get_current_user, require_roles
from app.services.input_defense import validate_job_id, validate_upload_metadata
from app.services.orchestrator import AnalysisOrchestrator
from app.services.storage import FileStorage

router = APIRouter(prefix="/api/v1")
JOBS: dict[str, AnalysisJob] = {}


def _run_analysis(job_id: str) -> None:
    job = JOBS[job_id]
    orchestrator = AnalysisOrchestrator()
    result = orchestrator.run(
        job=job,
        file_path=Path(job.storage_path),
        clarification_answers=job.clarification_responses,
    )
    job.output = result
    job.warnings = result.warnings
    job.touch()
    JOBS[job_id] = job


@router.get("/health")
async def healthcheck() -> dict:
    return {"ok": True}


@router.post("/analyses", status_code=status.HTTP_202_ACCEPTED)
async def create_analysis(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user: CurrentUser = Depends(require_roles("lab_admin", "lab_analyst")),
) -> AnalysisJob:
    settings = get_settings()
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File name is required.")

    safe_filename, _ = validate_upload_metadata(
        filename=file.filename,
        mime_type=file.content_type or "application/octet-stream",
        allowed_extensions=settings.allowed_extensions,
        allowed_mime_types=settings.allowed_mime_types,
    )

    contents = await file.read()
    size_mb = len(contents) / (1024 * 1024)
    await file.seek(0)
    if not contents:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File is empty.")
    if size_mb > settings.max_file_size_mb:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File exceeds maximum size.")

    saved_path = await FileStorage().save_upload(file)
    job = AnalysisJob(
        filename=safe_filename,
        mime_type=file.content_type or "application/octet-stream",
        user_id=user.sub,
        storage_path=str(saved_path),
    )
    JOBS[job.id] = job
    background_tasks.add_task(_run_analysis, job.id)
    return job


@router.get("/analyses", dependencies=[Depends(get_current_user)])
async def list_analyses() -> list[AnalysisJob]:
    return sorted(JOBS.values(), key=lambda item: item.created_at, reverse=True)


@router.get("/analyses/{job_id}", dependencies=[Depends(get_current_user)])
async def get_analysis(job_id: str) -> AnalysisJob:
    job = JOBS.get(validate_job_id(job_id))
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis job not found.")
    return job


@router.post("/analyses/{job_id}/clarifications", dependencies=[Depends(get_current_user)])
async def submit_clarifications(
    job_id: str,
    payload: ClarificationSubmission,
    background_tasks: BackgroundTasks,
) -> AnalysisJob:
    validated_job_id = validate_job_id(job_id)
    job = JOBS.get(validated_job_id)
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Analysis job not found.")
    if not job.storage_path:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Analysis job has no stored file.")

    job.clarification_responses = [item.model_dump() for item in payload.answers if item.answer.strip()]
    job.status = JobStage.ANALYZING
    job.touch()
    JOBS[job.id] = job
    background_tasks.add_task(_run_analysis, job.id)
    return job
