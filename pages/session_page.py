from .base_page import BasePage
from playwright.sync_api import Page
import re
import time

class SessionPage(BasePage):
    def __init__(self, page: Page):
        super().__init__(page)
        self.base_url = "https://vidadial.app"

    def navigate_to_session(self, url_destino: str):
        """Navigate to a specific session page using url_destino."""
        # Construct full URL from url_destino (e.g., "/hemodialisis/?fecha=18-12-2025&monitor_id=14&turno_id=1")
        if url_destino.startswith("http"):
            session_url = url_destino
        else:
            session_url = f"{self.base_url}{url_destino}"

        self.page.goto(session_url)
        self.page.wait_for_load_state("networkidle")
        time.sleep(1)

    def write_medical_note(self, note_text: str, append: bool = False):
        """
        Writes a medical note in the session page.
        """
        # 1. Click button to open modal
        # page.locator("div").filter(has_text=re.compile(r"^VISITA MÉDICA:$")).locator("span").click()
        try:
            self.page.locator("div").filter(has_text=re.compile(r"^VISITA MÉDICA:$")).locator("span").click()
        except Exception as e:
            print(f"Error opening medical note modal: {e}")
            return False

        # 2. Focus field and fill note
        # page.locator("#visita_medica").fill("Acá se va a escribir la nota médica")
        try:
            # Wait for modal to appear
            self.page.wait_for_selector("#visita_medica", state="visible", timeout=5000)
            
            # Scroll into view and focus the textarea
            textarea = self.page.locator("#visita_medica")
            textarea.scroll_into_view_if_needed()
            textarea.focus()
            time.sleep(0.2)  # Brief pause after focus
            
            # Fill the note
            if append:
                existing_text = textarea.input_value()
                if existing_text:
                    new_text = f"{existing_text}\n\n{note_text}"
                else:
                    new_text = note_text
                textarea.fill(new_text)
            else:
                textarea.fill(note_text)
        except Exception as e:
            print(f"Error filling medical note: {e}")
            return False

        # ==========================================
        # MODE: TESTING (SAFE)
        # ==========================================
        # In this mode, we DO NOT save changes. We just close the modal to verify the flow.
        # To switch to PRODUCTION, comment out this block and uncomment the PRODUCTION block below.
        
        # 3. Close modal (Test Mode)
        """
        try:
            # Try clicking the close icon using the provided XPath
            close_icon = self.page.locator("xpath=/html/body/div[13]/div/div/div/div[1]/svg/path")
            if close_icon.is_visible(timeout=3000):
                close_icon.click()
                print("  [TEST MODE] Closed modal via X icon.")
            else:
                raise Exception("Close icon not visible")
        except Exception as e:
            print(f"  [TEST MODE] Could not close via X icon ({e}), trying click outside...")
            # Fallback: Click outside the modal to close it
            self.page.mouse.click(10, 10)
            print("  [TEST MODE] Clicked outside modal.")
        """

        # ==========================================
        # MODE: PRODUCTION (ACTIVE)
        # ==========================================
        # Uncomment this block to actually SAVE changes.
        # ------------------------------------------
        # 3. Click save
        try:
            self.page.get_by_role("button", name="Guardar cambios").click()
        except Exception as e:
            print(f"Error clicking save button: {e}")
            return False
        
        # 4. Confirm OK
        try:
            # Wait for confirmation dialog
            self.page.get_by_role("button", name="OK").click()
        except Exception as e:
            print(f"Error clicking OK button: {e}")
            return False
        return True

    def _parse_value_unit(self, text):
        """
        Parse a string to separate value and unit.
        Examples:
        - "145.3 Kg" -> {"value": "145.3", "unit": "Kg"}
        - "138 mEq/l" -> {"value": "138", "unit": "mEq/l"}
        - "300 ml/min" -> {"value": "300", "unit": "ml/min"}
        - "E210" -> {"value": "E210", "unit": ""}
        - "12 usos" -> {"value": "12", "unit": "usos"}
        """
        if not text or not text.strip():
            return {"value": "", "unit": ""}

        text = text.strip()

        # Pattern: number (with optional decimal) followed by space and unit
        # Also handles negative numbers and percentages
        match = re.match(r'^(-?\d+(?:[.,]\d+)?)\s*(.*)$', text)

        if match:
            value = match.group(1)
            unit = match.group(2).strip()
            return {"value": value, "unit": unit}

        # If no number found, treat entire text as value with no unit
        return {"value": text, "unit": ""}

    def _find_all_sections(self):
        """Find all section containers with their titles."""
        sections = []

        # Find all section containers
        section_containers = self.page.locator("div.rounded.border-indigo-400").all()

        for container in section_containers:
            # Find title within this container
            title_elem = container.locator("p.font-extrabold").first
            if title_elem.count() > 0:
                title = title_elem.inner_text().strip()
                sections.append((title, container))

        return sections

    def _extract_two_column_data(self, section_element, parse_units=True):
        """
        Extract key-value pairs from two-column layout.
        If parse_units=True, separates values and units into {"value": "", "unit": ""}
        """
        data = {}

        # Find all rows with flex-row class
        rows = section_element.locator("div.flex-row").all()

        for row in rows:
            # Get both columns
            cols = row.locator("div.w-1\\/2, div.w-full").all()
            if len(cols) >= 2:
                key = cols[0].inner_text().strip().rstrip(":")
                value_text = cols[1].inner_text().strip()
                if key and value_text:
                    if parse_units:
                        data[key] = self._parse_value_unit(value_text)
                    else:
                        data[key] = value_text

        return data

    def _extract_textarea_content(self, section_element):
        """Extract textarea content within a section."""
        textarea = section_element.locator("textarea").first
        if textarea.count() > 0:
            try:
                textarea.focus()
                time.sleep(0.1)
                return textarea.input_value()
            except:
                pass
        return ""

    def _extract_peso_signos(self, section_element):
        """Extract peso y signos vitales con sus dos sub-secciones, separando valores y unidades."""
        data = {
            "pesos": {},
            "signos_vitales": {}
        }

        # This section has two sub-containers
        sub_containers = section_element.locator("div.border-indigo-200.bg-white").all()

        if len(sub_containers) >= 2:
            # First container: pesos (parse units)
            data["pesos"] = self._extract_two_column_data(sub_containers[0], parse_units=True)
            # Second container: signos vitales (parse units)
            data["signos_vitales"] = self._extract_two_column_data(sub_containers[1], parse_units=True)

        return data

    def _extract_treatment_table(self, section_element):
        """Extract treatment records table."""
        table = section_element.locator("table").first
        if table.count() == 0:
            return []

        # Get headers
        headers = table.locator("thead th").all_inner_texts()

        # Get rows
        rows_data = []
        table_rows = table.locator("tbody tr").all()

        for row in table_rows:
            cells = row.locator("td").all_inner_texts()
            if cells:
                row_dict = {}
                for i, header in enumerate(headers):
                    if i < len(cells):
                        row_dict[header] = cells[i]
                rows_data.append(row_dict)

        return rows_data

    def _extract_pauta_seguridad(self, section_element):
        """Extract security checklist items, filtering out empty items."""
        items = []

        rows = section_element.locator("div.flex-row").all()

        for row in rows:
            cols = row.locator("div").all()
            if len(cols) >= 2:
                item_name = cols[0].inner_text().strip().rstrip(":")

                # Skip empty items
                if not item_name:
                    continue

                # Check if checkbox is checked
                checkbox = cols[1].locator("input[type='checkbox']").first
                is_checked = False
                if checkbox.count() > 0:
                    is_checked = checkbox.is_checked()

                # Get personnel name
                personnel = ""
                personnel_div = cols[1].locator("div.bg-green-100").first
                if personnel_div.count() > 0:
                    personnel = personnel_div.inner_text().strip()

                items.append({
                    "item": item_name,
                    "checked": is_checked,
                    "personnel": personnel
                })

        return items

    def _extract_basic_fields(self):
        """Extract basic patient fields as backup (RUT, nombre, apellidos, etc)."""
        labels = self.page.locator("label").all()
        fields = {}

        for label in labels:
            key = label.inner_text().strip()
            if not key:
                continue

            # Remove trailing colon from key
            key = key.rstrip(":")

            # Rename RUN to RUT
            if key == "RUN":
                key = "RUT"

            # Skip button labels
            if key in ["Ver ficha Paciente", "Historial de hemodialisis", "Sala dialisis"]:
                continue

            value = ""

            # Try sibling span/div
            sibling = label.locator("xpath=following-sibling::*[1]")
            if sibling.count() > 0:
                sibling_text = sibling.inner_text().strip()
                # Avoid capturing nested labels
                if sibling_text and not sibling.locator("label").count():
                    value = sibling_text

            # Try parent's input/select
            if not value:
                parent = label.locator("xpath=..")
                inp = parent.locator("input, select").first
                if inp.count() > 0:
                    tag = inp.evaluate("el => el.tagName")
                    if tag == "SELECT":
                        # Get selected option
                        selected = inp.locator("option[selected]")
                        if selected.count() > 0:
                            value = selected.inner_text()
                        else:
                            value = inp.input_value()
                    else:
                        value = inp.input_value() or ""

            # Try container text
            if not value:
                container = label.locator("xpath=ancestor::div[1]")
                if container.count() > 0:
                    full_text = container.inner_text().strip()
                    if full_text.startswith(key):
                        value = full_text[len(key):].strip().lstrip(":")

            if value:
                fields[key] = value

        return fields

    def scrape_session_details(self):
        """
        Scrapes details from the current session page.
        Selects 'Todos' to show all content at once, then extracts all data.
        Returns a structured dictionary with all sections.
        """
        all_data = {
            "informacion_general": {},
            "peso_signos_vitales": {},
            "pauta_seguridad": [],
            "medicamentos_acceso": {},
            "registro_tratamiento": [],
            "visita_medica": "",
            "visita_enfermeria": "",
            "visita_nutricionista": "",
            "pauta_acceso_vascular": {},
            "reacciones_adversas": [],
            "informacion_final": {},
            "personal": {}
        }

        # Wait for page to load
        try:
            self.page.wait_for_selector("select", timeout=5000)
        except:
            print("Warning: No select dropdown found on session page.")
            return all_data

        # Select "Todos" to show all sections at once
        try:
            dropdown = self.page.locator("select").first
            if dropdown.count() > 0:
                dropdown.select_option(label="Todos")
                time.sleep(1)  # Wait for content to expand
        except Exception as e:
            print(f"Warning: Could not select 'Todos': {e}")

        # Extract each section by finding its title
        sections = self._find_all_sections()

        for section_title, section_element in sections:
            try:
                if "INFORMACIÓN GENERAL" in section_title:
                    all_data["informacion_general"] = self._extract_two_column_data(section_element, parse_units=True)
                elif "PESO Y SIGNOS VITALES" in section_title:
                    all_data["peso_signos_vitales"] = self._extract_peso_signos(section_element)
                elif "PAUTA SEGURIDAD" in section_title and "ACCESO" not in section_title:
                    all_data["pauta_seguridad"] = self._extract_pauta_seguridad(section_element)
                elif "MEDICAMENTOS" in section_title or "ACCESO VASCULAR" in section_title:
                    all_data["medicamentos_acceso"] = self._extract_two_column_data(section_element, parse_units=True)
                elif "REGISTRO TRATAMIENTO" in section_title:
                    all_data["registro_tratamiento"] = self._extract_treatment_table(section_element)
                elif "VISITA MÉDICA" in section_title:
                    all_data["visita_medica"] = self._extract_textarea_content(section_element)
                elif "VISITA ENFERMERÍA" in section_title or "ENFERMERIA" in section_title:
                    all_data["visita_enfermeria"] = self._extract_textarea_content(section_element)
                elif "VISITA NUTRICIONISTA" in section_title:
                    all_data["visita_nutricionista"] = self._extract_textarea_content(section_element)
                elif "PAUTA SEGUIMIENTO ACCESO" in section_title:
                    all_data["pauta_acceso_vascular"] = self._extract_two_column_data(section_element, parse_units=False)
                elif "REACCIONES ADVERSAS" in section_title or "VIGILANCIA" in section_title:
                    # Extract table if present
                    all_data["reacciones_adversas"] = self._extract_treatment_table(section_element)
                elif "INFORMACIÓN FINAL" in section_title:
                    all_data["informacion_final"] = self._extract_two_column_data(section_element, parse_units=True)
                elif "IDENTIFICACIÓN DE PERSONAL" in section_title or "PERSONAL" in section_title:
                    all_data["personal"] = self._extract_two_column_data(section_element, parse_units=False)
            except Exception as e:
                print(f"Warning: Error extracting section '{section_title}': {e}")

        # Add basic fields as backup (contains RUT, nombre, apellidos, etc)
        all_data["fields"] = self._extract_basic_fields()

        return all_data
