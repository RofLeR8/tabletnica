from pydantic import EmailStr, Field, field_validator
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.schemas.base import ApiModel


class RegisterRequest(ApiModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    timezone_name: str = "Europe/Moscow"

    @field_validator("timezone_name")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as error:
            raise ValueError("Укажите существующий часовой пояс IANA") from error
        return value


class LoginRequest(ApiModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TimezoneUpdate(ApiModel):
    timezone_name: str = Field(min_length=1, max_length=64)

    @field_validator("timezone_name")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as error:
            raise ValueError("Укажите существующий часовой пояс IANA") from error
        return value


class UserRead(ApiModel):
    id: str
    email: EmailStr
    timezone_name: str


class AuthResponse(ApiModel):
    user: UserRead
    expires_in: int
