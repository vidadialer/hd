from .base_page import BasePage

class DashboardPage(BasePage):
    def __init__(self, page):
        super().__init__(page)
        self.welcome_message = "text=Welcome" # Example selector
        
    def is_loaded(self):
        return self.page.is_visible(self.welcome_message)
        
    # Add methods for specific dashboard actions here
    def navigate_to_scraper(self):
        # Placeholder for navigation logic
        pass
