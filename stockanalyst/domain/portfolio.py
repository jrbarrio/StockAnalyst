"""Portfolio accounting: transactions, positions, dividends and the portfolio's value over time.

A customer's holdings come from their transactions (purchases and sales). Positions use the average-cost method:
a purchase raises the average cost, a sale realizes the difference between its price and the average cost.
Dividends are earned on the shares held at the close of the day before each ex-dividend date (gross, before
withholding tax). Only cash dividends count as dividends collected: a scrip dividend is received as new shares, which
count as holdings; the purchase that records them costs nothing (it is not money invested and has no cost). Values are converted to one base currency with daily exchange rates (the rate of the day, or the
last one known).

Market data (Yahoo Finance) is split-adjusted: prices and dividends before a split are divided by its ratio. The
customer records the shares they actually had, so historical prices and dividends are "unadjusted" before use. The
shares a split adds (or removes, in a reverse split) are not recorded by the customer: they are derived from the
splits as transactions of their own (see split_transactions).
"""

import math
from dataclasses import dataclass, field, replace
from datetime import date
from enum import StrEnum

import pandas as pd

from stockanalyst.domain.dates import calendar_years, timestamp
from stockanalyst.domain.errors import InvalidInput, Values
from stockanalyst.domain.prices import WEEKLY_PERIODS

BUY, SELL = 'buy', 'sell'
# How a dividend was received: in cash, or as new shares (scrip dividend). Cash dividends count as dividends
# collected; scrip dividends count as the shares received.
CASH, SCRIP = 'cash', 'scrip'
DIVIDEND_KINDS = (CASH, SCRIP)


class TransactionType(StrEnum):
    """What the customer records a transaction as."""

    BUY = 'buy'
    COMPANY_EQUITY = 'company_equity'
    SCRIP = 'scrip'
    SELL = 'sell'


# Quotes in minor units: currency code -> (major currency, factor). London prices are in pence ('GBp').
MINOR_UNITS = {'GBp': ('GBP', 0.01), 'GBX': ('GBP', 0.01), 'ZAc': ('ZAR', 0.01), 'ILA': ('ILS', 0.01)}


def fx_symbol(currency, base_currency):
    """Yahoo Finance symbol of the daily rate from `currency` to the base currency, e.g. 'USDEUR=X'.
    None if no conversion is needed."""
    major, _ = MINOR_UNITS.get(currency, (currency, 1.0))
    if not major or major == base_currency:
        return None
    return f'{major}{base_currency}=X'


# Transactions can be recorded from this date on.
EARLIEST_TRADE_DATE = date(2000, 1, 1)
LARGEST_QUANTITY = 1e12  # shares, or a price


def rounded_as_stored(quantity: float) -> float:
    return round(quantity, 8)


def check_transaction(side, shares, trade_date, price, today, company_equity=False, scrip_dividend=False):
    """The rules that a purchase or sale has to follow, whatever its ticker is; `price` is None if it isn't known yet.
    Raises InvalidInput."""
    if side not in (BUY, SELL):
        raise InvalidInput('unknown_type', written=side)
    if company_equity and side != BUY:
        raise InvalidInput('only_purchases_are_company_equity')
    if scrip_dividend and (side != BUY or company_equity):
        raise InvalidInput('scrip_is_received')
    if not shares > 0:
        raise InvalidInput('shares_missing')
    if trade_date > today:
        raise InvalidInput('date_in_the_future')
    if trade_date < EARLIEST_TRADE_DATE:
        raise InvalidInput('date_too_early', date=EARLIEST_TRADE_DATE)
    if price is not None and not price >= 0:
        raise InvalidInput('price_negative')
    if max(shares, price or 0) > LARGEST_QUANTITY:
        raise InvalidInput('number_too_large', most=LARGEST_QUANTITY)


@dataclass(frozen=True)
class Transaction:
    symbol: str
    trade_date: date
    side: str  # BUY or SELL
    shares: float  # > 0
    price: float  # per share, in the ticker's currency
    id: int | None = None
    company_equity: bool = False  # a purchase through a company equity plan (e.g. an employee stock purchase plan)
    scrip_dividend: bool = False  # shares received as a scrip dividend (free; `price` is what each was worth)
    split_ratio: float | None = None  # set on the shares a split added (BUY) or removed (SELL): derived, not stored

    @property
    def split(self):
        return self.split_ratio is not None

    @property
    def type(self) -> TransactionType:
        """As it was recorded, whatever it is recognized as afterwards (see scrip_purchases)."""
        if self.scrip_dividend:
            return TransactionType.SCRIP
        if self.company_equity:
            return TransactionType.COMPANY_EQUITY
        return TransactionType.SELL if self.side == SELL else TransactionType.BUY

    def with_type(self, type_: TransactionType):
        return replace(
            self,
            side=SELL if type_ is TransactionType.SELL else BUY,
            company_equity=type_ is TransactionType.COMPANY_EQUITY,
            scrip_dividend=type_ is TransactionType.SCRIP,
        )

    @property
    def signed_shares(self):
        return self.shares if self.side == BUY else -self.shares

    @property
    def amount(self):
        """Money paid (purchase) or received (sale), in the ticker's currency."""
        return self.shares * self.price


@dataclass(frozen=True)
class Recorded:
    """What a customer has recorded at some moment, to notice if it changes."""

    types: dict  # {transaction id: TransactionType}: nothing else of a transaction can change
    kinds: dict  # {(symbol, ex_date): kind}
    split_choices: dict  # {(symbol, split date): whether it counts}

    @classmethod
    def of(cls, transactions, kinds, split_choices):
        return cls({t.id: t.type for t in transactions}, kinds, split_choices)


def chronological(transactions):
    """Oldest first; on the same day splits come first (they apply to the shares held the day before), then
    purchases, then sales."""
    return sorted(transactions, key=lambda t: (t.trade_date, not t.split, t.side != BUY, t.id or 0))


@dataclass(frozen=True)
class Position:
    symbol: str
    shares: float = 0.0
    avg_cost: float | None = None  # average price paid per share still held, in the ticker's currency
    realized_gain: float = 0.0  # from sales, in the ticker's currency

    @property
    def cost_basis(self):
        return self.shares * self.avg_cost if self.shares and self.avg_cost is not None else 0.0


class OversoldError(ValueError):
    """A sale of more shares than held on its date."""

    def __init__(self, symbol, trade_date, sold, held):
        super().__init__(f'selling {sold:g} {symbol} on {trade_date} but only {held:g} held')
        self.symbol = symbol
        self.trade_date = trade_date
        self.sold = sold
        self.held = round(held, 8)  # adding fractions leaves others: 0.1 + 0.2 is 0.30000000000000004

    @property
    def values(self) -> Values:
        return {'symbol': self.symbol, 'date': self.trade_date, 'sold': self.sold, 'held': self.held}


def position(symbol, transactions):
    """The position in `symbol` after its transactions. Raises OversoldError if a sale exceeds the shares held."""
    shares, cost, realized = 0.0, 0.0, 0.0
    for t in chronological(t for t in transactions if t.symbol == symbol):
        if t.side == BUY:
            shares += t.shares
            cost += t.amount
        else:
            if t.split:  # a reverse split: fewer shares for the same cost
                shares = max(shares - t.shares, 0.0)
                if shares < 1e-9:
                    shares, cost = 0.0, 0.0
                continue
            if t.shares > shares + 1e-9:
                raise OversoldError(symbol, t.trade_date, t.shares, shares)
            avg = cost / shares
            realized += t.shares * (t.price - avg)
            cost -= t.shares * avg
            shares -= t.shares
            if shares < 1e-9:
                shares, cost = 0.0, 0.0
    return Position(symbol, shares, cost / shares if shares else None, realized)


def positions(transactions):
    """{symbol: Position} for every symbol with transactions."""
    return {s: position(s, transactions) for s in sorted({t.symbol for t in transactions})}


@dataclass(frozen=True)
class Split:
    """A split of shares that the customer held."""

    transaction: Transaction  # the shares that it adds or removes if it counts, at no cost
    choice: bool | None = None  # whether it counts, as the customer chose

    @property
    def key(self):
        return self.transaction.symbol, self.transaction.trade_date

    @property
    def counts(self):
        return self.choice is not False

    @property
    def adds(self):
        return self.transaction.side == BUY


def split_transactions(transactions, splits, choices=None):
    """The shares that the splits that count added to (or removed from) the customer's holdings, as transactions."""
    return [split.transaction for split in customer_splits(transactions, splits, choices) if split.counts]


def customer_splits(transactions, splits, choices=None) -> list[Split]:
    """The splits of the shares held, also those that don't count for the customer: `choices` is {(symbol, split date):
    whether it counts}, and only applies to those that add shares.

    `splits` is {symbol: split ratio by date}. A split multiplies the shares held at the end of the day before it
    (with earlier splits that count) by its ratio; when a whole number of shares was held, the result is rounded down to
    whole shares, as brokers pay any fraction in cash. The transactions are dated on the split day.
    """
    derived = []
    for symbol in sorted({t.symbol for t in transactions if not t.split}):
        ratios = splits.get(symbol)
        if ratios is None or ratios.empty:
            continue
        own = [t for t in transactions if t.symbol == symbol and not t.split]
        added = 0.0
        for when, ratio in sorted(ratios.items()):
            day = timestamp(when).date()
            if not ratio > 0 or ratio == 1:
                continue
            held = sum(t.signed_shares for t in own if t.trade_date < day) + added
            if held < 1e-9:
                continue
            after = held * ratio
            if abs(held - round(held)) < 1e-9:
                after = math.floor(after + 1e-9)
            delta = round(after - held, 8)
            if abs(delta) < 1e-9:
                continue
            shares = Transaction(symbol, day, BUY if delta > 0 else SELL, abs(delta), 0.0, split_ratio=float(ratio))
            split = Split(shares, (choices or {}).get((symbol, day)) if delta > 0 else None)
            derived.append(split)
            if split.counts:
                added += delta
    return derived


# A purchase looks like the shares of a split up to these days after it, with this difference in shares at most.
SPLIT_QUESTION_DAYS = 60
SPLIT_QUESTION_SHARES = 1


def split_questions(recorded, splits: list[Split]) -> dict:
    """{(symbol, split date): purchase} for the splits without a choice whose shares the customer may have recorded too."""
    adding = {}
    for split in sorted((s for s in splits if s.adds), key=lambda s: s.key):
        adding.setdefault(split.transaction.symbol, []).append(split)
    alike = {}
    for purchase in recorded:
        if purchase.type not in (TransactionType.BUY, TransactionType.SCRIP):
            continue
        before = [s for s in adding.get(purchase.symbol, []) if s.transaction.trade_date <= purchase.trade_date]
        if before and before[-1].choice is None and looks_like(purchase, before[-1].transaction):
            alike.setdefault(before[-1].key, []).append((before[-1].transaction.shares, purchase))
    return {
        key: min(found, key=lambda each: (round(abs(each[1].shares - each[0]), 8), each[1].trade_date, each[1].id))[1]
        for key, found in alike.items()
    }


def looks_like(purchase, split_shares):
    difference = round(abs(purchase.shares - split_shares.shares), 8)
    return (
        (purchase.trade_date - split_shares.trade_date).days <= SPLIT_QUESTION_DAYS
        and difference <= SPLIT_QUESTION_SHARES
        and difference < split_shares.shares / 2
    )


def in_base_currency(transactions, fx):
    """The transactions with prices converted to the base currency at each trade date's rate."""
    return [replace(t, price=t.price * rate_on(fx.get(t.symbol), t.trade_date)) for t in transactions]


def rate_on(fx, day):
    """Exchange rate of `day` (or the last one before it; the first one if there is none). None means 1 (no
    conversion needed); an empty series is an error, as the rate is needed but unknown."""
    if fx is None:
        return 1.0
    if fx.empty:
        raise ValueError('no exchange rates to convert with')
    known = fx[fx.index <= pd.Timestamp(day)]
    return float(known.iloc[-1] if not known.empty else fx.iloc[0])


def shares_held(transactions, index):
    """Shares of each symbol held at the end of each date in `index` (dates x symbols)."""
    held = {}
    for symbol in sorted({t.symbol for t in transactions}):
        own = [t for t in transactions if t.symbol == symbol]
        trades = pd.Series([t.signed_shares for t in own], index=[pd.Timestamp(t.trade_date) for t in own])
        cumulative = trades.groupby(level=0).sum().sort_index().cumsum()
        held[symbol] = cumulative.reindex(cumulative.index.union(index)).ffill().reindex(index).fillna(0.0)
    return pd.DataFrame(held, index=index)


def value_history(transactions, closes, fx, today):
    """Daily value of each holding in the base currency, from the first transaction to `today` (dates x symbols).

    `closes` is {symbol: daily closes in the ticker's currency}; `fx` is {symbol: daily rate to the base currency, or
    None if the ticker is quoted in it}. Prices and rates are carried forward over days without trading.
    """
    if not transactions:
        return pd.DataFrame()
    first = pd.Timestamp(min(t.trade_date for t in transactions))
    dates = pd.DatetimeIndex(sorted({d for s in closes.values() for d in s.index} | {pd.Timestamp(today)}))
    index = dates[(dates >= first) & (dates <= pd.Timestamp(today))]

    def aligned(series):
        return series.reindex(series.index.union(index)).ffill().bfill().reindex(index)

    held = shares_held(transactions, index)
    values = {}
    for symbol in held.columns:
        price = aligned(closes[symbol]) if not closes[symbol].empty else pd.Series(0.0, index=index)
        if fx.get(symbol) is not None and fx[symbol].empty:
            raise ValueError(f'no exchange rates to convert {symbol} with')
        rate = aligned(fx[symbol]) if fx.get(symbol) is not None else 1.0
        values[symbol] = held[symbol] * price * rate
    return pd.DataFrame(values, index=index).fillna(0.0)


def cash_flows(transactions, fx):
    """Money put in (purchases, positive) and taken out (sales, negative) per date, in the base currency
    (dates x symbols), converted at the rate of each trade date."""
    rows = {}
    for t in transactions:
        amount = t.amount * rate_on(fx.get(t.symbol), t.trade_date) * (1 if t.side == BUY else -1)
        key = (pd.Timestamp(t.trade_date), t.symbol)
        rows[key] = rows.get(key, 0.0) + amount
    if not rows:
        return pd.DataFrame()
    return pd.Series(rows).unstack(fill_value=0.0).sort_index()


def split_factor(splits, index):
    """For each date in `index`, the product of the split ratios after it (1.0 if none).

    Multiplying a split-adjusted price or dividend by it gives the amount actually quoted on that date.
    """
    factor = pd.Series(1.0, index=index)
    for split_date, ratio in splits.items() if splits is not None else []:
        factor[index < split_date] *= ratio
    return factor


def unadjust(series, splits):
    """Undo the split adjustment of a price or dividend series (see split_factor)."""
    return series * split_factor(splits, series.index) if not series.empty else series


@dataclass(frozen=True)
class DividendPayment:
    """A dividend the customer earned on one ticker and ex-dividend date."""

    symbol: str
    ex_date: date
    shares: float  # held at the close of the day before the ex-dividend date
    per_share: float  # in the ticker's currency, as actually paid
    amount: float  # shares x per_share, converted to the base currency at the ex-date rate
    kind: str = CASH  # CASH, or SCRIP (took new shares instead of cash)
    source: str = 'default'  # where `kind` comes from: 'recorded', 'customer', 'suggested' or 'default' (cash)

    @property
    def local_amount(self):
        """shares x per_share, in the ticker's currency."""
        return self.shares * self.per_share


def dividend_payments(transactions, dividends, fx, kinds=None):
    """Every dividend the customer earned, oldest first (gross, before withholding tax).

    `dividends` is {symbol: dividend per share by ex-dividend date, in the ticker's currency, as actually paid}. The
    shares that earn a dividend are those held at the close of the day before the ex-dividend date; the amount is
    converted at the rate of the ex-dividend date. A dividend with shares recorded as its scrip dividend (see
    recorded_scrip) was taken as shares; otherwise `kinds` is {(symbol, ex_date): SCRIP or CASH} as chosen by the
    customer, and payments not in it were received in cash (or are suggested as scrip).
    """
    kinds = kinds or {}
    payments = []
    recorded = recorded_scrip(transactions, dividends)
    suggested = suggest_scrip(transactions, dividends, kinds)
    for symbol in sorted({t.symbol for t in transactions}):
        per_share = dividends.get(symbol)
        if per_share is None or per_share.empty:
            continue
        own = [t for t in transactions if t.symbol == symbol]
        record_dates = pd.DatetimeIndex(per_share.index) - pd.Timedelta(days=1)
        held = shares_held(own, record_dates)[symbol]
        for ex_date, amount, shares in zip(per_share.index, per_share.values, held.values):
            if shares > 0 and amount > 0:
                day = timestamp(ex_date).date()
                if (symbol, day) in recorded:
                    kind, source = SCRIP, 'recorded'
                elif (symbol, day) in kinds:
                    kind, source = kinds[symbol, day], 'customer'
                elif (symbol, day) in suggested:
                    kind, source = SCRIP, 'suggested'
                else:
                    kind, source = CASH, 'default'
                payments.append(
                    DividendPayment(
                        symbol,
                        day,
                        float(shares),
                        float(amount),
                        float(shares * amount * rate_on(fx.get(symbol), ex_date)),
                        kind,
                        source,
                    )
                )
    return sorted(payments, key=lambda p: (p.ex_date, p.symbol))


@dataclass(frozen=True)
class PaymentTotals:
    payments: int
    cash: float  # in the base currency
    scrip: float
    suggested: int  # scrip payments that the customer hasn't confirmed


def payment_totals(payments):
    return PaymentTotals(
        payments=len(payments),
        cash=sum(p.amount for p in payments if p.kind == CASH),
        scrip=sum(p.amount for p in payments if p.kind == SCRIP),
        suggested=sum(p.source == 'suggested' for p in payments),
    )


# A scrip dividend shows up as a small purchase of the same stock around the payment: new shares worth about the
# dividend, typically recorded between a couple of weeks before and a few weeks after the ex-dividend date.
SCRIP_WINDOW_DAYS = (-15, 60)
SCRIP_AMOUNT_RATIO = (0.5, 1.5)


def dividends_earned(symbol, transactions, dividends):
    """{ex_date: what it paid for the shares held the day before, in the ticker's currency}, without those that paid
    nothing. `dividends` is as in dividend_payments."""
    per_share = dividends.get(symbol)
    if per_share is None or per_share.empty:
        return {}
    own = [t for t in transactions if t.symbol == symbol]
    held = shares_held(own, pd.DatetimeIndex(per_share.index) - pd.Timedelta(days=1))[symbol]
    return {
        timestamp(day).date(): shares * amount
        for day, amount, shares in zip(per_share.index, per_share.values, held.values)
        if shares > 0 and amount > 0
    }


def nearest_dividend(transaction, ex_dates):
    """The one of `ex_dates` nearest to the transaction, if it is within SCRIP_WINDOW_DAYS of any."""
    candidates = [
        (abs(days), day)
        for day in ex_dates
        if SCRIP_WINDOW_DAYS[0] <= (days := (transaction.trade_date - day).days) <= SCRIP_WINDOW_DAYS[1]
    ]
    return min(candidates)[1] if candidates else None


def recorded_scrip(transactions, dividends):
    """{(symbol, ex_date)} of the dividends the customer recorded scrip dividend shares for: each such transaction
    marks the nearest ex-dividend date (on which shares were held) within SCRIP_WINDOW_DAYS of it."""
    recorded = set()
    for symbol in sorted({t.symbol for t in transactions if t.scrip_dividend}):
        earned = dividends_earned(symbol, transactions, dividends)
        for t in transactions:
            if t.symbol == symbol and t.scrip_dividend and (day := nearest_dividend(t, earned)):
                recorded.add((symbol, day))
    return recorded


def suggest_scrip(transactions, dividends, kinds=None):
    """{(symbol, ex_date)} of dividends that look like they were taken as shares: each purchase within
    SCRIP_WINDOW_DAYS of an ex-dividend date whose amount is SCRIP_AMOUNT_RATIO times that dividend (on the shares
    held the day before) marks the nearest such dividend. Payments the customer has classified (`kinds`) are left
    out."""
    kinds = kinds or {}
    suggested = set()
    for symbol in sorted({t.symbol for t in transactions}):
        earned = dividends_earned(symbol, transactions, dividends)
        for t in transactions:
            if t.symbol != symbol or t.type is not TransactionType.BUY or t.split:  # none of these is a guess at scrip
                continue
            alike = [
                day
                for day, value in earned.items()
                if SCRIP_AMOUNT_RATIO[0] <= t.amount / value <= SCRIP_AMOUNT_RATIO[1]
            ]
            day = nearest_dividend(t, alike)
            if day and (symbol, day) not in kinds:
                suggested.add((symbol, day))
    return suggested


def scrip_purchases(transactions, payments):
    """Ids of the purchases that are shares received for scrip dividends: those recorded as such, and those recognized
    (see recognized_scrip)."""
    recorded = {t.id for t in transactions if t.scrip_dividend and t.id is not None}
    return recorded | recognized_scrip(transactions, payments).keys()


def recognized_scrip(transactions, payments):
    """{purchase id: ex-dividend date} of the normal purchases that are taken for the shares of a scrip dividend.

    Any dividend marked SCRIP without a transaction recorded as such claims at most one purchase of the
    same stock within SCRIP_WINDOW_DAYS of its ex-dividend date: the one worth closest to the dividend, up to
    SCRIP_AMOUNT_RATIO[1] times it. The lower ratio applies too unless the customer marked the dividend (they may have
    taken only part of it as shares). A purchase counts for the nearest dividend it qualifies for; company equity
    purchases never count.
    """
    scrip = [p for p in payments if p.kind == SCRIP and p.source != 'recorded' and p.local_amount]
    claims = {}  # (symbol, ex_date) -> [(distance from the dividend's amount, days from its ex-date, purchase id)]
    for t in transactions:
        if t.type is not TransactionType.BUY or t.id is None or t.split:
            continue
        matches = []
        for p in scrip:
            days, ratio = (t.trade_date - p.ex_date).days, t.amount / p.local_amount
            lowest = 0.0 if p.source == 'customer' else SCRIP_AMOUNT_RATIO[0]
            if (
                p.symbol == t.symbol
                and SCRIP_WINDOW_DAYS[0] <= days <= SCRIP_WINDOW_DAYS[1]
                and lowest <= ratio <= SCRIP_AMOUNT_RATIO[1]
            ):
                matches.append((abs(days), p.ex_date, abs(ratio - 1)))
        if matches:
            days, ex_date, distance = min(matches)
            claims.setdefault((t.symbol, ex_date), []).append((distance, days, t.id))
    return {min(claim)[2]: ex_date for (_, ex_date), claim in claims.items()}


@dataclass(frozen=True)
class TypeChange:
    """What changing the type of a transaction does, besides calculating the figures again."""

    transaction: Transaction  # with its new type
    marked_as_cash: date | None = None  # ex-dividend date of the dividend that it was the shares of
    recognized_for: date | None = None  # that of the one for which it still counts as scrip, although it is a Buy


def type_change(changed, previous, transactions, dividends, kinds):
    """`transactions` are those there will be, splits included, with `changed`, whose type was `previous`.

    With a scrip dividend that becomes a normal purchase, the customer says that it isn't the shares of its dividend.
    That dividend is marked as cash if this same purchase would be recognized as its shares. If it is another one, nothing
    is marked: that other purchase counts as if this one had always been a Buy."""
    if changed.type is not TransactionType.BUY:
        return TypeChange(changed)

    def recognized_with(kinds):
        payments = dividend_payments(transactions, dividends, {}, kinds)
        return recognized_scrip(transactions, payments).get(changed.id)

    recognized = recognized_with(kinds)
    if previous is TransactionType.SCRIP and recognized is not None:
        own = nearest_dividend(changed, dividends_earned(changed.symbol, transactions, dividends))
        if recognized == own:
            return TypeChange(changed, own, recognized_with({**kinds, (changed.symbol, own): CASH}))
    return TypeChange(changed, recognized_for=recognized)


def as_free_shares(transactions, scrip_ids):
    """The transactions with the purchases in `scrip_ids` (scrip dividend shares) at price 0: they are not money
    invested and add no cost to the position."""
    return [replace(t, price=0.0) if t.id in scrip_ids else t for t in transactions]


def payments_frame(payments, kinds=None):
    """Dividend amounts in the base currency as ex-dividend dates x symbols (only those of `kinds`, a kind or a tuple
    of kinds, if given)."""
    kinds = (kinds,) if isinstance(kinds, str) else kinds
    rows = {}
    for p in payments:
        if kinds is None or p.kind in kinds:
            key = (pd.Timestamp(p.ex_date), p.symbol)
            rows[key] = rows.get(key, 0.0) + p.amount
    if not rows:
        return pd.DataFrame()
    return pd.Series(rows).unstack(fill_value=0.0).sort_index()


def dividends_collected(transactions, dividends, fx):
    """Gross dividends earned, in the base currency (ex-dividend dates x symbols). See dividend_payments."""
    return payments_frame(dividend_payments(transactions, dividends, fx))


def common_price_date(closes, symbols):
    """Latest date on which every one of `symbols` has a price: the earliest of their latest prices. None if none
    has prices."""
    last = [closes[s].index[-1] for s in symbols if s in closes and not closes[s].empty]
    return min(last).date() if last else None


def close_on(closes, day):
    """(close on `day` or the last one before it, the close before that); None where there is none."""
    if closes is None:
        return None, None
    known = closes[closes.index <= pd.Timestamp(day)]
    last = float(known.iloc[-1]) if len(known) else None
    previous = float(known.iloc[-2]) if len(known) > 1 else None
    return last, previous


def up_to(transactions, as_of):
    """The transactions with dates after `as_of` moved to it: counted in a valuation made at `as_of` prices."""
    return [replace(t, trade_date=as_of) if t.trade_date > as_of else t for t in transactions]


def chart_dates(dates, period):
    """The dates of a value history to draw: all of them or, for long periods, one a week counting back from the last.

    Only for charts: figures need every date, as the first and last ones decide what falls in the period."""
    if period not in WEEKLY_PERIODS or dates.empty:
        return dates
    weeks_before_last = (dates[-1] - dates).days // 7
    return dates[~weeks_before_last.duplicated(keep='last')]


# ---------------------------------------------------------------------------
# Growth rates (money-weighted)
# ---------------------------------------------------------------------------


def xirr(flows):
    """Annual rate r at which the flows' net present value is zero (as Excel's XIRR): each amount is discounted by
    (1 + r) ** (days since the first flow / 365).

    `flows` is [(date, amount)] from the investor's side: money put in is negative, money taken out (sales,
    dividends, the final value) positive. None if there is no such rate (e.g. all flows have the same sign).
    """
    flows = [(pd.Timestamp(d), float(a)) for d, a in flows if a]
    if not any(a < 0 for _, a in flows) or not any(a > 0 for _, a in flows):
        return None
    first = min(d for d, _ in flows)
    years = [((d - first).days / 365, a) for d, a in flows]

    def npv(rate):
        return sum(a / (1 + rate) ** t for t, a in years)

    low, high = -0.9999, 1.0
    while npv(high) > 0 and high < 1e6:  # money put in first: npv falls as the rate rises
        low, high = high, high * 2
    if (npv(low) > 0) == (npv(high) > 0):
        return None
    for _ in range(200):
        mid = (low + high) / 2
        if (npv(mid) > 0) == (npv(low) > 0):
            low = mid
        else:
            high = mid
        if high - low < 1e-12:
            break
    return (low + high) / 2


def money_weighted_return(values, flows, dividends, start=None):
    """Annualized money-weighted return (XIRR) from `start` to the last date of `values`, in the base currency.

    `values` is the portfolio's total value per date, `flows` the money put in (+, purchases) or taken out (-,
    sales) per date and `dividends` the cash dividends collected per date. The portfolio's value at the close of
    `start` counts as money put in on that day and its last value as money taken out; purchases and sales after
    `start` count on their dates, so deposits are not growth. Without `start`, from the first flow with nothing held
    before it.
    """
    if values.empty:
        return None
    end = values.index[-1]
    cash = []
    if start is not None:
        start = pd.Timestamp(start)
        held = values[values.index <= start]
        if held.empty:
            return None
        cash.append((start, -float(held.iloc[-1])))

    def within(series):
        if series.empty:
            return series
        index = pd.DatetimeIndex(series.index)
        return series[(index <= end) & ((index > start) if start is not None else True)]

    cash += [(d, -float(amount)) for d, amount in within(flows).items()]
    cash += [(d, float(amount)) for d, amount in within(dividends).items()]
    cash.append((end, float(values.iloc[-1])))
    return xirr(cash)


@dataclass(frozen=True)
class GrowthRates:
    """How fast the portfolio grew, measured two ways; purchases and sales are never growth, cash dividends are.

    Money-weighted (XIRR) rates weigh each euro by how long it was invested. The rates on net invested compare the
    gain (value plus cash dividends minus net invested) with the net invested (purchases minus sales).
    """

    last_12_months: float | None  # money-weighted, over the 12 months up to `as_of`; None if the portfolio is younger
    annualized: float | None  # money-weighted, per year since `since`
    since: date | None  # first purchase
    as_of: date | None  # valuation date
    last_12_months_on_invested: float | None = None  # gain of the last 12 months / net invested a year ago
    annualized_on_invested: float | None = None  # (1 + total gain / net invested) per year since `since`

    @property
    def year_ago(self):
        """Where the last 12 months start."""
        return (timestamp(self.as_of) - pd.DateOffset(years=1)).date()

    @property
    def under_a_year(self):
        """Whether the portfolio is so recent that annualized rates can look extreme."""
        return (timestamp(self.as_of) - timestamp(self.since)).days < 365


def growth_rates(values, flows, dividends):
    """GrowthRates of a portfolio (see money_weighted_return): `values` is its total value per date over its whole
    history; `flows` and `dividends` are dates x symbols frames (or series) in the base currency."""

    def total(frame):
        if isinstance(frame, pd.DataFrame):
            return frame.sum(axis=1) if not frame.empty else pd.Series(dtype=float)
        return frame

    if values.empty:
        return GrowthRates(None, None, None, None)
    flows, dividends = total(flows), total(dividends)
    end = values.index[-1]
    year_ago = end - pd.DateOffset(years=1)
    since = flows.index.min() if not flows.empty else values.index[0]
    years = (end - since).days / 365
    has_year = year_ago >= since

    def cumulative(series, day):
        return float(series[pd.DatetimeIndex(series.index) <= day].sum()) if not series.empty else 0.0

    def value_on(day):
        known = values[values.index <= day]
        return float(known.iloc[-1]) if not known.empty else 0.0

    def gain(day):
        return value_on(day) + cumulative(dividends, day) - cumulative(flows, day)

    invested, invested_year_ago = cumulative(flows, end), cumulative(flows, year_ago)
    on_invested = gain(end) / invested if invested > 0 else None
    return GrowthRates(
        last_12_months=money_weighted_return(values, flows, dividends, year_ago) if has_year else None,
        annualized=money_weighted_return(values, flows, dividends),
        since=since.date(),
        as_of=end.date(),
        last_12_months_on_invested=(gain(end) - gain(year_ago)) / invested_year_ago
        if has_year and invested_year_ago > 0
        else None,
        annualized_on_invested=(1 + on_invested) ** (1 / years) - 1
        if on_invested is not None and on_invested > -1 and years > 0
        else None,
    )


# ---------------------------------------------------------------------------
# What the portfolio page shows
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Holding:
    """A current position with its latest prices."""

    symbol: str
    position: Position
    name: str | None = None
    currency: str | None = None  # the ticker's currency
    price: float | None = None  # latest price, ticker currency
    previous_close: float | None = None
    rate: float = 1.0  # latest rate to the base currency
    dividends: float = 0.0  # cash dividends collected on this ticker, all time, in the base currency
    scrip_shares: float = 0.0  # shares received as scrip dividends (part of `position`)
    base_cost: float | None = None  # cost basis in the base currency (converted at each purchase's rate)
    price_date: date | None = None  # trading day of the latest stored price

    @property
    def shares(self):
        return self.position.shares

    @property
    def value(self):
        """In the ticker's currency."""
        return self.shares * self.price if self.price is not None else None

    @property
    def base_value(self):
        return self.value * self.rate if self.value is not None else None

    @property
    def change(self):
        return self.price / self.previous_close - 1 if self.price and self.previous_close else None

    @property
    def unrealized_gain(self):
        """In the ticker's currency."""
        return self.value - self.position.cost_basis if self.value is not None else None

    @property
    def unrealized_return(self):
        avg = self.position.avg_cost
        return self.price / avg - 1 if self.price and avg else None


@dataclass
class PortfolioHistory:
    base_currency: str
    holdings: list[Holding]  # current positions (shares > 0), largest first
    values: pd.DataFrame  # dates x symbols, daily value in the base currency over the chosen period
    flows: pd.DataFrame  # dates x symbols, money in (+) / out (-) in the base currency, all time
    dividends: pd.DataFrame = field(default_factory=pd.DataFrame)  # ex-dates x symbols, cash dividends, all time
    payments: list[DividendPayment] = field(default_factory=list)  # every dividend earned, cash and scrip
    as_of: date | None = None  # valuation date: the latest date with prices for every holding
    growth: GrowthRates | None = None  # money-weighted growth over the whole history (not only the period shown)

    @property
    def total(self):
        return self.values.sum(axis=1)

    @property
    def current_value(self):
        return sum(h.base_value or 0.0 for h in self.holdings)

    @property
    def day_change(self):
        return sum(
            h.shares * (h.price - h.previous_close) * h.rate
            for h in self.holdings
            if h.price is not None and h.previous_close
        )

    @property
    def day_return(self):
        """The day change relative to the previous day's value."""
        previous = self.current_value - self.day_change
        return self.day_change / previous if previous else None

    def weight(self, holding):
        """The part of the portfolio's value that is in `holding`."""
        return holding.base_value / self.current_value if holding.base_value and self.current_value else None

    @property
    def stocks_shown(self):
        """The stocks held at some point of the period shown, the most valuable now first."""
        if self.values.empty:
            return []
        latest = self.values.loc[:, (self.values != 0).any()].iloc[-1]
        return list(latest.sort_values(ascending=False, kind='stable').index)

    @property
    def all_stocks(self):
        """Every stock ever traded, whatever the period: the current holdings, largest first, and then the others."""
        return list(dict.fromkeys([*(h.symbol for h in self.holdings), *self.flows.columns]))

    @property
    def net_invested(self):
        """Purchases minus sales, all time."""
        return float(self.flows.values.sum()) if not self.flows.empty else 0.0

    @property
    def invested_over_time(self):
        """Cumulative net invested at each date of the value history."""
        total_flows = self.flows.sum(axis=1).cumsum() if not self.flows.empty else pd.Series(dtype=float)
        return (
            total_flows.reindex(total_flows.index.union(self.values.index))
            .ffill()
            .fillna(0.0)
            .reindex(self.values.index)
        )

    def month_ends(self):
        """(date, value, net invested) of the last day of each month, which in the latest one is the valuation date."""
        both = pd.DataFrame({'value': self.total, 'invested': self.invested_over_time})
        return list(both.groupby(pd.DatetimeIndex(both.index).to_period('M')).tail(1).itertuples(name=None))

    @property
    def waiting_for(self):
        """Holdings whose latest price is from the valuation date while others already have newer prices: the ones
        holding the valuation back. {symbol: date}."""
        dates = {h.symbol: h.price_date for h in self.holdings if h.price_date}
        if not dates or self.as_of is None or max(dates.values()) <= self.as_of:
            return {}
        return {s: d for s, d in dates.items() if d <= self.as_of}

    @property
    def total_dividends(self):
        """All cash dividends collected, in the base currency."""
        return float(self.dividends.values.sum()) if not self.dividends.empty else 0.0

    @property
    def dividend_yield(self):
        """Dividends of the last 12 months relative to the current value."""
        return self.dividends_last_year / self.current_value if self.current_value else None

    @property
    def scrip_dividends(self):
        """What the scrip dividends were worth, in the base currency (not collected: received as shares)."""
        return sum(p.amount for p in self.payments if p.kind == SCRIP)

    @property
    def dividends_over_time(self):
        """Cumulative dividends collected at each date of the value history."""
        paid = self.dividends.sum(axis=1).cumsum() if not self.dividends.empty else pd.Series(dtype=float)
        return paid.reindex(paid.index.union(self.values.index)).ffill().fillna(0.0).reindex(self.values.index)

    @property
    def dividends_by_year(self):
        """Dividends collected per calendar year, in the base currency."""
        if self.dividends.empty:
            return pd.Series(dtype=float)
        paid = self.dividends.sum(axis=1)
        return paid.groupby(calendar_years(paid)).sum()

    @property
    def dividends_last_year(self):
        """Dividends collected in the 12 months up to the last date of the value history."""
        if self.dividends.empty or self.values.empty:
            return 0.0
        paid = self.dividends.sum(axis=1)
        end = self.values.index[-1]
        return float(paid[(paid.index > end - pd.DateOffset(years=1)) & (paid.index <= end)].sum())

    @property
    def received_by_year(self):
        """All dividends received per calendar year, in the base currency, cash and scrip: years x (symbol, kind)
        columns."""
        rows = {}
        for p in self.payments:
            key = (p.ex_date.year, p.symbol, p.kind)
            rows[key] = rows.get(key, 0.0) + p.amount
        if not rows:
            return pd.DataFrame()
        return pd.Series(rows).unstack([1, 2], fill_value=0.0).sort_index()

    @property
    def dividend_payers(self):
        """The stocks that have paid dividends, the largest total first."""
        by_year = self.received_by_year
        if by_year.empty:
            return []
        return list(by_year.T.groupby(level=0).sum().T.sum().sort_values(ascending=False, kind='stable').index)

    @property
    def received_by_form(self):
        """All dividends received per calendar year (rows), in cash and as scrip (columns), in the base currency."""
        by_year = self.received_by_year
        if by_year.empty:
            return pd.DataFrame(columns=DIVIDEND_KINDS, dtype=float)
        return by_year.T.groupby(level=1).sum().T.reindex(columns=DIVIDEND_KINDS, fill_value=0.0)

    @property
    def received_per_year(self):
        """All dividends received per calendar year, cash and scrip together."""
        return self.received_by_form.sum(axis=1)

    def period_dividends(self, symbol=None):
        """Dividends collected within the period shown (after its first date, up to its last)."""
        if self.dividends.empty or len(self.values.index) < 2:
            return 0.0
        paid = self.dividends.sum(axis=1) if symbol is None else self.dividends.get(symbol)
        if paid is None:
            return 0.0
        start, end = self.values.index[0], self.values.index[-1]
        return float(paid[(paid.index > start) & (paid.index <= end)].sum())

    @property
    def value_with_dividends(self):
        """Value of the holdings plus the dividends collected so far, at each date."""
        return self.total + self.dividends_over_time

    @property
    def gain_over_time(self):
        """Value plus dividends collected minus net invested, at each date: what the portfolio has earned so far."""
        return self.total + self.dividends_over_time - self.invested_over_time

    @property
    def total_gain(self):
        """Current value plus dividends collected minus net invested: everything earned, realized or not.

        It is the sum of scrip_value, purchased_gain, total_dividends and realized_gain."""
        return self.current_value + self.total_dividends - self.net_invested

    @property
    def total_return(self):
        """The total gain relative to the net invested."""
        return self.total_gain / self.net_invested if self.net_invested > 0 else None

    @property
    def scrip_value(self):
        """Current value of the shares received as scrip dividends (they cost nothing, so all of it is gain)."""
        return sum(h.scrip_shares * h.price * h.rate for h in self.holdings if h.price is not None)

    @property
    def purchased_gain(self):
        """Current value of the purchased shares held minus what was paid for them (in the base currency, at each
        purchase's rate)."""
        return sum(
            (h.base_value or 0.0) - h.scrip_shares * (h.price or 0.0) * h.rate - (h.base_cost or 0.0)
            for h in self.holdings
        )

    @property
    def realized_gain(self):
        """Gain on shares already sold: what total_gain has beyond the holdings' gains and the dividends."""
        return self.total_gain - self.scrip_value - self.purchased_gain - self.total_dividends

    def period_gain(self, symbol=None):
        """(gain, return) over the period shown: change in value plus dividends collected, net of purchases and sales
        made during it.

        The return is the gain relative to the value at the start plus the money put in during the period.
        """
        values = self.values.sum(axis=1) if symbol is None else self.values.get(symbol)
        if values is None or len(values) < 2:
            return None, None
        start, end = values.index[0], values.index[-1]
        flows = self.flows if symbol is None else self.flows.get(symbol, pd.Series(dtype=float))
        if isinstance(flows, pd.DataFrame):
            flows = flows.sum(axis=1)
        added = float(flows[(flows.index > start) & (flows.index <= end)].sum()) if not flows.empty else 0.0
        gain = values.iloc[-1] - values.iloc[0] - added + self.period_dividends(symbol)
        capital = values.iloc[0] + max(added, 0.0)
        return gain, (gain / capital if capital > 0 else None)


# ---------------------------------------------------------------------------
# Future dividends
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ProjectedDividend:
    """A dividend expected on a holding: last year's payment repeated on the same date a year (or more) later."""

    symbol: str
    ex_date: date
    shares: float  # held today
    per_share: float  # in the ticker's currency, as paid last time
    amount: float  # shares x per_share, in the base currency at today's rate


def projection_end(today, years=1):
    """Last day of a projection over `years` years: 31 December of the last projected year, so it covers full
    calendar years (from September 2026, 1 year runs to December 2027)."""
    return date(timestamp(today).year + years, 12, 31)


def project_dividends(shares, dividends, rates, today, years=1):
    """Dividends expected from `today` to projection_end(today, years), oldest first.

    Assumes each company repeats the dividends it paid over the last 12 months (per share, on the same dates) every
    year, on the shares held today (`shares`: {symbol: shares}) and at today's exchange rates (`rates`: {symbol: rate
    to the base currency}). `dividends` is {symbol: dividend per share by ex-dividend date, as actually paid}.
    """
    end = projection_end(today, years)
    today = timestamp(today).normalize()
    projected = []
    for symbol, held in shares.items():
        per_share = dividends.get(symbol)
        if not held or per_share is None or per_share.empty:
            continue
        last_year = per_share[(per_share.index > today - pd.DateOffset(years=1)) & (per_share.index <= today)]
        for ex_date, amount in last_year.items():
            for k in range(1, years + 2):
                day = (timestamp(ex_date) + pd.DateOffset(years=k)).date()
                if day > end:
                    break
                projected.append(
                    ProjectedDividend(
                        symbol, day, float(held), float(amount), float(held * amount * rates.get(symbol, 1.0))
                    )
                )
    return sorted(projected, key=lambda p: (p.ex_date, p.symbol))


def group_projection(projected, by, today, years=1):
    """Projected amounts per 'month' or 'year' period (rows, every period from today to the end of the last projected
    year) x symbol (columns)."""
    freq = 'M' if by == 'month' else 'Y'
    start = timestamp(today).to_period(freq)
    end = timestamp(projection_end(today, years)).to_period(freq)
    periods = pd.period_range(start, end, freq=freq)
    frame = pd.DataFrame(0.0, index=periods, columns=sorted({p.symbol for p in projected}))
    for p in projected:
        frame.loc[timestamp(p.ex_date).to_period(freq), p.symbol] += p.amount
    return frame


@dataclass(frozen=True)
class Projection:
    """The dividends expected on the current holdings, and their figures."""

    payments: list[ProjectedDividend]  # oldest first
    today: date
    current_value: float  # of the portfolio, in the base currency
    years: int = 1

    @property
    def end(self):
        return projection_end(self.today, self.years)

    @property
    def total(self):
        return sum(p.amount for p in self.payments)

    @property
    def next_12_months(self):
        return sum(p.amount for p in self.payments if (p.ex_date - self.today).days <= 365)

    @property
    def forward_yield(self):
        """The next 12 months of dividends relative to the current value."""
        return self.next_12_months / self.current_value if self.current_value else None

    @property
    def next_payment(self):
        return self.payments[0] if self.payments else None

    def grouped(self, by):
        """See group_projection; the largest payer first."""
        frame = group_projection(self.payments, by, self.today, self.years)
        return frame[frame.sum().sort_values(ascending=False, kind='stable').index]

    def per_period(self, by):
        """The total of each period of grouped(by)."""
        return self.grouped(by).sum(axis=1)
