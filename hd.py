#!/usr/bin/env python3
"""
HD VidaDial - Herramienta de automatización médica modular
Versión 2.0 - Arquitectura consolidada

Punto de entrada único con todos los comandos integrados.
"""

import argparse
import sys
import os
import json
import getpass
import time
import subprocess
import shutil
import zipfile
import urllib.request
import urllib.error
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Set
import pandas as pd

# Imports de módulos propios
from core.config import get_config, Config
from core.data import DataManager
from core.logging_helper import get_logger, setup_root_logger
from core.browser import create_authenticated_page
from utils.rut import clean_rut, validate_rut, format_rut
from utils.patients import PatientFilter, PatientSelector
from utils.forms import FormsTransformer
from pages.patients_page import PatientsPage
from pages.sala_page import SalaPage
from pages.session_page import SessionPage
from pages.ficha_page import FichaPage

from playwright.sync_api import sync_playwright

# Imports para generación de documentos
try:
    from mailmerge import MailMerge
except ImportError:
    MailMerge = None


# ============================================================================
# NOTAS GENÉRICAS - Presets para escritura rápida de notas
# ============================================================================

GENERIC_NOTES = {
    'inicio': """Paciente ingresa a sala en buen estado general. Signos vitales dentro de parámetros normales. Sin molestias referidas. Conexión a máquina de diálisis realizada sin incidentes""",

    'intermedio': """Paciente estable durante la sesión. Signos vitales mantenidos. Sin sintomatología agregada. Cumplimiento de parámetros de tratamiento""",

    'salida': """Sesión completada según protocolo. Desconexión sin complicaciones. Paciente egresa en buen estado general.Indicaciones entregadas""",

    'completa': """Paciente ingresa a sala en buen estado general. Signos vitales dentro de parámetros normales. Sin molestias referidas. Conexión a máquina de diálisis realizada sin incidentes. Paciente estable durante la sesión. Signos vitales mantenidos. Sin sintomatología agregada. Cumplimiento de parámetros de tratamiento. Sesión completada según protocolo. Desconexión sin complicaciones. Paciente egresa en buen estado general.Indicaciones entregadas"""
}

# ============================================================================
# VALIDACIÓN Y NORMALIZACIÓN DE TURNOS
# ============================================================================

def normalize_turno(turno_input: Optional[str]) -> Optional[str]:
    """
    Normaliza el valor del turno a su forma numérica estándar ("1", "2", "3").
    Acepta múltiples formatos:
    - Números: "1", "2", "3"
    - Abreviaturas: "m"/"mañana", "md"/"medio", "t"/"tarde"

    Args:
        turno_input: Valor del turno sin procesar (ej: "1", "mañana", "m", etc.)

    Returns:
        Valor normalizado ("1", "2", "3") o None si no es válido
    """
    if not turno_input:
        return None

    val = turno_input.strip().lower()

    # Mapeos válidos
    turno_map = {
        '1': '1', 'm': '1', 'mañana': '1',
        '2': '2', 'md': '2', 'medio': '2',
        '3': '3', 't': '3', 'tarde': '3'
    }

    if val in turno_map:
        return turno_map[val]

    return None

# ============================================================================
# COMMAND MODULES - Cada comando tiene su propia función
# ============================================================================

def cmd_login(args) -> int:
    """Comando: hd login - Autenticación y guardado de sesión"""
    config = get_config()
    logger = get_logger(__name__)

    logger.info("Iniciando proceso de login")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=args.headless)
        context = browser.new_context()
        page = context.new_page()

        print(f"Navegando a {config.base_url}...")
        page.goto(config.base_url)

        if args.headless:
            print("Modo headless activado. Ingresa tus credenciales:")
            email = input("Email: ")
            pin = getpass.getpass("Clave 4 dígitos: ")
            master_password = getpass.getpass("Contraseña Maestra: ")

            try:
                print("Intentando autenticar...")

                page.get_by_role("textbox", name="Email").fill(email)
                page.get_by_role("textbox", name="Clave 4 dígitos").fill(pin)
                page.get_by_placeholder("Contraseña Maestra").fill(master_password)

                page.get_by_role("button", name="Ingresar").click()

                page.wait_for_load_state('networkidle')
                time.sleep(2)

                print("Login enviado. Guardando sesión...")

            except Exception as e:
                logger.error(f"Error durante login headless: {e}")
                print(f"[X] Error: {e}")
                browser.close()
                return 1

        else:
            print("Por favor inicia sesión manualmente en el navegador.")
            print("Presiona Enter aquí cuando hayas iniciado sesión...")
            input()

        # Guardar estado de sesión
        try:
            context.storage_state(path=str(config.state_file))
        except Exception as e:
            logger.error(f"Error al guardar state.json: {e}")
            print(f"[X] Error al guardar sesión: {e}")
            browser.close()
            return 1

        # Validar que el archivo se guardó correctamente
        if not config.state_file.exists():
            logger.error("state.json no fue creado")
            print(f"[X] Error: El archivo de sesión no se creó en {config.state_file}")
            print("    Intenta ejecutar 'hd login --headless' nuevamente")
            browser.close()
            return 1

        # Validar contenido del archivo
        try:
            with open(config.state_file, 'r', encoding='utf-8') as f:
                state_data = json.load(f)

            # Verificar que tenga estructura básica
            if not isinstance(state_data, dict):
                raise ValueError("state.json no tiene formato de diccionario")

            # Verificar que tenga datos de autenticación
            # Buscar token en localStorage
            has_auth = False
            if "origins" in state_data:
                for origin in state_data.get("origins", []):
                    for item in origin.get("localStorage", []):
                        if item.get("name") == "auth":
                            auth_value = json.loads(item.get("value", "{}"))
                            if auth_value.get("state", {}).get("token"):
                                has_auth = True
                                break
                    if has_auth:
                        break

            if not has_auth:
                raise ValueError("state.json no contiene token de autenticación")

            print(f"[OK] Sesión guardada y validada en {config.state_file}")
            logger.info("Sesión guardada y validada exitosamente")

        except json.JSONDecodeError as e:
            logger.error(f"state.json tiene formato JSON inválido: {e}")
            print(f"[X] Error: El archivo de sesión tiene formato inválido")
            print("    La autenticación pudo haber fallado")
            print("    Intenta ejecutar 'hd login --headless' nuevamente")
            # Eliminar archivo corrupto
            config.state_file.unlink(missing_ok=True)
            browser.close()
            return 1
        except ValueError as e:
            logger.error(f"state.json no tiene datos válidos: {e}")
            print(f"[X] Error: {e}")
            print("    La autenticación pudo haber fallado")
            print("    Verifica tus credenciales e intenta ejecutar 'hd login --headless' nuevamente")
            # Eliminar archivo inválido
            config.state_file.unlink(missing_ok=True)
            browser.close()
            return 1
        except Exception as e:
            logger.error(f"Error validando state.json: {e}")
            print(f"[X] Error validando sesión: {e}")
            print("    Intenta ejecutar 'hd login --headless' nuevamente")
            browser.close()
            return 1

        browser.close()

    return 0


def cmd_logout(args) -> int:
    """Comando: hd logout - Cerrar sesión"""
    config = get_config()
    logger = get_logger(__name__)

    if config.state_file.exists():
        config.state_file.unlink()
        print(f"[OK] Sesión eliminada: {config.state_file}")
        logger.info("Logout exitoso")
    else:
        print("No se encontró archivo de sesión")
        logger.warning("Logout llamado sin sesión activa")

    return 0


def cmd_pacientes(args) -> int:
    """Comando: hd pacientes - Scrape lista de pacientes"""
    config = get_config()
    logger = get_logger(__name__)
    dm = DataManager()

    output_file = config.data_dir / "patients.json"

    if not config.state_file.exists():
        print(f"Error: {config.state_file} no encontrado. Ejecuta 'hd login' primero.")
        return 1

    # Crear directorio de datos si no existe
    output_file.parent.mkdir(parents=True, exist_ok=True)

    # Status IDs a scrapear: 1=En tratamiento, 2=Traslado transitorio, 3=Hospitalizado
    STATUSES_TO_SCRAPE = [1, 2, 3]

    logger.info("Iniciando scraping de pacientes")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(storage_state=str(config.state_file))
        page = context.new_page()

        print("Inicializando página de pacientes...")
        patients_page = PatientsPage(page)

        print("Navegando a sección de pacientes...")
        patients_page.navigate()

        all_patients = []

        for status_id in STATUSES_TO_SCRAPE:
            print(f"Seleccionando estado ID: {status_id}...")
            patients_page.select_status(status_id)

            page_num = 1
            while True:
                print(f"Scrapeando página {page_num} para estado {status_id}...")
                current_page_patients = patients_page.get_patient_list()
                all_patients.extend(current_page_patients)
                print(f"  Encontrados {len(current_page_patients)} pacientes en página {page_num}")

                if patients_page.is_next_page_enabled():
                    print("  Navegando a siguiente página...")
                    patients_page.next_page()
                    page_num += 1
                else:
                    print("  No hay más páginas para este estado")
                    break

        print(f"\n[OK] Total de pacientes encontrados: {len(all_patients)}")

        # Agregar tag a cada paciente
        for patient in all_patients:
            try:
                first_name = patient.get("nombres", "").strip().split(" ")[0].lower()
                last_name = patient.get("apellidos", "").strip().split(" ")[0].lower()
                rut = patient.get("run", "").replace(".", "")
                patient["tag"] = f"#{first_name}{last_name}_{rut}"
            except Exception as e:
                logger.warning(f"Error generando tag para paciente {patient.get('run')}: {e}")
                patient["tag"] = ""

        # Ordenar pacientes
        sorted_patients = PatientFilter.sort_patients(all_patients)

        # Guardar JSON
        dm.save_json(sorted_patients, "patients.json")
        print(f"[OK] Datos guardados en {output_file}")

        # Guardar CSV
        df = pd.DataFrame(sorted_patients)
        csv_file = str(output_file).replace(".json", ".csv")
        df.to_csv(csv_file, index=False, encoding="utf-8-sig", sep=";")
        print(f"[OK] CSV guardado en {csv_file}")

        logger.info(f"Scraping completado: {len(sorted_patients)} pacientes")

        browser.close()

    return 0


def cmd_sala(args) -> int:
    """Comando: hd sala - Scrape distribución sala de diálisis"""
    config = get_config()
    logger = get_logger(__name__)
    dm = DataManager()

    if not config.state_file.exists():
        print(f"Error: {config.state_file} no encontrado. Ejecuta 'hd login' primero.")
        return 1

    # Validar y normalizar parámetro de turno
    turno_filter = None
    if hasattr(args, 'turno') and args.turno:
        turno_filter = normalize_turno(args.turno)
        if not turno_filter:
            print(f"Error: Turno inválido '{args.turno}'")
            print("Turnos válidos: 1/m/mañana, 2/md/medio, 3/t/tarde")
            return 1

    # Directorio de salida
    output_dir = config.data_dir / "sala"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Timestamp para archivo
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = output_dir / f"sala_{timestamp}.json"

    logger.info("Iniciando scraping de sala")
    if turno_filter:
        logger.info(f"Filtrando por turno: {turno_filter}")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(storage_state=str(config.state_file))
        page = context.new_page()

        sala_page = SalaPage(page)

        print("Navegando a Sala de Diálisis...")
        sala_page.navigate_to_sala()

        print("Scrapeando distribución...")

        try:
            distribution = sala_page.scrape_distribution()

            if not distribution:
                print("[!] No se encontraron datos de distribución")
                logger.warning("No distribution data found")
            else:
                # Filtrar slots vacíos
                distribution = [d for d in distribution if d.get("status") != "empty"]

                # Enriquecer con datos de patients.json
                try:
                    patients_data = dm.load_patients()
                except FileNotFoundError:
                    logger.warning("patients.json no encontrado. Enrichment omitido")
                    patients_data = []

                enriched_distribution = []
                for item in distribution:
                    name = item.get("name", "")
                    parts = name.strip().split()

                    if len(parts) >= 1:
                        surname = parts[0]
                        firstname = parts[1] if len(parts) > 1 else ""

                        # Buscar match en patients_data
                        match = None
                        for patient in patients_data:
                            p_surnames = patient.get("apellidos", "").strip().split()
                            p_names = patient.get("nombres", "").strip().split()

                            if p_surnames and p_names:
                                p_surname = p_surnames[0]
                                p_name = p_names[0]

                                if (p_surname.lower() == surname.lower() and
                                    p_name.lower() == firstname.lower()):
                                    match = patient
                                    break

                        if match:
                            enriched_item = match.copy()
                            enriched_item.update(item)
                            enriched_distribution.append(enriched_item)
                        else:
                            enriched_distribution.append(item)
                    else:
                        enriched_distribution.append(item)

                # Filtrar por turno si se especificó
                if turno_filter:
                    enriched_distribution = [d for d in enriched_distribution if d.get("turno") == turno_filter]
                    print(f"[OK] Filtrados a turno {turno_filter}: {len(enriched_distribution)} pacientes")

                # Ordenar
                enriched_distribution = PatientFilter.sort_patients(enriched_distribution)
                distribution = enriched_distribution
                print(f"[OK] Encontrados {len(distribution)} pacientes (filtrados y enriquecidos)")

            # Guardar JSON
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(distribution, f, indent=4, ensure_ascii=False)

            print(f"[OK] Distribución guardada en {output_file}")
            logger.info(f"Sala scraping completado: {len(distribution)} pacientes")

        except Exception as e:
            logger.error(f"Error scrapeando sala: {e}")
            print(f"Error: {e}")
            page.screenshot(path=str(config.logs_dir / "error_sala.png"))
            return 1

        browser.close()

    return 0


def cmd_sesiones(args) -> int:
    """Comando: hd sesiones - Scrape sesiones individuales"""
    config = get_config()
    dm = DataManager()

    # Setup logging
    log_file = setup_root_logger(verbose=args.verbose)
    logger = get_logger(__name__, verbose=args.verbose)

    logger.info("="*60)
    logger.info("SCRAPE SESIONES - Inicio")
    logger.info(f"Headless: {args.headless}")
    logger.info("="*60)

    if not config.state_file.exists():
        print(f"Error: {config.state_file} no encontrado. Ejecuta 'hd login' primero.")
        return 1

    # Cargar pacientes desde sala
    try:
        sala_data, sala_file = dm.load_latest_sala()
        patients = sala_data if isinstance(sala_data, list) else []
        logger.info(f"Cargados {len(patients)} pacientes desde {sala_file.name}")
        print(f"\n📁 Usando archivo de sala: {sala_file.name}")
    except FileNotFoundError as e:
        print(f"Error: {e}")
        logger.error(f"Archivo no encontrado: {e}")
        return 1

    # Filtrar por turno si se especificó
    turno_filter = None
    if hasattr(args, 'turno') and args.turno:
        turno_filter = normalize_turno(args.turno)
        if not turno_filter:
            print(f"Error: Turno inválido '{args.turno}'")
            print("Turnos válidos: 1/m/mañana, 2/md/medio, 3/t/tarde")
            return 1
        patients = [p for p in patients if p.get("turno") == turno_filter]
        logger.info(f"Filtrados por turno {turno_filter}: {len(patients)} pacientes")
        print(f"Filtrado turno {turno_filter}: {len(patients)} pacientes")

    if not patients:
        print("No hay pacientes para procesar")
        return 0

    print(f"Procesando {len(patients)} pacientes\n")

    # Directorio de salida
    sessions_dir = config.data_dir / "sessions"
    sessions_dir.mkdir(parents=True, exist_ok=True)

    # Iniciar navegador
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=args.headless)
        context = browser.new_context(storage_state=str(config.state_file))
        page = context.new_page()

        session_page = SessionPage(page)

        success_count = 0
        absent_count = 0
        error_count = 0

        for idx, patient in enumerate(patients, 1):
            rut = patient.get("run", "UNKNOWN")
            nombres = patient.get("nombres", "")
            apellidos = patient.get("apellidos", "")
            url_destino = patient.get("url_destino", "")
            monitor = patient.get("monitor", "")

            patient_name = f"{nombres} {apellidos}"

            print(f"[{idx}/{len(patients)}] {patient_name} (RUT: {rut}, Monitor: {monitor})")
            logger.info(f"Procesando paciente {idx}/{len(patients)}: {patient_name}")

            if not url_destino:
                print(f"  [!] Sin url_destino, omitiendo...")
                logger.warning(f"Paciente sin url_destino: {rut}")
                error_count += 1
                continue

            try:
                # Navegar a sesión
                session_page.navigate_to_session(url_destino)
                time.sleep(1)

                # Scrapear detalles
                session_details = session_page.scrape_session_details()

                # Validar datos
                has_treatment = False
                if "registro_tratamiento" in session_details:
                    records = session_details.get("registro_tratamiento", [])
                    if isinstance(records, list) and len(records) > 0:
                        has_treatment = True

                if not has_treatment:
                    print(f"  [!] Sin registros de tratamiento (ausente)")
                    logger.warning(f"Paciente ausente: {patient_name}")
                    absent_count += 1
                    continue

                # Construir objeto de sesión
                session_data = {
                    "run": rut,
                    "nombres": nombres,
                    "apellidos": apellidos,
                    "monitor": monitor,
                    "turno": patient.get("turno", ""),
                    "estado": patient.get("estado", ""),
                    "url_destino": url_destino,
                    "scraped_at": datetime.now().isoformat(),
                    "session_details": session_details
                }

                # Guardar
                clean_run = clean_rut(rut)
                output_file = sessions_dir / f"{clean_run}_session.json"

                with open(output_file, "w", encoding="utf-8") as f:
                    json.dump(session_data, f, indent=2, ensure_ascii=False)

                print(f"  [OK] Guardado en {output_file.name}")
                logger.info(f"Sesión guardada exitosamente: {clean_run}")
                success_count += 1

            except Exception as e:
                print(f"  [X] Error: {e}")
                logger.error(f"Error procesando {patient_name}: {e}", exc_info=True)
                error_count += 1

        browser.close()

    # Resumen
    print("\n" + "="*60)
    print("RESUMEN DE SCRAPING")
    print("="*60)
    print(f"[OK] Exitosos:  {success_count}")
    print(f"[!] Ausentes:  {absent_count}")
    print(f"[X] Errores:   {error_count}")
    print(f"Total:     {len(patients)}")
    print("="*60)
    print(f"Log guardado en: {log_file}\n")

    logger.info("="*60)
    logger.info(f"SCRAPE COMPLETADO - Éxito: {success_count}, Ausentes: {absent_count}, Errores: {error_count}")
    logger.info("="*60)

    return 0


def cmd_fichas(args) -> int:
    """Comando: hd fichas - Procesar fichas de pacientes"""
    config = get_config()
    logger = get_logger(__name__)
    dm = DataManager()

    logger.info("Iniciando procesamiento de fichas")

    # Determinar qué pacientes procesar
    if args.select:
        print("Cargando pacientes seleccionados...")
        try:
            patients = dm.load_selected_patients()
            if not patients:
                print("[X] Error: No hay pacientes seleccionados")
                print("    Ejecuta: hd seleccionar")
                return 1
        except FileNotFoundError:
            print("[X] Error: No se encontró selected_patients.json")
            print("    Ejecuta: hd seleccionar")
            return 1
    else:
        print("Cargando todos los pacientes...")
        try:
            patients = dm.load_patients()
        except FileNotFoundError:
            print("[X] Error: No se encontró patients.json")
            print("    Ejecuta: hd pacientes")
            return 1

    if not patients:
        print("[X] No hay pacientes para procesar")
        return 1

    # Secciones a procesar (excluyendo documentos)
    sections_to_process = [
        "Información General",
        "Acceso Vascular",
        "Riesgo de Caída",
        "Sesiones de Diálisis",
        "Exámenes",
        "Resumen Evaluaciones AV",
        "Tratamiento Farmacológico"
    ]

    print(f"\nProcesando fichas de {len(patients)} pacientes")
    print(f"Secciones: {', '.join(sections_to_process)}")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        try:
            context = browser.new_context(storage_state=str(config.state_file))
        except Exception as e:
            print(f"[X] Error cargando sesión: {e}")
            print("    Ejecuta: hd login")
            browser.close()
            return 1

        page = context.new_page()
        ficha_page = FichaPage(page)

        # Procesar cada paciente
        for i, patient in enumerate(patients):
            rut = patient.get("run", "UNKNOWN")
            clean_run = clean_rut(rut)
            ficha_url = patient.get("ficha_url")

            print(f"\n[{i+1}/{len(patients)}] Procesando ficha de {rut}...")

            if not ficha_url:
                print("  [!] Sin URL de ficha - Omitiendo")
                continue

            # Crear directorios para el paciente
            patient_dir = config.data_dir / clean_run
            ficha_root = patient_dir / "ficha"
            documents_dir = ficha_root / "documentos"

            ficha_root.mkdir(parents=True, exist_ok=True)
            documents_dir.mkdir(parents=True, exist_ok=True)

            try:
                # Navegar a la ficha
                logger.debug(f"Navegando a ficha: {ficha_url}")
                ficha_page.navigate_to_ficha(ficha_url)

                # Procesar cada sección
                for section in sections_to_process:
                    print(f"  • {section}...", end=" ", flush=True)

                    # Mapeo de nombres a slugs
                    section_map = {
                        "Información General": "informacion_general",
                        "Sesiones de Diálisis": "sesiones",
                        "Exámenes": "examenes",
                        "Acceso Vascular": "acceso_vascular",
                        "Riesgo de Caída": "riesgo_caida",
                        "Resumen Evaluaciones AV": "resumen_evaluaciones_av",
                        "Tratamiento Farmacológico": "tratamiento_farmacologico"
                    }
                    section_slug = section_map.get(section, section.lower().replace(" ", "_"))

                    try:
                        # 1. Click en tab
                        ficha_page.click_tab(section)
                        time.sleep(0.5)  # Dar tiempo para cargar

                        # 2. Scrape data
                        data = {}
                        if section == "Información General":
                            data = ficha_page.scrape_general_info()
                        elif section == "Acceso Vascular":
                            data = ficha_page.scrape_acceso_vascular()
                        elif section == "Sesiones de Diálisis":
                            data = ficha_page.scrape_sesiones(download_dir=str(documents_dir))
                        elif section == "Exámenes":
                            data = ficha_page.scrape_examenes(download_dir=str(documents_dir))
                        elif section == "Tratamiento Farmacológico":
                            data = ficha_page.scrape_tratamiento_farmacologico()
                        else:
                            data = ficha_page.scrape_generic_section(section)

                        # 3. Guardar JSON
                        if data:
                            json_path = ficha_root / f"{section_slug}.json"
                            with open(json_path, "w", encoding="utf-8") as f:
                                json.dump(data, f, indent=2, ensure_ascii=False)

                            # Reportar descargas si las hubo
                            if "downloaded_files" in data and data["downloaded_files"]:
                                print(f"OK ({len(data['downloaded_files'])} archivos)")
                            else:
                                print("OK")
                        else:
                            print("Vacío")

                        # 4. Descargar archivos adicionales para otras secciones
                        if section not in ["Sesiones de Diálisis", "Exámenes"]:
                            downloaded = ficha_page.download_files_in_section(str(documents_dir))
                            if downloaded:
                                logger.debug(f"Descargados {len(downloaded)} archivos adicionales")

                    except Exception as e_sec:
                        print(f"ERROR: {e_sec}")
                        logger.error(f"Error en sección {section} del paciente {rut}: {e_sec}")

            except Exception as e:
                print(f"  [X] Error procesando paciente: {e}")
                logger.error(f"Error procesando ficha del paciente {rut}: {e}")

            # Pausa entre pacientes
            time.sleep(1)

        browser.close()

    print("\n✓ Procesamiento de fichas completado")
    logger.info("Procesamiento de fichas finalizado")
    return 0




def cmd_informe(args) -> int:
    """Comando: hd informe - Generar informes Word desde templates"""
    config = get_config()
    logger = get_logger(__name__)
    dm = DataManager()

    # Verificar que MailMerge esté instalado
    if MailMerge is None:
        print("[X] Error: docx-mailmerge no está instalado")
        print("    Instalar con: pip install docx-mailmerge")
        return 1

    logger.info("Comando informe iniciado")

    # 1. Cargar pacientes seleccionados
    selected_patients_file = config.data_dir / "selected_patients.json"
    if not selected_patients_file.exists():
        print("[X] No se encontró 'selected_patients.json'")
        print("    Ejecute: hd seleccionar")
        logger.error("selected_patients.json no existe")
        return 1

    try:
        patients = dm.load_selected_patients()
    except Exception as e:
        print(f"[X] Error al cargar pacientes seleccionados: {e}")
        logger.error(f"Error al cargar selected_patients: {e}")
        return 1

    if not patients:
        print("[X] La lista de pacientes seleccionados está vacía")
        logger.warning("Lista de pacientes vacía")
        return 1

    print(f"[OK] Pacientes cargados: {len(patients)}")
    logger.info(f"Pacientes cargados: {len(patients)}")

    # 2. Buscar plantillas
    templates_dir = config.templates_dir
    if not templates_dir.exists():
        print(f"[X] Directorio de plantillas no existe: {templates_dir}")
        logger.error(f"Templates dir no existe: {templates_dir}")
        return 1

    # Buscar plantillas por patrón
    if not args.templates:
        print("[X] Debe especificar plantillas con --templates")
        print("    Ejemplo: hd informe --templates \"informe médico,certificado\"")

        # Mostrar plantillas disponibles
        all_templates = list(templates_dir.glob("*.docx"))
        if all_templates:
            print("\nPlantillas disponibles:")
            for t in all_templates:
                print(f"  - {t.name}")
        return 1

    # Match templates por patrón
    patterns = [p.strip().lower() for p in args.templates.split(',')]
    all_templates = list(templates_dir.glob("*.docx"))
    matched_templates = []

    for template in all_templates:
        template_name_lower = template.stem.lower()
        for pattern in patterns:
            if pattern in template_name_lower:
                matched_templates.append(template)
                break

    if not matched_templates:
        print(f"[X] No se encontraron plantillas que coincidan con: {args.templates}")
        print(f"\nPlantillas disponibles en {templates_dir}:")
        for t in all_templates:
            print(f"  - {t.name}")
        logger.error(f"No templates matched: {args.templates}")
        return 1

    print(f"[OK] Plantillas encontradas: {len(matched_templates)}")
    for t in matched_templates:
        print(f"  - {t.name}")
    logger.info(f"Templates matched: {[t.name for t in matched_templates]}")

    # 3. Generar documentos
    print("\n" + "="*60)
    print("GENERACIÓN DE DOCUMENTOS".center(60))
    print("="*60)
    print(f"Pacientes: {len(patients)}")
    print(f"Plantillas: {len(matched_templates)}")
    print("="*60 + "\n")

    transformer = FormsTransformer(base_data_dir=config.data_dir)
    total_docs = 0
    total_errors = 0

    for template_path in matched_templates:
        print(f"\nProcesando plantilla: {template_path.name}")
        logger.info(f"Processing template: {template_path.name}")

        for patient in patients:
            rut = patient.get("run", "UNKNOWN")
            clean_run = clean_rut(rut)
            nombre = patient.get('nombres', '').replace(' ', '').lower()
            apellido = patient.get('apellidos', '').replace(' ', '').lower()

            try:
                # Cargar y aplanar datos del paciente
                merge_data = transformer.flatten_patient_data(patient)

                # Agregar fecha actual del informe (sobrescribe fecha de sesión)
                date_str = datetime.now().strftime("%Y-%m-%d")
                merge_data['fecha_informe'] = date_str
                merge_data['fecha'] = date_str  # Alias común en plantillas

                # Abrir template y hacer merge
                doc = MailMerge(str(template_path))
                doc.merge(**merge_data)

                # Guardar documento
                config.documents_dir.mkdir(parents=True, exist_ok=True)

                output_filename = f"{date_str}_{template_path.stem}_{clean_run}_{nombre}{apellido}.docx"
                output_path = config.documents_dir / output_filename

                doc.write(str(output_path))
                # Crear hipervínculo clickeable multiplataforma
                file_uri = output_path.as_uri()
                print(f"  [OK] {rut} -> {output_filename}")
                print(f"       📄 {file_uri}")
                logger.info(f"Generated: {output_filename}")
                total_docs += 1

            except Exception as e:
                print(f"  [X] {rut} -> Error: {e}")
                logger.error(f"Error generating doc for {rut}: {e}", exc_info=True)
                total_errors += 1

    # 4. Resumen final
    print("\n" + "="*60)
    print(f"Proceso completado: {total_docs} documentos generados")
    if total_errors > 0:
        print(f"Errores: {total_errors}")
    print(f"Ubicación: {config.documents_dir}")
    print(f"📂 Abrir carpeta: {config.documents_dir.as_uri()}")
    print("="*60 + "\n")

    logger.info(f"Informe command finished: {total_docs} docs, {total_errors} errors")
    return 0


def cmd_programacion(args) -> int:
    """Comando: hd programacion - Generar CSV de programación/seguimiento de pacientes"""
    config = get_config()
    logger = get_logger(__name__)
    dm = DataManager()

    logger.info("Comando programacion iniciado")

    # 1. Cargar pacientes
    if args.select:
        patients = dm.load_selected_patients()
        if not patients:
            print("[X] No hay pacientes seleccionados")
            print("    Ejecute: hd seleccionar")
            return 1
        print(f"[OK] Usando pacientes seleccionados: {len(patients)}")
    else:
        patients = dm.load_patients()
        if not patients:
            print("[X] No se encontró lista de pacientes")
            print("    Ejecute: hd pacientes")
            return 1
        print(f"[OK] Pacientes cargados: {len(patients)}")

    # 2. Filtrar si se especificaron criterios
    if args.secuencia or args.turno or args.lado:
        patients = PatientFilter.filter_patients(
            patients,
            secuencia=args.secuencia,
            turno=args.turno,
            lado=args.lado
        )
        print(f"[OK] Pacientes después de filtrar: {len(patients)}")

    if not patients:
        print("[X] No hay pacientes que coincidan con los filtros")
        return 1

    # 3. Recopilar datos de sesiones y acceso vascular
    def get_rut_folder(rut: str) -> str:
        """Normaliza RUT para nombre de carpeta"""
        return rut.replace(".", "")

    def get_latest_session(rut: str) -> Optional[Dict]:
        """Obtiene la última sesión del paciente"""
        folder = get_rut_folder(rut)
        sesiones_path = config.data_dir / folder / "ficha" / "sesiones.json"

        if not sesiones_path.exists():
            return None

        try:
            data = dm.load_json(str(sesiones_path))
            if data and "sessions" in data and len(data["sessions"]) > 0:
                sessions = data["sessions"]
                # Ordenar por fecha (DD-MM-YYYY)
                def parse_date(s):
                    try:
                        d = s.get("DÍA", "01-01-1900")
                        parts = d.split("-")
                        return (int(parts[2]), int(parts[1]), int(parts[0]))
                    except:
                        return (1900, 1, 1)
                sessions_sorted = sorted(sessions, key=parse_date, reverse=True)
                return sessions_sorted[0]
        except Exception as e:
            logger.warning(f"Error leyendo sesiones de {rut}: {e}")
        return None

    def get_acceso_vascular(rut: str) -> str:
        """Obtiene el tipo de acceso vascular activo"""
        folder = get_rut_folder(rut)
        av_path = config.data_dir / folder / "ficha" / "acceso_vascular.json"

        if not av_path.exists():
            return ""

        try:
            data = dm.load_json(str(av_path))
            if data and "rows" in data and len(data["rows"]) > 0:
                # Buscar acceso activo
                for row in data["rows"]:
                    if len(row) >= 3 and row[2] == "ACTIVO":
                        return row[0]
                # Si no hay activo, retornar el primero
                if len(data["rows"][0]) >= 1:
                    return data["rows"][0][0]
        except Exception as e:
            logger.warning(f"Error leyendo acceso vascular de {rut}: {e}")
        return ""

    # 4. Construir filas del CSV
    rows = []
    for patient in patients:
        rut = patient.get("run", "")
        nombres = patient.get("nombres", "")
        apellidos = patient.get("apellidos", "")
        ficha_id = patient.get("ficha_id", "")

        # Construir URL de VidaDial
        url = f"https://vidadial.app/pacientes/{ficha_id}/" if ficha_id else ""

        session = get_latest_session(rut)
        if session:
            filtro = session.get("FILTRO", "")
            pse = session.get("PESO SECO ESTIMADO", "")
            qt = session.get("QT", "")
            qb = session.get("QB", "")
        else:
            filtro = pse = qt = qb = ""

        av = get_acceso_vascular(rut)

        rows.append({
            "RUT": rut,
            "NOMBRE": nombres,
            "APELLIDO": apellidos,
            "FILTRO": filtro,
            "PSE": pse,
            "QT": qt,
            "QB": qb,
            "AV": av,
            "URL": url
        })

    # 5. Escribir CSV
    import csv
    output_file = Path(args.output) if args.output else config.data_dir / "programacion.csv"

    fieldnames = ["RUT", "NOMBRE", "APELLIDO", "FILTRO", "PSE", "QT", "QB", "AV", "URL"]

    try:
        with open(output_file, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    except Exception as e:
        print(f"[X] Error escribiendo CSV: {e}")
        logger.error(f"Error escribiendo CSV: {e}")
        return 1

    # 6. Resumen
    print("\n" + "="*60)
    print("PROGRAMACIÓN GENERADA".center(60))
    print("="*60)
    print(f"Total pacientes: {len(rows)}")
    con_datos = sum(1 for r in rows if r["FILTRO"])
    sin_datos = len(rows) - con_datos
    print(f"Con datos de sesión: {con_datos}")
    print(f"Sin datos de sesión: {sin_datos}")
    print(f"Archivo: {output_file}")
    print("="*60 + "\n")

    logger.info(f"Programacion generada: {len(rows)} pacientes -> {output_file}")
    return 0


def cmd_notas(args) -> int:
    """Comando: hd notas - Escribir notas médicas en sesiones de pacientes"""
    config = get_config()
    logger = get_logger(__name__)
    dm = DataManager()

    logger.info("Comando notas iniciado")

    # 1. Determinar el texto de la nota o archivo markdown
    markdown_file = None
    note_text = None

    # Verificar si el primer argumento es un archivo .md
    if args.texto and args.texto.endswith('.md'):
        markdown_file = Path(args.texto)
        # Si no es absoluto, buscar en documents/
        if not markdown_file.is_absolute():
            markdown_file = config.documents_dir / args.texto

        if not markdown_file.exists():
            print(f"[X] Archivo no encontrado: {markdown_file}")
            return 1

        print(f"[OK] Cargando notas desde archivo: {markdown_file.name}")
        logger.info(f"Loading notes from markdown file: {markdown_file}")

    elif args.preset:
        # Usar nota genérica predefinida
        preset_name = args.preset.lower()
        if preset_name not in GENERIC_NOTES:
            print(f"[X] Preset '{args.preset}' no existe")
            print(f"    Presets disponibles: {', '.join(GENERIC_NOTES.keys())}")
            return 1
        note_text = GENERIC_NOTES[preset_name]
        print(f"[OK] Usando preset: {preset_name}")
        logger.info(f"Using preset: {preset_name}")
    elif args.texto:
        note_text = args.texto
        print(f"[OK] Texto de nota: {note_text[:50]}...")
        logger.info(f"Custom note text: {note_text}")
    else:
        print("[X] Debe especificar --preset, archivo .md o proporcionar texto de nota")
        print("    Ejemplo: hd notas \"Paciente estable\" --tags \"#juan\"")
        print("    Ejemplo: hd notas 2026-01-09-1.md")
        print(f"    Presets: {', '.join(GENERIC_NOTES.keys())}")
        return 1

    # 1.5. Si es archivo markdown, parsear notas por tag
    notes_by_tag = {}
    if markdown_file:
        try:
            with open(markdown_file, 'r', encoding='utf-8') as f:
                content = f.read()

            # Parsear el archivo markdown
            # Dividir por líneas que empiezan con # (tags)
            lines = content.split('\n')
            current_tag = None
            current_note_lines = []

            for line in lines:
                if line.startswith('#') and not line.startswith('# '):
                    # Guardar la nota anterior si existe
                    if current_tag and current_note_lines:
                        notes_by_tag[current_tag] = '\n'.join(current_note_lines).strip()
                        logger.debug(f"Parsed note for {current_tag}: {len(current_note_lines)} lines")

                    # Iniciar nueva sección
                    current_tag = line.strip()
                    current_note_lines = []
                elif current_tag:
                    # Agregar línea a la nota actual (incluyendo líneas vacías)
                    current_note_lines.append(line)

            # Guardar la última nota
            if current_tag and current_note_lines:
                notes_by_tag[current_tag] = '\n'.join(current_note_lines).strip()
                logger.debug(f"Parsed note for {current_tag}: {len(current_note_lines)} lines")

            print(f"[OK] Notas extraídas: {len(notes_by_tag)} pacientes")
            logger.info(f"Parsed {len(notes_by_tag)} notes from markdown file")

        except Exception as e:
            print(f"[X] Error al parsear archivo markdown: {e}")
            logger.error(f"Error parsing markdown file: {e}")
            return 1

    # 2. Cargar sala del día actual
    date_str = datetime.now().strftime("%Y%m%d")
    sala_dir = config.data_dir / "sala"

    # Buscar archivo de sala más reciente del día
    sala_files = sorted(sala_dir.glob(f"sala_{date_str}*.json"), reverse=True)

    if not sala_files:
        print(f"[X] No se encontró archivo de sala para hoy ({datetime.now().strftime('%Y-%m-%d')})")
        print("    Ejecute: hd sala")
        logger.error(f"No sala file found for {date_str}")
        return 1

    latest_sala = sala_files[0]
    print(f"[OK] Cargando sala: {latest_sala.name}")
    logger.info(f"Loading sala: {latest_sala.name}")

    try:
        with open(latest_sala, 'r', encoding='utf-8') as f:
            sala_data = json.load(f)
    except Exception as e:
        print(f"[X] Error al cargar sala: {e}")
        logger.error(f"Error loading sala: {e}")
        return 1

    # 3. Filtrar pacientes según parámetros (NO usar selected_patients.json)
    # Parsear filtros de los args
    filter_kwargs = {}

    # Prioridad 1: Usar flags explícitos (--turno, --secuencia, --lado)
    if hasattr(args, 'turno') and args.turno:
        filter_kwargs['turno'] = args.turno
    if hasattr(args, 'secuencia') and args.secuencia:
        filter_kwargs['secuencia'] = args.secuencia
    if hasattr(args, 'lado') and args.lado:
        filter_kwargs['lado'] = args.lado

    # Prioridad 2: Backward compatibility - Buscar filtros en resto de argumentos (s=lmv, t=1, l=a)
    if not filter_kwargs and args.resto:
        for arg in args.resto:
            if '=' in arg:
                key, value = arg.split('=', 1)
                key = key.strip().lower()
                value = value.strip()

                if key in ['s', 'secuencia']:
                    filter_kwargs['secuencia'] = value
                elif key in ['t', 'turno']:
                    filter_kwargs['turno'] = value
                elif key in ['l', 'lado']:
                    filter_kwargs['lado'] = value

    # Filtrar por tags si se especifican
    filtered_patients = []

    if markdown_file:
        # Si es archivo markdown, filtrar por los tags encontrados en el archivo
        tags_from_markdown = list(notes_by_tag.keys())
        print(f"[OK] Tags encontrados en archivo: {len(tags_from_markdown)} pacientes")
        logger.info(f"Tags found in markdown file: {len(tags_from_markdown)} patients")

        # Aplicar filtro --tags si se especifica (NUEVO: respetar --tags con markdown)
        if args.tags:
            tags_list = [t.strip().lower() for t in args.tags.split(',')]
            print(f"[OK] Filtrando además por tags: {tags_list}")
            logger.info(f"Additionally filtering by tags: {tags_list}")

            for patient in sala_data:
                patient_tag = patient.get('tag', '')
                # Debe estar en el archivo markdown Y coincidir con --tags
                if patient_tag in notes_by_tag:
                    patient_tag_lower = patient_tag.lower()
                    for tag in tags_list:
                        if tag in patient_tag_lower:
                            filtered_patients.append(patient)
                            break
        else:
            # Sin --tags, incluir todos los del archivo markdown
            for patient in sala_data:
                patient_tag = patient.get('tag', '')
                if patient_tag in notes_by_tag:
                    filtered_patients.append(patient)
    elif args.tags:
        # Tags separados por coma
        tags_list = [t.strip().lower() for t in args.tags.split(',')]
        print(f"[OK] Filtrando por tags: {tags_list}")
        logger.info(f"Filtering by tags: {tags_list}")

        for patient in sala_data:
            patient_tag = patient.get('tag', '').lower()
            # Verificar si alguno de los tags está en el tag del paciente
            for tag in tags_list:
                if tag in patient_tag:
                    filtered_patients.append(patient)
                    break
    else:
        # Usar filtros de secuencia/turno/lado
        filtered_patients = PatientFilter.filter_patients(
            sala_data,
            secuencia=filter_kwargs.get('secuencia'),
            turno=filter_kwargs.get('turno'),
            lado=filter_kwargs.get('lado')
        )

        # Log de filtros aplicados
        if filter_kwargs:
            print(f"[OK] Filtros aplicados: {filter_kwargs}")
            logger.info(f"Filters applied: {filter_kwargs}")

    if not filtered_patients:
        print("[X] No se encontraron pacientes con los criterios especificados")
        if args.tags:
            print(f"    Tags buscados: {args.tags}")
        if filter_kwargs:
            print(f"    Filtros: {filter_kwargs}")
        logger.warning("No patients matched filters")
        return 1

    print(f"[OK] Pacientes encontrados: {len(filtered_patients)}")
    for p in filtered_patients:
        print(f"  - {p.get('nombres', '')} {p.get('apellidos', '')} ({p.get('run', '')})")
    logger.info(f"Filtered {len(filtered_patients)} patients")

    # 4. Confirmar antes de escribir
    if len(filtered_patients) > 1:
        print(f"\n[!] Se escribirá la nota en {len(filtered_patients)} pacientes")
        confirm = input("Confirmar (s/n): ").strip().lower()
        if confirm not in ['s', 'si', 'y', 'yes']:
            print("Operación cancelada")
            return 0

    # 5. Preparar notas
    timestamp = datetime.now().strftime("%H:%M")

    if not markdown_file:
        # Si no es archivo markdown, agregar timestamp a la nota única
        formatted_note = f"{timestamp} {note_text}"
        print(f"\n[OK] Nota a escribir:\n{formatted_note}\n")
    else:
        print(f"\n[OK] Notas desde archivo (sin timestamp automático)\n")

    # 6. Verificar state.json
    if not config.state_file.exists():
        print(f"[X] No se encontró {config.state_file}")
        print("    Ejecute: hd login")
        logger.error("state.json not found")
        return 1

    # 7. Escribir notas usando Playwright
    print("="*60)
    print("ESCRITURA DE NOTAS MÉDICAS".center(60))
    print("="*60 + "\n")

    success_count = 0
    error_count = 0

    p = sync_playwright().start()
    # headless es True por defecto, a menos que se especifique --gui
    headless = not args.gui
    browser = p.chromium.launch(headless=headless)
    context = browser.new_context(storage_state=str(config.state_file))
    page = context.new_page()
    session_page = SessionPage(page)

    try:
        for i, patient in enumerate(filtered_patients, 1):
            nombre = patient.get('nombres', '')
            apellido = patient.get('apellidos', '')
            rut = patient.get('run', 'UNKNOWN')
            url_destino = patient.get('url_destino', '')

            print(f"[{i}/{len(filtered_patients)}] Procesando: {nombre} {apellido} ({rut})")
            logger.info(f"Processing patient {i}/{len(filtered_patients)}: {rut}")

            if not url_destino:
                print("  [X] No se encontró URL de sesión")
                logger.warning(f"No session URL for {rut}")
                error_count += 1
                continue

            full_url = url_destino if url_destino.startswith("http") else f"{config.base_url}{url_destino}"

            try:
                page.goto(full_url, timeout=30000)
                page.wait_for_load_state("networkidle", timeout=30000)

                # Verificar si el paciente está presente (tiene registro de atención)
                # a menos que se especifique --include-absent
                if not args.include_absent:
                    # Esperar a que el contenedor de registro esté presente
                    try:
                        page.wait_for_selector("#registro_hemodialisis_container", state="visible", timeout=15000)
                    except:
                        print("  [!] Paciente ausente (contenedor no encontrado) - Omitiendo")
                        logger.info(f"Patient {rut} skipped: registro container not found")
                        continue

                    # Verificar que exista tabla de registro de hemodiálisis con datos
                    # Buscar tbody role="rowgroup" que contiene las filas
                    tbody = page.locator("#registro_hemodialisis_container table tbody[role='rowgroup']")

                    # Verificar si el tbody existe y está vacío
                    if tbody.count() > 0:
                        # Contar las filas dentro del tbody
                        rows = tbody.locator("tr[role='row']")
                        if rows.count() == 0:
                            print("  [!] Paciente ausente (sin registros en tabla) - Omitiendo")
                            logger.info(f"Patient {rut} skipped: treatment table empty (absent)")
                            continue
                    else:
                        print("  [!] Paciente ausente (tabla no encontrada) - Omitiendo")
                        logger.info(f"Patient {rut} skipped: treatment table not found")
                        continue

                # Determinar qué nota escribir
                if markdown_file:
                    # Usar la nota específica del paciente desde el archivo markdown
                    patient_tag = patient.get('tag', '')
                    patient_note_text = notes_by_tag.get(patient_tag, '')
                    if not patient_note_text:
                        print("  [!] No se encontró nota para este paciente en el archivo")
                        logger.warning(f"No note found for {patient_tag}")
                        continue
                    # NO agregar timestamp cuando viene de archivo markdown
                    current_formatted_note = patient_note_text
                else:
                    current_formatted_note = formatted_note

                # Escribir nota (append o overwrite según parámetro)
                append_mode = not args.overwrite
                if session_page.write_medical_note(current_formatted_note, append=append_mode):
                    mode_str = "agregada" if append_mode else "sobreescrita"
                    print(f"  [OK] Nota {mode_str} exitosamente")
                    logger.info(f"Note written successfully for {rut} (append={append_mode})")
                    success_count += 1
                else:
                    print("  [X] Error al escribir nota")
                    logger.error(f"Failed to write note for {rut}")
                    error_count += 1

                # Pequeña pausa entre pacientes
                time.sleep(1)

            except Exception as e:
                print(f"  [X] Error: {e}")
                logger.error(f"Error processing {rut}: {e}", exc_info=True)
                error_count += 1

    finally:
        browser.close()
        p.stop()

    # 8. Resumen final
    print("\n" + "="*60)
    print(f"Proceso completado: {success_count} notas escritas")
    if error_count > 0:
        print(f"Errores: {error_count}")
    print("="*60 + "\n")

    logger.info(f"Notas command finished: {success_count} notes written, {error_count} errors")
    return 0


def cmd_note_template(args) -> int:
    """Comando: hd plantilla --turno X [--listado] - Generar plantilla de notas por turno"""
    config = get_config()
    logger = get_logger(__name__)
    dm = DataManager()

    logger.info("Comando note_template iniciado")

    # 1. Determinar turno
    turno = None

    # Prioridad 1: --turno flag (nuevo formato preferido)
    if hasattr(args, 'turno') and args.turno:
        turno = normalize_turno(args.turno)

    # Prioridad 2: Backward compatibility - argumento posicional
    if not turno and hasattr(args, 'resto') and args.resto:
        # Buscar formato simple "1", "2", "3" o nombres de turno
        if len(args.resto) > 0:
            turno = normalize_turno(args.resto[0])
        # Buscar t=N en resto
        if not turno:
            for arg in args.resto:
                if '=' in arg:
                    key, value = arg.split('=', 1)
                    key = key.strip().lower()
                    if key in ['t', 'turno']:
                        turno = normalize_turno(value.strip())
                        break

    if not turno:
        print("[X] Debe especificar el turno")
        print("    Ejemplo: hd plantilla --turno 1")
        print("    Ejemplo: hd plantilla --turno mañana")
        print("    Ejemplo: hd note_template 2  (formato antiguo)")
        return 1

    # Determinar si es modo listado
    listado_mode = hasattr(args, 'listado') and args.listado

    if listado_mode:
        print(f"[OK] Generando listado de tags para turno {turno}")
        logger.info(f"Generating tag listing for turno {turno}")
    else:
        print(f"[OK] Generando plantilla para turno {turno}")
        logger.info(f"Generating note template for turno {turno}")

    # 2. Cargar sala del día actual
    date_str = datetime.now().strftime("%Y%m%d")
    sala_dir = config.data_dir / "sala"

    # Buscar archivo de sala más reciente del día
    sala_files = sorted(sala_dir.glob(f"sala_{date_str}*.json"), reverse=True)

    if not sala_files:
        print(f"[X] No se encontró archivo de sala para hoy ({datetime.now().strftime('%Y-%m-%d')})")
        print("    Ejecute: hd sala")
        logger.error(f"No sala file found for {date_str}")
        return 1

    latest_sala = sala_files[0]
    print(f"[OK] Cargando sala: {latest_sala.name}")
    logger.info(f"Loading sala: {latest_sala.name}")

    try:
        with open(latest_sala, 'r', encoding='utf-8') as f:
            sala_data = json.load(f)
    except Exception as e:
        print(f"[X] Error al cargar sala: {e}")
        logger.error(f"Error loading sala: {e}")
        return 1

    # 3. Filtrar pacientes por turno
    filtered_patients = PatientFilter.filter_patients(
        sala_data,
        turno=turno
    )

    if not filtered_patients:
        print(f"[X] No se encontraron pacientes en turno {turno}")
        logger.warning(f"No patients found for turno {turno}")
        return 1

    print(f"[OK] Pacientes encontrados: {len(filtered_patients)}")
    logger.info(f"Found {len(filtered_patients)} patients for turno {turno}")

    # Crear directorio documents si no existe
    config.documents_dir.mkdir(parents=True, exist_ok=True)

    # --- Modo listado: solo generar lista de tags ---
    if listado_mode:
        markdown_lines = []
        markdown_lines.append(f"# {datetime.now().strftime('%Y-%m-%d')}-{turno}-listado")
        markdown_lines.append("")

        for patient in filtered_patients:
            tag = patient.get("tag", "")
            if tag:
                markdown_lines.append(tag)

        output_filename = f"{datetime.now().strftime('%Y-%m-%d')}-{turno}-listado.md"
        output_path = config.documents_dir / output_filename

        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write('\n'.join(markdown_lines))

            print("")
            print("="*60)
            print(f"[OK] Listado generado: {output_filename}")
            print(f"     Tags: {len([p for p in filtered_patients if p.get('tag')])}")
            print(f"     Ubicación: {output_path.as_uri()}")
            print("="*60)

            logger.info(f"Tag listing generated: {output_filename}")

        except Exception as e:
            print(f"[X] Error al guardar listado: {e}")
            logger.error(f"Error saving listing: {e}")
            return 1

        return 0

    # --- Modo plantilla normal: generar plantilla completa con datos clínicos ---

    # 4. Cargar sesiones correspondientes
    sessions_dir = config.data_dir / "sessions"

    if not sessions_dir.exists():
        print(f"[X] Directorio de sesiones no existe: {sessions_dir}")
        print("    Ejecute: hd sesiones")
        logger.error(f"Sessions directory not found: {sessions_dir}")
        return 1

    # 5. Generar contenido markdown
    markdown_lines = []
    markdown_lines.append(f"# {datetime.now().strftime('%Y-%m-%d')}-{turno}")
    markdown_lines.append(f"")

    patients_processed = 0
    patients_missing = 0

    for patient in filtered_patients:
        rut = patient.get("run", "")
        clean_run = clean_rut(rut)
        nombres = patient.get("nombres", "")
        apellidos = patient.get("apellidos", "")
        tag = patient.get("tag", "")

        # Buscar archivo de sesión
        session_file = sessions_dir / f"{clean_run}_session.json"

        if not session_file.exists():
            print(f"  [!] Sesión no encontrada para {nombres} {apellidos} ({rut})")
            logger.warning(f"Session file not found for {clean_run}")
            patients_missing += 1
            continue

        # Cargar datos de sesión
        try:
            with open(session_file, 'r', encoding='utf-8') as f:
                session_data = json.load(f)
        except Exception as e:
            print(f"  [X] Error cargando sesión de {nombres} {apellidos}: {e}")
            logger.error(f"Error loading session for {clean_run}: {e}")
            patients_missing += 1
            continue

        # Extraer datos relevantes
        session_details = session_data.get("session_details", {})
        info_general = session_details.get("informacion_general", {})
        peso_signos = session_details.get("peso_signos_vitales", {})
        visita_medica = session_details.get("visita_medica", "")

        # Cargar información de acceso vascular desde ficha
        acceso_vascular_text = "CVC tunelizado, funcional, sin signos de disfunción ni complicaciones locales"  # Default
        try:
            acceso_vascular_file = config.data_dir / clean_run / "ficha" / "acceso_vascular.json"
            if acceso_vascular_file.exists():
                with open(acceso_vascular_file, 'r', encoding='utf-8') as f:
                    acceso_data = json.load(f)
                    rows = acceso_data.get("rows", [])
                    # Buscar el primer acceso activo
                    for row in rows:
                        if len(row) >= 3 and row[2] == "ACTIVO":
                            tipo_acceso = row[0] if len(row) > 0 else ""
                            if tipo_acceso:
                                acceso_vascular_text = f"{tipo_acceso}, funcional, sin signos de disfunción ni complicaciones locales"
                            break
        except Exception as e:
            logger.warning(f"Could not load acceso vascular for {clean_run}: {e}")

        # Construir línea de parámetros HD
        qt = info_general.get("QT", {}).get("value", "")
        qt_unit = info_general.get("QT", {}).get("unit", "")
        qb = info_general.get("QB", {}).get("value", "")
        qb_unit = info_general.get("QB", {}).get("unit", "")
        qd = info_general.get("QD", {}).get("value", "")
        qd_unit = info_general.get("QD", {}).get("unit", "")
        hep_inicio = info_general.get("HEPARINA DE INICIO", {}).get("value", "")
        hep_mant = info_general.get("HEPARINA DE MANTENCIÓN", {}).get("value", "")
        hep_unit = info_general.get("HEPARINA DE INICIO", {}).get("unit", "")
        uf = info_general.get("VUT", {}).get("value", "")

        # Construir línea de pesos
        pesos = peso_signos.get("pesos", {})
        pse = pesos.get("PESO SECO ESTIMADO", {}).get("value", "")
        peso_anterior = pesos.get("PESO DIÁLISIS ANTERIOR", {}).get("value", "")
        peso_ingreso_real = pesos.get("PESO DE INGRESO REAL", {}).get("value", "")
        peso_ingreso = pesos.get("PESO DE INGRESO", {}).get("value", "")
        descuento_ingreso = pesos.get("DESCUENTO DE INGRESO", {}).get("value", "")
        acumulado = pesos.get("INCREMENTO DE PESO (+)", {}).get("value", "")

        # Agregar sección del paciente al markdown
        # Solo tag y notas
        if tag:
            markdown_lines.append(f"{tag}")

        # Plantilla de texto para notas
        markdown_lines.append(f"Paciente: {nombres} {apellidos} ({rut})")
        markdown_lines.append(f"hd - QT: {qt}{qt_unit}, QB: {qb} {qb_unit}, QD: {qd} {qd_unit}, Heparina: {hep_inicio} {hep_unit}-{hep_mant} {hep_unit}, UF: {uf}, pse: {pse} Kg. Peso anterior: {peso_anterior} Kg,  Peso de ingreso: {peso_ingreso_real} Kg ({peso_ingreso} Kg - {descuento_ingreso} Kg), Acumulado: {acumulado} Kg")
        markdown_lines.append("")
        markdown_lines.append("Signos vitales de ingreso aceptables.")
        markdown_lines.append(f"Acceso vascular: {acceso_vascular_text}.")
        markdown_lines.append("Paciente tolera el tratamiento sin problemas.")
        markdown_lines.append("Paciente egresa en condición estable, sin complicaciones inmediatas después del tratamiento.")
        markdown_lines.append("Acceso vascular sin sangrado activo sin signos de disfunción aguda al terminar la sesión.")
        markdown_lines.append("Se refuerzan cuidados del acceso y signos de alarma con indicación de acudir a urgencias de presentarlos.")
        markdown_lines.append("")

        patients_processed += 1
        print(f"  [OK] {nombres} {apellidos} ({rut})")

    # 6. Guardar archivo markdown
    output_filename = f"{datetime.now().strftime('%Y-%m-%d')}-{turno}.md"

    output_path = config.documents_dir / output_filename

    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(markdown_lines))

        # Crear hipervínculo clickeable
        file_uri = output_path.as_uri()

        print("")
        print("="*60)
        print(f"[OK] Plantilla generada: {output_filename}")
        print(f"     Pacientes procesados: {patients_processed}")
        if patients_missing > 0:
            print(f"     Pacientes sin sesión: {patients_missing}")
        print(f"     Ubicación: {file_uri}")
        print("="*60)

        logger.info(f"Template generated: {output_filename} ({patients_processed} patients)")

    except Exception as e:
        print(f"[X] Error al guardar plantilla: {e}")
        logger.error(f"Error saving template: {e}")
        return 1

    return 0


def cmd_pdf(args) -> int:
    """Comando: hd pdf - Gestión de PDFs"""
    config = get_config()
    logger = get_logger(__name__)

    print("[!] Comando 'pdf' en desarrollo")
    logger.info("Comando pdf invocado (stub)")
    return 0


def detect_month_from_filename(filename: str) -> Optional[str]:
    """
    Detecta el mes del nombre de archivo.

    Args:
        filename: Nombre del archivo (ej: "program-exam-enero.xlsx")

    Returns:
        Nombre del mes en español (ej: "enero") o None si no se detecta
    """
    meses = {
        'enero': 'enero', 'ene': 'enero',
        'febrero': 'febrero', 'feb': 'febrero',
        'marzo': 'marzo', 'mar': 'marzo',
        'abril': 'abril', 'abr': 'abril',
        'mayo': 'mayo', 'may': 'mayo',
        'junio': 'junio', 'jun': 'junio',
        'julio': 'julio', 'jul': 'julio',
        'agosto': 'agosto', 'ago': 'agosto',
        'septiembre': 'septiembre', 'sep': 'septiembre',
        'octubre': 'octubre', 'oct': 'octubre',
        'noviembre': 'noviembre', 'nov': 'noviembre',
        'diciembre': 'diciembre', 'dic': 'diciembre'
    }

    filename_lower = filename.lower()
    for key, value in meses.items():
        if key in filename_lower:
            return value

    return None


def cmd_cargar_examenes(args) -> int:
    """
    Comando: hd cargar_examenes - Carga exámenes desde CSV/Excel a VidaDial

    Toma un archivo CSV o Excel con datos de laboratorio, usa el ExamenesMapper
    para transformar los datos, y carga automáticamente los exámenes en el
    formulario web de VidaDial para cada paciente del archivo.

    Args:
        --file, -f: Ruta al archivo CSV/Excel con datos de laboratorio (requerido)
        --mes, -m: Mes a cargar (enero, febrero, etc.). Auto-detecta si no se especifica
        --verbose: Logging detallado
        --gui: Mostrar navegador (por defecto headless)
    """
    from utils import ExamenesMapper, clean_rut
    from pages import ExamenesFormPage
    import time

    config = get_config()
    logger = get_logger(__name__, args.verbose)
    dm = DataManager()

    # 1. Validar archivo
    file_path = Path(args.file)
    if not file_path.exists():
        print(f"Error: Archivo no encontrado: {file_path}")
        logger.error(f"File not found: {file_path}")
        return 1

    # 2. Detectar mes
    mes = args.mes if args.mes else detect_month_from_filename(file_path.name)
    if not mes:
        print("Error: No se pudo detectar el mes del archivo.")
        print("Use --mes para especificar el mes (ej: --mes enero)")
        logger.error("Month not detected and not specified")
        return 1

    # 3. Cargar ExamenesMapper
    try:
        mapper = ExamenesMapper(file_path)
        total_in_file = mapper.get_patient_count()
        logger.info(f"Loaded Excel/CSV file with {total_in_file} patients")
    except Exception as e:
        print(f"Error cargando archivo: {e}")
        logger.error(f"Error loading file: {e}", exc_info=True)
        return 1

    # 4. Obtener RUTs del archivo
    ruts_archivo = mapper.get_all_patients_ruts()

    # 5. Cargar patients.json para obtener URLs de ficha
    try:
        patients_all = dm.load_patients()
    except Exception as e:
        print(f"Error cargando patients.json: {e}")
        print("Ejecute primero: hd pacientes")
        logger.error(f"Error loading patients.json: {e}")
        return 1

    patients_dict = {clean_rut(p['run']): p for p in patients_all}

    # 6. Filtrar pacientes que existen en ambos lados
    patients_to_process = []
    for rut in ruts_archivo:
        if rut in patients_dict:
            patients_to_process.append(patients_dict[rut])
        else:
            logger.warning(f"RUT {rut} del archivo no encontrado en patients.json")

    if not patients_to_process:
        print("Error: Ningún paciente del archivo coincide con patients.json")
        logger.error("No matching patients found")
        return 1

    # 7. Mostrar información y confirmar
    print()
    print("=" * 70)
    print(f"  CARGA DE EXÁMENES - {mes.upper()}")
    print("=" * 70)
    print(f"  Archivo       : {file_path.name}")
    print(f"  Mes           : {mes}")
    print(f"  Pacientes     : {len(patients_to_process)}")
    print("=" * 70)
    print()

    # 8. Crear página autenticada
    logger.info("Creating authenticated browser page")
    p, browser, context, page = create_authenticated_page(headless=not args.gui)
    exams_page = ExamenesFormPage(page)

    # Navegar a home una vez para evitar pantalla de selección de usuario
    page.goto(config.base_url, timeout=15000)
    page.wait_for_load_state("networkidle")

    success_count = 0
    error_count = 0

    try:
        for i, patient in enumerate(patients_to_process, 1):
            rut = patient.get('run', 'UNKNOWN')
            nombre = patient.get('nombres', '')
            apellido = patient.get('apellidos', '')
            ficha_url = patient.get('ficha_url', '')

            if not ficha_url:
                print(f"[{i}/{len(patients_to_process)}] {nombre} {apellido} ({rut}) - [X] Sin URL de ficha")
                logger.warning(f"Patient {rut} has no ficha_url")
                error_count += 1
                continue

            print(f"[{i}/{len(patients_to_process)}] {nombre} {apellido} ({rut})", end=" ... ")
            logger.info(f"Processing {i}/{len(patients_to_process)}: {rut}")

            try:
                # Obtener datos mapeados
                exam_data = mapper.get_patient_data(rut)
                if not exam_data:
                    print("[X] Sin datos en archivo")
                    logger.warning(f"No exam data for {rut}")
                    error_count += 1
                    continue

                # Navegar directo a pestaña exámenes
                exams_page.navigate_to_examenes(ficha_url)

                # Click en botón del mes (parte baja de tabla) para abrir modal
                exams_page.click_month_button(mes)

                # Dentro del modal: click "Agregar Exámenes" (opcional, puede estar ya visible)
                exams_page.open_exams_form()

                # Llenar inputs
                filled_count = exams_page.fill_exam_inputs(exam_data, mes)

                # Guardar
                exams_page.save_exams()

                print(f"[OK] {filled_count} campos")
                logger.info(f"Successfully loaded {filled_count} fields for {rut}")
                success_count += 1

            except Exception as e:
                print(f"[X] Error: {str(e)[:50]}")
                logger.error(f"Error processing {rut}: {e}", exc_info=True)
                error_count += 1

            # Pausa entre pacientes
            time.sleep(1)

    finally:
        browser.close()
        p.stop()
        logger.info("Browser closed")

    # 9. Resumen
    print()
    print("=" * 70)
    print("  RESUMEN")
    print("=" * 70)
    print(f"  Exitosos  : {success_count}/{len(patients_to_process)}")
    if error_count > 0:
        print(f"  Errores   : {error_count}")
    print("=" * 70)

    logger.info(f"Command finished: {success_count} success, {error_count} errors")
    return 0


def _run_command(
    cmd: List[str],
    cwd: Path,
    logger,
    check: bool = False
) -> subprocess.CompletedProcess:
    """Ejecuta un comando de shell y devuelve el resultado."""
    logger.debug(f"Ejecutando comando: {' '.join(cmd)} (cwd={cwd})")
    result = subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True
    )
    if check and result.returncode != 0:
        stderr = (result.stderr or "").strip()
        raise RuntimeError(stderr or f"Comando falló: {' '.join(cmd)}")
    return result


def _run_git(
    repo_dir: Path,
    git_args: List[str],
    logger,
    check: bool = False
) -> subprocess.CompletedProcess:
    """Ejecuta git en el directorio del repositorio."""
    return _run_command(["git", *git_args], cwd=repo_dir, logger=logger, check=check)


def _get_repo_update_status(
    repo_dir: Path,
    logger,
    remote: str = "origin",
    branch: Optional[str] = None,
    fetch: bool = True
) -> Dict[str, object]:
    """
    Obtiene el estado de sincronización local/remoto del repositorio.

    Retorna un diccionario con:
    - ok: bool
    - error: str (si ok=False)
    - branch, target_ref, head_short, behind, ahead (si ok=True)
    """
    try:
        git_check = _run_git(repo_dir, ["rev-parse", "--is-inside-work-tree"], logger)
    except FileNotFoundError:
        return {"ok": False, "error": "git no está instalado o no está en PATH"}

    if git_check.returncode != 0 or git_check.stdout.strip() != "true":
        return {"ok": False, "error": "el directorio no es un repositorio git válido"}

    resolved_branch = branch
    if not resolved_branch:
        branch_result = _run_git(repo_dir, ["rev-parse", "--abbrev-ref", "HEAD"], logger)
        if branch_result.returncode != 0:
            stderr = (branch_result.stderr or "").strip()
            detail = f": {stderr}" if stderr else ""
            return {"ok": False, "error": f"no se pudo detectar la rama actual{detail}"}

        resolved_branch = branch_result.stdout.strip()
        if resolved_branch == "HEAD":
            return {
                "ok": False,
                "error": "repositorio en detached HEAD (usa una rama para verificar updates)"
            }

    if fetch:
        fetch_result = _run_git(repo_dir, ["fetch", "--prune", remote], logger)
        if fetch_result.returncode != 0:
            stderr = (fetch_result.stderr or "").strip()
            detail = f": {stderr}" if stderr else ""
            return {"ok": False, "error": f"falló git fetch{detail}"}

    target_ref = f"{remote}/{resolved_branch}"
    show_ref = _run_git(
        repo_dir,
        ["show-ref", "--verify", f"refs/remotes/{target_ref}"],
        logger
    )
    if show_ref.returncode != 0:
        return {
            "ok": False,
            "error": f"no existe la referencia remota '{target_ref}'"
        }

    status_sync = _run_git(
        repo_dir,
        ["rev-list", "--left-right", "--count", f"{target_ref}...HEAD"],
        logger
    )
    if status_sync.returncode != 0:
        stderr = (status_sync.stderr or "").strip()
        detail = f": {stderr}" if stderr else ""
        return {"ok": False, "error": f"no se pudo calcular estado local/remoto{detail}"}

    sync_output = status_sync.stdout.strip().split()
    if len(sync_output) != 2:
        return {"ok": False, "error": "salida inesperada de git rev-list"}

    try:
        behind = int(sync_output[0])
        ahead = int(sync_output[1])
    except ValueError:
        return {"ok": False, "error": "no se pudo interpretar estado de commits"}

    head_short_result = _run_git(repo_dir, ["rev-parse", "--short", "HEAD"], logger)
    if head_short_result.returncode != 0:
        stderr = (head_short_result.stderr or "").strip()
        detail = f": {stderr}" if stderr else ""
        return {"ok": False, "error": f"no se pudo leer HEAD local{detail}"}

    return {
        "ok": True,
        "branch": resolved_branch,
        "target_ref": target_ref,
        "head_short": head_short_result.stdout.strip(),
        "behind": behind,
        "ahead": ahead
    }


def _print_iniciar_version_check(config, logger) -> None:
    """Imprime verificación de versión al inicio de `hd iniciar`."""
    print("[Version] Verificando actualizaciones de hd...")
    status = _get_repo_update_status(config.hd_dir, logger, remote="origin", fetch=True)

    if not status.get("ok"):
        print(f"[!] No se pudo verificar versión automáticamente: {status.get('error')}")
        print("    Puedes revisar manualmente con: hd update --check")
        return

    branch = status["branch"]
    head_short = status["head_short"]
    target_ref = status["target_ref"]
    behind = status["behind"]
    ahead = status["ahead"]

    print(f"    Rama: {branch} | HEAD: {head_short} | Ref: {target_ref}")

    if behind == 0 and ahead == 0:
        print("[OK] hd está actualizado.")
        return

    if behind > 0 and ahead == 0:
        print(f"[!] hd no está actualizado: faltan {behind} commit(s) remotos.")
        print("    Sugerencia: ejecuta 'hd update' antes de iniciar.")
        print("    Opciones útiles: hd update --check | hd update --stash | hd update --with-deps | hd update --with-browser")
        return

    if behind == 0 and ahead > 0:
        print(f"[!] Tu rama local está adelantada ({ahead} commit(s)).")
        print("    Sugerencia: revisa estado con 'hd update --check'.")
        return

    print("[!] Rama divergente detectada (commits locales y remotos distintos).")
    print("    Sugerencia: usa 'hd update --check' y resuelve rebase/merge manual.")


def _install_playwright_browser(repo_dir: Path, logger) -> bool:
    """Instala/actualiza Chromium de Playwright."""
    print("[*] Instalando navegador Playwright (chromium)...")
    browser_result = _run_command(
        [sys.executable, "-m", "playwright", "install", "chromium"],
        cwd=repo_dir,
        logger=logger
    )
    if browser_result.returncode != 0:
        print("[X] Error instalando navegador Playwright")
        stderr = (browser_result.stderr or "").strip()
        if stderr:
            print(f"    {stderr}")
        return False
    print("[OK] Navegador Playwright listo")
    return True


def _install_python_dependencies(repo_dir: Path, logger) -> bool:
    """Instala dependencias Python del proyecto."""
    requirements_file = repo_dir / "requirements.txt"

    if requirements_file.exists():
        print("[*] Instalando dependencias desde requirements.txt...")
        req_result = _run_command(
            [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
            cwd=repo_dir,
            logger=logger
        )
        if req_result.returncode != 0:
            print("[X] Error instalando dependencias desde requirements.txt")
            stderr = (req_result.stderr or "").strip()
            if stderr:
                print(f"    {stderr}")
            return False
        print("[OK] requirements.txt instalado")
    else:
        print("[*] requirements.txt no encontrado, usando instalación editable")

    print("[*] Reinstalando paquete editable (pip install -e .)...")
    pip_result = _run_command(
        [sys.executable, "-m", "pip", "install", "-e", "."],
        cwd=repo_dir,
        logger=logger
    )
    if pip_result.returncode != 0:
        print("[X] Error reinstalando paquete editable")
        stderr = (pip_result.stderr or "").strip()
        if stderr:
            print(f"    {stderr}")
        return False

    print("[OK] Dependencias Python sincronizadas")
    return True


DEFAULT_UPDATE_ZIP_URL = "https://github.com/fabiocotesmd/hd/archive/refs/heads/main.zip"


def _run_smoke_tests(repo_dir: Path, logger) -> bool:
    """Ejecuta smoke tests mínimos del proyecto."""
    test_files = ["test/test_config.py", "test/test_hd_utils.py"]
    existing_test_files = [f for f in test_files if (repo_dir / f).exists()]
    if not existing_test_files:
        print("[*] No se encontraron tests de humo, omitiendo validación")
        return True

    print("[*] Ejecutando smoke tests...")
    test_cmd = [sys.executable, "-m", "pytest", "-q", *existing_test_files]
    test_result = _run_command(test_cmd, cwd=repo_dir, logger=logger)
    if test_result.returncode != 0:
        print("[X] Smoke tests fallaron")
        stderr = (test_result.stderr or "").strip()
        stdout = (test_result.stdout or "").strip()
        if stdout:
            print(stdout)
        if stderr:
            print(stderr)
        return False

    print("[OK] Smoke tests pasaron")
    return True


def _apply_post_update_actions(args, repo_dir: Path, logger) -> bool:
    """Acciones comunes post-update (deps/browser/tests)."""
    if args.with_deps:
        if not _install_python_dependencies(repo_dir, logger):
            return False

    if args.with_browser:
        if not _install_playwright_browser(repo_dir, logger):
            return False

    if args.skip_tests:
        print("[*] Smoke tests omitidos (--skip-tests)")
        return True

    return _run_smoke_tests(repo_dir, logger)


def _sync_tree_from_source(source_dir: Path, target_dir: Path) -> None:
    """
    Sincroniza archivos del source al target por overlay.
    No elimina archivos que ya existan en target y no estén en source.
    """
    for item in source_dir.iterdir():
        if item.name == ".git":
            continue

        destination = target_dir / item.name
        if item.is_dir():
            destination.mkdir(parents=True, exist_ok=True)
            shutil.copytree(item, destination, dirs_exist_ok=True)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, destination)


def _update_without_git(args, repo_dir: Path, logger) -> int:
    """Fallback de update usando ZIP (sin requerir git instalado)."""
    zip_url = args.zip_url or DEFAULT_UPDATE_ZIP_URL

    print("[!] Ejecutando update sin git (modo fallback por ZIP)")
    print(f"    Fuente: {zip_url}")

    if args.check:
        print("[!] '--check' no está disponible en modo sin git.")
        print("    Sugerencia: instala git para ver estado behind/ahead.")
        return 0

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_dir = repo_dir.parent / f"{repo_dir.name}.backup-{timestamp}"
    stage_dir = repo_dir.parent / f".hd-update-stage-{timestamp}"
    zip_path = stage_dir / "update.zip"

    if not repo_dir.exists():
        print("[X] Error: no se encontró el directorio del proyecto para actualizar")
        return 1

    try:
        print("[1/4] Descargando ZIP de actualización...")
        stage_dir.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(zip_url, timeout=60) as response:
            if getattr(response, "status", 200) >= 400:
                print(f"[X] Error descargando ZIP (HTTP {response.status})")
                return 1
            with open(zip_path, "wb") as f:
                f.write(response.read())

        print("[2/4] Extrayendo paquete...")
        with zipfile.ZipFile(zip_path, "r") as zip_ref:
            zip_ref.extractall(stage_dir)

        candidates = [
            p for p in stage_dir.iterdir()
            if p.is_dir() and not p.name.startswith(".hd-update-stage-")
        ]
        source_root = None
        for candidate in candidates:
            if (candidate / "hd.py").exists() and (candidate / "pyproject.toml").exists():
                source_root = candidate
                break

        if source_root is None:
            print("[X] Error: no se encontró estructura válida del proyecto en el ZIP")
            return 1

        print(f"[3/4] Creando respaldo local en: {backup_dir}")
        shutil.copytree(repo_dir, backup_dir)

        print("[4/4] Aplicando actualización (overlay de archivos)...")
        _sync_tree_from_source(source_root, repo_dir)
        print("[OK] Archivos actualizados desde ZIP")

        if not _apply_post_update_actions(args, repo_dir, logger):
            print("[!] El update se aplicó, pero fallaron acciones post-update")
            return 1

        print("[OK] Update sin git completado")
        print(f"[*] Respaldo disponible en: {backup_dir}")
        return 0

    except urllib.error.URLError as e:
        print(f"[X] Error de red descargando ZIP: {e}")
        return 1
    except zipfile.BadZipFile:
        print("[X] Error: el archivo descargado no es un ZIP válido")
        return 1
    except Exception as e:
        logger.exception("Error en update fallback sin git")
        print(f"[X] Error aplicando update sin git: {e}")
        return 1
    finally:
        if stage_dir.exists():
            shutil.rmtree(stage_dir, ignore_errors=True)


def cmd_update(args) -> int:
    """Comando: hd update - Actualiza el repositorio local desde GitHub."""
    config = get_config()
    logger = get_logger(__name__)
    repo_dir = config.hd_dir

    print("=" * 60)
    print("ACTUALIZACIÓN DE HD".center(60))
    print("=" * 60)
    print(f"Repositorio: {repo_dir}")

    # Verificar que git esté disponible y que el directorio sea repo git
    try:
        git_check = _run_git(repo_dir, ["rev-parse", "--is-inside-work-tree"], logger)
    except FileNotFoundError:
        if args.fallback_no_git:
            return _update_without_git(args, repo_dir, logger)
        print("[X] Error: git no está instalado o no está en PATH")
        print("    Sugerencia: usa 'hd update --fallback-no-git' para actualizar por ZIP.")
        return 1

    if git_check.returncode != 0 or git_check.stdout.strip() != "true":
        if args.fallback_no_git:
            return _update_without_git(args, repo_dir, logger)
        print("[X] Error: el directorio actual no es un repositorio git válido")
        print("    Sugerencia: usa 'hd update --fallback-no-git' para actualizar por ZIP.")
        return 1

    remote = args.remote

    branch = args.branch
    if not branch:
        branch_result = _run_git(repo_dir, ["rev-parse", "--abbrev-ref", "HEAD"], logger)
        if branch_result.returncode != 0:
            print("[X] Error: no se pudo detectar la rama actual")
            print(f"    {branch_result.stderr.strip()}")
            return 1

        branch = branch_result.stdout.strip()
        if branch == "HEAD":
            print("[X] Error: repositorio en detached HEAD")
            print("    Especifica una rama con --branch")
            return 1

    target_ref = f"{remote}/{branch}"

    # Refrescar referencias remotas (a menos que se omita explícitamente)
    if not args.no_fetch:
        print(f"[1/4] Fetch desde remoto '{remote}'...")
        fetch_result = _run_git(repo_dir, ["fetch", "--prune", remote], logger)
        if fetch_result.returncode != 0:
            print("[X] Error ejecutando git fetch")
            print(f"    {fetch_result.stderr.strip()}")
            return 1
    else:
        print("[1/4] Fetch omitido (--no-fetch)")

    # Validar que exista el branch remoto objetivo
    show_ref = _run_git(
        repo_dir,
        ["show-ref", "--verify", f"refs/remotes/{target_ref}"],
        logger
    )
    if show_ref.returncode != 0:
        print(f"[X] Error: no existe la referencia remota '{target_ref}'")
        print(f"    Verifica --remote y --branch")
        return 1

    # Estado de sincronización local/remoto
    status_sync = _run_git(
        repo_dir,
        ["rev-list", "--left-right", "--count", f"{target_ref}...HEAD"],
        logger
    )
    if status_sync.returncode != 0:
        print("[X] Error: no se pudo calcular diferencias local/remoto")
        print(f"    {status_sync.stderr.strip()}")
        return 1

    sync_output = status_sync.stdout.strip().split()
    if len(sync_output) != 2:
        print("[X] Error: salida inesperada de git rev-list")
        return 1

    behind = int(sync_output[0])  # Commits remotos no presentes localmente
    ahead = int(sync_output[1])   # Commits locales no presentes remotamente

    head_short = _run_git(repo_dir, ["rev-parse", "--short", "HEAD"], logger).stdout.strip()

    print(f"[2/4] Rama local: {branch}")
    print(f"      HEAD local: {head_short}")
    print(f"      Estado vs {target_ref}: behind={behind}, ahead={ahead}")

    if args.check:
        if behind == 0 and ahead == 0:
            print("\n[OK] Repositorio actualizado. No hay cambios pendientes.")
        elif behind > 0 and ahead == 0:
            print(f"\n[!] Hay {behind} commit(s) remoto(s) para actualizar.")
        elif behind == 0 and ahead > 0:
            print(f"\n[!] Tu rama está {ahead} commit(s) por delante del remoto.")
        else:
            print("\n[!] Rama divergente (commits locales y remotos distintos).")
        return 0

    # Casos no actualizables automáticamente con ff-only
    if behind == 0 and ahead == 0:
        if not _apply_post_update_actions(args, repo_dir, logger):
            return 1
        print("\n[OK] Ya estás en la versión más reciente.")
        return 0

    if behind == 0 and ahead > 0:
        print("\n[!] No se aplicó update: tu rama local está adelantada al remoto.")
        print("    Sube tus commits o sincroniza manualmente.")
        return 1

    if behind > 0 and ahead > 0:
        print("\n[X] No se aplicó update: rama divergente.")
        print("    Resuelve con rebase/merge manual antes de usar 'hd update'.")
        return 1

    # Revisar cambios locales antes de actualizar
    dirty_check = _run_git(repo_dir, ["status", "--porcelain"], logger)
    if dirty_check.returncode != 0:
        print("[X] Error: no se pudo leer estado del repositorio")
        print(f"    {dirty_check.stderr.strip()}")
        return 1

    has_local_changes = bool(dirty_check.stdout.strip())
    needs_stash_pop = False
    stash_restore_failed = False

    if has_local_changes:
        if not args.stash:
            print("\n[X] Hay cambios locales sin commit.")
            print("    Haz commit/stash manual o reintenta con --stash")
            return 1

        print("[3/4] Guardando cambios locales con git stash...")
        stash_msg = f"hd-update-auto-stash-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        stash_result = _run_git(
            repo_dir,
            ["stash", "push", "-u", "-m", stash_msg],
            logger
        )
        if stash_result.returncode != 0:
            print("[X] Error al ejecutar git stash")
            print(f"    {stash_result.stderr.strip()}")
            return 1
        needs_stash_pop = True
    else:
        print("[3/4] Working tree limpio")

    old_commit = _run_git(repo_dir, ["rev-parse", "HEAD"], logger, check=True).stdout.strip()
    old_short = old_commit[:8]

    update_success = False
    try:
        print(f"[4/4] Aplicando update desde {target_ref}...")
        pull_result = _run_git(repo_dir, ["pull", "--ff-only", remote, branch], logger)
        if pull_result.returncode != 0:
            print("[X] Error durante git pull --ff-only")
            print(f"    {pull_result.stderr.strip()}")
            return 1

        new_commit = _run_git(repo_dir, ["rev-parse", "HEAD"], logger, check=True).stdout.strip()
        new_short = new_commit[:8]

        if new_commit == old_commit:
            if not _apply_post_update_actions(args, repo_dir, logger):
                return 1
            print("\n[OK] No hubo cambios nuevos para aplicar.")
            update_success = True
            return 0

        print(f"[OK] Actualizado: {old_short} -> {new_short}")

        changed_files_result = _run_git(
            repo_dir,
            ["diff", "--name-only", f"{old_commit}..{new_commit}"],
            logger
        )
        changed_files = set(
            line.strip()
            for line in changed_files_result.stdout.splitlines()
            if line.strip()
        )

        deps_changed = ("pyproject.toml" in changed_files) or ("requirements.txt" in changed_files)
        should_reinstall = args.with_deps or deps_changed
        if should_reinstall:
            if not _install_python_dependencies(repo_dir, logger):
                return 1
        else:
            print("[*] Sin cambios de dependencias detectados")

        if args.with_browser:
            if not _install_playwright_browser(repo_dir, logger):
                return 1

        if args.skip_tests:
            print("[*] Smoke tests omitidos (--skip-tests)")
            update_success = True
            return 0

        if not _run_smoke_tests(repo_dir, logger):
            return 1

        update_success = True
        return 0

    finally:
        if needs_stash_pop:
            pop_result = _run_git(repo_dir, ["stash", "pop"], logger)
            if pop_result.returncode != 0:
                stash_restore_failed = True
                print("\n[!] No se pudieron restaurar automáticamente los cambios stasheados.")
                print("    Revisa 'git stash list' y aplica manualmente con 'git stash pop'.")
            else:
                print("[OK] Cambios locales restaurados (stash pop)")

        if stash_restore_failed and update_success:
            print("[!] Update aplicado, pero la restauración de stash requiere intervención manual.")


def cmd_config(args) -> int:
    """Comando: hd config - Configurar API keys"""
    config = get_config()

    print("="*60)
    print("CONFIGURACIÓN DE HD VIDADIAL".center(60))
    print("="*60)
    print()

    # Verificar si existe GEMINI_API_KEY
    env_file = config.base_dir / ".env"

    if config.gemini_api_key:
        print(f"[OK] GEMINI_API_KEY ya está configurada")
        print("\n¿Desea reconfigurarla? (s/N): ", end='')
        response = input().strip().lower()
        if response not in ['s', 'si', 'y', 'yes']:
            print("\nConfiguración cancelada")
            return 0

    print("Ingresa tu GEMINI_API_KEY: ", end='')
    api_key = input().strip()

    if not api_key:
        print("\n[!] No se ingresó ninguna key")
        return 1

    # Guardar en .env
    env_content = ""
    if env_file.exists():
        with open(env_file, 'r') as f:
            env_content = f.read()

    # Remover línea existente
    lines = [line for line in env_content.split('\n')
             if not line.startswith('GEMINI_API_KEY=')]

    # Agregar nueva key
    lines.append(f'GEMINI_API_KEY={api_key}')

    with open(env_file, 'w') as f:
        f.write('\n'.join(lines))

    print(f"\n[OK] GEMINI_API_KEY guardada en {env_file}")
    print()

    return 0




def cmd_seleccionar(args) -> int:
    """Comando: hd seleccionar - Selector de pacientes CLI"""
    config = get_config()
    logger = get_logger(__name__)
    dm = DataManager()

    # Cargar pacientes
    try:
        patients = dm.load_patients()
    except FileNotFoundError:
        print("Error: patients.json no encontrado. Ejecuta 'hd pacientes' primero.")
        return 1

    print(f"\nCargados {len(patients)} pacientes\n")

    # Parsear filtros desde args
    filters = {}
    if hasattr(args, 'filters') and args.filters:
        for f in args.filters:
            if '=' in f:
                k, v = f.split('=', 1)
                k = k.lower()
                if k in ['s', 'secuencia']:
                    filters['secuencia'] = v
                elif k in ['t', 'turno']:
                    filters['turno'] = v
                elif k in ['l', 'lado']:
                    filters['lado'] = v

    # Aplicar filtros
    filtered = PatientFilter.filter_patients(
        patients,
        secuencia=filters.get('secuencia'),
        turno=filters.get('turno'),
        lado=filters.get('lado')
    )

    # Selector
    selector = PatientSelector(patients)

    # Si hay tags, seleccionar por tags
    if hasattr(args, 'tags') and args.tags:
        tags = [t.strip() for t in args.tags.split(',')]
        count = selector.select_by_tags(tags)
        print(f"[OK] Seleccionados {count} pacientes por tags\n")
        
        # Mostrar detalles de los pacientes seleccionados
        selected_patients = selector.get_selected_patients()
        for p in selected_patients:
            run = p.get('run', '?')
            nombres = p.get('nombres', '')
            apellidos = p.get('apellidos', '')
            print(f"  {run}: {nombres} {apellidos}")

    # Si hay quick_select
    elif hasattr(args, 'select') and args.select:
        # Interpretar quick_select (ej: "1-5,7,9-12")
        # Por ahora simple: seleccionar todos los filtrados
        selector.select_all(filtered)
        print(f"[OK] Seleccionados {len(filtered)} pacientes")

    else:
        # Modo interactivo CLI simple
        print("Pacientes filtrados:")
        for idx, p in enumerate(filtered[:20], 1):  # Mostrar primeros 20
            monitor = p.get('monitor', '?')
            nombres = p.get('nombres', '')
            apellidos = p.get('apellidos', '')
            print(f"  [{idx}] Monitor {monitor}: {nombres} {apellidos}")

        if len(filtered) > 20:
            print(f"  ... y {len(filtered) - 20} más")

        # Si tiene flag --auto, seleccionar sin preguntar
        if args.auto:
            selector.select_all(filtered)
            print(f"\n[OK] Seleccionados {len(filtered)} pacientes (modo automático)")
        else:
            print(f"\n¿Seleccionar todos los {len(filtered)} pacientes filtrados? (S/n): ", end='')
            response = input().strip().lower()

            if response != 'n' and response != 'no':
                selector.select_all(filtered)
                print(f"[OK] Seleccionados {len(filtered)} pacientes")
            else:
                print("Selección cancelada")
                return 0

    # Guardar selected_patients.json
    selected = selector.get_selected_patients()
    dm.save_selected_patients(selected)

    print(f"[OK] Guardados {len(selected)} pacientes en selected_patients.json\n")
    logger.info(f"Selección guardada: {len(selected)} pacientes")

    return 0


# ============================================================================
# INICIAR - Flujo de inicio completo
# ============================================================================

def _get_turno_by_time() -> str:
    """
    Determina el turno según la hora actual del día.
    - Turno 1 (Mañana): antes de las 11:00
    - Turno 2 (Medio día): 11:00 - 15:59
    - Turno 3 (Tarde): 16:00 - 21:59
    """
    hour = datetime.now().hour
    if hour < 11:
        return "1"
    elif hour < 16:
        return "2"
    else:
        return "3"


def _turno_label(turno: str) -> str:
    """Devuelve etiqueta legible del turno."""
    labels = {"1": "Mañana", "2": "Medio día", "3": "Tarde"}
    return labels.get(turno, turno)


def _run_sesiones_refresh(turno: str, interval_seconds: int = 7200):
    """
    Proceso en segundo plano que ejecuta hd sesiones --turno X
    cada `interval_seconds` (default 2 horas).
    """
    import subprocess
    import threading

    config = get_config()
    logger = get_logger("iniciar.refresh")

    def refresh_loop():
        while True:
            time.sleep(interval_seconds)
            now = datetime.now().strftime("%H:%M:%S")
            print(f"\n[Refresh] {now} - Actualizando sesiones turno {turno}...")
            logger.info(f"Refresh automático de sesiones turno {turno}")
            try:
                result = subprocess.run(
                    [sys.executable, "-m", "hd", "sesiones", "--turno", turno],
                    cwd=str(config.hd_dir),
                    capture_output=True,
                    text=True
                )
                if result.returncode == 0:
                    print(f"[Refresh] Sesiones turno {turno} actualizadas correctamente")
                    logger.info("Refresh de sesiones completado")
                else:
                    print(f"[Refresh] Error actualizando sesiones: {result.stderr}")
                    logger.error(f"Refresh falló: {result.stderr}")
            except Exception as e:
                print(f"[Refresh] Error: {e}")
                logger.error(f"Error en refresh: {e}")

    thread = threading.Thread(target=refresh_loop, daemon=True)
    thread.start()
    return thread


def cmd_iniciar(args) -> int:
    """Comando: hd iniciar - Flujo de inicio completo del turno"""
    config = get_config()
    logger = get_logger(__name__)

    print("=" * 60)
    print("VERIFICACION DE VERSION".center(60))
    print("=" * 60)
    _print_iniciar_version_check(config, logger)
    print()

    # Verificar si patients.json existe
    dm = DataManager()
    patients_file = config.data_dir / "patients.json"
    run_censo = hasattr(args, 'censo') and args.censo

    if not run_censo and not patients_file.exists():
        print("[!] No se encontró patients.json")
        print("    Se ejecutará el censo de pacientes automáticamente.\n")
        logger.info("patients.json no encontrado, ejecutando censo automático")
        run_censo = True

    # --- Modo censo: actualizar listado de pacientes y fichas ---
    if run_censo:
        print("=" * 60)
        print("ACTUALIZACION DE CENSO DE PACIENTES")
        print("=" * 60)
        print("[!] Este proceso puede demorar cerca de 15 minutos")
        print("    Se ejecutará: hd login + hd pacientes + hd fichas\n")
        logger.info("Iniciando actualización de censo (hd login + hd pacientes + hd fichas)")

        # Paso 0: Login headless
        print("[Login] Iniciando sesión...")
        logger.info("Censo: Login headless")

        class LoginArgs:
            headless = True

        result = cmd_login(LoginArgs())
        if result != 0:
            print("[X] Error en login. Abortando.")
            return result
        print("[OK] Login completado\n")

        # Paso 1: hd pacientes
        print("[1/2] Ejecutando hd pacientes...")
        result = cmd_pacientes(args)
        if result != 0:
            print("[X] Error al actualizar el censo de pacientes")
            return result
        print("[OK] Pacientes actualizados\n")

        # Paso 2: hd fichas (preguntar al usuario)
        print("[2/2] Actualizar fichas de pacientes")
        print("      Este proceso puede ser largo (scrapea fichas de todos los pacientes).")
        print("      Las fichas son necesarias para generar informes clínicos.\n")
        response = input("      Ejecutar hd fichas ahora? (S/n): ").strip().lower()

        if response == 'n' or response == 'no':
            print("\n[!] Fichas no actualizadas.")
            print("    Sin fichas actualizadas, algunos procesos como la generación")
            print("    de informes clínicos podrían fallar o usar datos desactualizados.")
            print("    Puedes actualizarlas después con: hd fichas\n")
            logger.info("Usuario omitió actualización de fichas")
        else:
            print()
            logger.info("Ejecutando hd fichas para actualizar fichas médicas")

            class FichasArgs:
                select = False

            result = cmd_fichas(FichasArgs())
            if result != 0:
                print("[X] Error al actualizar fichas de pacientes")
                return result
            print("[OK] Fichas actualizadas\n")

        print("[OK] Censo de pacientes actualizado correctamente")
        print("     Ahora puedes ejecutar 'hd iniciar' para iniciar el turno")
        logger.info("Censo actualizado exitosamente")
        return 0

    # --- Flujo normal de inicio ---
    print("=" * 60)
    print("HD INICIAR - Flujo de inicio del turno")
    print("=" * 60)

    # Paso 1: Login headless
    print("\n[Paso 1/4] Login...")
    logger.info("Paso 1: Login headless")

    class LoginArgs:
        headless = True

    result = cmd_login(LoginArgs())
    if result != 0:
        print("[X] Error en login. Abortando.")
        return result
    print("[OK] Login completado\n")

    # Paso 2: Sala
    print("[Paso 2/4] Scrapeando distribución de sala...")
    logger.info("Paso 2: Scraping sala")

    class SalaArgs:
        turno = None

    result = cmd_sala(SalaArgs())
    if result != 0:
        print("[X] Error al scrapear sala. Abortando.")
        return result
    print("[OK] Sala completada\n")

    # Paso 3: Determinar turno por hora
    turno = _get_turno_by_time()
    turno_name = _turno_label(turno)
    print(f"[Paso 3/4] Hora actual: {datetime.now().strftime('%H:%M')}")
    print(f"           Turno detectado: {turno} ({turno_name})")
    logger.info(f"Paso 3: Turno detectado = {turno} ({turno_name})")

    # Paso 4: Sesiones con filtro de turno
    print(f"\n[Paso 4/4] Scrapeando sesiones turno {turno} ({turno_name})...")
    logger.info(f"Paso 4: Scraping sesiones turno {turno}")

    class SesionesArgs:
        headless = True
        verbose = False
    SesionesArgs.turno = turno

    result = cmd_sesiones(SesionesArgs())
    if result != 0:
        print("[X] Error al scrapear sesiones.")
        return result
    print(f"[OK] Sesiones turno {turno} completadas\n")

    # Iniciar refresh en segundo plano
    print(f"[Background] Sesiones turno {turno} se actualizarán cada 2 horas")
    _run_sesiones_refresh(turno)

    # Resumen final
    print("=" * 60)
    print("INICIO COMPLETADO")
    print("=" * 60)
    print(f"  Turno:   {turno} ({turno_name})")
    print(f"  Hora:    {datetime.now().strftime('%H:%M')}")
    print(f"  Refresh: sesiones cada 2 horas (en segundo plano)")
    print()
    print("[!] AVISO: Si hay cambios en el censo de pacientes,")
    print("    ejecuta 'hd iniciar --censo' para actualizar pacientes y fichas.")
    print("    Este proceso puede demorar cerca de 15 minutos.")
    print("=" * 60)

    logger.info("Flujo de inicio completado exitosamente")

    # Mantener el proceso vivo para el refresh en segundo plano
    print("\nPresiona Ctrl+C para detener el refresh en segundo plano...")
    try:
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        print("\n[OK] Refresh detenido. Sesión activa.")
        return 0

    return 0


# ============================================================================
# ARGUMENT PARSER - Configuración centralizada
# ============================================================================

def setup_argparse() -> argparse.ArgumentParser:
    """Configura argparse con todos los subcomandos"""
    parser = argparse.ArgumentParser(
        prog='hd',
        description='HD VidaDial - Automatización médica modular v2.0'
    )

    subparsers = parser.add_subparsers(dest='command', help='Comandos disponibles')

    # Login
    p_login = subparsers.add_parser('login', help='Iniciar sesión en VidaDial')
    p_login.add_argument('--headless', action='store_true',
                         help='Ejecutar en modo headless con prompts CLI')

    # Logout
    subparsers.add_parser('logout', help='Cerrar sesión y eliminar state.json')

    # Pacientes
    subparsers.add_parser('pacientes', help='Scrape lista completa de pacientes')

    # Sesiones
    p_sesiones = subparsers.add_parser('sesiones', help='Scrape sesiones individuales (usa datos de sala)')
    p_sesiones.add_argument('--headless', action='store_true', default=True,
                            help='Ejecutar en modo headless (default: True)')
    p_sesiones.add_argument('--turno', '-t', type=str, default=None,
                            help='Filtrar por turno (1/m/mañana, 2/md/medio, 3/t/tarde)')
    p_sesiones.add_argument('--verbose', action='store_true',
                            help='Habilitar logging verbose en consola')

    # Sala
    p_sala = subparsers.add_parser('sala', help='Scrape distribución de sala de diálisis')
    p_sala.add_argument('--turno', type=str, default=None,
                        help='Filtrar por turno (1/m/mañana, 2/md/medio, 3/t/tarde)')

    # Fichas
    p_fichas = subparsers.add_parser('fichas', help='Procesar fichas de pacientes')
    p_fichas.add_argument('--select', action='store_true',
                          help='Usar pacientes seleccionados')

    # Informe
    p_informe = subparsers.add_parser('informe',
                                      help='Generar informes Word con plantillas')
    p_informe.add_argument('--templates', type=str,
                           help='Nombres parciales de plantillas separados por coma')

    # Programacion
    p_prog = subparsers.add_parser('programacion',
                                   aliases=['seguimiento'],
                                   help='Generar CSV de programación/seguimiento de pacientes')
    p_prog.add_argument('--output', '-o', type=str,
                        help='Archivo de salida (default: data/programacion.csv)')
    p_prog.add_argument('--select', action='store_true',
                        help='Usar solo pacientes seleccionados')
    p_prog.add_argument('--secuencia', '-s', type=str,
                        help='Filtrar por secuencia (lmv, mjs)')
    p_prog.add_argument('--turno', '-t', type=str,
                        help='Filtrar por turno (1, 2, 3)')
    p_prog.add_argument('--lado', '-l', type=str,
                        help='Filtrar por lado (a, b, c, r)')

    # Notas
    p_notas = subparsers.add_parser('notas',
                                    help='Escribir notas médicas en sesiones de pacientes')
    p_notas.add_argument('texto', nargs='?',
                        help='Texto de la nota a escribir')
    p_notas.add_argument('resto', nargs='*',
                        help='Filtros de selección: s=lmv t=1 l=a (OBSOLETO: usar flags)')
    p_notas.add_argument('--tags', type=str,
                        help='Tags de pacientes separados por coma (ej: "#juan,#maria")')
    p_notas.add_argument('--preset', type=str,
                        help='Usar nota genérica predefinida (inicio, intermedio, salida, completa)')
    p_notas.add_argument('--secuencia', '-s', type=str,
                        help='Filtrar por secuencia (lmv, mjs)')
    p_notas.add_argument('--turno', '-t', type=str,
                        help='Filtrar por turno (1, 2, 3, mañana, tarde, etc.)')
    p_notas.add_argument('--lado', '-l', type=str,
                        help='Filtrar por lado (a, b, c, r)')
    p_notas.add_argument('--overwrite', action='store_true', default=False,
                        help='Sobreescribir nota existente en lugar de agregar')
    p_notas.add_argument('--include-absent', action='store_true', default=False,
                        help='Incluir pacientes sin registro de atención (ausentes)')
    p_notas.add_argument('--gui', action='store_true', default=False,
                        help='Mostrar navegador (por defecto es headless)')

    # Note Template / Plantilla
    p_note_template = subparsers.add_parser('note_template',
                                            aliases=['plantilla_nota', 'plantilla'],
                                            help='Generar plantilla de notas por turno')
    p_note_template.add_argument('--turno', '-t', type=str,
                                help='Turno (1/2/3, m/md/t, mañana/medio/tarde)')
    p_note_template.add_argument('--listado', action='store_true', default=False,
                                help='Generar solo listado de tags de pacientes en sala')
    p_note_template.add_argument('resto', nargs='*',
                                help='Turno (1/2/3) o formato antiguo t=N (backward compat)')

    # PDF
    subparsers.add_parser('pdf', help='Gestión de PDFs')

    # Cargar Exámenes
    p_cargar_examenes = subparsers.add_parser('cargar_examenes',
                                              help='Carga exámenes desde CSV/Excel a VidaDial')
    p_cargar_examenes.add_argument('--file', '-f', type=str, required=True,
                                   help='Ruta al archivo CSV/Excel con datos de laboratorio')
    p_cargar_examenes.add_argument('--mes', '-m', type=str,
                                   help='Mes a cargar (enero, febrero, etc.). Auto-detecta si no se especifica')
    p_cargar_examenes.add_argument('--verbose', action='store_true',
                                   help='Logging detallado en consola')
    p_cargar_examenes.add_argument('--gui', action='store_true',
                                   help='Mostrar navegador (por defecto headless)')

    # Iniciar
    p_iniciar = subparsers.add_parser('iniciar',
                                       help='Flujo de inicio completo (login, sala, sesiones)')
    p_iniciar.add_argument('--censo', action='store_true', default=False,
                           help='Actualizar censo de pacientes y fichas (hd pacientes + hd fichas). Puede demorar ~15 min')

    # Config
    subparsers.add_parser('config', help='Configurar API keys')

    # Update
    p_update = subparsers.add_parser(
        'update',
        help='Actualizar repositorio local desde GitHub'
    )
    p_update.add_argument('--check', action='store_true',
                          help='Solo verificar estado local/remoto (sin aplicar cambios)')
    p_update.add_argument('--remote', type=str, default='origin',
                          help='Nombre de remoto git (default: origin)')
    p_update.add_argument('--branch', type=str,
                          help='Rama a actualizar (default: rama actual)')
    p_update.add_argument('--stash', action='store_true', default=False,
                          help='Stash automático de cambios locales antes de actualizar')
    p_update.add_argument('--skip-tests', action='store_true', default=False,
                          help='Omitir smoke tests post-update')
    p_update.add_argument('--with-deps', action='store_true', default=False,
                          help='Forzar reinstalación de dependencias (requirements + pip install -e .)')
    p_update.add_argument('--with-browser', action='store_true', default=False,
                          help='Instalar/actualizar navegador Playwright (chromium)')
    p_update.add_argument('--no-fetch', action='store_true', default=False,
                          help='Omitir git fetch (usa refs locales)')
    p_update.add_argument('--fallback-no-git', action='store_true', default=False,
                          help='Usar fallback por ZIP si git no está disponible o el repo no es git')
    p_update.add_argument('--zip-url', type=str, default=DEFAULT_UPDATE_ZIP_URL,
                          help='URL del ZIP de actualización para fallback sin git')

    # Seleccionar
    p_select = subparsers.add_parser('seleccionar',
                                     help='Selector de pacientes (CLI)')
    p_select.add_argument('--select', type=str,
                         help='Quick select string (ej: "1-5,7,9-12")')
    p_select.add_argument('--tags', type=str,
                         help='Tags de pacientes separados por coma (ej: "#juan,#maria")')
    p_select.add_argument('--auto', '-y', action='store_true',
                         help='Seleccionar automáticamente sin confirmación')
    p_select.add_argument('filters', nargs='*',
                         help='Filtros formato key=value (ej: s=lmv t=1 l=a)')

    return parser


# ============================================================================
# COMMAND REGISTRY - Mapeo comando → función
# ============================================================================

COMMAND_HANDLERS = {
    'login': cmd_login,
    'logout': cmd_logout,
    'pacientes': cmd_pacientes,
    'sesiones': cmd_sesiones,
    'sala': cmd_sala,
    'iniciar': cmd_iniciar,
    'fichas': cmd_fichas,
    'informe': cmd_informe,
    'programacion': cmd_programacion,
    'seguimiento': cmd_programacion,  # Alias
    'notas': cmd_notas,
    'note_template': cmd_note_template,
    'plantilla_nota': cmd_note_template,  # Alias
    'plantilla': cmd_note_template,  # Alias preferido
    'pdf': cmd_pdf,
    'cargar_examenes': cmd_cargar_examenes,
    'config': cmd_config,
    'update': cmd_update,
    'seleccionar': cmd_seleccionar,
}


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

def main() -> int:
    """Punto de entrada principal"""
    parser = setup_argparse()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    # Ejecutar comando correspondiente
    handler = COMMAND_HANDLERS.get(args.command)

    if handler:
        try:
            return handler(args)

        except KeyboardInterrupt:
            print("\n\n[!] Operación cancelada por el usuario")
            return 130

        except Exception as e:
            logger = get_logger(__name__)
            logger.exception(f"Error ejecutando comando '{args.command}'")
            print(f"\n[X] Error: {e}")
            print("Revisa los logs para más detalles")
            return 1
    else:
        print(f"Error: comando '{args.command}' no reconocido")
        return 1


if __name__ == '__main__':
    sys.exit(main())
