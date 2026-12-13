"""Carga centralizada del archivo .env para los scripts Python del proyecto."""

import os
import re
from pathlib import Path


def cargar_env(base=None):
    base = Path(base) if base else Path(__file__).resolve().parent
    candidatos = []
    if os.environ.get("DOTENV_PATH"):
        candidatos.append(Path(os.environ["DOTENV_PATH"]))
    candidatos += [base / ".env", Path.cwd() / ".env"]

    for archivo in candidatos:
        if not archivo.is_file():
            continue
        for linea in archivo.read_text(encoding="utf-8-sig").splitlines():
            texto = linea.strip()
            if not texto or texto.startswith("#"):
                continue
            if texto.startswith("export "):
                texto = texto[7:]
            if "=" not in texto:
                continue
            clave, valor = texto.split("=", 1)
            clave, valor = clave.strip(), valor.strip()
            if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
                valor = valor[1:-1]
            else:
                valor = re.sub(r"\s+#.*$", "", valor).strip()
            os.environ[clave] = valor
        return archivo

    return None
