from app.api.routes import JOBS


def test_healthcheck_returns_ok(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_create_analysis_accepts_valid_pdf(client):
    response = client.post(
        "/api/v1/analyses",
        files={"file": ("resultado.pdf", b"fake pdf bytes", "application/pdf")},
    )

    assert response.status_code == 202
    payload = response.json()
    assert payload["filename"] == "resultado.pdf"
    assert payload["status"] in {"uploaded", "needs_review", "completed"}
    assert payload["id"] in JOBS


def test_create_analysis_rejects_invalid_extension(client):
    response = client.post(
        "/api/v1/analyses",
        files={"file": ("script.exe", b"bad file", "application/octet-stream")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Unsupported file extension."


def test_create_analysis_rejects_empty_file(client):
    response = client.post(
        "/api/v1/analyses",
        files={"file": ("vacio.pdf", b"", "application/pdf")},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "File is empty."


def test_get_analysis_rejects_invalid_uuid(client):
    response = client.get("/api/v1/analyses/not-a-uuid")
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid analysis job id."


def test_submit_clarifications_requeues_analysis(client):
    response = client.post(
        "/api/v1/analyses",
        files={"file": ("resultado.pdf", b"fake pdf bytes", "application/pdf")},
    )
    assert response.status_code == 202
    job_id = response.json()["id"]

    clarification_response = client.post(
        f"/api/v1/analyses/{job_id}/clarifications",
        json={
            "answers": [
                {
                    "question": "Puede confirmar el nombre completo del paciente?",
                    "answer": "Tomas Juarez",
                }
            ]
        },
    )

    assert clarification_response.status_code == 200
    payload = clarification_response.json()
    assert payload["id"] == job_id
    assert payload["clarification_responses"][0]["answer"] == "Tomas Juarez"
