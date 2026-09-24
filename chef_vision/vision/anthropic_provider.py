"""Claude (Anthropic) vision provider."""

from __future__ import annotations

import base64
import logging

from chef_vision.vision.base import VisionError, VisionProvider

log = logging.getLogger(__name__)

# Server-side fallback: if the main model declines a request, the API retries it
# on Anthropic's recommended fallback model inside the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODELS = ("claude-opus-5", "claude-fable-5")


class AnthropicVisionProvider(VisionProvider):
    name = "anthropic"

    def __init__(
        self,
        api_key: str,
        model: str = "claude-opus-5",
        effort: str = "low",
        timeout: float = 90.0,
        client=None,
    ) -> None:
        self._model = model
        self._effort = effort
        if client is None:
            if not api_key:
                raise VisionError(
                    "No Anthropic API key found. Open the .env file in the Chef Vision "
                    "folder and paste your key after ANTHROPIC_API_KEY=, then restart."
                )
            import anthropic

            client = anthropic.Anthropic(api_key=api_key, timeout=timeout, max_retries=2)
        self._client = client

    @property
    def model(self) -> str:
        return self._model

    def build_request(self, image_jpeg: bytes, question: str, system_prompt: str) -> dict:
        request: dict = {
            "model": self._model,
            "max_tokens": 16000,
            "system": system_prompt,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/jpeg",
                                "data": base64.standard_b64encode(image_jpeg).decode("ascii"),
                            },
                        },
                        {"type": "text", "text": question},
                    ],
                }
            ],
        }
        if not self._model.startswith("claude-haiku"):
            request["output_config"] = {"effort": self._effort}
        if self._model.startswith(FALLBACK_MODELS):
            request["betas"] = [FALLBACK_BETA]
            request["fallbacks"] = "default"
        return request

    def analyse(self, image_jpeg: bytes, question: str, system_prompt: str) -> str:
        import anthropic

        request = self.build_request(image_jpeg, question, system_prompt)
        try:
            if "betas" in request:
                response = self._client.beta.messages.create(**request)
            else:
                response = self._client.messages.create(**request)
        except anthropic.AuthenticationError as exc:
            raise VisionError(
                "The Anthropic API key was rejected. Check ANTHROPIC_API_KEY in your .env file."
            ) from exc
        except anthropic.PermissionDeniedError as exc:
            raise VisionError(
                "Your Anthropic account doesn't have access to this model. "
                "Check CHEF_VISION_MODEL in your .env file and your account's billing."
            ) from exc
        except anthropic.NotFoundError as exc:
            raise VisionError(
                f"Model '{self._model}' was not found. Check CHEF_VISION_MODEL in your .env file."
            ) from exc
        except anthropic.RateLimitError as exc:
            raise VisionError("Too many requests right now. Wait a few seconds and try again.") from exc
        except anthropic.BadRequestError as exc:
            log.error("Bad request: %s", exc)
            raise VisionError(f"The AI service rejected the request: {_message(exc)}") from exc
        except anthropic.APIStatusError as exc:
            log.error("API error %s: %s", exc.status_code, exc)
            raise VisionError(
                f"The AI service had a problem (error {exc.status_code}). Please try again."
            ) from exc
        except anthropic.APIConnectionError as exc:
            raise VisionError(
                "Couldn't reach the AI service. Check your internet connection and try again."
            ) from exc

        if response.stop_reason == "refusal":
            return "I can't help with that request."

        text = "\n".join(
            block.text for block in response.content if getattr(block, "type", "") == "text"
        ).strip()
        if not text:
            raise VisionError("The AI returned an empty answer. Please try again.")
        return text


def _message(exc: Exception) -> str:
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict) and error.get("message"):
            return str(error["message"])
    return str(exc)
