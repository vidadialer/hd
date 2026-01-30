# Tests para HD VidaDial

Suite de pruebas para el sistema HD VidaDial.

## Requisitos

```bash
pip install pytest pytest-cov
```

## Ejecutar Tests

```bash
# Todos los tests
pytest

# Tests con verbose
pytest -v

# Test especifico
pytest test/test_rut.py

# Tests de un modulo
pytest test/test_patients.py -v

# Con cobertura
pytest --cov=. --cov-report=term-missing

# Saltar tests lentos
pytest -m "not slow"
```

## Estructura de Tests

```
test/
    __init__.py
    conftest.py          # Fixtures compartidos
    pytest.ini           # Configuracion de pytest
    README.md            # Este archivo
    test_rut.py          # Tests para utils/rut.py
    test_patients.py     # Tests para utils/patients.py
    test_data.py         # Tests para core/data.py
    test_config.py       # Tests para core/config.py
    test_forms.py        # Tests para utils/forms.py
    test_examenes_mapper.py  # Tests para utils/examenes_mapper.py
    test_hd_utils.py     # Tests para funciones de hd.py
    test_pages.py        # Tests para page objects (mockeados)
```

## Principios de Testing

### 1. No Modificar Datos Reales

**CRITICO**: Los tests NUNCA deben modificar registros clinicos reales.

- Todos los tests usan directorios temporales (`tmp_path`)
- Los page objects se testean con mocks de Playwright
- Las funciones que escriben datos usan fixtures mockeados

### 2. Dry-Run para Operaciones Peligrosas

Los tests de page objects que escriben datos (notas medicas, examenes):
- Solo verifican que los metodos existen y son callable
- NO ejecutan las operaciones reales
- Usan mocks completos de Playwright

### 3. Fixtures Reutilizables

`conftest.py` provee fixtures para:
- `sample_patients` - Lista de pacientes ficticios
- `sample_session` - Datos de sesion ficticia
- `temp_data_dir` - Directorio temporal para datos
- `mock_playwright` - Mock completo de Playwright
- `mock_config` - Configuracion mockeada

## Cobertura de Tests

| Modulo | Archivo Test | Cobertura |
|--------|--------------|-----------|
| utils/rut.py | test_rut.py | Alta |
| utils/patients.py | test_patients.py | Alta |
| core/data.py | test_data.py | Alta |
| core/config.py | test_config.py | Media |
| utils/forms.py | test_forms.py | Media |
| utils/examenes_mapper.py | test_examenes_mapper.py | Alta |
| hd.py (utils) | test_hd_utils.py | Media |
| pages/*.py | test_pages.py | Mocks only |

## Tests de Seguridad

La clase `TestPageObjectsNoClinicalDataModification` en `test_pages.py`
documenta explicitamente que:

1. Los metodos de escritura existen pero NO se ejecutan
2. Los tests usan mocks, no browsers reales
3. Cualquier intento de conectar a VidaDial real fallaria

## Agregar Nuevos Tests

1. Crear archivo `test_<modulo>.py`
2. Usar fixtures de `conftest.py`
3. Para operaciones de escritura, usar solo verificaciones de existencia
4. Agregar markers si es test lento o de integracion

```python
import pytest

class TestNuevoModulo:
    def test_funcion_lectura(self, temp_data_dir):
        # Tests normales con datos temporales
        pass

    def test_funcion_escritura_dry_run(self, mock_playwright):
        # Solo verificar que existe, NO ejecutar
        assert hasattr(modulo, 'funcion_escritura')
```
