"""LLM providers. Each is one class with generate(system_prompt, user_message) -> dict with the keys
modelVersion, answerText, refused, finishReason, blockReason. Register it in BACKENDS by model name prefix."""
import logging
import re
import time

import httpx2  # the HTTP client google-genai uses
from google import genai
from google.genai import errors, types

log = logging.getLogger(__name__)


class GeminiBackend:
    RETRY_CODES = (408, 429, 500, 502, 503, 504)  # rate limits and server overload (e.g. 503 "high demand")
    ATTEMPTS, FIRST_WAIT, MAX_WAIT = 8, 5, 120  # exponential backoff, up to ~5 min in total

    def __init__(self, model: str, temperature: float):
        self.model = model
        self.temperature = temperature
        self.client = genai.Client()  # reads GEMINI_API_KEY; no SDK retries, see _generate_with_retry

    def _generate_with_retry(self, **kwargs):
        """generate_content with retries, except for a daily quota: that won't reset for hours, so fail at once."""
        for attempt in range(1, self.ATTEMPTS + 1):
            try:
                return self.client.models.generate_content(**kwargs)
            except (errors.APIError, httpx2.TransportError) as e:
                if isinstance(e, errors.APIError):
                    if e.code not in self.RETRY_CODES:
                        raise
                    quotas = sorted(set(re.findall(r"'quotaId': '([^']+)'", str(e.details))))
                    reason = f"{e.code} {e.status}" + (f" (quota {', '.join(quotas)})" if quotas else "")
                    if any("PerDay" in q for q in quotas):
                        delay = re.search(r"'retryDelay': '(\d+)", str(e.details))
                        log.error(f"Daily quota exceeded, not retrying: {reason}"
                                  + (f"; resets in ~{int(delay[1]) / 3600:.1f}h" if delay else ""))
                        raise
                else:
                    reason = f"{type(e).__name__}: {e}"
                if attempt == self.ATTEMPTS:
                    raise
                wait = min(self.FIRST_WAIT * 2 ** (attempt - 1), self.MAX_WAIT)
                log.info(f"API retry {attempt}/{self.ATTEMPTS - 1} in {wait}s after {reason}")
                time.sleep(wait)

    def generate(self, system_prompt: str, user_message: str) -> dict:
        config = types.GenerateContentConfig(system_instruction=system_prompt, temperature=self.temperature)
        response = self._generate_with_retry(model=self.model, contents=user_message, config=config)
        # blocked or empty answers are marked as refused
        candidate = response.candidates[0] if response.candidates else None
        finish = candidate.finish_reason.value if candidate and candidate.finish_reason else None
        feedback = response.prompt_feedback
        block = feedback.block_reason.value if feedback and feedback.block_reason else None
        text = response.text
        return {
            "modelVersion": response.model_version,  # exact version the API served
            "answerText": text,
            "refused": block is not None or not text or finish not in ("STOP", "MAX_TOKENS"),
            "finishReason": finish,
            "blockReason": block,
        }


# model name prefix -> implementation;
BACKENDS = {"gemini-": GeminiBackend}


def get_backend(model: str, temperature: float):
    backend = next((cls for prefix, cls in BACKENDS.items() if model.startswith(prefix)), None)
    if backend is None:
        raise ValueError(f"No backend for model '{model}'. Known prefixes: {list(BACKENDS)}")
    return backend(model, temperature)
