from __future__ import annotations

from functools import cached_property

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    openai_api_key: str
    openai_model: str = "gpt-4o-mini"
    openai_embeddings_model: str = "text-embedding-3-small"

    service_api_key: str

    atlassian_base_url: str
    atlassian_email: str
    atlassian_api_token: str

    confluence_space_keys: str = ""
    confluence_cql: str = ""

    jira_project_keys: str = ""
    jira_jsm_service_desk_id: str = ""

    index_dir: str = "data/index"
    confluence_cache_dir: str = "data/confluence"
    top_k: int = 5

    @cached_property
    def confluence_space_key_list(self) -> list[str]:
        return [s.strip() for s in self.confluence_space_keys.split(",") if s.strip()]

    @cached_property
    def jira_project_key_list(self) -> list[str]:
        return [s.strip() for s in self.jira_project_keys.split(",") if s.strip()]


def get_settings() -> Settings:
    return Settings()

