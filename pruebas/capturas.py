"""Saca imágenes de las pantallas con datos inventados. Uso: python capturas.py carpeta"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime, timedelta
import pymupdf
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from alertas_jat import ventana, motor
sal = sys.argv[1]; os.makedirs(sal, exist_ok=True)
T = tempfile.mkdtemp(); fac = os.path.join(T, "Descargas"); os.makedirs(fac)
def factura(nombre, n, cliente):
    d = pymupdf.open(); p = d.new_page()
    p.insert_text((40, 60), "EMPRESA DE EJEMPLO", fontsize=20, color=(0, .3, .6))
    p.draw_rect((320, 30, 560, 150)); p.insert_text((335, 60), "FACTURA", fontsize=16); p.insert_text((335, 85), f"No. 001-001-00000{n}", fontsize=11)
    p.draw_rect((35, 165, 560, 230)); p.insert_text((45, 190), f"Cliente: {cliente}", fontsize=12); p.insert_text((45, 212), "Fecha: 15/12/2026", fontsize=12)
    p.draw_rect((35, 245, 560, 330)); p.insert_text((45, 270), "1   Guitarra acústica de ejemplo            54.70", fontsize=12)
    p.draw_rect((380, 345, 560, 420)); p.insert_text((390, 385), "Valor total   62.91", fontsize=13); p.insert_text((35, 440), "NO SE ADMITE DEVOLUCIÓN EN FACTURAS A CONSUMIDOR FINAL", fontsize=8)
    d.save(os.path.join(fac, nombre + ".pdf"))
for i, (a, b, c) in enumerate([("FAC-001-001-000004512", 4512, "Pedro Ejemplo"), ("Maria Prueba", 4513, "Maria Prueba"), ("Luis Muestra - guitarra", 4514, "Luis Muestra"), ("Rosa Modelo", 4515, "Rosa Modelo")]):
    factura(a, b, c)
    t = datetime.now().timestamp() - 3600 * (4 - i); os.utime(os.path.join(fac, a + ".pdf"), (t, t))
app = QApplication([]); app.setStyleSheet(ventana.estilo(15)); errores = []
sys.excepthook = lambda *e: errores.append(e)
P = ventana.Principal(os.path.join(T, "d"), os.path.join(T, "Documentos", "Alertas JAT"), fac, os.path.join(T, "no.db"), vigilar=False)
ahora = datetime.now().replace(hour=14, minute=9, second=0)
ms = [("Bodega - Canal", "Ana: Por favor la factura 4512 sale hoy por Servientrega. Llamar al cliente antes de entregar. ✅", 0), ("Pedro Ejemplo", "Ya hice la transferencia, te mando el comprobante", 12),
      ("Ventas Quito", "Luis: ¿Ya salió la guía de la guitarra?", 34), ("Rosa Modelo", "Buenas tardes, quiero confirmar mi pedido de 2 parlantes", 95), ("Familia", "Mamá: ¿A qué hora vienes? 😊", 1500), ("Bodega - Canal", "José: llegó mercadería nueva", 1560)]
P.hist.agregar([{"k": str(i), "hora": (ahora - timedelta(minutes=c)).strftime("%Y-%m-%d %H:%M:%S"), "chat": a, "texto": b, "cat": motor.categoria(a, b)} for i, (a, b, c) in enumerate(ms)])
P.lector.estado = "bien"; P._estado(); P.refrescar(); P.show(); QTest.qWait(300)
P.grab().save(f"{sal}/1_principal.png")
P.aviso.recibir(P.modelo.m[:3]); QTest.qWait(200); P.aviso.grab().save(f"{sal}/2_aviso.png"); P.aviso.cerrar()
P.pegar_en_factura(P.actual()); D = P._dialogo; D.lista.setCurrentRow(0); QTest.qWait(600); D.grab().save(f"{sal}/3_factura.png"); D.sitio = (0, pymupdf.Rect(290, 470, 560, 600)); D._pintar(); QTest.qWait(200); D.grab().save(f"{sal}/7_movida.png"); D.reject()
app.clipboard().setText("[16:20, 12/12/2026] Pedro Ejemplo: Cambiar la dirección de entrega\n[16:22, 12/12/2026] Pedro Ejemplo: Es en la calle de la Muestra 123")
P.traer_copiado(); QTest.qWait(200); P._copiado.grab().save(f"{sal}/6_traer.png"); P._copiado.reject()
P._opciones(); QTest.qWait(200); P._d_op.grab().save(f"{sal}/4_opciones.png"); P._d_op.reject()
app.setStyleSheet(ventana.estilo(22)); QTest.qWait(200); P.grab().save(f"{sal}/5_letra_grande.png")
P.ban.hide(); print("errores:", errores); sys.stdout.flush(); os._exit(bool(errores))
