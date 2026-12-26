"""docs/spec/portfolio/export-and-import.md: what importing a CSV file would do."""

import random
from datetime import date, timedelta

import pytest

from stockanalyst.domain.errors import FileRejected, ImportChanged, MarketDataUnavailable, TickerNotFound
from stockanalyst.domain.portfolio import BUY, CASH, SCRIP, SELL, Transaction, TransactionType, split_questions
from tests.portfolios import (
    ANA,
    LUIS,
    TRANSACTIONS,
    in_memory_services,
    record_sample_portfolio,
    stock,
    store_sample_stocks,
)

TITLES = 'Date;Ticker;Name;Type;Shares;Price;Currency;Amount'
DAY = date(2025, 3, 3)


@pytest.fixture
def services():
    services = in_memory_services()
    store_sample_stocks(services)
    services.tickers.repository.save(stock('TEF.MC', dividends={'2025-06-02': 0.5}))
    return services


@pytest.fixture
def ana(services):
    return services.customers.sign_in(ANA)


@pytest.fixture
def check(services, ana):
    """What importing these rows would do for Ana."""

    def checked(*rows, titles=TITLES):
        return services.importing.check(ana, '\n'.join([titles, *rows]).encode()).plan

    return checked


def row(day='2025-03-03', ticker='TEF.MC', type_='Buy', shares='10', price='4,5', currency='EUR', amount='45'):
    return f'{day};{ticker};;{type_};{shares};{price};{currency};{amount}'


def marked(ticker='TEF.MC', type_='Dividend in cash', day='2025-06-02'):
    return f'{day};{ticker};;{type_};;;;'


def problems(plan):
    return [(problem.place and problem.place.row, problem.message) for problem in plan.problems]


def listed(new):
    return [(n.transaction.symbol, n.transaction.side, n.transaction.shares, n.transaction.price) for n in new]


# --- Exporting and importing -----------------------------------------------------


def without_ids(transactions):
    return [
        (t.symbol, t.trade_date, t.side, t.shares, t.price, t.company_equity, t.scrip_dividend) for t in transactions
    ]


def test_the_exported_portfolio_can_be_imported_by_another_customer(services, ana):
    record_sample_portfolio(services, ana)
    content = services.exporting.export(ana, 'csv').content
    luis = services.customers.sign_in(LUIS)
    preview = services.importing.check(luis, content)
    plan = preview.plan
    assert plan.ready and not plan.skipped and not preview.missing_rates and not preview.unused_columns
    recorded = services.customers.repository.transactions(ana.id)
    assert sorted(without_ids(n.transaction for n in plan.added)) == sorted(without_ids(recorded))
    choices = {(n.written.symbol, n.written.ex_date): n.written.kind for n in plan.choices_added}
    assert choices == services.customers.dividend_kinds(ana)
    assert all(new.has_dividend for new in plan.choices_added)
    assert services.customers.transactions(luis) == [] and services.customers.watchlist(luis) == []


def test_what_the_customer_exported_is_already_recorded(services, ana):
    record_sample_portfolio(services, ana)
    plan = services.importing.check(ana, services.exporting.export(ana, 'csv').content).plan
    assert (len(plan.skipped), len(plan.choices_skipped)) == (len(TRANSACTIONS), 2)
    assert not plan.added and not plan.choices_added and not plan.problems and not plan.ready


@pytest.mark.parametrize('extension', ['csv', 'xlsx'])
@pytest.mark.parametrize('seed', range(20))
def test_nothing_is_lost_in_any_portfolio(services, ana, seed, extension):
    chance = random.Random(seed)
    repository, held = services.customers.repository, {}
    for symbol in ('TEF.MC', 'HBFN.L', 'CDRW'):
        repository.add_to_watchlist(ana.id, symbol)
    for n in range(40):
        symbol = chance.choice(['TEF.MC', 'HBFN.L', 'CDRW'])
        shares = (
            round(chance.choice([chance.uniform(0, 5), chance.randint(1, 9999), 1e-8]), chance.randint(0, 8)) or 1.0
        )
        price = round(chance.choice([chance.uniform(0, 5), chance.uniform(0, 1e6), 0]), chance.randint(0, 8))
        sells = held.get(symbol, 0) > shares and chance.random() < 0.4
        held[symbol] = held.get(symbol, 0) + (-shares if sells else shares)
        flags = {} if sells else chance.choice([{}, {'company_equity': True}, {'scrip_dividend': True}])
        day = date(2021, 1, 1) + timedelta(days=30 * n)
        transaction = Transaction(symbol, day, SELL if sells else BUY, shares, price, **flags)
        repository.add_transaction(ana.id, transaction, repository.recorded(ana.id))
        if chance.random() < 0.3:
            repository.set_dividend_kind(ana.id, symbol, day, chance.choice([CASH, SCRIP]))
    traded = {t.symbol for t in repository.transactions(ana.id)}
    expected = {key: kind for key, kind in repository.dividend_kinds(ana.id).items() if key[0] in traded}
    plan = services.importing.check(
        services.customers.sign_in(LUIS), services.exporting.export(ana, 'csv').content
    ).plan
    assert plan.problems == []
    assert sorted(without_ids(n.transaction for n in plan.added)) == sorted(
        without_ids(repository.transactions(ana.id))
    )
    assert {(n.written.symbol, n.written.ex_date): n.written.kind for n in plan.choices_added} == expected


# --- Files saved by a spreadsheet ------------------------------------------------


@pytest.mark.parametrize('encoding', ['utf-8', 'utf-8-sig', 'cp1252'])
def test_a_file_saved_in_spanish(services, ana, encoding):
    content = (
        'Date;Ticker;Name;Type;Shares;Price;Currency;Amount\r\n'
        '15/02/2021;NORT.MC;Nortia Energía, S.A.;Buy;1.600;10,35;EUR;16.560\r\n'
        '08/06/2026;HBFN.L;Harbour & Finch PLC;Buy;80;1727,325;GBp;138.186\r\n'
        '03/02/2025;TEF.MC;;Buy;3;1,727;EUR;5,181\r\n'
        ';;;;;;;\r\n'
    )
    plan = services.importing.check(ana, content.encode(encoding)).plan
    assert plan.problems == []
    assert listed(plan.added) == [
        ('NORT.MC', BUY, 1600, 10.35),
        ('HBFN.L', BUY, 80, 1727.325),
        ('TEF.MC', BUY, 3, 1.727),
    ]
    assert plan.added[2].transaction.trade_date == date(2025, 2, 3)


@pytest.mark.parametrize('delimiter', [',', '\t'])
def test_a_file_saved_in_english(services, ana, delimiter):
    lines = [
        TITLES.replace(';', delimiter),
        delimiter.join(['02/15/2021', 'NORT.MC', '"Nortia, S.A."', 'Buy', '"1,600"', '10.35', 'EUR', '"16,560.00"']),
        delimiter.join(['02/03/2025', 'TEF.MC', '', 'buy', '3', '1.727', 'EUR', '5.181']),
    ]
    plan = services.importing.check(ana, '\n'.join(lines).encode()).plan
    assert plan.problems == []
    assert listed(plan.added) == [('NORT.MC', BUY, 1600, 10.35), ('TEF.MC', BUY, 3, 1.727)]
    assert plan.added[1].transaction.trade_date == date(2025, 2, 3)


def test_a_price_that_a_spreadsheet_made_a_thousand_times_larger_is_noticed(check):
    plan = check(row(shares='80', price='1727325', amount='138186'))
    assert problems(plan) == [(2, "the amount 138186 isn't 80 shares × 1727325: correct the one that is wrong")]


def test_the_columns_are_found_by_name(services, ana):
    content = 'amount;CURRENCY;Broker;Price;Shares;Type;Ticker;Date\n45;EUR;Mine;4,5;10;Buy;tef.mc;2025-03-03'
    preview = services.importing.check(ana, content.encode())
    assert listed(preview.plan.added) == [('TEF.MC', BUY, 10, 4.5)]
    assert preview.unused_columns == ['Broker']


def test_the_mark_against_formulas_is_not_part_of_the_ticker(check):
    assert problems(check(row(ticker="'-X.MC"))) == []
    assert list(check(row(ticker="'-X.MC")).missing) == ['-X.MC']


# --- Files that are rejected -----------------------------------------------------


@pytest.mark.parametrize(
    'content, reason',
    [
        (b'', 'has no transactions'),
        (b' \r\n\r\n', 'has no transactions'),
        (TITLES.encode(), 'has no transactions'),
        (f'{TITLES}\n;;;;;;;\n'.encode(), 'has no transactions'),
        (b'%PDF-1.7 ...', "PDF can't be imported"),
        (b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1', 'without a password'),
        (b'\x89PNG\r\n\x1a\n\x00\x00', 'damaged or of another kind'),
        (b'PK\x05\x06' + bytes(18), 'damaged or of another kind'),
        (TITLES.encode('utf-16'), 'damaged or of another kind'),
        (f'{TITLES}\n2025-03-03;"TEF.MC;'.encode(), 'damaged or of another kind'),
        (f'{TITLES}\n{"x" * 200_000}'.encode(), 'damaged or of another kind'),
        (b'Date;Ticker;Shares\n2025-03-03;TEF.MC;1', 'lacks these columns: Type, Price, Currency, Amount'),
        (b'a,b\n1,2', 'lacks these columns: Date, Ticker'),
        (f'{TITLES};price\n'.encode(), 'more than one column called Price'),
        ('\n'.join([TITLES, *['x'] * 5001]).encode(), 'more than 5,000 transactions. Divide it'),
        (f'{TITLES}\n{row()}\n{row(price="4.5")}'.encode(), '"4,5" in row 2 and "4.5" in row 3'),
        (
            f'{TITLES}\n{row("25/02/2021")}\n{row("02/25/2021")}'.encode(),
            '"25/02/2021" in row 2 and "02/25/2021" in row 3',
        ),
    ],
)
def test_files_that_are_rejected(services, ana, content, reason):
    with pytest.raises(FileRejected, match=reason):
        services.importing.check(ana, content)


def test_a_file_with_too_many_tickers_to_download(check):
    rows = [row(ticker=f'NEW{n}.MC') for n in range(51)]
    assert len(check(*rows[:50]).missing) == 50
    with pytest.raises(FileRejected, match='51 tickers whose data has to be downloaded, and at most 50'):
        check(*rows)


# --- Rows that are wrong ---------------------------------------------------------


@pytest.mark.parametrize(
    'wrong, message',
    [
        (row(''), 'the date is missing'),
        (row('soon'), '"soon" is not a date such as 2021-02-15'),
        (row('2026-12-26'), "the date can't be in the future"),
        (row('1999-12-31'), "the date can't be before 01 Jan 2000"),
        (row(ticker=''), 'the ticker is missing'),
        (row(ticker='TEF MC'), '"TEF MC" is not a ticker'),
        (row(ticker='A' * 31), f'"{"A" * 31}" is not a ticker'),
        (row(type_=''), 'the type is missing'),
        (row(type_='Split'), '"Split" is not a type'),
        (row(shares='', amount='0'), 'enter how many shares (more than 0)'),
        (row(shares='0', amount='0'), 'enter how many shares (more than 0)'),
        (row(shares='-10', amount='-45'), 'enter how many shares (more than 0)'),
        (row(shares='0,000000001', amount='0,0000000045'), 'enter how many shares (more than 0)'),  # stored as 0
        (row(price='-4,5', amount='-45'), "the price can't be negative"),
        (row(price='4,5 €'), 'Price: "4,5 €" is not a number'),
        (row(shares='1,2E+05'), 'Shares: "1,2E+05" has lost digits'),
        (row(shares='9' * 13, price='1', amount='9' * 13), "shares and prices can't be more than 1,000,000,000,000"),
        (row(shares='1' * 30, amount='1'), 'out of range'),
        (row(amount=''), 'the amount is missing'),
        (row(amount='0'), "the amount 0 isn't 10 shares"),
        (row(price=''), 'there is an amount but no price'),
        (row(currency=''), 'the currency is missing'),
        (row(currency='USD'), 'TEF.MC is quoted in EUR, not in "USD"'),
        (row(currency='eur'), 'TEF.MC is quoted in EUR, not in "eur"'),
        (row(ticker='HBFN.L', currency='GBP'), 'HBFN.L is quoted in GBp, not in "GBP"'),
        (row('2001-01-02', price='', amount=''), 'there is no TEF.MC price on or before 2001-01-02'),
        (marked('OLMT.MC'), 'there are no transactions of OLMT.MC'),
        (f'{marked()}1', 'has only a date and a ticker'),
    ],
)
def test_rows_that_are_wrong(check, wrong, message):
    plan = check(row(), wrong)
    [(place, reason)] = problems(plan)
    assert (place, message in reason) == (3, True), reason
    assert not plan.ready


def test_every_wrong_row_is_told(check):
    plan = check(row(ticker=''), row(), row('soon'), row(currency='USD'))
    assert [place for place, _ in problems(plan)] == [2, 4, 5]


def test_a_number_and_a_date_with_two_meanings(check):
    ambiguous = row('03/02/2021', shares='1', price='1,727', amount='1,727')
    assert 'can be read in two ways' in problems(check(ambiguous))[0][1]
    plan = check(ambiguous, row('25/02/2021'))  # which tells how both are written
    assert listed(plan.added)[0] == ('TEF.MC', BUY, 1, 1.727)
    assert plan.added[0].transaction.trade_date == date(2021, 2, 3)


def test_pence_have_two_names(check):
    assert problems(check(row(ticker='HBFN.L', currency='GBX'))) == []


def test_a_stock_without_a_known_currency_counts_as_euros(services, check):
    services.tickers.repository.save(stock('ODD.MC', currency=None))
    assert problems(check(row(ticker='ODD.MC'))) == []


# --- What would be added ---------------------------------------------------------


@pytest.mark.parametrize('amount', ['', '0'])
def test_an_empty_price_is_the_close_quoted_that_day(services, check, amount):
    services.tickers.repository.save(stock('SPLT.MC', splits={'2025-06-02': 3.0}))
    plan = check(
        row(ticker='SPLT.MC', price='', amount=amount), row(ticker='SPLT.MC', shares='1', price='30', amount='30')
    )
    assert [(new.transaction.price, new.at_close) for new in plan.added] == [(30, True), (30, False)]


def test_an_empty_price_is_recorded_once_although_the_close_changes(services, ana, check):
    unpriced = row(price='', amount='')
    [new] = check(unpriced).added
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, new.transaction.price)
    services.tickers.repository.save(stock('TEF.MC', close=10.5))
    plan = check(unpriced)
    assert (plan.added, [(n.transaction.price, n.at_close) for n in plan.skipped]) == ([], [(10, False)])
    plan = check(unpriced, row(price='10', amount='100'))  # the one with the price is the recorded one
    assert ([n.written.place.row for n in plan.skipped], [n.written.place.row for n in plan.added]) == ([3], [2])


@pytest.mark.parametrize(
    'price, amount, far_close', [('1727', '5181', 10), ('0,05', '0,15', 10), ('0', '0', None), ('30', '90', None)]
)
def test_a_price_far_from_the_close_is_told(check, price, amount, far_close):
    [new] = check(row(shares='3', price=price, amount=amount)).added
    assert new.far_close == far_close


def test_repeated_columns_are_told_quickly(check):
    with pytest.raises(FileRejected, match='more than one column called Date'):
        check(titles=TITLES + ';Date' * 100_000)


def test_the_largest_amounts_can_be_exported(services, ana):
    services.customers.record(ana, 'TEF.MC', BUY, 1e10, DAY, 1e10)
    assert b';100000000000000000000\r\n' in services.exporting.export(ana, 'csv').content


def test_equal_transactions_are_counted(services, ana, check):
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5)
    plan = check(row(), row())
    assert ([n.written.place.row for n in plan.skipped], [n.written.place.row for n in plan.added]) == ([2], [3])


@pytest.mark.parametrize(
    'different',
    [
        row('2025-03-04'),
        row(type_='Company equity'),
        row(type_='Scrip dividend'),
        row(shares='10,00000001', amount='45'),
        row(price='4,50000001'),
        row(ticker='NORT.MC'),
    ],
)
def test_a_transaction_with_any_difference_is_another_one(services, ana, check, different):
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5)
    plan = check(different)
    assert (len(plan.added), len(plan.skipped)) == (1, 0)


def test_sales_can_come_before_their_purchases_in_the_file(check):
    assert problems(check(row('2025-04-01', type_='Sell'), row())) == []


def test_a_sale_needs_shares_on_its_date(check):
    plan = check(row('2025-03-02', type_='Sell'), row())
    assert problems(plan) == [(None, 'selling 10 TEF.MC on 2025-03-02 but only 0 held')]


def test_a_new_sale_can_leave_a_recorded_one_without_shares(services, ana, check):
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5)
    services.customers.record(ana, 'TEF.MC', SELL, 8, date(2025, 5, 5), 5)
    plan = check(row('2025-04-01', type_='Sell', shares='5', amount='22,5'))
    assert problems(plan) == [(None, 'selling 8 TEF.MC on 2025-05-05 but only 5 held')]


def test_sales_count_the_shares_of_splits(services, check):
    services.tickers.repository.save(stock('SPLT.MC', splits={'2025-06-02': 3.0}))
    bought = row(ticker='SPLT.MC')
    assert problems(check(bought, row('2025-07-01', 'SPLT.MC', 'Sell', '30', '1', amount='30'))) == []
    assert 'only 30 held' in problems(check(bought, row('2025-07-01', 'SPLT.MC', 'Sell', '31', '1', amount='31')))[0][1]


def test_sales_wait_until_the_rows_of_their_ticker_are_right(check):
    plan = check(row(shares='ten'), row('2025-04-01', type_='Sell'))
    assert [place for place, _ in problems(plan)] == [2]  # the sale isn't wrong: its purchase is


def test_tickers_that_are_not_stored_have_to_be_downloaded_first(check):
    plan = check(row(), row(ticker='new.mc'), row('2025-04-01', 'NEW.MC', 'Sell'), marked('NEW.MC'))
    assert {symbol: [t.place.row for t in rows] for symbol, rows in plan.missing.items()} == {'NEW.MC': [3, 4]}
    assert problems(plan) == [] and not plan.ready


def test_a_missing_exchange_rate_is_told(services, ana):
    services.tickers.repository.save(stock('SWISS.SW', currency='CHF'))
    content = f'{TITLES}\n{row(ticker="SWISS.SW", currency="CHF")}'.encode()
    preview = services.importing.check(ana, content)
    assert preview.missing_rates == ['CHFEUR=X'] and preview.plan.ready


# --- Dividends -------------------------------------------------------------------


def test_marked_dividends(services, ana, check):
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5)
    for day, kind in (('2025-06-02', CASH), ('2024-06-03', CASH)):
        services.customers.set_dividend_kind(ana, 'TEF.MC', date.fromisoformat(day), kind)
    plan = check(
        marked(),
        marked(type_='Dividend in shares', day='2024-06-03'),
        marked(day='2023-06-05'),
        marked(day='2023-06-05'),
    )
    assert problems(plan) == [] and plan.ready
    rows = [
        [new.written.place.row for new in new_choices]
        for new_choices in (plan.choices_skipped, plan.choices_kept, plan.choices_added)
    ]
    assert rows == [[2], [3], [4]]
    assert plan.choices_skipped[0].has_dividend and not plan.choices_added[0].has_dividend


def test_two_opposite_marks_of_a_dividend(check):
    plan = check(row(), marked(), marked(type_='Dividend in shares'))
    assert problems(plan) == [(4, 'row 3 says the opposite of this dividend')]


# --- Recorded with another type --------------------------------------------------


@pytest.mark.parametrize(
    'type_, written',
    [
        (TransactionType.COMPANY_EQUITY, 'Buy'),
        (TransactionType.SCRIP, 'Buy'),
        (TransactionType.BUY, 'Scrip dividend'),
        (TransactionType.BUY, 'Company equity'),
    ],
)
def test_one_recorded_with_another_type_is_told_and_added(services, ana, check, type_, written):
    recorded = services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5)
    services.customers.change_type(ana, recorded.id, type_)
    plan = check(row(type_=written))
    assert [new.recorded_as for new in plan.added] == [type_]
    assert plan.ready and not plan.skipped


def test_those_recorded_with_another_type_are_counted(services, ana, check):
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5)
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5, scrip_dividend=True)
    plan = check(row(), row(), row())  # one is the recorded purchase and another may be the scrip dividend
    assert len(plan.skipped) == 1
    assert [new.recorded_as for new in plan.added] == [TransactionType.SCRIP, None]


@pytest.mark.parametrize('changes', [{'day': '2025-03-04'}, {'shares': '9', 'amount': '40,5'}, {'ticker': 'NORT.MC'}])
def test_one_that_differs_in_something_else_is_only_new(services, ana, check, changes):
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5, scrip_dividend=True)
    assert [new.recorded_as for new in check(row(**changes)).added] == [None]


def test_without_a_price_it_is_compared_without_it(services, ana, check):
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5, scrip_dividend=True)
    [new] = check(row(price='', amount='')).added
    assert (new.recorded_as, new.transaction.price) == (TransactionType.SCRIP, 10)


def test_a_type_changed_after_the_preview_stops_the_import(services, ana):
    recorded = services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5, company_equity=True)
    content = content_of(row())
    agreed = services.importing.check(ana, content).plan.fingerprint
    services.customers.change_type(ana, recorded.id, TransactionType.SCRIP)
    with pytest.raises(ImportChanged):
        services.importing.record(ana, content, agreed)
    services.importing.record(ana, content, services.importing.check(ana, content).plan.fingerprint)
    assert len(services.customers.transactions(ana)) == 2


# --- Those that look like the shares of a split ----------------------------------

SPLIT_DAY = date(2020, 11, 16)
BEFORE_SPLIT = date(2020, 1, 13)
SAME_SHARES = row('2020-12-03', 'SAN.MC', shares='260', price='2,4', amount='624')


@pytest.fixture
def ana_with_a_split(services, ana):
    """Its split adds 260 shares to her 6,000."""
    services.tickers.repository.save(stock('SAN.MC', splits={'2020-11-16': 1.043478}))
    services.customers.record(ana, 'SAN.MC', BUY, 6000, BEFORE_SPLIT, 2)
    return ana


def alike(plan):
    assert plan.ready
    return [new.like_split for new in plan.added]


def test_the_shares_of_a_split_are_marked_and_then_asked_about(services, ana_with_a_split, check, import_file):
    plan = check(row(), SAME_SHARES)
    assert alike(plan) == [None, SPLIT_DAY]
    import_file(content_of(row(), SAME_SHARES), ana_with_a_split)
    recorded, splits = services.customers.recorded_and_splits(ana_with_a_split)
    [(split, purchase)] = split_questions(recorded, splits).items()
    assert (split, purchase.shares) == (('SAN.MC', SPLIT_DAY), 260)


def test_the_purchases_before_the_split_can_be_in_the_file_too(services, ana, check):
    services.tickers.repository.save(stock('SAN.MC', splits={'2020-11-16': 1.043478}))
    before = row('2020-01-13', 'SAN.MC', shares='6000', price='2', amount='12000')
    assert alike(check(SAME_SHARES, before)) == [SPLIT_DAY, None]


@pytest.mark.parametrize('counted', [True, False])
def test_with_a_choice_already_made_nothing_is_marked(services, ana_with_a_split, check, counted):
    services.customers.count_split(ana_with_a_split, 'SAN.MC', SPLIT_DAY, counted)
    assert alike(check(SAME_SHARES)) == [None]


@pytest.mark.parametrize(
    'other', [{'shares': '400', 'amount': '960'}, {'day': '2021-03-01'}, {'day': '2020-11-13'}, {'type_': 'Sell'}]
)
def test_others_are_not_marked(ana_with_a_split, check, other):
    written = {'day': '2020-12-03', 'ticker': 'SAN.MC', 'shares': '260', 'price': '2,4', 'amount': '624', **other}
    assert alike(check(row(**written))) == [None]


def test_only_the_one_that_the_page_will_ask_about_is_marked(services, ana_with_a_split, check):
    assert alike(check(SAME_SHARES, SAME_SHARES)) == [SPLIT_DAY, None]
    services.customers.record(ana_with_a_split, 'SAN.MC', BUY, 260, date(2020, 11, 20), 2)
    assert alike(check(SAME_SHARES)) == [None]  # the recorded one is older


def test_a_mark_that_appears_after_the_preview_stops_the_import(services, ana):
    services.tickers.repository.save(stock('SAN.MC', splits={'2020-11-16': 1.043478}))
    content = content_of(SAME_SHARES)
    agreed = services.importing.check(ana, content).plan.fingerprint
    services.customers.record(ana, 'SAN.MC', BUY, 6000, BEFORE_SPLIT, 2)  # now its split adds shares
    with pytest.raises(ImportChanged):
        services.importing.record(ana, content, agreed)
    assert len(services.customers.repository.transactions(ana.id)) == 1


# --- What the customer agrees to -------------------------------------------------


def test_the_fingerprint_changes_with_what_would_be_done(services, ana, check):
    first = check(row(), marked()).fingerprint
    assert check(row(), marked()).fingerprint == first
    services.customers.record(ana, 'NORT.MC', BUY, 1, DAY, 1)  # it has nothing to do with the file
    assert check(row(), marked()).fingerprint == first
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5)
    second = check(row(), marked()).fingerprint
    services.customers.set_dividend_kind(ana, 'TEF.MC', date(2025, 6, 2), SCRIP)
    assert len({first, second, check(row(), marked()).fingerprint}) == 3


# --- Recording it ----------------------------------------------------------------


def content_of(*rows):
    return '\n'.join([TITLES, *rows]).encode()


def state(services, customer):
    customers = services.customers
    return customers.transactions(customer), customers.dividend_kinds(customer), customers.watchlist(customer)


@pytest.fixture
def import_file(services, ana):
    def imported(content, customer=ana):
        agreed = services.importing.check(customer, content).plan.fingerprint
        return services.importing.record(customer, content, agreed)

    return imported


@pytest.mark.parametrize('extension', ['csv', 'xlsx'])
def test_an_imported_portfolio_has_the_same_figures(services, ana, import_file, extension):
    record_sample_portfolio(services, ana)
    services.tickers.repository.save(stock('SPLT.MC', dividends={'2025-02-03': 0.2}, splits={'2025-06-02': 3.0}))
    services.customers.record(ana, 'SPLT.MC', BUY, 100, date(2024, 1, 8), 10)
    services.customers.record(ana, 'SPLT.MC', BUY, 5, date(2025, 2, 20), 10)  # recognized as scrip
    luis = services.customers.sign_in(LUIS)
    content = services.exporting.export(ana, extension).content
    import_file(content, luis)
    hers, his = (services.portfolio.history(customer, 'max') for customer in (ana, luis))
    assert his.holdings == hers.holdings and his.payments == hers.payments and his.growth == hers.growth
    assert (his.total_gain, his.scrip_value) == (hers.total_gain, hers.scrip_value)
    assert services.exporting.export(luis, 'csv').content == services.exporting.export(ana, 'csv').content
    assert not services.importing.check(luis, content).plan.ready


def test_a_change_after_the_preview_stops_the_import(services, ana):
    content = content_of(row())
    agreed = services.importing.check(ana, content).plan.fingerprint
    services.customers.record(ana, 'TEF.MC', BUY, 10, DAY, 4.5)
    before = state(services, ana)
    with pytest.raises(ImportChanged):
        services.importing.record(ana, content, agreed)
    assert state(services, ana) == before


def test_a_change_while_it_is_being_checked_stops_the_import(services, ana, monkeypatch):
    content, check = content_of(row()), services.importing.check
    agreed = check(ana, content).plan.fingerprint

    def slow_check(*args):
        preview = check(*args)
        services.customers.record(ana, 'NORT.MC', BUY, 1, DAY, 1)
        return preview

    monkeypatch.setattr(services.importing, 'check', slow_check)
    with pytest.raises(ImportChanged):
        services.importing.record(ana, content, agreed)
    assert [t.symbol for t in services.customers.transactions(ana)] == ['NORT.MC']


def test_confirming_twice_records_once(services, ana):
    content = content_of(row())
    agreed = services.importing.check(ana, content).plan.fingerprint
    services.importing.record(ana, content, agreed)
    with pytest.raises(ImportChanged):
        services.importing.record(ana, content, agreed)
    assert len(services.customers.transactions(ana)) == 1


@pytest.mark.parametrize('wrong', [row(shares='x'), row(ticker='NEW.MC'), row('2025-01-01', type_='Sell')])
def test_a_file_that_is_not_ready_records_nothing(services, ana, import_file, wrong):
    with pytest.raises(ImportChanged):
        import_file(content_of(row(ticker='NORT.MC'), wrong))
    assert state(services, ana) == ([], {}, [])


def test_a_failure_halfway_records_nothing(services, ana, import_file, monkeypatch):
    def fails(*args):
        raise RuntimeError('disk full')

    monkeypatch.setattr(services.customers.repository, 'set_dividend_kind', fails)
    with pytest.raises(RuntimeError):
        import_file(content_of(row(), marked()))
    assert state(services, ana) == ([], {}, [])


def test_downloading_a_ticker_follows_nothing():
    swiss = stock('SWISS.SW', currency='CHF')
    services = in_memory_services({'SWISS.SW': swiss, 'ODD.MC': stock('ODD.MC', currency=None)})
    ana = services.customers.sign_in(ANA)
    assert services.importing.download(' swiss.sw ') == 'SWISS.SW'  # without its exchange rate, which isn't known
    assert services.customers.watchlist(ana) == []
    with pytest.raises(TickerNotFound):
        services.importing.download('NOPE')
    with pytest.raises(MarketDataUnavailable) as raised:
        services.importing.download('ODD.MC')
    assert raised.value.reason == 'incomplete' and services.tickers.last_updated('ODD.MC') is None
    assert services.customers.watch(ana, 'ODD.MC') == 'ODD.MC'  # following it doesn't need the currency
