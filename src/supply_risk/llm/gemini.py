"""Google Gemini provider. No other module imports the Google library."""

import httpx2
from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from supply_risk.llm.models import LlmError, ProviderReply, TemporaryLlmError

_TIMEOUT_MS = 90_000
_TEMPORARY_CODES = {429, 500, 502, 503, 504}


class GeminiProvider:
    """Sends structured requests to the Gemini API."""

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise LlmError("SUPPLY_RISK_GEMINI_API_KEY is not set")
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=_TIMEOUT_MS,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )

    def generate(
        self, model: str, system: str, prompt: str, schema: type[BaseModel]
    ) -> ProviderReply:
        """Return one reply that follows the schema."""
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=schema,
            temperature=0,
        )
        try:
            response = self._client.models.generate_content(
                model=model, contents=prompt, config=config
            )
        except errors.APIError as error:
            kind = TemporaryLlmError if error.code in _TEMPORARY_CODES else LlmError
            raise kind(f"Gemini error {error.code}: {error.message}") from error
        except (httpx2.TransportError, OSError) as error:
            raise TemporaryLlmError("Could not reach Gemini") from error

        usage = response.usage_metadata
        if not response.text or usage is None:
            raise LlmError("Gemini returned an empty reply")
        return ProviderReply(
            text=response.text,
            input_tokens=usage.prompt_token_count or 0,
            output_tokens=(usage.candidates_token_count or 0)
            + (usage.thoughts_token_count or 0),
        )
