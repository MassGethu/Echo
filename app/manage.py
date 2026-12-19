"""Django entry point. Run from the repo root: ``python app/manage.py runserver``."""
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    sys.path.insert(0, str(REPO))  # makes the canopy package importable
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "canopyweb.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)
