"""Genera INFORME_PRACTICA.docx a partir de INFORME_PRACTICA.md.

Uso:
    python generar_informe_docx.py

No depende de Pandoc ni de paquetes externos además de python-docx.
Si editas el Markdown, vuelve a ejecutar este script para actualizar el DOCX.
"""

import re
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.image.image import Image as DocxImage
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BASE = Path(__file__).resolve().parent
ENTRADA = BASE / "INFORME_PRACTICA.md"
SALIDA = BASE / "INFORME_PRACTICA.docx"
CARPETA_CAPTURAS = BASE / "capturas"
EXTENSIONES_IMAGEN = ("*.png", "*.jpg", "*.jpeg", "*.gif")

DESCRIPCIONES_CAPTURAS = {
    "01_master_ui": "Master UI — Worker ALIVE y aplicación registrada",
    "02_worker_ui": "Worker UI — Executor 0, cores y memoria",
    "03_driver_ui_stages": "Driver UI — Stages y tareas en ejecución",
    "04_consola_job": "Consola del job — salida completa y VERIFICACION: OK",
    "05_dashboard_vivo": "Monitor en vivo — clúster, stages, eventos y resultados",
    "06_dashboard_resultados": "Monitor en vivo — panel de resultados",
}

AZUL = RGBColor(0x1F, 0x4E, 0x79)
GRIS = RGBColor(0x59, 0x59, 0x59)
ROJO_CODIGO = RGBColor(0xA3, 0x15, 0x15)

RE_TOKEN = re.compile(r"(\*\*[^*]+\*\*|`[^`]+`)")
RE_ENCABEZADO = re.compile(r"^(#{1,6})\s+(.*)$")
RE_NUMERADO = re.compile(r"^\d+\.\s+(.*)$")
RE_SEPARADOR_CELDA = re.compile(r"^:?-{3,}:?$")


def sombrear(parrafo, color):
    """Aplica un fondo gris claro a un párrafo (bloques de código)."""
    pr = parrafo._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    pr.append(shd)


def sombrear_celda(celda, color):
    pr = celda._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    pr.append(shd)


def borde_inferior(parrafo, color="1F4E79"):
    pr = parrafo._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "8")
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), color)
    bdr.append(bottom)
    pr.append(bdr)


def campo_pagina(parrafo):
    """Inserta el campo PAGE de Word en el pie de página."""
    run = parrafo.add_run()
    inicio = OxmlElement("w:fldChar")
    inicio.set(qn("w:fldCharType"), "begin")
    instruccion = OxmlElement("w:instrText")
    instruccion.set(qn("xml:space"), "preserve")
    instruccion.text = " PAGE "
    fin = OxmlElement("w:fldChar")
    fin.set(qn("w:fldCharType"), "end")
    run._r.append(inicio)
    run._r.append(instruccion)
    run._r.append(fin)


def agregar_inline(parrafo, texto):
    """Escribe texto respetando **negrita** y `código`."""
    for token in RE_TOKEN.split(texto):
        if not token:
            continue
        if token.startswith("**") and token.endswith("**"):
            parrafo.add_run(token[2:-2]).bold = True
        elif token.startswith("`") and token.endswith("`"):
            run = parrafo.add_run(token[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(9)
            run.font.color.rgb = ROJO_CODIGO
        else:
            parrafo.add_run(token)


def configurar_estilos(doc):
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15

    for nombre, tamano in (("Heading 1", 16), ("Heading 2", 13), ("Heading 3", 11.5)):
        estilo = doc.styles[nombre]
        estilo.font.name = "Calibri"
        estilo.font.size = Pt(tamano)
        estilo.font.bold = True
        estilo.font.color.rgb = AZUL
        estilo.paragraph_format.space_before = Pt(14 if nombre == "Heading 1" else 10)
        estilo.paragraph_format.space_after = Pt(5)

    for seccion in doc.sections:
        seccion.top_margin = Cm(2.2)
        seccion.bottom_margin = Cm(2.0)
        seccion.left_margin = Cm(2.3)
        seccion.right_margin = Cm(2.3)

        encabezado = seccion.header.paragraphs[0]
        encabezado.text = "Práctica 02 — Apache Spark Standalone · 2 PCs Windows"
        encabezado.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        for run in encabezado.runs:
            run.font.size = Pt(8)
            run.font.color.rgb = GRIS

        pie = seccion.footer.paragraphs[0]
        pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = pie.add_run("Informe de Práctica 02 · Página ")
        run.font.size = Pt(8)
        run.font.color.rgb = GRIS
        campo_pagina(pie)


def es_separadora(linea):
    celdas = [c.strip() for c in linea.strip().strip("|").split("|")]
    return bool(celdas) and all(RE_SEPARADOR_CELDA.match(c) for c in celdas)


def dividir_celdas(linea):
    return [c.strip() for c in linea.strip().strip("|").split("|")]


def agregar_tabla(doc, cabecera, filas):
    tabla = doc.add_table(rows=1, cols=len(cabecera))
    tabla.style = "Table Grid"
    tabla.autofit = True

    for i, texto in enumerate(cabecera):
        celda = tabla.rows[0].cells[i]
        celda.text = ""
        parrafo = celda.paragraphs[0]
        agregar_inline(parrafo, texto)
        for run in parrafo.runs:
            run.bold = True
            run.font.size = Pt(9)
        sombrear_celda(celda, "D9E2F3")

    for datos in filas:
        celdas = tabla.add_row().cells
        for i, texto in enumerate(datos[: len(cabecera)]):
            parrafo = celdas[i].paragraphs[0]
            agregar_inline(parrafo, texto)
            for run in parrafo.runs:
                run.font.size = Pt(9)

    doc.add_paragraph()


def agregar_codigo(doc, lineas):
    while lineas and not lineas[0].strip():
        lineas.pop(0)
    while lineas and not lineas[-1].strip():
        lineas.pop()
    if not lineas:
        return

    parrafo = doc.add_paragraph()
    parrafo.paragraph_format.left_indent = Cm(0.35)
    parrafo.paragraph_format.space_after = Pt(8)
    sombrear(parrafo, "F2F2F2")
    for indice, linea in enumerate(lineas):
        run = parrafo.add_run(linea)
        run.font.name = "Consolas"
        run.font.size = Pt(8.5)
        if indice < len(lineas) - 1:
            run.add_break()


def agregar_capturas(doc):
    """Inserta en el DOCX las imágenes presentes en la carpeta capturas/."""
    rutas = []
    for extension in EXTENSIONES_IMAGEN:
        rutas.extend(CARPETA_CAPTURAS.glob(extension))
    rutas = sorted(set(rutas), key=lambda r: r.name.lower())

    if not rutas:
        aviso = doc.add_paragraph()
        aviso.add_run(
            "Capturas pendientes: coloca las imágenes en la carpeta capturas/ "
            "con los nombres indicados y vuelve a ejecutar generar_informe_docx.py."
        ).italic = True
        return

    for ruta in rutas:
        clave = ruta.stem.lower()
        descripcion = DESCRIPCIONES_CAPTURAS.get(clave, ruta.stem.replace("_", " "))

        titulo = doc.add_paragraph()
        titulo.paragraph_format.space_before = Pt(10)
        titulo.add_run(descripcion).bold = True

        datos = DocxImage.from_file(str(ruta))
        vertical = datos.px_height > datos.px_width
        parrafo = doc.add_paragraph()
        parrafo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if vertical:
            parrafo.add_run().add_picture(str(ruta), height=Cm(19))
        else:
            parrafo.add_run().add_picture(str(ruta), width=Cm(15.5))

        pie = doc.add_paragraph()
        pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = pie.add_run(f"Figura: {ruta.name}")
        run.italic = True
        run.font.size = Pt(8)
        run.font.color.rgb = GRIS

    print(f"Capturas insertadas: {len(rutas)}")


def convertir():
    if not ENTRADA.is_file():
        raise SystemExit(f"No se encontró {ENTRADA}")

    lineas = ENTRADA.read_text(encoding="utf-8").splitlines()
    doc = Document()
    configurar_estilos(doc)
    doc.core_properties.title = "Informe de Práctica 02 — Spark Standalone 2 PCs Windows"
    doc.core_properties.subject = "Análisis distribuido de 50 registros académicos"
    doc.core_properties.keywords = "Spark, Standalone, PySpark, Windows, 2 PCs"

    i = 0
    while i < len(lineas):
        crudo = lineas[i]
        texto = crudo.strip()

        if not texto:
            i += 1
            continue

        if texto.startswith("<!-- CAPTURAS -->"):
            agregar_capturas(doc)
            i += 1
            continue

        if texto.startswith("```"):
            bloque = []
            i += 1
            while i < len(lineas) and not lineas[i].strip().startswith("```"):
                bloque.append(lineas[i])
                i += 1
            i += 1
            agregar_codigo(doc, bloque)
            continue

        coincidencia = RE_ENCABEZADO.match(texto)
        if coincidencia:
            nivel = len(coincidencia.group(1))
            contenido = coincidencia.group(2).strip()
            if nivel == 1:
                parrafo = doc.add_paragraph()
                parrafo.alignment = WD_ALIGN_PARAGRAPH.CENTER
                run = parrafo.add_run(contenido)
                run.bold = True
                run.font.size = Pt(19)
                run.font.color.rgb = AZUL
                parrafo.paragraph_format.space_after = Pt(12)
                borde_inferior(parrafo)
            else:
                doc.add_heading(contenido, level=min(nivel - 1, 3))
            i += 1
            continue

        if texto == "---":
            parrafo = doc.add_paragraph()
            borde_inferior(parrafo, color="BFBFBF")
            i += 1
            continue

        if texto.startswith("|") and i + 1 < len(lineas) and es_separadora(lineas[i + 1]):
            cabecera = dividir_celdas(texto)
            i += 2
            filas = []
            while i < len(lineas) and lineas[i].strip().startswith("|"):
                filas.append(dividir_celdas(lineas[i]))
                i += 1
            agregar_tabla(doc, cabecera, filas)
            continue

        if RE_NUMERADO.match(texto):
            parrafo = doc.add_paragraph(style="List Number")
            agregar_inline(parrafo, RE_NUMERADO.match(texto).group(1))
            i += 1
            continue

        if texto.startswith("- "):
            parrafo = doc.add_paragraph(style="List Bullet")
            agregar_inline(parrafo, texto[2:])
            i += 1
            continue

        if texto.startswith("> "):
            parrafo = doc.add_paragraph()
            parrafo.paragraph_format.left_indent = Cm(0.6)
            parrafo.paragraph_format.right_indent = Cm(0.4)
            agregar_inline(parrafo, texto[2:])
            for run in parrafo.runs:
                run.italic = True
                run.font.color.rgb = GRIS
            i += 1
            continue

        partes = [texto]
        i += 1
        while i < len(lineas):
            siguiente = lineas[i].strip()
            if not siguiente:
                break
            if siguiente.startswith(("#", "```", "|", "> ", "- ")) or siguiente == "---":
                break
            if RE_NUMERADO.match(siguiente):
                break
            partes.append(siguiente)
            i += 1
        parrafo = doc.add_paragraph()
        agregar_inline(parrafo, " ".join(partes))

    doc.save(SALIDA)
    print(f"DOCX generado: {SALIDA}")
    print(f"Párrafos: {len(doc.paragraphs)} · Tablas: {len(doc.tables)}")


if __name__ == "__main__":
    convertir()
