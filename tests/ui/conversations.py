"""A stand-in for the language model of the Copilot, which follows a script for each question."""

import json
from datetime import UTC, datetime

from stockanalyst.domain.chat import Reply, ToolCall
from stockanalyst.domain.errors import CopilotLimitReached


def uses(name, **arguments):
    return lambda results: Reply('', (ToolCall('call', name, json.dumps(arguments)),))


def answers(text):
    return lambda results: Reply(text)


def tells_the_evolution(results):
    figures = json.loads(results[-1])['figures']
    return Reply(f'Your portfolio is worth {figures["value"]:.2f} EUR: {figures["period_gain"]:+.2f} EUR in the month.')


def reaches_the_limit(results):
    raise CopilotLimitReached(datetime(2030, 1, 2, 9, 30, tzinfo=UTC))


# Question -> what the model does at each step, given the results of the tools so far.
SCRIPTS = {
    'How has my portfolio evolved in the last month?': [uses('get_portfolio', period='1mo'), tells_the_evolution],
    'Send my portfolio to a friend by email': [answers("I can't send emails: I can only look things up in the app.")],
    'Use up the limit': [reaches_the_limit],
}


class ScriptedModel:
    def reply(self, messages, tools):
        asked = max(n for n, message in enumerate(messages) if message.role == 'user')
        step = sum(message.role == 'assistant' for message in messages[asked:])
        results = [message.text for message in messages[asked:] if message.role == 'tool']
        return SCRIPTS[messages[asked].text][step](results)
