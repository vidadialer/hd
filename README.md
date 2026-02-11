# HD VidaDial

Aplicacion para apoyar trabajo clinico en hemodialisis con automatizacion de tareas en VidaDial:

- Lectura de pacientes y sesiones.
- Escritura de notas medicas.
- Generacion de documentos Word y PDF.

Este README esta orientado a personal medico y administrativo, con pasos simples.

## Aviso de responsabilidad y uso

Uso privado y restringido.

- Esta herramienta es de uso interno para medicos del centro.
- Se entiende que será usado con aprobacion de Administracion bajo la responsabilidad de quien lo use.
- No reemplaza criterio clinico ni protocolos institucionales.
- El usuario final es responsable de validar la informacion antes de registrar o firmar documentos clinicos.

## 1. Requisito obligatorio antes de instalar HD

Primero debe instalar Python en su computador.  
Sin Python, la aplicacion **no se puede instalar**.

- Recomendado: **Python 3.14.3 (64-bit)**.
- Compatibilidad de este repo verificada localmente con Python 3.14.3 el **11 de febrero de 2026**.
- Enlace oficial (pagina de descarga):
  - https://www.python.org/downloads/release/python-3143/
- Enlace directo instalador Windows 64-bit:
  - https://www.python.org/ftp/python/3.14.3/python-3.14.3-amd64.exe

Durante la instalacion de Python:

1. Marque la opcion `Add python.exe to PATH`.
2. Haga clic en `Install Now`.

## 2. Instalacion de HD (Windows)

Abra **PowerShell** dentro de la carpeta del proyecto y ejecute:

```powershell
pip install -r requirements.txt
pip install -e .
playwright install chromium
```

Cuando termina, queda disponible el comando:

```powershell
hd --help
```

## 3. Primer uso (pasos clinicos)

1. Iniciar sesion en VidaDial:

```powershell
hd login
```

2. Cargar lista de pacientes:

```powershell
hd pacientes
```

3. Cargar distribucion de sala:

```powershell
hd sala --turno 1
```

4. Escribir notas medicas (ejemplo):

```powershell
hd notas "Paciente estable durante sesion" --secuencia lmv --turno 1
```

## 4. Comandos mas usados

```powershell
hd login
hd logout
hd pacientes
hd sala --turno 1
hd sesiones
hd seleccionar
hd fichas --select
hd informe --templates "informe medico,certificado"
hd pdf
hd config
hd update
hd iniciar
hd iniciar --censo
hd cargar_examenes --file laboratorios.csv --mes enero
hd cargar_examenes --file laboratorios.xlsx --mes enero
```

## 5. Flujo recomendado: `hd iniciar`

El flujo `hd iniciar` esta implementado en este repo y automatiza el inicio operativo del turno.

Que hace en modo normal:

1. `hd login` (headless).
2. `hd sala` (censo de sala del momento).
3. Detecta turno automaticamente segun hora:
   - Turno 1: antes de 11:00
   - Turno 2: 11:00 a 15:59
   - Turno 3: desde 16:00
4. `hd sesiones --turno <detectado>`.
5. Deja refresh automatico de sesiones cada 2 horas (hasta detener con `Ctrl+C`).

Ventajas operativas:

- Reduce pasos manuales al iniciar jornada.
- Alinea el turno activo sin tener que elegirlo manualmente.
- Mantiene sesiones actualizadas en segundo plano.
- Disminuye riesgo de trabajar con datos desactualizados.

Modo censo:

- `hd iniciar --censo` ejecuta flujo de actualizacion de base de pacientes.
- Incluye `hd login` + `hd pacientes` y opcion interactiva de `hd fichas`.
- Util cuando hubo altas/bajas/cambios relevantes de censo.

## 6. Carga mensual de laboratorios (`hd cargar_examenes`)

Este flujo si existe en el repo y permite cargar examenes desde archivo fuente a VidaDial.

Formato soportado:

- `.csv`, `.xlsx` y `.xls`
- Ejemplos de nombre validos: `laboratorios.csv`, `laboratorios.xlsx`
- El mes puede:
  - Detectarse desde el nombre del archivo (`enero`, `feb`, etc.)
  - Definirse manualmente con `--mes`

Ejemplos:

```powershell
hd cargar_examenes --file laboratorios.csv --mes enero
hd cargar_examenes --file laboratorios.xlsx --mes enero
hd cargar_examenes --file program-exam-febrero.xlsx
```

Requisitos previos para que funcione:

1. Sesion vigente (`hd login`).
2. `patients.json` actualizado (`hd pacientes`).
3. El archivo fuente debe tener columna `RUT` y columnas de examenes esperadas.

Estructura esperada del documento fuente (encabezados, no incluir las comillas):

`RUT`, `FILTRO`, `PSE`, `QT`, `QB`, `AV`, `BUN_PRE`, `BUN_POST`, `HB`, `AST/GOT`, `ALT/GPT`, `FA`, `CREATININA`, `CALCIO`, `FÓSFORO`, `CA x P`, `BICARBONATO`, `K`, `ALBÚMINA`, `FERRITINA`, `%SAT`, `PTHI`, `EQUI. KT/V`, `PRU`, `EPO`, `VENOFER`, `ROCALTROL`, `CINACALCET`, `PHOSLO`, `CALCIO1`

Notas tecnicas importantes para el archivo:

- `RUT` es obligatorio para cruzar con pacientes de VidaDial.
- `QT` acepta formato `hh:mm:ss` y se convierte automaticamente a `hh:mm`.
- En CSV se recomienda separador coma (`,`) y encabezados en la primera fila.

## 7. Problemas frecuentes

1. `hd: command not found`  
   Cierre y abra PowerShell nuevamente. Si persiste, reinstale:
   ```powershell
   pip install -e .
   ```

2. `No se encontro state.json`  
   Ejecute `hd login` primero.

3. Falla conversion DOCX a PDF  
   Verifique que Microsoft Word este instalado y cerrado antes de ejecutar `hd pdf`.

4. `hd cargar_examenes` no encuentra mes  
   Use `--mes` de forma explicita, por ejemplo:
   ```powershell
   hd cargar_examenes --file laboratorios.xlsx --mes enero
   ```

5. `hd cargar_examenes` no cruza pacientes  
   Verifique que `RUT` del archivo coincida con los pacientes vigentes y ejecute antes `hd pacientes`.

## 8. Datos y logs

- Datos operativos: carpeta `../data/`
- Logs de ejecucion: carpeta `../logs/`

Para revisar ejecuciones recientes:

```powershell
hd sesiones --verbose
```

## 9. Soporte

Si aparece un error, comparta:

1. El comando ejecutado.
2. Mensaje completo del error.
3. Fecha y hora del intento.
