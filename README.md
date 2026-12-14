<div align="center">

<img src="frontend/public/favicon.svg" width="72" alt="Astarship">

# Astarship

**Generación automática de itinerarios turísticos equilibrados.**

Una agencia de viajes describe sus actividades y atracciones, arma paquetes y deja que el sistema
proponga itinerarios que respetan la proporción por tipo, la cobertura de categorías y el esfuerzo
físico. Guías y jefe de operaciones los validan, y el turista los recorre día a día.

[![Aplicación](https://img.shields.io/badge/aplicación-astarship.vercel.app-000?style=flat-square&logo=vercel)](https://astarship.vercel.app)
[![API](https://img.shields.io/badge/API-Swagger-85EA2D?style=flat-square&logo=swagger&logoColor=black)](https://astarship.onrender.com/docs)
[![Tests](https://img.shields.io/github/actions/workflow/status/alfonsotejeda/astarship/tests.yml?style=flat-square&label=tests)](https://github.com/alfonsotejeda/astarship/actions/workflows/tests.yml)

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-6-3178C6?style=flat-square&logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

[Aplicación](https://astarship.vercel.app) · [Documentación](https://astarship.vercel.app/docs) · [Documentación de la API](https://astarship.onrender.com/docs) · [Informe de diseño (PDF)](docs/Informe/informe.pdf) · [Requisitos](docs/requisitos.md)

</div>

> [!NOTE]
> La API está en el plan gratuito de Render, que se duerme tras un rato sin uso. La primera
> petición puede tardar alrededor de un minuto mientras arranca; después responde al instante.

## Qué hace cada rol

| Rol | Puede |
| --- | --- |
| **Administrador** | Gestionar las categorías del catálogo base, crear paquetes y elegir sus categorías, dar de alta guías y grupos, cambiar el rol de una cuenta, validar actividades y asignar itinerarios a turistas. |
| **Guía** | Describir atracciones y actividades, generar itinerarios en los paquetes donde tiene permiso, validar los de otros guías y proponer alternativas cuando una actividad no puede hacerse. |
| **Jefe de operaciones** | Aprobar o rechazar los itinerarios validados y consultar los reportes. |
| **Turista** | Registrarse, ver el catálogo de paquetes, seguir su viaje de hoy, valorar las visitas y pedir cambios. |

Quien se registra desde la web entra como turista; un administrador puede después cambiarle el rol.

## Cómo está construido

```mermaid
flowchart LR
    U([Navegador]) --> F["Frontend<br/>React · Vercel"]
    F -- "REST + JWT" --> A["API<br/>FastAPI · Render"]
    A --> D[("PostgreSQL<br/>Neon")]
    A -.-> N["Red de atracciones<br/>en memoria · Dijkstra"]
```

| Capa | Tecnologías |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, React Router, TanStack Query, Tailwind CSS, Leaflet, Recharts, jsPDF |
| Backend | FastAPI, SQLAlchemy 2, Alembic, Pydantic 2, bcrypt, PyJWT |
| Base de datos | PostgreSQL 18 en local (Docker) y Neon en producción |
| Calidad | pytest con cobertura, Ruff, Vitest, oxlint y GitHub Actions en cada PR |

Algunas decisiones de diseño:

- **Patrón Strategy para RF-33.** Cuando una actividad no puede hacerse, Dijkstra recorre la red
  de atracciones desde donde está el grupo y devuelve, para cada alternativa, la ruta más rápida y
  la más barata. El algoritmo es intercambiable sin tocar el servicio ([informe, 3.5](docs/Informe/informe.pdf)).
- **Patrón Repository para los reportes.** Las seis consultas analíticas (RC-1 a RC-6) viven en
  `backend/app/repositories/report.py`, separadas del cálculo y de los endpoints.
- **La red de atracciones no es una tabla** (RNF-02): se construye a partir de las coordenadas, se
  guarda en memoria y se invalida cuando cambia una atracción.
- **Seguridad.** Contraseñas con bcrypt, sesiones con JWT, el rol se lee de la base de datos en
  cada petición y el registro público solo crea turistas.

## Puesta en marcha local

Requiere [Docker](https://www.docker.com/), [uv](https://docs.astral.sh/uv/) y [pnpm](https://pnpm.io/).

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
| API | <http://localhost:8000> |
| Documentación de la API (Swagger) | <http://localhost:8000/docs> |
| Documentación de la API (ReDoc) | <http://localhost:8000/redoc> |

### Usuarios de demostración

El seed crea una cuenta por rol. Todas comparten la contraseña indicada al principio de
[`backend/scripts/seed_demo.py`](backend/scripts/seed_demo.py). El seed se niega a ejecutarse
en producción o sobre una base con datos.

| Cuenta | Rol |
| --- | --- |
| `admin@astarship.dev` | Administrador |
| `jefe@astarship.dev` | Jefe de operaciones |
| `guia@astarship.dev` | Guía que genera itinerarios |
| `guia2@astarship.dev` | Guía que los valida |
| `turista@astarship.dev` | Turista con un viaje que empieza hoy |

## Tests y calidad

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
| Frontend | Vercel | <https://astarship.vercel.app> |
| API | Render (Docker) | <https://astarship.onrender.com> |
| Base de datos | Neon (PostgreSQL) | — |

Cada merge a `main` se despliega solo. Render aplica las migraciones y siembra el catálogo base
antes de arrancar la API.

## Documentación

La documentación completa, con ejemplos interactivos y la referencia de la API para probarla,
está en [astarship.vercel.app/docs](https://astarship.vercel.app/docs). También se abre desde el
botón «Documentación» de la pantalla de inicio de sesión.

- [Enunciado](docs/enunciado.pdf)
- [Requisitos](docs/requisitos.md): funcionales, no funcionales, reglas de negocio y decisiones del equipo
- [Informe de diseño de la base de datos](docs/Informe/informe.pdf): MERX, esquema relacional, restricciones y normalización
- [Modelo entidad-relación y esquema lógico](docs/merx/)
- [Pantallas](docs/planificacion/pantallas.md)
- Documentación de la API en [Swagger](https://astarship.onrender.com/docs) y [ReDoc](https://astarship.onrender.com/redoc), generada a partir del código

## Equipo HAVING Fe

Proyecto de Bases de Datos II e Ingeniería de Software, curso 2026–2027, Facultad de Matemática y Computación.

| Integrante | GitHub |
| --- | --- |
| Adrián Estévez Álvarez | [@Chikiak](https://github.com/Chikiak) |
| Alfonso Tejeda Rodríguez | [@alfonsotejeda](https://github.com/alfonsotejeda) |
| Eric Reyes Milián | [@EricReyesMilian](https://github.com/EricReyesMilian) |
| Kamila Reinoso Asín | [@KamAlien](https://github.com/KamAlien) |
| Miguel Andrés Cazorla Zamora | [@andr-migue](https://github.com/andr-migue) |
| Reynaldo Guillermo Capdevila Reyes | [@kaizenrg](https://github.com/kaizenrg) |
