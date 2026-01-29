"""Pages modules - Selectores Playwright"""

from .base_page import BasePage
from .sala_page import SalaPage
from .session_page import SessionPage
from .ficha_page import FichaPage
from .patients_page import PatientsPage
from .dashboard_page import DashboardPage
from .examenes_form_page import ExamenesFormPage

__all__ = [
    'BasePage',
    'SalaPage',
    'SessionPage',
    'FichaPage',
    'PatientsPage',
    'DashboardPage',
    'ExamenesFormPage'
]
