"""Fixtures para tests de Mapbox."""

# Ubicaciones de muestra
SAMPLE_LOCATIONS = [
    {'lat': 20.6736, 'lng': -103.3440},  # Guadalajara centro
    {'lat': 20.7327, 'lng': -103.3932},  # Zoológico
    {'lat': 20.6785, 'lng': -103.3471},  # Otro lugar
]

# Respuesta de muestra de Mapbox
SAMPLE_MAPBOX_RESPONSE = {
    'code': 'Ok',
    'durations': [
        [0, 845, 567],
        [845, 0, 456],
        [567, 456, 0]
    ],
    'distances': [
        [0, 8500, 4200],
        [8500, 0, 3800],
        [4200, 3800, 0]
    ]
}

# Ubicaciones para test de límite
LOCATIONS_EXCEEDING_LIMIT = [
    {'lat': 20.0, 'lng': -103.0}
] * 26  # 26 ubicaciones idénticas

# Ubicación con latitud inválida
INVALID_LAT_LOCATION = [
    {'lat': 100, 'lng': -103.3440}  # Latitud > 90
]

# Matrices de muestra para test de consolidación
SAMPLE_BATCH_RESULTS = [
    {
        'durations': [[0, 120], [120, 0]],
        'distances': [[0, 1000], [1000, 0]]
    },
    {
        'durations': [[0, 180], [180, 0]],
        'distances': [[0, 2000], [2000, 0]]
    }
]

# Matriz para test de normalización
SAMPLE_DURATION_SECONDS = [
    [0, 120],
    [120, 0]
]

# Matriz para test de redondeo
SAMPLE_DECIMAL_MATRIX = [
    [0, 1.234],
    [5.678, 0]
]
