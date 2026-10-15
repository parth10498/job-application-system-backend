import os
import json
import logging
from typing import Optional, Type, TypeVar
from pydantic import BaseModel
from app.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

def ask(prompt: str, model: Optional[str] = None) -> str:
    """Wrapper around LiteLLM completion with automatic fallback handling across models and providers."""
    # Configure API keys dynamically if present
    if settings.GEMINI_API_KEY:
        os.environ["GEMINI_API_KEY"] = settings.GEMINI_API_KEY
    if settings.GROQ_API_KEY:
        os.environ["GROQ_API_KEY"] = settings.GROQ_API_KEY
    if settings.OPENAI_API_KEY:
        os.environ["OPENAI_API_KEY"] = settings.OPENAI_API_KEY

    primary_model = model or settings.LLM_MODEL
    # Multi-provider fallback chain: Primary -> Gemini Lite -> Groq GPT-OSS
    candidate_models = [primary_model]
    for fallback in ["gemini/gemini-3.1-flash-lite", "groq/openai/gpt-oss-120b"]:
        if fallback not in candidate_models:
            candidate_models.append(fallback)

    from litellm import completion

    for candidate in candidate_models:
        # Check credentials for candidate
        has_creds = bool(
            ("gemini" in candidate and (settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY"))) or
            ("groq" in candidate and (settings.GROQ_API_KEY or os.environ.get("GROQ_API_KEY"))) or
            ("openai" in candidate and (settings.OPENAI_API_KEY or os.environ.get("OPENAI_API_KEY"))) or
            ("ollama" in candidate)
        )
        if not has_creds:
            continue

        try:
            response = completion(
                model=candidate,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
            )
            content = response.choices[0].message.content or ""
            if content.strip():
                return content
        except Exception as e:
            logger.warning(f"LiteLLM call failed for {candidate}: {e}. Trying next model in fallback chain...")
            continue

    logger.warning("All LLM providers/models exhausted. Falling back to deterministic heuristics.")
    return ""

def ask_structured(prompt: str, schema: Type[T], max_retries: int = 2) -> Optional[T]:
    """Requests structured output conforming to a Pydantic schema with validation."""
    schema_json = json.dumps(schema.model_json_schema(), indent=2)
    augmented_prompt = f"{prompt}\n\nYou MUST respond ONLY with valid JSON conforming to the following JSON schema:\n{schema_json}\nDo not wrap in markdown or backticks."

    for attempt in range(max_retries):
        content = ask(augmented_prompt)
        if not content:
            break
        try:
            # Clean markdown code blocks if present
            cleaned = content.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            elif cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()

            parsed_data = json.loads(cleaned)
            return schema.model_validate(parsed_data)
        except Exception as e:
            logger.warning(f"Attempt {attempt+1} failed to parse structured LLM output: {e}")
            continue

    return None
