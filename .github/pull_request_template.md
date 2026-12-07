## Resumen

<!-- Qué cambia este PR y por qué. -->

## Issue relacionado

Closes #

## Cómo probarlo

<!-- Comandos o pasos para verificar el cambio. -->

## Checklist

- [ ] Los tests pasan (`cd backend && uv run pytest --tb=short -q`)
- [ ] El código sigue el estilo del proyecto (`cd backend && uv run ruff check app tests`)

### Si este PR incluye migraciones

- [ ] La migración cuelga del head vigente en `main` (`down_revision` apunta al head actual).
- [ ] `cd backend && uv run alembic heads` muestra un único head.
- [ ] `cd backend && uv run alembic upgrade head` funciona sobre una base vacía.
- [ ] Si `main` ganó otro head mientras este PR estaba abierto, rebasé y añadí/actualicé la migración de merge (`uv run alembic merge heads`).
