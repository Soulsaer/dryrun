from decimal import Decimal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class ChatSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    groq_api_key: SecretStr = SecretStr("")
    groq_model: str = ""
    chat_temperature: float = Field(0.2, ge=0, le=2)
    chat_max_tokens: int = Field(1024, ge=1, le=8192)
    chat_window: int = Field(4, ge=1, le=20)
    price_model: str = ""
    input_usd_per_million: Decimal | None = Field(None, ge=0)
    output_usd_per_million: Decimal | None = Field(None, ge=0)

    @property
    def rates(self) -> tuple[Decimal, Decimal] | None:
        if (
            self.groq_model
            and self.price_model == self.groq_model
            and self.input_usd_per_million is not None
            and self.output_usd_per_million is not None
        ):
            return self.input_usd_per_million, self.output_usd_per_million
        return None
