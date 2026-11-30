"""OpenAI wrapper: text + images in, validated JSON out.

Uses the Responses API with base64 images. The model is set by OPENAI_MODEL.
LLM_PROVIDER=fake swaps in canned answers so the whole app can be tested
without an API key.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any, Union

from app.config import settings

Part = Union[str, Path]


class LLMError(RuntimeError):
    pass


def _image_part(path: Path) -> dict:
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    b64 = base64.b64encode(path.read_bytes()).decode()
    return {"type": "input_image", "image_url": f"data:{mime};base64,{b64}", "detail": "high"}


class OpenAILLM:
    def __init__(self):
        from openai import OpenAI
        if not settings.openai_api_key:
            raise LLMError("OPENAI_API_KEY is not set")
        self.client = OpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url)

    def json(self, system: str, parts: list[Part], task: str = "") -> dict[str, Any]:
        content = [_image_part(p) if isinstance(p, Path) else {"type": "input_text", "text": p} for p in parts]
        messages = [{"role": "system", "content": system}, {"role": "user", "content": content}]
        last_err = ""
        for attempt in range(2):
            if last_err:
                messages.append({"role": "user", "content": [{"type": "input_text",
                                 "text": f"Your last answer was not valid JSON for the schema: {last_err}. Reply again with JSON only."}]})
            resp = self.client.responses.create(model=settings.openai_model, input=messages,
                                                text={"format": {"type": "json_object"}})
            text = resp.output_text or ""
            try:
                return json.loads(text)
            except json.JSONDecodeError as e:
                last_err = str(e)
                messages.append({"role": "assistant", "content": text})
        raise LLMError(f"{task}: model did not return JSON ({last_err})")


class FakeLLM:
    """Deterministic answers for tests and demos."""
    def json(self, system: str, parts: list[Part], task: str = "") -> dict[str, Any]:
        from app.services import fake_answers
        return fake_answers.answer(task, system, [p for p in parts if isinstance(p, str)])


def get_llm():
    return FakeLLM() if settings.llm_provider == "fake" else OpenAILLM()
