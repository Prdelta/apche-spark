# Práctica 02 — Spark Standalone en DOS PCs Windows (50 registros)

**Toda la configuración vive en `.env`.** No hace falta editar código ni comandos: copia la carpeta a cada PC, ajusta el `.env` y ejecuta los scripts `.ps1`.

---

## 1. Esquema

| | PC 1 (Master + Driver) | PC 2 (Worker) |
|---|---|---|
| Rol | Coordina y ejecuta el Driver | Ejecuta los Executors |
| IP | `SPARK_MASTER_IP` | `SPARK_WORKER_IP` |
| Puertos | 7077, 8080 (Master UI), 4040 (Driver UI), 5001, 5002 | 8081 (Worker UI) |

---

## 2. Archivos del proyecto

| Archivo | Función |
|---|---|
| `.env` | **Configuración activa** (IPs, puertos, rutas, memoria) |
| `.env.example` | Plantilla de referencia |
| `cargar_env.ps1` | Cargador usado por todos los scripts PowerShell |
| `preparar_pc.ps1` | Instala PySpark + winutils y copia el proyecto a `C:\spark-lab` |
| `verificar_entorno.ps1` | Chequeo de Java/Python/PySpark/winutils/IP/puertos |
| `detectar_red.ps1` | Detecta la IP real y la subred del adaptador con gateway (hotspot) |
| `configurar_firewall.ps1` | Abre los puertos del `.env` para la subred |
| `iniciar_master.ps1` | Arranca el Master (PC 1) |
| `iniciar_worker.ps1` | Arranca el Worker (PC 2) |
| `ejecutar.ps1` | Lanza `spark-submit` (PC 1) |
| `detener.ps1` | Detiene Master/Worker/Executor al terminar |
| `analisis_spark_2pc.py` | Programa PySpark (lee `.env` automáticamente) |
| `estudiantes_50_windows.csv` | Los 50 registros |
| `analisis_spark_windows.py` | Script original, conservado como referencia |
| `EVIDENCIAS.md` | Plantilla para las capturas y los resultados |
| `dashboard_template.html` | Plantilla del dashboard web |
| `dashboard.html` | Se genera automáticamente en cada ejecución |
| `servir_dashboard.ps1` | Sirve el dashboard estático en `DASHBOARD_PORT` |
| `servidor_en_vivo.py` | Servidor del monitor en vivo (sin dependencias) |
| `dashboard_vivo.html` | Página del monitor en vivo |
| `iniciar_dashboard.ps1` | Arranca el monitor en vivo en PC 1 |
| `config.py` | Carga compartida del `.env` |

> **Si PowerShell bloquea los `.ps1`:** en esa consola ejecuta
> `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
> o bien `powershell -ExecutionPolicy Bypass -File .\iniciar_master.ps1`.
> No necesitas agregar Spark al PATH: los scripts usan la ruta completa de `SPARK_HOME`.

---

## 3. Configuración (editar SOLO `.env`)

Copiar **toda la carpeta** a `C:\spark-lab` en ambas PCs. Luego editar `.env`:

```ini
SPARK_MASTER_IP=<IP real de la PC 1>
SPARK_WORKER_IP=<IP real de la PC 2>
FIREWALL_SUBRED=<SUBRED detectada con detectar_red.ps1>
SPARK_HOME=C:\spark
JAVA_HOME=C:\Program Files\Microsoft\jdk-21.0.13.21-hotspot
PYSPARK_PYTHON=C:\Python313\python.exe
HADOOP_HOME=C:\hadoop
```

Variables principales:

| Variable | Significado | Defecto |
|---|---|---|
| `SPARK_MASTER_IP` / `SPARK_WORKER_IP` | IPs reales de cada PC | 127.0.0.1 |
| `SPARK_MASTER_PORT` / `SPARK_MASTER_WEBUI_PORT` | 7077 / 8080 | — |
| `SPARK_WORKER_WEBUI_PORT` / `SPARK_DRIVER_UI_PORT` | 8081 / 4040 | — |
| `SPARK_DRIVER_PORT` / `SPARK_BLOCKMANAGER_PORT` | Retorno al Driver: 5001 / 5002 | — |
| `SPARK_DRIVER_HOST` | Vacío = usa `SPARK_MASTER_IP` | — |
| `SPARK_DEPLOY_MODE` | `client` (Driver en PC 1) | client |
| `SPARK_CORES_MAX` / `SPARK_EXECUTOR_MEMORY` | 2 / 1g | — |
| `SPARK_WORKER_CORES` / `SPARK_WORKER_MEMORY` | 2 / 2g | — |
| `CSV_PATH` / `SCRIPT_PATH` | Relativos a la carpeta del proyecto | — |
| `APP_NAME` | Nombre de la app en la UI | Laboratorio_Windows_50 |
| `PAUSA_EVIDENCIA_SEG` | Segundos que la app queda abierta para capturar la UI 4040 (0 = sin pausa) | 0 |
| `GENERAR_DASHBOARD` | Genera el HTML con los resultados al terminar | true |
| `DASHBOARD_ARCHIVO` | Nombre del HTML generado | dashboard.html |
| `DASHBOARD_PORT` | Puerto del servidor/dashboard en vivo | 8000 |
| `DASHBOARD_EN_VIVO` | El job envía eventos y resultados al monitor | true |
| `DASHBOARD_REFRESH_MS` | Intervalo de actualización de la página | 2000 |
| `DASHBOARD_HOST` | Host donde corre el monitor (PC 1) | 127.0.0.1 |

> Cada PC debe tener **su propio `.env` con sus rutas locales** (Python, Spark y Java pueden diferir); las IPs, en cambio, deben coincidir en ambos. `PYSPARK_PYTHON` del `.env` sirve para lanzar el Driver en PC 1, pero `analisis_spark_2pc.py` lo sobrescribe con `python` justo antes de crear el `SparkContext` para que cada ejecutor resuelva el intérprete con **su propio PATH**. Ver §11.1.

### 3.1. Si usas el hotspot del celular (tu caso)

Conecta **las dos PCs al mismo hotspot** y ejecuta esto en cada una:

```powershell
.\detectar_red.ps1 -Aplicar -Rol Master   # en PC 1
.\detectar_red.ps1 -Aplicar -Rol Worker   # en PC 2
```

El script detecta la IP real y la subred (por ejemplo `192.168.137.0/24`, `192.168.43.0/24` o `172.20.10.0/28`) y las escribe en `.env`. Después completa **la IP de la otra PC** en cada archivo y copia el `.env` a `C:\spark-lab`.

Checklist del hotspot:

1. **Desactiva "Aislar clientes" / "Bloquear dispositivos" / "AP isolation"** en la configuración del hotspot. Si está activo, las PCs no se pueden ver aunque estén en la misma red.
2. Anota la IP que muestra el detector en cada PC: la de PC 1 va en `SPARK_MASTER_IP` de **ambos** `.env`; la de PC 2 va en `SPARK_WORKER_IP` de **ambos** `.env`.
3. Las redes de hotspot suelen cambiar de IP al reiniciar el celular o al reconectar. Si eso pasa, vuelve a correr `detectar_red.ps1 -Aplicar ...`.
4. El firewall se abre solo para la subred detectada, con `configurar_firewall.ps1 -Rol Master` (PC 1) y `-Rol Worker` (PC 2), como Administrador.
5. El dashboard se abre en `http://<IP_PC1>:8000/dashboard_vivo.html` desde cualquiera de las dos PCs.

---

## 4. Software (IGUAL en ambas PCs)

**Opción A — PySpark por pip (recomendada, liviana)**

```powershell
pip install pyspark==4.3.0
python -c "import pyspark,os; print(os.path.dirname(pyspark.__file__))"
```
Pega esa última ruta en `SPARK_HOME` del `.env` (termina en `...\site-packages\pyspark`). Sus `bin\spark-class.cmd` y `bin\spark-submit.cmd` ya vienen incluidos.

**Opción B — Spark oficial**: descomprimir Spark 4.x en `C:\spark` y poner `SPARK_HOME=C:\spark`. Con Spark 3.5 + Java 21 puede fallar; usa Spark 4.x o Java 17.

**Winutils (obligatorio en Windows)** — sin él Spark falla con `Could not locate Hadoop executable ... winutils.exe`:

```powershell
New-Item -ItemType Directory -Force -Path C:\hadoop\bin | Out-Null
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/cdarlint/winutils/master/hadoop-3.3.5/bin/winutils.exe" -OutFile "C:\hadoop\bin\winutils.exe" -UseBasicParsing
```
Confirmar en cada PC:

```powershell
.\verificar_entorno.ps1
```

---

## 5. IPs y firewall

```powershell
ipconfig        # anotar la IP LAN de cada PC y ponerlas en .env
.\verificar_entorno.ps1 -OtroIP <IP del otro equipo>
```

Como Administrador, en PC 1 y PC 2 respectivamente:

```powershell
.\configurar_firewall.ps1 -Rol Master     # PC 1
.\configurar_firewall.ps1 -Rol Worker     # PC 2
```

---

## 6. Iniciar Master (PC 1)

```powershell
cd C:\spark-lab
.\iniciar_master.ps1
```

Verificar `http://<IP_PC1>:8080` → Master **ALIVE**. Dejar la consola abierta.

---

## 7. Iniciar Worker (PC 2)

```powershell
cd C:\spark-lab
.\iniciar_worker.ps1
```

En la UI del Master debe aparecer **1 Worker ALIVE**. Dejar la consola abierta.

---

## 8. Ejecutar (PC 1)

```powershell
cd C:\spark-lab
.\ejecutar.ps1
```

El script muestra la URL del Master, el Driver y la ruta del CSV antes de lanzar Spark.

**Resultados esperados**

| Escuela | Registros | Promedio |
|---|---|---|
| Estadística | 17 | 10.53 |
| Informática | 17 | 11.35 |
| Matemática | 16 | 12.81 |

Total 50 · Aprobados (nota ≥ 11) 29 · Desaprobados 21 · Promedio general 11.54.
El programa imprime `VERIFICACION: OK ...` si todo coincide.

---

## 9. Evidencias a capturar

1. Master UI (`http://<IP_PC1>:8080`) con **Worker ALIVE**.
2. Aplicación activa / finalizada en la Master UI.
3. Consola del Worker en PC 2 con el **Executor** iniciado.
4. Spark UI del Driver (`http://<IP_PC1>:4040`) → **Stages/Tasks** mientras corre.
5. Salida del programa con los resultados y la verificación.
6. Dashboard web generado (`dashboard.html`) con los KPIs y los gráficos.
7. Monitor en vivo (`dashboard_vivo.html`) con stages en ejecución y línea de tiempo.

> Para capturar la UI del Driver sin apuro, pon `PAUSA_EVIDENCIA_SEG=25` en `.env` antes de `.\ejecutar.ps1`. El programa imprimirá la URL y esperará ese tiempo antes de cerrar Spark.

---

## 10. Prueba previa en una sola PC

El `.env` actual ya trae `127.0.0.1` para esta prueba:

```powershell
python analisis_spark_2pc.py --master-url "local[2]"        # sin Master/Worker
.\iniciar_master.ps1                                        # o simular clúster
.\iniciar_worker.ps1                                        # en otra consola
.\ejecutar.ps1                                              # en otra consola
```

---

## 11. Problemas frecuentes

| Síntoma | Revisar |
|---|---|
| Worker no se registra | `SPARK_MASTER_IP`, puerto 7077, firewall, Master activo |
| Driver no accesible | Abrir 5001 y 5002 en PC 1 para la subred |
| No encuentra Python/Java | `PYSPARK_PYTHON`, `JAVA_HOME`, `SPARK_HOME` en `.env` |
| Falta `winutils.exe` | `HADOOP_HOME=C:\hadoop` y `C:\hadoop\bin\winutils.exe` |
| No encuentra el CSV | `CSV_PATH` y copia del CSV en `C:\spark-lab` |
| No aparece el Executor | UI del Master, consola del Worker, cores/memoria del `.env` |
| `FAILED_READ_FILE.FILE_NOT_EXIST` con una ruta `C:\Users\<otro>\AppData\Local\Temp` | Ver §11.1.A: no compartir el CSV por ruta, paralelizarlo |
| `Cannot run program "...\python.exe": CreateProcess error=2` en el Worker | Ver §11.1.B: el Driver está enviando su ruta de Python al ejecutor |
| El dashboard no consulta el Driver | Ver §11.1.C: usar la REST 4040, no la API 6066 |
| Las PCs no se ven entre sí por hotspot | Desactivar el aislamiento de clientes (§3.1) |

---

## 11.1. Soluciones aplicadas en la PC 2 (replicables en cualquier máquina)

Estos tres fallos aparecieron **solo al pasar de una PC a dos**. La solución ya está incluida en los archivos del proyecto; esta sección explica el porqué para poder repetirla en otras máquinas.

### A. El CSV "no existe" en la PC 2

**Síntoma**
```
[FAILED_READ_FILE.FILE_NOT_EXIST] Encountered error while reading file
file:///C:/Users/Pleyer/AppData/Local/Temp/spark-.../userFiles-.../estudiantes_50_windows.csv
File does not exist.
```

**Causa.** `spark.sparkContext.addFile(csv)` copia el archivo al directorio temporal **del ejecutor**, pero `SparkFiles.get(...)` devuelve la ruta local **del Driver** cuando se usa desde PC 1. En Standalone sobre Windows no hay un sistema de archivos compartido: la PC 2 intenta abrir `C:\Users\Pleyer\...`, que solo existe en la PC 1.

**Solución (ya aplicada en `analisis_spark_2pc.py`).** Leer el CSV en el Driver y paralelizar los datos, no la ruta:

```python
with ruta_csv.open("r", encoding="utf-8-sig", newline="") as archivo:
    registros = [
        (int(fila["ID"]), fila["Nombre"], fila["Escuela"],
         int(fila["Semestre"]), int(fila["Horas_Estudio"]), int(fila["Nota"]))
        for fila in csv.DictReader(archivo)
    ]
esquema = ("ID int, Nombre string, Escuela string, "
           "Semestre int, Horas_Estudio int, Nota int")
df = spark.createDataFrame(registros, esquema).repartition(4)
```

Las filas viajan serializadas dentro de las tareas: **ninguna PC necesita ver el disco de la otra**. `repartition(4)` mantiene 4 particiones para que se repartan entre los 2 cores del Worker.

### B. El ejecutor arranca el Python de la PC 1

**Síntoma**
```
java.io.IOException: Cannot run program
"C:\Users\Pleyer\AppData\Local\Programs\Python\Python313\python.exe":
CreateProcess error=2, El sistema no puede encontrar el archivo especificado
```

**Causa.** En PySpark 4.x, `SparkContext` guarda:

```python
self.pythonExec = os.environ.get("PYSPARK_PYTHON", "python3")
```

y lo incluye en `SimplePythonFunction`, es decir, **dentro de cada tarea enviada al ejecutor**. Por eso da igual que el Worker de la PC 2 tenga su propio `PYSPARK_PYTHON`: el valor del Driver gana. Esto explica que el error persistiera incluso después de reiniciar el Worker.

**Solución en dos capas (ya aplicada):**

1. **En el Driver**, antes de `SparkSession.builder...getOrCreate()` (`analisis_spark_2pc.py`):

```python
import sys
os.environ["PYSPARK_PYTHON"] = "python"        # se resuelve en el PATH de CADA PC
os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable  # el Driver conserva el suyo
constructor = constructor.config("spark.pyspark.python", "python")
```

   Además **no se reenvía** `spark.executorEnv.PYSPARK_PYTHON` ni `spark.executorEnv.HADOOP_HOME`: solo `PYTHONIOENCODING`, que es igual en ambas. Reenviar las rutas de la PC 1 es justo lo que causaba el fallo.

2. **En el Worker** (`iniciar_worker.ps1`), se fuerza el intérprete local para el proceso del Worker:

```powershell
$pythonEjecutor = (Get-Command python -ErrorAction Stop).Source
$env:PYSPARK_PYTHON = $pythonEjecutor
Write-Host "Python ejecutor: $pythonEjecutor"
```

   Al arrancar debe aparecer una ruta con el usuario de la PC 2. Si aparece `C:\Users\Pleyer\...`, el script no se actualizó: vuelve a extraer `spark-lab-PC2.zip`.

**Verificación rápida:** en `http://<IP_PC2>:8081/environment/` revisa `PYSPARK_PYTHON`, y en la salida del job comprueba que ya no hay `CreateProcess error=2`.

### C. El monitor no podía consultar el Driver

**Síntoma.** La API REST de Spark en el puerto 6066 respondía **HTTP 468** y el monitor no veía información del Driver.

**Solución (ya aplicada en `servidor_en_vivo.py`).** El dashboard usa solo fuentes que sí responden:

| Fuente | URL | Qué aporta |
|---|---|---|
| Master UI | `http://<IP_PC1>:8080` | Workers ALIVE/DEAD, cores, apps |
| Worker UI | `http://<IP_PC2>:8081` | Executors, cores usados |
| REST del Driver | `http://<IP_PC1>:4040/api/v1/...` | Stages, jobs y tareas |

Los eventos y los resultados **no se consultan**: el job los envía al monitor con `POST /api/evento` y `POST /api/resultados` (`DASHBOARD_EN_VIVO=true`). Por eso siguen disponibles aunque la UI 4040 desaparezca al terminar la app.

### Checklist para replicar en otra PC

1. Copiar la carpeta (o extraer `spark-lab-PC2.zip`) en `C:\spark-lab` de la nueva máquina.
2. Instalar **lo mismo en ambas**: Python 3.13, `pip install pyspark==4.3.0`, Java 21 y `C:\hadoop\bin\winutils.exe`.
3. Ejecutar `.\detectar_red.ps1 -Aplicar -Rol Worker` y completar las IPs de ambos equipos en el `.env` local.
4. Ejecutar `.\configurar_firewall.ps1 -Rol Worker` **como Administrador**.
5. Arrancar el Worker con `.\iniciar_worker.ps1` y confirmar que el mensaje `Python ejecutor:` muestra una ruta de esa máquina.
6. En PC 1, arrancar Master y dashboard, y lanzar `.\ejecutar.ps1`.
7. En el monitor, confirmar **1 Worker ALIVE**, **Executor en `<IP_PC2>:5002`**, stages completándose y `VERIFICACION: OK`.

> No hace falta compartir carpetas de red, unidades mapeadas ni copiar el CSV al Worker: los datos y el código de las tareas viajan por el puerto 7077/5002 del clúster.

---

## 12. Evaluación (resumen)

1. Master: coordina recursos y registra Workers. 2. Worker: gestiona recursos y lanza Executors.
3. Driver: en PC 1 (deploy-mode client). 4. `spark://IP:7077`: URL del Master Standalone.
5. Worker ALIVE: registrado y activo. 6. DataFrame: colección distribuida con columnas.
7. `groupBy`: agrupa filas para agregar. 8. `avg(Nota)`: media de la nota.
9. `createDataFrame(...).repartition(4)`: paraleliza las filas leídas en el Driver, evitando rutas compartidas (ver §11.1.A). 10. 50 registros validan funcionamiento, no velocidad.

---

## 13. Demostración web (opcional)

Cada ejecución genera `dashboard.html` con los datos **reales del clúster**: topología PC 1 → PC 2, KPIs (total, promedio, aprobados, desaprobados, correlación, particiones), gráfico de barras por escuela, donut de aprobados, tabla detallada y enlaces a las UIs de Spark.

- El HTML es **autónomo**: se abre con doble clic, sin internet ni dependencias.
- Opcionalmente: `.\servir_dashboard.ps1` → `http://localhost:8000/dashboard.html`.
- Se actualiza solo al correr `.\ejecutar.ps1`; para desactivarlo, `GENERAR_DASHBOARD=false`.
- Es la evidencia más vistosa para la exposición: muestra que los datos salieron del procesamiento distribuido.

---

## 14. Monitor 100 % en vivo (lo más demostrativo)

En PC 1, **antes de ejecutar el job**, abrir una consola y dejar corriendo:

```powershell
.\iniciar_dashboard.ps1
```

Luego abrir `http://<IP_PC1>:8000/dashboard_vivo.html` (también accesible desde la PC 2) y recién ahí lanzar `.\ejecutar.ps1` en otra consola.

El monitor muestra, actualizándose solo cada `DASHBOARD_REFRESH_MS`:

- Estado de las tres fuentes: Master UI (8080), Worker UI (8081) y Driver REST (4040).
- Workers ALIVE/DEAD, cores y memoria usados, apps activas/finalizadas.
- **Stages y Jobs con barras de progreso reales** (tareas activas, completadas y fallidas).
- Tabla de ejecutores con cores, tareas y memoria.
- **Línea de tiempo**: servidor iniciado → Worker registrado → app en ejecución → Executor en PC 2 → CSV distribuido → resultados recibidos → app finalizada.
- Los resultados del análisis en cuanto el job los calcula (los envía vía `POST /api/resultados`).

No necesita Flask ni `requests`: usa `http.server` y `urllib` de la librería estándar. El puerto 8000 ya se abre con `configurar_firewall.ps1 -Rol Master`.

> La UI del Driver (4040) desaparece al terminar la app: el monitor marca esa fuente como "sin conexión" pero conserva el último estado y los resultados. Por eso `PAUSA_EVIDENCIA_SEG` sigue siendo útil para capturar la UI original.
