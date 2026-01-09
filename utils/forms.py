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
        meds_path = patient_dir / "tratamiento_farmacológico.json"
        if meds_path.exists():
            try:
                with open(meds_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                # Campos de nivel superior
                for key in ["RUN:", "PACIENTE:", "CENTRO DIÁLISIS:"]:
                    if key in data:
                        merge_data.setdefault(key, str(data[key]))

                # Mapeo específico de medicamentos a fármacos por tipo
                if "medicamentos" in data and data["medicamentos"]:
                    for med in data["medicamentos"]:
                        nombre = med.get('nombre', '').lower()
                        dosis = med.get('dosis', '')
                        estado = med.get('estado', '').upper()

                        # Solo mapear medicamentos activos
                        if estado == 'ACTIVO':
                            # Mapeo por tipo de fármaco
                            if 'fierro' in nombre or 'venofer' in nombre or 'ferrlecit' in nombre or 'hierro' in nombre:
                                merge_data.setdefault('farmaco_fierro', f"{med.get('nombre', '')} - {dosis}")
                            elif 'epo' in nombre or 'eritropoyetina' in nombre or 'recormon' in nombre or 'hemax' in nombre:
                                merge_data.setdefault('farmaco_epo', f"{med.get('nombre', '')} - {dosis}")
                            elif 'calcitriol' in nombre or 'rocaltrol' in nombre:
                                merge_data.setdefault('farmaco_calcitriol', f"{med.get('nombre', '')} - {dosis}")
                            elif 'vitamina' in nombre or 'vitamin' in nombre:
                                merge_data.setdefault('farmaco_vitamina', f"{med.get('nombre', '')} - {dosis}")
                            elif 'antibiotico' in nombre or 'antibiotic' in nombre or 'ceftriaxona' in nombre or 'vancomicina' in nombre:
                                merge_data.setdefault('farmaco_antibiotico', f"{med.get('nombre', '')} - {dosis}")
                            else:
                                # Fármaco no clasificado - agregar a "otro" si no hay ninguno
                                if not merge_data.get('farmaco_otro'):
                                    merge_data.setdefault('farmaco_otro', f"{med.get('nombre', '')} - {dosis}")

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
        # FASE 2: SESIÓN INDIVIDUAL (SOLO RESPALDO)
        # ========================================
        # Cargar sesión individual más reciente SOLO para campos que no están en ficha

        sessions_dir = self.base_data_dir / clean_run / "sesiones"
        if sessions_dir.exists():
            try:
                # Buscar archivos de sesión ordenados por fecha (más reciente primero)
                session_files = sorted(sessions_dir.glob("*_sesion.json"), reverse=True)

                if session_files:
                    latest_session_file = session_files[0]

                    with open(latest_session_file, 'r', encoding='utf-8') as f:
                        session_data = json.load(f)

                    # Extraer fecha de la sesión del nombre del archivo
                    session_date = latest_session_file.stem.replace('_sesion', '')
                    merge_data.setdefault('session_fecha', session_date)
                    merge_data.setdefault('fecha_sesion', session_date)

                    # Campos top-level de sesión
                    if 'secuencia' in session_data:
                        merge_data.setdefault('secuencia', session_data['secuencia'])
                    if 'monitor' in session_data:
                        merge_data.setdefault('monitor', session_data['monitor'])
                    if 'turno' in session_data:
                        merge_data.setdefault('turno', session_data['turno'])

                    # Procesar session_details
                    if 'session_details' in session_data:
                        details = session_data['session_details']

                        # Helper para extraer value de dict {value, unit}
                        def extract_value(item):
                            if isinstance(item, dict):
                                return str(item.get('value', '')) if item.get('value') else ""
                            return str(item) if item else ""

                        # Información general de la sesión (SOLO SI NO EXISTE)
                        if 'informacion_general' in details:
                            for k, v in details['informacion_general'].items():
                                # Caso especial para QT: concatenar value + unit
                                if k == 'QT' and isinstance(v, dict):
                                    val_qt = str(v.get('value', '')) if v.get('value') else ""
                                    unit_qt = str(v.get('unit', '')) if v.get('unit') else ""
                                    val = f"{val_qt}{unit_qt}".strip()
                                else:
                                    val = extract_value(v)

                                # Campos con nombres EXACTOS según lista preferida del usuario
                                if k == 'FILTRO':
                                    merge_data.setdefault('FILTRO', val)
                                elif k == 'USO FILTRO':
                                    merge_data.setdefault('USO FILTRO', val)
                                elif k == 'USO LA':
                                    merge_data.setdefault('USO LA', val)
                                elif k == 'USO LV':
                                    merge_data.setdefault('USO LV', val)
                                elif k == '% VOLUMEN RESIDUAL':
                                    merge_data.setdefault('volumen_residual', val)
                                elif k == 'CONCENTRADO':
                                    merge_data.setdefault('concentrado', val)
                                elif k == 'SODIO (NA)':
                                    merge_data.setdefault('sodio', val)
                                elif k == 'POTASIO (K)':
                                    merge_data.setdefault('potasio', val)
                                elif k == 'CALCIO (CA)':
                                    merge_data.setdefault('exam_Calcio', val)
                                elif k == 'BICARBONATO':
                                    merge_data.setdefault('exam_Bicarbonato', val)
                                elif k == 'TEST PURISTERIL RESIDUAL':
                                    merge_data.setdefault('puriesteril', val)
                                elif k == 'QT':
                                    merge_data.setdefault('QT', val)
                                elif k == 'TEMPERATURA MÁQUINA':
                                    merge_data.setdefault('temp_maquina', val)
                                elif k == 'QB':
                                    merge_data.setdefault('QB', val)
                                elif k == 'CONDUCTIVIDAD':
                                    merge_data.setdefault('conductividad', val)
                                elif k == 'QD':
                                    merge_data.setdefault('QD', val)
                                elif k == 'HEPARINA DE INICIO':
                                    merge_data.setdefault('hep_inicio', val)
                                elif k == 'HEPARINA DE MANTENCIÓN':
                                    merge_data.setdefault('hep_mantencion', val)
                                elif k == 'VUT':
                                    merge_data.setdefault('VUT', val)
                                elif k == 'UF MAX TOTAL':
                                    merge_data.setdefault('uf_max_total', val)

                        # Peso y signos vitales
                        if 'peso_signos_vitales' in details:
                            peso_sv = details['peso_signos_vitales']

                            # Pesos (nombres EXACTOS según lista preferida)
                            if 'pesos' in peso_sv:
                                pesos = peso_sv['pesos']
                                for k, v in pesos.items():
                                    val = extract_value(v)

                                    if k == 'PESO DIÁLISIS ANTERIOR':
                                        merge_data.setdefault('peso_anterior', val)
                                    elif k == 'PESO SECO ESTIMADO':
                                        merge_data.setdefault('PESO SECO ESTIMADO', val)
                                    elif k == 'PESO DE INGRESO':
                                        merge_data.setdefault('peso_ingreso_bruto', val)
                                    elif k == 'DESCUENTO DE INGRESO':
                                        merge_data.setdefault('descuento_ingreso', val)
                                    elif k == 'PESO DE INGRESO REAL':
                                        merge_data.setdefault('peso_ingreso_neto', val)
                                    elif k == 'PESO DE EGRESO':
                                        merge_data.setdefault('peso_egreso_bruto', val)
                                    elif k == 'DESCUENTO DE EGRESO':
                                        merge_data.setdefault('descuento_egreso', val)
                                    elif k == 'PESO DE EGRESO REAL':
                                        merge_data.setdefault('peso_egreso_neto', val)
                                    elif k == 'INCREMENTO DE PESO (+)':
                                        merge_data.setdefault('peso_acumulado_ingreso', val)

                            # Signos vitales (nombres EXACTOS)
                            if 'signos_vitales' in peso_sv:
                                signos = peso_sv['signos_vitales']
                                for k, v in signos.items():
                                    val = extract_value(v)

                                    if k == 'P/A INGRESO':
                                        merge_data.setdefault('pa_ingreso', val)
                                    elif k == 'PULSO INGRESO':
                                        merge_data.setdefault('pulso_ingreso', val)
                                    elif k == 'TEMPERATURA INGRESO':
                                        merge_data.setdefault('temp_ingreso', val)
                                    elif k == 'P/A EGRESO':
                                        merge_data.setdefault('pa_egreso', val)
                                    elif k == 'PULSO EGRESO':
                                        merge_data.setdefault('pulso_egreso', val)
                                    elif k == 'TEMPERATURA EGRESO':
                                        merge_data.setdefault('temp_egreso', val)

                        # Registro de tratamiento (primera entrada)
                        if 'registro_tratamiento' in details and details['registro_tratamiento']:
                            reg = details['registro_tratamiento'][0]
                            for k, v in reg.items():
                                field_name = f"tratamiento_{k.lower().replace(' ', '_').replace('/', '_').replace('(', '').replace(')', '').replace('.', '')}"
                                merge_data.setdefault(field_name, extract_value(v))

                        # Visitas
                        for visit_type in ['visita_medica', 'visita_enfermeria', 'visita_nutricionista']:
                            if visit_type in details and details[visit_type]:
                                merge_data.setdefault(visit_type, str(details[visit_type]))

                        # Notas médicas
                        merge_data.setdefault('nota_md', details.get('visita_medica', ''))
                        merge_data.setdefault('nota_eu', details.get('visita_enfermeria', ''))
                        merge_data.setdefault('nota_nutri', details.get('visita_nutricionista', ''))

                        # Información final
                        if 'informacion_final' in details:
                            for k, v in details['informacion_final'].items():
                                val = extract_value(v)

                                if k == 'SUERO RESIDUAL':
                                    merge_data.setdefault('suero_residual', val)
                                elif k == 'INGRESO ORAL':
                                    merge_data.setdefault('ingreso_oral', val)
                                elif k == 'INGRESO PARENTERAL':
                                    merge_data.setdefault('ingreso_parenteral', val)

                                field_name = k.lower().replace(' ', '_')
                                merge_data.setdefault(field_name, val)

                        # Fields adicionales
                        if 'fields' in details:
                            for k, v in details['fields'].items():
                                field_name = k.lower().replace(' ', '_')
                                merge_data.setdefault(field_name, extract_value(v))

                        # Personal
                        if 'personal' in details:
                            personal = details['personal']
                            merge_data.setdefault('aux_prep_maq', personal.get('AUX. PRE. MAQ.', ''))
                            merge_data.setdefault('aux_sala_reu', personal.get('AUX. SALA REUSO', ''))
                            merge_data.setdefault('eu_conexion', personal.get('ENFERMERA/O CONEXIÓN', ''))
                            merge_data.setdefault('eu_sala', personal.get('ENFERMERA/O SALA', ''))
                            merge_data.setdefault('eu_desconexion', personal.get('ENFERMERA/O DESCONEXIÓN', ''))

                        # Reacciones adversas
                        if 'reacciones_adversas' in details:
                            merge_data.setdefault('reacciones_adversas', ', '.join(details['reacciones_adversas']))

                    self.logger.info(f"Sesión cargada para {rut}: {session_date}")
                else:
                    self.logger.warning(f"No se encontraron archivos de sesión para {rut}")

            except Exception as e:
                self.logger.error(f"Error cargando sesiones para {rut}: {e}", exc_info=True)

        # ========================================
        # FASE 3: CAMPOS COMPATIBLES Y ALIASES
        # ========================================
        self._add_template_compatible_fields(merge_data)

        return merge_data

    def _add_template_compatible_fields(self, merge_data: Dict[str, str]) -> None:
        """
        Agrega SOLO aliases esenciales según lista de campos preferidos.
        Modifica merge_data in-place.
        """

        # 1. codigo_ficha (alias de ficha_id)
        if 'ficha_id' in merge_data:
            merge_data.setdefault('codigo_ficha', merge_data['ficha_id'])

        # 2. fecha_sesion (alias de session_fecha si existe)
        if 'session_fecha' in merge_data:
            merge_data.setdefault('fecha_sesion', merge_data['session_fecha'])

        # 3. diagnosticos (alias de antecedentes_morbidos)
        if 'antecedentes_morbidos' in merge_data:
            merge_data.setdefault('diagnosticos', merge_data['antecedentes_morbidos'])

        # 4. Acceso vascular - inferir tipos de trocar/CVC
        if 'acceso_tipo' in merge_data:
            tipo = merge_data['acceso_tipo'].lower()
            merge_data.setdefault('trocar_nativa', 'X' if ('nativ' in tipo or 'fav' in tipo) else '')
            merge_data.setdefault('trocar_protesis', 'X' if 'protes' in tipo else '')
            merge_data.setdefault('cvc_permanente', 'X' if ('tunel' in tipo or 'permanente' in tipo) else '')
            merge_data.setdefault('cvc_transitorio', 'X' if ('transit' in tipo or 'temporal' in tipo) else '')

        # 5. Campos calculados
        # ingreso_total (oral + parenteral)
        try:
            oral = float(merge_data.get('ingreso_oral', 0) or 0)
            parenteral = float(merge_data.get('ingreso_parenteral', 0) or 0)
            merge_data.setdefault('ingreso_total', str(oral + parenteral))
        except (ValueError, TypeError):
            merge_data.setdefault('ingreso_total', '')

        # baja_peso_egreso (peso_ingreso_neto - peso_egreso_neto)
        try:
            peso_ing = float(merge_data.get('peso_ingreso_neto', 0) or 0)
            peso_egr = float(merge_data.get('peso_egreso_neto', 0) or 0)
            if peso_ing and peso_egr:
                merge_data.setdefault('baja_peso_egreso', str(peso_ing - peso_egr))
        except (ValueError, TypeError):
            merge_data.setdefault('baja_peso_egreso', '')

        # 6. Campos de complicaciones (vacíos por defecto)
        for field in ['ANGOR', 'ANSIEDAD', 'BRADICARDIA', 'CALAMBRES', 'CEFALEA',
                      'COAGULACION', 'DISMINUCI', 'EMBOLIA', 'FIEBRE', 'HEMATOMA',
                      'HIPERTENSION', 'HIPOTENSION', 'HOSPITALIZACION', 'NAUSEAS',
                      'REACCI', 'SANGRADO', 'TAQUICARDIA', 'VOMITOS']:
            merge_data.setdefault(field, '')

        # 7. Campos de tabla (vacíos por ahora - implementar después)
        for field in ['tabla_pa', 'tabla_av', 'tabla_acceso_vascular',
                      'modal_datos_acceso_vascular', 'tabla_examenes_anuales', 'tabla_farmacos']:
            merge_data.setdefault(field, '')

        # 8. Campos adicionales vacíos
        for field in ['estado_filtro', 'estado_circuito', 'estado_finalizacion',
                      'motivo_cierre', 'numero_dialisis']:
            merge_data.setdefault(field, '')

        # 9. Campos de medicamentos (vacíos por defecto - se llenan desde tratamiento_farmacológico)
        for field in ['farmaco_fierro', 'farmaco_epo', 'farmaco_calcitriol',
                      'farmaco_vitamina', 'farmaco_antibiotico', 'farmaco_otro']:
            merge_data.setdefault(field, '')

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
