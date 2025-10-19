# RouteRite Optimization API - OpenAPI Documentation

**Version:** 1.0.0  
**Base URL:** `http://localhost:8000`  
**Protocol:** HTTP/HTTPS

## 📋 Table of Contents

- [Authentication](#authentication)
- [Endpoints](#endpoints)
  - [Root](#root)
  - [Health Check](#health-check)
  - [Optimization](#optimization)
  - [Compatibility (Legacy)](#compatibility-legacy)
  - [Status & Metrics](#status--metrics)
- [Models](#models)
- [Error Responses](#error-responses)

---

## 🔐 Authentication

The API uses API Key authentication via header.

**Header:** `X-API-Key`  
**Type:** string  
**Required:** Yes (except for health endpoints)

---

## 🔗 Endpoints

### Root

#### `GET /`

**Description:** Service information and available endpoints

**Authentication:** Not required

**Response:**
```json
{
  "service": "RouteRite Optimization Service",
  "version": "1.0.0",
  "status": "running",
  "endpoints": {
    "health": "/api/v1/health",
    "optimization": "/api/v1/optimization",
    "status": "/api/v1/status"
  }
}
```

---

### Health Check

#### `GET /api/v1/health`

**Description:** Comprehensive health check of the service and its dependencies

**Authentication:** Not required

**Response:**
```json
{
  "status": "healthy",
  "timestamp": 1697472000.123,
  "response_time_ms": 15.234,
  "checks": {
    "service": {
      "status": "healthy",
      "message": "Service is running",
      "python_version": "3.10.12"
    },
    "ortools": {
      "status": "healthy",
      "message": "OR-Tools available",
      "version": "9.11"
    },
    "mapbox": {
      "status": "healthy",
      "message": "Mapbox API key configured"
    }
  },
  "version": "1.0.0",
  "environment": "development"
}
```

**Status Codes:**
- `200`: All systems healthy
- `503`: One or more systems degraded

---

#### `GET /api/v1/health/liveness`

**Description:** Kubernetes liveness probe - verifies the service is running

**Authentication:** Not required

**Response:**
```json
{
  "status": "alive",
  "timestamp": 1697472000.123
}
```

**Status Codes:**
- `200`: Service is alive

---

#### `GET /api/v1/health/readiness`

**Description:** Kubernetes readiness probe - verifies service is ready to accept traffic

**Authentication:** Not required

**Response:**
```json
{
  "status": "ready",
  "timestamp": 1697472000.123,
  "checks": {
    "ortools": {
      "status": "healthy",
      "message": "OR-Tools available"
    }
  }
}
```

**Status Codes:**
- `200`: Service is ready
- `503`: Service is not ready

---

#### `GET /health` (Legacy)

**Description:** Legacy health endpoint for backward compatibility

**Authentication:** Not required

**Response:**
```json
{
  "status": "healthy",
  "message": "Use /api/v1/health for detailed health check"
}
```

---

### Optimization

#### `POST /api/v1/optimization/optimize-itinerary`

**Description:** Optimize a tourist itinerary based on origin, candidate places, and preferences

**Authentication:** Required (X-API-Key header)

**Request Headers:**
- `Content-Type: application/json`
- `X-API-Key: {your-api-key}`
- `X-Client-ID: {optional-client-id}` (for rate limiting)

**Request Body:**
```json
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
    "budget_total": 500,
    "experience_weights": {
      "cultura": 0.6,
      "gastronomia": 0.4
    }
  }
}
```

**Response (Success):**
```json
{
  "success": true,
  "itinerary": [
    {
      "sequence": 1,
      "place_id": "place_1",
      "name": "Museo Cabañas",
      "location": {
        "latitude": 20.6756,
        "longitude": -103.3419
      },
      "arrival_time": "09:00",
      "departure_time": "11:00",
      "duration_minutes": 120,
      "cost": 70,
      "score": 95,
      "experience_type": "cultura",
      "travel_from_previous": {
        "duration_minutes": 15,
        "distance_km": 2.5
      }
    }
  ],
  "metrics": {
    "places_visited": 3,
    "total_duration_minutes": 480,
    "total_travel_time_minutes": 45,
    "total_visit_time_minutes": 360,
    "total_cost": 250,
    "total_score": 275,
    "average_score": 91.67,
    "total_distance_km": 8.5,
    "experience_diversity": {
      "cultura": 2,
      "gastronomia": 1
    }
  },
  "metadata": {
    "computation_time_ms": 1234.56,
    "from_cache": false,
    "solver_status": "OPTIMAL",
    "version": "1.0.0"
  }
}
```

**Response (Error):**
```json
{
  "success": false,
  "error": "No feasible solution",
  "metadata": {
    "computation_time_ms": 567.89,
    "from_cache": false,
    "solver_status": "INFEASIBLE"
  },
  "diagnosis": {
    "issues": ["Budget too low", "Time window too restrictive"],
    "suggestions": ["Increase budget to at least $500", "Extend time window by 2 hours"],
    "relaxation_options": ["increase_budget", "extend_time_window"]
  }
}
```

**Status Codes:**
- `200`: Optimization completed (check `success` field)
- `400`: Validation error
- `401`: Missing API key
- `403`: Invalid API key
- `408`: Timeout
- `429`: Rate limit exceeded
- `500`: Internal server error

---

#### `POST /api/v1/optimization/validate`

**Description:** Validate optimization request parameters without executing optimization

**Authentication:** Required (X-API-Key header)

**Request Body:** Same as `/optimize-itinerary`

**Response (Valid):**
```json
{
  "valid": true,
  "message": "Request is valid",
  "summary": {
    "num_candidates": 10,
    "max_places": 5,
    "budget": 500
  }
}
```

**Response (Invalid):**
```json
{
  "valid": false,
  "errors": [
    "candidates.0.latitude: must be between -90 and 90",
    "preferences.end_time: must be after start_time"
  ]
}
```

**Status Codes:**
- `200`: Validation completed (check `valid` field)
- `400`: Invalid JSON
- `401`: Missing API key
- `403`: Invalid API key

---

### Compatibility (Legacy)

#### `POST /api/v1/compat/optimize`

**Description:** Compatibility endpoint for external/legacy services with different payload format

**Authentication:** Required (X-API-Key header)

**Request Headers:**
- `Content-Type: application/json`
- `X-API-Key: {your-api-key}`
- `X-Client-ID: {optional-client-id}` (for rate limiting)

**Request Body (External Format):**
```json
{
  "itinerary": {
    "id": 123,
    "date": "2025-10-16",
    "origin": {
      "lat": 20.6737,
      "lng": -103.3444
    },
    "time_window": {
      "start": "08:00",
      "end": "20:00",
      "total_minutes": 720
    },
    "budget": {
      "total": 500,
      "avg_per_activity": 100,
      "max_per_activity": 200
    },
    "constraints": {
      "activities": {
        "min": 3,
        "max": 5,
        "target": 5
      },
      "travel": {
        "max_travel_time_between": 30,
        "total_travel_time_budget": 120
      }
    },
    "preferences": {
      "experience_type_ids": ["cultura", "gastronomia"],
      "prioritize_quality": true,
      "balance_categories": true
    }
  },
  "candidate_places": [
    {
      "id": 1,
      "fsq_id": "place_1",
      "name": "Museo Cabañas",
      "location": {
        "lat": 20.6756,
        "lng": -103.3419
      },
      "score": 95,
      "estimated_cost": 70,
      "visit_duration_minutes": 120,
      "opening_time": "09:00",
      "closing_time": "18:00",
      "experience_type": "cultura"
    }
  ],
  "metadata": {
    "request_id": "req_abc123",
    "destination": "Guadalajara",
    "travelers_count": 2,
    "timestamp": "2025-10-16T10:00:00Z"
  }
}
```

**Response (Success - External Format):**
```json
{
  "success": true,
  "request_id": "req_abc123",
  "itinerary_id": 123,
  "optimized_activities": [
    {
      "position": 1,
      "fsq_id": "place_1",
      "name": "Museo Cabañas",
      "location": {
        "lat": 20.6756,
        "lng": -103.3419
      },
      "timing": {
        "arrival_time": "09:00",
        "departure_time": "11:00",
        "visit_duration_minutes": 120
      },
      "cost": {
        "estimated_cost": 70,
        "currency": "MXN"
      },
      "quality": {
        "score": 95,
        "rating": 4.75,
        "experience_type": "cultura"
      },
      "travel_from_previous": {
        "duration_minutes": 15,
        "distance_km": 2.5
      }
    }
  ],
  "summary": {
    "activities_count": 3,
    "time_stats": {
      "first_arrival": "09:00",
      "last_departure": "17:30",
      "total_duration_minutes": 510,
      "total_visit_time_minutes": 360,
      "total_travel_time_minutes": 45,
      "time_utilization": 70.59
    },
    "budget_stats": {
      "total_estimated_cost": 250,
      "budget_available": 500,
      "budget_remaining": 250,
      "budget_utilization": 50.0,
      "currency": "MXN"
    },
    "quality_stats": {
      "average_score": 91.67,
      "average_rating": 4.58,
      "categories_distribution": {
        "cultura": 2,
        "gastronomia": 1
      }
    }
  },
  "optimization_info": {
    "solution_status": "OPTIMAL",
    "objective_value": 275,
    "solve_time_seconds": 1.234,
    "candidates_provided": 50,
    "candidates_selected": 3,
    "selection_ratio": 6.0,
    "algorithm": "OR-Tools VRP with Time Windows"
  },
  "metadata": {
    "generated_at": "2025-10-16T10:00:05Z",
    "processor": "RouteRite Optimizer",
    "optimization_model": "OR-Tools VRP"
  }
}
```

**Response (Error - External Format):**
```json
{
  "success": false,
  "request_id": "req_abc123",
  "itinerary_id": 123,
  "error": "No feasible solution",
  "message": "Could not find a valid itinerary with given constraints",
  "metadata": {
    "generated_at": "2025-10-16T10:00:05Z",
    "processor": "RouteRite Optimizer",
    "optimization_model": "OR-Tools VRP"
  }
}
```

**Status Codes:**
- `200`: Optimization completed (check `success` field)
- `400`: Validation or transformation error
- `401`: Missing API key
- `403`: Invalid API key
- `408`: Timeout
- `429`: Rate limit exceeded
- `500`: Internal server error

**Notes:**
- This endpoint automatically transforms between external and internal formats
- Coordinates are converted: `lat/lng` ↔ `latitude/longitude`
- Activities are converted: `candidate_places` ↔ `candidates`
- Response includes additional fields expected by external services
- Time utilization and budget utilization are calculated automatically

---

### Status & Metrics

#### `GET /api/v1/status/cache-stats`

**Description:** Get cache statistics

**Authentication:** Not required

**Response:**
```json
{
  "success": true,
  "cache": {
    "total_entries": 42,
    "active_entries": 38,
    "expired_entries": 4,
    "implementation": "in-memory"
  },
  "timestamp": 1697472000.123
}
```

---

#### `GET /api/v1/status/rate-limit-stats`

**Description:** Get rate limiter statistics

**Authentication:** Not required

**Response:**
```json
{
  "success": true,
  "rate_limiter": {
    "active_clients": 15,
    "total_requests_in_window": 234,
    "window_size_seconds": 60,
    "implementation": "in-memory"
  },
  "timestamp": 1697472000.123
}
```

---

#### `GET /api/v1/status/metrics`

**Description:** Get comprehensive service metrics

**Authentication:** Not required

**Response:**
```json
{
  "success": true,
  "metrics": {
    "service": {
      "name": "RouteRite Optimization Service",
      "version": "1.0.0",
      "environment": "development"
    },
    "cache": {
      "total_entries": 42,
      "active_entries": 38,
      "implementation": "in-memory"
    },
    "rate_limiter": {
      "active_clients": 15,
      "total_requests_in_window": 234,
      "window_size_seconds": 60,
      "implementation": "in-memory"
    },
    "performance": {
      "avg_computation_time_ms": 0,
      "cache_hit_rate": 0,
      "note": "Performance metrics tracking not yet implemented"
    }
  },
  "timestamp": 1697472000.123
}
```

---

#### `GET /api/v1/status/config`

**Description:** Get service configuration (without sensitive data)

**Authentication:** Not required

**Response:**
```json
{
  "success": true,
  "config": {
    "version": "1.0.0",
    "environment": "development",
    "debug": true,
    "optimization": {
      "solver_timeout_seconds": 30,
      "max_candidates": 50,
      "default_activities": 5,
      "min_activities": 3,
      "max_activities": 7
    },
    "rate_limiting": {
      "enabled": true,
      "requests_per_minute": 60
    },
    "cache": {
      "ttl_seconds": 3600,
      "implementation": "in-memory"
    }
  },
  "timestamp": 1697472000.123
}
```

---

#### `GET /api/v1/status/{job_id}` (Not Implemented)

**Description:** Get status of an async optimization job

**Authentication:** Not required

**Response:**
```json
{
  "success": false,
  "job_id": "abc123",
  "status": "not_implemented",
  "message": "Async job tracking not yet implemented. Use synchronous optimization endpoint."
}
```

**Status Codes:**
- `501`: Not implemented

---

#### `GET /api/v1/status/jobs` (Not Implemented)

**Description:** List all recent optimization jobs

**Authentication:** Not required

**Response:**
```json
{
  "success": false,
  "jobs": [],
  "message": "Async job tracking not yet implemented. All optimizations are synchronous."
}
```

**Status Codes:**
- `501`: Not implemented

---

## 📦 Models

### LocationModel

```json
{
  "latitude": "float [-90, 90]",
  "longitude": "float [-180, 180]",
  "name": "string [1-200 chars]"
}
```

### CandidateModel

```json
{
  "id": "string (required)",
  "name": "string [1-200 chars]",
  "latitude": "float [-90, 90]",
  "longitude": "float [-180, 180]",
  "score": "integer [0-100] (default: 50)",
  "cost": "float >= 0 (default: 0)",
  "duration_minutes": "integer [15-480] (default: 60)",
  "opening_time": "string HH:MM (default: '00:00')",
  "closing_time": "string HH:MM (default: '23:59')",
  "experience_type": "string (default: 'general')"
}
```

### PreferencesModel

```json
{
  "start_time": "string HH:MM (default: '08:00')",
  "end_time": "string HH:MM (default: '20:00')",
  "max_places": "integer [1-20] (default: 5)",
  "budget_total": "float >= 0 (default: infinity)",
  "experience_weights": "object {string: float} (optional)"
}
```

---

## ❌ Error Responses

All error responses follow this format:

```json
{
  "success": false,
  "error": "Error Type",
  "message": "Human-readable error message",
  "status_code": 400
}
```

### Common Error Codes

| Status Code | Error Type | Description |
|------------|------------|-------------|
| 400 | Bad Request | Invalid request format or validation failed |
| 401 | Unauthorized | Missing API key |
| 403 | Forbidden | Invalid API key |
| 404 | Not Found | Endpoint not found |
| 405 | Method Not Allowed | HTTP method not supported |
| 408 | Request Timeout | Request processing timeout |
| 415 | Unsupported Media Type | Content-Type must be application/json |
| 422 | Unprocessable Entity | Request valid but cannot be processed |
| 429 | Rate Limit Exceeded | Too many requests |
| 500 | Internal Server Error | Unexpected server error |
| 501 | Not Implemented | Feature not yet implemented |
| 503 | Service Unavailable | Service temporarily unavailable |

---

## 🔄 Rate Limiting

**Default Limits:**
- Development: 60 requests per minute per client
- Production: 30 requests per minute per client

**Rate Limit Headers:**
- `X-Process-Time`: Request processing time in seconds

**Rate Limit Response:**
```json
{
  "success": false,
  "error": "Rate Limit Exceeded",
  "message": "Too many requests. Please try again later.",
  "status_code": 429
}
```

---

## 📝 Notes

- All timestamps are Unix timestamps (seconds since epoch)
- All durations are in minutes unless specified otherwise
- All distances are in kilometers
- Time formats use 24-hour notation (HH:MM)
- Coordinates use WGS84 decimal degrees
- Cache is in-memory (ephemeral, resets on restart)
- Rate limiting is in-memory (not shared across instances)

---

## 🚀 Example Usage

### cURL Example

```bash
# Health check
curl http://localhost:8000/api/v1/health

# Optimize itinerary
curl -X POST http://localhost:8000/api/v1/optimization/optimize-itinerary \
  -H "Content-Type: application/json" \
  -H "X-API-Key: your-api-key-here" \
  -d '{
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
  }'
```

### Python Example

```python
import requests

# Configuration
API_URL = "http://localhost:8000"
API_KEY = "your-api-key-here"

headers = {
    "Content-Type": "application/json",
    "X-API-Key": API_KEY
}

# Request payload
payload = {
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

# Make request
response = requests.post(
    f"{API_URL}/api/v1/optimization/optimize-itinerary",
    json=payload,
    headers=headers
)

# Handle response
if response.status_code == 200:
    result = response.json()
    if result["success"]:
        print(f"✅ Optimization successful!")
        print(f"Places visited: {result['metrics']['places_visited']}")
        print(f"Total cost: ${result['metrics']['total_cost']}")
    else:
        print(f"❌ Optimization failed: {result['error']}")
else:
    print(f"❌ HTTP Error {response.status_code}")
```

---

**Generated:** 2025-10-16  
**API Version:** 1.0.0  
**Documentation Version:** 1.0.0
