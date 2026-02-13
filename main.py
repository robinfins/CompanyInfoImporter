#!/usr/bin/env python3
"""ProsjektRoland - API Oppslag for revisorfirma.

Leser organisasjonsnumre fra Excel og henter data fra:
- Bronnøysundregistrene (reelle rettighetshavere)
- Skatteetaten (krav/betalinger, MVA)

Resultater skrives tilbake i Excel-filen.
"""

import logging
import sys
from pathlib import Path

import yaml

from gui.app import App


def setup_logging():
    """Konfigurerer logging. Sensitiv info logges IKKE til fil."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def load_config() -> dict:
    """Laster konfigurasjon fra config.yaml."""
    config_path = Path(__file__).parent / "config.yaml"
    if not config_path.exists():
        print("FEIL: config.yaml ikke funnet!")
        print("Kopier config_example.yaml til config.yaml og fyll inn dine verdier.")
        sys.exit(1)

    with open(config_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def main():
    setup_logging()
    config = load_config()
    app = App(config)
    app.mainloop()


if __name__ == "__main__":
    main()
