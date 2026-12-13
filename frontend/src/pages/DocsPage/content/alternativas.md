# Alternativas en ruta

A veces una actividad no puede hacerse a la hora prevista: un museo cierra o llueve. El guía pide alternativas y el sistema busca actividades parecidas que el grupo todavía puede alcanzar y terminar a tiempo (RF-33).

## La red de atracciones

Las atracciones forman una red: cada atracción es un nodo y cada par de atracciones a menos de 50 km está unido por una arista con su tiempo y su costo. El enunciado pide que esta red **no sea una tabla** del esquema relacional (RNF-02), así que se construye a partir de las coordenadas de las atracciones, se guarda en memoria y se vuelve a construir cuando alguien crea, edita o borra una atracción.

La distancia es la línea recta entre las dos coordenadas. Con ella, la tarifa decide cómo se va:

| Distancia | Cómo | Tiempo | Costo |
| --- | --- | --- | --- |
| Hasta 1,2 km | A pie | A 1 m/s, el paso de un grupo con paradas | Gratis |
| De 1,2 a 50 km | En taxi | 6 minutos de espera más el trayecto a 20 km/h | 2 USD más 1,5 USD por km |
| Más de 50 km | Sin conexión directa | | |

```widget-tariff
```

Los tiempos y costos son estimaciones del proyecto, no datos reales. No se modelan autobuses, porque harían falta líneas y paradas que el sistema no guarda.

## Dijkstra, dos veces

Desde la atracción donde está el grupo, el sistema calcula el camino mínimo a todas las demás con el algoritmo de Dijkstra. Lo hace dos veces, con dos pesos distintos:

- **La ruta más rápida**, minimizando el tiempo.
- **La ruta más barata**, minimizando el costo.

Una ruta puede encadenar varios tramos: a veces caminar hasta una atracción cercana y tomar un taxi desde allí sale más barato que ir directo.

## Qué se propone

Una alternativa es una actividad aprobada de la **misma categoría y el mismo tipo** que la que se cae, que no sea ella misma ni esté ya en el itinerario del grupo. Para cada una:

1. Si el grupo tiene un tiempo límite, la alternativa solo entra si viajar por la ruta más rápida y hacer la actividad cabe en ese tiempo.
2. La ruta más barata se ofrece solo si también cabe; si no, se omite.
3. Las alternativas se ordenan por la hora a la que terminarían: la primera es la que antes deja libre al grupo.

La búsqueda está en `GET /api/attractions/{id}/alternatives`, con la actividad que se cae, los minutos disponibles y, si lo hay, el itinerario del grupo.

## Por qué el patrón Strategy

El servicio que propone alternativas no sabe qué algoritmo calcula las rutas. Recibe dos estrategias que cumplen la misma interfaz, `RouteStrategy`, con un único método: `routes_from(network, origin)`, que devuelve la ruta mínima a cada atracción alcanzable.

| Rol | Elemento | Responsabilidad |
| --- | --- | --- |
| Estrategia | `RouteStrategy` | Declara `routes_from(network, origin)`. |
| Estrategia concreta | `DijkstraTimeStrategy` | Dijkstra con el tiempo como peso. |
| Estrategia concreta | `DijkstraCostStrategy` | Dijkstra con el costo como peso. |
| Contexto | `AlternativesService` | Filtra las candidatas y combina las dos rutas. |

Cambiar Dijkstra por otra búsqueda, como A*, consiste en escribir otra estrategia: el servicio y el endpoint no cambian.
