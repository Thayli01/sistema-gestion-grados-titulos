#!/usr/bin/env python
"""Utilidad de línea de comandos de Django.

El módulo de configuración se elige con la variable de entorno ENTORNO
(desarrollo, pruebas o produccion); por defecto, desarrollo.
"""

import os
import sys


def main() -> None:
    entorno = os.environ.get("ENTORNO", "desarrollo")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", f"config.settings.{entorno}")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
