"""The Copilot's tools. Each model describes a tool to the language model, checks the arguments that it writes, and gives
the client the type of the result. The client uses the tools: here they are only described and checked."""

import json
import re
from datetime import date
from typing import Annotated, Any, ClassVar, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from stockanalyst.adapters.api.schemas import DividendKind, ExportFormat, Model, Period, RecordedType, rounded_as_stored
from stockanalyst.domain.chat import Tool
from stockanalyst.domain.models import Frequency, Statement
from stockanalyst.domain.portfolio import EARLIEST_TRADE_DATE

# Stricter than the symbols of the pages: the client puts it in an address, where '..' would lead to another operation.
CopilotSymbol = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        max_length=30,
        pattern=r'^[A-Za-z0-9.=^&-]*[A-Za-z0-9][A-Za-z0-9.=^&-]*$',
    ),
    Field(description='Yahoo Finance symbol, such as AAPL or TEF.MC'),
]
OnlySymbol = Annotated[CopilotSymbol | None, Field(description='Only this ticker. Leave it out for all of them')]
ChartPeriod = Annotated[Period, Field(description='How far back: 1mo is the last month, ytd since 1 January')]
Day = Annotated[date, Field(strict=True, description='YYYY-MM-DD')]
# At least 1 in the last decimal that is stored, so that it isn't rounded to 0.
Shares = Annotated[float, Field(allow_inf_nan=False, ge=1e-8, le=1e12), AfterValidator(rounded_as_stored)]
Price = Annotated[float, Field(allow_inf_nan=False, ge=0, le=1e12), AfterValidator(rounded_as_stored)]
LONGEST_ARGUMENTS = 4000


class Use(BaseModel):
    """The use of a tool. The docstring of each one is its description for the language model."""

    model_config = ConfigDict(extra='forbid')
    changes_data: ClassVar[bool] = False


class GetPortfolio(Use):
    """The customer's portfolio: value, gains, returns and dividends in the period and in all, each holding, and how the
    value has evolved."""

    tool: Literal['get_portfolio'] = 'get_portfolio'
    period: ChartPeriod


class ListTransactions(Use):
    """The customer's recorded purchases, sales, scrip dividends and splits, oldest first. `type` is what each one counts
    as and `recorded_type` what the customer recorded: a buy that counts as scrip was recognized as the shares of a
    dividend. `counted` is false for a split that the customer chose not to count: its `shares` are 0, and
    `shares_left_out` what it would add. `looks_recorded_by` is a purchase that may be the same shares that the split
    added, and then they count twice: only the customer knows, and they answer in Transactions, in My portfolio."""

    tool: Literal['list_transactions'] = 'list_transactions'
    symbol: OnlySymbol = None


class GetDividends(Use):
    """The dividends the customer has already received: totals, by year, and each payment with its ex-dividend date and whether
    it was received in cash or as shares (scrip)."""

    tool: Literal['get_dividends'] = 'get_dividends'
    symbol: OnlySymbol = None


class GetExpectedDividends(Use):
    """The dividends the customer's stocks are expected to pay until December of next year."""

    tool: Literal['get_expected_dividends'] = 'get_expected_dividends'
    group_by: Literal['month', 'year'] = 'month'


class GetAlerts(Use):
    """How well the followed tickers meet the criteria for undervalued stocks with continuous dividends, best first.
    `verdict` is all_met, timing_pending (the fundamentals are met, but not enough timing signals) or not_met. Each
    criterion has a `key`: yield (above its 5-year average), payout (its ratio under `most`), dividends (paid from
    `first_year` to `last_year` without a gap or a cut), pe (trailing P/E under `most`), rsi (rising from a low under 30),
    bollinger (price near or below the lower band), sma200 (price near a rising 200-day average) and ema (the 12-day
    average above the 26-day one). `met` is null if there isn't enough data, and `values` has what was compared."""

    tool: Literal['get_alerts'] = 'get_alerts'
    symbol: OnlySymbol = None


class ListFollowedTickers(Use):
    """The tickers the customer follows, with their names, and whether they own shares of each."""

    tool: Literal['list_followed_tickers'] = 'list_followed_tickers'


class GetTicker(Use):
    """A followed ticker at a glance: company, price, ratios, statistics, trend, next dividend and shares owned."""

    tool: Literal['get_ticker'] = 'get_ticker'
    symbol: CopilotSymbol


class GetPrices(Use):
    """Past prices of a followed ticker, and its change, high and low in the period."""

    tool: Literal['get_prices'] = 'get_prices'
    symbol: CopilotSymbol
    period: ChartPeriod


class GetTechnicalAnalysis(Use):
    """Technical analysis of a followed ticker: trend, signals, 12-month target, and risk figures such as volatility.
    `ema_signal` compares the averages of 12 and 26 days, and `ema_cross_days` and `ma_cross_days` are the trading days
    since the averages of 12 and 26 days, and of 50 and 200, last crossed. `bb_position` is where the price is in the
    Bollinger bands. `key_risk` is death_cross (the average of 50 days fell below that of 200), below_averages, overbought
    or without_direction (a weak ADX). `catalyst` is what would improve the trend, golden_cross_ahead (the average of 50
    days rising above that of 200) or above_sma50 (a close above it), or golden_cross, one that supports it already.
    `screen` has the criteria that get_alerts explains."""

    tool: Literal['get_technical_analysis'] = 'get_technical_analysis'
    symbol: CopilotSymbol


class GetIndicators(Use):
    """Past values of the technical indicators of a followed ticker: averages, Bollinger bands, RSI and ADX."""

    tool: Literal['get_indicators'] = 'get_indicators'
    symbol: CopilotSymbol
    period: ChartPeriod


class GetStatement(Use):
    """A financial statement of a followed ticker, with its latest periods."""

    tool: Literal['get_statement'] = 'get_statement'
    symbol: CopilotSymbol
    statement: Statement
    frequency: Frequency


class GetTickerDividends(Use):
    """The dividends per share a followed ticker has paid, its next one, payout ratio, average yield and splits. For
    what the customer has received, use get_dividends."""

    tool: Literal['get_ticker_dividends'] = 'get_ticker_dividends'
    symbol: CopilotSymbol


class GetAnalysts(Use):
    """What analysts recommend for a followed ticker, and their target prices."""

    tool: Literal['get_analysts'] = 'get_analysts'
    symbol: CopilotSymbol


class GetHolders(Use):
    """The major and institutional shareholders of a followed ticker."""

    tool: Literal['get_holders'] = 'get_holders'
    symbol: CopilotSymbol


class GetNews(Use):
    """The latest headlines about a followed ticker."""

    tool: Literal['get_news'] = 'get_news'
    symbol: CopilotSymbol


class RecordTransaction(Use):
    """Record a purchase, a sale or a scrip dividend of the customer. The app shows it to them and records it only if
    they confirm. If you don't know the ticker or the number of shares, ask first."""

    changes_data = True
    tool: Literal['record_transaction'] = 'record_transaction'
    symbol: CopilotSymbol
    type: Annotated[
        RecordedType,
        Field(description='company_equity: bought through a company plan. scrip: shares received as a dividend'),
    ]
    date: Annotated[Day, Field(ge=EARLIEST_TRADE_DATE)]
    shares: Shares
    price: Annotated[
        Price | None,
        Field(description="Per share, in the ticker's currency. Leave it out to use the closing price of that day"),
    ] = None


class FollowTicker(Use):
    """Follow a ticker, to see its details. The app asks the customer to confirm it."""

    changes_data = True
    tool: Literal['follow_ticker'] = 'follow_ticker'
    symbol: CopilotSymbol


class SetDividendKind(Use):
    """Set whether the customer received a dividend payment in cash or as shares (scrip). Get the ex-dividend date with
    get_dividends. The app asks the customer to confirm it."""

    changes_data = True
    tool: Literal['set_dividend_kind'] = 'set_dividend_kind'
    symbol: CopilotSymbol
    ex_date: Day
    kind: DividendKind


class ExportPortfolio(Use):
    """Give the customer their portfolio as a file to download. It always has the whole portfolio: it can't be of one
    ticker, some dates or some columns. If they haven't said the format, ask first: don't choose it. The app shows them
    a card, and the file is downloaded only if they press its button. You never see the file."""

    tool: Literal['export_portfolio'] = 'export_portfolio'
    format: Annotated[
        ExportFormat,
        Field(
            description='csv and xlsx (Excel): transactions and marked dividends, which can be imported again; xlsx also '
            'has the holdings and charts. pdf: a report to read, which cannot be imported'
        ),
    ]


ToolUse = Annotated[
    GetPortfolio
    | ListTransactions
    | GetDividends
    | GetExpectedDividends
    | GetAlerts
    | ListFollowedTickers
    | GetTicker
    | GetPrices
    | GetTechnicalAnalysis
    | GetIndicators
    | GetStatement
    | GetTickerDividends
    | GetAnalysts
    | GetHolders
    | GetNews
    | RecordTransaction
    | FollowTicker
    | SetDividendKind
    | ExportPortfolio,
    Field(discriminator='tool'),
]
USES: dict[str, type[Use]] = {use.model_fields['tool'].default: use for use in Use.__subclasses__()}


class CheckedCall(Model):
    """A tool that the language model wants to use: with `use`, or with the `problem` it has."""

    id: str
    name: str  # this and the arguments, to send them back in the conversation
    arguments: str
    use: ToolUse | None
    problem: str | None


def described(name, use):
    schema = use.model_json_schema()
    definitions = {f'#/$defs/{title}': rules for title, rules in schema.get('$defs', {}).items()}
    parameters: dict[str, Any] = {
        'type': 'object',
        # Without references, which not every model follows.
        'properties': {
            field: definitions.get(rules.get('$ref'), rules)
            for field, rules in schema['properties'].items()
            if field != 'tool'
        },
        'required': schema.get('required', []),
        'additionalProperties': False,
    }
    return Tool(name, ' '.join(use.__doc__.split()), parameters)


TOOLS = [described(name, use) for name, use in USES.items()]


def checked(call):
    arguments = call.arguments
    use, problem = None, None
    if call.name not in USES:
        problem = 'There is no such tool.'
    elif not is_object(arguments):
        problem = 'The arguments are not a JSON object.'
    else:
        try:
            use = USES[call.name].model_validate_json(arguments)
        except ValidationError as error:
            problem = explained(error)
    # What isn't well formed can't be sent back: some models reject the whole conversation.
    name = re.sub(r'[^\w-]', '_', call.name, flags=re.ASCII)[:64] or 'unknown'
    sent_back = arguments if is_object(arguments) else '{}'
    return CheckedCall.model_validate(
        {'id': call.id, 'name': name, 'arguments': sent_back, 'use': use, 'problem': problem}
    )


def is_object(text):
    try:
        return len(text) <= LONGEST_ARGUMENTS and isinstance(json.loads(text, parse_constant=not_json), dict)
    except ValueError, RecursionError:
        return False


def not_json(constant):
    raise ValueError(f'{constant} is not JSON')  # NaN and Infinity, which Python accepts


def explained(error):
    problems = (f'{".".join(map(str, p["loc"]))}: {p["msg"]}' for p in error.errors(include_input=False))
    return ('Wrong arguments. ' + '; '.join(problems))[:500]
