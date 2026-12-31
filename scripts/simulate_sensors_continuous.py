"""
Simulateur de capteurs lancé depuis un terminal (l'application doit tourner).

    python scripts/simulate_sensors_continuous.py --interval 30
    python scripts/simulate_sensors_continuous.py --cycles 5      s'arrête après 5 tours

Le bouton « Démarrer » de la page Surveillance fait la même chose sans terminal.
Toutes les valeurs sont tirées au hasard : aucun vrai capteur n'est branché.
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.seed_operators_with_passwords import DEMO_OPERATORS

ZONES = ["Z01", "Z02", "Z03", "Z04", "Z05", "Z06"]


class Client:
    """Small API client, connected with the demo warehouse account"""
    
    def __init__(self, url: str):
        self.url = url.rstrip("/") + "/api/v1"
        self.token = None
        account = next(o for o in DEMO_OPERATORS if o["role"] == "warehouse")
        self.token = self.post("/auth/login", {
            "username": account["username"], "password": account["password"]
        })["access_token"]
    
    def post(self, path: str, body: dict) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        request = urllib.request.Request(self.url + path, json.dumps(body).encode(), headers)
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.load(response)


def measure(client: Client) -> None:
    """One reading per zone, then the comparison with the limits"""
    for zone_id in ZONES:
        reading = client.post("/monitoring/simulate-sensor", {"zone_id": zone_id})
        result = client.post("/monitoring/detect-anomalies", {
            key: reading[key]
            for key in ("zone_id", "temperature_c", "humidity_percent", "luminosity_lux", "reading_id")
        })
        state = " ; ".join(a["message"] for a in result["anomalies"]) or "normal"
        print(f"  {zone_id}  {reading['temperature_c']:>5} °C  {reading['humidity_percent']:>5} %  "
              f"{reading['luminosity_lux']:>5} lux  {state}")


def main():
    parser = argparse.ArgumentParser(description="Simulateur de capteurs")
    parser.add_argument("--interval", type=int, default=30, help="secondes entre deux tours")
    parser.add_argument("--cycles", type=int, default=0, help="nombre de tours (0 = sans fin)")
    parser.add_argument("--url", default="http://127.0.0.1:8000", help="adresse de l'application")
    args = parser.parse_args()
    
    try:
        client = Client(args.url)
        done = 0
        while True:
            done += 1
            print(f"Tour {done} ({time.strftime('%H:%M:%S')})")
            measure(client)
            if args.cycles and done >= args.cycles:
                return
            time.sleep(args.interval)
    except urllib.error.HTTPError as error:
        print(f"L'application a répondu {error.code} : {error.read().decode('utf-8', 'replace')}")
        sys.exit(1)
    except urllib.error.URLError as error:
        print(f"Application injoignable sur {args.url} : {error.reason}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nSimulateur arrêté")


if __name__ == "__main__":
    main()