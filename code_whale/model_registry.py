from __future__ import annotations

from dataclasses import dataclass

from code_whale.config import AVAILABLE_MODELS, DEFAULT_MODEL


PROVIDER_MODELS: dict[str, tuple[str, ...]] = {
    "code-whale": AVAILABLE_MODELS,
    "nvidia-nim": (
        "deepseek-ai/deepseek-v4-flash",
        "deepseek-ai/deepseek-v4-pro",
    ),
    "openai": ("gpt-4.1", "gpt-4.1-mini"),
    "openrouter": AVAILABLE_MODELS,
    "novita": AVAILABLE_MODELS,
    "fireworks": AVAILABLE_MODELS,
    "atlascloud": AVAILABLE_MODELS,
    "sglang": AVAILABLE_MODELS,
    "vllm": AVAILABLE_MODELS,
    "ollama": ("deepseek-r1",),
}


MODEL_ALIASES: dict[tuple[str, str], str] = {
    ("nvidia-nim", "deepseek-v4-flash"): "deepseek-ai/deepseek-v4-flash",
    ("nvidia-nim", "deepseek-v4-pro"): "deepseek-ai/deepseek-v4-pro",
}


@dataclass(slots=True)
class ResolvedModel:
    provider: str
    requested: str
    resolved: str


def list_models(provider: str = "code-whale") -> tuple[str, ...]:
    return PROVIDER_MODELS.get(provider, (DEFAULT_MODEL,))


def resolve_model(model: str | None, provider: str = "code-whale") -> ResolvedModel:
    requested = model or DEFAULT_MODEL
    resolved = MODEL_ALIASES.get((provider, requested), requested)
    if resolved not in list_models(provider):
        known = list_models(provider)
        if requested in known:
            resolved = requested
        elif known:
            resolved = known[0]
    return ResolvedModel(provider=provider, requested=requested, resolved=resolved)
