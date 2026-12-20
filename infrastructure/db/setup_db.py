from infrastructure.db.database import Base, engine
from scripts.seed_wisdom import seed_wisdom


def setup_database():
    print("--- Iniciando Oraculum Master Setup ---")
    Base.metadata.create_all(bind=engine)
    seed_wisdom()
    print("--- Setup completado con exito ---")


if __name__ == "__main__":
    setup_database()
