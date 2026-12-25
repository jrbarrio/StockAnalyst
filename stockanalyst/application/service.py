"""Read-side use cases on the stored ticker data."""

from datetime import UTC, datetime

from stockanalyst.application.ports import TickerRepository
from stockanalyst.domain import prices as price_calc
from stockanalyst.domain import screening, technical
from stockanalyst.domain.dividends import next_dividend
from stockanalyst.domain.models import Frequency, Statement
from stockanalyst.domain.portfolio import close_on, unadjust


class TickerService:
    """Reads the stored ticker data. It never downloads anything: the loader (TickerLoader) fills the repository."""

    def __init__(self, repository: TickerRepository, clock=lambda: datetime.now(UTC)):
        self.repository = repository
        self.clock = clock

    def last_updated(self, symbol) -> datetime | None:
        """When `symbol` was last loaded, or None if it has never been loaded."""
        return self.repository.last_updated(symbol)

    # --- Queries ---------------------------------------------------------------

    def company_info(self, symbol):
        return self.repository.company_info(symbol)

    def price_history(self, symbol, period):
        """Bars for a chart period ('1mo'...'10y', 'ytd', 'max'); weekly for 10y and max."""
        return price_calc.history_for_period(self.repository.prices(symbol), period, today=self.clock().date())

    def moving_averages(self, symbol, windows, since):
        """Daily averages of the closes from `since` on (see domain.technical.moving_averages)."""
        return technical.moving_averages(self.daily_closes(symbol), windows, since)

    def last_price_date(self, symbol):
        """Trading day of the latest stored price (not when the data was downloaded)."""
        return self.repository.last_price_date(symbol)

    def daily_closes(self, symbol):
        return self.repository.closes(symbol)

    def close_on(self, symbol, day):
        """Closing price actually quoted on `day` (not adjusted for later splits), or the last one before it;
        None if there is no price by then."""
        return close_on(self.quoted_closes(symbol), day)[0]

    def quoted_closes(self, symbol):
        """Closing price by date as it was quoted then, not adjusted for later splits."""
        return unadjust(self.daily_closes(symbol), self.splits(symbol))

    def dividends(self, symbol):
        return self.repository.dividends(symbol)

    def paid_dividends(self, symbol):
        """Dividend per share as it was paid, not adjusted for later splits, by ex-dividend date."""
        return unadjust(self.dividends(symbol), self.splits(symbol))

    def technical_analysis(self, symbol):
        """Indicators, signals, risk metrics and a reading of the trend from the stored daily prices (see
        domain.technical.analyze). None if there are no prices."""
        return technical.analyze(self.repository.prices(symbol))

    def dividend_screen(self, symbol):
        """Which of the criteria for undervalued stocks with continuous dividends the stock meets (see
        domain.screening). None without stored prices or company info."""
        return screening.screen(
            self.repository.company_info(symbol),
            self.dividends(symbol),
            self.repository.prices(symbol),
            self.clock().date(),
        )

    def indicators(self, symbol, period):
        """Daily indicator values over a chart period, computed on the full history so long averages are defined
        from its first day."""
        return price_calc.slice_period(
            technical.indicators(self.repository.prices(symbol)), period, today=self.clock().date()
        )

    def next_dividend(self, symbol):
        """The stock's next dividend payment: announced, else estimated from last year's (see
        domain.dividends.next_dividend). None if there is none to expect."""
        info = self.repository.company_info(symbol)
        return next_dividend(info.dividend_stats if info else None, self.dividends(symbol), self.clock().date())

    def splits(self, symbol):
        return self.repository.splits(symbol)

    def statement(self, symbol, statement: Statement, frequency: Frequency):
        return self.repository.statement(symbol, Statement(statement), Frequency(frequency))

    def recommendations(self, symbol):
        return self.repository.recommendations(symbol)

    def price_targets(self, symbol):
        return self.repository.price_targets(symbol)

    def major_holders(self, symbol):
        return self.repository.major_holders(symbol)

    def institutional_holders(self, symbol):
        return self.repository.institutional_holders(symbol)

    def news(self, symbol, limit=15):
        return self.repository.news(symbol, limit)
