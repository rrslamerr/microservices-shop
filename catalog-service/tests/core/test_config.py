import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_log_level_is_uppercased() -> None:
    settings = Settings(
        postgres_user="test",
        postgres_password="test",  # noqa: S106
        postgres_db="test",
        log_level="debug",  # type: ignore[arg-type]
    )

    assert settings.log_level == "DEBUG"


@pytest.mark.parametrize("bad_level", ["verbose", "INF0", ""])
def test_invalid_log_level_rejected(bad_level: str) -> None:
    with pytest.raises(ValidationError):
        Settings.model_validate(
            {
                "postgres_user": "test",
                "postgres_password": "test",
                "postgres_db": "test",
                "log_level": bad_level,
            }
        )
