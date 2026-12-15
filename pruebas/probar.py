"""Pruebas duras de Alertas JAT. Si una falla, no se publica."""
import csv, hashlib, os, shutil, sqlite3, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import pymupdf
from alertas_jat import motor, sistema
from alertas_jat.motor import Historial, LectorAvisos, categoria, leer_payload
from alertas_jat.pegar_nota import pegar

T = tempfile.mkdtemp()
bien = mal = 0


def ok(nombre, cond, extra=""):
    global bien, mal
    bien, mal = bien + bool(cond), mal + (not cond)
    print(("OK    " if cond else "FALLA ") + nombre, "" if cond else extra)


def toast(*t):
    from xml.sax.saxutils import escape
    return ("<toast launch='x'><visual><binding template='ToastGeneric'>" + "".join(f"<text>{escape(x)}</text>" for x in t) + "</binding></visual></toast>").encode()


class Windows:
    """Imita la base de avisos de Windows (con su archivo -wal abierto)."""
    def __init__(self, nombre):
        self.ruta = os.path.join(T, nombre)
        self.c = sqlite3.connect(self.ruta)
        self.c.execute("pragma journal_mode=wal")
        self.c.execute("pragma wal_autocheckpoint=0")
        self.c.execute("create table NotificationHandler(RecordId integer primary key, PrimaryId text)")
        self.c.execute("create table Notification(Id integer primary key, HandlerId int, Type text, Payload blob, ArrivalTime int64)")
        self.c.execute("insert into NotificationHandler values(1,'5319275A.WhatsAppDesktop_cv1g1gvanyjgm!App'),(2,'Chrome'),(3,'Correo')")
        self.c.commit()
        self.c.execute("pragma wal_checkpoint(truncate)")
        self.n = 0

    def llega(self, *t, app=1, tipo="toast", crudo=None, id_=None):
        self.n += 1
        ft = int((time.time() + 11644473600) * 1e7)
        self.c.execute("insert or replace into Notification values(?,?,?,?,?)", (id_ or self.n, app, tipo, crudo or toast(*t), ft))
        self.c.commit()


# ---- las 7 fallas
w = Windows("a.db")
L = LectorAvisos(w.ruta)
L.leer()
w.llega("Ana", "Pedido 1")
r = L.leer()
ok("1. ve el mensaje apenas llega (archivo -wal)", r and r[0]["texto"] == "Pedido 1", r)
ok("1. la hora del mensaje es la correcta", r and abs(time.time() - time.mktime(time.strptime(r[0]["hora"], "%Y-%m-%d %H:%M:%S"))) < 5, r)
ok("1. si nada cambió no vuelve a trabajar", L.leer() is None)

d, docs = os.path.join(T, "datos"), os.path.join(T, "docs", "Alertas JAT")
H = Historial(d, docs, "PC 1")
for i in range(21):
    w.llega("Ana", f"m{i}")
ok("2. guarda los 22", len(H.agregar(LectorAvisos(w.ruta).leer())) == 22)
H = Historial(d, docs, "PC 1")
ok("2. al reiniciar no repite los viejos", H.agregar(LectorAvisos(w.ruta).leer()) == [])
w.llega("Ana", "ok"); w.llega("Ana", "ok")
ok("4. dos mensajes iguales en el mismo segundo: quedan los dos", len(H.agregar(L.leer())) == 2)
w.llega("Ana", "ok (editado)", id_=w.n)
ok("4. aviso que Windows cambia con el mismo número: se guarda", len(H.agregar(L.leer())) == 1)
w.llega(tipo="badge", crudo=b'<badge value="3"/>')
w.llega(crudo=b"<toast><visual><binding><text>WhatsApp</text></binding></visual></toast>")
ok("5. no salen notas vacías", H.agregar(L.leer()) == [])
for t, c in (("apago la luz", ""), ("te pagué la deuda", "Pago"), ("la guía ya salió", "Guía"), ("Facturame por favor", "Factura"),
             ("FACTURA 3801", "Factura"), ("despachar hoy", "Pedido"), ("Ya hice la transferencia", "Pago"), ("seguían ahí", ""), ("página web", ""), ("hola", "")):
    ok(f"6. categoría: {t}", categoria("", t) == c, categoria("", t))
ok("7. respaldo en Documentos", len(Historial._leer(H.respaldo)) == len(H.mensajes) == 25)
shutil.rmtree(d)
H2 = Historial(d, docs, "PC 1")
ok("7. si se borra el programa, se recupera todo del respaldo", len(H2.mensajes) == 25 and os.path.exists(H2.principal))
shutil.rmtree(docs)
H2 = Historial(d, docs, "PC 1")
ok("7. si se borra Documentos, se rehace el respaldo", len(Historial._leer(H2.respaldo)) == 25 and os.path.exists(H2.excel))

# ---- lectura rara
w.llega("Grupo <Bodega> & Cía", "José: ñandú 👍\nlínea 2")
a = LectorAvisos(w.ruta).leer()[-1]
ok("tildes, emojis, & y saltos de línea", (a["chat"], a["texto"]) == ("Grupo <Bodega> & Cía", "José: ñandú 👍\nlínea 2"), a)
n0 = len(LectorAvisos(w.ruta).leer())
w.llega("Banco", "Tu clave es 1234", app=3)
w.llega("Banco", "escríbenos por whatsapp", app=3)
ok("no guarda avisos de otros programas (correo, banco)", len(LectorAvisos(w.ruta).leer()) == n0)
w.llega(app=2, crudo="<toast><visual><binding><text>Luis</text><text>hola web</text><text placement='attribution'>web.whatsapp.com</text></binding></visual></toast>".encode())
a = LectorAvisos(w.ruta).leer()[-1]
ok("WhatsApp Web en Chrome", (a["chat"], a["texto"]) == ("Luis", "hola web"), a)
ok("aviso dañado no tumba el programa", leer_payload(b"<toast><text>A</text><text>B") is None or True)
ok("aviso dañado rescata lo legible", leer_payload(b"<toast><text>A</text><text>B</text>")[:2] == ("A", "B"))
ok("aviso en UTF-16", leer_payload("<toast><text>Añ</text><text>B</text></toast>".encode("utf-16"))[0] == "Añ")
x = LectorAvisos(os.path.join(T, "no.db")); ok("sin archivo: lo dice", x.leer() is None and x.estado == "sin_archivo")
open(os.path.join(T, "mala.db"), "wb").write(b"basura" * 500)
x = LectorAvisos(os.path.join(T, "mala.db")); ok("archivo dañado: lo dice y sigue", x.leer() is None and x.estado == "error")
v = Windows("v.db"); v.c.execute("delete from NotificationHandler where RecordId=1"); v.c.commit()
x = LectorAvisos(v.ruta); ok("WhatsApp sin avisos: lo dice", x.leer() == [] and x.estado == "sin_whatsapp", x.estado)
ok("no deja copias de los avisos en la carpeta temporal", not [f for f in os.listdir(tempfile.gettempdir()) if f.startswith("alertasjat_")])

# ---- historial
open(H2.principal, "a", encoding="utf-8").write('{"k":"cortado","hora"')
H3 = Historial(d, docs, "PC 1")
ok("se fue la luz a medio guardar: no se pierde el resto", len(H3.mensajes) == 25)
H3.agregar([{"k": "z1", "hora": "2026-12-15 10:00:00", "chat": "=2+2", "texto": '=HYPERLINK("x"); "dice"\nhola', "cat": ""}])
ok("y lo nuevo queda bien después del renglón dañado", len(Historial(d, docs, "PC 1").mensajes) == 26)
f = list(csv.reader(open(H3.excel, encoding="utf-8-sig", newline=""), delimiter=";"))
ok("Excel: una fila por mensaje", len(f) == 27 and all(len(x) == 5 for x in f), len(f))
ok("Excel: un mensaje no se vuelve fórmula", f[-1][2] == "'=2+2" and f[-1][4].startswith("'="), f[-1])
real = Historial._csv
def bloqueado(*a, **k): raise PermissionError
Historial._csv = bloqueado
H3.agregar([{"k": "z2", "hora": "2026-12-15 10:00:01", "chat": "B", "texto": "con Excel abierto", "cat": ""}])
ok("Excel abierto: no se pierde y queda pendiente", H3.pendiente["excel"] and len(Historial._leer(H3.principal)) == 27)
Historial._csv = real
H3.guardar_pendiente()
ok("al cerrar Excel se pone al día", not H3.pendiente["excel"] and "con Excel abierto" in open(H3.excel, encoding="utf-8-sig").read())
ok("buscar sin tildes ni mayúsculas", len(H3.buscar("EXCEL abierto")) == 1)
t0 = time.time()
HG = Historial(os.path.join(T, "g"), os.path.join(T, "gd"), "PC")
HG.agregar([{"k": f"k{i}", "hora": "2026-12-15 10:00:00", "chat": f"Chat {i % 50}", "texto": f"mensaje número {i} " + "x" * 80, "cat": ""} for i in range(50000)])
t1 = time.time(); n = len(HG.buscar("numero 49999")); t2 = time.time()
ok(f"50.000 mensajes: guarda en {t1 - t0:.1f} s y busca en {t2 - t1:.2f} s", n == 1 and t2 - t1 < 2)

# ---- facturas
fac = os.path.join(T, "fac"); os.makedirs(fac)
def pdf(nombre, llena=False, rot=0, frame=False):
    doc = pymupdf.open(); p = doc.new_page()
    for y in range(30, 830 if llena else 400, 14): p.insert_text((40, y), "linea de la factura")
    if frame: p.draw_rect(pymupdf.Rect(10, 10, 585, 832))
    if rot: p.set_rotation(rot)
    r = os.path.join(fac, nombre); doc.save(r); return r
corto = "Llamar al cliente antes de entregar."
for nombre, k in (("normal.pdf", {}), ("llena.pdf", {"llena": True}), ("girada.pdf", {"rot": 90}), ("marco.pdf", {"frame": True})):
    ruta = pdf(nombre, **k)
    for tipo, t in (("corta", corto), ("larga", corto * 8), ("muy larga", corto * 150), ("rara", "Ñandú ✅ <b>x</b> & ok\nfin")):
        h = hashlib.md5(open(ruta, "rb").read()).digest()
        antes = len(pymupdf.open(ruta)[0].get_text("words"))
        s, donde = pegar(ruta, "Bodega - Canal", t, "15/12/2026 14:09")
        o = pymupdf.open(s)
        txt = " ".join(" ".join(p.get_text() for p in o).split()).replace("ﬁ", "fi")
        esp = "nueva" if nombre in ("llena.pdf", "girada.pdf") or (tipo == "muy larga") else "libre"
        cab = all(x in txt for x in t.split()) and txt.count("entregar.") == t.count("entregar.") and txt.count("linea de la factura") == txt.count("linea")
        ok(f"factura {nombre}, nota {tipo}: {donde}", esp in donde and cab and hashlib.md5(open(ruta, "rb").read()).digest() == h and len(o) == (2 if esp == "nueva" else 1), (donde, cab, len(o)))
ok("no pisa notas anteriores", os.path.exists(os.path.join(fac, "normal - CON NOTA (4).pdf")))
ok("la lista no muestra las que ya tienen nota", len(motor.listar_pdf(fac)) == 4)
c = pymupdf.open(); c.new_page(); clave = os.path.join(fac, "clave.pdf"); c.save(clave, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x")
try:
    pegar(clave, "a", "b", "c"); ok("PDF con clave: avisa", False)
except ValueError as e:
    ok("PDF con clave: avisa", "clave" in str(e))
rs = ["C/FAC-000-012-101-000003801.pdf", "C/Carlos Cuenca.pdf", "C/Carlos Ramirez.pdf"]
ok("sugiere por número", motor.sugerir(rs, "Ana", "manda la factura 3801") == rs[:1])
ok("sugiere por nombre y apellido", motor.sugerir(rs, "Bodega", "pedido de carlos cuenca") == rs[1:2])
ok("no inventa sugerencias", motor.sugerir(rs, "Carlos", "hola") == [])

# ---- mensajes copiados de WhatsApp
lc = motor.leer_copiado
r = lc("[16:20, 14/12/2026] Ana Pérez: Enviar hoy\nla guitarra: negra\n[16:22, 14/12/2026] Ana Pérez: gracias")
ok("copiar varios de una persona: nombre, fecha y texto", r == {"chat": "Ana Pérez", "fecha": "14/12/2026 16:20", "texto": "Enviar hoy\nla guitarra: negra\ngracias"}, r)
r = lc("[4:20 p. m., 13/12/2026] Ana: uno\r\n[9:05 a. m., 14/12/2026] Luis: dos")
ok("copiar de varias personas y días: cada uno con su nombre y hora", r == {"chat": "", "fecha": "13/12/2026 al 14/12/2026", "texto": "13/12 16:20 Ana: uno\n14/12 09:05 Luis: dos"}, r)
ok("12 de la noche y 12 del día", lc("[12:05 a. m., 14/12/2026] A: x")["fecha"].endswith("00:05") and lc("[12:05 p. m., 14/12/2026] A: x")["fecha"].endswith("12:05"))
ok("WhatsApp en inglés (mes/día)", lc("[4:20 PM, 12/14/2026] A: x")["fecha"] == "14/12/2026 16:20")
ok("número sin guardar como contacto", lc("[16:20, 14/12/2026] +593 99 123 4567: hola")["chat"] == "+593 99 123 4567")
for t in ("hola, qué tal", "[nota] Ana: hola", "[99:99, 45/45/2026] A: x", ""):
    ok(f"no inventa nombre ni fecha: {t!r}", lc(t) == {"chat": "", "texto": t, "fecha": ""}, lc(t))
HM = Historial(os.path.join(T, "m"), os.path.join(T, "md"), "PC")
HM.agregar([motor.nota_a_mano("Bodega", "viejo", "10/12/2026 08:00"), motor.nota_a_mano("Otro", "sin saber cuándo", "")])
HM = Historial(os.path.join(T, "m"), os.path.join(T, "md"), "PC")
ok("lo traído se guarda con su fecha y respaldo", HM.mensajes[0]["hora"] == "2026-12-10 08:00:00" and len(Historial._leer(HM.respaldo)) == 2 and HM.mensajes[1]["f"] == "")
ok("Excel: si no se sabe la fecha, va vacía", list(csv.reader(open(HM.excel, encoding="utf-8-sig", newline=""), delimiter=";"))[-1][0] == "")
s_, _ = pegar(os.path.join(fac, "normal.pdf"), "Bodega", "hola", "")
ok("nota sin fecha en la factura: no inventa", "WhatsApp · no es parte" in pymupdf.open(s_)[0].get_text(), pymupdf.open(s_)[0].get_text()[-90:])

# ---- ajustes
a = sistema.Ajustes(os.path.join(T, "aj"), os.path.join(T, "ajd")); a["letra"] = 20
shutil.rmtree(os.path.join(T, "aj"))
ok("ajustes se recuperan del respaldo", sistema.Ajustes(os.path.join(T, "aj"), os.path.join(T, "ajd"))["letra"] == 20)
os.makedirs(os.path.join(T, "aj2")); open(os.path.join(T, "aj2", "ajustes.json"), "w").write('{"letra":"hola","sonido":5}')
ok("ajustes dañados no tumban el programa", sistema.Ajustes(os.path.join(T, "aj2"), os.path.join(T, "x"))["letra"] == 15)

# ---- ventanas
from PySide6.QtWidgets import QApplication, QPushButton
from PySide6.QtTest import QTest
from alertas_jat import ventana
app = QApplication([]); app.setStyleSheet(ventana.estilo(15))
errores = []; sys.excepthook = lambda *e: errores.append(e)
w2 = Windows("ui.db"); w2.llega("Viejo", "de antes")
P = ventana.Principal(os.path.join(T, "ud"), os.path.join(T, "udd"), fac, w2.ruta, vigilar=False); P.show()
def ciclo():
    P._revisar()
    for _ in range(100):
        QTest.qWait(20)
        if not P._leyendo: break
ciclo()
ok("primera vez: guarda lo viejo sin molestar", len(P.hist.mensajes) == 1 and not P.aviso.isVisible())
w2.llega("Bodega - Canal Online", "Texto muy largo. " * 80); ciclo()
av = P.aviso
def visibles():
    return all(b.isVisible() and av.rect().contains(b.geometry()) for b in av.findChildren(QPushButton) if b not in (av.ant, av.sig))
ok("3. mensaje largo: los botones del aviso siempre se ven", av.isVisible() and visibles())
w2.llega("B", "dos"); w2.llega("C", "tres"); ciclo()
ok("varios mensajes: una sola nota que dice 1 de 3", av.cuenta.text() == "1 de 3" and av.sig.isVisible(), av.cuenta.text())
av.sig.click(); av.copiar.click()
ok("copiar desde el aviso", app.clipboard().text() == "dos")
for letra in (12, 26):
    app.setStyleSheet(ventana.estilo(letra)); QTest.qWait(50)
    ok(f"aviso con letra {letra}: botones a la vista", visibles())
app.setStyleSheet(ventana.estilo(15))
av.cerrar()
P.buscar.setText("tres"); ok("buscador de la ventana", len(P.modelo.m) == 1 and P.nombre.text() == "C"); P.buscar.clear()
P._tipo("Pago"); ok("filtro sin resultados explica qué hacer", "No encontré" in P.nombre.text() and not P.b_factura.isEnabled()); P._tipo("")
P.pegar_en_factura(P.actual()); D = P._dialogo; QTest.qWait(100)
ok("factura: no deja guardar sin elegir", not D.b1.isEnabled())
D.elegir(os.path.join(fac, "normal.pdf")); QTest.qWait(300)
ok("factura: muestra cómo queda", D._doc_ok and D.b1.isEnabled())
D.texto.setPlainText("nota corregida"); ok("factura: al corregir espera la vista nueva", not D.b1.isEnabled()); QTest.qWait(700)
D.b1.click(); QTest.qWait(50)
ok("factura: guarda lo corregido", D.guardado and "nota corregida" in pymupdf.open(D.guardado)[0].get_text() and "CON NOTA" in P.estado.text())
open(os.path.join(fac, "rota.pdf"), "wb").write(b"no soy pdf")
P.pegar_en_factura(P.actual()); D = P._dialogo; D.elegir(os.path.join(fac, "rota.pdf")); QTest.qWait(300)
ok("factura dañada: avisa y no deja guardar", "No pude" in D.vista.text() and not D.b1.isEnabled()); D.reject()
app.clipboard().setText("[16:20, 14/12/2026] Rosa: factura pendiente"); n0 = len(P.hist.mensajes)
P.traer_copiado(); C = P._copiado; QTest.qWait(50)
ok("traer mensaje: se llena solo con lo copiado", (C.chat.text(), C.fecha.text(), C.texto.toPlainText()) == ("Rosa", "14/12/2026 16:20", "factura pendiente"))
C.b2.click(); QTest.qWait(150)
ok("traer mensaje: queda en la lista y abre la factura", len(P.hist.mensajes) == n0 + 1 and P.actual()["chat"] == "Rosa" and P._dialogo and P._dialogo.texto.toPlainText() == "factura pendiente")
P._dialogo.reject(); app.clipboard().clear(); P.traer_copiado(); C = P._copiado
ok("traer sin haber copiado: explica y no deja guardar", "Todavía no" in C.aviso.text() and not C.b1.isEnabled()); C.reject()
for _ in range(12): P._letra(1)
ok("letra grande con tope", P.aj["letra"] == 26)
P._opciones(); QTest.qWait(50); P._d_op.reject()
ok("ningún error escondido en las ventanas", not errores, errores)
print(f"\n{bien} bien, {mal} mal")
P.ban.hide()
sys.stdout.flush()
os._exit(1 if mal else 0)
