# Puesta en marcha

Para levantar el proyecto en tu máquina necesitas [Docker](https://www.docker.com/), [uv](https://docs.astral.sh/uv/) y [pnpm](https://pnpm.io/).

## En local

```bash
# Base de datos y API (aplica las migraciones al arrancar)
docker compose up -d

# Datos de demostración: usuarios de cada rol, paquetes, itinerarios y un viaje en curso
docker compose exec api python -m scripts.seed_demo

# Frontend
cd frontend && pnpm install && pnpm dev
```

| Servicio | Dirección |
| --- | --- |
| Aplicación | <http://localhost:5173> |
| Esta documentación | <http://localhost:5173/docs> |
| API | <http://localhost:8000> |
| Swagger y ReDoc | <http://localhost:8000/docs> y <http://localhost:8000/redoc> |

## Usuarios de demostración

El seed crea una cuenta por rol, todas con la misma contraseña, que está al principio de [`backend/scripts/seed_demo.py`](https://github.com/alfonsotejeda/astarship/blob/main/backend/scripts/seed_demo.py). El seed se niega a ejecutarse en producción o sobre una base que ya tiene datos.

| Cuenta | Rol |
| --- | --- |
| `admin@astarship.dev` | Administrador |
| `jefe@astarship.dev` | Jefe de operaciones |
| `guia@astarship.dev` | Guía que genera itinerarios |
| `guia2@astarship.dev` | Guía que los valida |
| `turista@astarship.dev` | Turista con un viaje que empieza hoy |

## Pruebas

```bash
# Backend
cd backend
uv run ruff check .
uv run pytest

# Frontend
cd frontend
pnpm lint
pnpm test
pnpm build
```

## Despliegue

| Parte | Servicio | Dirección |
| --- | --- | --- |
| Frontend | Vercel | [astarship.vercel.app](https://astarship.vercel.app) |
| API | Render, con Docker | [astarship.onrender.com](https://astarship.onrender.com/docs) |
| Base de datos | Neon, PostgreSQL | |

Cada merge a `main` se despliega solo. Antes de arrancar la API, Render aplica las migraciones y siembra el catálogo inicial de Cuba: atracciones con sus coordenadas, actividades y un paquete por ciudad. La siembra se hace una sola vez; después, lo que los administradores borren o renombren se queda así.

> El plan gratuito de Render duerme la API tras un rato sin uso. Si la aplicación o la referencia de la API tardan en responder, espera alrededor de un minuto: está arrancando.
