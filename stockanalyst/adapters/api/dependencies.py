"""What the routes need from each request."""

from typing import Annotated, Any

from fastapi import Depends, Header, Request

from stockanalyst.adapters.api.errors import CustomerChanged, NotSignedIn
from stockanalyst.domain.customers import Customer


def app_services(request: Request):
    return request.app.state.services


Services = Annotated[Any, Depends(app_services)]  # bootstrap.Services, which only the entry point imports


def customer_or_none(request: Request, services: Services, x_customer: Annotated[int | None, Header()] = None):
    """The customer of the session. They are looked up every time, by what identifies them at Google: their number could
    be somebody else's after restoring a backup.

    `x_customer` is the number of the customer that the page shows. The browser's tabs share the cookie, so it can belong
    to somebody who has signed in since then in another tab."""
    session = request.session
    if 'subject' not in session:
        return None
    customer = services.customers.find(session['provider'], session['subject'])
    if customer and x_customer not in (None, customer.id):
        raise CustomerChanged
    return customer


VisitingCustomer = Annotated[Customer | None, Depends(customer_or_none)]


def signed_in_customer(customer: VisitingCustomer):
    if customer is None:
        raise NotSignedIn
    return customer


SignedInCustomer = Annotated[Customer, Depends(signed_in_customer)]
