"""Pega una nota en el espacio libre de un PDF. Nunca cambia el original: crea '<nombre> - CON NOTA.pdf'."""
import os, html, pymupdf

def espacio_libre(pag, margen=8):
    pag.clean_contents()          # deja las coordenadas en orden para dibujar encima
    r = pag.rect
    ocup = [pymupdf.Rect(d["rect"]) for d in pag.get_drawings()]
    # un marco que rodea toda la hoja no cuenta como ocupado
    ocup = [o for o in ocup if o.height < r.height * .9]
    ocup += [pymupdf.Rect(i["bbox"]) for i in pag.get_image_info()]
    ocup += [pymupdf.Rect(w[:4]) for w in pag.get_text("words")]
    y, mejor = r.y0 + 20, (0, 0)
    for o in sorted(ocup, key=lambda o: o.y0):
        if o.y0 - y > mejor[1] - mejor[0]: mejor = (y, o.y0)
        y = max(y, o.y1)
    if r.y1 - 20 - y > mejor[1] - mejor[0]: mejor = (y, r.y1 - 20)
    return pymupdf.Rect(r.x0 + 30, mejor[0] + margen, r.x1 - 30, mejor[1] - margen)

def componer(ruta, titulo, texto, fecha):
    """Devuelve (documento con la nota, "espacio libre" | "hoja nueva", página donde quedó). No escribe nada."""
    doc = pymupdf.open(ruta)
    if doc.needs_pass:
        raise ValueError("Este PDF tiene clave. Ábrelo y guárdalo sin clave primero.")
    if not doc.is_pdf or not len(doc):
        raise ValueError("Este archivo no es un PDF válido.")
    e = lambda s: html.escape(s).replace("\n", "<br>")
    h = (f'<div style="font-family:sans-serif;font-size:14px;line-height:1.25"><b style="font-size:11px;color:#14532d">NOTA INTERNA · WhatsApp{" · " + e(fecha) if fecha else ""} · no es parte de la factura</b>'
         f'<br><b style="font-size:16px">{e(titulo)}</b><br>{e(texto)}</div>')
    pag = doc[-1]; donde = "espacio libre"
    libre = espacio_libre(pag)
    def alto(ancho):
        t = pymupdf.open(); p = t.new_page(width=700, height=5000)
        sobra, _ = p.insert_htmlbox(pymupdf.Rect(0, 0, ancho, 4900), h, scale_low=1)
        return 4900 - sobra + 4
    a = alto(libre.width - 20)
    if a + 16 > libre.height or pag.rotation:
        donde = "hoja nueva"
        pag = doc.new_page(width=pag.rect.width, height=pag.rect.height)
        libre = pymupdf.Rect(30, 30, pag.rect.width - 30, pag.rect.height - 30)
    caja = pymupdf.Rect(libre.x0, libre.y0, libre.x1, min(libre.y1, libre.y0 + a + 16))
    pag.draw_rect(caja, color=(.08, .5, .25), fill=(1, .97, .78), width=1.2)
    sobra, _ = pag.insert_htmlbox(caja + (10, 8, -10, -8), h, scale_low=0 if donde == "hoja nueva" else .9)
    if sobra < 0:
        raise ValueError("La nota es demasiado larga")
    return doc, donde, pag.number


def nombre_libre(ruta):
    b = os.path.splitext(ruta)[0] + " - CON NOTA"
    salida, n = b + ".pdf", 2
    while os.path.exists(salida):
        salida = f"{b} ({n}).pdf"
        n += 1
    return salida


def pegar(ruta, titulo, texto, fecha, salida=None):
    doc, donde, _ = componer(ruta, titulo, texto, fecha)
    salida = salida or nombre_libre(ruta)
    doc.save(salida, garbage=3, deflate=True)
    doc.close()
    return salida, donde
