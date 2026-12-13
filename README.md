# Práctica 02 — Spark Standalone Multi-PC Windows (1 Master + 1-3 Workers)

Proyecto listo para ejecutar en **2 a 4 PCs Windows**. Toda la configuración está en `.env`.

## Topología soportada
| Rol | PCs | Script a ejecutar |
|-----|-----|-------------------|
| Master + Driver | PC 1 | `iniciar_master.ps1` + `ejecutar.ps1` |
| Workers | PC 2, 3, 4 | `iniciar_worker.ps1` (una consola por PC) |

## Inicio rápido (4 PCs)

1. Copiar **toda la carpeta** a `C:\spark-lab` en **las 4 PCs**.
2. Editar `.env` con las IPs y rutas reales:
   - `SPARK_MASTER_IP` = IP de la PC 1
   - `SPARK_WORKER_IPS` = lista de IPs de las PCs worker, separadas por comas
   - Rutas locales (`SPARK_HOME`, `JAVA_HOME`, `PYSPARK_PYTHON`, `HADOOP_HOME`) en cada PC
3. En cada PC, como **Administrador**, abrir puertos:
   ```powershell
   .\configurar_firewall.ps1 -Rol Master   # PC 1
   .\configurar_firewall.ps1 -Rol Worker   # PC 2, 3, 4
   ```
4. Verificar entorno en cada PC:
   ```powershell
   .\verificar_entorno.ps1
   ```
5. Arrancar el clúster:
   ```powershell
   # PC 1 (consola 1) — Master
   .\iniciar_master.ps1

   # PC 2, 3, 4 (cada una en su consola) — Workers
   .\iniciar_worker.ps1

   # PC 1 (consola 2) — Job
   .\ejecutar.ps1
   ```
6. Monitor en vivo (opcional, en PC 1, consola aparte, ANTES del job):
   ```powershell
   .\iniciar_dashboard.ps1   # -> http://localhost:8000/dashboard_vivo.html
   ```
7. Al terminar: `.\detener.ps1` en cada PC.

## Configuración clave para 4 PCs (editar en `.env`)

```ini
# IP de la PC 1 (Master + Driver)
SPARK_MASTER_IP=172.20.214.57

# IPs de los 3 workers (PC 2, PC 3, PC 4) — separadas por comas
SPARK_WORKER_IPS=172.20.214.29,<IP_PC3>,<IP_PC4>

# Compatibilidad: primer worker (usado por dashboard e informes)
SPARK_WORKER_IP=172.20.214.29

# Recursos del cluster
SPARK_WORKER_CORES=2         # cores por worker
SPARK_WORKER_MEMORY=2g       # memoria por worker
SPARK_CORES_MAX=6            # total = workers x cores (3 x 2 = 6)
PARTICIONES=12               # sugerido: >= cores totales
```

> El script `iniciar_worker.ps1` detecta automáticamente qué IP le corresponde a la PC actual comparando las interfaces locales con `SPARK_WORKER_IPS`. No hay que editar nada distinto por PC.

## Prueba en una sola PC

Se puede forzar la ejecución local sin workers remotos:

```powershell
python analisis_spark_2pc.py --master-url "local[2]"
```

Debe terminar con `VERIFICACION: OK - resultados coinciden con la Practica 02`.

## Dashboard 100 % en vivo (recomendado)

Monitorea el clúster **mientras corre**: consulta la Master UI, las Workers UIs y la API REST del Driver cada 2 s, y recibe los resultados del job en cuanto se calculan.

```powershell
.\iniciar_dashboard.ps1    # consola aparte, ANTES del job -> http://localhost:8000/dashboard_vivo.html
.\ejecutar.ps1             # en otra consola
```

Incluye: Workers ALIVE, cores/memoria, stages con barras de progreso, ejecutores, línea de tiempo de eventos y los resultados en vivo. Sin dependencias nuevas (solo librería estándar de Python). Se controla con `DASHBOARD_EN_VIVO`, `DASHBOARD_REFRESH_MS`, `DASHBOARD_PORT` y `DASHBOARD_HOST`.

## Dashboard estático (se genera solo)

Cada ejecución genera `dashboard.html` con los datos reales: KPIs, gráfico de barras, donut de aprobados, tabla y enlaces a las UIs. El HTML es autónomo (se abre con doble clic, sin internet).

```powershell
.\servir_dashboard.ps1     # opcional -> http://localhost:8000/dashboard.html
```

Se controla con `GENERAR_DASHBOARD`, `DASHBOARD_ARCHIVO` y `DASHBOARD_PORT` en `.env`.

## Documentación

- `INFORME_PRACTICA.pdf` — **informe profesional en LaTeX** (14 páginas, A4, plantilla corporativa `article` + `tcolorbox`): portada institucional, índice, resumen ejecutivo en caja destacada, introducción y contexto, metodología, resultados y análisis, riesgos y limitaciones, conclusiones y plan de acción, y anexos con la característica no estándar, dataset completo, `.env`, salida cruda y JSON. Incluye `booktabs`, listados de código, encabezado `fancyhdr` y la figura del dashboard.
- `INFORME_PRACTICA.tex` — fuente LaTeX del informe (compilable con MiKTeX).
- `INFORME_PRACTICA.md` — informe completo en Markdown: arquitectura, procedimiento, resultados, evidencia, incidencias y conclusiones.
- `INFORME_PRACTICA.docx` — versión Word del informe (generada con `python generar_informe_docx.py`).
- `GUIA_2_PC_WINDOWS.md` — guía completa, resultados esperados y solución de problemas. La **sección 11.1** explica las soluciones aplicadas en la PC 2 para replicar en otras máquinas.
- `.env.example` — plantilla de variables.
- `EVIDENCIAS.md` — plantilla de entregable.
- `analisis_spark_windows.py` — script original del documento (referencia).

### Compilar el informe LaTeX

```powershell
pdflatex -interaction=nonstopmode INFORME_PRACTICA.tex
pdflatex -interaction=nonstopmode INFORME_PRACTICA.tex
pdflatex -interaction=nonstopmode INFORME_PRACTICA.tex
```

O, en un solo paso: `latexmk -pdf INFORME_PRACTICA.tex`. La imagen del dashboard se toma de `capturas/05_dashboard_vivo.png`.

## Fallos ya resueltos que ocurren con múltiples PCs

Si aparece `FAILED_READ_FILE.FILE_NOT_EXIST` con una ruta `C:\Users\<otro>\AppData\Local\Temp`, o `Cannot run program "...python.exe": CreateProcess error=2` en el Worker, la solución ya está integrada: los datos se paralelizan en el Driver y cada PC resuelve su Python por `PATH`. Detalles y pasos de replicación en `GUIA_2_PC_WINDOWS.md` §11.1.
