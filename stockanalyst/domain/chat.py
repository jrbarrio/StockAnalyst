"""A conversation with a language model that can ask for tools."""

from dataclasses import dataclass
from typing import Any, Literal


@dataclass(frozen=True)
class ToolCall:
    """A tool the model wants to use. The name and the arguments are as it wrote them: nothing has checked them."""

    id: str
    name: str
    arguments: str  # JSON, if the model did it right


@dataclass(frozen=True)
class Message:
    role: Literal['system', 'user', 'assistant', 'tool']
    text: str
    calls: tuple[ToolCall, ...] = ()  # of the assistant
    call_id: str | None = None  # the call that a tool's message answers


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON Schema


@dataclass(frozen=True)
class Reply:
    """The model's next step: an answer, or tools to use before it."""

    text: str
    calls: tuple[ToolCall, ...] = ()
