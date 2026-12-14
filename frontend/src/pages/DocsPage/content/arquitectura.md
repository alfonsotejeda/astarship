# Arquitectura y calidad

Astarship son dos aplicaciones que se hablan por HTTP: un frontend en React, servido por Vercel, y una API en FastAPI, que corre en Render sobre una base de datos PostgreSQL en Neon.

## Cómo se reparten el trabajo

```widget-layers
```

El frontend nunca habla con la base de datos: todo pasa por la API REST, que autentica con JWT. La red de atracciones vive en la memoria de la API, al lado de los servicios que la usan.

## Las capas del backend

Cada petición atraviesa estas capas, de la ruta a la base de datos:

| Capa | Carpeta | Responsabilidad |
| --- | --- | --- |
| Rutas | `app/api/routes` | Reciben la petición, comprueban el rol y traducen los errores a códigos HTTP. |
| Esquemas | `app/schemas` | Validan lo que entra y dan forma a lo que sale, con Pydantic. |
| Servicios | `app/services` | Las reglas de negocio: el generador, las alternativas, las asignaciones. |
| Repositorios | `app/repositories` | Las consultas analíticas de los reportes. |
| Modelos | `app/models` | Las tablas, con SQLAlchemy 2. Las migraciones las aplica Alembic. |

Esta separación es la que pide RNF-04: cambiar cómo se guarda algo no obliga a tocar la ruta, y cambiar una regla no obliga a tocar la base de datos.

## Patrones de diseño

RNF-05 pide al menos dos patrones implementados y justificados:

- **Strategy** para el algoritmo de rutas de [Alternativas en ruta](/docs/alternativas): Dijkstra por tiempo o por costo, intercambiable sin tocar el servicio.
- **Repository** para las consultas de [Reportes](/docs/reportes): el acceso a datos de RC-1 a RC-6, separado del cálculo.

## El frontend

El frontend está escrito en TypeScript con React 19 y Vite. TanStack Query guarda en caché las respuestas de la API y las invalida cuando algo cambia, así una pantalla se actualiza sola tras guardar en otra. Los mapas usan Leaflet, los gráficos Recharts y la exportación a PDF jsPDF.

La interfaz se construye con un juego propio de componentes (botones, tablas, paneles, la línea de recorrido) sobre unos tokens de diseño compartidos: colores, tipografías, espacios y radios. El tema oscuro es el mismo juego de tokens con otros valores. Esta documentación usa esos mismos tokens.

## Seguridad

- Las contraseñas se guardan con **bcrypt**, nunca en claro.
- La sesión es un **JWT** con caducidad, de una hora por defecto.
- El rol se lee de la base de datos **en cada petición**, no del token: si un administrador cambia el rol de alguien, el cambio se aplica en la siguiente petición.
- El registro público solo crea **turistas**. Los demás roles los asigna un administrador.
- Cada ruta declara qué roles la pueden usar (RNF-10), y el frontend esconde lo que el rol no puede hacer.

## Calidad

| Qué | Cómo |
| --- | --- |
| Pruebas del backend | pytest, con una cobertura mínima del 92 % que el CI exige. |
| Pruebas del frontend | Vitest y Testing Library. |
| Estilo y docstrings | Ruff en el backend, con la regla de docstrings activada (RNF-06), y oxlint en el frontend. |
| Integración continua | GitHub Actions ejecuta el lint, las pruebas y el build en cada pull request. |
| Revisión | Los cambios entran en `main` por pull request. |
