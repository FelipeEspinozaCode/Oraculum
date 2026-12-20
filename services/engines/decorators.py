"""Compatibilidad: el decorador vive en `registry.py`."""
from services.engines.registry import register_engine

__all__ = ["register_engine"]
