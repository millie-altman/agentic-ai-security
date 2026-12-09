"""Shared, tool-free OpenAI Responses client for ThreatLens agents."""

import json
import logging
import os
import re
from contextvars import ContextVar
from functools import lru_cache
from typing import TypeVar

import httpx
from dotenv import dotenv_values
from openai import OpenAI, OpenAIError
from pydantic import BaseModel

from src.collectors.http import decode_json
from src.config_loader import PROJECT_ROOT

MAX_INPUT_BYTES = 16_000
MAX_OUTPUT_TOKENS = 3_200
Output = TypeVar("Output", bound=BaseModel)
usage_observer: ContextVar = ContextVar("usage_observer", default=None)


class AIUnavailable(Exception):
    """The provider or its local configuration is unavailable."""


class InvalidAIResponse(Exception):
    """The response is incomplete, refused, or invalid."""


class AIClient:
    def __init__(self, client: OpenAI, model: str):
        self.client = client
        self.model = model

    def structured_response(self, instructions: str, data: dict, schema: type[Output]) -> Output:
        payload = json.dumps(data, ensure_ascii=False, allow_nan=False)
        if len(instructions.encode("utf-8")) + len(payload.encode("utf-8")) > MAX_INPUT_BYTES:
            raise AIUnavailable("The AI input exceeds its size budget. Shorten the request or draft.")
        try:
            response = self.client.responses.create(
                model=self.model,
                instructions=instructions,
                input=payload,
                max_output_tokens=MAX_OUTPUT_TOKENS,
                store=False,
                tools=[],
                tool_choice="none",
                text={"format": {
                    "type": "json_schema",
                    "name": schema.__name__,
                    "strict": True,
                    "schema": schema.model_json_schema(),
                }},
            )
        except (OpenAIError, ValueError):
            raise AIUnavailable("The research provider is unavailable. Check the server configuration and try again.") from None

        observer = usage_observer.get()
        if observer is not None:
            usage = getattr(response, "usage", None)
            observer(
                getattr(usage, "input_tokens", 0) or 0,
                getattr(usage, "output_tokens", 0) or 0,
            )

        try:
            messages = [item for item in response.output if item.type != "reasoning"]
            if response.status != "completed" or len(messages) != 1 or messages[0].type != "message":
                raise ValueError("Expected one completed text response.")
            content = messages[0].content
            if len(content) != 1 or content[0].type != "output_text":
                raise ValueError("Expected a structured text response.")
            return schema.model_validate(decode_json(content[0].text.encode("utf-8")), strict=True)
        except (AttributeError, TypeError, ValueError, RecursionError):
            raise InvalidAIResponse("The research provider returned an invalid or incomplete analysis.") from None


@lru_cache(maxsize=1)
def get_ai_client() -> AIClient:
    try:
        settings = dotenv_values(PROJECT_ROOT / ".env", interpolate=False)
    except (OSError, UnicodeError):
        raise AIUnavailable("The server could not read the research configuration.") from None
    key = (os.environ.get("OPENAI_API_KEY", settings.get("OPENAI_API_KEY")) or "").strip()
    model = (os.environ.get("OPENAI_MODEL", settings.get("OPENAI_MODEL")) or "").strip()
    if not key or not model:
        raise AIUnavailable("Configure OPENAI_API_KEY and OPENAI_MODEL on the ThreatLens server to start research.")
    if not re.fullmatch(r"[!-~]{1,512}", key) or not re.fullmatch(r"[a-zA-Z0-9._:-]{1,150}", model):
        raise AIUnavailable("The server research configuration is invalid.")

    for name in ("openai", "httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)
    timeout = httpx.Timeout(20.0, connect=5.0)
    return AIClient(
        OpenAI(
            api_key=key,
            base_url="https://api.openai.com/v1",
            timeout=timeout,
            max_retries=1,
            http_client=httpx.Client(timeout=timeout, verify=True, follow_redirects=False, trust_env=False),
        ),
        model,
    )
