"""Transformación de datos para mail merge con plantillas Word"""

from typing import Dict, List, Optional, Any
from pathlib import Path
import json
import logging

from .rut import clean_rut


class FormsTransformer:
    """Convierte datos de sesiones/pacientes a formato plano para docx-mailmerge"""

    def __init__(self, base_data_dir: Optional[Path] = None):
        self.logger = logging.getLogger(__name__)

        if base_data_dir is None:
            # Default a ../data/ desde hd/
            self.base_data_dir = Path(__file__).parent.parent.parent / "data"
        else:
            self.base_data_dir = Path(base_data_dir)

    def flatten_patient_data(self, patient: Dict) -> Dict[str, str]:
        """
        Carga y aplana todos los datos de un paciente para mail merge

        PRIORIDAD DE DATOS:
        1. Ficha clínica (todas las secciones) - MÁXIMA PRIORIDAD
        2. Sesión individual más reciente - Solo campos que faltan

        Carga desde:
        - data/{rut}/ficha/informacion_general.json
        - data/{rut}/ficha/riesgo_caida.json
        - data/{rut}/ficha/tratamiento_farmacológico.json
        - data/{rut}/ficha/acceso_vascular.json
        - data/{rut}/ficha/examenes.json
        - data/{rut}/sesiones/{fecha}_sesion.json (respaldo)

        Args:
            patient: Dict con al menos {'run': 'RUT'}

        Returns:
            Dict plano con todos los campos para mail merge
        """
        rut = patient.get("run", "UNKNOWN")
        clean_run = clean_rut(rut)
        patient_dir = self.base_data_dir / clean_run / "ficha"

        merge_data: Dict[str, str] = {}

        # ========================================
        # FASE 1: CARGAR TODOS LOS DATOS DE FICHA
        # ========================================

        # 1. Información General
        info_path = patient_dir / "informacion_general.json"
        if info_path.exists():
            try:
                with open(info_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                for k, v in data.items():
                    # Transformaciones específicas
                    if k == 'dias_dialisis' or k == 'dias dialisis':
                        # Normalizar el nombre del campo
                        field_key = 'dias_dialisis'
                        if v == "Martes - Jueves - Sábado":
                            v = "martes, jueves y sábado"
                        elif v == "Lunes - Miercoles - Viernes":
                            v = "lunes, miércoles y viernes"
                        merge_data[field_key] = v
                    elif k == 'turno' and isinstance(v, str):
                        merge_data[k] = v.lower()
                    elif k == 'antecedentes_morbidos' and isinstance(v, list):
                        # Unir antecedentes con saltos de línea
                        merge_data[k] = '\n'.join(v) if v else ""
                        # También crear una versión con comas para uso en línea
                        merge_data[f"{k}_inline"] = ', '.join(v) if v else ""
                    else:
                        # Manejar valores None y convertir a string
                        if v is None:
                            merge_data[k] = ""
                        else:
                            merge_data[k] = str(v) if not isinstance(v, str) else v

            except Exception as e:
                self.logger.error(f"Error cargando info general para {rut}: {e}")

        # 2. Riesgo de Caída
        riesgo_path = patient_dir / "riesgo_caida.json"
        if riesgo_path.exists():
            try:
                with open(riesgo_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                # Solo contiene metadatos, el riesgo real está en informacion_general
                for key in ["RUN:", "PACIENTE:", "CENTRO DIÁLISIS:"]:
                    if key in data:
                        merge_data.setdefault(key, str(data[key]))

            except Exception as e:
                self.logger.error(f"Error cargando riesgo caída para {rut}: {e}")

        # 3. Tratamiento Farmacológico
        meds_path = patient_dir / "tratamiento_farmacologico.json"
        if not meds_path.exists():
            meds_path = patient_dir / "tratamiento_farmacológico.json"
        if meds_path.exists():
            try:
                with open(meds_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                # Campos de nivel superior
                for key in ["RUN:", "PACIENTE:", "CENTRO DIÁLISIS:"]:
                    if key in data:
                        merge_data.setdefault(key, str(data[key]))

                # Campos de medicamentos individuales (listado con viñeta)
                if "medicamentos" in data and data["medicamentos"]:
                    active_meds = [m for m in data["medicamentos"]
                                   if m.get('estado', '').upper() == 'ACTIVO']
                    if active_meds:
                        merge_data['medicamento_nombre'] = '\n'.join(
                            f"• {m.get('nombre', '')}" for m in active_meds)
                        merge_data['medicamento_dosis'] = '\n'.join(
                            f"• {m.get('dosis', '')}" for m in active_meds)
                        merge_data['medicamento_via_administracion'] = '\n'.join(
                            f"• {m.get('via_administracion', '')}" for m in active_meds)
                        merge_data['medicamento_fecha_indicacion'] = '\n'.join(
                            f"• {m.get('fecha_indicacion', '')}" for m in active_meds)
                        merge_data['medicamento_fecha_termino'] = '\n'.join(
                            f"• {m.get('fecha_termino', '')}" for m in active_meds)
                        merge_data['medicamento_estado'] = '\n'.join(
                            f"• {m.get('estado', '')}" for m in active_meds)
                        merge_data['medicamento_observacion'] = '\n'.join(
                            f"• {m.get('observacion', '')}" for m in active_meds)

            except Exception as e:
                self.logger.error(f"Error cargando medicamentos para {rut}: {e}")

        # 4. Acceso Vascular
        access_path = patient_dir / "acceso_vascular.json"
        if access_path.exists():
            try:
                with open(access_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if "rows" in data and isinstance(data["rows"], list) and len(data["rows"]) > 0:
                        # Tomar primera fila (acceso actual/más reciente)
                        row = data["rows"][0]
                        # Columnas: Tipo, Fecha Inicio, Estado, Ubicacion, Estado Uso, Fecha Termino
                        cols = ["tipo", "fecha_inicio", "estado", "ubicacion", "estado_uso", "fecha_termino"]
                        for i, col in enumerate(cols):
                            if i < len(row):
                                merge_data[f"acceso_{col}"] = str(row[i])

            except Exception as e:
                self.logger.error(f"Error cargando acceso vascular para {rut}: {e}")

        # 5. Exámenes (mes más reciente con datos)
        exams_path = patient_dir / "examenes.json"
        if exams_path.exists():
            try:
                with open(exams_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                if "exams_by_year_month" in data:
                    years = data["exams_by_year_month"]

                    # Mapeo de meses en español a números para ordenar correctamente
                    month_order = {
                        "ene": 1, "feb": 2, "mar": 3, "abr": 4,
                        "may": 5, "jun": 6, "jul": 7, "ago": 8,
                        "sep": 9, "oct": 10, "nov": 11, "dic": 12
                    }

                    # Buscar el mes más reciente con al menos un valor no vacío
                    latest_year = None
                    latest_month = None
                    latest_exams = None

                    # Ordenar años de más reciente a más antiguo
                    sorted_years = sorted(years.keys(), reverse=True)

                    for year in sorted_years:
                        months = years[year]
                        # Ordenar meses de más reciente a más antiguo
                        sorted_months = sorted(
                            months.keys(),
                            key=lambda m: month_order.get(m, 0),
                            reverse=True
                        )

                        for month in sorted_months:
                            exams_list = months[month]
                            # Verificar si hay al menos un examen con valor
                            has_values = any(
                                exam.get("value", "").strip()
                                for exam in exams_list
                            )

                            if has_values:
                                latest_year = year
                                latest_month = month
                                latest_exams = exams_list
                                break

                        if latest_exams:
                            break

                    # Si encontramos exámenes con valores, procesarlos
                    if latest_exams:
                        # Registrar la fecha de los exámenes
                        exam_date = f"{latest_month} {latest_year}"
                        merge_data["exam_fecha"] = exam_date
                        self.logger.info(f"Exámenes más recientes para {rut}: {exam_date}")

                        for exam in latest_exams:
                            # IMPORTANTE: El campo se llama "exam" no "name" en la estructura
                            name = exam.get("exam", "")
                            value = exam.get("value", "")
                            unit = exam.get("unit", "")

                            # Crear campo exam_{nombre} con el formato esperado por la plantilla
                            if name:
                                # Mantener las mayúsculas como están en el nombre del examen
                                field_name = f"exam_{name.replace(' ', '_').replace('/', '_').replace('.', '')}"

                                # Crear campo para valor
                                merge_data[field_name] = value if value and value.strip() else ""

                                # Crear campo separado para unidad
                                merge_data[f"{field_name}_unit"] = unit if unit and unit.strip() else ""
                    else:
                        self.logger.warning(f"No se encontraron exámenes con valores para {rut}")
                        merge_data["exam_fecha"] = ""

            except Exception as e:
                self.logger.error(f"Error cargando exámenes para {rut}: {e}", exc_info=True)

        # ========================================
        # FASE 2: SESIONES DESDE FICHA (PRIORIDAD)
        # ========================================
        # ficha/sesiones.json tiene los campos con nombres exactos de la plantilla

        ficha_sesiones_path = patient_dir / "sesiones.json"
        if ficha_sesiones_path.exists():
            try:
                with open(ficha_sesiones_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                sessions_list = data.get("sessions", [])
                if sessions_list:
                    # Última sesión (más reciente)
                    latest = sessions_list[-1]

                    # Pasar todos los campos directamente con sus nombres originales
                    for k, v in latest.items():
                        if v is not None:
                            merge_data.setdefault(k, str(v))

                    self.logger.info(f"Sesión de ficha cargada para {rut}: {latest.get('DÍA', '?')}")

            except Exception as e:
                self.logger.error(f"Error cargando ficha/sesiones para {rut}: {e}", exc_info=True)

        # ========================================
        # FASE 2b: SESIÓN INDIVIDUAL (RESPALDO)
        # ========================================
        # Solo para campos que no están en ficha/sesiones.json
        # (notas médicas, información final, personal, etc.)

        session_file = self.base_data_dir / "sessions" / f"{clean_run}_session.json"
        if session_file.exists():
            try:
                with open(session_file, 'r', encoding='utf-8') as f:
                    session_data = json.load(f)

                if 'session_details' in session_data:
                    details = session_data['session_details']

                    # Helper para extraer value de dict {value, unit}
                    def extract_value(item):
                        if isinstance(item, dict):
                            return str(item.get('value', '')) if item.get('value') else ""
                        return str(item) if item else ""

                    # Información general de sesión (Na, K, Ca, concentrado, QD, etc.)
                    # Estos campos solo existen en la sesión individual, no en ficha/sesiones.json
                    if 'informacion_general' in details:
                        for k, v in details['informacion_general'].items():
                            merge_data.setdefault(k, extract_value(v))

                    # Peso y signos vitales de sesión individual
                    if 'peso_signos_vitales' in details:
                        peso_sv = details['peso_signos_vitales']
                        if 'pesos' in peso_sv:
                            for k, v in peso_sv['pesos'].items():
                                merge_data.setdefault(k, extract_value(v))
                        if 'signos_vitales' in peso_sv:
                            for k, v in peso_sv['signos_vitales'].items():
                                merge_data.setdefault(k, extract_value(v))

                    # Visitas / Notas médicas (solo en sesión individual)
                    merge_data.setdefault('nota_md', details.get('visita_medica', ''))
                    merge_data.setdefault('nota_eu', details.get('visita_enfermeria', ''))
                    merge_data.setdefault('nota_nutri', details.get('visita_nutricionista', ''))

                    # Información final
                    if 'informacion_final' in details:
                        for k, v in details['informacion_final'].items():
                            merge_data.setdefault(k, extract_value(v))

                    # Personal
                    if 'personal' in details:
                        for k, v in details['personal'].items():
                            merge_data.setdefault(k, str(v) if v else "")

                    # Reacciones adversas
                    if 'reacciones_adversas' in details:
                        merge_data.setdefault('reacciones_adversas', ', '.join(details['reacciones_adversas']))

            except Exception as e:
                self.logger.error(f"Error cargando sesión individual para {rut}: {e}", exc_info=True)

        # ========================================
        # FASE 3: CAMPOS COMPATIBLES Y ALIASES
        # ========================================
        self._add_template_compatible_fields(merge_data)

        return merge_data

    def _add_template_compatible_fields(self, merge_data: Dict[str, str]) -> None:
        """
        Agrega aliases y campos por defecto para la plantilla.
        Los campos de sesiones (complicaciones, pesos, signos vitales, etc.)
        ya vienen con nombres correctos desde ficha/sesiones.json.
        Modifica merge_data in-place.
        """

        # 1. Acceso vascular - inferir tipos de trocar/CVC
        if 'acceso_tipo' in merge_data:
            tipo = merge_data['acceso_tipo'].lower()
            merge_data.setdefault('trocar_nativa', 'X' if ('nativ' in tipo or 'fav' in tipo) else '')
            merge_data.setdefault('trocar_protesis', 'X' if 'protes' in tipo else '')
            merge_data.setdefault('cvc_permanente', 'X' if ('tunel' in tipo or 'permanente' in tipo) else '')
            merge_data.setdefault('cvc_transitorio', 'X' if ('transit' in tipo or 'temporal' in tipo) else '')

    def flatten_session_data(self, session: Dict) -> Dict[str, str]:
        """
        Convierte datos de sesión a formato plano compatible con mail merge

        Transforma estructura anidada con value/unit a formato plano:
        - Solo valores (sin dict value/unit)
        - Nombres estandarizados (minúsculas + guiones bajos)
        - Tabla de unidades en campo _unidades
        - registro_tratamiento formateado como tabla texto

        Args:
            session: Dict con session_details anidados

        Returns:
            Dict plano para mail merge
        """
        details = session.get("session_details", {})
        flattened: Dict[str, str] = {}
        unidades: Dict[str, str] = {}

        # 1. Campos básicos del paciente
        for key in ["run", "nombres", "apellidos", "monitor", "turno", "estado", "ficha_id"]:
            if key in session:
                flattened[key] = str(session[key])

        # 2. Fields (información general)
        if "fields" in details:
            fields = details["fields"]
            for k, v in fields.items():
                field_name = k.lower().replace(" ", "_")
                flattened[field_name] = str(v)

        # 3. Prescripción
        if "prescripción" in details:
            for k, v in details["prescripción"].items():
                field_name = f"prescripcion_{k.lower().replace(' ', '_')}"

                if isinstance(v, dict) and "value" in v:
                    flattened[field_name] = str(v["value"])
                    if "unit" in v and v["unit"]:
                        unidades[field_name] = v["unit"]
                else:
                    flattened[field_name] = str(v)

        # 4. Pre-diálisis
        if "pre_dialisis" in details:
            for k, v in details["pre_dialisis"].items():
                field_name = f"pre_{k.lower().replace(' ', '_')}"

                if isinstance(v, dict) and "value" in v:
                    flattened[field_name] = str(v["value"])
                    if "unit" in v and v["unit"]:
                        unidades[field_name] = v["unit"]
                else:
                    flattened[field_name] = str(v)

        # 5. Post-diálisis
        if "post_dialisis" in details:
            for k, v in details["post_dialisis"].items():
                field_name = f"post_{k.lower().replace(' ', '_')}"

                if isinstance(v, dict) and "value" in v:
                    flattened[field_name] = str(v["value"])
                    if "unit" in v and v["unit"]:
                        unidades[field_name] = v["unit"]
                else:
                    flattened[field_name] = str(v)

        # 6. Parámetros
        if "parametros" in details:
            for k, v in details["parametros"].items():
                field_name = f"param_{k.lower().replace(' ', '_')}"

                if isinstance(v, dict) and "value" in v:
                    flattened[field_name] = str(v["value"])
                    if "unit" in v and v["unit"]:
                        unidades[field_name] = v["unit"]
                else:
                    flattened[field_name] = str(v)

        # 7. Registro de Tratamiento (tabla)
        if "registro_tratamiento" in details:
            registros = details["registro_tratamiento"]
            if isinstance(registros, list) and registros:
                # Formatear como tabla de texto
                table_lines = ["Hora\tPresión\tUF\tQb\tQd"]
                for reg in registros:
                    hora = reg.get("hora", "")
                    presion = reg.get("presion", "")
                    uf = reg.get("uf", "")
                    qb = reg.get("qb", "")
                    qd = reg.get("qd", "")
                    table_lines.append(f"{hora}\t{presion}\t{uf}\t{qb}\t{qd}")

                flattened["registro_tratamiento_tabla"] = "\n".join(table_lines)

        # 8. Agregar tabla de unidades
        if unidades:
            flattened["_unidades"] = json.dumps(unidades, ensure_ascii=False)

        return flattened

    def flatten_multiple_patients(self, patients: List[Dict]) -> List[Dict[str, str]]:
        """
        Aplana datos de múltiples pacientes

        Args:
            patients: Lista de pacientes

        Returns:
            Lista de dicts planos listos para mail merge
        """
        return [self.flatten_patient_data(p) for p in patients]

    def flatten_multiple_sessions(self, sessions: List[Dict]) -> List[Dict[str, str]]:
        """
        Aplana datos de múltiples sesiones

        Args:
            sessions: Lista de sesiones

        Returns:
            Lista de dicts planos listos para mail merge
        """
        return [self.flatten_session_data(s) for s in sessions]
