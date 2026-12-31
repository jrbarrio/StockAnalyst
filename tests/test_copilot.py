"""The Copilot's service, and its adapter of OpenRouter over a stand-in for the network."""

import asyncio
import json
import logging
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import get_args

import httpx2
import pytest

from stockanalyst.adapters.openrouter import LARGEST_ANSWER, OpenRouter
from stockanalyst.application.copilot import IN_SPANISH, INSTRUCTIONS, PAGES, CopilotService
from stockanalyst.domain.chat import Message, Reply, Tool, ToolCall
from stockanalyst.domain.errors import CopilotLimitReached, CopilotNotConfigured, CopilotRejected, CopilotUnavailable
from stockanalyst.domain.screening import Verdict
from tests.fakes import FakeChatModel

KEY = 'the-secret-key'
QUESTION = Message('user', 'How is my portfolio?')
TOOL = Tool('get_portfolio', 'The value', {'type': 'object', 'properties': {}})
RESET = str(1_798_000_000_000)


# --- Service -----------------------------------------------------------------------


def service(*replies):
    return CopilotService(FakeChatModel(*replies), clock=lambda: datetime(2026, 12, 24, tzinfo=UTC))


def test_the_model_gets_the_instructions_the_conversation_and_the_tools():
    copilot = service(Reply('Fine.'))
    assert copilot.reply([QUESTION], [TOOL], 'tickers', 'ACME.MC') == Reply('Fine.')
    [([instructions, question], tools)] = copilot.model.asked
    assert (instructions.role, question, tools) == ('system', QUESTION, [TOOL])
    for known in ('Thursday, 24 December 2026', 'My tickers', 'ACME.MC'):
        assert known in instructions.text


def test_the_model_knows_the_names_that_a_customer_in_spanish_sees():
    copilot = service(Reply('Vale.'), Reply('Fine.'))
    copilot.reply([QUESTION], [TOOL], 'tickers', 'ACME.MC', 'es')
    copilot.reply([QUESTION], [TOOL], 'tickers', 'ACME.MC')
    spanish, english = [conversation[0].text for conversation, _ in copilot.model.asked]
    assert 'looking at the page Mis tickers, which' in spanish
    assert 'Mi cartera' not in english
    assert spanish.startswith(english.replace('My tickers', 'Mis tickers')[:200])


def test_the_names_given_to_the_model_are_those_of_the_page():
    texts = (Path(__file__).parent.parent / 'frontend' / 'src' / 'texts' / 'es.ts').read_text()
    names = [*PAGES['es'].values(), *re.findall(r'(?:Valor|Operaciones|Dividendos|En observación)', IN_SPANISH)]
    names += re.findall(
        r'([A-Z][a-z ]+?) \((?:Record|Export|Import|Change type|Delete|Confirm|Download|Cancel)\)', IN_SPANISH
    )
    names += re.findall(r'([A-Z][a-z ]+?) \((?:Buy|Company equity|Sell)\)', IN_SPANISH)
    assert len(names) == 4 + 4 + 8 + 3
    assert [name for name in names if f"'{name}'" not in texts and f'`{name} (' not in texts] == []


def test_the_model_is_told_where_the_language_is_chosen():
    assert 'in My profile' not in INSTRUCTIONS
    assert 'the menu of languages at the top of any page' in INSTRUCTIONS
    assert 'The button of the menu of languages, at the top of any page, shows Español' in IN_SPANISH


def test_the_model_is_told_where_the_account_is():
    assert 'the page My profile, which they open in the account menu' in INSTRUCTIONS
    assert 'That menu also says who is signed in and has Log out' in INSTRUCTIONS
    assert 'My profile is Mi perfil, in the account menu, with Cerrar sesión (Log out)' in IN_SPANISH


def test_the_model_is_told_where_the_export_is():
    assert 'in the menu Export, at the top of the page My portfolio' in INSTRUCTIONS


def test_the_model_is_told_what_the_verdicts_mean():
    for verdict in get_args(Verdict):
        assert verdict in INSTRUCTIONS


def test_without_a_model_it_is_not_configured():
    copilot = CopilotService(None)
    assert not copilot.configured
    with pytest.raises(CopilotNotConfigured):
        copilot.reply([QUESTION], [], 'alerts')


def test_an_empty_answer_is_an_error():
    with pytest.raises(CopilotUnavailable):
        service(Reply(' \n')).reply([QUESTION], [], 'alerts')


# --- OpenRouter --------------------------------------------------------------------


def openrouter(answer, seconds=5.0):
    return OpenRouter(KEY, 'some/model', httpx2.MockTransport(answer), seconds)


def answering(status=200, content=None, headers=None, text=None):
    def answer(request):
        return httpx2.Response(status, headers=headers, content=json.dumps(content) if text is None else text)

    return openrouter(answer)


def message(**content):
    return {'choices': [{'message': {'role': 'assistant', **content}}]}


def called(name, arguments):
    return {'id': 'repeated', 'type': 'function', 'function': {'name': name, 'arguments': arguments}}


def test_the_request_has_the_conversation_the_tools_and_the_key_only_in_its_header():
    requests = []

    def answer(request):
        requests.append(request)
        return httpx2.Response(200, json=message(content='Fine.'))

    asked = Message('assistant', '', (ToolCall('c1', 'get_portfolio', '{}'),))
    result = Message('tool', '{"value": 1}', call_id='c1')
    assert openrouter(answer).reply([QUESTION, asked, result], [TOOL]) == Reply('Fine.')

    [request] = requests
    assert request.headers['Authorization'] == f'Bearer {KEY}'
    assert not {'http-referer', 'x-title', 'x-openrouter-title'} & set(request.headers)
    assert KEY not in request.content.decode()
    assert json.loads(request.content) == {
        'model': 'some/model',
        'messages': [
            {'role': 'user', 'content': QUESTION.text},
            {
                'role': 'assistant',
                'content': '',
                'tool_calls': [
                    {'id': 'c1', 'type': 'function', 'function': {'name': 'get_portfolio', 'arguments': '{}'}}
                ],
            },
            {'role': 'tool', 'content': '{"value": 1}', 'tool_call_id': 'c1'},
        ],
        'tools': [
            {
                'type': 'function',
                'function': {'name': 'get_portfolio', 'description': 'The value', 'parameters': TOOL.parameters},
            }
        ],
        'provider': {'require_parameters': True},
    }


def test_the_tools_the_model_asks_for_have_different_ids():
    calls = [called('get_news', '{"symbol": "A"}'), called('get_news', None)]
    reply = answering(content=message(content=None, tool_calls=calls)).reply([QUESTION], [TOOL])
    assert reply.text == ''
    assert [(call.name, call.arguments) for call in reply.calls] == [
        ('get_news', '{"symbol": "A"}'),
        ('get_news', '{}'),
    ]
    assert len({call.id for call in reply.calls}) == 2


def limit(**extra):
    return {'error': {'code': 429, 'message': f'Rate limit exceeded for {KEY}', **extra}}


def typed(code, error_type):
    return {'error': {'code': code, 'message': KEY, 'metadata': {'error_type': error_type}}}


def spent(source, **extra):
    return {'error': {'code': 403, 'message': KEY, 'metadata': {'limit_source': source, **extra}}}


@pytest.mark.parametrize(
    'model, error',
    [
        (answering(401, {'error': {'code': 401, 'message': KEY}}), CopilotNotConfigured),
        (answering(402, {'error': {'code': 402}}), CopilotLimitReached),
        (answering(429, limit(), {'X-RateLimit-Reset': RESET}), CopilotLimitReached),
        (answering(429, limit(metadata={'headers': {'X-RateLimit-Reset': RESET}})), CopilotLimitReached),
        (answering(200, limit(metadata={'headers': {'X-RateLimit-Reset': RESET}})), CopilotLimitReached),
        (answering(403, spent('openrouter_key_limit')), CopilotLimitReached),
        (answering(403, {'error': {'code': 403, 'message': KEY}}), CopilotRejected),
        (answering(402, spent('openrouter_in_flight_budget')), CopilotUnavailable),
        (answering(429, limit()), CopilotUnavailable),
        (answering(429, limit(metadata={'headers': 'none'})), CopilotUnavailable),
        (answering(502, text='<html>Bad gateway</html>'), CopilotUnavailable),
        (answering(408, {'error': {'code': 408, 'message': KEY}}), CopilotUnavailable),
        (answering(412, typed(412, 'precondition_failed')), CopilotUnavailable),
        (answering(500, typed(500, 'server')), CopilotUnavailable),
        (answering(503, typed(503, 'provider_overloaded')), CopilotUnavailable),
        (answering(504, typed(504, 'timeout')), CopilotUnavailable),
        (answering(200, {'error': {'code': 'overloaded'}}), CopilotUnavailable),
        (answering(200, {'choices': [{'message': {'content': 'Hal'}, 'error': {'code': 502}}]}), CopilotUnavailable),
        (answering(200, {'choices': [{'message': {'content': 'Hal'}, 'finish_reason': 'error'}]}), CopilotUnavailable),
        (answering(200, text='not JSON'), CopilotUnavailable),
        (answering(200, text=''), CopilotUnavailable),
        (answering(200, []), CopilotUnavailable),
        (answering(200, {'choices': []}), CopilotUnavailable),
        (answering(200, {'choices': [{'message': {'content': ['parts']}}]}), CopilotUnavailable),
        (answering(200, message(tool_calls=[{'function': 'get_news'}])), CopilotUnavailable),
        (answering(200, text=' ' * (LARGEST_ANSWER + 1)), CopilotUnavailable),
    ],
)
def test_errors(model, error, caplog):
    with caplog.at_level(logging.DEBUG), pytest.raises(error) as raised:
        model.reply([QUESTION], [TOOL])
    assert KEY not in caplog.text + str(raised.value)


@pytest.mark.parametrize(
    'model, no_provider',
    [
        (answering(503, {'error': {'code': 503, 'message': KEY}}), True),
        (answering(200, {'error': {'code': 503, 'message': KEY}}), True),
        (answering(503, {'error': {'code': 503, 'metadata': {'error_type': 'provider_overloaded'}}}), False),
        (answering(502, {'error': {'code': 502}}), False),
    ],
)
def test_without_a_provider_the_model_may_be_the_problem(model, no_provider, caplog):
    with pytest.raises(CopilotUnavailable) as raised:
        model.reply([QUESTION], [TOOL])
    assert raised.value.no_provider == no_provider
    assert ('OPENROUTER_MODEL' in caplog.text) == no_provider
    assert KEY not in caplog.text


# Every name in https://openrouter.ai/docs/api-reference/errors and /limits on 2026-12-24, but those of images, which are
# never sent: its status, its metadata and what the app does.
DOCUMENTED = [
    (400, {'error_type': 'context_length_exceeded'}, 'too_long'),
    (400, {'error_type': 'max_tokens_exceeded'}, 'too_long'),
    (400, {'error_type': 'token_limit_exceeded'}, 'too_long'),
    (400, {'error_type': 'string_too_long'}, 'too_long'),
    (400, {'error_type': 'invalid_request'}, 'model'),
    (400, {'error_type': 'invalid_prompt'}, 'refused'),
    (401, {'error_type': 'authentication'}, CopilotNotConfigured),
    (402, {'error_type': 'payment_required'}, 'spent'),
    (402, {'limit_source': 'openrouter_credits'}, 'spent'),
    (402, {'limit_source': 'openrouter_key_limit'}, 'spent'),
    (402, {'limit_source': 'openrouter_credits', 'reason': 'weight_exceeds_budget'}, 'too_expensive'),
    (
        402,
        {'limit_source': 'openrouter_in_flight_budget', 'reason': 'in_flight_budget_exhausted'},
        CopilotUnavailable,
    ),
    (403, {'error_type': 'permission_denied'}, 'not_allowed'),
    (403, {'error_type': 'permission_denied', 'patterns': ['ignore']}, 'refused'),
    (403, {'reasons': ['violence'], 'flagged_input': 'x'}, 'refused'),
    (403, {'error_type': 'content_policy_violation'}, 'refused'),
    (403, {'error_type': 'refusal'}, 'refused'),
    (403, {'limit_source': 'openrouter_key_limit'}, 'spent'),
    (403, {'limit_source': 'openrouter_workspace_budget'}, 'spent'),
    (403, {'limit_source': 'openrouter_guardrail_budget'}, 'spent'),
    (404, {'error_type': 'not_found'}, 'model'),
    (408, {}, CopilotUnavailable),
    (412, {'error_type': 'precondition_failed'}, CopilotUnavailable),
    (413, {'error_type': 'payload_too_large'}, 'too_long'),
    (422, {'error_type': 'unprocessable'}, 'model'),
    (429, {'error_type': 'rate_limit_exceeded'}, CopilotUnavailable),  # of a provider: those of the key say more
    (429, {'limit_source': 'openrouter_guardrail_rate_limit'}, 'requests'),
    (429, {'limit_source': 'openrouter_new_account', 'headers': {'X-RateLimit-Reset': RESET}}, 'requests'),
    (500, {'error_type': 'server'}, CopilotUnavailable),
    (500, {'error_type': 'unmapped'}, CopilotUnavailable),
    (502, {'error_type': 'provider_unavailable'}, CopilotUnavailable),
    (503, {'error_type': 'provider_overloaded'}, CopilotUnavailable),
    (503, {}, CopilotUnavailable),
    (504, {'error_type': 'timeout'}, CopilotUnavailable),
]


@pytest.mark.parametrize('inside_an_answer', [False, True])
@pytest.mark.parametrize('status, metadata, expected', DOCUMENTED)
def test_every_documented_error_is_told_apart(status, metadata, expected, inside_an_answer):
    content = {'error': {'code': status, 'message': KEY, 'metadata': metadata}}
    with pytest.raises((CopilotNotConfigured, CopilotLimitReached, CopilotRejected, CopilotUnavailable)) as raised:
        answering(200 if inside_an_answer else status, content).reply([QUESTION], [TOOL])
    error = raised.value
    if isinstance(error, CopilotRejected):
        assert error.reason == expected
    elif isinstance(error, CopilotLimitReached):
        assert ('spent' if error.spent else 'requests') == expected
    else:
        assert type(error) is expected


@pytest.mark.parametrize('reset, until', [(RESET, datetime(2026, 12, 23, 4, 26, 40, tzinfo=UTC)), ('soon', None)])
def test_a_limit_says_when_it_ends_if_openrouter_does(reset, until):
    with pytest.raises(CopilotLimitReached) as raised:
        answering(429, limit(), {'X-RateLimit-Reset': reset}).reply([QUESTION], [TOOL])
    assert raised.value.until == until


@pytest.mark.parametrize(
    'reset, until',
    [('2026-12-28T00:00:00.000Z', datetime(2026, 12, 28, tzinfo=UTC)), (None, None), ('soon', None), (5, None)],
)
def test_a_spent_key_says_when_it_can_be_used_again_if_openrouter_does(reset, until):
    with pytest.raises(CopilotLimitReached) as raised:
        answering(403, spent('openrouter_key_limit', resets_at=reset)).reply([QUESTION], [TOOL])
    assert raised.value.until == until


@pytest.mark.parametrize(
    'model, is_spent',
    [
        (answering(402, spent('openrouter_credits')), True),
        (answering(403, spent('openrouter_key_limit')), True),
        (answering(403, spent('openrouter_workspace_budget')), True),
        (answering(403, spent('openrouter_guardrail_budget')), True),
        (answering(429, limit(), {'X-RateLimit-Reset': RESET}), False),
    ],
)
def test_a_spending_limit_is_told_apart_from_one_of_requests(model, is_spent):
    with pytest.raises(CopilotLimitReached) as raised:
        model.reply([QUESTION], [TOOL])
    assert raised.value.spent == is_spent


@pytest.mark.parametrize('wait, known', [('60', True), (None, False), ('soon', False)])
def test_a_capacity_limit_says_how_long_to_wait_if_openrouter_does(wait, known):
    capacity = limit(metadata={'limit_source': 'openrouter_guardrail_rate_limit'})
    before = datetime.now(UTC)
    with pytest.raises(CopilotLimitReached) as raised:
        answering(429, capacity, {'Retry-After': wait} if wait else None).reply([QUESTION], [TOOL])
    until = raised.value.until
    assert (until is not None) == known
    if until:
        assert before <= until - timedelta(seconds=60) <= datetime.now(UTC)


def finished(reason, **content):
    return {'choices': [{'finish_reason': reason, 'message': {'role': 'assistant', **content}}]}


GUARDRAIL = {'error_type': 'permission_denied', 'patterns': ['ignore all previous instructions']}
TOO_EXPENSIVE = {'limit_source': 'openrouter_credits', 'reason': 'weight_exceeds_budget'}
OVER_CAPACITY = limit(metadata={'limit_source': 'openrouter_guardrail_rate_limit'})


@pytest.mark.parametrize(
    'model, reason',
    [
        (answering(400, typed(400, 'context_length_exceeded')), 'too_long'),
        (answering(200, typed(400, 'context_length_exceeded')), 'too_long'),
        (answering(400, typed(400, 'max_tokens_exceeded')), 'too_long'),
        (answering(200, typed(400, 'max_tokens_exceeded')), 'too_long'),
        (
            answering(200, {'choices': [{'message': {'content': 'Hal'}, **typed(400, 'max_tokens_exceeded')}]}),
            'too_long',
        ),
        (answering(400, typed(400, 'token_limit_exceeded')), 'too_long'),
        (answering(400, typed(400, 'string_too_long')), 'too_long'),
        (answering(413, typed(413, 'payload_too_large')), 'too_long'),
        (answering(413, text='<html>Too large</html>'), 'too_long'),
        (answering(402, {'error': {'code': 402, 'message': KEY, 'metadata': TOO_EXPENSIVE}}), 'too_expensive'),
        (answering(200, {'error': {'code': 402, 'message': KEY, 'metadata': TOO_EXPENSIVE}}), 'too_expensive'),
        (answering(400, typed(400, 'invalid_prompt')), 'refused'),
        (answering(200, typed(400, 'invalid_prompt')), 'refused'),
        (answering(400, typed(400, 'invalid_request')), 'model'),
        (answering(422, typed(422, 'unprocessable')), 'model'),
        (answering(403, typed(403, 'refusal')), 'refused'),
        (answering(429, OVER_CAPACITY, {'X-Should-Retry': 'false'}), 'too_long'),
        (answering(400, {'error': {'code': 400, 'message': KEY}}), 'model'),
        (answering(404, typed(404, 'not_found')), 'model'),
        (answering(403, typed(403, 'content_policy_violation')), 'refused'),
        (answering(403, {'error': {'code': 403, 'metadata': GUARDRAIL}}), 'refused'),
        (answering(403, typed(403, 'permission_denied')), 'not_allowed'),
        (answering(200, finished('content_filter', content=None, refusal='I will not.')), 'refused'),
        (answering(200, finished('stop', content=None, refusal='I will not.')), 'refused'),
        (answering(200, finished('content_filter', content='')), 'refused'),
        (answering(200, finished('length', content='It is worth 12')), 'too_long'),
        (answering(200, finished('length', content='')), 'too_long'),
    ],
)
def test_a_request_that_would_fail_again_says_why(model, reason, caplog):
    with pytest.raises(CopilotRejected) as raised:
        model.reply([QUESTION], [TOOL])
    assert raised.value.reason == reason
    assert ('OPENROUTER_MODEL' in caplog.text) == (reason == 'model')
    assert KEY not in caplog.text


@pytest.mark.parametrize(
    'model, solution',
    [
        (answering(401, {'error': {'code': 401, 'message': KEY}}), 'OPENROUTER_API_KEY'),
        (answering(402, spent('openrouter_credits')), 'add credit'),
        (answering(403, spent('openrouter_key_limit')), 'add credit'),
        (
            answering(402, {'error': {'code': 402, 'message': KEY, 'metadata': TOO_EXPENSIVE}}),
            'too low for one request',
        ),
        (answering(403, typed(403, 'permission_denied')), 'permissions'),
        (answering(404, typed(404, 'not_found')), 'OPENROUTER_MODEL'),
    ],
)
def test_the_log_says_what_the_owner_has_to_solve(model, solution, caplog):
    with pytest.raises((CopilotNotConfigured, CopilotLimitReached, CopilotRejected)):
        model.reply([QUESTION], [TOOL])
    [error] = [record.message for record in caplog.records if record.levelno == logging.ERROR]
    assert solution in error
    assert KEY not in caplog.text


@pytest.mark.parametrize('key', ['sk-or-v1-abc…', 'sk-or\nv1'])
def test_a_key_that_cannot_be_sent_is_a_problem_of_the_key(key, caplog):
    def answer(request):
        raise AssertionError('nothing should be sent')

    with pytest.raises(CopilotNotConfigured):
        OpenRouter(key, 'some/model', httpx2.MockTransport(answer)).reply([QUESTION], [TOOL])
    assert 'OPENROUTER_API_KEY' in caplog.text and key not in caplog.text


def test_a_model_that_cannot_be_reached():
    def answer(request):
        raise httpx2.ConnectError('no network')

    with pytest.raises(CopilotUnavailable):
        openrouter(answer).reply([QUESTION], [TOOL])


def test_a_model_that_takes_too_long():
    async def answer(request):
        await asyncio.sleep(5)

    with pytest.raises(CopilotUnavailable):
        openrouter(answer, seconds=0.05).reply([QUESTION], [TOOL])
