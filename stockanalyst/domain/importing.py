"""What importing a file would do to a portfolio: what it adds, what is already there and what is wrong. It never changes
or removes what is recorded."""

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field

import pandas as pd

from stockanalyst.domain.errors import InvalidInput
from stockanalyst.domain.file_reading import SAME_CURRENCY, FileChoice, FileTransaction, Problem, ReadFile
from stockanalyst.domain.portfolio import (
    OversoldError,
    Transaction,
    close_on,
    position,
    rounded_as_stored,
    split_transactions,
)
from stockanalyst.domain.portfolio_file import transaction_of, type_of
from stockanalyst.domain.written_values import quoted


@dataclass(frozen=True)
class StoredStock:
    """What an import needs to know of a ticker."""

    currency: str
    dividends: pd.Series
    splits: pd.Series
    closes: pd.Series | None = None  # as quoted each day; only needed for transactions without a price


@dataclass(frozen=True)
class NewTransaction:
    written: FileTransaction
    transaction: Transaction

    @property
    def at_close(self):
        """Whether the file has no price, and this is the close of that day."""
        return self.written.price is None


@dataclass(frozen=True)
class NewChoice:
    written: FileChoice
    has_dividend: bool  # without one on its date, it changes nothing


@dataclass
class ImportPlan:
    problems: list[Problem] = field(default_factory=list)
    missing: dict[str, list[FileTransaction]] = field(default_factory=dict)  # by ticker, those that aren't stored
    added: list[NewTransaction] = field(default_factory=list)
    skipped: list[NewTransaction] = field(default_factory=list)  # already recorded
    choices_added: list[NewChoice] = field(default_factory=list)
    choices_skipped: list[NewChoice] = field(default_factory=list)
    choices_kept: list[NewChoice] = field(default_factory=list)  # recorded otherwise, and that is what stays

    @property
    def ready(self):
        """Whether there is something to record and nothing against it."""
        return not self.problems and not self.missing and bool(self.added or self.choices_added)

    @property
    def symbols(self):
        """The tickers of what would be recorded."""
        return sorted({n.transaction.symbol for n in self.added} | {n.written.symbol for n in self.choices_added})

    @property
    def fingerprint(self):
        """The same for two plans only if the customer would be told the same."""
        shown = [
            *([sorted(described(n.transaction) for n in listed)] for listed in (self.added, self.skipped)),
            *(
                sorted([n.written.symbol, n.written.ex_date.isoformat(), n.written.kind] for n in listed)
                for listed in (self.choices_added, self.choices_skipped, self.choices_kept)
            ),
        ]
        return hashlib.sha256(json.dumps(shown).encode()).hexdigest()


def described(transaction):
    return [
        transaction.symbol,
        transaction.trade_date.isoformat(),
        type_of(transaction).value,
        rounded_as_stored(transaction.shares),
        rounded_as_stored(transaction.price),
    ]


def plan_import(file: ReadFile, stocks: dict[str, StoredStock], recorded, kinds) -> ImportPlan:
    """`stocks` has the tickers of the file that are stored; `recorded` is what the customer has, without the shares of
    splits, and `kinds` how they said that they received each dividend."""
    plan = ImportPlan(problems=list(file.problems))
    troubled = set(file.troubled)
    unmatched = Counter(tuple(described(t)) for t in recorded)
    for written in file.transactions:
        stock = stocks.get(written.symbol)
        if stock is None:
            plan.missing.setdefault(written.symbol, []).append(written)
            continue
        try:
            new = NewTransaction(written, as_transaction(written, stock))
        except InvalidInput as error:
            plan.problems.append(Problem(str(error), written.place))
            troubled.add(written.symbol)
            continue
        # Equal ones are counted: with two in the file and one recorded, one is added.
        same = tuple(described(new.transaction))
        if unmatched[same]:
            unmatched[same] -= 1
            plan.skipped.append(new)
        else:
            plan.added.append(new)
    check_sales(plan, stocks, recorded, troubled)
    plan_choices(plan, file, stocks, {t.symbol for t in recorded} | file.traded, kinds)
    return plan


def as_transaction(written, stock):
    symbol, currency = written.symbol, SAME_CURRENCY.get(stock.currency, stock.currency)
    if written.currency != currency:
        raise InvalidInput(f'{symbol} is quoted in {stock.currency}, not in {quoted(written.currency)}')
    price = written.price
    if price is None:
        price, _ = close_on(stock.closes, written.date)
        if price is None:
            raise InvalidInput(f'there is no {symbol} price on or before {written.date}; write the price you paid')
        price = rounded_as_stored(price)
    return transaction_of(written.type, symbol, written.date, written.shares, price)


def check_sales(plan, stocks, recorded, troubled):
    """Over everything that there would be, so the order of the rows doesn't matter. The tickers with a wrong row wait
    until it is right."""
    for symbol in sorted({new.transaction.symbol for new in plan.added} - troubled):
        own = [t for t in [*recorded, *(new.transaction for new in plan.added)] if t.symbol == symbol]
        try:
            position(symbol, [*own, *split_transactions(own, {symbol: stocks[symbol].splits})])
        except OversoldError as error:
            plan.problems.append(Problem(str(error)))


def plan_choices(plan, file, stocks, traded, kinds):
    seen = {}
    for written in file.choices:
        key = written.symbol, written.ex_date
        if written.symbol not in traded:
            problem = f'there are no transactions of {written.symbol}, in the file or recorded'
            plan.problems.append(Problem(problem, written.place))
            continue
        if seen.setdefault(key, written).kind != written.kind:
            plan.problems.append(Problem(f'{seen[key].place} says the opposite of this dividend', written.place))
            continue
        stock = stocks.get(written.symbol)
        new = NewChoice(written, stock is not None and pd.Timestamp(written.ex_date) in stock.dividends.index)
        if key in kinds:
            (plan.choices_skipped if kinds[key] == written.kind else plan.choices_kept).append(new)
        elif seen[key] is written:
            plan.choices_added.append(new)
