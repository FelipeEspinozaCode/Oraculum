"""
Compatibilidad: la única fuente de verdad de la base de datos es
`infrastructure.db.database`. Este módulo reexporta para no duplicar engines.
"""

from infrastructure.db.database import SessionLocal, engine, get_db

__all__ = ["engine", "SessionLocal", "get_db"]
