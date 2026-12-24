"""What the API receives and returns. Figures are values, not text: the client formats them. Rates are fractions unless
their name ends in `_pct`. A missing value, also a NaN, is sent as null."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Model(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Error(Model):
    code: Literal['not_signed_in', 'forbidden_origin', 'not_found', 'ticker_not_found', 'oversold',
                  'exchange_rate_not_loaded', 'invalid_input', 'storage_unavailable', 'internal']
    message: str


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------

class Account(Model):
    display_name: str
    name: str | None
    email: str
    created_at: datetime | None
    last_login_at: datetime | None


class SessionState(Model):
    sign_in_configured: bool
    customer: Account | None  # None: nobody is signed in
