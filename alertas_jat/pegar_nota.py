"""Pega una nota en un PDF. Nunca cambia el original: crea '<nombre> - CON NOTA.pdf'.

Lugar normal: primera hoja, debajo de "NO SE ADMITE DEVOLUCIÓN…", del tamaño de un post-it (7,6 x 7,6 cm).
La letra se achica hasta caber; si el mensaje es largo, el post-it se ensancha.
La persona puede moverla o cambiarle el tamaño: entonces se pasa la hoja y la caja.
"""
import html
import os

import pymupdf

from .motor import sin_tildes

LETRA_MAX, LETRA_MIN, LETRA_TOPE = 14, 6.5, 18     # normal, la más chica en automático, la más grande si agranda la caja
MARGEN = 7
POSTIT = 216                       # 3 pulgadas (7,6 cm): el tamaño de un post-it
LETRA_POSTIT = 8                   # si la letra quedara más chica que esto, el post-it se ensancha


def abrir(ruta):
    doc = pymupdf.open(ruta)
    if doc.needs_pass:
        raise ValueError("Este PDF tiene clave. Ábrelo y guárdalo sin clave primero.")
    if not doc.is_pdf or not len(doc):
        raise ValueError("Este archivo no es un PDF válido.")
    return doc


def preparar(pag):
    """Deja la hoja derecha y con las coordenadas en orden para dibujar encima."""
    if pag.rotation:
        pag.remove_rotation()
    pag.wrap_contents()
    return pag


def _html(titulo, texto, fecha, letra):
    e = lambda s: html.escape(s).replace("\n", "<br>")
    return (f'<div style="font-family:sans-serif;font-size:{letra}px;line-height:1.22">'
            f'<b style="font-size:{letra * .78:.2f}px;color:#14532d">NOTA INTERNA · WhatsApp{" · " + e(fecha) if fecha else ""} · no es parte de la factura</b>'
            f'<br><b style="font-size:{letra * 1.15:.2f}px">{e(titulo)}</b><br>{e(texto)}</div>')


def _alto(nota, ancho, letra):
    """Alto que ocupa el texto con esa letra."""
    _, lleno = pymupdf.Story(html=_html(*nota, letra), user_css="body {margin:1px;}").place(pymupdf.Rect(0, 0, ancho, 100000))
    return pymupdf.Rect(lleno).y1


def _letra_para(nota, ancho, alto, maxima, minima):
    """La letra más grande que cabe, o None."""
    a, b = int(minima * 4), int(maxima * 4)
    if _alto(nota, ancho, a / 4) > alto:
        return None
    while a < b:
        m = (a + b + 1) // 2
        if _alto(nota, ancho, m / 4) <= alto:
            a = m
        else:
            b = m - 1
    return a / 4


def ocupado(pag, dibujos=True):
    r = pag.rect
    o = [pymupdf.Rect(i["bbox"]) for i in pag.get_image_info()] + [pymupdf.Rect(w[:4]) for w in pag.get_text("words")]
    if dibujos:      # un marco que rodea toda la hoja no cuenta
        o += [x for x in (pymupdf.Rect(d["rect"]) for d in pag.get_drawings()) if x.height < r.height * .9]
    return o


def _bajo_devolucion(pag, ocup):
    """Espacio libre debajo de la frase "NO SE ADMITE DEVOLUCIÓN"."""
    lineas = {}
    for w in pag.get_text("words"):
        lineas.setdefault(round(w[3]), []).append(w)
    hallada = None
    for y, ws in sorted(lineas.items()):
        t = sin_tildes(" ".join(w[4] for w in ws))
        if "devolucion" in t and "admite" in t:
            hallada = pymupdf.Rect(min(w[0] for w in ws), min(w[1] for w in ws), max(w[2] for w in ws), max(w[3] for w in ws))
    if not hallada:
        return None
    fin = min([o.y0 for o in ocup if o.y0 >= hallada.y1 - 1] + [pag.rect.y1 - 12])
    x = max(15, min(hallada.x0, pag.rect.width / 4))
    return pymupdf.Rect(x, hallada.y1 + 5, pag.rect.x1 - x, fin - 4)


def _mayor_hueco(pag, ocup):
    r = pag.rect
    y, mejor = r.y0 + 20, (0, 0)
    for o in sorted(ocup, key=lambda o: o.y0):
        if o.y0 - y > mejor[1] - mejor[0]:
            mejor = (y, o.y0)
        y = max(y, o.y1)
    if r.y1 - 20 - y > mejor[1] - mejor[0]:
        mejor = (y, r.y1 - 20)
    return pymupdf.Rect(r.x0 + 30, mejor[0] + 5, r.x1 - 30, mejor[1] - 5)


def lugar(doc, titulo, texto, fecha, pagina=0, obligada=False):
    """(hoja, caja) donde va la nota. hoja == len(doc) quiere decir hoja nueva al final.
    obligada=True: la persona pidió esa hoja, así que se queda ahí aunque tape algo."""
    nota = (titulo, texto, fecha)
    if pagina < len(doc):
        pag = preparar(doc[pagina])
        ocup = ocupado(pag)
        for hueco in (_bajo_devolucion(pag, ocup), _mayor_hueco(pag, ocup)):
            if not hueco or hueco.height < 20 or hueco.width < 80:
                continue
            # 1) post-it cuadrado; 2) el mismo alto pero más ancho si el mensaje es largo
            alto = min(POSTIT, hueco.height)
            ancho = min(POSTIT, hueco.width)
            while alto >= 90 and ancho <= hueco.width:
                if _letra_para(nota, ancho - 2 * MARGEN, alto - 2 * MARGEN, LETRA_POSTIT, LETRA_POSTIT):
                    return pagina, pymupdf.Rect(hueco.x0, hueco.y0, hueco.x0 + ancho, hueco.y0 + alto)
                ancho += 18
            # 3) todo el espacio, con la letra que quepa
            letra = _letra_para(nota, hueco.width - 2 * MARGEN, hueco.height - 2 * MARGEN, LETRA_MAX, LETRA_MIN)
            if letra:
                alto = _alto(nota, hueco.width - 2 * MARGEN, letra) + 2 * MARGEN + 1
                return pagina, pymupdf.Rect(hueco.x0, hueco.y0, hueco.x1, min(hueco.y1, hueco.y0 + alto))
        if obligada:
            r = pag.rect
            return pagina, pymupdf.Rect(30, r.height * .68, r.width - 30, r.height - 30)
    r = doc[-1].rect
    w, h = r.width, r.height
    letra = _letra_para(nota, w - 60 - 2 * MARGEN, h - 60 - 2 * MARGEN, LETRA_MAX, 4) or 4
    return len(doc), pymupdf.Rect(30, 30, w - 30, min(h - 30, 30 + _alto(nota, w - 60 - 2 * MARGEN, letra) + 2 * MARGEN + 1))


def poner(doc, pagina, caja, titulo, texto, fecha):
    """Dibuja la nota. Elige la letra más grande que cabe en la caja."""
    nota = (titulo, texto, fecha)
    if pagina >= len(doc):
        r = doc[-1].rect
        pag = doc.new_page(width=r.width, height=r.height)
    else:
        pag = preparar(doc[pagina])
    caja = pymupdf.Rect(caja)
    ancho, alto = caja.width - 2 * MARGEN, caja.height - 2 * MARGEN
    letra = _letra_para(nota, ancho, alto, LETRA_TOPE if alto > 0 else 4, 3)
    if not letra:
        raise ValueError("La nota no cabe en ese tamaño. Agranda el cuadro o borra un poco de texto.")
    pag.draw_rect(caja, color=(.08, .5, .25), fill=(1, .97, .78), width=1.2)
    sobra, _ = pag.insert_htmlbox(caja + (MARGEN, MARGEN, -MARGEN, -MARGEN), _html(*nota, letra), scale_low=.5)
    if sobra < 0:
        raise ValueError("La nota no cabe en ese tamaño. Agranda el cuadro o borra un poco de texto.")
    return letra


def tapa(pag, caja):
    """True si la nota tapa letras o dibujos de la factura."""
    c = pymupdf.Rect(caja)
    return any((x := o & c).is_valid and x.width > 1.5 and x.height > 1.5 for o in ocupado(pag, False))


def nombre_libre(ruta):
    b = os.path.splitext(ruta)[0] + " - CON NOTA"
    salida, n = b + ".pdf", 2
    while os.path.exists(salida):
        salida = f"{b} ({n}).pdf"
        n += 1
    return salida


def pegar(ruta, titulo, texto, fecha, salida=None, sitio=None):
    """Hace todo de una vez. sitio = (hoja, caja) o None para el lugar normal. Devuelve (archivo, hoja)."""
    doc = abrir(ruta)
    hoja, caja = sitio or lugar(doc, titulo, texto, fecha)
    poner(doc, hoja, caja, titulo, texto, fecha)
    salida = salida or nombre_libre(ruta)
    doc.save(salida, garbage=3, deflate=True)
    doc.close()
    return salida, hoja
