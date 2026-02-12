"""
Utilidad para convertir archivos DOCX a PDF

Soporta conversión individual o en batch de un directorio completo.
Requiere Microsoft Word instalado en Windows.
"""

import sys
import os
from pathlib import Path
from typing import List, Optional
import logging

from core.config import get_config

try:
    from docx2pdf import convert
    DOCX2PDF_AVAILABLE = True
except ImportError:
    DOCX2PDF_AVAILABLE = False
    convert = None


logger = logging.getLogger(__name__)


class DocxToPdfConverter:
    """Conversor de documentos DOCX a PDF"""

    def __init__(self):
        if not DOCX2PDF_AVAILABLE:
            raise ImportError(
                "docx2pdf no está instalado. "
                "Instalar con: pip install docx2pdf\n"
                "Nota: En Windows requiere Microsoft Word instalado"
            )

    def convert_file(self, docx_path: Path, pdf_path: Optional[Path] = None) -> bool:
        """
        Convierte un archivo DOCX a PDF

        Args:
            docx_path: Ruta al archivo .docx
            pdf_path: Ruta de salida .pdf (opcional, si no se especifica usa el mismo nombre)

        Returns:
            True si la conversión fue exitosa, False en caso contrario
        """
        if not docx_path.exists():
            logger.error(f"Archivo no encontrado: {docx_path}")
            return False

        if not docx_path.suffix.lower() == '.docx':
            logger.error(f"El archivo no es .docx: {docx_path}")
            return False

        # Si no se especifica pdf_path, usar el mismo nombre con extensión .pdf
        if pdf_path is None:
            pdf_path = docx_path.with_suffix('.pdf')

        try:
            logger.info(f"Convirtiendo: {docx_path.name} -> {pdf_path.name}")
            convert(str(docx_path), str(pdf_path))
            logger.info(f"Conversión exitosa: {pdf_path}")
            return True

        except Exception as e:
            logger.error(f"Error convirtiendo {docx_path.name}: {e}", exc_info=True)
            return False

    def convert_directory(
        self,
        input_dir: Path,
        output_dir: Optional[Path] = None,
        recursive: bool = False,
        overwrite: bool = False
    ) -> tuple[int, int]:
        """
        Convierte todos los archivos .docx en un directorio

        Args:
            input_dir: Directorio con archivos .docx
            output_dir: Directorio de salida (opcional, si no se especifica usa el mismo)
            recursive: Buscar archivos recursivamente en subdirectorios
            overwrite: Sobrescribir PDFs existentes

        Returns:
            Tupla (exitosos, errores)
        """
        if not input_dir.exists() or not input_dir.is_dir():
            logger.error(f"Directorio no válido: {input_dir}")
            return 0, 0

        # Si no se especifica output_dir, usar el mismo directorio
        if output_dir is None:
            output_dir = input_dir
        else:
            output_dir.mkdir(parents=True, exist_ok=True)

        # Buscar archivos .docx
        pattern = "**/*.docx" if recursive else "*.docx"
        docx_files = list(input_dir.glob(pattern))

        if not docx_files:
            logger.warning(f"No se encontraron archivos .docx en {input_dir}")
            return 0, 0

        logger.info(f"Encontrados {len(docx_files)} archivos .docx")

        success_count = 0
        error_count = 0

        for docx_file in docx_files:
            # Determinar ruta de salida
            if output_dir == input_dir:
                pdf_file = docx_file.with_suffix('.pdf')
            else:
                # Mantener estructura de subdirectorios si es recursivo
                relative_path = docx_file.relative_to(input_dir)
                pdf_file = output_dir / relative_path.with_suffix('.pdf')
                pdf_file.parent.mkdir(parents=True, exist_ok=True)

            # Verificar si ya existe
            if pdf_file.exists() and not overwrite:
                logger.info(f"Omitiendo {docx_file.name} (PDF ya existe)")
                continue

            # Convertir
            if self.convert_file(docx_file, pdf_file):
                success_count += 1
            else:
                error_count += 1

        return success_count, error_count


def main():
    """Punto de entrada CLI"""
    import argparse

    parser = argparse.ArgumentParser(
        description='Convertir archivos DOCX a PDF',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  # Convertir un archivo
  python docx_to_pdf.py documento.docx

  # Convertir archivo con salida personalizada
  python docx_to_pdf.py documento.docx -o salida.pdf

  # Convertir todos los .docx en un directorio
  python docx_to_pdf.py -d documents/

  # Convertir con subdirectorios
  python docx_to_pdf.py -d documents/ --recursive

  # Convertir a otro directorio
  python docx_to_pdf.py -d documents/ -o pdfs/

  # Sobrescribir PDFs existentes
  python docx_to_pdf.py -d documents/ --overwrite
        """
    )

    parser.add_argument(
        'input',
        nargs='?',
        type=str,
        help='Archivo .docx o directorio a convertir'
    )

    parser.add_argument(
        '-d', '--directory',
        type=str,
        default=str(get_config().documents_dir),
        help='Convertir todos los .docx en este directorio (default: ~/Documents/)'
    )

    parser.add_argument(
        '-o', '--output',
        type=str,
        help='Archivo o directorio de salida'
    )

    parser.add_argument(
        '-r', '--recursive',
        action='store_true',
        help='Buscar archivos recursivamente en subdirectorios'
    )

    parser.add_argument(
        '--overwrite',
        action='store_true',
        help='Sobrescribir archivos PDF existentes'
    )

    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Mostrar información detallada'
    )

    args = parser.parse_args()

    # Configurar logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='%(levelname)s: %(message)s'
    )

    # Verificar que docx2pdf esté disponible
    if not DOCX2PDF_AVAILABLE:
        print("ERROR: docx2pdf no está instalado")
        print("Instalar con: pip install docx2pdf")
        print("Nota: En Windows requiere Microsoft Word instalado")
        return 1

    try:
        converter = DocxToPdfConverter()

        # Modo directorio
        if args.directory:
            input_dir = Path(args.directory)
            output_dir = Path(args.output) if args.output else None

            print(f"Convirtiendo archivos en: {input_dir}")
            if output_dir:
                print(f"Salida en: {output_dir}")
            print()

            success, errors = converter.convert_directory(
                input_dir=input_dir,
                output_dir=output_dir,
                recursive=args.recursive,
                overwrite=args.overwrite
            )

            print(f"\n{'='*60}")
            print(f"Conversión completada:")
            print(f"  Exitosos: {success}")
            print(f"  Errores: {errors}")
            print(f"{'='*60}")

            return 0 if errors == 0 else 1

        # Modo archivo individual
        elif args.input:
            input_file = Path(args.input)
            output_file = Path(args.output) if args.output else None

            print(f"Convirtiendo: {input_file}")

            if converter.convert_file(input_file, output_file):
                print(f"✓ Conversión exitosa")
                return 0
            else:
                print(f"✗ Error en la conversión")
                return 1

        else:
            parser.print_help()
            return 1

    except KeyboardInterrupt:
        print("\n\nOperación cancelada por el usuario")
        return 130

    except Exception as e:
        logger.exception("Error inesperado")
        print(f"\nERROR: {e}")
        return 1


if __name__ == '__main__':
    sys.exit(main())
