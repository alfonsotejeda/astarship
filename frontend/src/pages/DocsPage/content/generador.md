# Generador de itinerarios

El guía fija los criterios y el sistema elige, ordena y programa las actividades. No es un sorteo: cada paso sigue una regla fija, así que los mismos datos dan siempre el mismo itinerario.

## Qué decide el guía

| Parámetro | Qué es |
| --- | --- |
| Paquete | Debe estar aprobado y el guía debe poder generar en él (RN-02). |
| Días | En cuántos días se reparte el viaje. No puede haber más días que actividades. |
| Cantidad | Cuántas actividades lleva el itinerario. En la aplicación, de 4 a 30. |
| Proporción por tipo | Qué porcentaje es visita, excursión o taller. La suma no puede pasar de 100. |
| Cobertura de categorías | Qué categorías del paquete deben aparecer y con qué peso. |
| Candidatas | Las actividades entre las que elegir. Todas deben estar aprobadas por el administrador. |

Antes de guardar, el guía ve una vista previa: la API genera el itinerario sin guardarlo (`POST /api/itineraries/generate`). Al guardarlo (`POST /api/itineraries`) los criterios se guardan junto al itinerario (RF-15), de modo que cualquiera puede comprobar después si se cumplieron.

## De porcentajes a cuotas

Cada porcentaje se convierte en una cantidad de actividades redondeando a la mitad hacia arriba. En una categoría basta una parte positiva para exigir al menos una actividad, aunque el redondeo diera cero.

```widget-quota
```

Las cuotas de tipo pueden no sumar la cantidad pedida, porque cada tipo se redondea por su lado. El generador no las corrige a escondidas: elige igualmente la cantidad pedida y deja constancia de qué cuota quedó sin cumplir.

## Cómo elige las actividades

La selección es voraz: toma las candidatas de una en una y en cada paso se queda con la que más ayuda a cerrar un hueco. El orden de preferencia es:

1. Una actividad de una **categoría que todavía falta** por cubrir.
2. Una actividad de un **tipo que todavía no llega** a su cuota.
3. Una actividad de un tipo sin cuota, o de uno que aún tiene sitio.

A igualdad, gana la candidata registrada antes. Así, un tipo con proporción cero solo entra si no queda otra opción.

## Cómo la programa

Con las actividades elegidas, el generador arma el horario:

- Ordena las actividades de **más a menos esfuerzo**.
- Las reparte entre los días de forma **intercalada**: la primera al día 1, la segunda al día 2, y así sucesivamente. Cada día empieza con lo más exigente y el esfuerzo queda repartido entre los días.
- Cada día empieza a las **9:00** y deja **30 minutos** de descanso entre actividades.
- Si las actividades de un día no caben antes de medianoche, la generación se rechaza y el guía debe añadir días o quitar actividades.

El orden en que se recorren queda guardado (RF-16), porque la consulta RC-6 analiza cómo se acumula el esfuerzo a lo largo del viaje.

## Los criterios de equilibrio

Junto al itinerario se devuelve qué criterios cumple. La aplicación los muestra en verde o en rojo antes de guardar.

| Criterio | Se cumple cuando |
| --- | --- |
| Cantidad | Hay exactamente tantas actividades como se pidieron. |
| Proporción por tipo | Cada tipo tiene exactamente su cuota. |
| Cobertura de categorías | Cada categoría tiene al menos su cuota. |

Si las candidatas no alcanzan, el itinerario se genera igual y el criterio correspondiente aparece incumplido: el guía decide si lo guarda o cambia los parámetros.
