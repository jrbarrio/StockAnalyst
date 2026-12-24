"""Entry point of the app for the UI tests."""
import app
from tests.ui.services import in_memory_services

app.build_services = in_memory_services
app.main()
