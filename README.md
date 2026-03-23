# Laboratorio Clinico con Extracion de imagens LLM

El objetivo de Este sistema  es no deja todo en manos del LLM; si no que  usa un orquestador backend que valida entrada, decide qué tools ejecutar, estructura la salida y solo devuelve resultados que cumplan contrato y reglas de negocio.

# Diagrama de Flujo 

```mermaid
flowchart LR
    subgraph UI[Frontend]
        A[Next.js]
        A1[Login]
        A2[Dashboard]
        A3[Nuevo analisis]
        A4[Detalle]
        A5[Historial]
    end

    subgraph SEC[Seguridad]
        B[Keycloak]
        B1[OIDC]
        B2[JWT]
        B3[Roles]
    end

    subgraph API[Backend]
        C[FastAPI API]
        C1[REST endpoints]
        C2[Pydantic validation]
        C3[Analysis jobs]
    end

    subgraph ORQ[Orquestacion Agentic]
        D[Analysis Orchestrator]
        D1[decision de flujo]
        D2[tool calling]
        D3[success / needs_review / error]
    end

    subgraph TOOLS[Tools]
        E[extract_text_or_ocr]
        F[classify_document_type]
        G[normalize_dates]
        H[validate_lab_ranges]
        I[consistency_checker]
        J[clarification_question_generator]
    end

    subgraph LLM[LLM]
        K[Claude Sonnet 4 multimodal]
    end

    subgraph DATA[Persistencia]
        L[PostgreSQL]
        M[File Storage]
    end

    A --> B
    A --> C
    B --> C
    C --> D
    D --> E
    D --> F
    D --> G
    D --> H
    D --> I
    D --> J
    D --> K
    C --> L
    C --> M

```

## Componentes

- `frontend/`: UI con pantallas de login, dashboard, nuevo analisis, detalle e historial
- `backend/`: API, contratos Pydantic, jobs, seguridad y orquestador
- `docker-compose.yml`: stack local para frontend, backend, Postgres y Keycloak

## Flujo principal

1. El usuario inicia sesion.
2. La UI sube un PDF o imagen.
3. FastAPI crea un job asincrono.
4. El orquestador valida, extrae, clasifica, analiza y valida salida.
5. La UI consulta el estado y muestra resultado, advertencias y aclaraciones.



## Seguridad API

- La API valida nombre de archivo, extension, MIME y tamano antes de crear jobs.
- Los identificadores de jobs se validan como UUID antes de consultar recursos.
- Se agregan headers defensivos HTTP como `X-Content-Type-Options` y `X-Frame-Options`.
- Cuando se conecte PostgreSQL real, mantener esta regla: no construir SQL con interpolacion de strings; usar SQLAlchemy o queries parametrizadas exclusivamente.

## Docker

Levantar aplicacion:

```bash
docker compose up -d --build
```
