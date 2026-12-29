"""One step of a conversation with the Copilot. The client keeps the conversation and uses the tools, with the same
operations as the pages: here nothing is read or changed."""

from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import AfterValidator, Field

from stockanalyst.adapters.api.copilot_tools import TOOLS, CheckedCall, CopilotSymbol, checked
from stockanalyst.adapters.api.dependencies import Services, SignedInCustomer
from stockanalyst.adapters.api.schemas import Model
from stockanalyst.domain.chat import Message, ToolCall
from stockanalyst.domain.customers import Language

LONGEST_QUESTION = 4_000  # characters, all of them
LONGEST_RESULT = 60_000
LONGEST_CONVERSATION = 300_000
LONGEST_ANSWER = 20_000
MOST_CALLS = 10  # in one step

router = APIRouter(prefix='/api/copilot')


class Question(Model):
    role: Literal['user']
    text: Annotated[str, Field(min_length=1, max_length=LONGEST_QUESTION)]


class AskedCall(Model):
    id: str
    name: Annotated[str, Field(pattern=r'^[A-Za-z0-9_-]{1,64}$')]
    arguments: str


class Answer(Model):
    role: Literal['assistant']
    text: str
    calls: Annotated[list[AskedCall], Field(default_factory=list)]


class ToolResult(Model):
    role: Literal['tool']
    call_id: str
    text: Annotated[str, Field(max_length=LONGEST_RESULT)]


def of_acceptable_length(messages):
    length = sum(len(m.text) + sum(len(c.arguments) for c in getattr(m, 'calls', [])) for m in messages)
    if length > LONGEST_CONVERSATION:
        raise ValueError('the conversation is too long')
    return messages


class Conversation(Model):
    # The instructions and the tools aren't here: they are the server's.
    messages: Annotated[
        list[Annotated[Question | Answer | ToolResult, Field(discriminator='role')]],
        Field(min_length=1),
        AfterValidator(of_acceptable_length),
    ]
    page: Literal['portfolio', 'tickers', 'alerts', 'profile']
    symbol: CopilotSymbol | None = None  # the ticker that the page shows
    language: Language = 'en'  # of the page


class Step(Model):
    """With calls, the client has to use them and send their results. Without them, the text is the answer."""

    text: str
    calls: list[CheckedCall]


@router.post('')
def ask_copilot(conversation: Conversation, customer: SignedInCustomer, services: Services) -> Step:
    messages = [as_message(message) for message in conversation.messages]
    reply = services.copilot.reply(messages, TOOLS, conversation.page, conversation.symbol, conversation.language)
    return Step(text=reply.text[:LONGEST_ANSWER], calls=[checked(call) for call in reply.calls[:MOST_CALLS]])


def as_message(message):
    if isinstance(message, Answer):
        calls = tuple(ToolCall(call.id, call.name, call.arguments) for call in message.calls)
        return Message('assistant', message.text, calls)
    if isinstance(message, ToolResult):
        return Message('tool', message.text, call_id=message.call_id)
    return Message('user', message.text)
