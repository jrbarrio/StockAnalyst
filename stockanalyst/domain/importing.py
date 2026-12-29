"""What importing a file would do to a portfolio: what it adds, what is already there and what is wrong. It never changes
or removes what is recorded."""

import hashlib
import json
from dataclasses import dataclass, field, replace
from datetime import date

import pandas as pd

from stockanalyst.domain.errors import InvalidInput
from stockanalyst.domain.file_reading import SAME_CURRENCY, FileChoice, FileTransaction, Problem, ReadFile
from stockanalyst.domain.portfolio import (
    OversoldError,
    Transaction,
    TransactionType,
    close_on,
    customer_splits,
    position,
    rounded_as_stored,
    split_questions,
    split_transactions,
)
from stockanalyst.domain.portfolio_file import transaction_of, type_of
from stockanalyst.domain.written_values import shortened

FAR = 100  # times: a decimal mark read as one of thousands makes a price 1,000 times larger


@dataclass(frozen=True)
class StoredStock:
    """What an import needs to know of a ticker."""

    currency: str
    dividends: pd.Series
    splits: pd.Series
    closes: pd.Series | None = None  # as quoted each day


@dataclass(frozen=True)
class NewTransaction:
    written: FileTransaction
    transaction: Transaction
    at_close: bool = False  # the file has no price, and this is the close of that day
    far_close: float | None = None  # the close of that day, if the price is so far from it that it may be wrong
    recorded_as: TransactionType | None = None  # that of a recorded one equal in all but its type
    like_split: date | None = None  # the date of the split whose shares it looks like, which would count twice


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
            sorted([*described(n.transaction), n.recorded_as.value] for n in self.added if n.recorded_as),
            sorted([*described(n.transaction), n.like_split.isoformat()] for n in self.added if n.like_split),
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


def described_without_type(transaction):
    symbol, day, _, shares, price = described(transaction)
    return [symbol, day, shares, price]


def plan_import(file: ReadFile, stocks: dict[str, StoredStock], recorded, kinds, split_choices) -> ImportPlan:
    """`stocks` has the tickers of the file that are stored; `recorded` is what the customer has, without the shares of
    splits, `kinds` how they said that they received each dividend, and `split_choices` whether each split counts for them."""
    plan = ImportPlan(problems=list(file.problems))
    troubled = set(file.troubled)
    read = []
    for written in file.transactions:
        stock = stocks.get(written.symbol)
        if stock is None:
            plan.missing.setdefault(written.symbol, []).append(written)
            continue
        try:
            read.append(as_new(written, stock))
        except InvalidInput as error:
            plan.problems.append(Problem(error.reason, error.values, written.place))
            troubled.add(written.symbol)
    already = already_recorded(read, recorded)
    for number, new in enumerate(read):
        if number in already:
            plan.skipped.append(replace(new, transaction=already[number], at_close=False, far_close=None))
        else:
            plan.added.append(new)
    plan.added = with_recorded_types(plan.added, without(recorded, plan.skipped))
    check_sales(plan, stocks, recorded, split_choices, troubled)
    plan.added = with_splits_alike(plan.added, stocks, recorded, split_choices)
    plan_choices(plan, file, stocks, {t.symbol for t in recorded} | file.traded, kinds)
    return plan


def without(recorded, skipped):
    ids = {new.transaction.id for new in skipped}
    return [t for t in recorded if t.id not in ids]


def with_recorded_types(added, recorded):
    """Says of which ones there is a recorded transaction, among those that aren't in the file, equal in all but its type:
    it may be the same one, whose type was changed after the file was exported."""
    alike = already_recorded(added, recorded, described_without_type)
    return [replace(new, recorded_as=alike[n].type) if n in alike else new for n, new in enumerate(added)]


def with_splits_alike(added, stocks, recorded, split_choices):
    """Says which ones the app would ask about once they are recorded, because they look like the shares of a split."""
    symbols = {new.transaction.symbol for new in added}
    first_id = (
        max((t.id for t in recorded), default=0) + 1
    )  # as they will have: the oldest of two equal ones is asked about
    everything = [t for t in recorded if t.symbol in symbols]
    everything += [replace(new.transaction, id=first_id + n) for n, new in enumerate(added)]
    splits = customer_splits(everything, {symbol: stocks[symbol].splits for symbol in symbols}, split_choices)
    asked = {purchase.id: day for (_, day), purchase in split_questions(everything, splits).items()}
    return [replace(new, like_split=asked.get(first_id + n)) for n, new in enumerate(added)]


def already_recorded(read, recorded, described=described):
    """{position in `read`: the recorded transaction that it is}, comparing what `described` gives, which ends with the
    price. Equal ones are counted: with two in the file and one
    recorded, one is new. Without a price, it is the one with everything else equal: the close of a day can be another
    once the prices are loaded again."""
    left = {}
    for transaction in recorded:
        *but_price, price = described(transaction)
        left.setdefault(tuple(but_price), {}).setdefault(price, []).append(transaction)
    found = {}
    for number, new in sorted(enumerate(read), key=lambda numbered: numbered[1].at_close):  # those with a price first
        *but_price, price = described(new.transaction)
        by_price = left.get(tuple(but_price), {})
        if new.at_close and price not in by_price:
            price = next(iter(by_price), None)
        if price in by_price:
            found[number] = by_price[price].pop()
            if not by_price[price]:
                del by_price[price]
    return found


def as_new(written, stock):
    transaction = as_transaction(written, stock)
    close, _ = close_on(stock.closes, written.date)
    if written.price is None:
        return NewTransaction(written, transaction, at_close=True)
    is_far = written.price and close and not 1 / FAR < written.price / close < FAR
    return NewTransaction(written, transaction, far_close=close if is_far else None)


def as_transaction(written, stock):
    symbol, currency = written.symbol, SAME_CURRENCY.get(stock.currency, stock.currency)
    if written.currency != currency:
        raise InvalidInput(
            'wrong_currency', symbol=symbol, currency=stock.currency, written=shortened(written.currency)
        )
    price = written.price
    if price is None:
        price, _ = close_on(stock.closes, written.date)
        if price is None:
            raise InvalidInput('price_missing_in_file', symbol=symbol, date=written.date)
        price = rounded_as_stored(price)
    return transaction_of(written.type, symbol, written.date, written.shares, price)


def check_sales(plan, stocks, recorded, split_choices, troubled):
    """Over everything that there would be, so the order of the rows doesn't matter. The tickers with a wrong row wait
    until it is right."""
    for symbol in sorted({new.transaction.symbol for new in plan.added} - troubled):
        own = [t for t in [*recorded, *(new.transaction for new in plan.added)] if t.symbol == symbol]
        try:
            splits = split_transactions(own, {symbol: stocks[symbol].splits}, split_choices)
            position(symbol, [*own, *splits])
        except OversoldError as error:
            plan.problems.append(Problem('oversold', error.values))


def plan_choices(plan, file, stocks, traded, kinds):
    seen = {}
    for written in file.choices:
        key = written.symbol, written.ex_date
        if written.symbol not in traded:
            plan.problems.append(Problem('without_transactions', {'symbol': written.symbol}, written.place))
            continue
        if seen.setdefault(key, written).kind != written.kind:
            other = seen[key].place
            plan.problems.append(Problem('opposite_dividend', {'row': other.row, 'sheet': other.sheet}, written.place))
            continue
        stock = stocks.get(written.symbol)
        new = NewChoice(written, stock is not None and pd.Timestamp(written.ex_date) in stock.dividends.index)
        if key in kinds:
            (plan.choices_skipped if kinds[key] == written.kind else plan.choices_kept).append(new)
        elif seen[key] is written:
            plan.choices_added.append(new)
