"""Dashboard 100% en vivo: consulta la UI de Spark y recibe eventos del job PySpark.

Solo usa la librería estándar de Python. La configuración sale del .env.
  python servidor_en_vivo.py
  http://localhost:8000/dashboard_vivo.html
"""

import json
import os
import re
import threading
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from config import cargar_env

BASE = Path(__file__).resolve().parent
ARCHIVO_ENV = cargar_env(BASE)

INTERVALO_MS = int(os.environ.get("DASHBOARD_REFRESH_MS", "2000"))
resultados_guardados = None
eventos = []
bloqueo = threading.Lock()
cache = {"worker_visto": False, "app_id": None, "app_estado": None}
ultimo = {"cluster": {}, "worker": {}, "app": None, "stages": [], "jobs": [], "executors": []}


def ahora():
    return datetime.now().strftime("%H:%M:%S")


def agregar_evento(tipo, mensaje):
    with bloqueo:
        eventos.insert(0, {"hora": ahora(), "tipo": tipo, "mensaje": mensaje})
        del eventos[40:]


def consultar_json(url, timeout=2):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as respuesta:
            return json.loads(respuesta.read().decode("utf-8", "replace")), None
    except Exception as error:
        return None, str(error)


def consultar_texto(url, timeout=2):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as respuesta:
            return respuesta.read().decode("utf-8", "replace"), None
    except Exception as error:
        return None, str(error)


def sin_etiquetas(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def numero(texto, patron, defecto=0):
    coincidencia = re.search(patron, texto, re.IGNORECASE)
    return int(coincidencia.group(1)) if coincidencia else defecto


def texto(texto_plano, patron, defecto=""):
    coincidencia = re.search(patron, texto_plano, re.IGNORECASE)
    return coincidencia.group(1).strip() if coincidencia else defecto


def estado_master():
    ip = os.environ.get("SPARK_MASTER_IP", "127.0.0.1")
    puerto = os.environ.get("SPARK_MASTER_WEBUI_PORT", "8080")
    url = f"http://{ip}:{puerto}/"
    html, error = consultar_texto(url)
    if error:
        return {"ok": False, "detalle": error}, {}
    plano = sin_etiquetas(html)
    cluster = {
        "workers_alive": numero(plano, r"Workers:\s*(\d+)\s*Alive"),
        "workers_dead": numero(plano, r"Workers:\s*\d+\s*Alive,\s*(\d+)\s*Dead"),
        "cores_total": numero(plano, r"Cores in use:\s*(\d+)\s*Total"),
        "cores_used": numero(plano, r"Cores in use:\s*\d+\s*Total,\s*(\d+)\s*Used"),
        "memoria_total": texto(plano, r"Memory in use:\s*([\d.]+\s*\w+)\s*Total"),
        "apps_running": numero(plano, r"Applications:\s*(\d+)\s*Running"),
        "apps_completed": numero(plano, r"Applications:\s*\d+\s*Running,\s*(\d+)\s*Completed"),
        "estado": texto(plano, r"Status:\s*(ALIVE|DEAD|RECOVERING)", "DESCONOCIDO"),
    }
    return {"ok": True, "detalle": url}, cluster


def estado_worker(ip_worker=None):
    """Consulta la UI del Worker. Si no se pasa IP, intenta con la primera de la lista."""
    ips = []
    if ip_worker:
        ips = [ip_worker]
    else:
        # Leer lista de workers del .env
        workers_env = os.environ.get("SPARK_WORKER_IPS", "")
        for v in workers_env.split(","):
            v = v.strip()
            if v and "<" not in v:
                ips.append(v)
        # Fallback a SPARK_WORKER_IP (compatibilidad)
        if not ips:
            ip_fallback = os.environ.get("SPARK_WORKER_IP") or os.environ.get("SPARK_MASTER_IP", "127.0.0.1")
            ips = [ip_fallback]

    # Consultar el primer worker disponible (en producción se podría consultar todos)
    for ip in ips:
        puerto = os.environ.get("SPARK_WORKER_WEBUI_PORT", "8081")
        url = f"http://{ip}:{puerto}/"
        html, error = consultar_texto(url)
        if not error:
            plano = sin_etiquetas(html)
            datos = {
                "executors": numero(plano, r"Running Executors\s*\((\d+)\)"),
                "cores_total": numero(plano, r"Cores:\s*(\d+)\s*\((\d+)\s*Used\)"),
                "cores_used": numero(plano, r"Cores:\s*\d+\s*\((\d+)\s*Used\)"),
                "worker_ip": ip,
            }
            return {"ok": True, "detalle": url}, datos

    # Si ninguno respondió
    return {"ok": False, "detalle": f"Ningun worker respondio ({len(ips)} configurados)"}, {}


def estado_driver():
    ip = os.environ.get("SPARK_DRIVER_IP") or os.environ.get("SPARK_MASTER_IP", "127.0.0.1")
    puerto = os.environ.get("SPARK_DRIVER_UI_PORT", "4040")
    base = f"http://{ip}:{puerto}"
    aplicaciones, error = consultar_json(base + "/api/v1/applications")
    if error:
        return {"ok": False, "detalle": "Driver UI no disponible (la app pudo haber terminado)"}, {}

    app = aplicaciones[0] if aplicaciones else None
    if not app:
        return {"ok": True, "detalle": base + " (sin aplicacion)"}, {
            "app": None, "stages": [], "jobs": [], "executors": []}

    identidad = app.get("id", "")
    intento = (app.get("attempts") or [{}])[0]
    informacion = {
        "id": identidad,
        "nombre": app.get("name", ""),
        "estado": "FINISHED" if intento.get("completed") else "RUNNING",
        "duracion_ms": intento.get("duration", 0),
        "inicio": intento.get("startTime", ""),
    }

    stages, _ = consultar_json(base + f"/api/v1/applications/{identidad}/stages")
    jobs, _ = consultar_json(base + f"/api/v1/applications/{identidad}/jobs")
    executors, _ = consultar_json(base + f"/api/v1/applications/{identidad}/executors")

    stages_out = [{
        "id": s.get("stageId", 0),
        "nombre": (s.get("name") or "stage")[:70],
        "estado": s.get("status", ""),
        "total": s.get("numTasks", 0),
        "activas": s.get("numActiveTasks", 0),
        "completadas": s.get("numCompleteTasks", 0),
        "fallidas": s.get("numFailedTasks", 0),
    } for s in (stages or [])]
    stages_out.sort(key=lambda x: x["id"], reverse=True)
    stages_out = stages_out[:12]

    jobs_out = [{
        "id": j.get("jobId", 0),
        "nombre": (j.get("name") or "job")[:70],
        "estado": j.get("status", ""),
        "total": j.get("numTasks", 0),
        "activas": j.get("numActiveTasks", 0),
        "completadas": j.get("numCompletedTasks", 0),
        "fallidas": j.get("numFailedTasks", 0),
        "etapas": j.get("numActiveStages", 0) + j.get("numCompletedStages", 0),
    } for j in (jobs or [])]
    jobs_out.sort(key=lambda x: x["id"], reverse=True)
    jobs_out = jobs_out[:12]

    executors_out = [{
        "id": e.get("id", ""),
        "host": e.get("hostPort", ""),
        "activo": e.get("isActive", False),
        "cores": e.get("totalCores", 0),
        "activas": e.get("activeTasks", 0),
        "completadas": e.get("completedTasks", 0),
        "fallidas": e.get("failedTasks", 0),
        "memoria_mb": round(e.get("memoryUsed", 0) / 1048576, 1),
        "max_memoria_mb": round(e.get("maxMemory", 0) / 1048576, 0),
    } for e in (executors or [])]

    return {"ok": True, "detalle": base}, {
        "app": informacion, "stages": stages_out,
        "jobs": jobs_out, "executors": executors_out,
    }


def detectar_cambios(cluster, worker, datos_driver):
    app = datos_driver.get("app")
    if cluster.get("workers_alive", 0) > 0 and not cache["worker_visto"]:
        agregar_evento("cluster", "Worker registrado y activo en el Master")
        cache["worker_visto"] = True
    if app and cache["app_id"] != app["id"]:
        agregar_evento("app", f"Aplicacion {app['id']} en ejecucion")
        cache["app_id"] = app["id"]
        cache["app_estado"] = app["estado"]
    elif app and app["estado"] != cache["app_estado"]:
        agregar_evento("app", f"Estado de la aplicacion: {app['estado']}")
        cache["app_estado"] = app["estado"]
    if worker.get("executors", 0) > 0 and not cache.get("executor_visto"):
        agregar_evento("executor", "Executor JVM iniciado en el Worker (PC 2)")
        cache["executor_visto"] = True


def construir_estado():
    fuentes = {}
    fuentes["master_ui"], cluster = estado_master()
    fuentes["worker_ui"], worker = estado_worker()
    fuentes["driver_rest"], datos_driver = estado_driver()
    detectar_cambios(cluster, worker, datos_driver)

    for clave, valor in (("cluster", cluster), ("worker", worker),
                         ("app", datos_driver.get("app")), ("stages", datos_driver.get("stages")),
                         ("jobs", datos_driver.get("jobs")), ("executors", datos_driver.get("executors"))):
        if valor:
            ultimo[clave] = valor

    ip_master = os.environ.get("SPARK_MASTER_IP", "127.0.0.1")
    # Primera IP worker (para compatibilidad con UI antigua)
    ip_worker = os.environ.get("SPARK_WORKER_IP", ip_master)
    ip_driver = os.environ.get("SPARK_DRIVER_IP") or ip_master
    # Lista completa de IPs de workers para el frontend
    worker_ips = []
    for v in os.environ.get("SPARK_WORKER_IPS", "").split(","):
        v = v.strip()
        if v and "<" not in v:
            worker_ips.append(v)
    if not worker_ips:
        worker_ips = [ip_worker] if ip_worker else []

    return {
        "hora": ahora(),
        "intervalo_ms": INTERVALO_MS,
        "fuentes": fuentes,
        "cluster": ultimo["cluster"],
        "worker": ultimo["worker"],
        "app": ultimo["app"],
        "stages": ultimo["stages"],
        "jobs": ultimo["jobs"],
        "executors": ultimo["executors"],
        "resultados": resultados_guardados,
        "eventos": list(eventos),
        "urls": {
            "master": f"http://{ip_master}:{os.environ.get('SPARK_MASTER_WEBUI_PORT', '8080')}",
            "worker": f"http://{ip_worker}:{os.environ.get('SPARK_WORKER_WEBUI_PORT', '8081')}",
            "driver": f"http://{ip_driver}:{os.environ.get('SPARK_DRIVER_UI_PORT', '4040')}",
        },
        "config": {
            "master_url": f"spark://{ip_master}:{os.environ.get('SPARK_MASTER_PORT', '7077')}",
            "app_name": os.environ.get("APP_NAME", "Laboratorio_Windows_50"),
            "worker_ips": worker_ips,
        },
    }


class Manejador(BaseHTTPRequestHandler):
    def _enviar_json(self, objeto, estado=200):
        datos = json.dumps(objeto, ensure_ascii=False).encode("utf-8")
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def _enviar_html(self):
        archivo = BASE / "dashboard_vivo.html"
        if not archivo.is_file():
            self.send_error(404, "Falta dashboard_vivo.html")
            return
        datos = archivo.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        if self.path.startswith("/health"):
            self._enviar_json({"ok": True, "hora": ahora()})
        elif self.path.startswith("/api/estado"):
            self._enviar_json(construir_estado())
        elif self.path.startswith("/api/resultados"):
            self._enviar_json({"resultados": resultados_guardados})
        elif self.path in ("/", "/index.html", "/dashboard_vivo.html") or self.path.startswith("/?"):
            self._enviar_html()
        else:
            self.send_error(404)

    def do_POST(self):
        global resultados_guardados
        largo = int(self.headers.get("Content-Length", 0))
        try:
            cuerpo = json.loads(self.rfile.read(largo).decode("utf-8", "replace"))
        except Exception:
            self._enviar_json({"ok": False, "error": "JSON invalido"}, 400)
            return

        if self.path.startswith("/api/resultados"):
            resultados_guardados = cuerpo.get("datos")
            agregar_evento("resultados", cuerpo.get("mensaje", "Resultados recibidos"))
        elif self.path.startswith("/api/evento"):
            agregar_evento(cuerpo.get("tipo", "info"), cuerpo.get("mensaje", ""))
        else:
            self._enviar_json({"ok": False}, 404)
            return
        self._enviar_json({"ok": True})

    def log_message(self, formato, *argumentos):
        if "/api/" in str(argumentos[1] if len(argumentos) > 1 else ""):
            return
        super().log_message(formato, *argumentos)


def main():
    agregar_evento("servidor", "Dashboard en vivo iniciado")
    puerto = int(os.environ.get("DASHBOARD_PORT", "8000"))
    servidor = ThreadingHTTPServer(("0.0.0.0", puerto), Manejador)
    print("=" * 66)
    print("DASHBOARD EN VIVO")
    print(f"Local : http://localhost:{puerto}/dashboard_vivo.html")
    print(f"Red   : http://{os.environ.get('SPARK_MASTER_IP', '127.0.0.1')}:{puerto}/dashboard_vivo.html")
    print(f"Master: {os.environ.get('SPARK_MASTER_IP', '127.0.0.1')}:{os.environ.get('SPARK_MASTER_WEBUI_PORT', '8080')}")
    print(f"Driver: {os.environ.get('SPARK_DRIVER_IP') or os.environ.get('SPARK_MASTER_IP')}:{os.environ.get('SPARK_DRIVER_UI_PORT', '4040')}")
    print(f"Refresco automatico: {INTERVALO_MS} ms  |  Ctrl+C para detener")
    print("=" * 66)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
        print("Servidor detenido.")


if __name__ == "__main__":
    main()
