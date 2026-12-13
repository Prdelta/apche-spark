# Prompt adaptado — Informe profesional de la Práctica 02 (Spark 2 PCs)

> Copia el bloque siguiente tal cual en una sesión nueva para regenerar el informe.
> Todos los marcadores del prompt original fueron sustituidos por datos reales verificados.

---

Actúa como un **ingeniero de datos sénior y consultor en arquitecturas distribuidas con Apache Spark**, con experiencia en redactar informes técnicos claros, verificables y accionables para el **comité académico de la asignatura Tecnologías Emergentes (docente evaluador) y el equipo técnico que replicará el laboratorio en otras máquinas** [0.6.2, 0.6.3].

## OBJETIVO

Elabora un informe profesional, en **español y formato LaTeX**, sobre la **implementación, ejecución y validación de un clúster Apache Spark Standalone de dos computadoras Windows para el análisis distribuido de 50 registros académicos**, correspondiente a la **sesión de laboratorio del 20 de noviembre de 2026 (ejecución final 15:04–15:08 h)**, con el propósito de **evaluar los resultados experimentales, documentar la arquitectura y las incidencias resueltas, y entregar una guía replicable** [0.6.2, 0.6.3].

## ESTRUCTURA REQUERIDA

1. **Resumen ejecutivo** (máximo 5 líneas con los hallazgos clave: clúster operativo, 50 registros procesados, métricas validadas y `VERIFICACION: OK`).
2. **Contexto y metodología breve** (topología, entorno, centralización en `.env`, red hotspot y fuentes del monitor).
3. **Análisis de datos y hallazgos principales** (métricas por escuela, aprobados/desaprobados, promedio general, correlación y particiones; comparativa contra los valores de referencia; causas de los fallos).
4. **Riesgos, limitaciones o brechas detectadas** (capturas pendientes, dependencia del hotspot, respuesta HTTP 468 del puerto 6066, ausencia de sistema de archivos compartido y uso de rutas locales).
5. **Recomendaciones accionables** (priorizadas, con responsable sugerido e impacto esperado) [0.6.2].
6. **Anexos y característica no estándar** (dataset completo de 50 registros, `.env`, salida cruda, JSON de resultados y capítulo dedicado al comportamiento de PySpark 4.x y al monitor sin dependencias).

## FORMATO DE SALIDA

- Fuente LaTeX compilable con `pdflatex`: clase `report`, paquetes `booktabs`, `longtable`, `listings`, `fancyhdr`, `hyperref` y `graphicx`.
- Entregar **simultáneamente** `INFORME_PRACTICA.tex` y `INFORME_PRACTICA.pdf`.
- Incluir obligatoriamente `\begin{document}`; compilar con tres pasadas y verificar **cero errores y cero referencias sin definir**.
- Integrar la figura `capturas/05_dashboard_vivo.png` con `\includegraphics` y su `\caption`.

## REGLAS Y RESTRICCIONES

- Usa un tono **ejecutivo, formal, directo y objetivo**, en español [0.6.3, 0.6.5].
- Apóyate **únicamente en los datos proporcionados**; no inventes cifras, IPs, versiones, fechas ni supuestos [0.6.3].
- Si falta información crítica para una conclusión, **señálalo en una nota en lugar de asumirla** [0.6.3]. En particular: las capturas `01_master_ui.png`, `02_worker_ui.png`, `03_driver_ui_stages.png`, `04_consola_job.png` y `06_dashboard_resultados.png` están **pendientes**; solo se dispone de `05_dashboard_vivo.png`.
- Distingue explícitamente entre **configuración de clúster** (común a ambas PCs) y **configuración de máquina** (local a cada equipo).
- Formatea con encabezados claros, viñetas breves y tablas cuando ayuden a comparar datos [0.6.3].
- No propongas soluciones basadas en carpetas compartidas ni en la API REST del puerto 6066.
- Los mensajes `Connection reset` al cierre y el estado "sin conexión" de la UI 4040 después de finalizar la app son esperados y no invalidan los resultados; descríbelos como tales.

## DATOS DE ENTRADA

### Red y topología (verificadas)
- Red: hotspot del celular, subred `172.20.214.0/24`, gateway `172.20.214.166`.
- PC 1 — `172.20.214.57`: Master RPC 7077, Master UI 8080, Driver UI/REST 4040, Driver RPC 5001, BlockManager 5002, dashboard 8000.
- PC 2 — `172.20.214.29`: Worker UI 8081, Executor 0 en `172.20.214.29:5002`, 2 cores, 2.0 GiB.
- URL del Master: `spark://172.20.214.57:7077`.
- Ping PC 1 → PC 2 correcto; puertos 135 y 445 abiertos; `Test-NetConnection 172.20.214.29 -Port 8081` = `True` (HTTP 200).
- Master UI: 1 Worker `ALIVE`, 2 cores, 2.0 GiB. Cores usados: 0 en reposo, 2 durante el job.

### Entorno
- Windows 11 (10.0, amd64) en ambas PCs; Python 3.13.17; PySpark 4.3.0; Java Microsoft JDK 21.0.13.0.2+1-LTS; `winutils.exe` en `C:\hadoop\bin`.
- Proyecto en `C:\spark-lab` en ambas PCs. Configuración íntegra en `.env`.
- App ID final: `app-20261120150410-0004`. Worker ID: `worker-20261120150106-172.20.214.29-53229`.

### Resultados experimentales (salida real)
- Total de registros: **50**; particiones: **4**; stages: **12 sin fallos**.
- Por escuela: Estadística 17 registros / promedio 10.53 / máx 19 / mín 0; Informática 17 / 11.35 / 20 / 1; Matemática 16 / 12.81 / 20 / 3.
- Valores exactos previos al redondeo: 10.529411764705882, 11.352941176470589 y 12.8125.
- Aprobados (nota ≥ 11): **29**; desaprobados: **21**.
- Promedio general: **11.54**; correlación (Horas_Estudio, Nota): **0.8158**.
- Consulta SQL ordenada: Matemática 12.81, Informática 11.35, Estadística 10.53.
- Cierre: `VERIFICACION: OK - resultados coinciden con la Practica 02`.

### JSON enviado al monitor en vivo (`POST /api/resultados`)
```json
{
  "app_name": "Laboratorio_Windows_50",
  "timestamp": "2026-11-20 15:04:53",
  "spark_version": "4.3.0",
  "python_version": "3.13.17",
  "deploy_mode": "client",
  "master_url": "spark://172.20.214.57:7077",
  "master_ip": "172.20.214.57",
  "worker_ip": "172.20.214.29",
  "master_ui": "http://172.20.214.57:8080",
  "worker_ui": "http://172.20.214.29:8081",
  "driver_ui": "http://172.20.214.57:4040",
  "total": 50,
  "por_escuela": [
    {"escuela": "Estadística", "total": 17, "promedio": 10.53, "maximo": 19, "minimo": 0},
    {"escuela": "Informática", "total": 17, "promedio": 11.35, "maximo": 20, "minimo": 1},
    {"escuela": "Matemática", "total": 16, "promedio": 12.81, "maximo": 20, "minimo": 3}
  ],
  "aprobados": 29,
  "desaprobados": 21,
  "promedio_general": 11.54,
  "correlacion": 0.8158,
  "particiones": 4,
  "verificacion_ok": true
}
```

### Incidencias y soluciones aplicadas
1. `FAILED_READ_FILE.FILE_NOT_EXIST` con ruta temporal de la PC 1 → leer el CSV en el Driver con `csv.DictReader`, crear el DataFrame con esquema explícito y aplicar `repartition(4)`; los datos viajan serializados en las tareas.
2. `java.io.IOException: Cannot run program "C:\Users\Pleyer\...\python.exe": CreateProcess error=2` en la PC 2 → forzar `PYSPARK_PYTHON="python"`, `PYSPARK_DRIVER_PYTHON=sys.executable` y `spark.pyspark.python="python"` antes de crear el `SparkContext`; `iniciar_worker.ps1` fija `$env:PYSPARK_PYTHON = (Get-Command python).Source`.
3. HTTP 468 en la API REST 6066 → monitor basado en 8080/8081/4040 con `POST /api/evento` y `POST /api/resultados`.
4. PCs sin visibilidad mutua por aislamiento del hotspot → desactivar el aislamiento de clientes y abrir los puertos para `172.20.214.0/24`.

### Característica no estándar a destacar
- En PySpark 4.x, `SparkContext.pythonExec = os.environ.get("PYSPARK_PYTHON", "python3")` y ese valor se incluye en `SimplePythonFunction`, por lo que **viaja dentro de cada tarea** y prevalece sobre la configuración local del Worker.
- El monitor web usa exclusivamente `http.server` y `urllib` de la biblioteca estándar de Python, sin Flask ni `requests`; conserva los resultados aunque la UI 4040 desaparezca al finalizar la aplicación.

### Evidencia gráfica
- Disponible: `capturas/05_dashboard_vivo.png` — *Screenshot 2026-11-20 at 15-08-54, Dashboard EN VIVO - Spark 2 PCs*, 1860 × 3386 px, 386904 bytes. Muestra clúster, stages, ejecutores, eventos y resultados.
- Pendientes (no inventar ni fabricar): `01_master_ui.png`, `02_worker_ui.png`, `03_driver_ui_stages.png`, `04_consola_job.png`, `06_dashboard_resultados.png`.

### Referencias documentales disponibles
- `INFORME_PRACTICA.md`, `INFORME_PRACTICA.docx`, `GUIA_2_PC_WINDOWS.md` (sección 11.1 con soluciones para la PC 2), `README.md`, `analisis_spark_2pc.py` y el archivo `.env` completo.
