from __future__ import annotations

from pydantic import BaseModel, Field

EMAIL_PATTERN = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'


class RegisterRequest(BaseModel):
    """Запрос на регистрацию в событие.

    email — простой pattern-валид (без email-validator / EmailStr).
    """

    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: str = Field(
        pattern=EMAIL_PATTERN,
        description='Email в формате локальная@домен.tld',
    )
    seat: str = Field(min_length=1, max_length=16)
