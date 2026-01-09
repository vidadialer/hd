"""Browser factory - Inicialización centralizada de Playwright"""

from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page, Playwright
from typing import Optional, Dict, Any
import logging

from .config import get_config


class BrowserFactory:
    """Factory para crear instancias de Playwright con configuración estándar"""

    def __init__(self):
        self.config = get_config()
        self.logger = logging.getLogger(__name__)
        self._playwright: Optional[Playwright] = None

    def __enter__(self):
        """Context manager entry"""
        self._playwright = sync_playwright().start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - cleanup"""
        if self._playwright:
            self._playwright.stop()
            self._playwright = None

    def create_browser(self, headless: bool = True, **kwargs) -> Browser:
        """
        Crea y retorna una instancia de Chromium

        Args:
            headless: Si True, ejecuta en modo headless
            **kwargs: Argumentos adicionales para launch()

        Returns:
            Browser instance

        Example:
            with BrowserFactory() as factory:
                browser = factory.create_browser(headless=True)
                # ... usar browser
        """
        if not self._playwright:
            raise RuntimeError("BrowserFactory debe usarse como context manager")

        self.logger.debug(f"Creando browser (headless={headless})")

        return self._playwright.chromium.launch(
            headless=headless,
            **kwargs
        )

    def create_context(
        self,
        browser: Browser,
        use_session: bool = True,
        **kwargs
    ) -> BrowserContext:
        """
        Crea contexto de navegador con sesión guardada si existe

        Args:
            browser: Instancia del browser
            use_session: Si True, carga storage_state desde state.json
            **kwargs: Argumentos adicionales para new_context()

        Returns:
            BrowserContext instance

        Example:
            with BrowserFactory() as factory:
                browser = factory.create_browser()
                context = factory.create_context(browser, use_session=True)
                page = context.new_page()
        """
        context_kwargs: Dict[str, Any] = {}

        if use_session and self.config.state_file.exists():
            context_kwargs['storage_state'] = str(self.config.state_file)
            self.logger.info(f"Cargando sesión desde {self.config.state_file}")
        elif use_session:
            self.logger.warning(
                f"Sesión solicitada pero {self.config.state_file} no existe"
            )

        # Merge con kwargs adicionales
        context_kwargs.update(kwargs)

        return browser.new_context(**context_kwargs)

    @staticmethod
    def create_page_with_session(headless: bool = True) -> tuple[Browser, BrowserContext, Page]:
        """
        Atajo: Crea browser + context + page en un solo paso

        Args:
            headless: Si True, ejecuta en modo headless

        Returns:
            Tuple (browser, context, page)

        Example:
            with BrowserFactory() as factory:
                browser, context, page = factory.create_page_with_session()
                page.goto("https://example.com")
        """
        factory = BrowserFactory()
        factory._playwright = sync_playwright().start()

        browser = factory.create_browser(headless=headless)
        context = factory.create_context(browser, use_session=True)
        page = context.new_page()

        return browser, context, page


def create_authenticated_page(headless: bool = True) -> tuple[Playwright, Browser, BrowserContext, Page]:
    """
    Función de conveniencia: Crea página autenticada lista para usar

    Args:
        headless: Si True, ejecuta en modo headless

    Returns:
        Tuple (playwright, browser, context, page)

    Example:
        p, browser, context, page = create_authenticated_page()
        page.goto("https://vidadial.app/dashboard")
        # ... hacer scraping
        browser.close()
        p.stop()
    """
    config = get_config()
    p = sync_playwright().start()
    browser = p.chromium.launch(headless=headless)

    context_kwargs = {}
    if config.state_file.exists():
        context_kwargs['storage_state'] = str(config.state_file)

    context = browser.new_context(**context_kwargs)
    page = context.new_page()

    return p, browser, context, page
