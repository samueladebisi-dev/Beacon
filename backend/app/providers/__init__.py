from ..config import Settings
from .anthropic_provider import AnthropicProvider
from .base import ProviderError, Provider
from .extractive import ExtractiveProvider
from .openai_provider import OpenAIProvider


def make_provider(s: Settings) -> Provider:
    if s.llm_provider == "extractive":
        return ExtractiveProvider()
    if s.llm_provider == "anthropic":
        return AnthropicProvider(s.llm_api_key, s.llm_model, s.llm_base_url, s.llm_timeout_s)
    if s.llm_provider == "openai":
        return OpenAIProvider(s.llm_api_key, s.llm_model, s.llm_base_url, s.llm_timeout_s)
    raise ProviderError(f"unknown llm provider {s.llm_provider!r}")
