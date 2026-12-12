"""Punto de descubrimiento de modelos para Django: solo importa los de infraestructura."""

from .ejecucion.infraestructura.modelos import *  # noqa: F403
from .infraestructura.modelos import *  # noqa: F403
from .proyecto.infraestructura.modelos import *  # noqa: F403
from .sustentacion.infraestructura.modelos import *  # noqa: F403
from .tramite_titulo.infraestructura.modelos import *  # noqa: F403
