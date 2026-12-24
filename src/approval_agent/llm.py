"""The only file that talks to a model. Tests replace this class with a fake one."""

import os
from typing import Protocol, TypeVar

from langsmith import traceable
from openai import OpenAI, OpenAIError
from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


class ModelError(Exception):
    """The model did not answer, or its answer cannot be read. The email goes to a person."""


def describe(schema: type[BaseModel]) -> str:
    """Local servers force the shape of the JSON but never show the field descriptions
    to the model. Without this, a small model fills every number with 0."""
    fields = (
        f"- {name}: {f.description or 'see above'}" for name, f in schema.model_fields.items()
    )
    return "Answer in JSON with these fields:\n" + "\n".join(fields)


class LLM(Protocol):
    def ask(self, system: str, user: str, schema: type[T]) -> T: ...


class OpenAICompatibleLLM:
    """Works with llama.cpp, Ollama, vLLM and cloud providers: they share the same API."""

    def __init__(self) -> None:
        self.model = os.getenv("LLM_MODEL", "qwen3-1.7b")
        self.client = OpenAI(
            base_url=os.getenv("LLM_BASE_URL", "http://localhost:8080/v1"),
            api_key=os.getenv("LLM_API_KEY", "not-needed-locally"),
            timeout=120,
        )

    @traceable(name="llm.ask", run_type="llm")
    def ask(self, system: str, user: str, schema: type[T]) -> T:
        try:
            return schema.model_validate_json(self._complete(system, user, schema))
        except OpenAIError as error:
            raise ModelError(f"The model did not answer: {type(error).__name__}") from error
        except (ValidationError, IndexError) as error:
            # The answer itself stays out of the message: it may quote the customer.
            raise ModelError("The model's answer is empty or not in the right shape") from error

    def _complete(self, system: str, user: str, schema: type[BaseModel]) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=0,
            max_tokens=400,
            messages=[
                {"role": "system", "content": f"{system}\n\n{describe(schema)}"},
                {"role": "user", "content": user},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {"name": schema.__name__, "schema": schema.model_json_schema()},
            },
        )
        return response.choices[0].message.content or ""
