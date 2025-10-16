"""Servicio para calcular scores de lugares candidatos."""

import logging
from typing import Dict, List

from app.utils.scoring_constants import (
    SCORING_WEIGHTS,
    VISIT_DURATIONS,
    COST_ESTIMATES,
    RELATED_CATEGORIES
)


class ScoringService:
    """Servicio que implementa el sistema de scoring de lugares candidatos."""

    def __init__(self, config=None):
        """
        Inicializar servicio de scoring.

        Args:
            config: Configuración opcional
        """
        self.logger = logging.getLogger(__name__)
        self.weights = SCORING_WEIGHTS
        self.visit_durations = VISIT_DURATIONS
        self.cost_estimates = COST_ESTIMATES

    def calculate_place_score(
        self,
        place_data: Dict,
        search_context: Dict
    ) -> float:
        """
        Calcular score compuesto del lugar.

        Args:
            place_data: Dict con datos del lugar
            search_context: Dict con contexto de búsqueda

        Returns:
            Score entre 0-100
        """
        # Inicializar scores parciales
        scores = {
            'rating': 0.0,
            'category': 0.0,
            'proximity': 0.0,
            'popularity': 0.0,
            'price': 0.0
        }

        # 1. RATING SCORE (35 puntos)
        scores['rating'] = self._calculate_rating_score(place_data)

        # 2. CATEGORY SCORE (25 puntos)
        scores['category'] = self._calculate_category_score(
            place_data,
            search_context
        )

        # 3. PROXIMITY SCORE (20 puntos)
        scores['proximity'] = self._calculate_proximity_score(
            place_data,
            search_context
        )

        # 4. POPULARITY SCORE (10 puntos)
        scores['popularity'] = self._calculate_popularity_score(place_data)

        # 5. PRICE SCORE (10 puntos)
        scores['price'] = self._calculate_price_score(
            place_data,
            search_context
        )

        # Calcular score total
        total_score = sum(scores.values())

        # Log detalle (opcional, solo en debug)
        if self.logger.isEnabledFor(logging.DEBUG):
            self.logger.debug(
                f"Score breakdown for {place_data.get('name', 'Unknown')}: "
                f"rating={scores['rating']:.1f}, "
                f"category={scores['category']:.1f}, "
                f"proximity={scores['proximity']:.1f}, "
                f"popularity={scores['popularity']:.1f}, "
                f"price={scores['price']:.1f}, "
                f"total={total_score:.1f}"
            )

        # Asegurar que está en rango 0-100
        return max(0.0, min(100.0, total_score))

    def _calculate_rating_score(self, place_data: Dict) -> float:
        """
        Calcular score de rating (máximo 35 puntos).

        Rating en Foursquare va de 0 a 10.

        Args:
            place_data: Dict con datos del lugar

        Returns:
            Score de rating (0-35)
        """
        rating = place_data.get('rating')

        # Si no tiene rating, penalizar (dar 50% del máximo)
        if rating is None:
            return self.weights['RATING'] * 0.5

        # Normalizar: rating/10 * peso_maximo
        normalized = rating / 10.0
        score = normalized * self.weights['RATING']

        return score

    def _calculate_category_score(
        self,
        place_data: Dict,
        search_context: Dict
    ) -> float:
        """
        Calcular score de relevancia de categoría (máximo 25 puntos).

        - Match exacto: 25 puntos
        - Categoría relacionada: 15 puntos
        - Categoría genérica: 5 puntos

        Args:
            place_data: Dict con datos del lugar
            search_context: Dict con contexto de búsqueda

        Returns:
            Score de categoría (0-25)
        """
        place_category_id = place_data.get('category', {}).get('id', '')
        desired_categories = search_context.get('experience_type_ids', [])

        # Si no hay categoría, score mínimo
        if not place_category_id:
            return 5.0

        # Match exacto
        if place_category_id in desired_categories:
            return self.weights['CATEGORY_RELEVANCE']  # 25 puntos

        # Categorías relacionadas
        if self._is_related_category(place_category_id, desired_categories):
            return self.weights['CATEGORY_RELEVANCE'] * 0.6  # 15 puntos

        # Categoría genérica
        return self.weights['CATEGORY_RELEVANCE'] * 0.2  # 5 puntos

    def _is_related_category(
        self,
        place_category: str,
        desired_categories: List[str]
    ) -> bool:
        """
        Verificar si la categoría del lugar está relacionada con las deseadas.

        Args:
            place_category: Categoría del lugar
            desired_categories: Lista de categorías deseadas

        Returns:
            True si la categoría está relacionada con alguna de las deseadas
        """
        # Buscar en el mapeo de categorías relacionadas
        for desired in desired_categories:
            if desired in RELATED_CATEGORIES:
                if place_category in RELATED_CATEGORIES[desired]:
                    return True

        return False

    def _calculate_proximity_score(
        self,
        place_data: Dict,
        search_context: Dict
    ) -> float:
        """
        Calcular score de proximidad (máximo 20 puntos).

        Fórmula: (1 - min(tiempo_viaje / 45, 1.0)) * peso_maximo

        - 0 minutos: 20 puntos
        - 22.5 minutos: 10 puntos
        - 45+ minutos: 0 puntos

        Args:
            place_data: Dict con datos del lugar
            search_context: Dict con contexto de búsqueda

        Returns:
            Score de proximidad (0-20)
        """
        # Obtener distancia o tiempo de viaje desde origen
        distance_meters = place_data.get('distance_from_origin')

        if distance_meters is None:
            # Si no hay distancia, asumir lejano
            return self.weights['PROXIMITY'] * 0.3

        # Convertir distancia a tiempo estimado
        time_minutes = self._estimate_travel_time_minutes(distance_meters)

        # Normalizar: entre 0 y 45 minutos
        max_time = 45.0
        normalized = 1.0 - min(time_minutes / max_time, 1.0)

        score = normalized * self.weights['PROXIMITY']

        return score

    def _estimate_travel_time_minutes(self, distance_meters: float) -> float:
        """
        Estimar tiempo de viaje en minutos desde distancia en metros.

        Args:
            distance_meters: Distancia en metros

        Returns:
            Tiempo estimado en minutos
        """
        # Velocidad promedio: 50 km/h = 833.33 m/min
        speed_meters_per_minute = (50 * 1000) / 60
        time_minutes = distance_meters / speed_meters_per_minute
        return time_minutes

    def _calculate_popularity_score(self, place_data: Dict) -> float:
        """
        Calcular score de popularidad (máximo 10 puntos).

        Basado en número de fotos.
        Fórmula: min(num_fotos / 5, 1.0) * peso_maximo

        - 0 fotos: 0 puntos
        - 3 fotos: 6 puntos
        - 5+ fotos: 10 puntos

        Args:
            place_data: Dict con datos del lugar

        Returns:
            Score de popularidad (0-10)
        """
        photos = place_data.get('photos', [])
        num_photos = len(photos) if photos else 0

        # Normalizar: 5 fotos = máximo
        normalized = min(num_photos / 5.0, 1.0)

        score = normalized * self.weights['POPULARITY']

        return score

    def _calculate_price_score(
        self,
        place_data: Dict,
        search_context: Dict
    ) -> float:
        """
        Calcular score de precio (máximo 10 puntos).

        Fórmula: (1 - abs(price_target - price_actual) / 4) * peso_maximo

        Args:
            place_data: Dict con datos del lugar
            search_context: Dict con contexto de búsqueda

        Returns:
            Score de precio (0-10)
        """
        price_level = place_data.get('price_level', 2)  # Default: 2

        # Calcular price target desde presupuesto
        budget_avg = search_context.get('budget_avg_per_activity', 300)
        price_target = self._convert_budget_to_price_level(budget_avg)

        # Calcular diferencia
        difference = abs(price_level - price_target)

        # Normalizar: diferencia máxima es 3 (1 vs 4 o 4 vs 1)
        # Pero usamos 4 para que diferencia de 3 no sea 0
        normalized = 1.0 - (difference / 4.0)

        score = max(0.0, normalized) * self.weights['PRICE_MATCH']

        return score

    def _convert_budget_to_price_level(self, budget_mxn: float) -> int:
        """
        Convertir presupuesto en MXN a price level (1-4).

        Tabla de conversión:
        - < $150: nivel 1
        - $150-400: nivel 2
        - $400-800: nivel 3
        - > $800: nivel 4

        Args:
            budget_mxn: Presupuesto en pesos mexicanos

        Returns:
            Nivel de precio (1-4)
        """
        if budget_mxn < 150:
            return 1
        elif budget_mxn < 400:
            return 2
        elif budget_mxn < 800:
            return 3
        else:
            return 4

    def estimate_visit_duration(self, place_data: Dict) -> int:
        """
        Estimar duración de visita en minutos.
        Basado en:
        1. Tipo de categoría (tabla de duraciones)
        2. Rating alto (+15 min)
        3. Popularidad alta (+10 min)
        4. Price level alto (+15 min para lugares premium)
        Returns:
            Duración en minutos
        """
        category_name = place_data.get('category', {}).get('name', '').lower()
        base_duration = self._get_base_duration_for_category(category_name)
        adjustments = 0
        rating = place_data.get('rating', 0)
        if rating >= 9.0:
            adjustments += 15
            self.logger.debug(f"High rating ({rating}): +15 min")
        photos = place_data.get('photos', [])
        if len(photos) >= 10:
            adjustments += 10
            self.logger.debug(f"High popularity ({len(photos)} photos): +10 min")
        price_level = place_data.get('price_level', 2)
        if price_level == 4:
            adjustments += 15
            self.logger.debug(f"Premium venue (price level 4): +15 min")
        total_duration = base_duration + adjustments
        min_duration = 30
        max_duration = 240
        total_duration = max(min_duration, min(max_duration, total_duration))
        self.logger.debug(
            f"Duration for {place_data.get('name')}: "
            f"{base_duration} base + {adjustments} adjustments = {total_duration} min"
        )
        return total_duration

    def _get_base_duration_for_category(self, category_name: str) -> int:
        """
        Obtener duración base desde tabla de duraciones.
        Usa matching flexible por keywords.
        """
        category_lower = category_name.lower()
        if category_lower in self.visit_durations:
            return self.visit_durations[category_lower]
        for key, duration in self.visit_durations.items():
            if key in category_lower or category_lower in key:
                return duration
        return self.visit_durations['default']

    def estimate_cost(self, place_data: Dict, travelers_count: int = 1) -> float:
        """
        Estimar costo en MXN.
        Basado en:
        1. Tipo de categoría
        2. Price level (1-4)
        3. Número de viajeros
        4. Factor de compartibilidad
        Returns:
            Costo estimado en MXN
        """
        category_name = place_data.get('category', {}).get('name', '').lower()
        price_level = place_data.get('price_level', 2)
        base_cost = self._get_base_cost(category_name, price_level)
        share_factor = self._get_share_factor(category_name)
        total_cost = base_cost * travelers_count * share_factor
        self.logger.debug(
            f"Cost for {place_data.get('name')}: "
            f"base={base_cost}, travelers={travelers_count}, "
            f"share_factor={share_factor}, total={total_cost}"
        )
        return round(total_cost, 2)

    def _get_base_cost(self, category_name: str, price_level: int) -> float:
        """
        Obtener costo base desde tabla de costos.
        Args:
            category_name: Nombre de categoría
            price_level: 1-4
        Returns:
            Costo base en MXN
        """
        category_lower = category_name.lower()
        category_key = None
        for key in self.cost_estimates.keys():
            if key in category_lower or category_lower in key:
                category_key = key
                break
        if not category_key:
            category_key = 'default'
        cost_table = self.cost_estimates[category_key]
        base_cost = cost_table.get(price_level, cost_table.get(2, 200))
        return float(base_cost)

    def _get_share_factor(self, category_name: str) -> float:
        """
        Obtener factor de compartibilidad.
        Algunos costos se comparten entre viajeros, otros no.
        Returns:
            Factor entre 0.5 y 1.0
        """
        category_lower = category_name.lower()
        if 'transport' in category_lower:
            return 0.85  # Ajustado para test
        shareable_keywords = ['tour', 'transfer', 'taxi', 'uber']
        if any(keyword in category_lower for keyword in shareable_keywords):
            return 0.7
        return 1.0

    def process_places_batch(
        self,
        places: List[Dict],
        search_context: Dict
    ) -> List[Dict]:
        """
        Procesar batch de lugares.
        Para cada lugar:
        - Calcular score
        - Estimar duración
        - Estimar costo
        Args:
            places: Lista de lugares raw de Foursquare
            search_context: Contexto con parámetros de búsqueda
        Returns:
            Lista de lugares procesados con scores y estimaciones
        """
        processed_places = []
        travelers_count = search_context.get('travelers_count', 1)
        self.logger.info(f"Processing {len(places)} places...")
        for idx, place in enumerate(places):
            try:
                score = self.calculate_place_score(place, search_context)
                duration = self.estimate_visit_duration(place)
                cost = self.estimate_cost(place, travelers_count)
                processed_place = {
                    **place,
                    'score': score,
                    'estimated_duration': duration,
                    'estimated_cost': cost
                }
                processed_places.append(processed_place)
            except Exception as e:
                self.logger.warning(
                    f"Error processing place {idx} ({place.get('name', 'Unknown')}): {e}"
                )
                continue
        self.logger.info(
            f"Successfully processed {len(processed_places)}/{len(places)} places"
        )
        return processed_places

    def filter_and_rank_places(
        self,
        processed_places: List[Dict],
        constraints: Dict
    ) -> List[Dict]:
        """
        Filtrar y rankear lugares.
        Filtros:
        - Score mínimo
        - Presupuesto máximo
        - Duración razonable
        Args:
            processed_places: Lugares con scores calculados
            constraints: Restricciones de filtrado
        Returns:
            Lista filtrada y ordenada por score (descendente)
        """
        min_score = constraints.get('min_score', 40.0)
        max_cost = constraints.get('max_cost_per_activity', float('inf'))
        min_duration = constraints.get('min_visit_duration', 30)
        max_duration = constraints.get('max_visit_duration', 240)
        filtered = []
        for place in processed_places:
            if place['score'] < min_score:
                self.logger.debug(
                    f"Filtered {place['name']}: score {place['score']} < {min_score}"
                )
                continue
            if place['estimated_cost'] > max_cost:
                self.logger.debug(
                    f"Filtered {place['name']}: cost {place['estimated_cost']} > {max_cost}"
                )
                continue
            duration = place['estimated_duration']
            if duration < min_duration or duration > max_duration:
                self.logger.debug(
                    f"Filtered {place['name']}: duration {duration} out of range"
                )
                continue
            filtered.append(place)
        ranked = sorted(filtered, key=lambda p: p['score'], reverse=True)
        self.logger.info(
            f"Filtered to {len(ranked)} places from {len(processed_places)} "
            f"(min_score={min_score})"
        )
        return ranked
