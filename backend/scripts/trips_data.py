"""What `scripts/seed_trips.py` seeds: places, itineraries, travellers and their trips.

Every person and every rating is made up. The coordinates come from OpenStreetMap (Nominatim).
Each address ends with the city, the same text as the destination of its package.
"""

from dataclasses import dataclass
from datetime import time

from app.models.status import ItineraryStatus, ModificationRequestStatus
from scripts.seed_catalog import HIGH, LOW, MEDIUM, City, Place, Plan


@dataclass(frozen=True)
class Request:
    """A change the tourist asked for, how it ended and the stop it was about (from 0)."""

    description: str
    status: ModificationRequestStatus
    result: str
    stop: int


@dataclass(frozen=True)
class Trip:
    """A finished trip: who, when it started, its rating and comment, and a mark per stop.

    `stops` has one character per stop: its rating from 1 to 5, or "-" if it was skipped.
    """

    tourist: str
    days_ago: int
    rating: int
    comment: str
    stops: str
    request: Request | None = None


@dataclass(frozen=True)
class Route:
    """An itinerary: its package, the percentages asked for and its stops (day, hour, name)."""

    package: str
    status: ItineraryStatus
    types: dict[str, int]
    categories: dict[str, int]
    stops: list[tuple[int, time, str]]
    trips: tuple[Trip, ...] = ()


# More places in the cities the catalog already has
PLACES = [
    Place(
        "Museo de la Ciudad",
        "Calle Tacón 1, La Habana Vieja, La Habana",
        23.13998,
        -82.35003,
        [Plan("Los salones de los Capitanes Generales", "Historia", "visita", LOW, 90)],
    ),
    Place(
        "Castillo de la Real Fuerza",
        "Calle O'Reilly 2, La Habana Vieja, La Habana",
        23.1411,
        -82.34961,
        [Plan("Visita al Castillo de la Real Fuerza", "Historia", "visita", LOW, 60)],
    ),
    Place(
        "Almacenes San José",
        "Avenida del Puerto, San Isidro, La Habana Vieja, La Habana",
        23.13054,
        -82.34889,
        [Plan("Compras de artesanía en San José", "Cultura", "visita", LOW, 90)],
    ),
    Place(
        "Museo del Ron Havana Club",
        "Avenida del Puerto 267, La Habana Vieja, La Habana",
        23.13564,
        -82.34758,
        [Plan("Del azúcar al ron, con degustación", "Gastronomía", "visita", LOW, 60)],
    ),
    Place(
        "Cristo de La Habana",
        "Carretera de La Cabaña, Casablanca, La Habana",
        23.14399,
        -82.34495,
        [Plan("Vista de la bahía desde el Cristo", "Historia", "visita", LOW, 45)],
    ),
    Place(
        "Fusterlandia",
        "Avenida 3ra A, Jaimanitas, Playa, La Habana",
        23.08979,
        -82.48323,
        [
            Plan("Paseo entre los mosaicos de Fusterlandia", "Cultura", "visita", LOW, 90),
            Plan("Taller de mosaico", "Cultura", "taller", LOW, 90),
        ],
    ),
    Place(
        "Finca Vigía",
        "San Francisco de Paula, San Miguel del Padrón, La Habana",
        23.0677,
        -82.29613,
        [Plan("La casa de Hemingway en Finca Vigía", "Historia", "excursion", LOW, 120)],
    ),
    Place(
        "La Terraza de Cojímar",
        "Calle Martí Real 161, Cojímar, La Habana",
        23.16409,
        -82.29411,
        [Plan("Almuerzo marinero en Cojímar", "Gastronomía", "visita", LOW, 90)],
    ),
    Place(
        "Bosque de La Habana",
        "Nuevo Vedado, Plaza de la Revolución, La Habana",
        23.1136,
        -82.40513,
        [Plan("Caminata por el Bosque de La Habana", "Naturaleza", "excursion", MEDIUM, 90)],
    ),
    Place(
        "Jardín Botánico Nacional",
        "Carretera de Expocuba, Boyeros, La Habana",
        22.99127,
        -82.33296,
        [Plan("Recorrido por el Jardín Botánico", "Naturaleza", "excursion", MEDIUM, 180)],
    ),
    Place(
        "Casa Taller Santander",
        "Calle Pepito Tey, Trinidad",
        21.79896,
        -79.97729,
        [Plan("Taller de alfarería en el torno", "Cultura", "taller", LOW, 90)],
    ),
    Place(
        "Casa de la Trova",
        "Calle Patricio Lumumba 29, Trinidad",
        21.80475,
        -79.98318,
        [Plan("Boleros y son en la Casa de la Trova", "Cultura", "visita", LOW, 90)],
    ),
    Place(
        "Jardín Botánico de Viñales",
        "Carretera a Puerto Esperanza, Viñales",
        22.61962,
        -83.70627,
        [Plan("Paseo por el Jardín Botánico de Viñales", "Naturaleza", "visita", LOW, 60)],
    ),
    Place(
        "Valle del Silencio",
        "Valle del Silencio, Viñales",
        22.63251,
        -83.68887,
        [
            Plan("Caminata por el Valle del Silencio", "Naturaleza", "excursion", MEDIUM, 180),
            Plan("Café y miel con una familia campesina", "Gastronomía", "taller", LOW, 60),
        ],
    ),
]

CIENFUEGOS = City(
    destination="Cienfuegos",
    package="Cienfuegos, la Perla del Sur",
    categories=["Historia", "Cultura", "Naturaleza", "Gastronomía"],
    center=(22.1466, -80.4527),
    radius_km=45,
    places=[
        Place(
            "Teatro Tomás Terry",
            "Avenida 56, Parque Martí, Cienfuegos",
            22.14666,
            -80.45271,
            [
                Plan("Visita al Teatro Tomás Terry", "Cultura", "visita", LOW, 60),
            ],
        ),
        Place(
            "Palacio de Valle",
            "Calle 37, Punta Gorda, Cienfuegos",
            22.12135,
            -80.45137,
            [
                Plan("Los salones del Palacio de Valle", "Historia", "visita", LOW, 60),
                Plan("Cóctel al atardecer frente a la bahía", "Gastronomía", "visita", LOW, 60),
                Plan("Taller de cócteles con vista a la bahía", "Gastronomía", "taller", LOW, 60),
            ],
        ),
        Place(
            "Castillo de Jagua",
            "Poblado Castillo de Jagua, Cienfuegos",
            22.06457,
            -80.46429,
            [
                Plan("Cruce en lancha al Castillo de Jagua", "Historia", "excursion", MEDIUM, 150),
            ],
        ),
        Place(
            "Malecón de Cienfuegos",
            "Paseo del Prado, Punta Gorda, Cienfuegos",
            22.13514,
            -80.44968,
            [
                Plan("Paseo por el Malecón de Punta Gorda", "Cultura", "visita", LOW, 60),
            ],
        ),
        Place(
            "Jardín Botánico de Cienfuegos",
            "Circuito Sur, Pepito Tey, Cienfuegos",
            22.12331,
            -80.32388,
            [
                Plan("Las palmas del Jardín Botánico", "Naturaleza", "excursion", MEDIUM, 150),
            ],
        ),
        Place(
            "Laguna Guanaroca",
            "Arimao, Cienfuegos",
            22.06447,
            -80.39382,
            [
                Plan("Flamencos en la Laguna Guanaroca", "Naturaleza", "excursion", MEDIUM, 150),
            ],
        ),
        Place(
            "Playa Rancho Luna",
            "Carretera a Rancho Luna, Cienfuegos",
            22.03625,
            -80.42084,
            [
                Plan("Baño en Rancho Luna", "Naturaleza", "visita", LOW, 150),
                Plan("Bautizo de buceo en Rancho Luna", "Naturaleza", "taller", HIGH, 120),
            ],
        ),
        Place(
            "El Nicho",
            "Sierra del Escambray, Cumanayagua, Cienfuegos",
            22.03213,
            -80.12107,
            [
                Plan("Cascadas de El Nicho", "Naturaleza", "excursion", HIGH, 240),
            ],
        ),
    ],
)

SANTIAGO = City(
    destination="Santiago de Cuba",
    package="Santiago, ritmo e historia",
    categories=["Historia", "Cultura", "Naturaleza", "Gastronomía"],
    center=(20.0215, -75.8295),
    radius_km=30,
    places=[
        Place(
            "Parque Céspedes",
            "Calle Heredia, centro histórico, Santiago de Cuba",
            20.02149,
            -75.82949,
            [
                Plan("Paseo por el centro de Santiago", "Historia", "excursion", MEDIUM, 120),
            ],
        ),
        Place(
            "Castillo de San Pedro de la Roca",
            "Carretera del Morro, Ciudamar, Santiago de Cuba",
            19.96851,
            -75.87031,
            [
                Plan("Visita al Morro de Santiago", "Historia", "visita", MEDIUM, 120),
            ],
        ),
        Place(
            "Cuartel Moncada",
            "Avenida de los Libertadores, Santiago de Cuba",
            20.02626,
            -75.81999,
            [
                Plan("Visita al Cuartel Moncada", "Historia", "visita", LOW, 90),
            ],
        ),
        Place(
            "Museo Emilio Bacardí",
            "Calle Pío Rosado 552, Santiago de Cuba",
            20.02151,
            -75.82785,
            [
                Plan("Las colecciones del Museo Bacardí", "Cultura", "visita", LOW, 75),
            ],
        ),
        Place(
            "Museo del Carnaval",
            "Calle Pío Rosado, Santiago de Cuba",
            20.02113,
            -75.82747,
            [
                Plan("Conga y percusión en el Museo del Carnaval", "Cultura", "taller", MEDIUM, 60),
            ],
        ),
        Place(
            "Museo del Ron de Santiago",
            "Calle Bartolomé Masó 358, Santiago de Cuba",
            20.02039,
            -75.82765,
            [
                Plan("Cata de ron santiaguero", "Gastronomía", "visita", LOW, 45),
            ],
        ),
        Place(
            "Cementerio Santa Ifigenia",
            "Avenida Crombet, Santiago de Cuba",
            20.03591,
            -75.84079,
            [
                Plan("Cambio de guardia en Santa Ifigenia", "Historia", "visita", LOW, 60),
            ],
        ),
        Place(
            "Basílica del Cobre",
            "El Cobre, Santiago de Cuba",
            20.05074,
            -75.94909,
            [
                Plan("Visita al Santuario del Cobre", "Cultura", "excursion", LOW, 150),
            ],
        ),
        Place(
            "La Gran Piedra",
            "Carretera de la Gran Piedra, Santiago de Cuba",
            20.01132,
            -75.62708,
            [
                Plan("Ascenso a la Gran Piedra", "Naturaleza", "excursion", HIGH, 180),
            ],
        ),
        Place(
            "Cafetal La Isabelica",
            "Carretera de la Gran Piedra, Santiago de Cuba",
            20.0056,
            -75.61803,
            [
                Plan("Del grano a la taza en La Isabelica", "Gastronomía", "taller", LOW, 75),
            ],
        ),
    ],
)

NEW_CITIES = [CIENFUEGOS, SANTIAGO]

# Packages over the places of La Habana (name, categories); the second waits for the manager
HEMINGWAY = ("La Habana de Hemingway", ["Historia", "Gastronomía"])
GREEN_HAVANA = ("La Habana verde", ["Naturaleza"])

# Activities that wait for an admin: the attraction where each takes place, and the activity
PENDING_ACTIVITIES = [
    ("Plaza de la Catedral", Plan("Fotografía nocturna", "Cultura", "taller", LOW, 90)),
    ("Bosque de La Habana", Plan("Observación de aves", "Naturaleza", "visita", LOW, 90)),
    ("Parque Céspedes", Plan("Taller de son santiaguero", "Cultura", "taller", MEDIUM, 90)),
]

# The travel groups, with the age of each traveller
GROUPS = {
    "Grupo Cuba de otoño": {
        "Lucía Gómez": 34,
        "Marco Ruiz": 41,
        "Elena Soto": 29,
        "Pedro Valdés": 52,
    },
    "Amigos de la fotografía": {
        "Carla Méndez": 26,
        "Nadia Ríos": 38,
        "Tomás Vega": 45,
        "Inés Prado": 31,
    },
    "Viajeros sin prisa": {
        "Jorge Ibáñez": 63,
        "Hugo Salas": 57,
        "Vera Lago": 23,
        "Óscar Peña": 48,
    },
}

# Bookings that wait for an admin to assign an itinerary: who, package, days until the start
PENDING_BOOKINGS = [
    ("Vera Lago", "Valle de Viñales", 30),
    ("Tomás Vega", "La Habana clásica", 21),
    ("Carla Méndez", "Santiago, ritmo e historia", 45),
]

REJECTION = "La cena no puede ir al mediodía, y el ballet empieza por la noche."

ROUTES = [
    Route(
        "La Habana clásica",
        ItineraryStatus.APPROVED,
        {"visita": 75, "excursion": 25},
        {"Historia": 50, "Cultura": 25, "Gastronomía": 25},
        [
            (1, time(9), "Paseo por las plazas de La Habana Vieja"),
            (1, time(12), "Visita a la Catedral de La Habana"),
            (1, time(13, 15), "Almuerzo en Sloppy Joe's"),
            (1, time(15), "Arte cubano en Bellas Artes"),
            (2, time(9, 30), "Visita guiada al Capitolio"),
            (2, time(11, 30), "Daiquirí en El Floridita"),
            (2, time(15), "Recorrido en coche clásico hasta la Plaza de la Revolución"),
            (2, time(20, 30), "Ceremonia del cañonazo de las nueve"),
        ],
        (
            Trip(
                "Lucía Gómez",
                30,
                5,
                "Dos días muy bien aprovechados.",
                "54455455",
            ),
            Trip(
                "Marco Ruiz",
                30,
                4,
                "El cañonazo, imprescindible.",
                "443-4455",
            ),
            Trip(
                "Carla Méndez",
                41,
                4,
                "El coche clásico es una gozada.",
                "55345544",
            ),
        ),
    ),
    Route(
        "La Habana clásica",
        ItineraryStatus.APPROVED,
        {"visita": 67, "taller": 33},
        {"Cultura": 56, "Gastronomía": 33, "Historia": 11},
        [
            (1, time(10), "Paseo entre los mosaicos de Fusterlandia"),
            (1, time(12), "Taller de mosaico"),
            (1, time(20), "Noche en la Fábrica de Arte Cubano"),
            (2, time(9, 30), "Los salones de los Capitanes Generales"),
            (2, time(11, 30), "Del azúcar al ron, con degustación"),
            (2, time(14), "Compras de artesanía en San José"),
            (3, time(10), "Taller de percusión afrocubana"),
            (3, time(13), "Clase de coctelería cubana"),
            (3, time(19), "Cena en La Guarida"),
        ],
        (
            Trip(
                "Elena Soto",
                22,
                5,
                "Los talleres son lo mejor.",
                "55444-555",
            ),
            Trip(
                "Nadia Ríos",
                27,
                4,
                "Tres días con ritmo tranquilo.",
                "544355455",
            ),
        ),
    ),
    Route(
        "La Habana clásica",
        ItineraryStatus.APPROVED,
        {"visita": 83, "taller": 17},
        {"Historia": 67, "Gastronomía": 33},
        [
            (1, time(9), "Visita al Castillo de la Real Fuerza"),
            (1, time(10, 30), "Vista de la bahía desde el Cristo"),
            (1, time(11, 45), "Recorrido por el Castillo del Morro"),
            (1, time(14), "Mojito en La Bodeguita del Medio"),
            (1, time(16), "Clase de coctelería cubana"),
            (1, time(20, 30), "Ceremonia del cañonazo de las nueve"),
        ],
        (
            Trip(
                "Jorge Ibáñez",
                24,
                4,
                "Mucha historia en un solo día.",
                "444345",
            ),
            Trip(
                "Hugo Salas",
                24,
                4,
                "El guía se adaptó a mi ritmo.",
                "5-4455",
                Request(
                    "El Cristo tiene muchas escaleras. ¿Hay otra opción?",
                    ModificationRequestStatus.RESOLVED,
                    "El grupo subió y Hugo esperó en el paseo de la bahía.",
                    1,
                ),
            ),
        ),
    ),
    Route(
        "La Habana de Hemingway",
        ItineraryStatus.APPROVED,
        {"visita": 50, "excursion": 50},
        {"Historia": 50, "Gastronomía": 50},
        [
            (1, time(9), "La casa de Hemingway en Finca Vigía"),
            (1, time(12), "Almuerzo marinero en Cojímar"),
            (1, time(15), "Ruta de Hemingway por La Habana Vieja"),
            (1, time(18), "Daiquirí en El Floridita"),
        ],
        (
            Trip(
                "Pedro Valdés",
                16,
                4,
                "Para quien haya leído El viejo y el mar.",
                "5434",
            ),
            Trip(
                "Jorge Ibáñez",
                35,
                5,
                "Finca Vigía parece detenida en el tiempo.",
                "5545",
            ),
            Trip(
                "Hugo Salas",
                35,
                4,
                "La ruta a pie se hace larga con calor.",
                "44-5",
            ),
        ),
    ),
    Route(
        "Trinidad colonial",
        ItineraryStatus.APPROVED,
        {"visita": 57, "excursion": 29, "taller": 14},
        {"Cultura": 43, "Historia": 29, "Gastronomía": 14, "Naturaleza": 14},
        [
            (1, time(9), "Paseo por el centro histórico de Trinidad"),
            (1, time(11, 30), "Visita al Museo Romántico"),
            (1, time(13), "Canchánchara con música en vivo"),
            (1, time(15), "Taller de alfarería en el torno"),
            (1, time(21), "Noche de salsa en la escalinata"),
            (2, time(9), "Senderismo al Salto del Caburní"),
            (2, time(16), "Subida al campanario de San Francisco"),
        ],
        (
            Trip(
                "Elena Soto",
                12,
                4,
                "La subida al salto es dura.",
                "5455534",
                Request(
                    "¿Podemos acortar la caminata al salto? Tengo la rodilla resentida.",
                    ModificationRequestStatus.RESOLVED,
                    "Se hizo el tramo corto, hasta el mirador.",
                    5,
                ),
            ),
            Trip(
                "Marco Ruiz",
                12,
                4,
                "Trinidad enamora.",
                "54545-4",
            ),
            Trip(
                "Tomás Vega",
                20,
                3,
                "El primer día es muy intenso.",
                "445532-",
            ),
        ),
    ),
    Route(
        "Trinidad colonial",
        ItineraryStatus.APPROVED,
        {"visita": 40, "excursion": 40, "taller": 20},
        {"Naturaleza": 40, "Historia": 20, "Cultura": 20, "Gastronomía": 20},
        [
            (1, time(9), "Excursión a caballo por el Valle de los Ingenios"),
            (1, time(13), "Subida a la Torre Manaca Iznaga"),
            (1, time(20, 30), "Boleros y son en la Casa de la Trova"),
            (2, time(9, 30), "Día de playa en Ancón"),
            (2, time(17), "Taller de canchánchara: miel, limón y aguardiente"),
        ],
        (
            Trip(
                "Inés Prado",
                19,
                5,
                "Equilibrio perfecto entre campo y playa.",
                "55455",
            ),
            Trip(
                "Vera Lago",
                19,
                4,
                "La playa, lo mejor.",
                "4-453",
            ),
        ),
    ),
    Route(
        "Trinidad colonial",
        ItineraryStatus.APPROVED,
        {"visita": 50, "excursion": 25, "taller": 25},
        {"Cultura": 38, "Historia": 25, "Naturaleza": 25, "Gastronomía": 12},
        [
            (1, time(9), "Museo Histórico Municipal y su mirador"),
            (1, time(11), "Clase de salsa"),
            (1, time(13, 30), "Canchánchara con música en vivo"),
            (2, time(9), "Excursión a caballo por el Valle de los Ingenios"),
            (2, time(14), "Subida a la Torre Manaca Iznaga"),
            (2, time(21), "Noche de salsa en la escalinata"),
            (3, time(9, 30), "Día de playa en Ancón"),
            (3, time(17), "Taller de alfarería en el torno"),
        ],
        (
            Trip(
                "Carla Méndez",
                15,
                5,
                "Aprendí a bailar y a usar el torno.",
                "54545455",
            ),
        ),
    ),
    Route(
        "Valle de Viñales",
        ItineraryStatus.APPROVED,
        {"visita": 43, "excursion": 43, "taller": 14},
        {"Naturaleza": 57, "Cultura": 29, "Gastronomía": 14},
        [
            (1, time(9), "Vista del valle desde Los Jazmines"),
            (1, time(10, 15), "Ruta a caballo entre vegas de tabaco"),
            (1, time(13, 45), "Cómo se tuerce un puro"),
            (1, time(16), "Visita al Mural de la Prehistoria"),
            (2, time(9), "Caminata por el Valle del Silencio"),
            (2, time(12, 45), "Almuerzo campesino en El Paraíso"),
            (2, time(15, 30), "Paseo en bote por la Cueva del Indio"),
        ],
        (
            Trip(
                "Lucía Gómez",
                8,
                5,
                "El almuerzo, de diez.",
                "5543454",
            ),
            Trip(
                "Óscar Peña",
                14,
                4,
                "Paisajes únicos.",
                "4454-45",
            ),
        ),
    ),
    Route(
        "Valle de Viñales",
        ItineraryStatus.APPROVED,
        {"visita": 50, "excursion": 25, "taller": 25},
        {"Naturaleza": 50, "Cultura": 25, "Gastronomía": 25},
        [
            (1, time(9), "Paseo en bote por la Cueva del Indio"),
            (1, time(10, 30), "Visita al Mural de la Prehistoria"),
            (1, time(12, 30), "Almuerzo campesino en El Paraíso"),
            (1, time(15), "Taller de agricultura ecológica"),
        ],
        (
            Trip(
                "Nadia Ríos",
                10,
                4,
                "Ideal si solo tienes un día.",
                "4354",
            ),
            Trip(
                "Tomás Vega",
                10,
                5,
                "La comida y el taller, geniales.",
                "5455",
            ),
        ),
    ),
    Route(
        "Cienfuegos, la Perla del Sur",
        ItineraryStatus.APPROVED,
        {"visita": 57, "excursion": 29, "taller": 14},
        {"Cultura": 29, "Historia": 29, "Naturaleza": 28, "Gastronomía": 14},
        [
            (1, time(9), "Visita al Teatro Tomás Terry"),
            (1, time(10, 30), "Los salones del Palacio de Valle"),
            (1, time(13), "Cruce en lancha al Castillo de Jagua"),
            (1, time(18, 30), "Paseo por el Malecón de Punta Gorda"),
            (2, time(9), "Flamencos en la Laguna Guanaroca"),
            (2, time(13), "Baño en Rancho Luna"),
            (2, time(17, 30), "Taller de cócteles con vista a la bahía"),
        ],
        (
            Trip(
                "Vera Lago",
                28,
                5,
                "Ver los flamencos fue increíble.",
                "5543555",
            ),
            Trip(
                "Pedro Valdés",
                28,
                4,
                "Una ciudad muy elegante.",
                "445-344",
                Request(
                    "¿Se puede adelantar el cruce al castillo?",
                    ModificationRequestStatus.DENIED,
                    "La lancha tiene horario fijo.",
                    2,
                ),
            ),
        ),
    ),
    Route(
        "Cienfuegos, la Perla del Sur",
        ItineraryStatus.APPROVED,
        {"visita": 40, "excursion": 40, "taller": 20},
        {"Naturaleza": 60, "Cultura": 20, "Gastronomía": 20},
        [
            (1, time(9), "Cascadas de El Nicho"),
            (1, time(17), "Cóctel al atardecer frente a la bahía"),
            (2, time(9), "Las palmas del Jardín Botánico"),
            (2, time(13), "Bautizo de buceo en Rancho Luna"),
            (2, time(18, 30), "Paseo por el Malecón de Punta Gorda"),
        ],
        (
            Trip(
                "Inés Prado",
                33,
                4,
                "El Nicho cansa, pero compensa.",
                "35425",
            ),
            Trip(
                "Óscar Peña",
                33,
                3,
                "Demasiado esfuerzo para mí.",
                "-4435",
            ),
        ),
    ),
    Route(
        "Santiago, ritmo e historia",
        ItineraryStatus.APPROVED,
        {"visita": 57, "excursion": 29, "taller": 14},
        {"Historia": 43, "Cultura": 43, "Gastronomía": 14},
        [
            (1, time(9), "Paseo por el centro de Santiago"),
            (1, time(11, 30), "Las colecciones del Museo Bacardí"),
            (1, time(13, 30), "Cata de ron santiaguero"),
            (1, time(15), "Conga y percusión en el Museo del Carnaval"),
            (1, time(17), "Visita al Morro de Santiago"),
            (2, time(9), "Visita al Santuario del Cobre"),
            (2, time(13), "Cambio de guardia en Santa Ifigenia"),
        ],
        (
            Trip(
                "Hugo Salas",
                13,
                5,
                "Santiago tiene otra alegría.",
                "5455443",
            ),
            Trip(
                "Elena Soto",
                36,
                5,
                "La conga, inolvidable.",
                "55454-4",
            ),
            Trip(
                "Marco Ruiz",
                36,
                4,
                "Primer día muy completo.",
                "4445535",
            ),
        ),
    ),
    Route(
        "Valle de Viñales",
        ItineraryStatus.VALIDATED,
        {"visita": 50, "excursion": 25, "taller": 25},
        {"Naturaleza": 50, "Cultura": 25, "Gastronomía": 25},
        [
            (1, time(9), "Paseo por el pueblo de Viñales"),
            (1, time(10, 30), "Paseo por el Jardín Botánico de Viñales"),
            (1, time(12, 15), "Café y miel con una familia campesina"),
            (1, time(15), "Espeleología en la Gran Caverna de Santo Tomás"),
        ],
    ),
    Route(
        "Santiago, ritmo e historia",
        ItineraryStatus.VALIDATED,
        {"visita": 50, "excursion": 25, "taller": 25},
        {"Naturaleza": 25, "Gastronomía": 25, "Historia": 25, "Cultura": 25},
        [
            (1, time(8, 30), "Ascenso a la Gran Piedra"),
            (1, time(12), "Del grano a la taza en La Isabelica"),
            (1, time(15), "Visita al Cuartel Moncada"),
            (1, time(17), "Las colecciones del Museo Bacardí"),
        ],
    ),
    Route(
        "La Habana clásica",
        ItineraryStatus.PENDING,
        {"visita": 75, "taller": 25},
        {"Historia": 50, "Gastronomía": 50},
        [
            (1, time(9), "Recorrido por el Castillo del Morro"),
            (1, time(11), "Vista de la bahía desde el Cristo"),
            (1, time(14), "Helado en Coppelia"),
            (1, time(16), "Clase de coctelería cubana"),
        ],
    ),
    Route(
        "Cienfuegos, la Perla del Sur",
        ItineraryStatus.PENDING,
        {"visita": 50, "excursion": 25, "taller": 25},
        {"Cultura": 25, "Historia": 25, "Gastronomía": 25, "Naturaleza": 25},
        [
            (1, time(9), "Visita al Teatro Tomás Terry"),
            (1, time(10, 30), "Los salones del Palacio de Valle"),
            (1, time(12, 30), "Taller de cócteles con vista a la bahía"),
            (1, time(15), "Flamencos en la Laguna Guanaroca"),
        ],
    ),
    Route(
        "La Habana clásica",
        ItineraryStatus.REJECTED,
        {"visita": 100},
        {"Historia": 34, "Cultura": 33, "Gastronomía": 33},
        [
            (1, time(9), "Visita al Museo de la Revolución"),
            (1, time(12), "Cena en La Guarida"),
            (1, time(15), "Función del Ballet Nacional de Cuba"),
        ],
    ),
]
