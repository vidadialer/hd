from .base_page import BasePage
import re
from datetime import datetime

class FichaPage(BasePage):
    def __init__(self, page):
        super().__init__(page)
        self.base_url = "https://vidadial.app"
        
    def navigate_to_ficha(self, ficha_url):
        """Navigates to a specific patient's ficha URL."""
        full_url = f"{self.base_url}{ficha_url}"
        self.page.goto(full_url)
        self.page.wait_for_load_state("networkidle")

    def get_patient_details(self):
        """
        Scrapes patient details from the main ficha page.
        """
        details = {}
        
        # Helper to extract text by label
        def get_text_by_label(label_text):
            # Try exact match first
            locator = self.page.locator(f"//label[contains(text(), '{label_text}')]/following-sibling::span")
            if locator.count() > 0:
                return locator.first.inner_text().strip()
            
            # Try finding within a div structure if span not found directly
            locator = self.page.locator(f"//label[contains(text(), '{label_text}')]/..//span")
            if locator.count() > 0:
                return locator.first.inner_text().strip()
            
            return ""

        # Information Personal
        details['run'] = get_text_by_label("RUN")
        details['nombre'] = get_text_by_label("Nombres")
        details['apellido_paterno'] = get_text_by_label("Apellido Paterno")
        details['apellido_materno'] = get_text_by_label("Apellido Materno")
        details['sexo'] = get_text_by_label("Sexo")
        details['fecha_nacimiento'] = get_text_by_label("Fecha Nacimiento")
        details['region'] = get_text_by_label("Región")
        details['comuna'] = get_text_by_label("Comuna")
        details['direccion'] = get_text_by_label("Dirección")
        details['telefono'] = get_text_by_label("Teléfono")
        details['familiar_contacto'] = get_text_by_label("Familiar Contacto")
        details['familiar_telefono'] = get_text_by_label("Familiar Teléfono de Contacto")

        # Information Clinical
        details['ficha_id'] = get_text_by_label("Código de Ficha")
        details['riesgo_caida'] = get_text_by_label("Riesgo de Caida")
        details['centro_dialisis'] = get_text_by_label("Centro de Diálisis")
        details['fecha_ingreso'] = get_text_by_label("FECHA INGRESO CENTRO DIÁLISIS")
        details['fecha_inicio'] = get_text_by_label("FECHA INICIO TRATAMIENTO")
        
        # Status is inside a div/span structure, might need specific handling if get_text_by_label fails
        # But based on snapshot: <label...>Estado Paciente</label><div...><span...>En tratamiento</span></div>
        # The generic locator //label[...]/..//span might catch it.
        details['estado'] = get_text_by_label("Estado Paciente")
        
        details['turno'] = get_text_by_label("Turno")
        details['dias_dialisis'] = get_text_by_label("Días Diálisis")
        details['monitor'] = get_text_by_label("Monitor")
        
        # Extract Antecedentes Mórbidos (Medical History)
        antecedentes = []
        try:
            # Try multiple selectors to find the antecedentes mórbidos list
            # First try: Look for text "ANTECEDENTES MÓRBIDOS" and get the list
            antecedentes_list = self.page.locator("//span[contains(text(), 'ANTECEDENTES MÓRBIDOS')]/../..//ul/li")
            
            # If not found, try alternative selector
            if antecedentes_list.count() == 0:
                antecedentes_list = self.page.locator("//div[contains(@class, 'flex-wrap')]//ul[@class='text-md list-disc ml-6']/li")
            
            # If still not found, try direct path from the HTML structure provided
            if antecedentes_list.count() == 0:
                antecedentes_list = self.page.locator("xpath=/html/body/div[1]/div[2]/div[2]/div/div/div[4]/div[2]/ul/li")
            
            if antecedentes_list.count() > 0:
                for item in antecedentes_list.all():
                    text = item.inner_text().strip()
                    if text:
                        antecedentes.append(text)
        except Exception as e:
            print(f"  Warning: Could not extract antecedentes mórbidos: {e}")
        
        details['antecedentes_morbidos'] = antecedentes

        return details

    def click_tab(self, tab_name):
        """Clicks on a specific tab by name."""
        try:
            # Try button role first
            self.page.get_by_role("button", name=tab_name).click()
        except:
            # Fallback to text locator
            self.page.locator(f"text={tab_name}").click()
        
        self.page.wait_for_load_state("networkidle")
        # Small wait for animations
        self.page.wait_for_timeout(1000)

    def scrape_general_info(self):
        """Scrapes the 'Información General' tab."""
        details = self.get_patient_details()
        
        # Calculate age from fecha_nacimiento
        fecha_nacimiento_raw = details.get('fecha_nacimiento', '')
        if fecha_nacimiento_raw:
            try:
                # Clean fecha_nacimiento: remove text in parentheses and extra spaces
                # Example: "13-11-1960 (65 años)" -> "13-11-1960"
                fecha_nacimiento_clean = re.sub(r'\s*\(.*?\)\s*', '', fecha_nacimiento_raw).strip()
                
                # Parse date in dd-mm-yyyy format
                birth_date = datetime.strptime(fecha_nacimiento_clean, '%d-%m-%Y')
                today = datetime.now()
                
                # Calculate age
                age = today.year - birth_date.year
                # Adjust if birthday hasn't occurred yet this year
                if (today.month, today.day) < (birth_date.month, birth_date.day):
                    age -= 1
                
                # Update fecha_nacimiento to clean format (dd-mm-yyyy only)
                details['fecha_nacimiento'] = fecha_nacimiento_clean
                
                # Add edad field (numeric age only)
                details['edad'] = age
                
            except ValueError:
                # If date parsing fails, keep original fecha_nacimiento and set edad to None
                details['edad'] = None
        else:
            details['edad'] = None
        
        return details

    def scrape_acceso_vascular(self):
        """Scrapes the 'Acceso Vascular' tab."""
        data = []
        # Based on analysis: "Fecha" and "Ubicación" are in TRs.
        # We'll scrape all rows in the table/list.
        rows = self.page.locator("tr").all()
        if not rows:
            # Fallback to divs if no table
            # This is a generic scraper for key-value pairs if table structure isn't used
            return self.scrape_generic_section("Acceso Vascular")
            
        for row in rows:
            cells = row.locator("td").all_inner_texts()
            if cells:
                data.append(cells)
        return {"rows": data}

    def scrape_sesiones(self, download_dir=None):
        """
        Scrapes the 'Sesiones de Diálisis' tab.
        Downloads PDFs if download_dir is provided.
        Scrapes the flexbox-based table of sessions.
        """
        data = {}
        
        # 1. Extract Labels (Rows in the visual table, but first column in flex structure)
        # Selector based on snippet: div.flex.flex-row.text-sm > div:first-child > div
        labels = []
        label_elements = self.page.locator("div.flex.flex-row.text-sm > div").first.locator("div").all()
        for el in label_elements:
            text = el.inner_text().strip().replace(":", "")
            # Include empty labels as well (for "Ver registro" row)
            labels.append(text)
        
        # Insert "Ver registro" as the second label if we have at least 2 labels
        # This corresponds to the row with links that appears between "DÍA" and "NRO. DIÁLISIS"
        if len(labels) >= 2:
            # Check if second label is empty or if we need to insert
            if labels[1] == "":
                labels[1] = "Ver registro"
            else:
                # Insert at position 1 if not already empty
                labels.insert(1, "Ver registro")
        
        # 2. Extract Data Columns
        # Selector based on snippet: div.flex.flex-row.scroll-smooth.overflow-x-auto > div
        session_columns = self.page.locator("div.flex.flex-row.scroll-smooth.overflow-x-auto > div").all()
        
        sessions_data = []
        for col in session_columns:
            cells = col.locator("div").all()
            session_info = {}
            
            # Ensure we don't go out of bounds if lengths differ, though they shouldn't
            for i, cell in enumerate(cells):
                if i < len(labels):
                    label = labels[i]
                    
                    # Check for link in the cell (for "Ver registro" row)
                    link = cell.locator("a")
                    if link.count() > 0:
                        value = link.get_attribute("href")
                        session_info[label] = value
                    else:
                        value = cell.inner_text().strip()
                        session_info[label] = value
            
            if session_info:
                sessions_data.append(session_info)
        
        data["labels"] = labels
        data["sessions"] = sessions_data
        
        # Download files
        if download_dir:
            data["downloaded_files"] = self.download_files_in_section(download_dir)
            
        return data

    def scrape_examenes(self, download_dir=None):
        """
        Scrapes the 'Exámenes' tab.
        Downloads PDFs if download_dir is provided.
        Scrapes the table of exams and transforms it to year/month structure.
        """
        data = {}
        
        # Use the exact CSS selector provided by the user
        table_selector = "#root > div.md\\:flex.min-h-full.h-full.w-full > div.bg-main.flex-1.flex-col.w-full.h-full.min-h-full.bg-gray-300.md\\:pl-24 > div > div > div.w-full.flex.flex-col.mt-2 > table"
        
        # Ensure table is loaded
        try:
            self.page.wait_for_selector(table_selector, timeout=10000)
            print("  Found Exámenes table using exact selector.")
        except:
            print("  Warning: Exact selector failed. Trying fallback...")
            try:
                self.page.wait_for_selector("table thead tr.table-main-blue", timeout=5000)
            except:
                print("  Error: No table found in Exámenes tab.")
                return {"error": "Table not found"}

        # Scrape table using the exact selector first, then fallback
        table = self.page.locator(table_selector).first
        if table.count() == 0:
            table = self.page.locator("table:has(thead tr.table-main-blue)").first
        if table.count() == 0:
            table = self.page.locator("table").first
            
        headers = table.locator("thead th").all_inner_texts()
        rows = []
        table_rows = table.locator("tbody tr").all()
        
        print(f"  Found {len(table_rows)} rows in Exámenes table.")
        
        for row in table_rows:
            cells = row.locator("td").all_inner_texts()
            if cells:
                rows.append(cells)
        
        # Transform data structure
        # Headers format: ["Exámen", "UM", "ene 2025", "feb 2025", ...]
        # We'll create: { "2025": { "ene": [{"exam": "Filtro", "unit": "", "value": "E210"}, ...], ... } }
        
        transformed_data = {}
        
        # Parse month headers (skip first 2: "Exámen" and "UM")
        month_headers = headers[2:]
        
        for month_header in month_headers:
            if not month_header.strip():
                continue
                
            # Parse "ene 2025" -> month: "ene", year: "2025"
            parts = month_header.strip().split()
            if len(parts) == 2:
                month = parts[0]
                year = parts[1]
                
                # Initialize year if not exists
                if year not in transformed_data:
                    transformed_data[year] = {}
                
                # Initialize month array
                transformed_data[year][month] = []
        
        # Process each row (exam)
        for row in rows:
            if len(row) < 3:
                continue
                
            exam_name = row[0]
            unit = row[1]
            values = row[2:]  # Values for each month
            
            # Add this exam to each month
            for i, month_header in enumerate(month_headers):
                if not month_header.strip():
                    continue
                    
                parts = month_header.strip().split()
                if len(parts) == 2:
                    month = parts[0]
                    year = parts[1]
                    
                    # Get value for this month (if exists)
                    value = values[i] if i < len(values) else ""
                    
                    # Add exam record to this month
                    if year in transformed_data and month in transformed_data[year]:
                        transformed_data[year][month].append({
                            "exam": exam_name,
                            "unit": unit,
                            "value": value
                        })
        
        data["exams_by_year_month"] = transformed_data
        data["raw_headers"] = headers
        data["raw_rows"] = rows
        
        # Download files
        if download_dir:
            data["downloaded_files"] = self.download_files_in_section(download_dir)
            
        return data

    def scrape_documentos_ingreso(self, download_dir=None):
        """Downloads all documents from 'Documentos de Ingreso' section."""
        return self._scrape_documentos_section(download_dir, "Documentos de Ingreso")
    
    def scrape_documentos_tratamiento(self, download_dir=None):
        """Downloads all documents from 'Documentos de Tratamiento' section."""
        return self._scrape_documentos_section(download_dir, "Documentos de Tratamiento")
    
    def _scrape_documentos_section(self, download_dir, section_name):
        """
        Generic method to download documents from document sections.
        Handles pagination, table rows, modals, and downloads.
        """
        downloaded_files = []
        
        if not download_dir:
            return {"downloaded_files": downloaded_files}
        
        try:
            current_page = 1
            
            while True:
                print(f"    Processing page {current_page} of {section_name}...")
                
                # Wait for table to load
                self.page.wait_for_selector("table tbody tr", timeout=5000)
                
                # Get all rows in the current page
                rows = self.page.locator("table tbody tr").all()
                
                if not rows:
                    print(f"    No rows found on page {current_page}")
                    break
                
                # Process each row
                for i, row in enumerate(rows):
                    try:
                        # Find and click the "Ver" button in the row
                        ver_button = row.locator("button.bg-slate-200").first
                        
                        if ver_button.count() > 0:
                            print(f"      Processing document {i+1}/{len(rows)}...")
                            ver_button.click()
                            
                            # Wait for modal to open
                            self.page.wait_for_timeout(1000)
                            
                            # Find and click download button in modal
                            # The download button is the second button in the modal table
                            download_button = self.page.locator("body > div:nth-last-child(1) table tbody tr td.flex button").nth(1)
                            
                            if download_button.count() > 0:
                                try:
                                    with self.page.expect_download(timeout=10000) as download_info:
                                        download_button.click()
                                    
                                    download = download_info.value
                                    save_path = f"{download_dir}/{download.suggested_filename}"
                                    download.save_as(save_path)
                                    downloaded_files.append(download.suggested_filename)
                                    print(f"        Downloaded: {download.suggested_filename}")
                                except Exception as e:
                                    print(f"        Failed to download: {e}")
                            
                            # Close modal - try clicking outside or finding close button
                            try:
                                # Try clicking the backdrop to close modal
                                self.page.keyboard.press("Escape")
                                self.page.wait_for_timeout(500)
                            except:
                                pass
                        
                    except Exception as e:
                        print(f"      Error processing row {i+1}: {e}")
                        continue
                
                # Check if there's a next page
                try:
                    # Look for pagination info to see if there are more pages
                    pagination_text = self.page.locator("span:has-text('Página')").inner_text()
                    # Extract current and total pages from "Página 1 de 3" format
                    match = re.search(r'Página\s+(\d+)\s+de\s+(\d+)', pagination_text)
                    
                    if match:
                        current = int(match.group(1))
                        total = int(match.group(2))
                        
                        if current < total:
                            # Click next page button
                            next_button = self.page.locator("button[aria-label='Next Page']")
                            if next_button.count() == 0:
                                # Try alternative selector for next button (3rd button in pagination)
                                next_button = self.page.locator("div:has(span:has-text('Página')) button").nth(2)
                            
                            if next_button.count() > 0:
                                next_button.click()
                                self.page.wait_for_timeout(1000)
                                current_page += 1
                                continue
                    
                    # No more pages
                    break
                    
                except Exception as e:
                    print(f"    No more pages or pagination error: {e}")
                    break
        
        except Exception as e:
            print(f"  Error in {section_name}: {e}")
        
        return {"downloaded_files": downloaded_files}


    def scrape_tratamiento_farmacologico(self):
        """Scrapes the 'Tratamiento Farmacológico' tab including medications table."""
        data = {}
        
        # Extract patient identification data using generic label scraping
        labels = self.page.locator("label").all()
        for label in labels:
            key = label.inner_text().strip()
            value = ""
            sibling = label.locator("xpath=following-sibling::*[1]")
            if sibling.count() > 0:
                value = sibling.inner_text().strip()
            
            if not value:
                parent_input = label.locator("xpath=..//input")
                if parent_input.count() > 0:
                    value = parent_input.get_attribute("value")
            
            if key:
                data[key] = value
        
        # Extract medications table
        medicamentos = []
        try:
            # Find the table with medications
            table = self.page.locator("table[role='table']").first
            
            if table.count() > 0:
                # Extract headers
                headers = table.locator("thead th").all_inner_texts()
                
                # Extract rows
                rows = table.locator("tbody tr").all()
                
                for row in rows:
                    cells = row.locator("td").all()
                    if len(cells) >= 6:  # Ensure we have at least the main columns
                        medicamento = {
                            "nombre": cells[0].inner_text().strip() if cells[0] else "",
                            "dosis": cells[1].inner_text().strip() if cells[1] else "",
                            "via_administracion": cells[2].inner_text().strip() if cells[2] else "",
                            "fecha_indicacion": cells[3].inner_text().strip() if cells[3] else "",
                            "fecha_termino": cells[4].inner_text().strip() if cells[4] else "",
                            "estado": cells[5].inner_text().strip() if cells[5] else "",
                        }
                        
                        # Try to extract observation from tooltip if present
                        if len(cells) > 6:
                            tooltip = cells[6].locator("div[data-tooltip-content]")
                            if tooltip.count() > 0:
                                medicamento["observacion"] = tooltip.get_attribute("data-tooltip-content")
                            else:
                                medicamento["observacion"] = ""
                        
                        medicamentos.append(medicamento)
                        
        except Exception as e:
            print(f"  Warning: Could not extract medications table: {e}")
        
        data["medicamentos"] = medicamentos
        
        return data

    def scrape_generic_section(self, section_name):
        """Generic scraper for sections without specific logic."""
        data = {}
        # Scrape all labels and their following siblings/inputs
        labels = self.page.locator("label").all()
        for label in labels:
            key = label.inner_text().strip()
            # Try sibling span/div
            value = ""
            sibling = label.locator("xpath=following-sibling::*[1]")
            if sibling.count() > 0:
                value = sibling.inner_text().strip()
            
            if not value:
                # Try parent's input
                parent_input = label.locator("xpath=..//input")
                if parent_input.count() > 0:
                    value = parent_input.get_attribute("value")
            
            if key:
                data[key] = value
        return data

    def download_files_in_section(self, download_dir):
        """
        Finds and downloads files in the current section.
        Looks for 'Exportar', 'Descargar' buttons or .pdf links.
        """
        downloaded_files = []
        
        # 1. Buttons (Exportar/Descargar)
        buttons = self.page.locator("button:has-text('Exportar'), button:has-text('Descargar')").all()
        for i, btn in enumerate(buttons):
            try:
                with self.page.expect_download(timeout=5000) as download_info:
                    btn.click()
                download = download_info.value
                save_path = f"{download_dir}/{download.suggested_filename}"
                download.save_as(save_path)
                downloaded_files.append(save_path)
            except Exception as e:
                print(f"  Failed to download from button {i}: {e}")

        # 2. Links (.pdf)
        links = self.page.locator("a[href$='.pdf']").all()
        for i, link in enumerate(links):
            try:
                with self.page.expect_download(timeout=5000) as download_info:
                    link.click()
                download = download_info.value
                save_path = f"{download_dir}/{download.suggested_filename}"
                download.save_as(save_path)
                downloaded_files.append(save_path)
            except Exception as e:
                print(f"  Failed to download from link {i}: {e}")
                
        return downloaded_files
