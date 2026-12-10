<div align="center">

<img src="frontend/public/favicon.svg" width="64" alt="Astarship">

# Astarship

Sistema de gestión para la generación automática de itinerarios turísticos.

[![Tests](https://img.shields.io/github/actions/workflow/status/alfonsotejeda/astarship/tests.yml?style=flat-square&label=tests)](https://github.com/alfonsotejeda/astarship/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-6-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

</div>

## Inicio rápido

Requiere [Docker](https://www.docker.com/), [uv](https://docs.astral.sh/uv/) y [pnpm](https://pnpm.io/).

```bash
docker compose up -d
cd frontend && pnpm install && pnpm dev
```

| Servicio | Dirección |
| --- | --- |
| Aplicación | <http://localhost:5173> |
| API | <http://localhost:8000> |
| Documentación de la API | <http://localhost:8000/docs> |

## Documentación

- [Enunciado](docs/enunciado.pdf)
- [Requisitos](docs/requisitos.md)
- [Modelo entidad-relación y esquema lógico](docs/merx/)
- [Pantallas](planificacion/pantallas.md)

## Tests y cobertura (Backend)

Los tests del backend se ejecutan con pytest desde el directorio `backend/`:

```bash
cd backend
uv run pytest --cov=app --cov-branch --cov-report=term-missing
```

El CI (`.github/workflows/tests.yml`) ejecuta dos jobs:

- **pytest**: corre ruff, pytest con cobertura (`--cov=app --cov-branch`), publica el resumen en el Job Summary y sube el artifact `backend-coverage` (`coverage.xml`). El job falla automáticamente si la cobertura baja del baseline.
- **migrations**: levanta PostgreSQL (`postgres:18-alpine`), valida que Alembic tenga un solo head, ejecuta `alembic upgrade head` y luego `pytest tests/test_migrations.py -v`, que verifica la reversibilidad (`downgrade base` → `upgrade head`) contra PostgreSQL real. Ese test borra todas las tablas de la base donde corre, así que solo se ejecuta si `MIGRATIONS_TEST_DATABASE_URL` apunta a una base desechable; en local, sin esa variable, se salta (nunca usa `DATABASE_URL`).

### Baseline de cobertura

El baseline acordado en el issue #329 es `fail_under = 92%` (configurado en `backend/pyproject.toml` bajo `[tool.coverage.report]`). La cobertura medida al cerrar el issue fue de **98.36%** (statements) / ~95.4% (branches). El baseline debe revisarse periódicamente al alza cuando la cobertura siga subiendo.

## Equipo

Proyecto de Bases de Datos II e Ingeniería de Software, curso 2026–2027, Facultad de Matemática y Computación.

| Integrante | GitHub |
| --- | --- |
| Adrián Estévez Álvarez | [@Chikiak](https://github.com/Chikiak) |
| Alfonso Tejeda Rodríguez | [@alfonsotejeda](https://github.com/alfonsotejeda) |
| Eric Reyes Milián | [@EricReyesMilian](https://github.com/EricReyesMilian) |
| Kamila Reinoso Asín | [@KamAlien](https://github.com/KamAlien) |
| Miguel Andrés Cazorla Zamora | [@andr-migue](https://github.com/andr-migue) |
|Reynaldo Guillermo Capdevila Reyes | [@kaizenrg](https://GitHub.com/kaizenrg) |
