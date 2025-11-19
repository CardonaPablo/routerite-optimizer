# app/blueprints/optimization.py - OPTIMIZATION ENDPOINTS

from flask import Blueprint, request, jsonify, current_app
import time
import hashlib
import json

from app.schemas.request_schemas import validate_optimization_request
from app.schemas.response_schemas import format_optimization_response
from app.utils.cache import get_cached_solution, cache_solution
from app.utils.rate_limiter import check_rate_limit
from app.utils.decorators import require_json, handle_errors

optimization_bp = Blueprint('optimization', __name__)

# Servicios (lazy initialization)
_optimizer_service = None


def get_optimizer_service():
    """Lazy initialization del optimizer service"""
    global _optimizer_service

    if _optimizer_service is None:
        from app.services.optimizer_service import OptimizerService
        from app.services.mapbox_service import MapboxService
        from app.services.scoring_service import ScoringService

        # Inicializar servicios
        mapbox_api_key = current_app.config.get('MAPBOX_API_KEY') or current_app.config.get('MAPBOX_ACCESS_TOKEN')
        mapbox_service = MapboxService(access_token=mapbox_api_key)
        scoring_service = ScoringService()
        _optimizer_service = OptimizerService(mapbox_service, scoring_service)

    return _optimizer_service


@optimization_bp.route('/optimize-itinerary', methods=['POST'])
@require_json
@handle_errors
def optimize_itinerary():
    """
    Optimiza un itinerario turístico

    POST /api/v1/optimization/optimize-itinerary

    Acepta dos formatos:

    1. Formato interno:
    {
        "origin": {
            "latitude": 20.6737,
            "longitude": -103.3444,
            "name": "Hotel Centro"
        },
        "candidates": [
            {
                "id": "place_1",
                "name": "Museo Cabañas",
                "latitude": 20.6756,
                "longitude": -103.3419,
                "score": 95,
                "cost": 70,
                "duration_minutes": 120,
                "opening_time": "09:00",
                "closing_time": "18:00",
                "experience_type": "cultura"
            }
        ],
        "preferences": {
            "start_time": "08:00",
            "end_time": "20:00",
            "max_places": 5,
            "budget_total": 500
        }
    }

    2. Formato externo:
    {
      "itinerary": { ... },
      "candidate_places": [ ... ],
      "metadata": { ... }
    }

    Returns:
        JSON con itinerario optimizado
    """
    start_time = time.time()

    # 1. Obtener datos
    # original_data = request.get_json()
    original_data = {'candidate_places': [{'category': {'id': '4bf58dd8d48988d188941735', 'name': 'Soccer Stadium'}, 'description': 'Es el tercer estadio de fútbol más grande de México, ubicado en la ciudad de Guadalajara; lleno de pasión, historia, y tradición, con 57 años de vida.', 'distance_from_origin': 0, 'estimated_cost': 2, 'estimated_duration': 30, 'fsq_place_id': '4c2a4076355cef3b6ff6cc56', 'hours': {'display': '', 'is_open': False}, 'location': {'lat': 20.704739705183716, 'lng': -103.32810716216717}, 'name': 'Estadio Jalisco', 'photos': ['https://fastly.4sqi.net/img/general/original/71757428_0vpEk4h8TjB-ZJ88846cynIgRGRTn9El22cwA4uJyY8.jpg', 'https://fastly.4sqi.net/img/general/original/26533603_tzD6zOEOKU8DMIUzjKuYaCB4xNKTNHILELI8vXmdVb4.jpg', 'https://fastly.4sqi.net/img/general/original/33391237_gcsybBtZzf_hQBVUS-NFf1FOfI1cWUqJGhz09LKkPiw.jpg', 'https://fastly.4sqi.net/img/general/original/33391237_YBtQvHPslfhwRFgcT5teAz-zMXkI3WnUzgbCZbF7_i0.jpg', 'https://fastly.4sqi.net/img/general/original/53914266_q8gi7AUUOcxvDoiyJLZFSG8SzGnsPWUMpHFu9GF_T-Y.jpg'], 'price_level': 2, 'rating': 8.5, 'score': 100}, {'category': {'id': '4bf58dd8d48988d188941735', 'name': 'Soccer Stadium'}, 'description': 'Es el tercer estadio de fútbol más grande de México, ubicado en la ciudad de Guadalajara; lleno de pasión, historia, y tradición, con 57 años de vida.', 'distance_from_origin': 3982, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '4c2a4076355cef3b6ff6cc56', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.704739705183716, 'lng': -103.32810716216717}, 'name': 'Estadio Jalisco', 'photos': ['https://fastly.4sqi.net/img/general/300x300/71757428_0vpEk4h8TjB-ZJ88846cynIgRGRTn9El22cwA4uJyY8.jpg', 'https://fastly.4sqi.net/img/general/300x300/26533603_tzD6zOEOKU8DMIUzjKuYaCB4xNKTNHILELI8vXmdVb4.jpg', 'https://fastly.4sqi.net/img/general/300x300/33391237_gcsybBtZzf_hQBVUS-NFf1FOfI1cWUqJGhz09LKkPiw.jpg', 'https://fastly.4sqi.net/img/general/300x300/33391237_YBtQvHPslfhwRFgcT5teAz-zMXkI3WnUzgbCZbF7_i0.jpg', 'https://fastly.4sqi.net/img/general/300x300/53914266_q8gi7AUUOcxvDoiyJLZFSG8SzGnsPWUMpHFu9GF_T-Y.jpg'], 'price_level': 2, 'rating': 8.5, 'score': 82}, {'category': {'id': '4bf58dd8d48988d188941735', 'name': 'Soccer Stadium'}, 'description': '', 'distance_from_origin': 11931, 'estimated_cost': 300, 'estimated_duration': 120, 'fsq_place_id': '4c2d120211cb9c74e3b972b3', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.6820677821692, 'lng': -103.46255421638489}, 'name': 'Akron Stadium (Estadio Akron)', 'photos': ['https://fastly.4sqi.net/img/general/300x300/43920484_YvRA5BoqolTfDs_T8MLw4rmSA1q0GaAi2ySwq_G_z8U.jpg', 'https://fastly.4sqi.net/img/general/300x300/71757428_pftfmX8SH2SRD2POkVnvVpbJ9fnnu3tEnh-gXHLiC_Y.jpg', 'https://fastly.4sqi.net/img/general/300x300/1389041844_D1b0y8yNGOkO6ZTY-n-yrIiiqIE7qg55aFBOykJ2Lc8.jpg', 'https://fastly.4sqi.net/img/general/300x300/50015285_7tEvIUzJb8NWpA9EW370rScgnxurNdD8H9t5G-CdY6w.jpg', 'https://fastly.4sqi.net/img/general/300x300/6843215_zP-xUBg9ra84niufxN4WYnwY13EWyrm83kF6ypecbaw.jpg'], 'price_level': 3, 'rating': 9, 'score': 72}, {'category': {'id': '4bf58dd8d48988d1f6941735', 'name': 'Department Store'}, 'description': 'Liverpool es parte de mi vida', 'distance_from_origin': 3931, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '4e80f3a9b8f798c85efdb960', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.648800605705784, 'lng': -103.32175390756574}, 'name': 'Liverpool', 'photos': ['https://fastly.4sqi.net/img/general/300x300/Q2LRW4F1CTOA3LOVW3TOOFRYGKEEIZVU0KOLTVCO3WZWRSKK.jpg', 'https://fastly.4sqi.net/img/general/300x300/24071515_R_jn8fuOXKhGdOgkiWLxCZx0cxVB-WOQ3l7n37l-W-U.jpg', 'https://fastly.4sqi.net/img/general/300x300/12794027__zx3-WUulp7fi1yt2cB3cSrvGaww-OelZgvQH7Ts-JU.jpg', 'https://fastly.4sqi.net/img/general/300x300/517476111_NAIPdJJmBOQHcE04WTFMPzyPd6Ak0htuFenBKl0X-Fk.jpg', 'https://fastly.4sqi.net/img/general/300x300/21400123_6wOjZ0ug6JVLPklpCtgbyJICK6MHX-gTs6s6AddI4Ec.jpg'], 'price_level': 2, 'rating': 8.5, 'score': 82}, {'category': {'id': '4bf58dd8d48988d163941735', 'name': 'Park'}, 'description': '', 'distance_from_origin': 5465, 'estimated_cost': 200, 'estimated_duration': 135, 'fsq_place_id': '4bf6a73f4d5f20a175a999fe', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.70412532523322, 'lng': -103.38980327948218}, 'name': 'Bosque Los Colomos II', 'photos': ['https://fastly.4sqi.net/img/general/300x300/3365510_m3HSTvEmyA-BmFlAzM4h1bAhWBf8anu4z906sKoKKYE.jpg', 'https://fastly.4sqi.net/img/general/300x300/32057755_YEDhICQCBNHy547CiPWXk6c9Jq0ZGQMI-ooJILlH0cg.jpg', 'https://fastly.4sqi.net/img/general/300x300/66005323_CXddqCD7ugLbxj7CLEdvuhzn7xBSQegvke48jv4NVJw.jpg', 'https://fastly.4sqi.net/img/general/300x300/1380408182_YynQcSzKky0CLkUygd0Q-orGM1qaX5YWWB4k-83xXOQ.jpg', 'https://fastly.4sqi.net/img/general/300x300/48268997_g-RvVPwrFS-dieRqNBZtGxtSY-tAF31vJh_4Q37U2yQ.jpg'], 'price_level': 2, 'rating': 9.4, 'score': 82}, {'category': {'id': '4bf58dd8d48988d163941735', 'name': 'Park'}, 'description': '', 'distance_from_origin': 3693, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '4e83bb78550339dd987908ac', 'hours': {'display': 'Mon–Sun: 7:00 AM–9:30 PM', 'is_open': True}, 'location': {'lat': 20.669584, 'lng': -103.31292}, 'name': 'Parque La Penal', 'photos': ['https://fastly.4sqi.net/img/general/300x300/29214470_9-eaAuUYHQxkPuARB2TMm_VKLEbf6RgQHCq0-2PVCJg.jpg', 'https://fastly.4sqi.net/img/general/300x300/476267299_aD1IcUqPk44BhyI2tWv-Ma4to1RmXYt2Jy7JbSJINU0.jpg', 'https://fastly.4sqi.net/img/general/300x300/45632554_zZZZpgrt9bedfHhsmla3mlUmlZlxI0XX5UpzNqYn6Xk.jpg', 'https://fastly.4sqi.net/img/general/300x300/383868778_R8NpZl9pPYEezqemmL8K8QDtgPfp0RR_9u-Jz2cROv8.jpg', 'https://fastly.4sqi.net/img/general/300x300/383868778_sC7ncyPtHQoi4lhP9EYW6-2FDQpZjHN_hj2QkTDAFjA.jpg'], 'price_level': 2, 'rating': 6.8, 'score': 76}, {'category': {'id': '4bf58dd8d48988d163941735', 'name': 'Park'}, 'description': '', 'distance_from_origin': 9612, 'estimated_cost': 200, 'estimated_duration': 135, 'fsq_place_id': '4bc1ee90920eb713894e1b2c', 'hours': {'display': 'Mon–Sun: 6:00 AM–10:00 PM', 'is_open': True}, 'location': {'lat': 20.671264141548797, 'lng': -103.44051178844823}, 'name': 'Parque Metropolitano', 'photos': ['https://fastly.4sqi.net/img/general/300x300/32708939_rlsCgNiKrt2yI2TRx_9RptFv8eqDhIawYyZVegjSF28.jpg', 'https://fastly.4sqi.net/img/general/300x300/12209612_XpkWHjSqNr3kU3oUnIyiZPok4hy6I_Uv9P6vthp4fpA.jpg', 'https://fastly.4sqi.net/img/general/300x300/42396929_W0zwQRj1lJeD6oykDZ1JPCANJa5mc2ohEuIcK4eA8X8.jpg', 'https://fastly.4sqi.net/img/general/300x300/132779284_CyAXIFyS8Yvjw9nfax-gPeyAxenMBVG4OBn0IcjsB6w.jpg', 'https://fastly.4sqi.net/img/general/300x300/45079210_u2dtmJfx8di0CM18NfRpTwZ4wfjLXLcfdDVxWqqedZ4.jpg'], 'price_level': 2, 'rating': 9.5, 'score': 74}, {'category': {'id': '4bf58dd8d48988d163941735', 'name': 'Park'}, 'description': '', 'distance_from_origin': 9332, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '4f05ae230e61b14c2881e25a', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.649835767061063, 'lng': -103.43400641348582}, 'name': 'Parque de las Pistas', 'photos': ['https://fastly.4sqi.net/img/general/300x300/6394829_yrum2G_xeO-ebN1QwZCWGzzQJETDnRhli_6sKZNqwBU.jpg', 'https://fastly.4sqi.net/img/general/300x300/6394829_3bFMnu0n5WEVCV4u8EjOkaSnK6vrD5GQAg7_5_HJlXE.jpg', 'https://fastly.4sqi.net/img/general/300x300/7195827_cB_LNf5DhzwJmFAzVV44xldbLGYKFXM-eeELeB_lrEo.jpg', 'https://fastly.4sqi.net/img/general/300x300/7195827__d4lJbhwm1pi8h09x1bk6IrRGmSTJic_LlJqmHOjboE.jpg', 'https://fastly.4sqi.net/img/general/300x300/7195827_BkLC3pNhLTXNac3TemSmZ_LV0FIoUPaFcw1TGOJqV74.jpg'], 'price_level': 2, 'rating': 7.8, 'score': 69}, {'category': {'id': '4bf58dd8d48988d164941735', 'name': 'Plaza'}, 'description': '', 'distance_from_origin': 5389, 'estimated_cost': 200, 'estimated_duration': 135, 'fsq_place_id': '4e6aa5381495acb0c6d9da7b', 'hours': {'display': 'Mon–Sun: 24 Hours', 'is_open': True}, 'location': {'lat': 20.63946745935424, 'lng': -103.31190597423561}, 'name': 'Jardín Hidalgo', 'photos': ['https://fastly.4sqi.net/img/general/300x300/122181388_XgL4uh-jPUNqBzeKbgWFfU6V6L5pV9JXsU0_WpdTamU.jpg', 'https://fastly.4sqi.net/img/general/300x300/19808666_tTeI2KvRscwIIJQtn2bs7ofp8T6ya9g_rakjkE7eRBw.jpg', 'https://fastly.4sqi.net/img/general/300x300/52935927_M7H7FOxyW4s_54ovozjIMDvzYOMoJlSJGc6MgABOSB8.jpg', 'https://fastly.4sqi.net/img/general/300x300/6470670_suKZT02iWdWvFruU3h31Bpd6zkyt51TVejt8vxe1Cqw.jpg', 'https://fastly.4sqi.net/img/general/300x300/13432088_HUKfkGuPK40NkKJO-mAF7LzRAUYfvjGVk_lIHmr7t6A.jpg'], 'price_level': 2, 'rating': 9.1, 'score': 81}, {'category': {'id': '4bf58dd8d48988d17f941735', 'name': 'Movie Theater'}, 'description': '', 'distance_from_origin': 5894, 'estimated_cost': 200, 'estimated_duration': 135, 'fsq_place_id': '596818b51de7657c78a2e36e', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.672895699098163, 'lng': -103.40478690808709}, 'name': 'Cinépolis VIP', 'photos': ['https://fastly.4sqi.net/img/general/300x300/224302_NeS95p-45tDrxvTrz11fu6d3YBR3lgOf_fjubW45cIk.jpg', 'https://fastly.4sqi.net/img/general/300x300/59738920_JPBCGmg8jYzT3yqpjp9mudKoVG4lT58c_xKMglkyvTQ.jpg', 'https://fastly.4sqi.net/img/general/300x300/55976350_a_BpHrfeh5lUyyqU9q5fG5r0gwYKO1yvzwG1AJ5h198.jpg', 'https://fastly.4sqi.net/img/general/300x300/24764365_tlCzFrpJi8BrLQr_XPqxB3sd5C2D0QaXKHBhK2CB65o.jpg', 'https://fastly.4sqi.net/img/general/300x300/12346271_J9xHbKn5MeZSW0_f0_MX05WQgDDcZJhAcsr44jx0i6w.jpg'], 'price_level': 2, 'rating': 9.1, 'score': 80}, {'category': {'id': '4bf58dd8d48988d17f941735', 'name': 'Movie Theater'}, 'description': 'Cinépolis es la cadena #1 de exhibición cinematográfica en México.', 'distance_from_origin': 8872, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '4b68f138f964a52023942be3', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.677257960115437, 'lng': -103.43337957000077}, 'name': 'Cinépolis', 'photos': ['https://fastly.4sqi.net/img/general/300x300/3428670_2_q8SFZtkhxiDxPjmZs_rs4EEtwOWXFs3XN_t8OVQno.jpg', 'https://fastly.4sqi.net/img/general/300x300/80614589_pb51L4j3zW3Ga3AJvk9l8xzYBie306MT1QcnTks9P4c.jpg', 'https://fastly.4sqi.net/img/general/300x300/78734759_vJC3986j2R1J8fphrZ3b9bs0rcZbz830iol0GW6iOKk.jpg', 'https://fastly.4sqi.net/img/general/300x300/6394829_CkLrUEiHYOI970NkAckIvCPaSsVBZdsWQ0ZFMTZTLVE.jpg', 'https://fastly.4sqi.net/img/general/300x300/681791_3gwBz7hBLV5YGmNhimBDj0dc7q57QuLKI0hq9duyP24.jpg'], 'price_level': 2, 'rating': 8.9, 'score': 73}, {'category': {'id': '4f4528bc4b90abdf24c9de85', 'name': 'Sports and Recreation'}, 'description': '', 'distance_from_origin': 5156, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '4cdeadac825e721ef1d76b45', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.698763581055143, 'lng': -103.39017021753563}, 'name': 'Unidad Deportiva Revolución', 'photos': ['https://fastly.4sqi.net/img/general/300x300/26533603_ZMabdCAR80w_JbhirkP5GusTmfeedsNGodK0GKkH0IY.jpg', 'https://fastly.4sqi.net/img/general/300x300/11747468_KJkj_QQB3cQRnyHv1KpYGEdlvtOIhMqjRtbxP-JohSo.jpg', 'https://fastly.4sqi.net/img/general/300x300/1380408182_I4iQVzkv_wc6FRQUYljt107rjvIBMx6Qi-NKieYv2KM.jpg', 'https://fastly.4sqi.net/img/general/300x300/13432088_343Gi1MTQtz_3Jg1kBFQzVg0HzjNkyCflhhgJ8ETlRI.jpg', 'https://fastly.4sqi.net/img/general/300x300/13432088_yn-G4T2HiTQ3mRUipWq0QtpisWCd3FSYXzGc8xL6ghA.jpg'], 'price_level': 2, 'rating': 8.8, 'score': 80}, {'category': {'id': '4f4528bc4b90abdf24c9de85', 'name': 'Sports and Recreation'}, 'description': '', 'distance_from_origin': 7187, 'estimated_cost': 200, 'estimated_duration': 135, 'fsq_place_id': '4beeb1f3e24d20a164337314', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.713783046648924, 'lng': -103.40275798738364}, 'name': 'Club Atlas Colomos', 'photos': ['https://fastly.4sqi.net/img/general/300x300/122181388_JMtRw2Og9i1cjAM2TVmzvZu-7-FYGNgYpw1jNfNjlu4.jpg', 'https://fastly.4sqi.net/img/general/300x300/114820115_XoeRDbJtq15I6faVHSnpCHL3hBF5rEgIaUnxJSXoS48.jpg', 'https://fastly.4sqi.net/img/general/300x300/1378568967_XTMHllKsSzhpqCV2iwQYY6H-uZOunFtiaHHLK7XBl50.jpg', 'https://fastly.4sqi.net/img/general/300x300/114820115_xQzaYXZEEepbMh9a5c6lCI9fojJiKlRtLDgPDkjIaog.jpg', 'https://fastly.4sqi.net/img/general/300x300/26533603_MTTWy7vMUPdiy781hUTdoRBcOYAIYP-C-L0YIpKESDo.jpg'], 'price_level': 2, 'rating': 9.4, 'score': 79}, {'category': {'id': '4bf58dd8d48988d184941735', 'name': 'Stadium'}, 'description': '', 'distance_from_origin': 3815, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '4ce80cd694daa090ffd01c29', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.648527202745747, 'lng': -103.32371234893799}, 'name': 'Velódromo Panamericano', 'photos': ['https://fastly.4sqi.net/img/general/300x300/9189490_OzMCGzBZkgEvhK0Gx0tjRNlZ-yMX8S_WS8DUFu8QEaQ.jpg', 'https://fastly.4sqi.net/img/general/300x300/49091759_yu-ki2_zo9_jG3zUF9fv8HtMToCQGoKi38A1bb2zHdM.jpg', 'https://fastly.4sqi.net/img/general/300x300/1358215840_oH9NMw4BOU-ND_JJsk9wgljhRo7LpsN1dfRzq7_dZgI.jpg', 'https://fastly.4sqi.net/img/general/300x300/27207490_Yv4o27xiKqU8wD7ZcWbhPYtDELN5BYvwOKs6-gI-PVg.jpg', 'https://fastly.4sqi.net/img/general/300x300/27207490_bBzR69GfByqmYN0T-i7YNQUNH9fYR_ieCPa_oQt4810.jpg'], 'price_level': 2, 'rating': 7.9, 'score': 80}, {'category': {'id': '4bf58dd8d48988d184941735', 'name': 'Stadium'}, 'description': '', 'distance_from_origin': 5724, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '4e7bc2ad8998913c83b5a69c', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.65306733253961, 'lng': -103.29788476658386}, 'name': 'Estadio Panamericano De Balon Mano', 'photos': ['https://fastly.4sqi.net/img/general/300x300/124692562_wHQ28UXD2LPFmCMy_adgd72vJDhJKotGlLav0ch_ZcU.jpg', 'https://fastly.4sqi.net/img/general/300x300/80326234_5I1rHg-pyfW2d5M0AvQ4w0Gv4fBGxO5yCdSN7mZFqHA.jpg', 'https://fastly.4sqi.net/img/general/300x300/45117151_y8mgdmkEG0IlJWfeJMDlaTsHRnkZk3EK4ENvrKAmNdM.jpg', 'https://fastly.4sqi.net/img/general/300x300/50226430_Ilb8Q6KwcVBgravefsu1XW2ZodqKj4Y_Ia5zv9guF-s.jpg', 'https://fastly.4sqi.net/img/general/300x300/52163235_MqMMQ89b8wyXdh6c4fQf4pPsctfvJQMwf0S4XZEHqN0.jpg'], 'price_level': 2, 'rating': None, 'score': 64}, {'category': {'id': '4bf58dd8d48988d1fd941735', 'name': 'Shopping Mall'}, 'description': '', 'distance_from_origin': 3388, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '4b5e1488f964a520907c29e3', 'hours': {'display': 'Mon–Sun: 6:00 AM–2:30 AM', 'is_open': True}, 'location': {'lat': 20.673851633439924, 'lng': -103.38069985192803}, 'name': 'Centro Magno', 'photos': ['https://fastly.4sqi.net/img/general/300x300/1410491614_xumdi1u-H8XSQqKXs2yfeJcDLAUGJ3t7xEBG3qMtAGs.jpg', 'https://fastly.4sqi.net/img/general/300x300/26533603_vviHPbxpuxZ0epKckYWwjK8O0cUrAVTs5Fyabb5DIJI.jpg', 'https://fastly.4sqi.net/img/general/300x300/26533603_Wvra5R7tJKC6AQtvFjeDrBz-ctYtykjgJPyybCoR69A.jpg', 'https://fastly.4sqi.net/img/general/300x300/677069_1wLDFUWJWuQ5oehn3G5Wv9nAsgfjlyfRE_f8PAuRK3s.jpg', 'https://fastly.4sqi.net/img/general/300x300/79186592_hpxxyx-NmEOiIJS1---9zUy2MHQHIADlrKb34ViORs4.jpg'], 'price_level': 2, 'rating': 6.7, 'score': 77}, {'category': {'id': '4bf58dd8d48988d17b941735', 'name': 'Zoo'}, 'description': '', 'distance_from_origin': 6875, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '4c1f85fd63750f47523cbb67', 'hours': {'display': 'Wed–Sun: 10:00 AM–6:00 PM', 'is_open': True}, 'location': {'lat': 20.724078369575736, 'lng': -103.3090086999693}, 'name': 'Zoológico Guadalajara', 'photos': ['https://fastly.4sqi.net/img/general/300x300/83132662_cIcykUf6N9Nlbwp8AF6U0OValByLoZF4gJWoA5j8_SU.jpg', 'https://fastly.4sqi.net/img/general/300x300/83132662_3-9c7MEJzBgeEllLotYJ_Tv5QzQe5Bl__UDH562yNcE.jpg', 'https://fastly.4sqi.net/img/general/300x300/33455028_SdxWOzzGfR7wYxODOmrsxQzKqdHIgkEN6zRgCcDOEEc.jpg', 'https://fastly.4sqi.net/img/general/300x300/11345812_QzFIRm1Pz9BcFmMK34fcd9rtIdIOv7AxRv7SwcD0R-4.jpg', 'https://fastly.4sqi.net/img/general/300x300/23213824_fdcsKxLnHTvXF4J1sGPm2Ea7zvnZjak_Z2NDreBPtvM.jpg'], 'price_level': 2, 'rating': 8.9, 'score': 77}, {'category': {'id': '4bf58dd8d48988d17b941735', 'name': 'Zoo'}, 'description': '', 'distance_from_origin': 7399, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '4d5042799b27721efd44ac46', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.728521235193064, 'lng': -103.30697609872523}, 'name': 'Safari Masai Mara', 'photos': ['https://fastly.4sqi.net/img/general/300x300/13432088_RlKhai7Zhlmf0dC-4M3GWCEIEFPGPjDswf8e5mzmVd8.jpg', 'https://fastly.4sqi.net/img/general/300x300/13432088_l-4UmWnruPMKOG2tHxV3Ym6U6FFpqiNldv7gQkQwB44.jpg', 'https://fastly.4sqi.net/img/general/300x300/13432088_U2Fmh2j-heb7aqimgvvTqRWnwN4q2-IF-VRp4-reEf4.jpg', 'https://fastly.4sqi.net/img/general/300x300/13432088_Yzae91A-5EfixE2ExFBi8BmWj8PMijRZYHSjjoID7jk.jpg', 'https://fastly.4sqi.net/img/general/300x300/13432088_hHbWjouz81Xm1d1qJnoHRkB9fyd_ItNelhXA_MjQZnk.jpg'], 'price_level': 2, 'rating': 8.8, 'score': 76}, {'category': {'id': '4bf58dd8d48988d1f2931735', 'name': 'Performing Arts Venue'}, 'description': '', 'distance_from_origin': 7449, 'estimated_cost': 300, 'estimated_duration': 135, 'fsq_place_id': '4b7ab92ff964a52045392fe3', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.733623657179656, 'lng': -103.38122806866839}, 'name': 'Auditorio Telmex', 'photos': ['https://fastly.4sqi.net/img/general/300x300/15029193_5bUmW1dtGwINAAjY_4SH1vTQfV11KvzVirRzJH2BlCY.jpg', 'https://fastly.4sqi.net/img/general/300x300/45632554_7_hXnZfESUA1ZxPkC4EIROASINMwiJtYRplUF2IOf7U.jpg', 'https://fastly.4sqi.net/img/general/300x300/81035863_eiskPlKfv58m0-ro4i6gJnz5cVENOc_HfYL0bVCe6cw.jpg', 'https://fastly.4sqi.net/img/general/300x300/53914266_JdqJsyZozCC4-iLgr5nCQOeUKa1uBLWPrFNS3WsGYVQ.jpg', 'https://fastly.4sqi.net/img/general/300x300/33391237_3auA_jskk7gqeb6H_VVnO-VyeznoMyGg5xNTBH1S9yE.jpg'], 'price_level': 3, 'rating': 9.2, 'score': 77}, {'category': {'id': '4bf58dd8d48988d165941735', 'name': 'Scenic Lookout'}, 'description': '', 'distance_from_origin': 8230, 'estimated_cost': 200, 'estimated_duration': 135, 'fsq_place_id': '4d4d598dd6f3224b44f59aa6', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.725366, 'lng': -103.290883}, 'name': 'Barranca de Huentitán', 'photos': ['https://fastly.4sqi.net/img/general/300x300/12346271_jvXBUXl70qjFzhcGdW3bUVf-S8QoUjxcwI1GRT6To4g.jpg', 'https://fastly.4sqi.net/img/general/300x300/6065418_mqN_h78QaJCQETbsZZ490Ckh3ScxmGG34nFH3vPloe8.jpg', 'https://fastly.4sqi.net/img/general/300x300/65419646_nFpFnFyr3PARzCOOljFg2sM-GCDeWcIVCsUPeYTtiWQ.jpg', 'https://fastly.4sqi.net/img/general/300x300/39289446_ePaTmOwezYpXCOOGwbLtzKMKuBkkDCvz7SA1h0SUJMQ.jpg', 'https://fastly.4sqi.net/img/general/300x300/84869306_F3E09_dbAo6zZXG65tEEDOI4ADpWlBV2WoQD2ssQ6wk.jpg'], 'price_level': 2, 'rating': 9.2, 'score': 76}, {'category': {'id': '56aa371be4b08b9a8d573532', 'name': 'Exhibit'}, 'description': '', 'distance_from_origin': 7590, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '5739c6f7498e876367b874d7', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.73013, 'lng': -103.30623}, 'name': 'Selva Tropical', 'photos': ['https://fastly.4sqi.net/img/general/300x300/64341835_gDn8iw2RoRI54vgRShfrIfgipst6vp2fZHo44OAFzAY.jpg', 'https://fastly.4sqi.net/img/general/300x300/16057935_jOsZ1HOdiGKrCyXmjtkVHPM5YkOX4PSY32q8LnVziuA.jpg', 'https://fastly.4sqi.net/img/general/300x300/19395527_1pRf9FFG_BMyHqm-ms0VEBQsU8AaHQLeIHWP2p0DZmI.jpg', 'https://fastly.4sqi.net/img/general/300x300/19395527_cFeH_HrQ1-kJ76TsVRuj2-Sj9RFecgEMVL99fFcZrUQ.jpg', 'https://fastly.4sqi.net/img/general/300x300/19395527_PhS1r7p-KlwPsDTE0ONvUrdSDiNr7gPrYoJhPqoZQlM.jpg'], 'price_level': 2, 'rating': 8.7, 'score': 75}, {'category': {'id': '4bf58dd8d48988d196941735', 'name': 'Hospital'}, 'description': '', 'distance_from_origin': 5137, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '4dac1d5ccda1652a2bb051d8', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.68967866789966, 'lng': -103.3015550488559}, 'name': 'Clínica IMSS No. 110', 'photos': ['https://fastly.4sqi.net/img/general/300x300/26533603_LZqR8dXRJUl2GORtdIu0jbyJMLZKG1jmdBFHHlsf97Q.jpg', 'https://fastly.4sqi.net/img/general/300x300/26533603_6ThZodDeA6wUrpzE9e6Kg1v05p_pjXEWBgL7Z39N_o0.jpg', 'https://fastly.4sqi.net/img/general/300x300/59738920_-x7Y_xLqRBx0yvJos2xww8fEo0e1uiVjAVM4MO2ksNg.jpg', 'https://fastly.4sqi.net/img/general/300x300/30994823__H_MlFu0G8v0L3zF5--eZFaZkmD8aKA76VBIt0IhubI.jpg', 'https://fastly.4sqi.net/img/general/300x300/430027955_RvoCtGcZj0e_rMgzIiXaDaBXQEEeH1oQAubFbRZJeuo.jpg'], 'price_level': 2, 'rating': None, 'score': 65}, {'category': {'id': '4bf58dd8d48988d13b941735', 'name': 'Education'}, 'description': '', 'distance_from_origin': 5344, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '4d54116dc8d0f04d9dccbdd4', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.71555372818435, 'lng': -103.32190985487756}, 'name': 'Colegio Febres Cordero', 'photos': ['https://fastly.4sqi.net/img/general/300x300/26790255_ktxB1lXSk9TUWBc53YlFRQYtHTwrzgS7jNZ31drf4H4.jpg', 'https://fastly.4sqi.net/img/general/300x300/26790255_lp6MLeR-jCy4s-AQHM7Rz1Nw8WukUbPRQMRzMfOQi04.jpg', 'https://fastly.4sqi.net/img/general/300x300/26790255_-4YlwBkkcZZIORz_WcIcAO1OXEll5M0y50KjZBJLNGk.jpg', 'https://fastly.4sqi.net/img/general/300x300/7621214_hjG1fb--7aolmf4Fc6YxQkQl4_oydqcDPFw7EAmy75s.jpg', 'https://fastly.4sqi.net/img/general/300x300/26790255_mWB-Jbi65uxcqADdAVHwuvWgAG-53Q3WucZOTurIbFo.jpg'], 'price_level': 2, 'rating': None, 'score': 64}, {'category': {'id': '4bf58dd8d48988d124941735', 'name': 'Office'}, 'description': '', 'distance_from_origin': 4134, 'estimated_cost': 200, 'estimated_duration': 120, 'fsq_place_id': '5cf6f30166f3cd002cc31175', 'hours': {'display': 'Horarios no disponibles', 'is_open': False}, 'location': {'lat': 20.67681, 'lng': -103.387768}, 'name': 'Multi.Aduanas Agentes', 'photos': [], 'price_level': 2, 'rating': None, 'score': 57}], 'itinerary': {'budget': {'avg_per_activity': 2666.67, 'max_per_activity': 6666.66, 'total': 13333.33}, 'constraints': {'activities': {'max': 6, 'min': 3, 'target': 5}, 'travel': {'max_travel_time_between': 30, 'total_travel_time_budget': 210}}, 'date': '2025-11-18T18:00:00.000Z', 'id': 100, 'origin': {'lat': 20.6659114, 'lng': -103.3934159}, 'preferences': {'balance_categories': True, 'experience_type_ids': ['4bf58dd8d48988d164941735', '4bf58dd8d48988d163941735'], 'prioritize_quality': True}, 'time_window': {'end': '22:00:00', 'start': '08:00:00', 'total_minutes': 840}}, 'metadata': {'destination': 'Guadalajara, Jal. - MX', 'request_id': '79927200-3141-4d99-bc7c-2a8a6ef0e829', 'timestamp': '2025-11-19T00:54:34.267Z', 'travelers_count': 2}}

    # Detectar formato de datos (interno o externo)
    is_external_format = 'itinerary' in original_data and 'candidate_places' in original_data

    # Guardar metadata para uso posterior
    request_id = None
    itinerary_id = None

    if is_external_format:
        current_app.logger.info(
            f'External format optimization request received: '
            f'{len(original_data.get("candidate_places", []))} candidates'
        )
        try:
            # Convertir al formato interno si es necesario
            data = _convert_external_to_internal_format(original_data)

            # Guardar IDs importantes
            itinerary_id = original_data.get('itinerary', {}).get('id')
            request_id = original_data.get('metadata', {}).get('request_id')
        except Exception as e:
            current_app.logger.error(f'Error converting external format: {str(e)}', exc_info=True)
            return jsonify({
                'success': False,
                'error': 'Format conversion error',
                'message': f'Error al procesar formato externo: {str(e)}',
                'request_id': original_data.get('metadata', {}).get('request_id', ''),
                'itinerary_id': original_data.get('itinerary', {}).get('id', 0)
            }), 400
    else:
        current_app.logger.info(
            f'Internal format optimization request received: '
            f'{len(original_data.get("candidates", []))} candidates, '
            f'max_places={original_data.get("preferences", {}).get("max_places", "default")}'
        )
        data = original_data

    # 2. Validar request
    validated_data, errors = validate_optimization_request(data)
    if errors:
        current_app.logger.warning(f'Validation errors: {errors}')

        response = {
            'success': False,
            'error': 'Validation error',
            'details': errors
        }

        # Añadir IDs si es formato externo
        if is_external_format:
            if request_id:
                response['request_id'] = request_id
            if itinerary_id:
                response['itinerary_id'] = itinerary_id

        return jsonify(response), 400

    # 3. Verificar rate limit
    client_id = request.headers.get('X-Client-ID', request.remote_addr)
    if is_external_format and request_id:
        client_id = request_id  # Usar request_id como client_id si está disponible

    rate_limit_ok, rate_limit_msg = check_rate_limit(client_id)

    if not rate_limit_ok:
        current_app.logger.warning(f'Rate limit exceeded for client: {client_id}')

        response = {
            'success': False,
            'error': 'Rate limit exceeded',
            'message': rate_limit_msg
        }

        # Añadir IDs si es formato externo
        if is_external_format:
            if request_id:
                response['request_id'] = request_id
            if itinerary_id:
                response['itinerary_id'] = itinerary_id

        return jsonify(response), 429

    # 4. Generar cache key
    cache_prefix = "ext:" if is_external_format else ""
    cache_key = f"{cache_prefix}{_generate_cache_key(validated_data)}"

    # 5. Verificar cache
    cached_solution = get_cached_solution(cache_key)
    if cached_solution:
        current_app.logger.info(f'Cache hit for key: {cache_key[:16]}...')

        # Asegurar que se mantengan IDs originales en respuesta cacheada
        if is_external_format:
            if itinerary_id and 'itinerary_id' in cached_solution:
                cached_solution['itinerary_id'] = itinerary_id
            if request_id and 'request_id' in cached_solution:
                cached_solution['request_id'] = request_id

        # Agregar metadata de cache
        if 'metadata' not in cached_solution:
            cached_solution['metadata'] = {}

        cached_solution['metadata']['from_cache'] = True
        cached_solution['metadata']['computation_time_ms'] = 0

        return jsonify(cached_solution), 200

    # 6. Ejecutar optimización
    current_app.logger.info('No cache found, executing optimization...')

    try:
        optimizer = get_optimizer_service()
        result = optimizer.optimize_itinerary(locations=validated_data['candidates'], preferences=validated_data['preferences'])

        # 7. Formatear respuesta
        response = format_optimization_response(result)

        # 8. Adaptar respuesta según formato y agregar metadata
        if is_external_format:
            # Asegurar que se mantengan ID's originales
            if itinerary_id:
                response['itinerary_id'] = itinerary_id
            if request_id:
                response['request_id'] = request_id

        # Metadata común
        if 'metadata' not in response:
            response['metadata'] = {}

        computation_time = (time.time() - start_time) * 1000
        response['metadata']['computation_time_ms'] = computation_time
        response['metadata']['from_cache'] = False

        # Metadata adicional para formato externo
        if is_external_format:
            response['metadata']['generated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S.%fZ', time.gmtime())
            response['metadata']['processor'] = "flask-optimizer-v1.0"
            response['metadata']['optimization_model'] = "TSP-with-time-windows"

        # 9. Cachear si fue exitoso
        if response['success']:
            cache_solution(cache_key, response)
            current_app.logger.info(f'Solution cached with key: {cache_key[:16]}...')

        # 10. Log resultado
        current_app.logger.info(
            f'Optimization completed: '
            f'success={response["success"]}, '
            f'format={"external" if is_external_format else "internal"}, '
            f'time={computation_time:.2f}ms'
        )

        return jsonify(response), 200

    except TimeoutError:
        current_app.logger.error('Optimization timeout')

        response = {
            'success': False,
            'error': 'Optimization timeout',
            'message': 'La optimización tomó demasiado tiempo. Intenta reducir el número de lugares o ampliar las restricciones.'
        }

        # Añadir IDs si es formato externo
        if is_external_format:
            if request_id:
                response['request_id'] = request_id
            if itinerary_id:
                response['itinerary_id'] = itinerary_id

        return jsonify(response), 408

    except Exception as e:
        current_app.logger.error(f'Optimization error: {str(e)}', exc_info=True)

        error_message = str(e) if current_app.config.get('DEBUG', False) else 'Error al optimizar itinerario'

        response = {
            'success': False,
            'error': 'Internal server error',
            'message': error_message
        }

        # Añadir IDs si es formato externo
        if is_external_format:
            if request_id:
                response['request_id'] = request_id
            if itinerary_id:
                response['itinerary_id'] = itinerary_id

        return jsonify(response), 500


@optimization_bp.route('/optimize', methods=['POST'])
@require_json
@handle_errors
def optimize_external_format():
    """
    Endpoint de compatibilidad para formato externo (TypeScript interface)

    POST /api/v1/optimization/optimize

    Acepta el formato:
    {
      "itinerary": { ... },
      "candidate_places": [ ... ],
      "metadata": { ... }
    }

    Y lo convierte al formato interno antes de procesarlo
    """
    start_time = time.time()

    # 1. Obtener datos en formato externo
    external_data = request.get_json()

    current_app.logger.info(
        f'External format optimization request received: '
        f'{len(external_data.get("candidate_places", []))} candidates'
    )

    try:
        # 2. Convertir al formato interno
        internal_data = _convert_external_to_internal_format(external_data)

        # 3. Validar datos internos
        validated_data, errors = validate_optimization_request(internal_data)
        if errors:
            current_app.logger.warning(f'Validation errors after conversion: {errors}')
            return jsonify({
                'success': False,
                'error': 'Validation error',
                'details': errors
            }), 400

        # 4. Verificar rate limit
        client_id = request.headers.get('X-Client-ID', external_data.get('metadata', {}).get('request_id', request.remote_addr))
        rate_limit_ok, rate_limit_msg = check_rate_limit(client_id)

        if not rate_limit_ok:
            current_app.logger.warning(f'Rate limit exceeded for client: {client_id}')
            return jsonify({
                'success': False,
                'error': 'Rate limit exceeded',
                'message': rate_limit_msg
            }), 429

        # 5. Generar cache key
        cache_key = f"ext:{_generate_cache_key(validated_data)}"

        # 6. Verificar cache
        cached_solution = get_cached_solution(cache_key)
        if cached_solution:
            current_app.logger.info(f'Cache hit for key: {cache_key[:16]}...')

            # Guardar el ID del itinerario y request_id originales
            itinerary_id = external_data.get('itinerary', {}).get('id')
            request_id = external_data.get('metadata', {}).get('request_id')

            # Asegurar que se mantengan en la respuesta cacheada
            if itinerary_id and 'itinerary_id' in cached_solution:
                cached_solution['itinerary_id'] = itinerary_id
            if request_id and 'request_id' in cached_solution:
                cached_solution['request_id'] = request_id

            # Agregar metadata de cache
            if 'metadata' not in cached_solution:
                cached_solution['metadata'] = {}

            cached_solution['metadata']['from_cache'] = True
            cached_solution['metadata']['computation_time_ms'] = 0

            return jsonify(cached_solution), 200

        # 7. Ejecutar optimización
        current_app.logger.info('No cache found, executing optimization...')

        optimizer = get_optimizer_service()
        result = optimizer.optimize_itinerary(locations=validated_data['candidates'], preferences=validated_data['preferences'])

        # 8. Formatear respuesta
        response = format_optimization_response(result)

        # 9. Adaptar respuesta al formato externo esperado
        itinerary_id = external_data.get('itinerary', {}).get('id')
        request_id = external_data.get('metadata', {}).get('request_id')

        # Asegurar que se mantengan ID's originales
        if itinerary_id:
            response['itinerary_id'] = itinerary_id
        if request_id:
            response['request_id'] = request_id

        # 10. Agregar metadata
        if 'metadata' not in response:
            response['metadata'] = {}

        computation_time = (time.time() - start_time) * 1000
        response['metadata']['computation_time_ms'] = computation_time
        response['metadata']['from_cache'] = False
        response['metadata']['generated_at'] = time.strftime('%Y-%m-%dT%H:%M:%S.%fZ', time.gmtime())
        response['metadata']['processor'] = "flask-optimizer-v1.0"
        response['metadata']['optimization_model'] = "TSP-with-time-windows"

        # 11. Cachear si fue exitoso
        if response['success']:
            cache_solution(cache_key, response)
            current_app.logger.info(f'Solution cached with key: {cache_key[:16]}...')

        # 12. Log resultado
        current_app.logger.info(
            f'External format optimization completed: '
            f'success={response["success"]}, '
            f'time={computation_time:.2f}ms'
        )

        return jsonify(response), 200

    except Exception as e:
        current_app.logger.error(f'External format optimization error: {str(e)}', exc_info=True)

        error_message = str(e) if current_app.config.get('DEBUG', False) else 'Error al optimizar itinerario'

        return jsonify({
            'success': False,
            'error': 'Internal server error',
            'message': error_message,
            'request_id': external_data.get('metadata', {}).get('request_id', ''),
            'itinerary_id': external_data.get('itinerary', {}).get('id', 0)
        }), 500


@optimization_bp.route('/validate', methods=['POST'])
@require_json
@handle_errors
def validate_request():
    """
    Valida parámetros de optimización sin ejecutar

    POST /api/v1/optimization/validate

    Útil para validar datos antes de enviar la request completa
    """

    data = request.get_json()

    validated_data, errors = validate_optimization_request(data)

    if errors:
        return jsonify({
            'valid': False,
            'errors': errors
        }), 200

    return jsonify({
        'valid': True,
        'message': 'Request is valid',
        'summary': {
            'num_candidates': len(validated_data['candidates']),
            'max_places': validated_data['preferences']['max_places'],
            'budget': validated_data['preferences'].get('budget_total', 'unlimited')
        }
    }), 200


# ===== Helper Functions =====

def _normalize_time_format(time_str):
    """
    Normaliza diferentes formatos de hora a HH:MM

    Args:
        time_str: String con hora en formato variable

    Returns:
        str: Hora en formato HH:MM o None si no se puede parsear
    """
    import re

    if not time_str or not isinstance(time_str, str):
        return None

    time_str = time_str.strip()

    # Caso 1: Formato HHMM (ej: "0100", "1430")
    if re.match(r'^\d{4}$', time_str):
        hours = time_str[:2]
        minutes = time_str[2:]
        return f"{hours}:{minutes}"

    # Caso 2: Formato +HHMM (siguiente día, ej: "+0100")
    if re.match(r'^\+\d{4}$', time_str):
        hours = time_str[1:3]
        minutes = time_str[3:]
        return f"{hours}:{minutes}"

    # Caso 3: Ya está en formato HH:MM
    if re.match(r'^([01]?\d|2[0-3]):([0-5]\d)$', time_str):
        # Asegurar formato de 2 dígitos
        parts = time_str.split(':')
        return f"{parts[0].zfill(2)}:{parts[1]}"

    # Caso 4: Formato con AM/PM (ej: "11:00 AM", "8:00 PM")
    am_pm_match = re.match(r'^(\d{1,2}):(\d{2})\s*(AM|PM)$', time_str, re.IGNORECASE)
    if am_pm_match:
        hours = int(am_pm_match.group(1))
        minutes = am_pm_match.group(2)
        period = am_pm_match.group(3).upper()

        # Convertir a formato 24 horas
        if period == 'PM' and hours != 12:
            hours += 12
        elif period == 'AM' and hours == 12:
            hours = 0

        return f"{hours:02d}:{minutes}"

    # Caso 5: Palabras especiales
    time_lower = time_str.lower()
    if 'midnight' in time_lower:
        return "00:00"
    if 'noon' in time_lower:
        return "12:00"

    return None


def _parse_hours_from_display(display_str):
    """
    Parsea el campo 'display' de Foursquare para extraer horas de apertura/cierre

    Args:
        display_str: String con formato de display de Foursquare

    Returns:
        tuple: (opening_time, closing_time, is_24h) en formato HH:MM + flag 24h
    """
    import re

    if not display_str or not isinstance(display_str, str):
        return None, None, False

    display_lower = display_str.lower()

    # Caso 1: "24 Hours" o "24 hrs"
    if '24 hour' in display_lower or '24 hr' in display_lower:
        return "00:00", "23:59", True

    # Caso 2: Buscar rangos de hora (ej: "11:00 AM–8:00 PM")
    # Pattern para capturar horarios con AM/PM
    pattern = r'(\d{1,2}):(\d{2})\s*(AM|PM)\s*[–-]\s*(\d{1,2}):(\d{2})\s*(AM|PM)'
    match = re.search(pattern, display_str, re.IGNORECASE)

    if match:
        # Hora de apertura
        open_hour = int(match.group(1))
        open_min = match.group(2)
        open_period = match.group(3).upper()

        if open_period == 'PM' and open_hour != 12:
            open_hour += 12
        elif open_period == 'AM' and open_hour == 12:
            open_hour = 0

        opening = f"{open_hour:02d}:{open_min}"

        # Hora de cierre
        close_hour = int(match.group(4))
        close_min = match.group(5)
        close_period = match.group(6).upper()

        if close_period == 'PM' and close_hour != 12:
            close_hour += 12
        elif close_period == 'AM' and close_hour == 12:
            close_hour = 0

        closing = f"{close_hour:02d}:{close_min}"

        return opening, closing, False

    # Caso 3: Pattern con "Midnight" como hora de cierre
    pattern_midnight = r'(\d{1,2}):(\d{2})\s*(AM|PM)\s*[–-]\s*Midnight'
    match_midnight = re.search(pattern_midnight, display_str, re.IGNORECASE)

    if match_midnight:
        open_hour = int(match_midnight.group(1))
        open_min = match_midnight.group(2)
        open_period = match_midnight.group(3).upper()

        if open_period == 'PM' and open_hour != 12:
            open_hour += 12
        elif open_period == 'AM' and open_hour == 12:
            open_hour = 0

        opening = f"{open_hour:02d}:{open_min}"
        closing = "23:59"  # Usar 23:59 en lugar de 00:00 para evitar validación de closing<=opening

        return opening, closing, False

    return None, None, False


def _generate_cache_key(data):
    """
    Genera una cache key única basada en los parámetros

    Args:
        data: Dict con datos de la request

    Returns:
        str: Cache key (hash MD5)
    """

    # Crear dict con datos relevantes para cache
    cache_data = {
        'origin': data['origin'],
        'candidate_ids': sorted([c['id'] for c in data['candidates']]),
        'preferences': data['preferences']
    }

    # Serializar y hashear
    cache_str = json.dumps(cache_data, sort_keys=True)
    cache_hash = hashlib.md5(cache_str.encode()).hexdigest()

    return f'optimization:{cache_hash}'


def _convert_external_to_internal_format(external_data):
    """
    Convierte el formato externo (TypeScript interface) al formato interno esperado por el optimizador

    Args:
        external_data: Dict con datos en formato externo

    Returns:
        Dict: Datos en formato interno
    """
    itinerary = external_data.get('itinerary', {})
    candidates = external_data.get('candidate_places', [])

    # Construir origen
    origin = {
        'latitude': itinerary.get('origin', {}).get('lat'),
        'longitude': itinerary.get('origin', {}).get('lng'),
        'name': 'Origin'
    }

    # Construir preferencias
    preferences = {
        'start_time': itinerary.get('time_window', {}).get('start', '').split(':')[0:2] and ':'.join(itinerary.get('time_window', {}).get('start', '').split(':')[0:2]),
        'end_time': itinerary.get('time_window', {}).get('end', '').split(':')[0:2] and ':'.join(itinerary.get('time_window', {}).get('end', '').split(':')[0:2]),
        'max_visits': itinerary.get('constraints', {}).get('activities', {}).get('max', 5),
        'min_visits': itinerary.get('constraints', {}).get('activities', {}).get('min', 3),
        'max_travel_time': itinerary.get('constraints', {}).get('travel', {}).get('max_travel_time_between', 30),
        'budget_total': itinerary.get('budget', {}).get('total', 0),
        'budget_per_place': itinerary.get('budget', {}).get('max_per_activity', 0),
        'experience_types': itinerary.get('preferences', {}).get('experience_type_ids', [])
    }

    # Construir lugares candidatos
    transformed_candidates = []
    for place in candidates:
        candidate = {
            'id': place.get('fsq_place_id') or place.get('fsq_id'),
            'name': place.get('name', ''),
            'latitude': place.get('location', {}).get('lat'),
            'longitude': place.get('location', {}).get('lng'),
            'score': place.get('score', 0),
            'cost': place.get('estimated_cost', 0),
            'duration_minutes': place.get('estimated_duration', 60),
            'distance': place.get('distance_from_origin', 0),
            'experience_type': place.get('category', {}).get('id', ''),
            'category': place.get('category', {}).get('name', ''),
            'rating': place.get('rating', 0)
        }

        # Añadir horarios con normalización robusta
        hours = place.get('hours', {})
        opening_time = None
        closing_time = None
        is_24h = False

        # Estrategia 1: Intentar normalizar opening_time/closing_time si existen
        if hours.get('opening_time'):
            opening_time = _normalize_time_format(hours.get('opening_time'))

        if hours.get('closing_time'):
            closing_raw = hours.get('closing_time')
            # Detectar si es formato +HHMM (siguiente día)
            if isinstance(closing_raw, str) and closing_raw.startswith('+'):
                closing_time = _normalize_time_format(closing_raw)
                # Si opening y closing son iguales después de normalizar, es 24h
                if opening_time and closing_time == opening_time:
                    is_24h = True
            else:
                closing_time = _normalize_time_format(closing_raw)

        # Estrategia 2: Si no funcionó, intentar parsear el campo display
        if not opening_time or not closing_time:
            display_str = hours.get('display', '')
            parsed_opening, parsed_closing, parsed_is_24h = _parse_hours_from_display(display_str)

            if not opening_time and parsed_opening:
                opening_time = parsed_opening
            if not closing_time and parsed_closing:
                closing_time = parsed_closing
            if parsed_is_24h:
                is_24h = True

        # Estrategia 3: Si aún no hay horarios válidos, usar defaults (08:00 - 20:00)
        if not opening_time:
            opening_time = "08:00"
        if not closing_time:
            closing_time = "20:00"

        # Caso especial: Si es 24 horas, ajustar para que sea válido
        if is_24h or (opening_time == closing_time and hours.get('display', '').lower().find('24 hour') != -1):
            opening_time = "00:00"
            closing_time = "23:59"

        # Caso especial: Si closing < opening, es un lugar que cierra después de medianoche
        # Ajustar closing_time para que sea válido (23:59 como máximo del día)
        if closing_time <= opening_time and not is_24h:
            # Esto indica que cruza medianoche, mantener como está pero marcar
            # El solver debería manejar esto correctamente
            pass

        candidate['opening_time'] = opening_time
        candidate['closing_time'] = closing_time

        transformed_candidates.append(candidate)

    formatted = {
        'origin': origin,
        'candidates': transformed_candidates,
        'preferences': preferences,
        '_metadata': external_data.get('metadata', {})  # Guardar metadata original para referencia
    }

    return formatted


def _normalize_payload_time_format(data):
    """
    Normaliza los formatos de tiempo en el payload de HH:MM:SS a HH:MM.

    Args:
        data: Dict con el payload original

    Returns:
        Dict: Payload con tiempos normalizados
    """
    if 'itinerary' in data and 'time_window' in data['itinerary']:
        time_window = data['itinerary']['time_window']

        # Normalizar start
        if 'start' in time_window and isinstance(time_window['start'], str):
            # Convertir HH:MM:SS a HH:MM
            time_window['start'] = time_window['start'][:5] if len(time_window['start']) > 5 else time_window['start']

        # Normalizar end
        if 'end' in time_window and isinstance(time_window['end'], str):
            # Convertir HH:MM:SS a HH:MM
            time_window['end'] = time_window['end'][:5] if len(time_window['end']) > 5 else time_window['end']

    return data


# ============================================================================
# ENDPOINT: OPTIMIZE ACTIVITIES
# ============================================================================

# Servicios para optimización de actividades (lazy initialization)
_activity_optimizer_service = None


def get_activity_optimizer_service():
    """Lazy initialization del activity optimizer service"""
    global _activity_optimizer_service

    if _activity_optimizer_service is None:
        from app.services.activity_optimizer_service import ActivityOptimizerService
        from app.services.mapbox_service import MapboxService

        # Inicializar servicios
        mapbox_api_key = current_app.config.get('MAPBOX_API_KEY') or current_app.config.get('MAPBOX_ACCESS_TOKEN')
        mapbox_service = MapboxService(access_token=mapbox_api_key)
        _activity_optimizer_service = ActivityOptimizerService(mapbox_service)

    return _activity_optimizer_service


@optimization_bp.route('/optimize-activities', methods=['POST'])
@require_json
@handle_errors
def optimize_activities():
    """
    Optimiza el orden y horarios de actividades existentes en un itinerario.

    POST /api/v1/optimization/optimize-activities

    Request body debe cumplir con ActivityOptimizationPayload:
    {
        "itinerary": {
            "id": 123,
            "date": "2025-10-25",
            "origin": {"lat": 20.6597, "lng": -103.3496},
            "time_window": {
                "start": "09:00",
                "end": "18:00",
                "total_minutes": 540
            },
            "budget": {
                "total": 1500.0,
                "avg_per_activity": 300.0
            }
        },
        "activities": [
            {
                "id": 1,
                "name": "Actividad 1",
                "description": "Descripción",
                "location": {"lat": 20.73, "lng": -103.39},
                "category": {"id": "cat1", "name": "Categoría 1"},
                "estimated_duration": 120,
                "estimated_cost": 300.0,
                "rating": 8.8,
                "current_sequence": 1,
                "place_data": {
                    "fsq_id": "...",
                    "hours": {
                        "display": "09:00 - 18:00",
                        "is_open": true,
                        "opening_time": "09:00",
                        "closing_time": "18:00"
                    }
                }
            }
        ],
        "options": {
            "preserve_order": false,
            "minimize_travel_time": true,
            "balance_timing": true
        },
        "metadata": {
            "request_id": "req_123456",
            "timestamp": "2025-10-25T09:00:00Z"
        }
    }

    Returns:
        ActivityOptimizationSuccessResponse o ActivityOptimizationErrorResponse
    """
    start_time = time.time()

    # 1. Obtener datos
    data = request.get_json()
    print(f"Payload: {data.get('itinerary')}")
    print(f"Payload: {data.get('activities')}")

    # 1.1 Normalizar formato de tiempo (HH:MM:SS -> HH:MM)
    data = _normalize_payload_time_format(data)

    # 2. Validar usando Pydantic
    try:
        from app.models.activity_payload import ActivityOptimizationPayload

        payload = ActivityOptimizationPayload(**data)

        current_app.logger.info(f"📋 Optimizando actividades para itinerario {payload.itinerary.id}")
        current_app.logger.info(f"   Request ID: {payload.metadata.request_id}")
        current_app.logger.info(f"   Actividades: {len(payload.activities)}")

    except Exception as e:
        current_app.logger.error(f"Error de validación: {e}")
        return jsonify({
            'success': False,
            'request_id': data.get('metadata', {}).get('request_id', 'unknown'),
            'itinerary_id': data.get('itinerary', {}).get('id', 0),
            'error': {
                'code': 'VALIDATION_ERROR',
                'message': 'Error en la validación de datos',
                'details': str(e),
                'suggestions': [
                    'Verificar que todos los campos requeridos estén presentes',
                    'Verificar que los tipos de datos sean correctos',
                    'Consultar la documentación de la API'
                ]
            }
        }), 400

    # 3. Ejecutar optimización
    try:
        service = get_activity_optimizer_service()
        result = service.optimize_activities(payload)

        # Calcular tiempo de procesamiento
        processing_time = time.time() - start_time

        # Agregar tiempo de procesamiento a metadata
        if 'metadata' in result:
            result['metadata']['processing_time_seconds'] = round(processing_time, 3)

        # Determinar status code basado en resultado
        status_code = 200 if result.get('success') else 400

        current_app.logger.info(
            f"✅ Optimización completada en {processing_time:.2f}s - "
            f"Success: {result.get('success')}"
        )

        return jsonify(result), status_code

    except Exception as e:
        current_app.logger.error(f"❌ Error en optimización: {e}", exc_info=True)

        return jsonify({
            'success': False,
            'request_id': payload.metadata.request_id,
            'itinerary_id': payload.itinerary.id,
            'error': {
                'code': 'INTERNAL_ERROR',
                'message': 'Error interno en el procesamiento',
                'details': str(e),
                'suggestions': ['Contactar al soporte técnico']
            }
        }), 500
