"""
Servicio principal de optimización de itinerarios.

Este módulo orquesta todo el proceso de optimización:
- Preparación de datos (matrices, scores)
- Construcción del modelo OR-Tools
- Resolución con retry logic
- Extracción de soluciones
- Manejo de fallbacks
- Formateo de respuesta
"""

from typing import Dict, List, Optional, Any
import copy
import logging

from app.services.routing.model_builder import RoutingModelBuilder
from app.services.routing.solver_engine import RoutingSolverEngine
from app.services.routing.solution_extractor import SolutionExtractor
from app.services.routing.fallback_handler import FallbackHandler


# Configurar logger
logger = logging.getLogger(__name__)


class OptimizerService:
    """
    Servicio principal de optimización de itinerarios.

    Orquesta todo el flujo desde la preparación de datos hasta
    la generación de la solución final, manejando errores y
    aplicando estrategias de fallback cuando es necesario.
    """

    def __init__(
        self,
        mapbox_service=None,
        scoring_service=None,
        debug: bool = True
    ):
        """
        Args:
            mapbox_service: Servicio para obtener matrices de distancia/tiempo
            scoring_service: Servicio para calcular scores de lugares
            debug: Activar modo debug con logging detallado
        """
        self.mapbox_service = mapbox_service
        self.scoring_service = scoring_service
        self.debug = debug

        # Configuración de retry
        self.max_attempts = 3
        self.relaxation_strategy = 'progressive'  # 'progressive' o 'aggressive'

    def optimize_itinerary(
        self,
        locations: List[dict],
        preferences: dict,
        distance_matrix: Optional[List[List[int]]] = None,
        time_matrix: Optional[List[List[int]]] = None
    ) -> Dict[str, Any]:
        """
        Flujo completo de optimización de itinerario.

        Args:
            locations: Lista de ubicaciones con metadata completa
            preferences: Preferencias del usuario (budget_total, time windows, etc)
            distance_matrix: Matriz de distancias (si ya está disponible)
            time_matrix: Matriz de tiempos (si ya está disponible)

        Returns:
            dict: Solución optimizada con:
                - route: Ruta detallada con horarios
                - metrics: Métricas de la solución
                - validation: Resultados de validación
                - status: 'success', 'fallback', o 'failed'
                - method: 'ortools' o 'greedy'
                - metadata: Información adicional del proceso

        Raises:
            ValueError: Si los datos de entrada son inválidos
            Exception: Si ocurre un error irrecuperable
        """
        # 1. Validar datos de entrada ANTES del try
        # Los ValueError de validación deben propagarse directamente
        self._validate_input(locations, preferences)

        try:
            if self.debug:
                logger.info("="*60)
                logger.info("🚀 INICIANDO OPTIMIZACIÓN DE ITINERARIO")
                logger.info("="*60)
                logger.info(f"Lugares: {len(locations)}")
                logger.info(f"Presupuesto: ${preferences.get('budget_total', 'N/A')}")
                logger.info(f"Tiempo: {preferences.get('start_time', 'N/A')} - {preferences.get('end_time', 'N/A')}")

            # 2. Preparar datos
            # prepared_data = {
            #     "distance_matrix": [[0, 0, 23289, 8102, 8390, 5222, 15121, 15899, 9370, 11786, 14544, 8855, 9049, 8153, 8459, 9332, 3606, 4085, 10975, 5715, 4555, 3965, 2360, 8816], [0, 0, 23289, 8102, 8390, 5222, 15121, 15899, 9370, 11786, 14544, 8855, 9049, 8153, 8459, 9332, 3606, 4085, 10975, 5715, 4555, 3965, 2360, 8816], [21957, 21957, 0, 23563, 13717, 20273, 6314, 6420, 23169, 10431, 6120, 14182, 12284, 23862, 25412, 12399, 22323, 22801, 14846, 25396, 23272, 26573, 21098, 12249], [8468, 8468, 20654, 0, 11862, 3961, 15278, 14166, 1684, 11039, 14428, 11633, 14193, 316, 3653, 7762, 11300, 12801, 14414, 10500, 11798, 6355, 10558, 8502], [8323, 8323, 14293, 12377, 0, 11896, 8520, 9811, 17367, 7695, 7404, 846, 3043, 12428, 15120, 4568, 10553, 11031, 4234, 13626, 11502, 11425, 9327, 3727], [5704, 5704, 19689, 3154, 11767, 0, 14407, 16169, 4305, 13042, 13830, 11332, 14356, 3205, 3278, 7554, 8536, 10037, 16391, 7736, 9033, 3590, 7793, 8200], [23467, 23467, 8463, 18108, 8518, 14846, 0, 3566, 17714, 4975, 1704, 8343, 9014, 18408, 19957, 7312, 23833, 24311, 16356, 26906, 24782, 16762, 22608, 6364], [24633, 24633, 9630, 17265, 9768, 15585, 4229, 0, 16871, 5499, 3652, 9593, 10264, 17565, 19114, 8019, 25000, 25478, 17522, 28073, 25949, 17500, 23775, 7103], [10587, 10587, 23003, 2029, 16160, 6080, 17627, 16515, 0, 13388, 16777, 15931, 21021, 2329, 3496, 9843, 12384, 13885, 20239, 11583, 12881, 8474, 12677, 12800], [12217, 12217, 10058, 13995, 6163, 11314, 4682, 5381, 13601, 0, 3832, 5782, 8076, 14295, 15844, 3440, 24020, 24499, 16543, 27093, 24969, 13229, 22795, 3373], [18934, 18934, 7888, 17902, 7726, 14612, 1446, 3495, 17508, 4770, 0, 7551, 8222, 18202, 19752, 6739, 19300, 19779, 11823, 22373, 20249, 16528, 18075, 5572], [8716, 8716, 13481, 11656, 1374, 11175, 7709, 8999, 16646, 6883, 6592, 0, 3761, 11707, 14398, 3847, 11400, 11879, 5081, 14473, 12350, 10888, 10175, 3006], [10222, 10222, 11608, 20657, 4180, 14429, 7893, 9183, 20263, 7525, 7169, 4644, 0, 14719, 22506, 7289, 15824, 16303, 8347, 18897, 16773, 13324, 14599, 6260], [8519, 8519, 20705, 316, 11912, 4011, 15329, 14217, 1984, 11090, 14478, 11683, 14244, 0, 3703, 7812, 11351, 12852, 14465, 10551, 11848, 6405, 10608, 8553], [9479, 9479, 27418, 4229, 15471, 4965, 22042, 20930, 3526, 17803, 21192, 15242, 18131, 4193, 0, 11371, 9985, 11486, 17840, 9185, 10482, 5402, 11004, 12111], [9249, 9249, 12664, 7812, 4742, 8111, 7382, 8161, 9479, 3427, 6805, 4857, 7223, 7863, 11334, 0, 11932, 12411, 7996, 15005, 12881, 10026, 10707, 1175], [3694, 3694, 21656, 12189, 11540, 9309, 22219, 25045, 12712, 24908, 20061, 12005, 12199, 12239, 11686, 13105, 0, 2510, 9342, 2674, 1514, 7073, 2429, 12589], [4015, 4015, 21978, 12510, 11862, 9629, 22541, 25366, 13033, 25229, 20382, 12326, 12521, 12560, 12007, 13426, 3150, 0, 9663, 5259, 4099, 7394, 2751, 12910], [8290, 8290, 14839, 18022, 5217, 15142, 15402, 18228, 18546, 18091, 13244, 5682, 4748, 18073, 17519, 9155, 8656, 9135, 0, 11730, 9606, 12906, 7431, 8183], [5991, 5991, 23884, 10045, 13768, 7165, 24448, 27273, 10569, 27136, 22289, 14233, 14427, 10096, 9542, 15333, 2560, 4521, 11570, 0, 3118, 4929, 4726, 14817], [4545, 4545, 22507, 11501, 12391, 8621, 23071, 25896, 12024, 25759, 20912, 12856, 13050, 11551, 10998, 13956, 1400, 3361, 10193, 3118, 0, 6385, 3281, 13440], [4094, 4094, 25759, 6315, 12214, 3435, 26323, 19329, 6281, 16202, 24164, 11569, 12873, 6366, 5254, 11108, 5590, 7091, 13445, 4790, 6087, 0, 6162, 11754], [1703, 1703, 21729, 9923, 9549, 7042, 22293, 25118, 11191, 12946, 20134, 10014, 10208, 9973, 10265, 10491, 2160, 2639, 9415, 4269, 3109, 5080, 0, 9975], [9610, 9610, 11833, 8939, 4038, 8482, 6337, 7116, 13104, 2880, 5760, 3439, 6146, 8990, 11705, 1124, 12293, 12772, 8115, 15366, 13242, 10397, 11068, 0]],
            #     "time_matrix": [[0, 0, 2052, 1253, 1264, 886, 2073, 2176, 1558, 1802, 2091, 1354, 1209, 1316, 1504, 1455, 618, 636, 1289, 923, 1736, 625, 449, 1350], [0, 0, 2052, 1253, 1264, 886, 2073, 2176, 1558, 1802, 2091, 1354, 1209, 1316, 1504, 1455, 618, 636, 1289, 923, 1736, 625, 449, 1350], [2000, 2000, 0, 2395, 1472, 2466, 895, 810, 2423, 1142, 936, 1562, 1252, 2499, 2804, 1277, 2018, 2037, 1195, 2258, 3137, 2395, 1827, 1283], [1259, 1259, 2274, 0, 1825, 597, 1895, 1850, 367, 1406, 1972, 1789, 2067, 136, 687, 1129, 1615, 1769, 2148, 1541, 2706, 848, 1619, 1253], [1194, 1194, 1446, 1874, 0, 1792, 1159, 1318, 2354, 1105, 1186, 253, 485, 1937, 2366, 763, 1516, 1534, 775, 1755, 2634, 1666, 1324, 608], [905, 905, 2394, 471, 1877, 0, 2001, 2118, 805, 1674, 2019, 1812, 1973, 533, 690, 1188, 1262, 1415, 1828, 1187, 2353, 495, 1266, 1269], [2175, 2175, 892, 1975, 1208, 2039, 0, 494, 2003, 721, 351, 1150, 1118, 2080, 2385, 858, 2193, 2212, 1370, 2433, 3312, 2220, 2002, 800], [2178, 2178, 895, 1983, 1355, 2130, 576, 0, 2011, 758, 587, 1297, 1265, 2088, 2392, 1021, 2196, 2214, 1373, 2435, 3314, 2310, 2005, 890], [1670, 1670, 2488, 426, 2248, 1008, 2109, 2064, 0, 1620, 2185, 2212, 2607, 530, 796, 1463, 1996, 2150, 2563, 1927, 3088, 1259, 2030, 1676], [1720, 1720, 1037, 1526, 977, 1660, 658, 722, 1554, 0, 735, 920, 1156, 1630, 1935, 471, 2302, 2320, 1479, 2541, 3420, 1841, 2111, 476], [2095, 2095, 946, 1923, 1157, 1994, 280, 537, 1951, 670, 0, 1098, 1067, 2027, 2332, 805, 2113, 2132, 1290, 2352, 3232, 2175, 1922, 749], [1300, 1300, 1268, 1754, 335, 1671, 981, 1140, 2233, 927, 1008, 0, 538, 1817, 2245, 642, 1643, 1661, 902, 1882, 2761, 1635, 1452, 487], [1302, 1302, 1037, 2356, 603, 2108, 1045, 1204, 2384, 1103, 1074, 693, 0, 2231, 2765, 1067, 1690, 1709, 868, 1930, 2809, 1773, 1499, 924], [1485, 1485, 2500, 294, 2051, 823, 2121, 2076, 631, 1632, 2198, 2015, 2293, 0, 913, 1355, 1841, 1995, 2374, 1767, 2933, 1074, 1846, 1479], [1464, 1464, 2913, 702, 2395, 762, 2534, 2489, 678, 2045, 2611, 2359, 2531, 754, 0, 1699, 1554, 1708, 2121, 1485, 2646, 868, 1689, 1823], [1328, 1328, 1318, 1166, 801, 1215, 925, 1028, 1505, 521, 943, 785, 1053, 1228, 1789, 0, 1734, 1753, 1198, 1973, 2853, 1395, 1543, 193], [735, 735, 1905, 1859, 1755, 1492, 2124, 2288, 2140, 2369, 2209, 1845, 1700, 1922, 2024, 2024, 0, 545, 1141, 662, 1476, 1181, 578, 1919], [682, 682, 1851, 1787, 1701, 1420, 2071, 2234, 2068, 2316, 2155, 1791, 1646, 1850, 1952, 1970, 647, 0, 1088, 952, 1765, 1109, 524, 1865], [1044, 1044, 1145, 2117, 849, 1750, 1364, 1528, 2398, 1610, 1449, 940, 721, 2179, 2282, 1289, 1062, 1080, 0, 1301, 2180, 1439, 871, 1214], [916, 916, 1944, 1516, 1794, 1149, 2164, 2327, 1797, 2409, 2248, 1884, 1739, 1578, 1681, 2063, 561, 750, 1181, 0, 1593, 838, 758, 1958], [927, 927, 2097, 1960, 1946, 1593, 2316, 2479, 2241, 2561, 2400, 2037, 1891, 2023, 2126, 2216, 547, 737, 1333, 773, 0, 1282, 769, 2111], [658, 658, 2229, 891, 1829, 524, 2449, 2538, 1031, 2094, 2533, 1786, 1774, 953, 915, 1626, 899, 1053, 1466, 825, 1991, 0, 1078, 1708], [319, 319, 1828, 1536, 1473, 1169, 2047, 2211, 1841, 2011, 2132, 1563, 1418, 1598, 1760, 1664, 453, 471, 1065, 758, 1571, 900, 0, 1559], [1359, 1359, 1253, 1310, 691, 1239, 829, 932, 1735, 460, 847, 605, 901, 1373, 1813, 186, 1765, 1784, 1188, 2005, 2884, 1420, 1574, 0]],
            #     "locations": [{"closing_time": "20:00", "cost": 2.0, "duration_minutes": 30, "experience_type": "4bf58dd8d48988d188941735", "id": "4c2a4076355cef3b6ff6cc56", "latitude": 20.704739705183716, "longitude": -103.32810716216717, "name": "Estadio Jalisco", "opening_time": "08:00", "score": 100}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d188941735", "id": "4c2a4076355cef3b6ff6cc56", "latitude": 20.704739705183716, "longitude": -103.32810716216717, "name": "Estadio Jalisco", "opening_time": "08:00", "score": 82}, {"closing_time": "20:00", "cost": 300.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d188941735", "id": "4c2d120211cb9c74e3b972b3", "latitude": 20.6820677821692, "longitude": -103.46255421638489, "name": "Akron Stadium (Estadio Akron)", "opening_time": "08:00", "score": 72}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d1f6941735", "id": "4e80f3a9b8f798c85efdb960", "latitude": 20.648800605705784, "longitude": -103.32175390756574, "name": "Liverpool", "opening_time": "08:00", "score": 82}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d163941735", "id": "4bf6a73f4d5f20a175a999fe", "latitude": 20.70412532523322, "longitude": -103.38980327948218, "name": "Bosque Los Colomos II", "opening_time": "08:00", "score": 82}, {"closing_time": "21:30", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d163941735", "id": "4e83bb78550339dd987908ac", "latitude": 20.669584, "longitude": -103.31292, "name": "Parque La Penal", "opening_time": "07:00", "score": 76}, {"closing_time": "22:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d163941735", "id": "4bc1ee90920eb713894e1b2c", "latitude": 20.671264141548797, "longitude": -103.44051178844823, "name": "Parque Metropolitano", "opening_time": "06:00", "score": 74}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d163941735", "id": "4f05ae230e61b14c2881e25a", "latitude": 20.649835767061063, "longitude": -103.43400641348582, "name": "Parque de las Pistas", "opening_time": "08:00", "score": 69}, {"closing_time": "23:59", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d164941735", "id": "4e6aa5381495acb0c6d9da7b", "latitude": 20.63946745935424, "longitude": -103.31190597423561, "name": "Jardín Hidalgo", "opening_time": "00:00", "score": 81}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d17f941735", "id": "596818b51de7657c78a2e36e", "latitude": 20.672895699098163, "longitude": -103.40478690808709, "name": "Cinépolis VIP", "opening_time": "08:00", "score": 80}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d17f941735", "id": "4b68f138f964a52023942be3", "latitude": 20.677257960115437, "longitude": -103.43337957000077, "name": "Cinépolis", "opening_time": "08:00", "score": 73}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4f4528bc4b90abdf24c9de85", "id": "4cdeadac825e721ef1d76b45", "latitude": 20.698763581055143, "longitude": -103.39017021753563, "name": "Unidad Deportiva Revolución", "opening_time": "08:00", "score": 80}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4f4528bc4b90abdf24c9de85", "id": "4beeb1f3e24d20a164337314", "latitude": 20.713783046648924, "longitude": -103.40275798738364, "name": "Club Atlas Colomos", "opening_time": "08:00", "score": 79}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d184941735", "id": "4ce80cd694daa090ffd01c29", "latitude": 20.648527202745747, "longitude": -103.32371234893799, "name": "Velódromo Panamericano", "opening_time": "08:00", "score": 80}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d184941735", "id": "4e7bc2ad8998913c83b5a69c", "latitude": 20.65306733253961, "longitude": -103.29788476658386, "name": "Estadio Panamericano De Balon Mano", "opening_time": "08:00", "score": 64}, {"closing_time": "02:30", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d1fd941735", "id": "4b5e1488f964a520907c29e3", "latitude": 20.673851633439924, "longitude": -103.38069985192803, "name": "Centro Magno", "opening_time": "06:00", "score": 77}, {"closing_time": "18:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d17b941735", "id": "4c1f85fd63750f47523cbb67", "latitude": 20.724078369575736, "longitude": -103.3090086999693, "name": "Zoológico Guadalajara", "opening_time": "10:00", "score": 77}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d17b941735", "id": "4d5042799b27721efd44ac46", "latitude": 20.728521235193064, "longitude": -103.30697609872523, "name": "Safari Masai Mara", "opening_time": "08:00", "score": 76}, {"closing_time": "20:00", "cost": 300.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d1f2931735", "id": "4b7ab92ff964a52045392fe3", "latitude": 20.733623657179656, "longitude": -103.38122806866839, "name": "Auditorio Telmex", "opening_time": "08:00", "score": 77}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d165941735", "id": "4d4d598dd6f3224b44f59aa6", "latitude": 20.725366, "longitude": -103.290883, "name": "Barranca de Huentitán", "opening_time": "08:00", "score": 76}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "56aa371be4b08b9a8d573532", "id": "5739c6f7498e876367b874d7", "latitude": 20.73013, "longitude": -103.30623, "name": "Selva Tropical", "opening_time": "08:00", "score": 75}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d196941735", "id": "4dac1d5ccda1652a2bb051d8", "latitude": 20.68967866789966, "longitude": -103.3015550488559, "name": "Clínica IMSS No. 110", "opening_time": "08:00", "score": 65}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d13b941735", "id": "4d54116dc8d0f04d9dccbdd4", "latitude": 20.71555372818435, "longitude": -103.32190985487756, "name": "Colegio Febres Cordero", "opening_time": "08:00", "score": 64}, {"closing_time": "20:00", "cost": 200.0, "duration_minutes": 90, "experience_type": "4bf58dd8d48988d124941735", "id": "5cf6f30166f3cd002cc31175", "latitude": 20.67681, "longitude": -103.387768, "name": "Multi.Aduanas Agentes", "opening_time": "08:00", "score": 57}],
            #     "preferences": {
            #         "budget_total": 13333.33,
            #         "debug": True,
            #         "depot": 0,
            #         "end_time": "22:00",
            #         "experience_weights": {},
            #         "matrix_metadata": {
            #             "approximated_routes": 0,
            #             "approximations_percentage": 0.0,
            #             "batches_count": 1,
            #             "mapbox_null_routes": 0,
            #             "total_approximations": 0
            #         },
            #         "max_visits": 8,
            #         "min_visits": 6,
            #         "start_time": "08:00",
            #         "distance_matrix": [[0, 0, 23289, 8102, 8390, 5222, 15121, 15899, 9370, 11786, 14544, 8855, 9049, 8153, 8459, 9332, 3606, 4085, 10975, 5715, 4555, 3965, 2360, 8816], [0, 0, 23289, 8102, 8390, 5222, 15121, 15899, 9370, 11786, 14544, 8855, 9049, 8153, 8459, 9332, 3606, 4085, 10975, 5715, 4555, 3965, 2360, 8816], [21957, 21957, 0, 23563, 13717, 20273, 6314, 6420, 23169, 10431, 6120, 14182, 12284, 23862, 25412, 12399, 22323, 22801, 14846, 25396, 23272, 26573, 21098, 12249], [8468, 8468, 20654, 0, 11862, 3961, 15278, 14166, 1684, 11039, 14428, 11633, 14193, 316, 3653, 7762, 11300, 12801, 14414, 10500, 11798, 6355, 10558, 8502], [8323, 8323, 14293, 12377, 0, 11896, 8520, 9811, 17367, 7695, 7404, 846, 3043, 12428, 15120, 4568, 10553, 11031, 4234, 13626, 11502, 11425, 9327, 3727], [5704, 5704, 19689, 3154, 11767, 0, 14407, 16169, 4305, 13042, 13830, 11332, 14356, 3205, 3278, 7554, 8536, 10037, 16391, 7736, 9033, 3590, 7793, 8200], [23467, 23467, 8463, 18108, 8518, 14846, 0, 3566, 17714, 4975, 1704, 8343, 9014, 18408, 19957, 7312, 23833, 24311, 16356, 26906, 24782, 16762, 22608, 6364], [24633, 24633, 9630, 17265, 9768, 15585, 4229, 0, 16871, 5499, 3652, 9593, 10264, 17565, 19114, 8019, 25000, 25478, 17522, 28073, 25949, 17500, 23775, 7103], [10587, 10587, 23003, 2029, 16160, 6080, 17627, 16515, 0, 13388, 16777, 15931, 21021, 2329, 3496, 9843, 12384, 13885, 20239, 11583, 12881, 8474, 12677, 12800], [12217, 12217, 10058, 13995, 6163, 11314, 4682, 5381, 13601, 0, 3832, 5782, 8076, 14295, 15844, 3440, 24020, 24499, 16543, 27093, 24969, 13229, 22795, 3373], [18934, 18934, 7888, 17902, 7726, 14612, 1446, 3495, 17508, 4770, 0, 7551, 8222, 18202, 19752, 6739, 19300, 19779, 11823, 22373, 20249, 16528, 18075, 5572], [8716, 8716, 13481, 11656, 1374, 11175, 7709, 8999, 16646, 6883, 6592, 0, 3761, 11707, 14398, 3847, 11400, 11879, 5081, 14473, 12350, 10888, 10175, 3006], [10222, 10222, 11608, 20657, 4180, 14429, 7893, 9183, 20263, 7525, 7169, 4644, 0, 14719, 22506, 7289, 15824, 16303, 8347, 18897, 16773, 13324, 14599, 6260], [8519, 8519, 20705, 316, 11912, 4011, 15329, 14217, 1984, 11090, 14478, 11683, 14244, 0, 3703, 7812, 11351, 12852, 14465, 10551, 11848, 6405, 10608, 8553], [9479, 9479, 27418, 4229, 15471, 4965, 22042, 20930, 3526, 17803, 21192, 15242, 18131, 4193, 0, 11371, 9985, 11486, 17840, 9185, 10482, 5402, 11004, 12111], [9249, 9249, 12664, 7812, 4742, 8111, 7382, 8161, 9479, 3427, 6805, 4857, 7223, 7863, 11334, 0, 11932, 12411, 7996, 15005, 12881, 10026, 10707, 1175], [3694, 3694, 21656, 12189, 11540, 9309, 22219, 25045, 12712, 24908, 20061, 12005, 12199, 12239, 11686, 13105, 0, 2510, 9342, 2674, 1514, 7073, 2429, 12589], [4015, 4015, 21978, 12510, 11862, 9629, 22541, 25366, 13033, 25229, 20382, 12326, 12521, 12560, 12007, 13426, 3150, 0, 9663, 5259, 4099, 7394, 2751, 12910], [8290, 8290, 14839, 18022, 5217, 15142, 15402, 18228, 18546, 18091, 13244, 5682, 4748, 18073, 17519, 9155, 8656, 9135, 0, 11730, 9606, 12906, 7431, 8183], [5991, 5991, 23884, 10045, 13768, 7165, 24448, 27273, 10569, 27136, 22289, 14233, 14427, 10096, 9542, 15333, 2560, 4521, 11570, 0, 3118, 4929, 4726, 14817], [4545, 4545, 22507, 11501, 12391, 8621, 23071, 25896, 12024, 25759, 20912, 12856, 13050, 11551, 10998, 13956, 1400, 3361, 10193, 3118, 0, 6385, 3281, 13440], [4094, 4094, 25759, 6315, 12214, 3435, 26323, 19329, 6281, 16202, 24164, 11569, 12873, 6366, 5254, 11108, 5590, 7091, 13445, 4790, 6087, 0, 6162, 11754], [1703, 1703, 21729, 9923, 9549, 7042, 22293, 25118, 11191, 12946, 20134, 10014, 10208, 9973, 10265, 10491, 2160, 2639, 9415, 4269, 3109, 5080, 0, 9975], [9610, 9610, 11833, 8939, 4038, 8482, 6337, 7116, 13104, 2880, 5760, 3439, 6146, 8990, 11705, 1124, 12293, 12772, 8115, 15366, 13242, 10397, 11068, 0]],
            #         "time_matrix": [[0, 0, 2052, 1253, 1264, 886, 2073, 2176, 1558, 1802, 2091, 1354, 1209, 1316, 1504, 1455, 618, 636, 1289, 923, 1736, 625, 449, 1350], [0, 0, 2052, 1253, 1264, 886, 2073, 2176, 1558, 1802, 2091, 1354, 1209, 1316, 1504, 1455, 618, 636, 1289, 923, 1736, 625, 449, 1350], [2000, 2000, 0, 2395, 1472, 2466, 895, 810, 2423, 1142, 936, 1562, 1252, 2499, 2804, 1277, 2018, 2037, 1195, 2258, 3137, 2395, 1827, 1283], [1259, 1259, 2274, 0, 1825, 597, 1895, 1850, 367, 1406, 1972, 1789, 2067, 136, 687, 1129, 1615, 1769, 2148, 1541, 2706, 848, 1619, 1253], [1194, 1194, 1446, 1874, 0, 1792, 1159, 1318, 2354, 1105, 1186, 253, 485, 1937, 2366, 763, 1516, 1534, 775, 1755, 2634, 1666, 1324, 608], [905, 905, 2394, 471, 1877, 0, 2001, 2118, 805, 1674, 2019, 1812, 1973, 533, 690, 1188, 1262, 1415, 1828, 1187, 2353, 495, 1266, 1269], [2175, 2175, 892, 1975, 1208, 2039, 0, 494, 2003, 721, 351, 1150, 1118, 2080, 2385, 858, 2193, 2212, 1370, 2433, 3312, 2220, 2002, 800], [2178, 2178, 895, 1983, 1355, 2130, 576, 0, 2011, 758, 587, 1297, 1265, 2088, 2392, 1021, 2196, 2214, 1373, 2435, 3314, 2310, 2005, 890], [1670, 1670, 2488, 426, 2248, 1008, 2109, 2064, 0, 1620, 2185, 2212, 2607, 530, 796, 1463, 1996, 2150, 2563, 1927, 3088, 1259, 2030, 1676], [1720, 1720, 1037, 1526, 977, 1660, 658, 722, 1554, 0, 735, 920, 1156, 1630, 1935, 471, 2302, 2320, 1479, 2541, 3420, 1841, 2111, 476], [2095, 2095, 946, 1923, 1157, 1994, 280, 537, 1951, 670, 0, 1098, 1067, 2027, 2332, 805, 2113, 2132, 1290, 2352, 3232, 2175, 1922, 749], [1300, 1300, 1268, 1754, 335, 1671, 981, 1140, 2233, 927, 1008, 0, 538, 1817, 2245, 642, 1643, 1661, 902, 1882, 2761, 1635, 1452, 487], [1302, 1302, 1037, 2356, 603, 2108, 1045, 1204, 2384, 1103, 1074, 693, 0, 2231, 2765, 1067, 1690, 1709, 868, 1930, 2809, 1773, 1499, 924], [1485, 1485, 2500, 294, 2051, 823, 2121, 2076, 631, 1632, 2198, 2015, 2293, 0, 913, 1355, 1841, 1995, 2374, 1767, 2933, 1074, 1846, 1479], [1464, 1464, 2913, 702, 2395, 762, 2534, 2489, 678, 2045, 2611, 2359, 2531, 754, 0, 1699, 1554, 1708, 2121, 1485, 2646, 868, 1689, 1823], [1328, 1328, 1318, 1166, 801, 1215, 925, 1028, 1505, 521, 943, 785, 1053, 1228, 1789, 0, 1734, 1753, 1198, 1973, 2853, 1395, 1543, 193], [735, 735, 1905, 1859, 1755, 1492, 2124, 2288, 2140, 2369, 2209, 1845, 1700, 1922, 2024, 2024, 0, 545, 1141, 662, 1476, 1181, 578, 1919], [682, 682, 1851, 1787, 1701, 1420, 2071, 2234, 2068, 2316, 2155, 1791, 1646, 1850, 1952, 1970, 647, 0, 1088, 952, 1765, 1109, 524, 1865], [1044, 1044, 1145, 2117, 849, 1750, 1364, 1528, 2398, 1610, 1449, 940, 721, 2179, 2282, 1289, 1062, 1080, 0, 1301, 2180, 1439, 871, 1214], [916, 916, 1944, 1516, 1794, 1149, 2164, 2327, 1797, 2409, 2248, 1884, 1739, 1578, 1681, 2063, 561, 750, 1181, 0, 1593, 838, 758, 1958], [927, 927, 2097, 1960, 1946, 1593, 2316, 2479, 2241, 2561, 2400, 2037, 1891, 2023, 2126, 2216, 547, 737, 1333, 773, 0, 1282, 769, 2111], [658, 658, 2229, 891, 1829, 524, 2449, 2538, 1031, 2094, 2533, 1786, 1774, 953, 915, 1626, 899, 1053, 1466, 825, 1991, 0, 1078, 1708], [319, 319, 1828, 1536, 1473, 1169, 2047, 2211, 1841, 2011, 2132, 1563, 1418, 1598, 1760, 1664, 453, 471, 1065, 758, 1571, 900, 0, 1559], [1359, 1359, 1253, 1310, 691, 1239, 829, 932, 1735, 460, 847, 605, 901, 1373, 1813, 186, 1765, 1784, 1188, 2005, 2884, 1420, 1574, 0]]
            #     },
            # }
            prepared_data = self._prepare_data(
                locations, preferences,
                distance_matrix, time_matrix
            )


            # 3. Intentar optimización con OR-Tools
            solution = self._attempt_optimization(
                prepared_data,
                max_attempts=self.max_attempts
            )

            # 4. Si no hay solución, diagnosticar y usar fallback
            if not solution or solution.get('status') == 'failed':
                if self.debug:
                    logger.warning("⚠️ No se encontró solución óptima, usando fallback")

                # Diagnosticar el problema
                diagnosis = self._diagnose_failure(prepared_data)

                # Generar solución greedy
                solution = self._generate_fallback_solution(prepared_data)

                # Agregar diagnóstico a la solución
                if solution:
                    solution['diagnosis'] = diagnosis

            # 5. Formatear y enriquecer respuesta
            final_output = self._format_output(solution, prepared_data)

            if self.debug:
                logger.info("="*60)
                logger.info("✅ OPTIMIZACIÓN COMPLETADA")
                logger.info(f"Status: {final_output.get('status')}")
                logger.info(f"Método: {final_output.get('method')}")
                logger.info(f"Lugares visitados: {final_output.get('metrics', {}).get('places_visited', 0)}")
                logger.info("="*60)

            return final_output

        except ValueError:
            # Re-lanzar ValueError para que pytest.raises lo capture
            raise
        except Exception as e:
            logger.error(f"❌ Error en optimización: {e}", exc_info=True)

            # Intentar generar una solución mínima para otros errores
            try:
                fallback = self._generate_minimal_fallback(locations, preferences)
                fallback['error'] = str(e)
                return fallback
            except:
                raise

    def _validate_input(self, locations: List[dict], preferences: dict) -> None:
        """
        Valida que los datos de entrada sean correctos.

        Raises:
            ValueError: Si los datos son inválidos
        """
        if not locations:
            raise ValueError("La lista de ubicaciones no puede estar vacía")

        if len(locations) < 2:
            raise ValueError("Se requieren al menos 2 ubicaciones (incluyendo depot)")

        if not preferences:
            raise ValueError("Las preferencias no pueden estar vacías")

        # Validar que existe un depot válido
        depot = preferences.get('depot', 0)
        if depot < 0 or depot >= len(locations):
            raise ValueError(f"Depot inválido: {depot}")

        if self.debug:
            logger.debug("✓ Validación de entrada exitosa")

    def _prepare_data(
        self,
        locations: List[dict],
        preferences: dict,
        distance_matrix: Optional[List[List[int]]],
        time_matrix: Optional[List[List[int]]]
    ) -> Dict[str, Any]:
        """
        Prepara todos los datos necesarios para la optimización.

        Si las matrices no están disponibles, las genera (si hay servicios).
        Si los scores no están calculados, los calcula.
        """
        if self.debug:
            logger.info("📊 Preparando datos...")

        # Ajustar duraciones dinámicamente basado en horizonte y max_visits
        adjusted_locations = self._adjust_durations_dynamically(locations, preferences, time_matrix)

        prepared = {
            'locations': adjusted_locations,
            'preferences': copy.deepcopy(preferences),
            'distance_matrix': distance_matrix,
            'time_matrix': time_matrix
        }

        # Asegurar coherencia en los nombres de parámetros de preferencias
        # Convertir max_places y min_places a max_visits y min_visits
        if 'max_places' in prepared['preferences']:
            prepared['preferences']['max_visits'] = prepared['preferences']['max_places']
        if 'min_places' in prepared['preferences']:
            prepared['preferences']['min_visits'] = prepared['preferences']['min_places']

        # Si no hay matrices disponibles y tenemos acceso al servicio de Mapbox, generarlas
        if (not prepared['distance_matrix'] or not prepared['time_matrix']) and self.mapbox_service:
            if self.debug:
                logger.info("🌍 Generando matrices mediante Mapbox API...")

            try:
                # Preparar las ubicaciones para Mapbox
                mapbox_locations = []
                for loc in locations:
                    # Obtener coordenadas en el formato correcto para Mapbox
                    # Mapbox espera propiedades 'lat' y 'lng' directamente en el objeto
                    if 'location' in loc and 'lat' in loc['location'] and 'lng' in loc['location']:
                        mapbox_locations.append({
                            'lat': loc['location']['lat'],
                            'lng': loc['location']['lng']
                        })
                    elif 'latitude' in loc and 'longitude' in loc:
                        mapbox_locations.append({
                            'lat': loc['latitude'],
                            'lng': loc['longitude']
                        })
                    else:
                        # Si no encontramos coordenadas válidas, usar valores por defecto (0,0)
                        # y registrarlo como advertencia
                        if self.debug:
                            logger.warning(f"⚠️ No se encontraron coordenadas válidas para: {loc.get('name', 'ubicación sin nombre')}")
                        mapbox_locations.append({'lat': 0, 'lng': 0})

                if self.debug:
                    logger.debug(f"Preparadas {len(mapbox_locations)} ubicaciones para Mapbox")

                # Obtener matriz de distancias y tiempos de Mapbox
                profile = preferences.get('travel_mode', 'driving')
                matrix_response = self.mapbox_service.get_full_distance_matrix(
                    mapbox_locations,
                    profile=profile
                )

                # Extraer y convertir las matrices
                if 'durations' in matrix_response:
                    # Convertir a segundos enteros
                    prepared['time_matrix'] = [
                        [int(duration) for duration in row]
                        for row in matrix_response['durations']
                    ]

                    if self.debug:
                        logger.info(f"✓ Matriz de tiempos generada: {len(prepared['time_matrix'])}x{len(prepared['time_matrix'][0])} elementos")

                if 'distances' in matrix_response:
                    # Convertir a metros enteros
                    prepared['distance_matrix'] = [
                        [int(distance) for distance in row]
                        for row in matrix_response['distances']
                    ]

                    if self.debug:
                        logger.info(f"✓ Matriz de distancias generada: {len(prepared['distance_matrix'])}x{len(prepared['distance_matrix'][0])} elementos")

                # Registrar metadatos adicionales si están disponibles
                if 'metadata' in matrix_response:
                    if self.debug:
                        logger.debug(f"Metadatos de matrices: {matrix_response['metadata']}")

                    # Agregar metadatos a las preferencias para su uso posterior
                    prepared['preferences']['matrix_metadata'] = matrix_response['metadata']

            except Exception as e:
                logger.error(f"❌ Error al generar matrices con Mapbox: {e}")
                if self.debug:
                    logger.exception(e)
                # Continuamos con matrices fallback en caso de error

        # Fallback: Si aún no tenemos time_matrix, generar matriz simple
        if not prepared['time_matrix']:
            if self.debug:
                logger.warning("⚠️ No hay time_matrix, generando matriz simple")
            prepared['time_matrix'] = self._generate_simple_time_matrix(locations)

        # Fallback: Si no hay distance_matrix, usar time_matrix
        if not prepared['distance_matrix']:
            if self.debug:
                logger.warning("⚠️ No hay distance_matrix, usando time_matrix")
            prepared['distance_matrix'] = prepared['time_matrix']

        # Asegurar que las preferencias tengan valores por defecto
        prepared['preferences'].setdefault('depot', 0)
        prepared['preferences'].setdefault('budget_total', float('inf'))
        prepared['preferences'].setdefault('start_time', '09:00')
        prepared['preferences'].setdefault('end_time', '18:00')
        prepared['preferences'].setdefault('debug', self.debug)

        # CRÍTICO: Agregar time_matrix a preferences para que solver_engine pueda usarla
        # Esto es necesario para que solver_engine.py:151 detecte que debe agregar la dimensión de tiempo
        prepared['preferences']['time_matrix'] = prepared['time_matrix']
        prepared['preferences']['distance_matrix'] = prepared['distance_matrix']

        if self.debug:
            logger.debug(f"✓ Datos preparados: {len(locations)} ubicaciones")

        return prepared

    def _attempt_optimization(
        self,
        data: Dict[str, Any],
        max_attempts: int
    ) -> Optional[Dict[str, Any]]:
        """
        Intenta resolver el problema con relajaciones progresivas.

        Args:
            data: Datos preparados
            max_attempts: Número máximo de intentos

        Returns:
            dict: Solución encontrada o None
        """
        if self.debug:
            logger.info(f"🔄 Intentando optimización (máximo {max_attempts} intentos)")

        current_preferences = data['preferences'].copy()

        for attempt in range(1, max_attempts + 1):
            if self.debug:
                logger.info(f"\n{'='*60}")
                logger.info(f"🔧 INTENTO {attempt}/{max_attempts}")
                logger.info(f"{'='*60}")

            try:
                # 1. Construir modelo
                if self.debug:
                    logger.debug("Construyendo modelo OR-Tools...")

                # IMPORTANTE: Crear preferences simplificadas para model_builder
                # para evitar que agregue dimensiones automáticamente (líneas 122-129 de model_builder.py)
                # El solver_engine las agregará manualmente con la configuración correcta
                model_builder_prefs = {
                    'depot': current_preferences.get('depot', 0),
                    'start_time': current_preferences.get('start_time'),
                    'end_time': current_preferences.get('end_time'),
                    'budget_total': current_preferences.get('budget_total'),
                    'debug': current_preferences.get('debug', self.debug),
                    'penalties_enabled': False,  # NO agregar penalties en model_builder
                    # NO incluir min_visits, max_visits, time_matrix para evitar auto-configuración
                }

                model_builder = RoutingModelBuilder(
                    locations_data=data['locations'],
                    distance_matrix=data['distance_matrix'],
                    time_matrix=None,  # NO pasar time_matrix para evitar duplicación de dimensión
                    preferences=model_builder_prefs  # Usar preferences simplificadas
                )

                manager, routing, transit_idx = model_builder.build()

                if self.debug:
                    logger.debug("✓ Modelo construido")

                # 2. Configurar y resolver
                if self.debug:
                    logger.debug("Configurando solver...")

                # IMPORTANTE: El solver recibe las preferences COMPLETAS (con time_matrix)
                # para que pueda configurar las dimensiones manualmente
                solver = RoutingSolverEngine(
                    manager=manager,
                    routing=routing,
                    locations=data['locations'],
                    preferences=current_preferences,  # Preferences completas con time_matrix
                    use_disjunctions=True  # Generación automática usa disjunctions (lugares opcionales)
                )

                solution = solver.configure_and_solve()

                # 3. Si hay solución, extraerla
                if solution:
                    if self.debug:
                        logger.info("✅ Solución encontrada!")

                    extractor = SolutionExtractor(
                        manager=manager,
                        routing=routing,
                        solution=solution,
                        locations=data['locations'],
                        time_matrix=data['time_matrix'],
                        preferences=current_preferences
                    )

                    extracted = extractor.extract()

                    if extracted and extracted.get('validation', {}).get('is_valid', False):
                        if self.debug:
                            logger.info(f"✓ Solución válida extraída en intento {attempt}")

                        extracted['metadata'] = {
                            'attempt': attempt,
                            'method': 'ortools',
                            'relaxations_applied': attempt - 1
                        }

                        return extracted
                    else:
                        if self.debug:
                            logger.warning("⚠️ Solución extraída pero inválida")

                else:
                    if self.debug:
                        logger.warning(f"⚠️ No se encontró solución en intento {attempt}")

            except Exception as e:
                logger.error(f"❌ Error en intento {attempt}: {e}")
                if self.debug:
                    logger.exception(e)

            # 4. Si no es el último intento, relajar restricciones
            if attempt < max_attempts:
                if self.debug:
                    logger.info(f"\n🔧 Relajando restricciones para intento {attempt + 1}...")

                current_preferences = self._apply_relaxation(
                    current_preferences,
                    attempt
                )

        # No se encontró solución después de todos los intentos
        if self.debug:
            logger.warning(f"⚠️ No se encontró solución después de {max_attempts} intentos")

        return None

    def _apply_relaxation(self, preferences: dict, attempt: int) -> dict:
        """
        Aplica relajaciones progresivas según el intento.

        Args:
            preferences: Preferencias actuales
            attempt: Número de intento (1-based)

        Returns:
            dict: Preferencias relajadas
        """
        relaxed = copy.deepcopy(preferences)

        if self.relaxation_strategy == 'progressive':
            # Estrategia progresiva: aumentar gradualmente

            if attempt == 1:
                # Intento 2: Relajación suave
                relaxed = self._apply_soft_relaxation(relaxed)

            elif attempt == 2:
                # Intento 3: Relajación agresiva
                relaxed = self._apply_aggressive_relaxation(relaxed)

        else:  # aggressive
            # Aplicar todas las relajaciones de una vez
            relaxed = self._apply_aggressive_relaxation(relaxed)

        if self.debug:
            logger.debug(f"Relajaciones aplicadas:")
            logger.debug(f"  - Time window: {relaxed.get('end_time')}")
            logger.debug(f"  - Budget: ${relaxed.get('budget_total')}")
            logger.debug(f"  - Penalty multiplier: {relaxed.get('penalty_multiplier', 'default')}")

        return relaxed

    def _apply_soft_relaxation(self, preferences: dict) -> dict:
        """Aplica relajaciones suaves."""
        handler = FallbackHandler([], preferences, debug=self.debug)

        # +1 hora al time window
        preferences = handler.apply_relaxation('increase_time_window', intensity=1)

        # +15% presupuesto
        preferences = handler.apply_relaxation('increase_budget', intensity=1)

        # Aumentar penalizaciones para hacer lugares más opcionales
        preferences = handler.apply_relaxation('increase_penalties', intensity=1)

        return preferences

    def _apply_aggressive_relaxation(self, preferences: dict) -> dict:
        """Aplica relajaciones agresivas."""
        handler = FallbackHandler([], preferences, debug=self.debug)

        # +2 horas al time window
        preferences = handler.apply_relaxation('increase_time_window', intensity=2)

        # +30% presupuesto
        preferences = handler.apply_relaxation('increase_budget', intensity=2)

        # Reducir lugares requeridos
        if preferences.get('min_visits', 0) > 1:
            preferences['min_visits'] = max(1, preferences.get('min_visits', 1) - 1)

        # Ignorar time windows locales
        preferences = handler.apply_relaxation('ignore_time_windows', intensity=1)

        # Aumentar penalizaciones significativamente
        preferences = handler.apply_relaxation('increase_penalties', intensity=2)

        return preferences

    def _diagnose_failure(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Diagnostica por qué no se encontró solución.

        Returns:
            dict: Diagnóstico con issues y sugerencias
        """
        if self.debug:
            logger.info("\n🔍 Diagnosticando problema...")

        handler = FallbackHandler(
            locations=data['locations'],
            preferences=data['preferences'],
            distance_matrix=data['distance_matrix'],
            time_matrix=data['time_matrix'],
            debug=self.debug
        )

        diagnosis = handler.diagnose_and_suggest()

        if self.debug:
            logger.info(f"\nDiagnóstico ({diagnosis['severity']}):")
            logger.info(diagnosis['diagnosis'])
            if diagnosis['suggestions']:
                logger.info("\nSugerencias:")
                for suggestion in diagnosis['suggestions']:
                    logger.info(f"  • {suggestion}")

        return diagnosis

    def _generate_fallback_solution(self, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Genera solución usando algoritmo greedy.

        Returns:
            dict: Solución greedy o None
        """
        if self.debug:
            logger.info("\n🔄 Generando solución greedy de fallback...")

        try:
            handler = FallbackHandler(
                locations=data['locations'],
                preferences=data['preferences'],
                distance_matrix=data['distance_matrix'],
                time_matrix=data['time_matrix'],
                debug=self.debug
            )

            solution = handler.generate_greedy_fallback()

            if solution:
                solution['metadata'] = {
                    'method': 'greedy',
                    'reason': 'OR-Tools solver no encontró solución'
                }

                if self.debug:
                    logger.info(f"✓ Solución greedy generada: {solution['metrics']['places_visited']} lugares")

            return solution

        except Exception as e:
            logger.error(f"❌ Error generando fallback: {e}")
            if self.debug:
                logger.exception(e)
            return None

    def _adjust_durations_dynamically(
        self,
        locations: List[dict],
        preferences: dict,
        time_matrix: Optional[List[List[int]]]
    ) -> List[dict]:
        """
        Ajusta dinámicamente las duraciones de visita para que quepan más lugares en el itinerario.

        La duración se calcula basándose en:
        1. Horizonte de tiempo disponible (end_time - start_time)
        2. Número máximo de visitas deseadas (max_visits)
        3. Tiempo promedio estimado de viaje entre lugares

        Args:
            locations: Lista de lugares con sus duraciones actuales
            preferences: Preferencias del usuario
            time_matrix: Matriz de tiempos de viaje (en segundos)

        Returns:
            Lista de lugares con duraciones ajustadas
        """
        try:
            # Obtener parámetros
            start_time_str = preferences.get('start_time', '09:00')
            end_time_str = preferences.get('end_time', '18:00')
            max_visits = preferences.get('max_visits', 6)

            # Calcular horizonte de tiempo en minutos
            start_hours, start_mins = map(int, start_time_str.split(':'))
            end_hours, end_mins = map(int, end_time_str.split(':'))

            start_time_minutes = start_hours * 60 + start_mins
            end_time_minutes = end_hours * 60 + end_mins

            horizon_minutes = end_time_minutes - start_time_minutes

            if horizon_minutes <= 0:
                horizon_minutes = 24 * 60 + end_time_minutes - start_time_minutes

            # Estimar tiempo promedio de viaje si tenemos time_matrix
            avg_travel_time_minutes = 0
            if time_matrix and len(time_matrix) > 1:
                # Calcular promedio de tiempos de viaje (excluyendo diagonal)
                total_time = 0
                count = 0
                for i in range(len(time_matrix)):
                    for j in range(len(time_matrix[i])):
                        if i != j:
                            total_time += time_matrix[i][j]
                            count += 1

                if count > 0:
                    avg_travel_time_minutes = (total_time / count) / 60  # Convertir a minutos

            # Calcular tiempo disponible para visitas
            # Asumimos max_visits lugares + viajes entre ellos
            estimated_total_travel = avg_travel_time_minutes * (max_visits + 1)  # +1 para regresar al depot
            available_for_visits = horizon_minutes - estimated_total_travel

            # Calcular duración óptima por lugar
            if max_visits > 0:
                optimal_duration = available_for_visits / max_visits
            else:
                optimal_duration = 60  # Default

            # Aplicar límites razonables
            # Mínimo 30 minutos, máximo 90 minutos
            optimal_duration = max(30, min(90, optimal_duration))

            if self.debug:
                logger.info(f"📊 Ajuste dinámico de duraciones:")
                logger.info(f"  - Horizonte: {horizon_minutes} min ({start_time_str} - {end_time_str})")
                logger.info(f"  - Max visitas deseadas: {max_visits}")
                logger.info(f"  - Tiempo promedio de viaje: {avg_travel_time_minutes:.1f} min")
                logger.info(f"  - Tiempo total estimado de viaje: {estimated_total_travel:.1f} min")
                logger.info(f"  - Tiempo disponible para visitas: {available_for_visits:.1f} min")
                logger.info(f"  - Duración óptima por lugar: {optimal_duration:.1f} min")

            # Crear copia de locations con duraciones ajustadas
            adjusted_locations = []
            for i, location in enumerate(locations):
                adjusted_loc = location.copy()

                # No ajustar el depot (índice 0)
                if i == 0:
                    adjusted_locations.append(adjusted_loc)
                    continue

                # Ajustar duración
                old_duration = adjusted_loc.get('duration_minutes', 60)
                adjusted_loc['duration_minutes'] = int(optimal_duration)

                if self.debug and i < 3:  # Solo log de los primeros 3 para no saturar
                    logger.debug(f"  - {location.get('name', f'Location {i}')}: {old_duration} → {int(optimal_duration)} min")

                adjusted_locations.append(adjusted_loc)

            return adjusted_locations

        except Exception as e:
            if self.debug:
                logger.warning(f"⚠️ Error ajustando duraciones dinámicamente: {e}, usando duraciones originales")
            return locations

    def _generate_minimal_fallback(
        self,
        locations: List[dict],
        preferences: dict
    ) -> Dict[str, Any]:
        """
        Genera una solución mínima (solo depot) como último recurso.

        Returns:
            dict: Solución mínima
        """
        if self.debug:
            logger.warning("⚠️ Generando solución mínima de emergencia")

        depot = preferences.get('depot', 0)

        # Si locations está vacío o depot es inválido, generar respuesta mínima
        if not locations or depot < 0 or depot >= len(locations):
            return {
                'route': [],
                'metrics': {
                    'total_score': 0,
                    'total_cost': 0,
                    'total_travel_time': 0,
                    'total_visit_time': 0,
                    'total_activity_time': 0,
                    'total_time': 0,
                    'places_visited': 0,
                    'places_dropped': 0,
                    'efficiency': 0,
                    'average_score': 0
                },
                'validation': {
                    'is_valid': False,
                    'violations': ['Datos de entrada inválidos'],
                    'warnings': [],
                    'checks': {}
                },
                'status': 'fallback',  # CAMBIAR de 'failed' a 'fallback'
                'method': 'minimal',
                'metadata': {
                    'reason': 'Datos de entrada inválidos'
                }
            }

        return {
            'route': [
                {
                    'index': 0,
                    'node': depot,
                    'location_id': depot,  # Agregar location_id
                    'id': depot,  # Agregar id
                    'place_id': 'depot',
                    'name': locations[depot].get('name', 'Punto de partida'),
                    'arrival_time': preferences.get('start_time', '09:00'),
                    'departure_time': preferences.get('start_time', '09:00'),
                    'time_at_location': 0,
                    'travel_time_from_previous': 0,
                    'cost': 0,
                    'score': 0,
                    'is_depot': True
                }
            ],
            'metrics': {
                'total_score': 0,
                'total_cost': 0,
                'total_travel_time': 0,
                'total_visit_time': 0,
                'total_activity_time': 0,
                'total_time': 0,
                'places_visited': 0,
                'places_dropped': len(locations) - 1,
                'efficiency': 0,
                'average_score': 0  # Agregar average_score
            },
            'validation': {
                'is_valid': False,
                'violations': ['No se pudo generar itinerario'],
                'warnings': [],
                'checks': {}
            },
            'status': 'fallback',  # CAMBIAR de 'failed' a 'fallback'
            'method': 'minimal',
            'metadata': {
                'reason': 'Error crítico en optimización'
            }
        }

    def _format_output(
        self,
        solution: Optional[Dict[str, Any]],
        data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Formatea la salida final agregando metadata adicional.

        Args:
            solution: Solución generada
            data: Datos preparados

        Returns:
            dict: Solución formateada
        """
        if not solution:
            return self._generate_minimal_fallback(
                data['locations'],
                data['preferences']
            )

        # Agregar información adicional
        if 'metadata' not in solution:
            solution['metadata'] = {}

        solution['metadata']['num_locations_total'] = len(data['locations'])
        solution['metadata']['preferences_used'] = {
            'budget': data['preferences'].get('budget_total'),
            'time_window': f"{data['preferences'].get('start_time')} - {data['preferences'].get('end_time')}"
        }

        return solution

    def _generate_simple_time_matrix(self, locations: List[dict]) -> List[List[int]]:
        """
        Genera una matriz de tiempos simple basada en distancias euclidianas.

        Args:
            locations: Lista de ubicaciones

        Returns:
            list: Matriz de tiempos en segundos
        """
        n = len(locations)
        matrix = [[0] * n for _ in range(n)]

        for i in range(n):
            for j in range(n):
                if i == j:
                    matrix[i][j] = 0
                else:
                    # Calcular distancia euclidiana simple
                    lat1 = locations[i].get('location', {}).get('lat', locations[i].get('latitude', 0))
                    lon1 = locations[i].get('location', {}).get('lng', locations[i].get('longitude', 0))
                    lat2 = locations[j].get('location', {}).get('lat', locations[j].get('latitude', 0))
                    lon2 = locations[j].get('location', {}).get('lng', locations[j].get('longitude', 0))

                    # Distancia euclidiana aproximada en grados
                    dist = ((lat2 - lat1)**2 + (lon2 - lon1)**2)**0.5

                    # Convertir a tiempo aproximado (asumiendo ~40 km/h en ciudad)
                    # 1 grado ≈ 111 km, 40 km/h = 0.011 km/s
                    time_seconds = int(dist * 111 * 1000 / 11)  # aproximación
                    matrix[i][j] = max(60, time_seconds)  # mínimo 1 minuto

        return matrix

