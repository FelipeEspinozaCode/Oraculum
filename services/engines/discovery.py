"""
Engine Discovery
================
Se encarga de descubrir y registrar automáticamente:

• Engines core del sistema
• Plugins externos
• Engines remotos configurados

Este módulo se ejecuta UNA SOLA VEZ al iniciar la aplicación.
"""

import logging

from services.config.engine_loader import load_engines as load_core_engines
from services.config.plugin_loader import load_external_plugins as load_plugins
from services.config.remote_engines import load_remote_engines

logger = logging.getLogger(__name__)


def discover_engines() -> None:
    """
    Ejecuta todos los mecanismos de carga de engines.
    Cada mecanismo está aislado: un fallo no detiene a los demás.
    """
    for name, loader in (
        ("core", load_core_engines),
        ("plugins", load_plugins),
        ("remote", load_remote_engines),
    ):
        try:
            loader()
        except Exception:
            logger.exception("Fallo en el cargador de motores '%s'", name)
