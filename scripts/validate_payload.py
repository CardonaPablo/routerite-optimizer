#!/usr/bin/env python3
"""
Script para validar payloads de optimización.

Uso:
    python scripts/validate_payload.py payload.json
    python scripts/validate_payload.py --example
"""

import sys
import pathlib
import json

# Añadir la raíz del proyecto al PYTHONPATH para asegurar que `import app` funcione
project_root = pathlib.Path(__file__).resolve().parents[1]
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from app.models import parse_payload
from pydantic import ValidationError
from tests.fixtures.sample_data import get_sample_payload

def main():
    # Si --example, mostrar payload de ejemplo
    if '--example' in sys.argv:
        payload = get_sample_payload()
        return

    # Leer archivo JSON
    if len(sys.argv) < 2:
        print("Error: Proporciona archivo JSON")
        print("Uso: python validate_payload.py payload.json")
        sys.exit(1)

    filepath = sys.argv[1]

    try:
        with open(filepath, 'r') as f:
            data = json.load(f)

        # Intentar parsear
        payload = parse_payload(data)

        print("✅ Payload válido!")
        print(f"   Request ID: {payload.get_request_id()}")
        print(f"   Itinerary ID: {payload.itinerary.id}")
        print(f"   Candidatos: {len(payload.candidate_places)}")

    except FileNotFoundError:
        print(f"❌ Archivo no encontrado: {filepath}")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"❌ JSON inválido: {e}")
        sys.exit(1)
    except ValidationError as e:
        print("❌ Payload inválido:")
        print(e)
        sys.exit(1)

if __name__ == '__main__':
    main()