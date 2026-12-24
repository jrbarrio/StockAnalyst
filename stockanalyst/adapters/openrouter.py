"""The Copilot's language model, through OpenRouter: https://openrouter.ai/docs/api-reference/chat-completion"""

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import httpx2
from pydantic import BaseModel, Field, ValidationError

from stockanalyst.domain.chat import Reply, ToolCall
from stockanalyst.domain.errors import CopilotLimitReached, CopilotNotConfigured, CopilotRejected, CopilotUnavailable

log = logging.getLogger(__name__)

URL = 'https://openrouter.ai/api/v1/chat/completions'
SECONDS = 60  # for the whole answer
LARGEST_ANSWER = 1_000_000  # bytes
IN_FLIGHT = 'openrouter_in_flight_budget'  # what the requests being answered may cost: it passes in a moment
SPENT = ('openrouter_key_limit', 'openrouter_workspace_budget', 'openrouter_guardrail_budget')
CAPACITY = 'openrouter_guardrail_rate_limit'  # a limit of requests set by the owner of the key
TOO_EXPENSIVE = 'weight_exceeds_budget'  # this request alone, even if there is credit
TOO_LONG = (
    'context_length_exceeded',
    'max_tokens_exceeded',  # the answer, which was cut off
    'token_limit_exceeded',
    'string_too_long',
    'payload_too_large',
)
OVERLOADED = 'provider_overloaded'  # any other 503 can also be that no provider meets `require_parameters`
RESET = 'x-ratelimit-reset'  # when a limit of the key ends; a provider that is busy doesn't send it


class CalledFunction(BaseModel):
    name: str
    arguments: str | None = None


class Call(BaseModel):
    function: CalledFunction


class AnswerMessage(BaseModel):
    content: str | None = None
    refusal: str | None = None  # why the model won't answer
    tool_calls: list[Call] | None = None


class Problem(BaseModel):
    code: int | str | None = None
    metadata: dict[str, Any] | None = None


class Choice(BaseModel):
    message: AnswerMessage
    finish_reason: str | None = None
    error: Problem | None = None  # the model stopped halfway


class Answer(BaseModel):
    choices: list[Choice] = Field(min_length=1)


class Failed(BaseModel):
    error: Problem


class OpenRouter:
    def __init__(self, key, model, transport=None, seconds=SECONDS):
        self.key = key
        self.model = model
        self.transport = transport  # a stand-in for the network, for the tests
        self.seconds = seconds

    def reply(self, messages, tools):
        if not (self.key.isascii() and self.key.isprintable()):  # it can't go in a header
            log.error('The key of OpenRouter has characters that no key has: check OPENROUTER_API_KEY')
            raise CopilotNotConfigured('malformed key')
        request = {
            'model': self.model,
            'messages': [written(message) for message in messages],
            'tools': [described(tool) for tool in tools],
            'provider': {'require_parameters': True},  # only models that can use the tools
        }
        try:
            status, headers, body = asyncio.run(self._send(request))
        except (httpx2.HTTPError, TimeoutError) as error:
            log.warning('OpenRouter did not answer: %s', type(error).__name__)
            raise CopilotUnavailable('no answer') from None
        return read(status, headers, body)

    async def _send(self, request):
        """Asynchronous only to limit the time of the whole answer: the client's own limits are for each part."""
        body = b''
        async with (
            asyncio.timeout(self.seconds),
            httpx2.AsyncClient(transport=self.transport, timeout=None) as client,
            client.stream('POST', URL, json=request, headers={'Authorization': f'Bearer {self.key}'}) as response,
        ):
            async for part in response.aiter_bytes():
                body += part
                if len(body) > LARGEST_ANSWER:
                    raise CopilotUnavailable('answer too large')
        return response.status_code, response.headers, body


def written(message):
    content: dict[str, Any] = {'role': message.role, 'content': message.text}
    if message.calls:
        content['tool_calls'] = [
            {'id': call.id, 'type': 'function', 'function': {'name': call.name, 'arguments': call.arguments}}
            for call in message.calls
        ]
    if message.call_id is not None:
        content['tool_call_id'] = message.call_id
    return content


def described(tool):
    return {
        'type': 'function',
        'function': {'name': tool.name, 'description': tool.description, 'parameters': tool.parameters},
    }


def read(status, headers, body):
    if problem := problem_in(body):
        # An error can come with the status 200, and its code isn't always a number.
        raise failure(problem.code if status == 200 else status, headers, problem.metadata or {})
    if status != 200:
        raise failure(status, headers, {})
    try:
        choice = Answer.model_validate_json(body).choices[0]
    except ValidationError:
        log.warning('OpenRouter gave an answer with an unexpected shape')
        raise CopilotUnavailable('unexpected answer') from None
    if choice.error or choice.finish_reason == 'error':
        problem = choice.error or Problem()
        raise failure(problem.code, headers, problem.metadata or {})
    if choice.message.refusal or choice.finish_reason == 'content_filter':
        raise CopilotRejected('refused')
    if choice.finish_reason == 'length':  # cut off: half an answer could be taken for a whole one
        raise CopilotRejected('too_long')
    # With ids of our own: those of the models can be missing or repeated.
    calls = tuple(
        ToolCall(uuid4().hex[:9], call.function.name, call.function.arguments or '{}')
        for call in choice.message.tool_calls or []
    )
    return Reply(choice.message.content or '', calls)


def problem_in(body):
    try:
        return Failed.model_validate_json(body).error
    except ValidationError:
        return None


def failure(code, headers, metadata):
    log.warning('OpenRouter answered with the error %s', code)  # not its message, which may quote the conversation
    code = str(code)
    if code == '401':
        log.error('OpenRouter rejects the key: check OPENROUTER_API_KEY')
        return CopilotNotConfigured('key rejected')
    should_retry = str(headers.get('x-should-retry')).lower()
    if code == '413' or metadata.get('error_type') in TOO_LONG or (code == '429' and should_retry == 'false'):
        return CopilotRejected('too_long')
    if metadata.get('error_type') == 'invalid_prompt':
        return CopilotRejected('refused')
    if code in ('400', '404', '422'):  # such as a model that doesn't exist or can't use tools
        log.error('OpenRouter rejects the requests for this model: check OPENROUTER_MODEL')
        return CopilotRejected('model')
    source = metadata.get('limit_source')
    if code == '402' and metadata.get('reason') == TOO_EXPENSIVE:
        log.error('The credit in OpenRouter is too low for one request of this size: add credit')
        return CopilotRejected('too_expensive')
    # Without credit, the free models stop too.
    if (code == '402' and source != IN_FLIGHT) or (code == '403' and source in SPENT):
        log.error('Nothing left to spend in OpenRouter: add credit, or raise the limit of the key or its budget')
        return CopilotLimitReached(instant(metadata.get('resets_at')), spent=True)
    if code == '403' and metadata.get('error_type') == 'permission_denied' and not metadata.get('patterns'):
        log.error('OpenRouter does not allow this request: check the permissions and the guardrails of the key')
        return CopilotRejected('not_allowed')
    if code == '403':  # `patterns` are what a guardrail found in the question
        return CopilotRejected('refused')
    reset = headers.get(RESET) or reset_in(metadata)
    if code == '429' and reset is not None:
        return CopilotLimitReached(moment(reset))
    if code == '429' and source == CAPACITY:
        return CopilotLimitReached(after(headers.get('retry-after')))
    no_provider = code == '503' and metadata.get('error_type') != OVERLOADED
    if no_provider:
        log.warning('No provider can answer with this model now: if it goes on, check OPENROUTER_MODEL')
    return CopilotUnavailable(f'error {code}', no_provider)


def reset_in(metadata):
    """OpenRouter also puts the headers of a limit in the body of the error."""
    headers = metadata.get('headers')
    if not isinstance(headers, dict):
        return None
    return next((value for name, value in headers.items() if name.lower() == RESET), None)


def moment(milliseconds):
    try:
        return datetime.fromtimestamp(int(milliseconds) / 1000, UTC)
    except TypeError, ValueError, OverflowError, OSError:
        return None


def after(seconds):
    try:
        return datetime.now(UTC) + timedelta(seconds=int(seconds))
    except TypeError, ValueError, OverflowError:
        return None


def instant(text):
    try:
        return datetime.fromisoformat(text).astimezone(UTC)
    except TypeError, ValueError, OverflowError:
        return None
