"""Entry point of the app for the UI tests."""

from unittest.mock import patch

import app
from tests.ui.services import in_memory_services

with patch.object(app, 'build_services', in_memory_services):
    app.main()
