"""The changes of each customer, one after another."""

from contextlib import contextmanager
from threading import Lock, RLock

from stockanalyst.domain.errors import ChangesBusy

MOST_AT_ONCE = 4  # changes of one customer: the one being made and those waiting, each in a thread of the server


class CustomerTurns:
    """A change that is saved makes any other being prepared for the same customer start again. Without turns, many at once
    would take the time of their number squared, and delay every customer."""

    def __init__(self):
        self._guard = Lock()
        self._turns = {}  # customer id -> [lock, how many have it or wait for it]

    @contextmanager
    def turn(self, customer_id):
        """Waits for the changes of the customer that came before. Raises ChangesBusy if there are too many."""
        with self._guard:
            turn = self._turns.setdefault(customer_id, [RLock(), 0])
            if turn[1] >= MOST_AT_ONCE:
                raise ChangesBusy
            turn[1] += 1
        try:
            with turn[0]:
                yield
        finally:
            with self._guard:
                turn[1] -= 1
                if not turn[1]:
                    del self._turns[customer_id]
