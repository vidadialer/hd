from .base_page import BasePage
import pandas as pd

class PatientsPage(BasePage):
    def __init__(self, page):
        super().__init__(page)
        self.url = "/pacientes"

    def navigate(self):
        """Navigates to the Patients page."""
        # If we are already on the page, do nothing (or reload if needed)
        if self.url not in self.page.url:
            # We might need to click the menu item instead of direct URL navigation
            # based on how the SPA works, but let's try direct navigation first
            # or click the link as we did in exploration
            try:
                self.page.click("text=Pacientes")
            except:
                # Fallback to direct URL if click fails or we are not on dashboard
                full_url = f"https://vidadial.app{self.url}"
                self.page.goto(full_url)
        
        self.wait_for_load()

    def wait_for_load(self):
        """Waits for the patient table to be ready."""
        # Wait for network to be idle (data fetched)
        self.page.wait_for_load_state("networkidle")
        # Wait for the table itself to be present
        self.page.wait_for_selector("table[role='table']", timeout=15000)

    def select_status(self, status_value):
        """
        Selects a patient status from the dropdown.
        status_value: The value attribute of the option (e.g., '1' for En tratamiento).
        """
        self.page.select_option("#estadopaciente_id", str(status_value))
        # Wait for the update to happen
        self.page.wait_for_timeout(1000) # Small delay to ensure trigger
        self.wait_for_load()

    def is_next_page_enabled(self):
        """Checks if the 'Siguiente' button is enabled."""
        next_btn = self.page.locator("button", has_text="Siguiente")
        if not next_btn.is_visible():
            return False
        return not next_btn.is_disabled()

    def next_page(self):
        """Clicks the 'Siguiente' button."""
        self.page.locator("button", has_text="Siguiente").click()
        self.wait_for_load()
        self.page.wait_for_timeout(1000) # Wait for table refresh

    def get_patient_list(self):
        """
        Scrapes the patient list from the CURRENT page of the table.
        Returns a list of dictionaries containing patient data.
        """
        self.wait_for_load()
        
        patients = []
        
        # Check if tbody is visible
        tbody = self.page.locator("tbody[role='rowgroup']")
        if not tbody.is_visible():
            return []

        # Use Playwright locators to find rows
        rows = tbody.locator("tr[role='row']")
        count = rows.count()
        
        for i in range(count):
            row = rows.nth(i)
            cells = row.locator("td")
            
            # Ensure we have enough columns
            if cells.count() < 7:
                continue
                
            # Extract data using Playwright
            run = cells.nth(0).inner_text().strip()
            name = cells.nth(1).inner_text().strip()
            paternal_surname = cells.nth(2).inner_text().strip()
            maternal_surname = cells.nth(3).inner_text().strip()
            surnames = f"{paternal_surname} {maternal_surname}".strip()
            
            monitor_cell = cells.nth(4)
            monitor_spans = monitor_cell.locator("span")
            
            monitor = ""
            secuencia = ""
            turno = ""
            
            if monitor_spans.count() >= 3:
                # Span 0: Monitor (e.g., "M-6")
                raw_monitor = monitor_spans.nth(0).inner_text().strip()
                monitor = raw_monitor.replace("M-", "")
                if monitor.isdigit() and len(monitor) == 1:
                    monitor = f"0{monitor}"
                
                # Span 1: Sequence (e.g., "M-J-S")
                raw_seq = monitor_spans.nth(1).inner_text().strip()
                secuencia = raw_seq.replace("-", "")
                
                # Span 2: Turn (e.g., "Tarde")
                turno = monitor_spans.nth(2).inner_text().strip()
            else:
                # Fallback if structure is different
                monitor_text = monitor_cell.inner_text().strip()
                # Try to parse if possible, or just leave empty/raw
                # For now, let's just leave them empty or put raw in one
                pass

            status = cells.nth(5).inner_text().strip()
            
            # Extract Ficha ID/URL
            ficha_link = cells.nth(6).locator("a").first
            ficha_url = ficha_link.get_attribute("href") if ficha_link.count() > 0 else None
            
            ficha_id = None
            if ficha_url:
                # URL format: /pacientes/527/
                parts = ficha_url.strip('/').split('/')
                if parts:
                    ficha_id = parts[-1]
            
            patient_data = {
                'run': run,
                'nombres': name,
                'apellidos': surnames,
                'monitor': monitor,
                'secuencia': secuencia,
                'turno': turno,
                'estado': status,
                'ficha_id': ficha_id,
                'ficha_url': ficha_url
            }
            patients.append(patient_data)
            
        return patients
