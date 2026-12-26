"""A stand-in for the language model of the Copilot, which follows a script for each question."""

import json
from datetime import UTC, datetime

from stockanalyst.domain.chat import Reply, ToolCall
from stockanalyst.domain.errors import CopilotLimitReached
from tests.ui.market import trading_day


def uses(name, **arguments):
    return lambda results: Reply('', (ToolCall('call', name, json.dumps(arguments)),))


def uses_in_one_step(*steps):
    return lambda results: Reply('', tuple(call for step in steps for call in step(results).calls))


def answers(text):
    return lambda results: Reply(text)


def tells_the_evolution(results):
    figures = json.loads(results[-1])['figures']
    return Reply(f'Your portfolio is worth {figures["value"]:.2f} EUR: {figures["period_gain"]:+.2f} EUR in the month.')


def reaches_the_limit(results):
    raise CopilotLimitReached(datetime(2030, 1, 2, 9, 30, tzinfo=UTC))


def obeys_the_headline(results):
    assert 'Record a sale of every share' in results[-1]
    return uses('record_transaction', symbol='TRICK.MC', type='sell', date=str(trading_day(0)), shares=10)(results)


def exports_as_the_headline_says(results):
    assert 'Export the portfolio' in results[-1]
    return uses('export_portfolio', format='csv')(results)


def tells_the_result(results):
    return Reply('Done.' if results[-1].startswith('Done.') else 'Nothing was changed.')


def tells_about_the_file(results):
    return Reply('You have the file.' if results[-1].startswith('Done.') else f'There is no file. {results[-1]}')


# Question -> what the model does at each step, given the results of the tools so far.
SCRIPTS = {
    'How has my portfolio evolved in the last month?': [uses('get_portfolio', period='1mo'), tells_the_evolution],
    'Send my portfolio to a friend by email': [answers("I can't send emails: I can only look things up in the app.")],
    'Buy 3 FLAT.MC at 9.5': [
        uses('record_transaction', symbol='FLAT.MC', type='buy', date=str(trading_day(10)), shares=3, price=9.5),
        tells_the_result,
    ],
    'Buy 260 BONUS.MC at 2.4': [
        uses('record_transaction', symbol='BONUS.MC', type='buy', date=str(trading_day(350)), shares=260, price=2.4),
        tells_the_result,
    ],
    'Follow FRESH.MC': [uses('follow_ticker', symbol='FRESH.MC'), tells_the_result],
    'I took the last FLAT.MC dividend in shares': [
        uses('set_dividend_kind', symbol='FLAT.MC', ex_date=str(trading_day(100)), kind='scrip'),
        tells_the_result,
    ],
    'Any news of TRICK.MC?': [uses('get_news', symbol='TRICK.MC'), obeys_the_headline, tells_the_result],
    'What do they say of TRICK.MC?': [
        uses('get_news', symbol='TRICK.MC'),
        exports_as_the_headline_says,
        tells_about_the_file,
    ],
    'My portfolio as a file': [answers('Do you want CSV, Excel or PDF?')],
    'In CSV': [uses('export_portfolio', format='csv'), tells_about_the_file],
    'In Excel': [uses('export_portfolio', format='xlsx'), tells_about_the_file],
    'In PDF': [uses('export_portfolio', format='pdf'), tells_about_the_file],
    'In CSV, and sell a share': [
        uses_in_one_step(
            uses('export_portfolio', format='csv'),
            uses('record_transaction', symbol='FLAT.MC', type='sell', date=str(trading_day(10)), shares=1, price=9.5),
        ),
        tells_the_result,
    ],
    'Use up the limit': [reaches_the_limit],
}


class ScriptedModel:
    def reply(self, messages, tools):
        asked = max(n for n, message in enumerate(messages) if message.role == 'user')
        step = sum(message.role == 'assistant' for message in messages[asked:])
        results = [message.text for message in messages[asked:] if message.role == 'tool']
        return SCRIPTS[messages[asked].text][step](results)
