# HD VidaDial

Herramienta de automatización médica para centros de hemodiálisis. Automatiza scraping de datos de pacientes, generación de documentos, y escritura de notas médicas en la plataforma VidaDial.

## ✨ Características

- **Arquitectura modular**: Punto de entrada único con comandos integrados
- **18+ comandos**: Login, scraping, generación de informes, notas médicas
- **Automatización web**: Playwright para interacción con VidaDial
- **Gestión de pacientes**: Filtrado por secuencia, turno, lado, y tags
- **Generación de documentos**: Mail merge con plantillas Word
- **Logging completo**: Sistema centralizado de logs para debugging
- **Conversión DOCX→PDF**: Procesamiento automático de documentos

## 🚀 Instalación

### 1. Instalar el paquete

```bash
pip install -r requirements.txt
pip install -e .
```

Esto crea el comando `hd` disponible globalmente.

### 2. Instalar navegadores Playwright

```bash
playwright install chromium
```

### 3. Configurar API keys (opcional)

```bash
hd config
```

## 📋 Comandos Principales

### Autenticación

```bash
# Iniciar sesión (modo GUI)
hd login

# Iniciar sesión (modo headless)
hd login --headless

# Cerrar sesión
hd logout
```

### Scraping de Datos

```bash
# Lista completa de pacientes
hd pacientes

# Distribución de sala (todos los turnos)
hd sala

# Distribución de sala (filtrado por turno)
hd sala --turno 1         # Turno Mañana (también: --turno m o --turno mañana)
hd sala --turno 2         # Turno Medio día (también: --turno md o --turno medio)
hd sala --turno 3         # Turno Tarde (también: --turno t o --turno tarde)

# Sesiones individuales (todos los pacientes)
hd sesiones

### Selección de Pacientes

```bash
# Selector interactivo CLI
hd seleccionar

# Filtrar por secuencia, turno y lado
hd seleccionar --secuencia lmv --turno 1 --lado a

# Forma abreviada
hd seleccionar -s lmv -t 1 -l a

# Seleccionar por tags
hd seleccionar --tags "#juan,#maria"
```

**Valores de filtros:**

- **Secuencia**: `lmv` (Lunes-Miércoles-Viernes) o `mjs` (Martes-Jueves-Sábado)
- **Turno**: `1` (Mañana), `2` (Medio día), `3` (Tarde)
- **Lado**: `a`, `b`, `c`, `r` (basado en número de monitor)

### Notas Médicas

```bash
# Escribir nota por tag
hd notas "Paciente estable" --tags "#paciente"

# Escribir nota con filtros
hd notas "Evolución favorable" --secuencia lmv --turno 1

# Usar preset genérico
hd notas --preset inicio --tags "#paciente"

# Mostrar navegador (default: headless)
hd notas "Nota médica" --tags "#paciente" --gui

# Sobreescribir en lugar de agregar
hd notas "Nueva nota completa" --tags "#paciente" --overwrite

# Incluir pacientes ausentes
hd notas "Llamar a paciente" --tags "#paciente" --include-absent
```

**Presets disponibles:**

- `inicio`: Nota de ingreso a sala
- `intermedio`: Nota de evolución durante sesión
- `salida`: Nota de egreso
- `completa`: Nota completa de inicio a fin

**Comportamiento de notas:**

- Por defecto **agrega** (append) al final de notas existentes
- Añade timestamp automático (HH:MM)
- Omite pacientes ausentes (sin registro de HD)
- Confirma antes de escribir a múltiples pacientes
- Ejecuta en modo headless por defecto

### Procesamiento de Fichas

```bash
# Procesar fichas de todos los pacientes
hd fichas

# Solo pacientes seleccionados
hd fichas --select
```

**Secciones extraídas:**

- Información General (datos demográficos, diagnósticos)
- Acceso Vascular (tipo, ubicación, fechas)
- Riesgo de Caída
- Sesiones de Diálisis
- Exámenes (laboratorio, imágenes)
- Evaluaciones AV
- Tratamiento Farmacológico

### Generación de Documentos

```bash
# Generar informes Word con plantillas
hd informe --templates "informe médico,certificado"

# Convertir DOCX a PDF
hd pdf

# Convertir desde directorio específico
hd pdf -d path/to/docs

# Con subdirectorios
hd pdf --recursive

# Sobrescribir PDFs existentes
hd pdf --overwrite
```

### Utilidades

```bash
# Configurar API keys
hd config

# Verificar si hay actualizaciones disponibles
hd update --check

# Actualizar desde GitHub (fast-forward only)
hd update

# Actualizar con cambios locales (stash automático)
hd update --stash

# Forzar reinstalación de dependencias Python (requirements + editable)
hd update --with-deps

# Actualizar e instalar navegador de Playwright
hd update --with-browser

# Fallback sin git: actualizar desde ZIP de GitHub
hd update --fallback-no-git

# Fallback sin git con URL ZIP personalizada
hd update --fallback-no-git --zip-url "https://github.com/ORG/REPO/archive/refs/heads/main.zip"

# Descargar documentos
hd documentos --select

# Generar plantilla de turno
hd note_template 1
```

## 📁 Estructura del Proyecto

```text
hd/
├── hd.py                    # Punto de entrada único
├── pyproject.toml           # Configuración de empaquetado
├── README.md
├── CLAUDE.md                # Guía para Claude Code
│
├── core/                    # Módulos compartidos
│   ├── config.py            # Configuración centralizada
│   ├── browser.py           # Factory de Playwright
│   ├── logging_helper.py    # Sistema de logging
│   └── data.py              # Gestor de JSONs
│
├── utils/                   # Utilidades de negocio
│   ├── rut.py               # Validación RUT chileno
│   ├── patients.py          # Filtros y selección
│   ├── forms.py             # Transformación para mail merge
│   └── docx_to_pdf.py       # Conversión DOCX→PDF
│
├── pages/                   # Page Object Model (Playwright)
│   ├── base_page.py
│   ├── patients_page.py     # Lista de pacientes
│   ├── sala_page.py         # Distribución de sala
│   ├── session_page.py      # Sesiones individuales
│   ├── ficha_page.py        # Ficha de paciente
│   └── dashboard_page.py
│
└── assets/
    └── templates/           # Plantillas Word
```

## 🗂️ Estructura de Datos

Los datos se almacenan en `../data/`:

```text
data/
├── patients.json              # Lista completa
├── selected_patients.json     # Pacientes seleccionados
├── sala/
│   └── sala_YYYYMMDD_HHMMSS.json
├── sessions/
│   └── {RUT}_session.json
└── {RUT}/                     # Datos por paciente
    ├── ficha/
    │   ├── informacion_general.json
    │   ├── acceso_vascular.json
    │   ├── sesiones.json
    │   └── examenes.json
    └── documentos/
```

## 🔧 Arquitectura

### Módulos Core

#### config.py

- Configuración centralizada (paths, URLs, API keys)
- Singleton pattern con `get_config()`

#### data.py

- Gestor de JSONs con métodos genéricos y específicos
- `load_patients()`, `save_patients()`, `load_selected_patients()`, etc.

#### logging_helper.py

- Sistema unificado con file + console handlers
- `get_logger(name, verbose)` para logging contextual

#### browser.py

- Factory de Playwright con gestión de sesión
- `create_authenticated_page()` usa `state.json`

### Módulos Utils

#### rut.py

- Validación de RUT chileno (algoritmo módulo 11)
- `clean_rut()`, `validate_rut()`, `format_rut()`

#### patients.py

- Filtrado por secuencia, turno, lado, estado
- Mapeo de monitores (1-21) a lados (A/B/C/R)
- `PatientFilter` y `PatientSelector`

#### forms.py

- Transformación de datos para mail merge
- Aplanado de estructuras JSON anidadas
- Compatible con `docx-mailmerge`

#### docx_to_pdf.py

- Conversión usando Microsoft Word (Windows)
- Batch processing con preservación de estructura

### Page Objects

Implementación de Page Object Model para Playwright:

- **base_page.py**: Clase base con métodos comunes
- **patients_page.py**: Scraping de lista de pacientes
- **sala_page.py**: Scraping de distribución de sala
- **session_page.py**: Scraping de sesiones individuales
- **ficha_page.py**: Scraping de 7 secciones de ficha
- **dashboard_page.py**: Interacciones con dashboard

## 💡 Flujo de Trabajo Típico

```bash
# 1. Iniciar sesión
hd login

# 2. Scrape datos básicos
hd pacientes

# 3. Scrape distribución de sala para turno específico
hd sala --turno 1

# 4. Scrape sesiones
hd sesiones --verbose

# 5. Escribir notas médicas
hd notas --preset completa --secuencia lmv --turno 1

# 6. Generar informes
hd informe --templates "informe médico"

# 7. Convertir a PDF
hd pdf
```

**Nota**: El comando `hd sala` ahora soporta filtrado por turno con `--turno`. Los archivos generados (sin importar el filtro) tienen el mismo nombre `sala_YYYYMMDD_HHMMSS.json` conteniendo solo los pacientes del turno especificado.

## 🐛 Debugging

```bash
# Ver último log
ls -lt ../logs/ | head -1

# Ejecutar con logging detallado
hd sesiones --verbose

# Ver navegador durante ejecución
hd notas "Texto" --tags "#paciente" --gui

# Verificar sesión guardada
cat ../state.json
```

**Archivos de log incluyen:**

- Timestamps de operaciones
- Stack traces completos
- Estado de cada paciente procesado

## 📦 Dependencias

```toml
[project]
dependencies = [
    "playwright>=1.40.0",      # Automatización web
    "python-dotenv>=1.0.0",    # Variables de entorno
    "pandas>=2.0.0",           # Procesamiento de datos
    "docx-mailmerge>=0.5.0",   # Mail merge en Word
    "python-docx>=0.8.11",     # Manipulación de documentos
    "requests>=2.28.0",        # HTTP requests
]
```

## 🤝 Contribuir

Para agregar nuevos comandos:

1. Crear función `cmd_<nombre>(args)` en `hd.py`
2. Agregar subparser en `setup_argparse()`
3. Registrar en diccionario `COMMAND_HANDLERS`
4. Actualizar documentación

**Ejemplo:**

```python
def cmd_nuevo(args) -> int:
    """Comando: hd nuevo - Descripción"""
    config = get_config()
    logger = get_logger(__name__)

    # Implementación
    logger.info("Ejecutando nuevo comando")
    return 0

# En setup_argparse()
nuevo_parser = subparsers.add_parser('nuevo', help='Nuevo comando')
nuevo_parser.add_argument('--opcion', help='Opción del comando')

# En COMMAND_HANDLERS
COMMAND_HANDLERS = {
    'nuevo': cmd_nuevo,
    # ...
}
```

## 📝 Licencia

MIT License

## 🆘 Soporte

**Problemas comunes:**

1. **"No se encontró state.json"**
   - Ejecutar `hd login` primero

2. **"Error de autenticación"**
   - Verificar credenciales
   - Re-ejecutar `hd login`

3. **"No se encontraron pacientes"**
   - Ejecutar `hd pacientes` para sincronizar

4. **Logs para debugging:**

   ```bash
   ls -lt ../logs/ | head -5
   tail -f ../logs/hd_YYYYMMDD_HHMMSS.log
   ```

5. **Conversion DOCX→PDF falla (Windows):**
   - Verificar que Microsoft Word esté instalado
   - Cerrar todas las instancias de Word
   - Ejecutar como administrador si es necesario
