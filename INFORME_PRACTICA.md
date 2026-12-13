# Informe de Práctica 02 — Apache Spark Standalone en dos PCs Windows

**Análisis distribuido de 50 registros académicos con Master/Driver en PC 1 y Worker/Executor en PC 2**

| Dato | Valor |
|---|---|
| Práctica | 02 — Spark Standalone en 2 computadoras |
| Asignatura | Tecnologías Emergentes — Apache Spark |
| Fecha de ejecución | 20 de noviembre de 2026 |
| Sistema operativo | Windows 11 (amd64) en ambas PCs |
| Versión de Spark | PySpark 4.3.0 |
| Versión de Java | 21.0.13.0.2+1-LTS |
| Versión de Python | 3.13.17 |
| Modo de despliegue | `client` (Driver en PC 1) |
| Red | Hotspot del celular, subred `172.20.214.0/24` |
| Estado final | **Ejecución exitosa — `VERIFICACION: OK`** |

---

## 1. Resumen ejecutivo

Se implementó y validó un clúster Apache Spark Standalone conformado por dos computadoras Windows conectadas mediante el hotspot de un teléfono celular. La PC 1 (`172.20.214.57`) ejecuta el **Master** y el **Driver**, mientras que la PC 2 (`172.20.214.29`) ejecuta el **Worker** y los **Executors**. El trabajo procesó un archivo CSV de 50 estudiantes, calculó estadísticas por escuela, aprobados y desaprobados, promedio general y correlación entre horas de estudio y nota.

Se construyó además un **dashboard 100 % en vivo** que consulta la Master UI (8080), la Worker UI (8081) y la REST del Driver (4040), y recibe los eventos del job mediante HTTP. Este monitor permitió observar en tiempo real los stages, las tareas, los ejecutores y los resultados, y fue determinante para diagnosticar los dos fallos propios de un entorno de dos máquinas: la dependencia de rutas locales para el CSV y la propagación de la ruta de Python del Driver al ejecutor.

La ejecución final procesó los 50 registros en **4 particiones** sobre los **2 cores** de la PC 2, completó **12 stages sin fallos** y reprodujo exactamente los valores esperados de la práctica.

---

## 2. Objetivos

### 2.1. Objetivo general

Configurar un clúster Spark Standalone de dos PCs Windows y ejecutar un análisis distribuido de 50 registros académicos, validando los resultados con los valores esperados y documentando la topología, la ejecución y la resolución de incidencias.

### 2.2. Objetivos específicos

1. Instalar y verificar Java 21, Python 3.13, PySpark 4.3.0 y `winutils.exe` en ambas máquinas.
2. Centralizar **toda** la configuración en el archivo `.env`, sin editar código ni comandos al cambiar de equipo.
3. Detectar la IP real y la subred del hotspot, y abrir el firewall únicamente para esa subred.
4. Arrancar Master y Worker, verificar el registro del Worker y la asignación de Executors.
5. Diseñar un job PySpark que no dependa de carpetas compartidas ni de rutas de Python propias de cada PC.
6. Obtener y validar las métricas solicitadas: total, promedios por escuela, aprobados, desaprobados, promedio general y correlación.
7. Construir un monitor web en vivo, sin dependencias externas, que muestre el estado real del clúster.
8. Documentar las soluciones aplicadas para que la práctica sea replicable en otras máquinas.

---

## 3. Marco teórico

### 3.1. Spark Standalone

Spark Standalone es el administrador de recursos propio de Apache Spark. Sus componentes son:

| Componente | Función |
|---|---|
| **Master** | Coordina el clúster, registra Workers y decide dónde se ejecutan las tareas. Escucha en `7077`. |
| **Worker** | Reporta sus recursos (cores y memoria) al Master y lanza los Executors. Su UI está en `8081`. |
| **Driver** | Ejecuta el `main()` del programa, crea el `SparkContext`/`SparkSession`, traduce las transformaciones en un grafo y envía las tareas. Con `deploy-mode client` reside en PC 1. |
| **Executor** | Proceso JVM por aplicación, ubicado en el Worker. Ejecuta las tareas, mantiene datos en memoria y reporta al Driver. |

### 3.2. Stages y tareas

Las transformaciones sobre DataFrames son *lazy*: solo se ejecutan cuando aparece una acción (`show`, `count`, `collect`). El Driver construye un plan, lo divide en **jobs**, cada job en **stages** (limitados por operaciones *shuffle*) y cada stage en **tareas**, una por partición. En este trabajo `repartition(4)` produjo 4 particiones, que se distribuyeron entre los 2 cores del Worker.

### 3.3. DataFrame y operaciones utilizadas

Un **DataFrame** es una colección distribuida de filas con esquema conocido. Se emplearon:

- `createDataFrame(...)` para paralelizar las filas leídas en el Driver.
- `repartition(4)` para controlar el paralelismo.
- `groupBy(...).agg(count, avg, max, min)` para las estadísticas por escuela.
- `withColumn(...).when(...)` para clasificar aprobados (nota ≥ 11) y desaprobados.
- `spark.sql(...)` para la consulta ordenada por promedio.
- `df.stat.corr(...)` para la correlación de Pearson.

### 3.4. Puertos utilizados

| Puerto | Servicio | Equipo |
|---|---|---|
| 7077 | Master RPC | PC 1 |
| 8080 | Master UI | PC 1 |
| 4040 | Driver UI / REST API | PC 1 (solo mientras corre la app) |
| 5001 | Driver RPC | PC 1 |
| 5002 | BlockManager | Ambas PCs (Driver y Executor) |
| 8081 | Worker UI | PC 2 |
| 8000 | Dashboard en vivo | PC 1 |

---

## 4. Arquitectura implementada

```
                       Hotspot del celular  172.20.214.0/24
                       Gateway: 172.20.214.166
                                  |
        +---------------------------------------------------+
        |                                                   |
  +-----------------------------+              +-----------------------------+
  | PC 1 - 172.20.214.57        |              | PC 2 - 172.20.214.29        |
  | Master :7077 / UI :8080     |<=== RPC ====>| Worker :8081                |
  | Driver :5001 / UI :4040     |              | Executor 0 :5002            |
  | BlockManager :5002          |              | 2 cores / 2 GiB             |
  | Dashboard :8000             |              |                             |
  +-----------------------------+              +-----------------------------+
        |                                                   |
        +---------------- CSV (50 filas) --------------------+
             leído en el Driver y paralelizado como filas
```

| Rol | PC 1 | PC 2 |
|---|---|---|
| IP | `172.20.214.57` | `172.20.214.29` |
| Procesos | Master, Driver, servidor del dashboard | Worker, Executor |
| Cores disponibles | — | 2 (2 usados durante el job) |
| Memoria | — | 2.0 GiB |
| Datos | `C:\spark-lab\estudiantes_50_windows.csv` | **No necesita el CSV en disco** |

---

## 5. Entorno y software

| Elemento | PC 1 | PC 2 |
|---|---|---|
| Sistema operativo | Windows 11, 10.0, amd64 | Windows 11, 10.0, amd64 |
| Python | 3.13.17 | 3.13 (resuelto por PATH local) |
| PySpark | 4.3.0 | 4.3.0 |
| Java | Microsoft JDK 21.0.13.0.2+1-LTS | JDK 21 |
| Hadoop / winutils | `C:\hadoop\bin\winutils.exe` | `C:\hadoop\bin\winutils.exe` |
| SPARK_HOME | `...\site-packages\pyspark` | `...\site-packages\pyspark` |
| Carpetas del proyecto | `C:\spark-lab` | `C:\spark-lab` |

La conexión se realizó sin infraestructura adicional: ambas PCs al mismo hotspot, con el aislamiento de clientes desactivado. Se verificó conectividad con `Test-NetConnection`: ping y puertos 135/445 en `True`.

---

## 6. Configuración centralizada

Toda la configuración se lee desde `.env` mediante `config.py` (Python) y `cargar_env.ps1` (PowerShell). No hay rutas ni IPs escritas en los scripts.

```ini
SPARK_MASTER_IP=172.20.214.57
SPARK_WORKER_IP=172.20.214.29
SPARK_MASTER_PORT=7077
SPARK_MASTER_WEBUI_PORT=8080
SPARK_WORKER_WEBUI_PORT=8081
SPARK_DRIVER_UI_PORT=4040
FIREWALL_SUBRED=172.20.214.0/24
SPARK_DEPLOY_MODE=client
SPARK_DRIVER_PORT=5001
SPARK_BLOCKMANAGER_PORT=5002
SPARK_CORES_MAX=2
SPARK_EXECUTOR_MEMORY=1g
SPARK_WORKER_CORES=2
SPARK_WORKER_MEMORY=2g
APP_NAME=Laboratorio_Windows_50
CSV_PATH=estudiantes_50_windows.csv
SCRIPT_PATH=analisis_spark_2pc.py
DASHBOARD_HOST=127.0.0.1
DASHBOARD_EN_VIVO=true
DASHBOARD_REFRESH_MS=2000
PAUSA_EVIDENCIA_SEG=0
```

**Principio aplicado:** las **IPs son comunes** a ambos archivos `.env`; las **rutas locales** (Python, Java, Spark, Hadoop) son propias de cada máquina. Además, el código sobrescribe `PYSPARK_PYTHON` con el comando `python` antes de crear el `SparkContext`, de modo que cada PC resuelve el intérprete con su propio `PATH` (ver §9.2).

---

## 7. Procedimiento de ejecución

### 7.1. Preparación (ambas PCs)

```powershell
pip install pyspark==4.3.0
python -c "import pyspark,os; print(os.path.dirname(pyspark.__file__))"
New-Item -ItemType Directory -Force -Path C:\hadoop\bin | Out-Null
# descargar winutils.exe (hadoop-3.3.5) a C:\hadoop\bin
.\verificar_entorno.ps1
```

`verificar_entorno.ps1` confirmó Java 21, Python 3.13.17, PySpark 4.3.0, `winutils.exe`, CSV y scripts.

### 7.2. Red y firewall

```powershell
.\detectar_red.ps1 -Aplicar -Rol Master   # PC 1
.\detectar_red.ps1 -Aplicar -Rol Worker   # PC 2
.\configurar_firewall.ps1 -Rol Master     # PC 1, como Administrador
.\configurar_firewall.ps1 -Rol Worker     # PC 2, como Administrador
```

Se aceptó el control de cuentas de usuario (UAC) para crear las reglas de los puertos 7077, 8080, 5001, 5002, 4040 y 8000 para `172.20.214.0/24`.

### 7.3. Arranque y ejecución

```powershell
# PC 1, consola 1
cd C:\spark-lab
.\iniciar_master.ps1

# PC 1, consola 2 (ANTES del job)
.\iniciar_dashboard.ps1

# PC 2, consola 1
cd C:\spark-lab
.\iniciar_worker.ps1

# PC 1, consola 3
.\ejecutar.ps1
```

El Worker arrancó con el mensaje `Python ejecutor: <ruta local de la PC 2>` y se registró en el Master como **ALIVE**. La aplicación final fue `app-20261120150410-0004`, con executor `app-20261120150410-0004/0` sobre `worker-20261120150106-172.20.214.29-53229`.

---

## 8. Desarrollo del job PySpark

El programa `analisis_spark_2pc.py`:

1. Lee `.env` automáticamente desde la carpeta del script.
2. Fuerza `PYSPARK_PYTHON=python` y `spark.pyspark.python=python` antes de `getOrCreate()`.
3. Lee el CSV con `csv.DictReader` en el Driver y convierte cada fila en una tupla tipada.
4. Crea el DataFrame con esquema explícito y aplica `repartition(4)`.
5. Ejecuta las acciones y agregaciones descritas en §3.3.
6. Compara los resultados con los valores esperados e imprime `VERIFICACION: OK`.
7. Genera `dashboard.html` y envía eventos/resultados al monitor en vivo.

Fragmento clave de la paralelización:

```python
with ruta_csv.open("r", encoding="utf-8-sig", newline="") as archivo:
    registros = [
        (int(fila["ID"]), fila["Nombre"], fila["Escuela"],
         int(fila["Semestre"]), int(fila["Horas_Estudio"]), int(fila["Nota"]))
        for fila in csv.DictReader(archivo)
    ]
notificar("csv", f"CSV paralelizado a los ejecutores: {len(registros)} filas")
esquema = ("ID int, Nombre string, Escuela string, "
           "Semestre int, Horas_Estudio int, Nota int")
df = spark.createDataFrame(registros, esquema).repartition(4)
```

---

## 9. Incidencias y soluciones

### 9.1. Error de lectura del CSV en la PC 2

**Síntoma**
```
[FAILED_READ_FILE.FILE_NOT_EXIST] Encountered error while reading file
file:///C:/Users/Pleyer/AppData/Local/Temp/spark-.../userFiles-.../estudiantes_50_windows.csv
```

**Causa.** `addFile()` envía el archivo al directorio temporal del ejecutor, pero `SparkFiles.get()` entregaba la ruta local del Driver. La PC 2 intentó abrir una ruta `C:\Users\Pleyer\...` que solo existe en la PC 1.

**Solución.** Leer el CSV en el Driver y paralelizar las filas con `createDataFrame(...).repartition(4)`. Los datos viajan dentro de las tareas; no hay rutas compartidas.

### 9.2. Error al arrancar Python en el ejecutor

**Síntoma**
```
java.io.IOException: Cannot run program
"C:\Users\Pleyer\AppData\Local\Programs\Python\Python313\python.exe":
CreateProcess error=2, El sistema no puede encontrar el archivo especificado
```

**Causa.** PySpark 4.x calcula `sc.pythonExec = os.environ.get("PYSPARK_PYTHON", ...)` y lo incluye en `SimplePythonFunction`, es decir, en cada tarea enviada al ejecutor. El valor del Driver prevalecía aunque el Worker se reiniciara con su propio Python.

**Solución (dos capas).**
- Driver: `os.environ["PYSPARK_PYTHON"] = "python"`, `os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable`, `.config("spark.pyspark.python", "python")`, y no reenviar `spark.executorEnv.PYSPARK_PYTHON` ni `HADOOP_HOME`.
- Worker: `iniciar_worker.ps1` fuerza `$env:PYSPARK_PYTHON = (Get-Command python -ErrorAction Stop).Source`.

### 9.3. API REST 6066

El puerto 6066 devolvía HTTP 468. El dashboard se rediseñó para usar Master UI 8080, Worker UI 8081 y REST del Driver 4040, y para recibir eventos por `POST` en lugar de consultarlos.

### 9.4. Red y firewall

El hotspot puede aislar a los clientes. Se desactivó esa opción, se usó `detectar_red.ps1` para obtener la subred real y se abrieron los puertos solo para `172.20.214.0/24`.

### 9.5. Resumen

| # | Fallo | Causa raíz | Solución | Estado |
|---|---|---|---|---|
| 1 | `FILE_NOT_EXIST` en PC 2 | Ruta local del Driver enviada al ejecutor | Paralelizar filas con `createDataFrame` | ✅ |
| 2 | `CreateProcess error=2` | `PYSPARK_PYTHON` del Driver viaja en las tareas | `python` por PATH + config `spark.pyspark.python` | ✅ |
| 3 | HTTP 468 en 6066 | API REST no disponible en este entorno | Monitor usa 8080/8081/4040 + POST de eventos | ✅ |
| 4 | Sin conexión entre PCs | Aislamiento del hotspot / firewall | Desactivar aislamiento + reglas por subred | ✅ |

---

## 10. Resultados

### 10.1. Primeros 10 registros

| ID | Nombre | Escuela | Semestre | Horas_Estudio | Nota |
|---:|---|---|---:|---:|---:|
| 21 | Ana 21 | Matemática | 7 | 3 | 10 |
| 25 | Rosa 25 | Estadística | 10 | 23 | 19 |
| 13 | María 13 | Estadística | 6 | 4 | 8 |
| 16 | Juan 16 | Estadística | 7 | 30 | 19 |
| 9 | Elena 9 | Matemática | 1 | 15 | 7 |
| 24 | Pedro 24 | Matemática | 5 | 7 | 6 |
| 29 | Elena 29 | Informática | 1 | 8 | 6 |
| 31 | Ana 31 | Estadística | 4 | 26 | 15 |
| 44 | Pedro 44 | Informática | 9 | 9 | 16 |
| 46 | Juan 46 | Estadística | 9 | 22 | 13 |

**Total: 50 registros.**

### 10.2. Estadísticas por escuela

| Escuela | Total | Promedio exacto | Promedio | Máximo | Mínimo |
|---|---:|---|---:|---:|---:|
| Estadística | 17 | 10.529411764705882 | **10.53** | 19 | 0 |
| Informática | 17 | 11.352941176470589 | **11.35** | 20 | 1 |
| Matemática | 16 | 12.8125 | **12.81** | 20 | 3 |

### 10.3. Aprobados y desaprobados (nota ≥ 11)

| Condición | Cantidad |
|---|---:|
| Aprobado | **29** |
| Desaprobado | **21** |

### 10.4. Consulta SQL (promedio descendente)

| Escuela | Promedio |
|---|---:|
| Matemática | 12.81 |
| Informática | 11.35 |
| Estadística | 10.53 |

### 10.5. Métricas globales

| Métrica | Valor |
|---|---|
| Correlación (Horas_Estudio, Nota) | **0.8158** |
| Particiones | **4** |
| Promedio general | **11.54** |
| Resultado de la validación | **VERIFICACION: OK - resultados coinciden con la Practica 02** |

Todos los valores coinciden con lo esperado: 50 registros, 17/17/16 por escuela, promedios 10.53/11.35/12.81, 29 aprobados, 21 desaprobados y promedio general 11.54.

---

## 11. Evidencia del clúster en vivo

El monitor `http://172.20.214.57:8000/dashboard_vivo.html` registró durante la ejecución final:

| Indicador | Valor observado |
|---|---|
| Workers ALIVE | 1 |
| Cores totales | 2 |
| Memoria total | 2.0 GiB |
| Executor | id `0`, host `172.20.214.29:5002`, cores 2 |
| Tareas completadas por el ejecutor | 26 (en la muestra), sin tareas fallidas |
| Stages | 12 totales, 0 fallidos |
| Fuentes del monitor | Master UI ✅ · Worker UI ✅ · REST Driver ✅ (durante la app) |

Línea de tiempo registrada:

```
15:04:16 [driver]     SparkSession activa · spark://172.20.214.57:7077 · Driver 172.20.214.57
15:04:16 [csv]        CSV paralelizado a los ejecutores: 50 filas
15:04:17 [app]        Aplicación app-20261120150410-0004 en ejecución
15:04:53 [resultados] 50 registros procesados · VERIFICACION OK
15:04:53 [fin]        Aplicación finalizada · SparkContext detenido
```

**URLs de evidencia**

- Master: `http://172.20.214.57:8080`
- Worker: `http://172.20.214.29:8081`
- Driver (solo mientras corre): `http://172.20.214.57:4040`
- Monitor en vivo: `http://172.20.214.57:8000/dashboard_vivo.html`
- Dashboard estático generado: `C:\spark-lab\dashboard.html`

> Los mensajes `Connection reset` al cierre son la desconexión normal del Executor al detenerse SparkContext; no afectan los resultados. De forma similar, el monitor marca la fuente 4040 como "sin conexión" al terminar la app, pero conserva el último estado y los resultados.

### 11.1. Evidencia gráfica

Las capturas se guardan en la carpeta `capturas/` y se insertan automáticamente en el DOCX al ejecutar `python generar_informe_docx.py`.

| Archivo | Qué muestra | Cómo obtenerla |
|---|---|---|
| `01_master_ui.png` | Master UI con 1 Worker ALIVE y la aplicación | `http://172.20.214.57:8080` |
| `02_worker_ui.png` | Worker UI: Executor 0, cores y memoria | `http://172.20.214.29:8081` |
| `03_driver_ui_stages.png` | Driver UI: Stages/Tasks en ejecución | Relanzar con `PAUSA_EVIDENCIA_SEG=25` y abrir `http://172.20.214.57:4040` |
| `04_consola_job.png` | Salida del job con `VERIFICACION: OK` | Consola donde se ejecutó `.\ejecutar.ps1` |
| `05_dashboard_vivo.png` | Monitor en vivo: clúster, stages y resultados | `http://172.20.214.57:8000/dashboard_vivo.html` |
| `06_dashboard_resultados.png` | Panel de resultados del monitor | Misma URL, sección de resultados |

**Captura integrada en este informe:** `05_dashboard_vivo.png` — *Screenshot 2026-11-20 at 15-08-54, Dashboard EN VIVO - Spark 2 PCs* (1860 × 3386 px). Muestra el monitor en vivo consultando Master UI, Worker UI y REST del Driver, con los resultados ya recibidos.

<!-- CAPTURAS -->

### 11.2. Dataset completo (50 registros)

Fuente: `estudiantes_50_windows.csv`, leído en el Driver y paralelizado en 4 particiones.

| ID | Nombre | Escuela | Semestre | Horas_Estudio | Nota |
|---:|---|---|---:|---:|---:|
| 1 | Ana 1 | Estadística | 4 | 21 | 18 |
| 2 | Luis 2 | Informática | 3 | 8 | 12 |
| 3 | María 3 | Matemática | 9 | 24 | 19 |
| 4 | Pedro 4 | Estadística | 10 | 3 | 9 |
| 5 | Rosa 5 | Informática | 4 | 14 | 12 |
| 6 | Juan 6 | Matemática | 10 | 17 | 13 |
| 7 | Lucía 7 | Estadística | 9 | 1 | 1 |
| 8 | Carlos 8 | Informática | 4 | 14 | 9 |
| 9 | Elena 9 | Matemática | 1 | 15 | 7 |
| 10 | José 10 | Estadística | 3 | 25 | 13 |
| 11 | Ana 11 | Informática | 4 | 23 | 13 |
| 12 | Luis 12 | Matemática | 6 | 25 | 17 |
| 13 | María 13 | Estadística | 6 | 4 | 8 |
| 14 | Pedro 14 | Informática | 5 | 20 | 14 |
| 15 | Rosa 15 | Matemática | 2 | 26 | 19 |
| 16 | Juan 16 | Estadística | 7 | 30 | 19 |
| 17 | Lucía 17 | Informática | 10 | 3 | 1 |
| 18 | Carlos 18 | Matemática | 6 | 29 | 16 |
| 19 | Elena 19 | Estadística | 4 | 19 | 14 |
| 20 | José 20 | Informática | 5 | 25 | 17 |
| 21 | Ana 21 | Matemática | 7 | 3 | 10 |
| 22 | Luis 22 | Estadística | 8 | 9 | 4 |
| 23 | María 23 | Informática | 6 | 21 | 15 |
| 24 | Pedro 24 | Matemática | 5 | 7 | 6 |
| 25 | Rosa 25 | Estadística | 10 | 23 | 19 |
| 26 | Juan 26 | Informática | 3 | 21 | 12 |
| 27 | Lucía 27 | Matemática | 7 | 18 | 13 |
| 28 | Carlos 28 | Estadística | 9 | 9 | 7 |
| 29 | Elena 29 | Informática | 1 | 8 | 6 |
| 30 | José 30 | Matemática | 1 | 8 | 3 |
| 31 | Ana 31 | Estadística | 4 | 26 | 15 |
| 32 | Luis 32 | Informática | 10 | 30 | 20 |
| 33 | María 33 | Matemática | 8 | 29 | 17 |
| 34 | Pedro 34 | Estadística | 8 | 13 | 9 |
| 35 | Rosa 35 | Informática | 9 | 5 | 7 |
| 36 | Juan 36 | Matemática | 5 | 18 | 15 |
| 37 | Lucía 37 | Estadística | 7 | 24 | 10 |
| 38 | Carlos 38 | Informática | 4 | 12 | 7 |
| 39 | Elena 39 | Matemática | 1 | 5 | 6 |
| 40 | José 40 | Estadística | 2 | 28 | 17 |
| 41 | Ana 41 | Informática | 7 | 5 | 3 |
| 42 | Luis 42 | Matemática | 2 | 20 | 10 |
| 43 | María 43 | Estadística | 9 | 13 | 3 |
| 44 | Pedro 44 | Informática | 9 | 9 | 16 |
| 45 | Rosa 45 | Matemática | 2 | 28 | 20 |
| 46 | Juan 46 | Estadística | 9 | 22 | 13 |
| 47 | Lucía 47 | Informática | 2 | 25 | 15 |
| 48 | Carlos 48 | Matemática | 7 | 10 | 14 |
| 49 | Elena 49 | Estadística | 5 | 6 | 0 |
| 50 | José 50 | Informática | 3 | 17 | 14 |

### 11.3. Datos de red verificados

| Comprobación | Resultado |
|---|---|
| Adaptador activo en PC 1 | Wi-Fi |
| IP PC 1 | `172.20.214.57`, máscara `/24` |
| IP PC 2 | `172.20.214.29`, máscara `/24` |
| Gateway del hotspot | `172.20.214.166` |
| Subred configurada en el firewall | `172.20.214.0/24` |
| Ping PC 1 → PC 2 | Correcto |
| Puertos 135 y 445 PC 1 → PC 2 | Abiertos |
| `Test-NetConnection 172.20.214.29 -Port 8081` | `True` (Worker UI HTTP 200) |
| Worker UI | Cores 2, 0 usados en reposo, 2 usados durante el job |
| Master UI | 1 Worker ALIVE, 2 cores, 2.0 GiB |
| URL del Master | `spark://172.20.214.57:7077` |
| Aplicación final | `app-20261120150410-0004` |
| Worker | `worker-20261120150106-172.20.214.29-53229` |

---

## 12. Análisis y discusión

Los dos fallos críticos compartían una misma causa conceptual: **en Spark Standalone sobre Windows no existe un sistema de archivos compartido ni un entorno de ejecución homogéneo entre máquinas**. Todo lo que el Driver "cree" localmente —una ruta de CSV, una ruta de Python— puede terminar cruzando la red dentro de las tareas.

La lección central es separar dos clases de configuración:

- **Configuración de clúster** (IPs, puertos, memoria, cores): debe ser idéntica en ambos `.env`.
- **Configuración de máquina** (rutas de Python, Java, Spark y Hadoop): debe ser local a cada PC.

Cuando una ruta local se cuela en la configuración del clúster, el fallo aparece en la PC remota y suele manifestarse con errores engañosos (`FileNotFound`, `CreateProcess error=2`) que parecen de permisos o de red. El monitor en vivo permitió asociar cada error con el momento exacto del stage y con el ejecutor afectado, lo que acortó el diagnóstico.

La solución adoptada —enviar **datos** en lugar de **rutas**, y resolver el intérprete por `PATH`— es portable: no depende de nombres de usuario, unidades mapeadas ni versiones concretas de Python en cada equipo.

---

## 13. Conclusiones

1. Se construyó y validó un clúster Spark Standalone de dos PCs Windows sobre una red hotspot, con Master/Driver en PC 1 y Worker/Executor en PC 2.
2. El procesamiento de los 50 registros se completó correctamente en 4 particiones y 12 stages sin fallos, usando los 2 cores de la PC 2.
3. Los resultados obtenidos coinciden exactamente con los esperados, incluida la verificación final `VERIFICACION: OK`.
4. La centralización en `.env` permitió cambiar de escenario (una PC, dos PCs, hotspot) sin modificar código.
5. Se resolvieron los tres fallos propios del entorno distribuido: ruta del CSV, ruta de Python y disponibilidad de la API REST del Driver.
6. El dashboard en vivo cumplió su papel de observabilidad: mostró topología, stages, tareas, ejecutores, eventos y resultados sin dependencias externas.

---

## 14. Recomendaciones para replicar en otras máquinas

1. Copiar la carpeta del proyecto (o extraer `spark-lab-PC2.zip`) en `C:\spark-lab` de cada PC.
2. Instalar en ambas: Python 3.13, `pip install pyspark==4.3.0`, Java 21 y `C:\hadoop\bin\winutils.exe`.
3. Ejecutar `.\detectar_red.ps1 -Aplicar -Rol Master/Worker` y completar las IPs de ambos equipos en cada `.env`.
4. Desactivar el aislamiento de clientes del hotspot y ejecutar `.\configurar_firewall.ps1` como Administrador.
5. Arrancar el Worker y confirmar que el mensaje `Python ejecutor:` muestra una ruta de esa máquina.
6. Arrancar Master y dashboard en PC 1, y después lanzar `.\ejecutar.ps1`.
7. Confirmar en el monitor: 1 Worker ALIVE, Executor en `<IP_PC2>:5002`, stages completándose y `VERIFICACION: OK`.

El detalle técnico de cada solución está en `GUIA_2_PC_WINDOWS.md`, sección **11.1**.

---

## 15. Anexos

### Anexo A — Comandos utilizados

```powershell
# Verificación
.\verificar_entorno.ps1
.\detectar_red.ps1 -Aplicar -Rol Master
.\detectar_red.ps1 -Aplicar -Rol Worker
Test-NetConnection -ComputerName 172.20.214.29 -Port 8081

# Firewall (Administrador)
.\configurar_firewall.ps1 -Rol Master
.\configurar_firewall.ps1 -Rol Worker

# Servicios
.\iniciar_master.ps1
.\iniciar_worker.ps1
.\iniciar_dashboard.ps1
.\ejecutar.ps1
.\detener.ps1

# Prueba local sin clúster
python analisis_spark_2pc.py --master-url "local[2]"
```

### Anexo B — Archivos principales del proyecto

| Archivo | Función |
|---|---|
| `.env` | Configuración activa (IPs, puertos, rutas, dashboard) |
| `config.py` / `cargar_env.ps1` | Carga centralizada del `.env` |
| `analisis_spark_2pc.py` | Job PySpark con paralelización y correcciones |
| `iniciar_master.ps1` / `iniciar_worker.ps1` / `ejecutar.ps1` | Arranque y ejecución |
| `iniciar_dashboard.ps1` / `servidor_en_vivo.py` / `dashboard_vivo.html` | Monitor en vivo |
| `dashboard_template.html` / `dashboard.html` | Dashboard estático |
| `detectar_red.ps1` / `configurar_firewall.ps1` / `verificar_entorno.ps1` | Red, firewall y verificación |
| `spark-lab-PC2.zip` | Paquete actualizado para replicar en la PC 2 |
| `GUIA_2_PC_WINDOWS.md` | Guía de instalación y soluciones (§11.1) |

### Anexo C — Glosario

| Término | Definición |
|---|---|
| Master | Coordinador de recursos del clúster Standalone. |
| Worker | Nodo que reporta recursos y lanza Executors. |
| Driver | Proceso que ejecuta el programa y envía tareas. |
| Executor | Proceso que ejecuta tareas en el Worker. |
| Stage | Grupo de tareas sin shuffle entre ellas. |
| Partición | División lógica de un RDD/DataFrame; una tarea por partición. |
| Shuffle | Redistribución de datos entre particiones. |
| `deploy-mode client` | El Driver se ejecuta en la máquina que lanza el job. |
| `winutils.exe` | Utilidad Hadoop necesaria para ejecutar Spark en Windows. |

### Anexo D — Salida completa de la ejecución final

```text
[.env] configuracion cargada: C:\spark-lab\.env

=== EJECUTAR ===
Master       : spark://172.20.214.57:7077
Driver host  : 172.20.214.57
Script       : C:\spark-lab\analisis_spark_2pc.py
Driver UI    : http://172.20.214.57:4040 (mientras corre)

WARNING: Using incubator modules: jdk.incubator.vector
======================================================================
ARCHIVO_ENV: C:\spark-lab\.env
APP_NAME   : Laboratorio_Windows_50
MASTER_URL : spark://172.20.214.57:7077
DRIVER_IP  : 172.20.214.57
CSV        : C:\spark-lab\estudiantes_50_windows.csv
======================================================================
Using Spark's default log4j profile: org/apache/spark/log4j2-defaults.properties
26/11/20 15:04:08 INFO SparkContext: Running Spark version 4.3.0
26/11/20 15:04:08 INFO SparkContext: OS info Windows 11, 10.0, amd64
26/11/20 15:04:08 INFO SparkContext: Java version 21.0.13.0.2+1-LTS
26/11/20 15:04:08 WARN NativeCodeLoader: Unable to load native-hadoop library for your platform... using builtin-java classes where applicable
26/11/20 15:04:09 INFO JettyUtils: Start Jetty 0.0.0.0:4040 for SparkUI
26/11/20 15:04:09 INFO Utils: Successfully started service 'SparkUI' on port 4040.
26/11/20 15:04:09 INFO ResourceProfile: Default ResourceProfile created, executor resources: Map(memory -> name: memory, amount: 1024, script: , vendor: , offHeap -> name: offHeap, amount: 0, script: , vendor: ), task resources: Map(cpus -> name: cpus, amount: 1.0)
26/11/20 15:04:09 INFO StreamingShuffleManager: Using StreamingShuffleManager
26/11/20 15:04:09 INFO StandaloneAppClient$ClientEndpoint: Connecting to master spark://172.20.214.57:7077...
26/11/20 15:04:09 INFO TransportClientFactory: Successfully created connection to /172.20.214.57:7077 after 49 ms (0 ms spent in bootstraps)
26/11/20 15:04:10 INFO StandaloneSchedulerBackend: Connected to Spark cluster with app ID app-20261120150410-0004
26/11/20 15:04:10 INFO StandaloneAppClient$ClientEndpoint: Executor added: app-20261120150410-0004/0 on worker-20261120150106-172.20.214.29-53229 (172.20.214.29:53229) with 2 core(s)
26/11/20 15:04:10 INFO StandaloneSchedulerBackend: Granted executor ID app-20261120150410-0004/0 on hostPort 172.20.214.29:53229 with 2 core(s), 1024.0 MiB RAM
26/11/20 15:04:10 INFO Utils: Successfully started service 'org.apache.spark.network.netty.NettyBlockTransferService' on port 5002.
26/11/20 15:04:10 INFO NettyBlockTransferService: Server created on 172.20.214.57 0.0.0.0:5002
26/11/20 15:04:10 INFO StandaloneAppClient$ClientEndpoint: Executor updated: app-20261120150410-0004/0 is now RUNNING
26/11/20 15:04:10 INFO StandaloneSchedulerBackend: SchedulerBackend is ready for scheduling beginning after reached minRegisteredResourcesRatio: 0.0
26/11/20 15:04:12 INFO StandaloneSchedulerBackend$StandaloneDriverEndpoint: Registered executor NettyRpcEndpointRef(spark-client://Executor) (172.20.214.29:53245) with ID 0, ResourceProfileId 0
26/11/20 15:04:13 INFO BlockManagerMasterEndpoint: Registering block manager 172.20.214.29:5002 with 434.4 MiB RAM, BlockManagerId(0, 172.20.214.29, 5002, None)

--- Primeros 10 registros ---
+---+--------+-----------+--------+-------------+----+
|ID |Nombre  |Escuela    |Semestre|Horas_Estudio|Nota|
+---+--------+-----------+--------+-------------+----+
|21 |Ana 21  |Matemática |7       |3            |10  |
|25 |Rosa 25 |Estadística|10      |23           |19  |
|13 |María 13|Estadística|6       |4            |8   |
|16 |Juan 16 |Estadística|7       |30           |19  |
|9  |Elena 9 |Matemática |1       |15           |7   |
|24 |Pedro 24|Matemática |5       |7            |6   |
|29 |Elena 29|Informática|1       |8            |6   |
|31 |Ana 31  |Estadística|4       |26           |15  |
|44 |Pedro 44|Informática|9       |9            |16  |
|46 |Juan 46 |Estadística|9       |22           |13  |
+---+--------+-----------+--------+-------------+----+
only showing top 10 rows
TOTAL: 50

--- Estadisticas por escuela ---
+-----------+-----+------------------+------+------+
|    Escuela|Total|          Promedio|Maximo|Minimo|
+-----------+-----+------------------+------+------+
|Estadística|   17|10.529411764705882|    19|     0|
|Informática|   17|11.352941176470589|    20|     1|
| Matemática|   16|           12.8125|    20|     3|
+-----------+-----+------------------+------+------+

--- Aprobados / Desaprobados (nota >= 11) ---
+-----------+-----+
|  Condicion|count|
+-----------+-----+
|   Aprobado|   29|
|Desaprobado|   21|
+-----------+-----+

--- Consulta SQL ---
+-----------+--------+
|    Escuela|Promedio|
+-----------+--------+
| Matemática|   12.81|
|Informática|   11.35|
|Estadística|   10.53|
+-----------+--------+

CORRELACION (Horas_Estudio, Nota): 0.8158
PARTICIONES: 4
PROMEDIO GENERAL: 11.54
VERIFICACION: OK - resultados coinciden con la Practica 02
======================================================================
DASHBOARD: C:\spark-lab\dashboard.html
```

**Resultados enviados al monitor en vivo (`POST /api/resultados`)**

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

### Anexo E — Archivo `.env` completo usado en la ejecución

```ini
# ============================================================
# Practica 02 - Spark Standalone 2 PCs Windows
# CONFIGURACION ACTIVA. Editar aqui TODOS los valores.
# Copiar este mismo archivo a la PC 1 y a la PC 2.
# ============================================================

# ---------- RED ----------
SPARK_MASTER_IP=172.20.214.57
SPARK_WORKER_IP=172.20.214.29
SPARK_MASTER_PORT=7077
SPARK_MASTER_WEBUI_PORT=8080
SPARK_WORKER_WEBUI_PORT=8081
SPARK_DRIVER_UI_PORT=4040
# Detectar con .\detectar_red.ps1 (hotspot del celular)
FIREWALL_SUBRED=172.20.214.0/24

# ---------- SPARK ----------
SPARK_MASTER_URL=
SPARK_DRIVER_HOST=
SPARK_DEPLOY_MODE=client
SPARK_DRIVER_PORT=5001
SPARK_BLOCKMANAGER_PORT=5002
SPARK_CORES_MAX=2
SPARK_EXECUTOR_MEMORY=1g
SPARK_WORKER_CORES=2
SPARK_WORKER_MEMORY=2g
APP_NAME=Laboratorio_Windows_50

# ---------- RUTAS ----------
SPARK_HOME=C:\Users\Pleyer\AppData\Local\Programs\Python\Python313\Lib\site-packages\pyspark
JAVA_HOME=C:\Program Files\Microsoft\jdk-21.0.13.21-hotspot\
PYSPARK_PYTHON=C:\Users\Pleyer\AppData\Local\Programs\Python\Python313\python.exe
HADOOP_HOME=C:\hadoop
CSV_PATH=estudiantes_50_windows.csv
SCRIPT_PATH=analisis_spark_2pc.py

# ---------- ENTORNO ----------
PYTHONIOENCODING=utf-8
PAUSA_EVIDENCIA_SEG=0

# ---------- DASHBOARD ----------
GENERAR_DASHBOARD=true
DASHBOARD_ARCHIVO=dashboard.html
DASHBOARD_PORT=8000
DASHBOARD_HOST=127.0.0.1
DASHBOARD_EN_VIVO=true
DASHBOARD_REFRESH_MS=2000
```

> `PYSPARK_PYTHON` conserva la ruta local de la PC 1 para lanzar el Driver, pero el script la sobrescribe con `python` antes de crear el `SparkContext`, de modo que la PC 2 resuelve su propio intérprete por `PATH` (§9.2).
