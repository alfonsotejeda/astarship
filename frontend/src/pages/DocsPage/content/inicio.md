# Astarship

Una agencia de viajes describe sus actividades y atracciones, arma paquetes y deja que el sistema proponga itinerarios equilibrados. Guías y jefe de operaciones los revisan, y el turista los recorre día a día.

## Qué resuelve

Armar un itinerario a mano obliga a cuadrar muchas cosas a la vez: cuántas visitas, excursiones y talleres lleva, qué categorías del paquete cubre y cómo se reparte el esfuerzo físico entre los días. Astarship hace ese trabajo a partir de los criterios que fija el guía, guarda esos criterios junto al itinerario y deja constancia de quién lo validó y quién lo aprobó.

Cuando el viaje ya está en marcha y una actividad no puede hacerse, el sistema recorre la red de atracciones y propone alternativas que todavía llegan a tiempo, con la ruta más rápida y la más barata.

## Cómo recorrer esta guía

La guía está pensada para leerse en orden, como un recorrido. Cada página termina con un enlace a la siguiente.

1. [Roles](/docs/roles): quién usa el sistema y qué puede hacer cada uno.
2. [Generador de itinerarios](/docs/generador): cómo se eligen, ordenan y programan las actividades. Incluye un ejemplo para probar.
3. [Alternativas en ruta](/docs/alternativas): la red de atracciones y la búsqueda con Dijkstra.
4. [Modelo de datos](/docs/modelo-de-datos): el diseño de la base de datos.
5. [Reportes](/docs/reportes): las seis consultas que pide el enunciado.
6. [Arquitectura y calidad](/docs/arquitectura): capas, patrones de diseño, seguridad y pruebas.
7. [Referencia de la API](/docs/api): todos los endpoints, generados del código y listos para probar.
8. [Puesta en marcha](/docs/puesta-en-marcha): cómo levantarlo en local y cómo se despliega.

## Dónde está cada cosa

| Recurso | Enlace |
| --- | --- |
| Aplicación | [astarship.vercel.app](https://astarship.vercel.app) |
| API | [astarship.onrender.com](https://astarship.onrender.com/docs) |
| Código | [github.com/alfonsotejeda/astarship](https://github.com/alfonsotejeda/astarship) |
| Requisitos | [docs/requisitos.md](https://github.com/alfonsotejeda/astarship/blob/main/docs/requisitos.md) |
| Informe de diseño de la base de datos | [docs/Informe/informe.pdf](https://github.com/alfonsotejeda/astarship/blob/main/docs/Informe/informe.pdf) |

> La API está en el plan gratuito de Render, que se duerme tras un rato sin uso. La primera petición puede tardar alrededor de un minuto mientras arranca; después responde al instante.
