"""
Page object para el formulario de carga de exámenes en VidaDial.
"""

from playwright.sync_api import Page
from typing import Dict
from .base_page import BasePage
from core.config import get_config


class ExamenesFormPage(BasePage):
    """Maneja el formulario de carga de exámenes en VidaDial"""

    def __init__(self, page: Page):
        super().__init__(page)
        self.config = get_config()

    def navigate_to_ficha(self, ficha_url: str):
        """
        Navega a la ficha del paciente.
        IMPORTANTE: Navega primero a home para evitar pantalla de selección de usuario.

        Args:
            ficha_url: URL de la ficha (puede ser relativa o absoluta)
        """
        # Navegar primero a home para evitar pantalla de selección
        self.page.goto(self.config.base_url, timeout=15000)
        self.page.wait_for_load_state("networkidle")

        # Ahora sí navegar a ficha
        full_url = self.config.base_url + ficha_url if not ficha_url.startswith('http') else ficha_url
        self.page.goto(full_url, timeout=30000)
        self.page.wait_for_load_state("networkidle", timeout=30000)

    def click_examenes_tab(self):
        """Click en la pestaña 'Exámenes' de la ficha del paciente"""
        try:
            self.page.get_by_role("button", name="Exámenes").click()
            self.page.wait_for_timeout(1000)
            return True
        except Exception as e:
            raise Exception(f"No se pudo hacer click en pestaña Exámenes: {e}")

    def click_month_button(self, month: str):
        """
        Click en botón del mes en la parte baja de la tabla (footer) para abrir modal.

        Estructura del HTML del footer:
        <tfoot>
          <tr>
            <td class="h-8 p-2 text-center">
              <button class="button-main py-1 px-2 mb-1 rounded text-xs">
                <svg>...</svg>
              </button>
              <div class="text-xs font-semibold text-gray-600 leading-4">ene 2026</div>
            </td>
          </tr>
        </tfoot>

        Args:
            month: Nombre del mes (enero, febrero, marzo, etc.)
        """
        # Mapeo de nombres completos a abreviados (como aparecen en el HTML)
        month_abbrev = {
            'enero': 'ene',
            'febrero': 'feb',
            'marzo': 'mar',
            'abril': 'abr',
            'mayo': 'may',
            'junio': 'jun',
            'julio': 'jul',
            'agosto': 'ago',
            'septiembre': 'sep',
            'octubre': 'oct',
            'noviembre': 'nov',
            'diciembre': 'dic'
        }

        month_short = month_abbrev.get(month.lower(), month.lower()[:3])

        # Estrategia: buscar el td que contenga el div con el texto del mes, y luego el botón dentro
        # Intentar varios selectores en orden de especificidad
        selectors = [
            # Buscar td que contenga div con mes, luego su botón hijo
            f'tfoot td:has(div:has-text("{month_short}")) button',
            # Buscar directamente botón hermano del div con mes
            f'tfoot div:has-text("{month_short}") ~ button',
            # Buscar button que tenga un hermano div con el mes (orden inverso)
            f'tfoot button:has(+ div:has-text("{month_short}"))',
            # Fallback: buscar cualquier botón en tfoot cerca del mes
            f'tfoot button.button-main',
        ]

        for i, selector in enumerate(selectors):
            try:
                locator = self.page.locator(selector)
                count = locator.count()

                if count > 0:
                    # Si hay múltiples botones (selector genérico), buscar el que tenga el mes correcto
                    if count > 1 or i == len(selectors) - 1:
                        # Verificar cada botón para encontrar el correcto
                        for j in range(count):
                            btn = locator.nth(j)
                            # Verificar si este botón tiene el mes correcto en su td padre
                            parent_td = btn.locator('xpath=ancestor::td[1]')
                            if parent_td.locator(f'div:has-text("{month_short}")').count() > 0:
                                btn.scroll_into_view_if_needed()
                                self.page.wait_for_timeout(300)
                                btn.click()
                                self.page.wait_for_timeout(1000)
                                return True
                    else:
                        # Solo un match, usar directamente
                        btn = locator.first
                        btn.scroll_into_view_if_needed()
                        self.page.wait_for_timeout(300)
                        btn.click()
                        self.page.wait_for_timeout(1000)
                        return True
            except Exception as e:
                continue

        raise Exception(f"No se encontró botón para el mes: {month} (abreviado: {month_short})")

    def open_exams_form(self):
        """
        Click en botón 'Agregar Exámenes' dentro del modal.
        Este método se llama DESPUÉS de click_month_button().
        """
        # Buscar botón "Agregar Exámenes" en el modal
        selectors = [
            'button:has-text("Agregar Exámen")',
            'button:has-text("Agregar Examen")',
            'button:has-text("Agregar")',
            '[role="button"]:has-text("Agregar")',
        ]

        for selector in selectors:
            try:
                locator = self.page.locator(selector)
                if locator.count() > 0:
                    locator.first.click()
                    self.page.wait_for_timeout(1000)
                    return True
            except:
                continue

        # Si no hay botón "Agregar", asumir que el formulario ya está visible
        return True

    def fill_exam_inputs(self, exam_data: Dict[str, str], month: str):
        """
        Llena los inputs con datos del ExamenesMapper.

        Args:
            exam_data: Dict con keys 'input_1' to 'input_36' y sus valores
            month: Nombre del mes (para logging, no se usa en selectores)

        Returns:
            int: Cantidad de inputs llenados exitosamente
        """
        filled_count = 0

        for input_name, value in exam_data.items():
            try:
                # Buscar input por atributo name
                input_locator = self.page.locator(f'input[name="{input_name}"]')

                if input_locator.count() > 0:
                    # Scroll al input
                    input_locator.scroll_into_view_if_needed()
                    self.page.wait_for_timeout(100)

                    # Llenar valor
                    input_locator.fill(str(value))
                    filled_count += 1

            except Exception:
                # Continuar con siguiente input si falla uno
                continue

        return filled_count

    def save_exams(self):
        """Click en botón 'Actualizar Exámen Paciente' y confirmar popup"""
        try:
            # Click "Actualizar Exámen Paciente"
            update_selectors = [
                'button:has-text("Actualizar Exámen Paciente")',
                'button:has-text("Actualizar Examen Paciente")',
                'button:has-text("Actualizar")',
            ]

            clicked = False
            for selector in update_selectors:
                try:
                    locator = self.page.locator(selector)
                    if locator.count() > 0:
                        locator.first.click()
                        clicked = True
                        break
                except:
                    continue

            if not clicked:
                raise Exception("No se encontró botón 'Actualizar Exámen Paciente'")

            self.page.wait_for_timeout(500)

            # Click "OK" en popup de confirmación
            ok_selectors = [
                'button:has-text("OK")',
                'button:has-text("Aceptar")',
                'button[role="button"]:has-text("OK")',
            ]

            for selector in ok_selectors:
                try:
                    locator = self.page.locator(selector)
                    if locator.count() > 0:
                        locator.first.click()
                        break
                except:
                    continue

            # Esperar que se guarden los cambios
            self.page.wait_for_load_state("networkidle", timeout=10000)
            return True

        except Exception as e:
            raise Exception(f"Error al guardar exámenes: {e}")
