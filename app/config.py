"""Settings, read from the environment or a local .env file."""
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    eval_token_days: int = 45
    # Genie. Any OpenAI-compatible service works. The defaults are on Gemini's free tier, tried in this order.
    llm_api_key: str = ""
    llm_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    llm_models: str = "gemini-3.5-flash-lite,gemini-3.1-flash-lite"
    llm_effort: str = "low"


def clean_dsn(url: str) -> str:
    """Drop channel_binding. Neon adds it to its links, but it is a psql option, not a Postgres setting."""
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query) if k != "channel_binding"]
    return urlunsplit(parts._replace(query=urlencode(query)))
