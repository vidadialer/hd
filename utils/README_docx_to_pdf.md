# Convertidor DOCX a PDF

Utilidad para convertir archivos Word (.docx) a PDF.

## Requisitos

- Python 3.7+
- Microsoft Word instalado (en Windows)
- Biblioteca `docx2pdf`

## Instalación

```bash
pip install docx2pdf
```

## Uso

### Desde el CLI principal (hd)

```bash
# Convertir todos los .docx en el directorio documents/
python -m hd pdf

# Convertir archivos en un directorio específico
python -m hd pdf -d C:\ruta\a\documentos

# Guardar PDFs en otro directorio
python -m hd pdf -d documents/ -o pdfs/

# Buscar archivos recursivamente en subdirectorios
python -m hd pdf -d documents/ --recursive

# Sobrescribir PDFs existentes
python -m hd pdf --overwrite
```

### Usando el script directamente

```bash
# Convertir un archivo individual
python hd/utils/docx_to_pdf.py documento.docx

# Convertir con salida personalizada
python hd/utils/docx_to_pdf.py documento.docx -o salida.pdf

# Convertir todos los .docx en un directorio
python hd/utils/docx_to_pdf.py -d documents/

# Convertir con subdirectorios
python hd/utils/docx_to_pdf.py -d documents/ --recursive

# Convertir a otro directorio
python hd/utils/docx_to_pdf.py -d documents/ -o pdfs/

# Sobrescribir PDFs existentes
python hd/utils/docx_to_pdf.py -d documents/ --overwrite

# Modo verbose (información detallada)
python hd/utils/docx_to_pdf.py -d documents/ -v
```

### Uso programático

```python
from hd.utils.docx_to_pdf import DocxToPdfConverter
from pathlib import Path

# Crear conversor
converter = DocxToPdfConverter()

# Convertir un archivo
converter.convert_file(
    docx_path=Path("documento.docx"),
    pdf_path=Path("salida.pdf")  # Opcional
)

# Convertir directorio completo
success, errors = converter.convert_directory(
    input_dir=Path("documents/"),
    output_dir=Path("pdfs/"),  # Opcional
    recursive=True,            # Buscar en subdirectorios
    overwrite=False           # No sobrescribir existentes
)

print(f"Convertidos: {success}, Errores: {errors}")
```

## Opciones

### CLI hd

- `-d, --directory`: Directorio con archivos .docx (default: `documents/`)
- `-o, --output`: Directorio de salida para PDFs (default: mismo que entrada)
- `-r, --recursive`: Buscar archivos recursivamente en subdirectorios
- `--overwrite`: Sobrescribir archivos PDF existentes

### Script standalone

- `input`: Archivo .docx o directorio a convertir (posicional)
- `-d, --directory`: Convertir todos los .docx en este directorio
- `-o, --output`: Archivo o directorio de salida
- `-r, --recursive`: Buscar archivos recursivamente
- `--overwrite`: Sobrescribir PDFs existentes
- `-v, --verbose`: Información detallada

## Ejemplos de uso común

### Workflow típico de generación de informes

```bash
# 1. Generar documentos Word
python -m hd informe --templates "certificado,informe"

# 2. Convertir todos a PDF
python -m hd pdf

# 3. Los PDFs estarán en el mismo directorio que los .docx
```

### Convertir solo documentos de hoy

```bash
# Crear directorio temporal
mkdir temp_pdfs

# Copiar documentos de hoy
cp documents/2025-12-22_*.docx temp_pdfs/

# Convertir
python -m hd pdf -d temp_pdfs/
```

### Mantener estructura de directorios

```bash
# Si tienes subdirectorios por paciente
documents/
  ├── paciente1/
  │   ├── informe.docx
  │   └── certificado.docx
  └── paciente2/
      ├── informe.docx
      └── certificado.docx

# Convertir manteniendo estructura
python -m hd pdf -d documents/ -o pdfs/ --recursive

# Resultado:
pdfs/
  ├── paciente1/
  │   ├── informe.pdf
  │   └── certificado.pdf
  └── paciente2/
      ├── informe.pdf
      └── certificado.pdf
```

## Limitaciones

- **Windows**: Requiere Microsoft Word instalado
- **macOS**: Requiere Microsoft Word o Pages
- **Linux**: No soportado directamente (considerar alternativas como LibreOffice)

## Alternativas para Linux

Si estás en Linux, puedes usar LibreOffice para convertir:

```bash
# Convertir con LibreOffice (headless)
libreoffice --headless --convert-to pdf --outdir pdfs/ documento.docx
```

## Solución de problemas

### Error: "docx2pdf no está instalado"

```bash
pip install docx2pdf
```

### Error: "COM object error" o "Word no responde"

- Asegúrate de que Microsoft Word esté correctamente instalado
- Cierra todas las instancias de Word antes de ejecutar
- En algunos casos, ejecutar como administrador puede ayudar

### PDFs vacíos o corruptos

- Verifica que los archivos .docx se abran correctamente en Word
- Asegúrate de tener la versión más reciente de Microsoft Word
- Intenta abrir y guardar el .docx manualmente antes de convertir

### Conversión lenta

- La conversión usa Microsoft Word internamente, puede ser lenta con muchos archivos
- Considera procesar por lotes pequeños si tienes muchos documentos
- La primera conversión es más lenta (Word se inicializa)

## Notas técnicas

- El conversor usa COM automation en Windows para controlar Word
- Cada conversión abre y cierra Word internamente
- Los PDFs mantienen el mismo formato que el documento Word original
- Las tablas, imágenes y formato se preservan correctamente
