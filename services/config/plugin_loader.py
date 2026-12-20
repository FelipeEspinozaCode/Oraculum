"""
Plugin Loader
=============

Carga engines externos ubicados en la carpeta /plugins
sin que el core tenga que conocerlos.
"""

import importlib
import logging
import pkgutil
import sys
from pathlib import Path

logger = logging.getLogger(__name__)


def load_external_plugins() -> None:
    """
    Descubre e importa todos los módulos dentro de la carpeta plugins.
    Esto activa los decoradores @register_engine de cada plugin.
    Un plugin corrupto no debe tumbar el resto del sistema.
    """
    plugins_path = Path(__file__).resolve().parents[2] / "plugins"

    if not plugins_path.exists():
        return

    if str(plugins_path.parent) not in sys.path:
        sys.path.append(str(plugins_path.parent))

    for _, module_name, _ in pkgutil.iter_modules([str(plugins_path)]):
        if module_name.startswith("_"):
            continue
        try:
            importlib.import_module(f"plugins.{module_name}")
            logger.info("Plugin cargado: %s", module_name)
        except Exception:
            logger.exception("Error cargando plugin %s; se omite", module_name)
