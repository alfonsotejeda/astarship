# Reportes

El enunciado enumera seis consultas, que son el criterio de evaluación de Bases de Datos. Cada una tiene su pantalla en la sección Reportes, abierta al administrador, a los guías y al jefe de operaciones.

## Lo que ofrece cada reporte

- **Tabla y gráfico** con los mismos datos (RF-35).
- **Orden por cualquier columna**, en los dos sentidos (RF-37).
- **Exportación a PDF** de la tabla o del gráfico (RF-36). Exportar no es exclusivo de los reportes: el turista también descarga su itinerario en PDF y el administrador la lista de guías.
- **Filtros** por paquete, revisor, itinerario, grupo o fechas, según la consulta.

## Las seis consultas

| Consulta | Qué responde | Filtro | Endpoint |
| --- | --- | --- | --- |
| RC-1 | Itinerarios generados para un paquete, con su creador, su fecha y los parámetros usados. | Paquete | `GET /api/reports/rc1` |
| RC-2 | Actividades más usadas en los itinerarios finales de un paquete, por esfuerzo y categoría. | Paquete | `GET /api/reports/rc2` |
| RC-3 | Itinerarios revisados por un revisor, con la fecha y las observaciones. | Revisor | `GET /api/reports/rc3` |
| RC-4 | Experiencia de los turistas en un itinerario: satisfacción por nivel de esfuerzo. | Itinerario o grupo | `GET /api/reports/rc4` |
| RC-5 | Comparación entre paquetes: reparto por categoría y esfuerzo, y si se cumplieron los criterios de equilibrio. | Conjunto de itinerarios y fechas | `GET /api/reports/rc5` |
| RC-6 | Correlación entre esfuerzo y valoración, las diez actividades con más abandono y cómo valoran quienes pidieron cambios frente a su grupo. | Paquete | `GET /api/reports/rc6` |

## RC-6, la más exigente

RC-6 obliga a que el modelo guarde tres cosas que de otro modo no harían falta:

- Si una visita se hizo o se abandonó, para calcular la tasa de abandono de cada actividad.
- Qué guía creó cada actividad, para mostrarlo junto a las que más se abandonan.
- Qué turistas pidieron una modificación, para comparar su valoración con la media de su grupo de viaje en el mismo paquete.

## Patrón Repository

Las consultas viven en `backend/app/repositories/report.py`, en la clase `ReportRepository`. Solo ella habla con la base de datos y devuelve filas sin procesar. El servicio de reportes hace los cálculos y arma la respuesta, y los endpoints solo delegan en él.

| Rol | Elemento | Responsabilidad |
| --- | --- | --- |
| Repositorio | `ReportRepository` | Ejecuta las consultas de RC-1 a RC-6 y devuelve filas. |
| Cliente | `report_service` | Calcula porcentajes, correlaciones y resúmenes, y construye la respuesta. |
| Consumidor | `/api/reports/rc1` a `rc6` | Comprueba el rol y delega en el servicio. |

Así se puede reescribir una consulta, por ejemplo para optimizarla en SQL, sin tocar el endpoint ni el formato de la respuesta. Es el segundo patrón de diseño que pide RNF-05, junto con Strategy.
