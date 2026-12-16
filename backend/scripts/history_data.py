"""What `scripts/seed_history.py` seeds: more guides, seven destinations and a year of trips.

Every person and every rating is made up. The coordinates come from OpenStreetMap (Nominatim).
Each address ends with the city, the same text as the destination of its package.
"""

from dataclasses import dataclass

from app.models.status import ItineraryStatus
from scripts.seed_catalog import HIGH, LOW, MEDIUM, City, Place, Plan


@dataclass(frozen=True)
class Tour:
    """An itinerary: its package, when it was created and the activities of each day, in order.

    `guide` says which of the two guides of the destination wrote it, 0 or 1; the other one
    reviews it. `observations` explains a rejection.
    """

    package: str
    status: ItineraryStatus
    created_days_ago: int
    guide: int
    days: list[list[str]]
    observations: str | None = None


# The guides: the first part of their email and their specialty
GUIDES = {
    "Giovanni Vázquez": ("giovanni", "Costa y buceo"),
    "Cristian Pedro": ("cristian", "Aves y humedales"),
    "Marisol Acosta": ("marisol", "Arquitectura colonial"),
    "Daniela Fonseca": ("daniela", "Arqueología"),
    "Ernesto Valdivia": ("ernesto", "Montaña y senderismo"),
    "Lianet Cabrera": ("lianet", "Arte y música"),
}

VARADERO = City(
    destination="Varadero",
    package="Varadero, sol y mar",
    categories=["Naturaleza", "Cultura", "Gastronomía"],
    center=(23.1535, -81.252),
    radius_km=30,
    places=[
        Place(
            "Playa de Varadero",
            "Avenida 1ra, Varadero",
            23.15261,
            -81.25684,
            [
                Plan("Mañana de playa en Varadero", "Naturaleza", "visita", LOW, 180),
                Plan("Clase de vela ligera", "Naturaleza", "taller", MEDIUM, 90),
            ],
        ),
        Place(
            "Parque Josone",
            "Avenida 1ra y Calle 58, Varadero",
            23.15159,
            -81.25132,
            [
                Plan("Paseo en bote por el Parque Josone", "Naturaleza", "visita", LOW, 60),
            ],
        ),
        Place(
            "Mansión Xanadú",
            "Autopista Sur, Varadero",
            23.17341,
            -81.21536,
            [
                Plan("Visita a la Mansión Xanadú", "Cultura", "visita", LOW, 60),
                Plan("Merienda en el mirador de Xanadú", "Gastronomía", "visita", LOW, 60),
            ],
        ),
        Place(
            "Reserva Ecológica Varahicacos",
            "Autopista Sur, Punta Hicacos, Varadero",
            23.19396,
            -81.15307,
            [
                Plan(
                    "Sendero de los cactus en Varahicacos",
                    "Naturaleza",
                    "excursion",
                    MEDIUM,
                    120,
                ),
            ],
        ),
        Place(
            "Playa Coral",
            "Vía Blanca, Carbonera, Varadero",
            23.08874,
            -81.45467,
            [
                Plan("Buceo con máscara en Playa Coral", "Naturaleza", "excursion", MEDIUM, 150),
            ],
        ),
        Place(
            "Cueva de Saturno",
            "Carretera del Aeropuerto, Varadero",
            23.07063,
            -81.43663,
            [
                Plan("Baño en la Cueva de Saturno", "Naturaleza", "excursion", MEDIUM, 90),
            ],
        ),
        Place(
            "Casa del Ron",
            "Avenida 1ra y Calle 63, Varadero",
            23.15468,
            -81.24813,
            [
                Plan("Cata de rones en Varadero", "Gastronomía", "taller", LOW, 60),
            ],
        ),
    ],
)

MATANZAS = City(
    destination="Matanzas",
    package="Matanzas, la Atenas de Cuba",
    categories=["Naturaleza", "Cultura", "Historia", "Gastronomía"],
    center=(23.0461, -81.5738),
    radius_km=20,
    places=[
        Place(
            "Cuevas de Bellamar",
            "Carretera a las Cuevas, Matanzas",
            23.02543,
            -81.54207,
            [
                Plan("Recorrido por las Cuevas de Bellamar", "Naturaleza", "excursion", MEDIUM, 90),
            ],
        ),
        Place(
            "Teatro Sauto",
            "Plaza de la Vigía, Matanzas",
            23.0461,
            -81.57381,
            [
                Plan("Visita al Teatro Sauto", "Cultura", "visita", LOW, 60),
                Plan("Concierto de danzón en el Sauto", "Cultura", "visita", LOW, 120),
            ],
        ),
        Place(
            "Museo Farmacéutico",
            "Calle Milanés, Matanzas",
            23.04659,
            -81.57864,
            [
                Plan("Visita al Museo Farmacéutico", "Historia", "visita", LOW, 60),
            ],
        ),
        Place(
            "Ermita de Monserrate",
            "Loma de Simpson, Matanzas",
            23.0583,
            -81.5888,
            [
                Plan("Mirador de la Ermita de Monserrate", "Historia", "visita", MEDIUM, 60),
            ],
        ),
        Place(
            "Castillo de San Severino",
            "Avenida del Muelle, Matanzas",
            23.05598,
            -81.55934,
            [
                Plan("La Ruta del Esclavo en San Severino", "Historia", "excursion", LOW, 120),
            ],
        ),
        Place(
            "Puente de Bacunayagua",
            "Vía Blanca, Matanzas",
            23.13234,
            -81.68015,
            [
                Plan("Vista desde el Puente de Bacunayagua", "Naturaleza", "visita", LOW, 45),
                Plan("Piña colada en Bacunayagua", "Gastronomía", "visita", LOW, 45),
            ],
        ),
        Place(
            "Ediciones Vigía",
            "Plaza de la Vigía, Matanzas",
            23.04539,
            -81.57438,
            [
                Plan("Taller de libros hechos a mano", "Cultura", "taller", LOW, 90),
            ],
        ),
        Place(
            "Parque de la Libertad",
            "Centro histórico, Matanzas",
            23.04705,
            -81.57833,
            [
                Plan("Taller de rumba matancera", "Cultura", "taller", MEDIUM, 90),
            ],
        ),
        Place(
            "Río Canímar",
            "Río Canímar, Matanzas",
            22.94105,
            -81.49306,
            [
                Plan("Paseo en lancha por el río Canímar", "Naturaleza", "excursion", LOW, 150),
            ],
        ),
    ],
)

ZAPATA = City(
    destination="Ciénaga de Zapata",
    package="Ciénaga de Zapata salvaje",
    categories=["Naturaleza", "Historia", "Gastronomía"],
    center=(22.28, -81.2),
    radius_km=40,
    places=[
        Place(
            "Laguna del Tesoro",
            "La Boca, Ciénaga de Zapata",
            22.3503,
            -81.11372,
            [
                Plan(
                    "Travesía en lancha por la Laguna del Tesoro",
                    "Naturaleza",
                    "excursion",
                    LOW,
                    120,
                ),
            ],
        ),
        Place(
            "Aldea de Guamá",
            "Laguna del Tesoro, Ciénaga de Zapata",
            22.36751,
            -81.16408,
            [
                Plan("La aldea taína de Guamá", "Historia", "visita", LOW, 60),
            ],
        ),
        Place(
            "Criadero de cocodrilos",
            "Carretera a Playa Larga, Ciénaga de Zapata",
            22.34218,
            -81.17841,
            [
                Plan("Visita al criadero de cocodrilos", "Naturaleza", "visita", LOW, 60),
            ],
        ),
        Place(
            "Las Salinas",
            "Las Salinas, Ciénaga de Zapata",
            22.11092,
            -81.2815,
            [
                Plan("Aves y flamencos en Las Salinas", "Naturaleza", "excursion", MEDIUM, 180),
            ],
        ),
        Place(
            "Playa Larga",
            "Playa Larga, Ciénaga de Zapata",
            22.2803,
            -81.19987,
            [
                Plan("Tarde de playa en Playa Larga", "Naturaleza", "visita", LOW, 120),
                Plan("Taller de carbón y vida cenaguera", "Historia", "taller", MEDIUM, 90),
            ],
        ),
        Place(
            "Cueva de los Peces",
            "Carretera a Playa Girón, Ciénaga de Zapata",
            22.16648,
            -81.13647,
            [
                Plan("Nado en la Cueva de los Peces", "Naturaleza", "excursion", MEDIUM, 90),
            ],
        ),
        Place(
            "Punta Perdiz",
            "Carretera a Playa Girón, Ciénaga de Zapata",
            22.11477,
            -81.11623,
            [
                Plan("Bautizo de buceo en Punta Perdiz", "Naturaleza", "taller", HIGH, 120),
            ],
        ),
        Place(
            "Museo Girón",
            "Playa Girón, Ciénaga de Zapata",
            22.06788,
            -81.03337,
            [
                Plan("Visita al Museo Girón", "Historia", "visita", LOW, 75),
            ],
        ),
        Place(
            "Caleta Buena",
            "Caleta Buena, Ciénaga de Zapata",
            22.04419,
            -80.95477,
            [
                Plan("Almuerzo junto al mar en Caleta Buena", "Gastronomía", "visita", LOW, 90),
            ],
        ),
    ],
)

SANTA_CLARA = City(
    destination="Santa Clara",
    package="Santa Clara, corazón de la isla",
    categories=["Historia", "Cultura", "Gastronomía"],
    center=(22.4069, -79.9647),
    radius_km=50,
    places=[
        Place(
            "Memorial Che Guevara",
            "Plaza de la Revolución, Santa Clara",
            22.40244,
            -79.97937,
            [
                Plan("Visita al Memorial Che Guevara", "Historia", "visita", LOW, 90),
            ],
        ),
        Place(
            "Teatro La Caridad",
            "Parque Vidal, Santa Clara",
            22.40747,
            -79.96574,
            [
                Plan("Visita al Teatro La Caridad", "Cultura", "visita", LOW, 60),
            ],
        ),
        Place(
            "Parque Vidal",
            "Parque Vidal, Santa Clara",
            22.40688,
            -79.96474,
            [
                Plan("Paseo guiado por el Parque Vidal", "Cultura", "excursion", LOW, 90),
                Plan("Taller de café criollo", "Gastronomía", "taller", LOW, 60),
            ],
        ),
        Place(
            "Loma del Capiro",
            "Loma del Capiro, Santa Clara",
            22.40831,
            -79.9494,
            [
                Plan("Subida a la Loma del Capiro", "Historia", "excursion", MEDIUM, 90),
            ],
        ),
        Place(
            "El Mejunje",
            "Calle Marta Abreu 12, Santa Clara",
            22.40659,
            -79.96734,
            [
                Plan("Noche en El Mejunje", "Cultura", "visita", LOW, 150),
                Plan("Taller de décima y trova", "Cultura", "taller", LOW, 90),
            ],
        ),
        Place(
            "Museo de Artes Decorativas",
            "Parque Vidal, Santa Clara",
            22.40763,
            -79.96501,
            [
                Plan("Visita al Museo de Artes Decorativas", "Cultura", "visita", LOW, 60),
            ],
        ),
        Place(
            "Monumento al Tren Blindado",
            "Avenida Liberación, Santa Clara",
            22.40965,
            -79.95988,
            [
                Plan("Visita al Tren Blindado", "Historia", "visita", LOW, 60),
            ],
        ),
        Place(
            "Villa de Remedios",
            "Parque Martí, Remedios, Santa Clara",
            22.49506,
            -79.54501,
            [
                Plan("Excursión a la villa de Remedios", "Historia", "excursion", LOW, 180),
            ],
        ),
    ],
)

CAMAGUEY = City(
    destination="Camagüey",
    package="Camagüey, laberinto colonial",
    categories=["Historia", "Gastronomía", "Cultura"],
    center=(21.38, -77.917),
    radius_km=15,
    places=[
        Place(
            "Plaza San Juan de Dios",
            "Plaza San Juan de Dios, Camagüey",
            21.37609,
            -77.91796,
            [
                Plan("Ruta a pie por las plazas de Camagüey", "Historia", "excursion", MEDIUM, 120),
                Plan("Almuerzo criollo en San Juan de Dios", "Gastronomía", "visita", LOW, 90),
            ],
        ),
        Place(
            "Plaza del Carmen",
            "Plaza del Carmen, Camagüey",
            21.37997,
            -77.92336,
            [
                Plan("Las esculturas de la Plaza del Carmen", "Cultura", "visita", LOW, 45),
                Plan("Taller de tinajones de barro", "Cultura", "taller", LOW, 90),
            ],
        ),
        Place(
            "Iglesia de la Soledad",
            "Calle República, Camagüey",
            21.38279,
            -77.91621,
            [
                Plan("Visita a la Iglesia de la Soledad", "Historia", "visita", LOW, 45),
            ],
        ),
        Place(
            "Casino Campestre",
            "Carretera Central, Camagüey",
            21.37587,
            -77.91187,
            [
                Plan("Paseo en bicitaxi al Casino Campestre", "Cultura", "excursion", LOW, 90),
            ],
        ),
        Place(
            "Teatro Principal",
            "Plaza del Teatro, Camagüey",
            21.38369,
            -77.91979,
            [
                Plan("Función del Ballet de Camagüey", "Cultura", "visita", LOW, 120),
            ],
        ),
        Place(
            "Parque Ignacio Agramonte",
            "Centro histórico, Camagüey",
            21.37907,
            -77.91838,
            [
                Plan("Tras los pasos de Agramonte", "Historia", "excursion", LOW, 90),
            ],
        ),
        Place(
            "Plaza de los Trabajadores",
            "Centro histórico, Camagüey",
            21.38232,
            -77.91885,
            [
                Plan("Taller de dulces camagüeyanos", "Gastronomía", "taller", LOW, 75),
            ],
        ),
    ],
)

HOLGUIN = City(
    destination="Holguín",
    package="Holguín, ciudad y costa",
    categories=["Historia", "Cultura", "Naturaleza", "Gastronomía"],
    center=(20.887, -76.263),
    radius_km=60,
    places=[
        Place(
            "Loma de la Cruz",
            "Calle Maceo, Holguín",
            20.9,
            -76.26561,
            [
                Plan("Subida a la Loma de la Cruz", "Historia", "excursion", HIGH, 90),
            ],
        ),
        Place(
            "Museo La Periquera",
            "Parque Calixto García, Holguín",
            20.88767,
            -76.25957,
            [
                Plan("Visita al Museo La Periquera", "Historia", "visita", LOW, 60),
                Plan("Taller de órgano de manigueta", "Cultura", "taller", LOW, 75),
            ],
        ),
        Place(
            "Playa Guardalavaca",
            "Guardalavaca, Banes, Holguín",
            21.11431,
            -75.82277,
            [
                Plan("Día de playa en Guardalavaca", "Naturaleza", "excursion", LOW, 240),
                Plan("Clase de kayak en Guardalavaca", "Naturaleza", "taller", MEDIUM, 90),
            ],
        ),
        Place(
            "Chorro de Maíta",
            "Cuatro Veredas, Banes, Holguín",
            21.08407,
            -75.81609,
            [
                Plan("La aldea aborigen de Chorro de Maíta", "Historia", "visita", LOW, 60),
            ],
        ),
        Place(
            "Cayo Bariay",
            "Rafael Freyre, Holguín",
            21.08338,
            -76.02388,
            [
                Plan("Travesía al Cayo Bariay", "Historia", "excursion", MEDIUM, 180),
            ],
        ),
        Place(
            "Mirador de Mayabe",
            "Alturas de Mayabe, Holguín",
            20.83761,
            -76.19732,
            [
                Plan("Almuerzo en el Mirador de Mayabe", "Gastronomía", "visita", LOW, 90),
            ],
        ),
        Place(
            "Villa de Gibara",
            "Gibara, Holguín",
            21.11007,
            -76.12726,
            [
                Plan("Paseo por la villa blanca de Gibara", "Cultura", "visita", MEDIUM, 120),
            ],
        ),
    ],
)

BARACOA = City(
    destination="Baracoa",
    package="Baracoa, la Primada",
    categories=["Naturaleza", "Historia", "Cultura", "Gastronomía"],
    center=(20.347, -74.499),
    radius_km=30,
    places=[
        Place(
            "El Yunque",
            "Campismo El Yunque, Baracoa",
            20.33963,
            -74.54923,
            [
                Plan("Ascenso al Yunque de Baracoa", "Naturaleza", "excursion", HIGH, 270),
            ],
        ),
        Place(
            "Fuerte Matachín",
            "Calle José Martí, Baracoa",
            20.34204,
            -74.49179,
            [
                Plan("Visita al Fuerte Matachín", "Historia", "visita", LOW, 60),
                Plan("Taller de tejido con fibra de coco", "Cultura", "taller", LOW, 90),
            ],
        ),
        Place(
            "Playa Maguana",
            "Maguana, Baracoa",
            20.46842,
            -74.58623,
            [
                Plan("Baño en Playa Maguana", "Naturaleza", "visita", LOW, 150),
            ],
        ),
        Place(
            "Boca de Yumurí",
            "Boca de Yumurí, Baracoa",
            20.30103,
            -74.29476,
            [
                Plan("El cañón del río Yumurí", "Naturaleza", "excursion", MEDIUM, 180),
            ],
        ),
        Place(
            "Río Toa",
            "Juncal, Baracoa",
            20.37633,
            -74.58359,
            [
                Plan("Balsa por el río Toa", "Naturaleza", "excursion", MEDIUM, 120),
            ],
        ),
        Place(
            "Finca Duaba",
            "Carretera de Moa, Baracoa",
            20.36277,
            -74.53987,
            [
                Plan("Del cacao al chocolate en Finca Duaba", "Gastronomía", "taller", LOW, 90),
                Plan("Almuerzo con leche de coco en Finca Duaba", "Gastronomía", "visita", LOW, 90),
            ],
        ),
        Place(
            "Casa del Chocolate",
            "Calle Antonio Maceo, Baracoa",
            20.34876,
            -74.49763,
            [
                Plan("Merienda en la Casa del Chocolate", "Gastronomía", "visita", LOW, 45),
            ],
        ),
    ],
)

NEW_CITIES = [VARADERO, MATANZAS, ZAPATA, SANTA_CLARA, CAMAGUEY, HOLGUIN, BARACOA]

# More places in La Habana
MORE_HAVANA = [
    Place(
        "Malecón de La Habana",
        "Malecón, Vedado, La Habana",
        23.14507,
        -82.38136,
        [
            Plan("Atardecer en el Malecón habanero", "Cultura", "visita", LOW, 60),
            Plan("Paseo en bicicleta por el Malecón", "Cultura", "excursion", MEDIUM, 120),
            Plan("Taller de fotografía callejera", "Cultura", "taller", MEDIUM, 120),
        ],
    ),
    Place(
        "Castillo de San Salvador de la Punta",
        "Malecón, La Habana Vieja, La Habana",
        23.14621,
        -82.35745,
        [
            Plan("La Punta y la entrada de la bahía", "Historia", "visita", LOW, 45),
        ],
    ),
    Place(
        "Parque Almendares",
        "Avenida 47, Playa, La Habana",
        23.11678,
        -82.40892,
        [
            Plan("Remo en el río Almendares", "Naturaleza", "excursion", MEDIUM, 90),
        ],
    ),
]

# The two guides of each destination
GUIDES_BY_CITY = {
    "La Habana": ("Lianet Cabrera", "Giovanni Vázquez"),
    "Varadero": ("Giovanni Vázquez", "Lianet Cabrera"),
    "Matanzas": ("Giovanni Vázquez", "Marisol Acosta"),
    "Ciénaga de Zapata": ("Cristian Pedro", "Giovanni Vázquez"),
    "Santa Clara": ("Marisol Acosta", "Cristian Pedro"),
    "Camagüey": ("Marisol Acosta", "Daniela Fonseca"),
    "Holguín": ("Daniela Fonseca", "Ernesto Valdivia"),
    "Baracoa": ("Ernesto Valdivia", "Daniela Fonseca"),
}

# Activities that only make sense at night
EVENING = {
    "Atardecer en el Malecón habanero",
    "Cena en La Guarida",
    "Concierto de danzón en el Sauto",
    "Función del Ballet Nacional de Cuba",
    "Función del Ballet de Camagüey",
    "Noche en El Mejunje",
}

TOURS = [
    Tour(
        "Varadero, sol y mar",
        ItineraryStatus.APPROVED,
        348,
        0,
        [
            [
                "Mañana de playa en Varadero",
                "Visita a la Mansión Xanadú",
                "Merienda en el mirador de Xanadú",
            ],
            [
                "Sendero de los cactus en Varahicacos",
                "Paseo en bote por el Parque Josone",
                "Cata de rones en Varadero",
            ],
        ],
    ),
    Tour(
        "Varadero, sol y mar",
        ItineraryStatus.APPROVED,
        250,
        1,
        [
            [
                "Baño en la Cueva de Saturno",
                "Buceo con máscara en Playa Coral",
                "Cata de rones en Varadero",
            ],
            [
                "Clase de vela ligera",
                "Visita a la Mansión Xanadú",
            ],
        ],
    ),
    Tour(
        "Matanzas, la Atenas de Cuba",
        ItineraryStatus.APPROVED,
        340,
        0,
        [
            [
                "Recorrido por las Cuevas de Bellamar",
                "Visita al Museo Farmacéutico",
                "Taller de libros hechos a mano",
                "Concierto de danzón en el Sauto",
            ],
            [
                "La Ruta del Esclavo en San Severino",
                "Mirador de la Ermita de Monserrate",
                "Piña colada en Bacunayagua",
            ],
        ],
    ),
    Tour(
        "Matanzas, la Atenas de Cuba",
        ItineraryStatus.APPROVED,
        210,
        1,
        [
            [
                "Paseo en lancha por el río Canímar",
                "Visita al Teatro Sauto",
                "Taller de rumba matancera",
                "Vista desde el Puente de Bacunayagua",
            ],
        ],
    ),
    Tour(
        "Ciénaga de Zapata salvaje",
        ItineraryStatus.APPROVED,
        335,
        0,
        [
            [
                "Visita al criadero de cocodrilos",
                "Travesía en lancha por la Laguna del Tesoro",
                "La aldea taína de Guamá",
            ],
            [
                "Aves y flamencos en Las Salinas",
                "Tarde de playa en Playa Larga",
                "Taller de carbón y vida cenaguera",
            ],
        ],
    ),
    Tour(
        "Ciénaga de Zapata salvaje",
        ItineraryStatus.APPROVED,
        230,
        1,
        [
            [
                "Nado en la Cueva de los Peces",
                "Bautizo de buceo en Punta Perdiz",
                "Almuerzo junto al mar en Caleta Buena",
                "Visita al Museo Girón",
            ],
        ],
    ),
    Tour(
        "Santa Clara, corazón de la isla",
        ItineraryStatus.APPROVED,
        320,
        0,
        [
            [
                "Visita al Memorial Che Guevara",
                "Visita al Tren Blindado",
                "Taller de café criollo",
                "Subida a la Loma del Capiro",
            ],
            [
                "Excursión a la villa de Remedios",
                "Taller de décima y trova",
                "Noche en El Mejunje",
            ],
        ],
    ),
    Tour(
        "Santa Clara, corazón de la isla",
        ItineraryStatus.APPROVED,
        180,
        1,
        [
            [
                "Paseo guiado por el Parque Vidal",
                "Visita al Teatro La Caridad",
                "Visita al Museo de Artes Decorativas",
                "Taller de café criollo",
                "Visita al Memorial Che Guevara",
            ],
        ],
    ),
    Tour(
        "Camagüey, laberinto colonial",
        ItineraryStatus.APPROVED,
        310,
        0,
        [
            [
                "Ruta a pie por las plazas de Camagüey",
                "Almuerzo criollo en San Juan de Dios",
                "Taller de tinajones de barro",
                "Función del Ballet de Camagüey",
            ],
            [
                "Tras los pasos de Agramonte",
                "Visita a la Iglesia de la Soledad",
                "Taller de dulces camagüeyanos",
            ],
        ],
    ),
    Tour(
        "Camagüey, laberinto colonial",
        ItineraryStatus.APPROVED,
        160,
        1,
        [
            [
                "Paseo en bicitaxi al Casino Campestre",
                "Las esculturas de la Plaza del Carmen",
                "Taller de tinajones de barro",
                "Almuerzo criollo en San Juan de Dios",
            ],
        ],
    ),
    Tour(
        "Holguín, ciudad y costa",
        ItineraryStatus.APPROVED,
        300,
        0,
        [
            [
                "Subida a la Loma de la Cruz",
                "Visita al Museo La Periquera",
                "Almuerzo en el Mirador de Mayabe",
                "Taller de órgano de manigueta",
            ],
            [
                "Día de playa en Guardalavaca",
                "La aldea aborigen de Chorro de Maíta",
            ],
            [
                "Travesía al Cayo Bariay",
                "Paseo por la villa blanca de Gibara",
            ],
        ],
    ),
    Tour(
        "Holguín, ciudad y costa",
        ItineraryStatus.APPROVED,
        190,
        1,
        [
            [
                "Clase de kayak en Guardalavaca",
                "La aldea aborigen de Chorro de Maíta",
            ],
            [
                "Paseo por la villa blanca de Gibara",
                "Travesía al Cayo Bariay",
            ],
        ],
    ),
    Tour(
        "Baracoa, la Primada",
        ItineraryStatus.APPROVED,
        290,
        0,
        [
            [
                "Ascenso al Yunque de Baracoa",
                "Merienda en la Casa del Chocolate",
                "Visita al Fuerte Matachín",
            ],
            [
                "El cañón del río Yumurí",
                "Almuerzo con leche de coco en Finca Duaba",
                "Del cacao al chocolate en Finca Duaba",
            ],
        ],
    ),
    Tour(
        "Baracoa, la Primada",
        ItineraryStatus.APPROVED,
        170,
        1,
        [
            [
                "Balsa por el río Toa",
                "Almuerzo con leche de coco en Finca Duaba",
                "Baño en Playa Maguana",
            ],
            [
                "Visita al Fuerte Matachín",
                "Taller de tejido con fibra de coco",
            ],
        ],
    ),
    Tour(
        "La Habana clásica",
        ItineraryStatus.APPROVED,
        280,
        0,
        [
            [
                "La Punta y la entrada de la bahía",
                "Paseo en bicicleta por el Malecón",
                "Taller de fotografía callejera",
                "Atardecer en el Malecón habanero",
            ],
        ],
    ),
    Tour(
        "La Habana clásica",
        ItineraryStatus.APPROVED,
        150,
        1,
        [
            [
                "Visita al Museo de la Revolución",
                "Arte cubano en Bellas Artes",
                "Función del Ballet Nacional de Cuba",
            ],
            [
                "Visita a la Catedral de La Habana",
                "Cata de cerveza artesanal en la Plaza Vieja",
                "Cena en La Guarida",
            ],
        ],
    ),
    Tour(
        "Varadero, sol y mar",
        ItineraryStatus.VALIDATED,
        5,
        1,
        [
            [
                "Clase de vela ligera",
                "Paseo en bote por el Parque Josone",
                "Buceo con máscara en Playa Coral",
                "Merienda en el mirador de Xanadú",
            ],
        ],
    ),
    Tour(
        "Baracoa, la Primada",
        ItineraryStatus.VALIDATED,
        4,
        1,
        [
            [
                "Baño en Playa Maguana",
                "El cañón del río Yumurí",
                "Merienda en la Casa del Chocolate",
                "Taller de tejido con fibra de coco",
            ],
        ],
    ),
    Tour(
        "Camagüey, laberinto colonial",
        ItineraryStatus.VALIDATED,
        6,
        1,
        [
            [
                "Tras los pasos de Agramonte",
                "Visita a la Iglesia de la Soledad",
                "Taller de dulces camagüeyanos",
            ],
        ],
    ),
    Tour(
        "Matanzas, la Atenas de Cuba",
        ItineraryStatus.PENDING,
        2,
        1,
        [
            [
                "Visita al Museo Farmacéutico",
                "Taller de libros hechos a mano",
                "La Ruta del Esclavo en San Severino",
            ],
        ],
    ),
    Tour(
        "Ciénaga de Zapata salvaje",
        ItineraryStatus.PENDING,
        2,
        0,
        [
            [
                "Visita al criadero de cocodrilos",
                "Nado en la Cueva de los Peces",
                "Tarde de playa en Playa Larga",
                "Taller de carbón y vida cenaguera",
            ],
        ],
    ),
    Tour(
        "Holguín, ciudad y costa",
        ItineraryStatus.PENDING,
        1,
        1,
        [
            [
                "Visita al Museo La Periquera",
                "Subida a la Loma de la Cruz",
                "Taller de órgano de manigueta",
            ],
        ],
    ),
    Tour(
        "Santa Clara, corazón de la isla",
        ItineraryStatus.REJECTED,
        40,
        1,
        [
            [
                "Excursión a la villa de Remedios",
                "Subida a la Loma del Capiro",
                "Paseo guiado por el Parque Vidal",
            ],
        ],
        "Tres excursiones seguidas: falta alguna visita o taller para descansar.",
    ),
    Tour(
        "Baracoa, la Primada",
        ItineraryStatus.REJECTED,
        90,
        0,
        [
            [
                "Ascenso al Yunque de Baracoa",
                "Balsa por el río Toa",
                "El cañón del río Yumurí",
            ],
        ],
        "Demasiado esfuerzo en un solo día. Repártelo en dos.",
    ),
]

# The travel groups: their guide and the age of each traveller
GROUPS = {
    "Ruta del Caribe": (
        "Giovanni Vázquez",
        {"Ana Beltrán": 27, "Bruno Castaño": 36, "Celia Duarte": 61, "Darío Espinosa": 44},
    ),
    "Naturaleza y aves": (
        "Cristian Pedro",
        {"Emma Fuentes": 22, "Felipe Garrido": 50, "Gloria Hidalgo": 68, "Iván Jiménez": 33},
    ),
    "Patrimonio de Cuba": (
        "Marisol Acosta",
        {"Julia Lara": 29, "Kevin Marrero": 24, "Laura Nieto": 40, "Manuel Ortega": 71},
    ),
    "Oriente profundo": (
        "Ernesto Valdivia",
        {"Nora Pacheco": 35, "Omar Quintero": 47, "Paula Robles": 19, "Raúl Santana": 55},
    ),
    "Jóvenes viajeros": (
        "Daniela Fonseca",
        {"Sara Toledo": 31, "Teo Urrutia": 26, "Lucas Ferrer": 21, "Alba Cordero": 28},
    ),
    "Arte y música": (
        "Lianet Cabrera",
        {"Úrsula Vidal": 64, "Víctor Zamora": 39, "Diego Montes": 42, "Irene Salcedo": 53},
    ),
}

# This group leaves together in a few days, so its members have no earlier trip of the package
UPCOMING_GROUP, UPCOMING_PACKAGE, UPCOMING_IN_DAYS = "Arte y música", BARACOA.package, 12

TRIP_COMMENTS = {
    5: [
        "Todo salió perfecto.",
        "Repetiría mañana mismo.",
        "El guía conoce cada rincón.",
        "Superó lo que esperaba.",
        "Muy bien organizado de principio a fin.",
    ],
    4: [
        "Muy buen viaje, con algún tramo cansado.",
        "Lo recomiendo, aunque faltó tiempo libre.",
        "Buen equilibrio entre visitas y descanso.",
        "Me gustó mucho, sobre todo el primer día.",
    ],
    3: [
        "Bien, pero demasiado apretado.",
        "Esperaba más tiempo en cada sitio.",
        "El calor se hizo pesado.",
    ],
    2: ["Demasiado esfuerzo para mi gusto.", "El ritmo no era para mí."],
}

VISIT_COMMENTS = {
    5: ["Imprescindible.", "Lo mejor del día.", "Una maravilla."],
    4: ["Muy recomendable.", "Me gustó bastante."],
    3: ["Correcto.", "Se hizo un poco largo."],
    2: ["Cansa demasiado.", "No volvería."],
    1: ["No la disfruté."],
}

# Changes the tourists asked for, about the hardest stop: what they wrote and how it ended.
# The ones without a result were denied
REQUESTS = [
    ("¿Se puede acortar esta parte? Es mucho esfuerzo para mí.", "Se hizo una versión corta."),
    ("Prefiero algo más tranquilo en lugar de esto.", "Se cambió por tiempo libre en la zona."),
    ("¿Podemos empezar una hora más tarde?", None),
    ("Viajo con una lesión: ¿hay otra opción?", "Un guía de apoyo acompañó al turista aparte."),
    ("¿Se puede repetir en otro momento del viaje?", None),
]
