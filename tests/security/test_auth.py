import pytest

from api.auth.security import create_access_token, get_current_user
from infrastructure.config import _validate_secret_key


@pytest.mark.asyncio
async def test_jwt_generation_and_decode():
    token = create_access_token({"sub": "tester_user"})
    user = await get_current_user(token)
    assert user == "tester_user"


@pytest.mark.parametrize(
    "value",
    [
        "",
        "short",
        "tu_clave_secreta_de_al_menos_32_caracteres",
        "cambia_esta_clave_por_una_aleatoria_32",
        "your-secret-key-please-change-this",
        "your_secret_key_change_me_please_123456",
        "secret-key-padded-with-extra-characters",
        "secret_key_padded_with_extra_characters",
        "a" * 64,
        "12345678" * 8,
        "abc" * 16,
    ],
)
def test_secret_key_rejects_empty_short_placeholder_and_low_entropy(value):
    with pytest.raises(RuntimeError):
        _validate_secret_key(value)


def test_secret_key_accepts_valid_value():
    value = "clave-aleatoria-de-prueba-" + "a1b2c3d4" * 4
    assert _validate_secret_key(value) == value
