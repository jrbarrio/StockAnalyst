"""Entry point of the API and the React client for the UI tests."""
import api
from tests.ui.services import in_memory_services

api.build_services = in_memory_services
api.main()
