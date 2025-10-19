import os
import sys
print(f"\n{'='*60}")
print(f"PROCESO ID: {os.getpid()}")
print(f"WERKZEUG_RUN_MAIN: {os.environ.get('WERKZEUG_RUN_MAIN', 'Not set')}")
print(f"Python executable: {sys.executable}")
print(f"{'='*60}\n")
from app import create_app
app = create_app('development')
if __name__ == '__main__':
    print(f"\n>>> EJECUTANDO SERVIDOR (PID: {os.getpid()}) <<<\n")
    app.run(host='0.0.0.0', port=8000, debug=True, use_reloader=True)
