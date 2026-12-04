"""Genera docs/documentacion-tecnica.pdf a partir de portada.html y documentacion.html.

Uso (desde la raíz del repositorio):
    pip install playwright pypdf
    python docs/E4/generar_pdf.py

Usa el Microsoft Edge instalado (channel="msedge"); con Chrome cambie el canal a "chrome".
"""
import io
from pathlib import Path

from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter

AQUI = Path(__file__).resolve().parent
SALIDA = AQUI.parent / "documentacion-tecnica.pdf"

PIE = """<div style="width:100%; font-family:'Segoe UI',sans-serif; font-size:7.5pt; color:#59636e;
 padding:0 18mm; display:flex; justify-content:space-between;">
 <span>Documentación técnica · Observatorio Contabilidad y Cumplimiento Fiscal</span>
 <span>Página <span class="pageNumber"></span> de <span class="totalPages"></span></span></div>"""


def a_pdf(navegador, html: Path, **opciones) -> bytes:
    pagina = navegador.new_page()
    pagina.goto(html.as_uri())
    pagina.wait_for_load_state("networkidle")
    datos = pagina.pdf(format="A4", print_background=True, prefer_css_page_size=True, **opciones)
    pagina.close()
    return datos


def main() -> None:
    with sync_playwright() as p:
        nav = p.chromium.launch(channel="msedge")
        portada = a_pdf(nav, AQUI / "portada.html")
        cuerpo = a_pdf(nav, AQUI / "documentacion.html", display_header_footer=True,
                       header_template="<span></span>", footer_template=PIE)
        nav.close()
    salida = PdfWriter()
    for datos in (portada, cuerpo):
        for hoja in PdfReader(io.BytesIO(datos)).pages:
            salida.add_page(hoja)
    salida.add_metadata({"/Title": "Documentación técnica — Observatorio Contabilidad y Cumplimiento Fiscal",
                         "/Author": "Cristopher Amaro Granero; Yerik Monroy García"})
    with open(SALIDA, "wb") as f:
        salida.write(f)
    print("PDF:", SALIDA, len(salida.pages), "páginas")


if __name__ == "__main__":
    main()
