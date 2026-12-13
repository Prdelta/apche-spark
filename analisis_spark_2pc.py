"""Analisis de 50 registros academicos con PySpark en un cluster Standalone de PCs Windows.

TODA la configuracion se lee del archivo .env (en la misma carpeta del script).
PC 1 = Master + Driver. PCs 2-4 = Workers/Executors (1 a 3 workers).

Uso normal (PC 1):
    ejecutar.ps1
Prueba rapida en una PC:
    python analisis_spark_2pc.py --master-url "local[2]"
"""

import argparse
import csv
import json
import os
import platform
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import pyspark
from config import cargar_env
from pyspark.sql import SparkSession
from pyspark.sql.functions import avg, col, count, max as spark_max, min as spark_min, when

BASE = Path(__file__).resolve().parent


ARCHIVO_ENV = cargar_env(BASE)
if ARCHIVO_ENV is None:
    print("AVISO: no se encontro .env; se usan valores por defecto")


def notificar(tipo, mensaje, datos=None):
    """Envia un evento al dashboard en vivo. Nunca interrumpe el trabajo de Spark."""
    if os.environ.get("DASHBOARD_EN_VIVO", "true").strip().lower() not in ("1", "true", "si", "sí"):
        return
    host = os.environ.get("DASHBOARD_HOST", "127.0.0.1")
    puerto = os.environ.get("DASHBOARD_PORT", "8000")
    ruta = "/api/resultados" if datos is not None else "/api/evento"
    cuerpo = json.dumps({"tipo": tipo, "mensaje": mensaje, "datos": datos}, ensure_ascii=False).encode("utf-8")
    try:
        peticion = urllib.request.Request(
            f"http://{host}:{puerto}{ruta}", data=cuerpo,
            headers={"Content-Type": "application/json; charset=utf-8"}, method="POST")
        urllib.request.urlopen(peticion, timeout=1.0).close()
    except Exception:
        pass


def generar_dashboard(datos):
    """Rellena la plantilla HTML con los datos reales de la ejecucion."""
    if os.environ.get("GENERAR_DASHBOARD", "true").strip().lower() not in ("1", "true", "si", "sí"):
        return
    plantilla = BASE / "dashboard_template.html"
    if not plantilla.is_file():
        print("AVISO: no se encontro dashboard_template.html; se omite el dashboard")
        return
    salida = BASE / os.environ.get("DASHBOARD_ARCHIVO", "dashboard.html")
    contenido = plantilla.read_text(encoding="utf-8")
    contenido = contenido.replace("__DATOS__", json.dumps(datos, ensure_ascii=False))
    salida.write_text(contenido, encoding="utf-8")
    print("DASHBOARD:", salida)


def leer_opciones():
    master_ip = os.environ.get("SPARK_MASTER_IP", "127.0.0.1")
    master_port = os.environ.get("SPARK_MASTER_PORT", "7077")
    parser = argparse.ArgumentParser(description="Analisis Spark con 50 estudiantes (2 PCs)")
    parser.add_argument("--master-ip", default=master_ip)
    parser.add_argument("--driver-ip", default=None)
    parser.add_argument("--master-url", default=os.environ.get("SPARK_MASTER_URL") or "")
    parser.add_argument("--csv", default=os.environ.get("CSV_PATH", "estudiantes_50_windows.csv"))
    return parser.parse_args()


def main():
    opciones = leer_opciones()
    master_ip = opciones.master_ip
    driver_ip = (opciones.driver_ip or os.environ.get("SPARK_DRIVER_HOST")
                 or master_ip)
    master_url = (opciones.master_url
                  or os.environ.get("SPARK_MASTER_URL")
                  or f"spark://{master_ip}:{os.environ.get('SPARK_MASTER_PORT', '7077')}")

    ruta_csv = Path(opciones.csv).expanduser()
    if not ruta_csv.is_absolute():
        ruta_csv = BASE / ruta_csv
    ruta_csv = ruta_csv.resolve()

    if not ruta_csv.is_file():
        raise FileNotFoundError(f"No se encontro el CSV: {ruta_csv}")

    # Particiones configurables (default 4). Debe ser >= total de cores del cluster.
    particiones = int(os.environ.get("PARTICIONES", "4") or 4)

    print("=" * 70)
    print("ARCHIVO_ENV:", ARCHIVO_ENV or "(no encontrado)")
    print("APP_NAME   :", os.environ.get("APP_NAME", "Laboratorio_Windows_50"))
    print("MASTER_URL :", master_url)
    print("DRIVER_IP  :", driver_ip)
    print("CSV        :", ruta_csv)
    print("=" * 70)

    constructor = (SparkSession.builder
                   .appName(os.environ.get("APP_NAME", "Laboratorio_Windows_50"))
                   .master(master_url)
                   .config("spark.driver.host", driver_ip)
                   .config("spark.driver.bindAddress", "0.0.0.0")
                   .config("spark.driver.port", os.environ.get("SPARK_DRIVER_PORT", "5001"))
                   .config("spark.blockManager.port", os.environ.get("SPARK_BLOCKMANAGER_PORT", "5002"))
                   .config("spark.cores.max", os.environ.get("SPARK_CORES_MAX", "2"))
                   .config("spark.executor.memory", os.environ.get("SPARK_EXECUTOR_MEMORY", "1g")))

    # Clave del problema 2 PCs: SparkContext.pythonExec se lee de PYSPARK_PYTHON
    # y se envia DENTRO de cada tarea al ejecutor. Si vale la ruta de la PC 1,
    # la PC 2 intenta arrancar un python.exe que no existe. Usar solo "python":
    # cada maquina resuelve el ejecutable con SU PROPIO PATH.
    os.environ["PYSPARK_PYTHON"] = "python"
    os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable
    constructor = constructor.config("spark.pyspark.python", "python")

    # No reenviar HADOOP_HOME ni PYSPARK_PYTHON: cada PC usa sus propias rutas.
    # Solo se comparte la codificacion, que es identica en ambas.
    for clave in ("PYTHONIOENCODING",):
        if os.environ.get(clave):
            constructor = constructor.config(f"spark.executorEnv.{clave}", os.environ[clave])

    spark = constructor.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    notificar("driver", f"SparkSession activa · {master_url} · Driver {driver_ip}")

    try:
        # En Standalone Windows no hay una ruta compartida entre PCs: se leen
        # las filas en el Driver y se paralelizan hacia los ejecutores (PC 2).
        with ruta_csv.open("r", encoding="utf-8-sig", newline="") as archivo:
            registros = [
                (int(fila["ID"]), fila["Nombre"], fila["Escuela"],
                 int(fila["Semestre"]), int(fila["Horas_Estudio"]), int(fila["Nota"]))
                for fila in csv.DictReader(archivo)
            ]
        notificar("csv", f"CSV paralelizado a los ejecutores: {len(registros)} filas")
        esquema = ("ID int, Nombre string, Escuela string, "
                   "Semestre int, Horas_Estudio int, Nota int")
        df = spark.createDataFrame(registros, esquema).repartition(particiones)

        print("\n--- Primeros 10 registros ---")
        df.show(10, truncate=False)
        total = df.count()
        print("TOTAL:", total)

        print("\n--- Estadisticas por escuela ---")
        por_escuela_df = (df.groupBy("Escuela")
                          .agg(count("*").alias("Total"),
                               avg("Nota").alias("Promedio"),
                               spark_max("Nota").alias("Maximo"),
                               spark_min("Nota").alias("Minimo"))
                          .orderBy("Escuela"))
        por_escuela_df.show()
        filas_escuela = por_escuela_df.collect()
        por_escuela = {f["Escuela"]: (f["Total"], round(f["Promedio"], 2))
                       for f in filas_escuela}
        detalle_escuela = [{"escuela": f["Escuela"], "total": f["Total"],
                            "promedio": round(f["Promedio"], 2),
                            "maximo": f["Maximo"], "minimo": f["Minimo"]}
                           for f in filas_escuela]

        print("\n--- Aprobados / Desaprobados (nota >= 11) ---")
        condicion_df = (df.withColumn("Condicion", when(col("Nota") >= 11, "Aprobado")
                                      .otherwise("Desaprobado"))
                        .groupBy("Condicion").count().orderBy("Condicion"))
        condicion_df.show()
        condicion = {f["Condicion"]: f["count"] for f in condicion_df.collect()}

        print("\n--- Consulta SQL ---")
        df.createOrReplaceTempView("estudiantes")
        spark.sql("SELECT Escuela, ROUND(AVG(Nota),2) AS Promedio "
                  "FROM estudiantes GROUP BY Escuela ORDER BY Promedio DESC").show()

        correlacion = df.stat.corr("Horas_Estudio", "Nota")
        particiones = df.rdd.getNumPartitions()
        promedio_general = round(df.agg(avg("Nota")).first()[0], 2)
        print("CORRELACION (Horas_Estudio, Nota):", round(correlacion, 4))
        print("PARTICIONES:", particiones)
        print("PROMEDIO GENERAL:", promedio_general)

        esperado_escuela = {"Estadística": (17, 10.53),
                            "Informática": (17, 11.35),
                            "Matemática": (16, 12.81)}
        ok = (por_escuela == esperado_escuela
              and condicion.get("Aprobado") == 29
              and condicion.get("Desaprobado") == 21
              and promedio_general == 11.54)
        print("VERIFICACION:", "OK - resultados coinciden con la Practica 02"
              if ok else "REVISAR - los resultados no coinciden con lo esperado")
        print("=" * 70)

        resultados = {
            "app_name": os.environ.get("APP_NAME", "Laboratorio_Windows_50"),
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "spark_version": pyspark.__version__,
            "python_version": platform.python_version(),
            "deploy_mode": os.environ.get("SPARK_DEPLOY_MODE", "client"),
            "master_url": master_url,
            "master_ip": master_ip,
            "worker_ips": [ip.strip() for ip in os.environ.get("SPARK_WORKER_IPS", "").split(",") if ip.strip() and "<" not in ip.strip()],
            "master_ui": f"http://{master_ip}:{os.environ.get('SPARK_MASTER_WEBUI_PORT', '8080')}",
            "worker_ui": f"http://{os.environ.get('SPARK_WORKER_IP', master_ip)}:{os.environ.get('SPARK_WORKER_WEBUI_PORT', '8081')}",
            "driver_ui": f"http://{driver_ip}:{os.environ.get('SPARK_DRIVER_UI_PORT', '4040')}",
            "total": total,
            "por_escuela": detalle_escuela,
            "aprobados": condicion.get("Aprobado", 0),
            "desaprobados": condicion.get("Desaprobado", 0),
            "promedio_general": promedio_general,
            "correlacion": round(correlacion, 4),
            "particiones": particiones,
            "verificacion_ok": ok,
        }
        generar_dashboard(resultados)
        notificar("resultados",
                  "50 registros procesados · VERIFICACION "
                  + ("OK" if ok else "REVISAR"), datos=resultados)

        pausa = float(os.environ.get("PAUSA_EVIDENCIA_SEG", "0") or 0)
        if pausa > 0:
            url_ui = f"http://{driver_ip}:{os.environ.get('SPARK_DRIVER_UI_PORT', '4040')}"
            print(f"PAUSA DE EVIDENCIA: {pausa:.0f} s -> abrir {url_ui} y capturar Stages/Tasks")
            time.sleep(pausa)
    finally:
        notificar("fin", "Aplicacion finalizada · SparkContext detenido")
        spark.stop()


if __name__ == "__main__":
    main()
