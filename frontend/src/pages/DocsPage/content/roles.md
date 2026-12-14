# Roles

Cuatro roles comparten la aplicación. Cada uno ve solo las secciones que le tocan, y la API comprueba el rol en cada petición leyéndolo de la base de datos, no del token.

## Qué hace cada rol

| Rol | Puede |
| --- | --- |
| Administrador | Gestionar las categorías del catálogo base, crear paquetes y elegir sus categorías, dar de alta guías y grupos, cambiar el rol de una cuenta, validar actividades y asignar itinerarios a turistas. |
| Guía | Describir atracciones y actividades, generar itinerarios en los paquetes donde tiene permiso, validar los de otros guías y proponer alternativas cuando una actividad no puede hacerse. |
| Jefe de operaciones | Aprobar o rechazar los itinerarios validados y consultar los reportes. |
| Turista | Registrarse, ver el catálogo de paquetes, seguir su viaje de hoy, valorar las visitas y pedir cambios. |

Quien se registra desde la web entra como turista. Un administrador puede después cambiarle el rol.

## El catálogo base

Las categorías que se usan para clasificar actividades y armar paquetes se gestionan en la sección **Catálogo base**, que solo ve el administrador. Desde ahí las crea, las renombra y las borra. Un nombre nuevo se ve en todas las actividades y paquetes que usan esa categoría.

Una categoría que ya usa alguna actividad, paquete o itinerario no se puede borrar, solo renombrar. Si se intenta, la API lo rechaza y dice qué la está usando, para no dejar datos huérfanos.

La misma pantalla muestra los tipos de actividad (visita, excursión y taller), pero solo para consulta: el enunciado los fija y el generador reparte el itinerario entre esos tres.

## La vida de un itinerario

Un itinerario pasa por varias manos antes de llegar al turista:

1. **Generado.** Un guía autorizado a generar en el paquete lo genera, lo revisa y lo guarda. Queda en estado *pendiente*, con los criterios que usó.
2. **Enviado a revisión.** El guía lo envía. Sigue *pendiente*, pero ya aparece en la cola de revisión.
3. **Validado o rechazado.** Un guía autorizado a validar en ese paquete lo revisa. Si lo acepta pasa a *validado*; si no, a *rechazado*, con sus observaciones.
4. **Aprobado o rechazado.** El jefe de operaciones decide sobre los validados. También puede pedir otro bajo sus criterios (RF-20), lo que rechaza este. Solo un itinerario *aprobado* es válido (RN-07).
5. **Asignado.** El administrador lo asigna a turistas o a un grupo de viaje entero. Asignar a un grupo es asignar a cada uno de sus miembros.

## Permisos por paquete

Un guía no tiene los mismos permisos en todos los paquetes. Para cada paquete se registra si puede **generar**, **validar** o ambas cosas (RF-09). Así, quien añade actividades al banco no tiene por qué ser quien arma el itinerario, tal como describe el enunciado.

## Reglas que el sistema no deja romper

| Regla | Qué significa |
| --- | --- |
| RN-01 | Un guía solo clasifica (categoría, tipo, esfuerzo) las actividades que él describió. |
| RN-02 | Un guía solo genera o valida itinerarios de paquetes en los que está autorizado, y según el tipo de autorización. |
| RN-03 | No pueden existir actividades duplicadas: la base de datos no admite dos con el mismo nombre en la misma atracción, y el administrador valida cada actividad antes de que se pueda usar. |
| RN-04 | Un turista no recibe dos itinerarios del mismo paquete. |
| RN-05 | Un itinerario pertenece a un único paquete; un paquete puede tener varios itinerarios. |
| RN-06 | El orden de las actividades dentro de un itinerario se conserva. |
| RN-07 | Un itinerario no es válido hasta que el jefe de operaciones lo aprueba. |
| RN-08 | El guía que atiende una solicitud de cambio puede ser distinto del asignado al turista. |
