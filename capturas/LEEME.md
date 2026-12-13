# Capturas para el informe

Coloca aquí las capturas con **estos nombres exactos**. Al ejecutar
`python generar_informe_docx.py`, se insertan automáticamente en
`INFORME_PRACTICA.docx` en la sección 11.1.

| Archivo | Qué debe mostrarse | Cómo obtenerla |
|---|---|---|
| `01_master_ui.png` | Master UI con **1 Worker ALIVE**, cores y la aplicación | Abrir `http://172.20.214.57:8080` |
| `02_worker_ui.png` | Worker UI con el **Executor 0**, cores y memoria | Abrir `http://172.20.214.29:8081` |
| `03_driver_ui_stages.png` | Driver UI con los **Stages/Tasks** en ejecución | Ver nota abajo |
| `04_consola_job.png` | Consola con la salida y `VERIFICACION: OK` | Capturar la ventana donde corre `.\ejecutar.ps1` |
| `05_dashboard_vivo.png` | Monitor en vivo con clúster, stages y resultados | **Ya incluida** (Screenshot 2026-11-20 15:08:54) |
| `06_dashboard_resultados.png` | Panel de resultados del monitor | Misma URL, desplazarse al bloque de resultados |

## Cómo capturar el Driver UI (puerto 4040)

La UI del Driver solo existe mientras corre la aplicación. Para tener tiempo:

```powershell
# En PC 1, editar .env y poner:
PAUSA_EVIDENCIA_SEG=25

# Arrancar Master, Worker y dashboard, y después:
.\ejecutar.ps1

# Mientras el programa imprime "PAUSA DE EVIDENCIA", abrir:
# http://172.20.214.57:4040
```

Captura la pestaña **Stages** y luego vuelve a poner `PAUSA_EVIDENCIA_SEG=0`.

## Regenerar el informe

```powershell
python generar_informe_docx.py
```

El script detecta todas las imágenes de esta carpeta, ajusta su tamaño según la
orientación y actualiza el DOCX. Las imágenes que falten se listan como
pendientes en el documento.
