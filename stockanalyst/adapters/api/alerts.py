"""The followed tickers against the entry criteria."""

from fastapi import APIRouter

from stockanalyst.adapters.api.dependencies import Services, SignedInCustomer
from stockanalyst.adapters.api.schemas import Alert, Alerts, AlertTotals, Screen
from stockanalyst.domain.screening import FUNDAMENTAL, MIN_TIMING, TIMING, totals

router = APIRouter(prefix='/api/alerts')


@router.get('')
def alerts(customer: SignedInCustomer, services: Services) -> Alerts:
    """Best matches first."""
    ranked = services.customers.alerts(customer)
    return Alerts(
        alerts=[
            Alert(symbol=a.symbol, name=a.name, owned=a.owned, entry_signal=a.entry_signal, screen=screen(a.screen))
            for a in ranked
        ],
        totals=AlertTotals.model_validate(totals(ranked)),
    )


def screen(result):
    return Screen(
        verdict=result.verdict,
        criteria=result.criteria,
        min_timing=MIN_TIMING,
        fundamentals_met=result.met(FUNDAMENTAL),
        fundamentals=len(result.group(FUNDAMENTAL)),
        timing_met=result.met(TIMING),
        timing=len(result.group(TIMING)),
    )
