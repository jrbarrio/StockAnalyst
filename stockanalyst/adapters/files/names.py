"""What the files write in each language. The domain knows the columns and the types only by their keys, and a file that is
imported can have the names of any language, also mixed."""

from collections.abc import Mapping
from dataclasses import dataclass

from stockanalyst.adapters.files.sheets import ENGLISH_SHEETS, SPANISH_SHEETS
from stockanalyst.domain.customers import Language
from stockanalyst.domain.file_reading import (
    AMOUNT,
    CURRENCY,
    DATE,
    NAME,
    PRICE,
    RECEIVED_AS,
    SHARES,
    TICKER,
    TYPE,
)
from stockanalyst.domain.portfolio import CASH, SCRIP
from stockanalyst.domain.portfolio_file import CHOICE_TYPES, RowType

EX_DATE = 'ex_date'  # the date of the dividends, in the files that have them apart


@dataclass(frozen=True)
class Names:
    """Without defaults, so that no language lacks one. Those with braces are for `format`."""

    columns: Mapping[str, str]
    types: Mapping[RowType, str]
    received: Mapping[str, str]  # how a dividend was, in the files that have them apart
    sheets: Mapping[str, str]
    months: tuple[str, ...]
    decimal_comma: bool

    overview: str
    holdings: str
    value_history: str
    history_table: str  # the names of the tables of a workbook can't have spaces
    average_cost: str
    cost: str
    value: str
    weight: str
    dividends: str
    price_gain: str
    total: str
    net_invested: str
    total_gain: str
    dividends_collected: str
    dividend_yield: str
    portfolio_on: str
    since: str
    in_12_months: str
    on_the_value: str
    holdings_by_value: str
    the_largest: str
    value_over_time: str
    value_over_time_in: str
    net_invested_in: str
    choose_one: str

    report: str
    exported: str
    page: str
    map_note: str
    no_holdings: str
    few_days: str
    marked_by_hand: str
    currency_note: str
    pence_note: str
    splits_note: str
    reading_notes: tuple[str, str]

    def day(self, day):
        return f'{day:%d} {self.month(day)}'

    def month(self, day):
        return f'{self.months[day.month - 1]} {day.year}'

    def figure(self, text):
        """A figure written in English, with the marks of the language."""
        if not self.decimal_comma:
            return text
        return text.translate(str.maketrans(',.', '.,')).replace('%', ' %')


ENGLISH = Names(
    columns={
        DATE: 'Date',
        EX_DATE: 'Ex-dividend date',
        TICKER: 'Ticker',
        NAME: 'Name',
        TYPE: 'Type',
        SHARES: 'Shares',
        PRICE: 'Price',
        CURRENCY: 'Currency',
        AMOUNT: 'Amount',
        RECEIVED_AS: 'Received as',
    },
    types={
        RowType.BUY: 'Buy',
        RowType.COMPANY_EQUITY: 'Company equity',
        RowType.SCRIP_DIVIDEND: 'Scrip dividend',
        RowType.SELL: 'Sell',
        RowType.DIVIDEND_IN_CASH: 'Dividend in cash',
        RowType.DIVIDEND_IN_SHARES: 'Dividend in shares',
    },
    received={CASH: 'Cash', SCRIP: 'Shares'},
    sheets=ENGLISH_SHEETS,
    months=('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'),
    decimal_comma=False,
    overview='Overview',
    holdings='Holdings',
    value_history='Value history',
    history_table='ValueHistory',
    average_cost='Avg cost',
    cost='Cost ({})',
    value='Value ({})',
    weight='Weight',
    dividends='Dividends ({})',
    price_gain='Price gain',
    total='Total',
    net_invested='Net invested',
    total_gain='Total gain',
    dividends_collected='Dividends collected',
    dividend_yield='Dividend yield',
    portfolio_on='My portfolio on {}',
    since='since {}',
    in_12_months='{} in 12 months',
    on_the_value='on the current value',
    holdings_by_value='Holdings by value, in {}',
    the_largest=' (the {} largest)',
    value_over_time='Value over time',
    value_over_time_in='Value over time, in {}',
    net_invested_in='Net invested, in {}',
    choose_one='Choose one of the list.',
    report='StockAnalyst portfolio',
    exported='exported {}',
    page='Page {} of {}',
    map_note='Size: value. Colour: price gain since purchase, without dividends.',
    no_holdings='There are no holdings now.',
    few_days='There are not enough days to draw it yet.',
    marked_by_hand='Dividends marked by hand',
    currency_note='Prices and amounts are in the currency of each stock',
    pence_note='; GBp is pence',
    splits_note='Shares added by splits are not listed.',
    reading_notes=(
        'This PDF is for reading. To import the portfolio into StockAnalyst,',
        'export it as CSV or Excel.',
    ),
)

SPANISH = Names(
    columns={
        DATE: 'Fecha',
        EX_DATE: 'Fecha ex-dividendo',
        TICKER: 'Ticker',
        NAME: 'Nombre',
        TYPE: 'Tipo',
        SHARES: 'Acciones',
        PRICE: 'Precio',
        CURRENCY: 'Divisa',
        AMOUNT: 'Importe',
        RECEIVED_AS: 'Recibido en',
    },
    types={
        RowType.BUY: 'Compra',
        RowType.COMPANY_EQUITY: 'Plan de acciones',
        RowType.SCRIP_DIVIDEND: 'Scrip dividend',  # not to confuse it with 'Dividendo en acciones'
        RowType.SELL: 'Venta',
        RowType.DIVIDEND_IN_CASH: 'Dividendo en efectivo',
        RowType.DIVIDEND_IN_SHARES: 'Dividendo en acciones',
    },
    received={CASH: 'Efectivo', SCRIP: 'Acciones'},
    sheets=SPANISH_SHEETS,
    months=('ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'),
    decimal_comma=True,
    overview='Resumen',
    holdings='Posiciones',
    value_history='Historial de valor',
    history_table='HistorialDeValor',
    average_cost='Coste medio',
    cost='Coste ({})',
    value='Valor ({})',
    weight='Peso',
    dividends='Dividendos ({})',
    price_gain='Plusvalía',
    total='Total',
    net_invested='Inversión neta',
    total_gain='Ganancia total',
    dividends_collected='Dividendos cobrados',
    dividend_yield='Rentab. por dividendo',
    portfolio_on='Mi cartera a {}',
    since='desde el {}',
    in_12_months='{} en 12 meses',
    on_the_value='sobre el valor actual',
    holdings_by_value='Posiciones por valor, en {}',
    the_largest=' (las {} mayores)',
    value_over_time='Valor a lo largo del tiempo',
    value_over_time_in='Valor a lo largo del tiempo, en {}',
    net_invested_in='Inversión neta, en {}',
    choose_one='Elige uno de la lista.',
    report='Cartera de StockAnalyst',
    exported='exportada el {}',
    page='Página {} de {}',
    map_note='Tamaño: valor. Color: plusvalía desde la compra, sin dividendos.',
    no_holdings='Ahora no hay posiciones.',
    few_days='Todavía no hay días suficientes para dibujarlo.',
    marked_by_hand='Dividendos marcados a mano',
    currency_note='Los precios y los importes están en la divisa de cada acción',
    pence_note='; GBp son peniques',
    splits_note='Las acciones añadidas por splits no aparecen.',
    reading_notes=(
        'Este PDF es para leer. Para importar la cartera en StockAnalyst,',
        'expórtala como CSV o Excel.',
    ),
)

NAMES: Mapping[Language, Names] = {'en': ENGLISH, 'es': SPANISH}


# --- Reading: the names of every language ------------------------------------------


def known(name_of):
    """{name, without regard to upper case: its key}, in every language."""
    return {name.casefold(): key for names in NAMES.values() for key, name in name_of(names).items()}


COLUMN_KEYS = known(lambda names: names.columns)
VALUE_KEYS = {  # of the columns whose values also have names
    TYPE: known(lambda names: names.types),
    RECEIVED_AS: {name: CHOICE_TYPES[kind] for name, kind in known(lambda names: names.received).items()},
}
