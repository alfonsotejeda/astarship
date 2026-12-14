# Modelo de datos

La base de datos se diseñó primero como un modelo conceptual relacional extendido (MERX) y de ahí se derivó el esquema que hoy crean las migraciones de Alembic sobre PostgreSQL. El detalle completo, con la demostración de la tercera forma normal, está en el [informe de diseño](https://github.com/alfonsotejeda/astarship/blob/main/docs/Informe/informe.pdf).

## Entidades

Los cuatro roles son especializaciones de `User`: comparten su llave y cada uno añade lo suyo, como la especialidad del guía o la edad del turista. La partición es total y disjunta, así que cada cuenta tiene exactamente un rol.

![Entidades del MERX](entities)

## Interrelaciones

![Interrelaciones del MERX](relations)

## Agregaciones

Buena parte del dominio vive en interrelaciones con atributos propios. Las más importantes:

| Agregación | Une | Guarda |
| --- | --- | --- |
| Itinerary Composition | Itinerario y actividad | Orden, día y hora de inicio (RF-16) |
| Proportion Type y Proportion Category | Itinerario con tipo o categoría | El porcentaje pedido al generar (RF-15) |
| Authorization | Guía y paquete | Si puede generar, validar o ambas |
| Itinerary Validation e Itinerary Approval | Itinerario con guía o jefe | Fecha, resultado y observaciones |
| Assignment | Itinerario y turista | Fecha y estado del recorrido |
| Visit | Asignación y actividad del itinerario | Estado, valoración y comentario |
| Modification Request | Asignación y guía | Descripción, estado y resultado del cambio |

Assignment e Itinerary Composition participan a su vez en otras relaciones (Visit y Modification Request), por eso se tratan como entidades con identidad propia.

![Agregaciones del MERX](aggregation)

## Restricciones que no caben en una llave

Algunas reglas no se pueden expresar con llaves foráneas y se comprueban en los servicios del backend:

- Solo se registra una visita a una actividad que forme parte del itinerario asignado al turista. Esta sí la garantiza una llave foránea compuesta sobre Itinerary Composition.
- Un itinerario solo se asigna si está aprobado y su paquete también.
- Un turista no recibe dos itinerarios del mismo paquete (RN-04).
- Un guía solo clasifica sus propias actividades (RN-01) y solo valida en los paquetes donde tiene permiso (RN-02). Ambas cruzan datos que no están en una sola tabla.
- Una categoría no se borra mientras la use una actividad, la cobertura de un paquete o la proporción de un itinerario. Las llaves de la cobertura y de la proporción borran en cascada, así que sin esta comprobación el borrado se llevaría por delante datos guardados. La API responde con un conflicto (409) que dice qué la usa.

## La red de atracciones no es una tabla

El enunciado pide que la red de tiempos y costos entre atracciones se gestione fuera del esquema relacional (RNF-02). La base de datos solo guarda las coordenadas de cada atracción, y la red se calcula a partir de ellas. Se explica en [Alternativas en ruta](/docs/alternativas).
