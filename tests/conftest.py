import pytest


@pytest.fixture
def meanwhile(monkeypatch):
    """Makes another change just after what is recorded is read, as another tab can."""

    def arrange(customers, change):
        repository = customers.repository
        read = repository.split_choices  # the last thing to be read

        def read_once(customer_id):
            choices = read(customer_id)
            monkeypatch.setattr(repository, 'split_choices', read)
            change()
            return choices

        monkeypatch.setattr(repository, 'split_choices', read_once)

    return arrange


@pytest.fixture
def ana(services):
    from tests.portfolios import ANA  # here, as pytest reads this file before it starts the other processes

    return services.customers.sign_in(ANA)
