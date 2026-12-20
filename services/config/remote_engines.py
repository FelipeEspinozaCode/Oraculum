# services/config/remote_engines.py

import logging
import os

from oraculum import OracleDomain
from services.engines.registry import EngineRegistry
from services.remote.http_remote_engine import HTTPRemoteEngine

logger = logging.getLogger(__name__)

_REMOTE_ENV = {
    OracleDomain.TAROT: "ORACULUM_REMOTE_TAROT_URL",
    OracleDomain.ASTROLOGY: "ORACULUM_REMOTE_ASTROLOGY_URL",
    OracleDomain.NUMEROLOGY: "ORACULUM_REMOTE_NUMEROLOGY_URL",
}


def load_remote_engines():
    """
    Registra engines remotos SOLO si existe su URL en el entorno.
    Por defecto no se registra ninguno, así no se pisa el motor core de Tarot.
    """
    for domain, env_name in _REMOTE_ENV.items():
        endpoint_url = os.getenv(env_name)
        if not endpoint_url:
            continue
        try:
            engine = HTTPRemoteEngine(domain=domain, endpoint_url=endpoint_url)
            EngineRegistry.register_instance(domain, engine)
            logger.info("Motor remoto registrado para %s -> %s", domain.value, endpoint_url)
        except Exception:
            logger.exception("No se pudo registrar el motor remoto %s", domain.value)
