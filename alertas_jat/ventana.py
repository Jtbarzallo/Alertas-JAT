"""Ventanas de Alertas JAT: lista grande de mensajes, aviso emergente y pegar la nota en una factura."""
import os, socket, sys, threading, time, traceback
from datetime import date, datetime, timedelta

import pymupdf
from PySide6.QtCore import (QAbstractListModel, QModelIndex, QObject, QPointF, QRect, QRectF, QSize, QStandardPaths, Qt, QTimer, Signal)
from PySide6.QtGui import QAction, QColor, QFont, QFontMetrics, QIcon, QImage, QKeySequence, QPainter, QPainterPath, QPen, QPixmap, QShortcut
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QCheckBox, QCompleter, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListView,
                               QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea,
                               QSplitter, QStyle, QStyledItemDelegate, QSystemTrayIcon, QVBoxLayout, QWidget)

from . import motor, sistema
from . import pegar_nota as pn

VERDE, VERDE_CLARO, AZUL, FONDO, BORDE, GRIS = "#1E9E5A", "#E3F5EA", "#0E2A47", "#F4F6F8", "#C9D1DA", "#4A5563"
COLOR_TIPO = {"Factura": "#1E3A8A", "Guía": "#8A4B08", "Pago": "#14713D", "Pedido": "#7A1F6B", "Cliente": "#37474F"}
FIRMA = "JAT – Jorge Andrés Toledo · Cuenca, Ecuador · diciembre 2026"


def estilo(letra):
    return f"""
    * {{ font-family: 'Segoe UI', 'Liberation Sans'; font-size: {letra}pt; color: {AZUL}; }}
    QMainWindow, QDialog, QWidget#fondo {{ background: {FONDO}; }}
    QPushButton {{ background: white; border: 2px solid {BORDE}; border-radius: 9px; padding: 8px 14px; font-weight: bold; }}
    QPushButton:hover {{ background: {VERDE_CLARO}; border-color: {VERDE}; }}
    QPushButton:focus {{ border-color: {AZUL}; }}
    QPushButton:disabled {{ color: #8A94A0; background: #ECEFF2; }}
    QPushButton#principal {{ background: {VERDE}; border-color: {VERDE}; color: white; }}
    QPushButton#principal:hover {{ background: #178049; }}
    QPushButton#principal:disabled {{ background: #A9D5BC; border-color: #A9D5BC; }}
    QLineEdit, QPlainTextEdit {{ background: white; border: 2px solid {VERDE}; border-radius: 9px; padding: 7px; selection-background-color: {VERDE}; }}
    QListView, QListWidget, QScrollArea {{ background: white; border: 1px solid {BORDE}; border-radius: 9px; outline: 0; }}
    QListWidget::item {{ padding: 8px; border-bottom: 1px solid #E6EAEE; }}
    QListWidget::item:selected {{ background: {VERDE_CLARO}; color: {AZUL}; }}
    QLabel#nombre {{ font-size: {letra + 6}pt; font-weight: bold; }}
    QLabel#gris {{ color: {GRIS}; }}
    QLabel#paso {{ font-weight: bold; }}
    QCheckBox::indicator {{ width: 24px; height: 24px; }}
    QMenu {{ background: white; border: 1px solid {BORDE}; }} QMenu::item {{ padding: 8px 24px; }} QMenu::item:selected {{ background: {VERDE_CLARO}; }}
    """


def fecha_amable(h):
    try:
        d = datetime.strptime(h, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return h
    if d.date() == date.today():
        return "Hoy " + d.strftime("%H:%M")
    if d.date() == date.today() - timedelta(days=1):
        return "Ayer " + d.strftime("%H:%M")
    return d.strftime("%d/%m/%Y %H:%M")


def cuando(m):
    """Fecha para mostrar. En las notas agregadas a mano se muestra la que puso la persona."""
    if "f" in m:
        return m["f"] or "Sin fecha"
    return fecha_amable(m["hora"])


def fecha_nota(m):
    if "f" in m:
        return m["f"]
    h = m["hora"]
    try:
        return datetime.strptime(h, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return h


def hacer_icono(lado=256):
    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sello.png")   # 🔴 sello de cera; si falta, se dibuja el de antes
    if os.path.exists(ruta): return QPixmap(ruta).scaled(lado, lado, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    p = QPixmap(lado, lado)
    p.fill(Qt.transparent)
    q = QPainter(p)
    q.setRenderHint(QPainter.Antialiasing)
    q.scale(lado / 256, lado / 256)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor(AZUL))
    q.drawRoundedRect(8, 8, 240, 240, 52, 52)
    q.setBrush(QColor("#FFF3B0"))
    nota = QPainterPath()
    nota.addRoundedRect(QRectF(52, 48, 152, 118), 18, 18)
    cola = QPainterPath(QPointF(84, 150))
    cola.lineTo(84, 198)
    cola.lineTo(130, 160)
    q.drawPath(nota.united(cola))
    q.setPen(QPen(QColor(AZUL), 12, Qt.SolidLine, Qt.RoundCap))
    q.drawLine(78, 84, 176, 84)
    q.drawLine(78, 112, 150, 112)
    q.setPen(Qt.NoPen)
    q.setBrush(QColor(VERDE))
    q.drawEllipse(162, 132, 72, 72)
    q.setPen(QPen(Qt.white, 10, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    q.drawPolyline([QPointF(182, 169), QPointF(194, 182), QPointF(215, 155)])
    q.end()
    return p


class Olas(QWidget):
    """Firma JanOceans con olas verdes."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(64, 24)

    def paintEvent(self, _):
        q = QPainter(self)
        q.setRenderHint(QPainter.Antialiasing)
        for i, a in enumerate((255, 130)):
            c = QColor(VERDE)
            c.setAlpha(a)
            q.setPen(QPen(c, 3, Qt.SolidLine, Qt.RoundCap))
            y = 8 + i * 9
            r = QPainterPath(QPointF(3, y))
            for x in range(3, 59, 14):
                r.cubicTo(x + 4, y - 6, x + 10, y + 6, x + 14, y)
            q.drawPath(r)


def firma(letra):
    w = QWidget()
    c = QHBoxLayout(w)
    c.setContentsMargins(0, 0, 0, 0)
    c.addWidget(Olas())
    m = QLabel(f"<b><span style='color:{VERDE}'>Jan</span>Oceans</b> &nbsp;<span style='font-size:{max(9, letra - 5)}pt;color:{GRIS}'>{FIRMA}</span>")
    c.addWidget(m)
    return w


# ---------------------------------------------------------------- lista de mensajes
class Modelo(QAbstractListModel):
    def __init__(self):
        super().__init__()
        self.m = []

    def poner(self, m):
        self.beginResetModel()
        self.m = m
        self.endResetModel()

    def rowCount(self, _=QModelIndex()):
        return len(self.m)

    def data(self, i, rol=Qt.DisplayRole):
        m = self.m[i.row()]
        if rol == Qt.UserRole:
            return m
        if rol in (Qt.DisplayRole, Qt.AccessibleTextRole):
            return f"{m['chat']}: {m['texto']}"


class Pintor(QStyledItemDelegate):
    def _f(self, op):
        n = QFont(op.font)
        g = QFont(n)
        g.setBold(True)
        c = QFont(n)
        c.setPointSizeF(max(10, n.pointSizeF() - 3))
        return n, g, c

    def sizeHint(self, op, _):
        n, g, _ = self._f(op)
        return QSize(100, QFontMetrics(g).height() + QFontMetrics(n).height() + 24)

    def paint(self, q, op, i):
        m = i.data(Qt.UserRole)
        n, g, c = self._f(op)
        r = op.rect
        q.save()
        elegido = bool(op.state & QStyle.State_Selected)
        q.fillRect(r, QColor("#CDEBD8") if elegido else QColor("white"))
        if elegido:
            q.fillRect(QRect(r.left(), r.top(), 7, r.height()), QColor(VERDE))
        q.setPen(QColor("#E1E6EB"))
        q.drawLine(r.bottomLeft(), r.bottomRight())
        x, an = r.left() + 16, r.width() - 28
        fg, fn, fc = QFontMetrics(g), QFontMetrics(n), QFontMetrics(c)
        hora = cuando(m)
        ah = fc.horizontalAdvance(hora)
        y = r.top() + 10
        q.setFont(c)
        q.setPen(QColor(GRIS))
        q.drawText(QRect(x + an - ah, y, ah + 2, fg.height()), Qt.AlignVCenter, hora)
        q.setFont(g)
        q.setPen(QColor(AZUL))
        q.drawText(QRect(x, y, an - ah - 10, fg.height()), Qt.AlignVCenter, fg.elidedText(m["chat"], Qt.ElideRight, an - ah - 12))
        y += fg.height() + 3
        at = 0
        if m["cat"]:
            at = fc.horizontalAdvance(m["cat"]) + 18
            q.setRenderHint(QPainter.Antialiasing)
            q.setPen(Qt.NoPen)
            q.setBrush(QColor(COLOR_TIPO.get(m["cat"], AZUL)))
            caja = QRect(x + an - at, y + 1, at, fn.height())
            q.drawRoundedRect(caja, 8, 8)
            q.setFont(c)
            q.setPen(Qt.white)
            q.drawText(caja, Qt.AlignCenter, m["cat"])
            at += 10
        q.setFont(n)
        q.setPen(QColor("#26323F"))
        q.drawText(QRect(x, y, an - at, fn.height()), Qt.AlignVCenter, fn.elidedText(" ".join(m["texto"].split()), Qt.ElideRight, an - at))
        q.restore()


def boton(texto, al_tocar, principal=False, ayuda=""):
    b = QPushButton(texto)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda *_: al_tocar())
    if principal:
        b.setObjectName("principal")
    if ayuda:
        b.setToolTip(ayuda)
    return b


# ---------------------------------------------------------------- hoja donde se mueve la nota
class Hoja(QWidget):
    """Muestra la hoja. La nota se arrastra para moverla y se estira desde las esquinas."""
    soltada = Signal()
    AGARRE = 15          # mitad del cuadro verde de la esquina, en píxeles de pantalla

    def __init__(self):
        super().__init__()
        self.fondo = self.nota = None
        self.ancho = self.alto = 1.0      # tamaño de la hoja en puntos
        self.caja = QRectF()
        self._modo = None
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.ClickFocus)

    def poner(self, fondo, ancho, alto):
        self.fondo, self.ancho, self.alto = fondo, ancho, alto
        self.acomodar(self._w if hasattr(self, "_w") else 500)

    def acomodar(self, w):
        self._w = max(200, int(w))
        self.setFixedSize(self._w, int(self._w * self.alto / self.ancho))
        self.update()

    def esc(self):
        return self.width() / self.ancho

    def _pant(self):
        e = self.esc()
        return QRectF(self.caja.x() * e, self.caja.y() * e, self.caja.width() * e, self.caja.height() * e)

    def paintEvent(self, _):
        q = QPainter(self)
        q.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        q.fillRect(self.rect(), Qt.white)
        if self.fondo:
            q.drawPixmap(QRectF(self.rect()), self.fondo, QRectF(self.fondo.rect()))
        if self.caja.isEmpty():
            return
        r = self._pant()
        if self.nota:
            q.setOpacity(.8 if self._modo else 1)
            q.drawPixmap(r, self.nota, QRectF(self.nota.rect()))
            q.setOpacity(1)
        q.setPen(QPen(QColor(VERDE), 3, Qt.DashLine))
        q.drawRect(r)
        q.setPen(QPen(Qt.white, 2))
        q.setBrush(QColor(VERDE))
        a = self.AGARRE - 4
        for p in (r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight()):
            q.drawRoundedRect(QRectF(p.x() - a, p.y() - a, 2 * a, 2 * a), 5, 5)

    def _que(self, p):
        """Qué hay bajo el ratón: una esquina ("si", "sd", "ii", "id"), "mover" o None."""
        if self.caja.isEmpty():
            return None
        r, a = self._pant(), self.AGARRE
        for n, c in (("id", r.bottomRight()), ("ii", r.bottomLeft()), ("sd", r.topRight()), ("si", r.topLeft())):
            if abs(p.x() - c.x()) <= a and abs(p.y() - c.y()) <= a:
                return n
        return "mover" if r.contains(p) else None

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._modo = self._que(e.position())
            self._ini, self._antes = e.position(), QRectF(self.caja)
            if self._modo == "mover":
                self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if not self._modo:
            q = self._que(e.position())
            self.setCursor({None: Qt.ArrowCursor, "mover": Qt.OpenHandCursor, "si": Qt.SizeFDiagCursor, "id": Qt.SizeFDiagCursor}.get(q, Qt.SizeBDiagCursor))
            return
        d = (e.position() - self._ini) / self.esc()
        self._aplicar(self._modo, d.x(), d.y())

    def _aplicar(self, modo, dx, dy):
        r = QRectF(self._antes)
        if modo == "mover":
            r.moveTo(min(max(0, r.x() + dx), self.ancho - r.width()), min(max(0, r.y() + dy), self.alto - r.height()))
        else:
            if modo[1] == "d":
                r.setRight(min(self.ancho, max(r.left() + 90, r.right() + dx)))
            else:
                r.setLeft(max(0, min(r.right() - 90, r.left() + dx)))
            if modo[0] == "i":
                r.setBottom(min(self.alto, max(r.top() + 35, r.bottom() + dy)))
            else:
                r.setTop(max(0, min(r.bottom() - 35, r.top() + dy)))
        self.caja = r
        self.update()

    def mouseReleaseEvent(self, e):
        if self._modo:
            cambio = self.caja != self._antes
            self._modo = None
            self.setCursor(Qt.OpenHandCursor)
            self.update()
            if cambio:
                self.soltada.emit()

    def keyPressEvent(self, e):
        d = {Qt.Key_Left: (-4, 0), Qt.Key_Right: (4, 0), Qt.Key_Up: (0, -4), Qt.Key_Down: (0, 4)}.get(e.key())
        if d and not self.caja.isEmpty():
            self._antes = QRectF(self.caja)
            self._aplicar("mover", *d)
            self.soltada.emit()
        else:
            super().keyPressEvent(e)


# ---------------------------------------------------------------- pegar en factura
class VentanaFactura(QDialog):
    def __init__(self, mensaje, ajustes, descargas, padre=None):
        super().__init__(padre)
        self.m, self.aj = mensaje, ajustes
        self.guardado = None
        self._doc_ok = False
        self.sitio = None            # (hoja, caja) elegido a mano; None = lugar normal
        self._abierta = None
        self.carpeta = ajustes["carpeta_facturas"] if os.path.isdir(ajustes["carpeta_facturas"]) else descargas
        self.setWindowTitle("Pegar la nota en una factura")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.resize(1180, 760)
        todo = QHBoxLayout(self)
        izq = QVBoxLayout()
        todo.addLayout(izq, 5)
        izq.addWidget(self._paso("1. Elige la factura"))
        f = QHBoxLayout()
        self.buscar = QLineEdit(placeholderText="🔍 Nombre o número…", clearButtonEnabled=True)
        self.buscar.textChanged.connect(self._llenar)
        f.addWidget(self.buscar, 1)
        f.addWidget(boton("📁 Otra carpeta", self._otra))
        izq.addLayout(f)
        self.lista = QListWidget()
        self.lista.setWordWrap(True)
        self.lista.currentItemChanged.connect(lambda *_: self._pronto(0))
        izq.addWidget(self.lista, 3)
        self.donde = QLabel(objectName="gris", wordWrap=True)
        izq.addWidget(self.donde)
        izq.addWidget(self._paso("2. Revisa la nota (puedes corregirla)"))
        self.texto = QPlainTextEdit(mensaje["texto"])
        self.texto.textChanged.connect(lambda: self._pronto(450))
        izq.addWidget(self.texto, 2)

        der = QVBoxLayout()
        todo.addLayout(der, 6)
        der.addWidget(self._paso("3. Mueve la nota a donde quieras"))
        der.addWidget(QLabel("Arrástrala con el ratón. Estírala desde los cuadros verdes: la letra crece o se achica sola.", objectName="gris", wordWrap=True))
        barra = QHBoxLayout()
        self.b_lugar = boton("↺ Volver a su lugar", self._a_su_lugar, ayuda="Debajo de «No se admite devolución»")
        self.ant, self.sig = boton("◀", lambda: self._cambiar_hoja(-1), ayuda="Hoja anterior"), boton("▶", lambda: self._cambiar_hoja(1), ayuda="Hoja siguiente")
        self.n_hoja = QLabel("", objectName="gris")
        barra.addWidget(self.b_lugar)
        barra.addStretch()
        for x in (self.ant, self.n_hoja, self.sig):
            barra.addWidget(x)
        der.addLayout(barra)
        self.vista = QLabel("", alignment=Qt.AlignCenter, objectName="gris", wordWrap=True)
        self.hoja = Hoja()
        self.hoja.soltada.connect(self._movida)
        self.zona = QScrollArea(widgetResizable=False, horizontalScrollBarPolicy=Qt.ScrollBarAlwaysOff, verticalScrollBarPolicy=Qt.ScrollBarAlwaysOn)
        self.zona.setWidget(self.hoja)
        der.addWidget(self.vista, 1)
        der.addWidget(self.zona, 1)
        self.info = QLabel("Tu factura original no se cambia.", objectName="gris", wordWrap=True)
        der.addWidget(self.info)
        b = QHBoxLayout()
        self.b1 = boton("💾 Guardar", lambda: self._guardar(False))
        self.b2 = boton("🖨 Guardar y abrir para imprimir", lambda: self._guardar(True), True)
        b.addWidget(boton("Cancelar", self.reject))
        b.addStretch()
        b.addWidget(self.b1)
        b.addWidget(self.b2)
        der.addLayout(b)
        for x in self.findChildren(QPushButton):
            x.setAutoDefault(False)
        self.reloj = QTimer(self, singleShot=True)
        self.reloj.timeout.connect(self._pintar)
        self._mensaje("Elige una factura de la lista\npara ver cómo queda.")
        self._leer_carpeta()

    def _paso(self, t):
        return QLabel(t, objectName="paso")

    def _pronto(self, ms):
        self._doc_ok = False
        self.b1.setEnabled(False)
        self.b2.setEnabled(False)
        self.reloj.start(ms)

    def _leer_carpeta(self):
        self.rutas = motor.listar_pdf(self.carpeta)
        self.sug = motor.sugerir(self.rutas, self.m["chat"], self.m["texto"])
        self.donde.setText(f"{len(self.rutas)} PDF en {self.carpeta}. Primero las más nuevas.")
        self._llenar()

    def _llenar(self):
        pal = motor.sin_tildes(self.buscar.text()).split()
        self.lista.clear()
        orden = self.sug + [r for r in self.rutas if r not in self.sug]
        n = 0
        for r in orden:
            nombre = os.path.splitext(os.path.basename(r))[0]
            if all(p in motor.sin_tildes(nombre) for p in pal):
                try:
                    f = datetime.fromtimestamp(os.path.getmtime(r)).strftime("%Y-%m-%d %H:%M:%S")
                except OSError:
                    continue
                it = QListWidgetItem(("⭐ Parece ser esta: " if r in self.sug else "") + f"{nombre}\n{fecha_amable(f)}")
                it.setData(Qt.UserRole, r)
                self.lista.addItem(it)
                n += 1
                if n >= 200:
                    break
        if not n:
            it = QListWidgetItem("No encontré ninguna. Prueba otra palabra o toca «Otra carpeta».")
            it.setFlags(Qt.NoItemFlags)
            self.lista.addItem(it)
        self._pronto(0)

    def _otra(self):
        c = QFileDialog.getExistingDirectory(self, "¿En qué carpeta están las facturas?", self.carpeta)
        if c:
            self.carpeta = c
            self.aj["carpeta_facturas"] = c
            self._leer_carpeta()

    def elegir(self, ruta):
        for i in range(self.lista.count()):
            if self.lista.item(i).data(Qt.UserRole) == ruta:
                self.lista.setCurrentRow(i)

    def _ruta(self):
        it = self.lista.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _nota(self):
        return self.m["chat"], self.texto.toPlainText().strip(), fecha_nota(self.m)

    def _a_su_lugar(self):
        self.sitio = None
        self._pintar()

    def _cambiar_hoja(self, d):
        self.sitio = self._hoja + d       # solo la hoja: la caja se busca al pintar
        self._pintar()

    def _movida(self):
        c = self.hoja.caja
        self.sitio = (self._hoja, pymupdf.Rect(c.left(), c.top(), c.right(), c.bottom()))
        self._pintar(mirar=False)

    def _mensaje(self, t):
        self.vista.setText(t)
        self.vista.setVisible(bool(t))
        self.zona.setVisible(not t)
        for x in (self.b_lugar, self.ant, self.sig, self.n_hoja):
            x.setVisible(not t)

    @staticmethod
    def _foto(pag, dpi, clip=None):
        p = pag.get_pixmap(dpi=dpi, alpha=False, clip=clip)
        return QPixmap.fromImage(QImage(p.samples, p.width, p.height, p.stride, QImage.Format_RGB888).copy())

    def _pintar(self, mirar=True):
        self._doc_ok = False
        self.b1.setEnabled(False)
        self.b2.setEnabled(False)
        ruta = self._ruta()
        if not ruta:
            self._mensaje("Elige una factura de la lista\npara ver cómo queda.")
            return
        if ruta != self._abierta:            # otra factura: se empieza en el lugar normal
            self._abierta, self.sitio = ruta, None
        if not self.texto.toPlainText().strip():
            self._mensaje("La nota está vacía. Escribe algo en el paso 2.")
            return
        nota = self._nota()
        doc = None
        try:
            doc = pn.abrir(ruta)
            total = len(doc)
            if isinstance(self.sitio, int):
                self.sitio = pn.lugar(doc, *nota, pagina=self.sitio, obligada=True)
            self._hoja, caja = self.sitio or pn.lugar(doc, *nota)
            nueva = self._hoja >= total
            if nueva:
                fondo, r = None, doc[-1].rect
                w, h, tapa = r.width, r.height, False
            else:
                pag = pn.preparar(doc[self._hoja])
                fondo, w, h, tapa = self._foto(pag, 130), pag.rect.width, pag.rect.height, pn.tapa(pag, caja)
            self.hoja.poner(fondo, w, h)
            self.hoja.caja = QRectF(caja.x0, caja.y0, caja.width, caja.height)
            self.hoja.nota = None
            self._mensaje("")
            self.n_hoja.setText("Hoja nueva" if nueva else f"Hoja {self._hoja + 1} de {total}")
            for x in (self.ant, self.sig, self.n_hoja):
                x.setVisible(total > 1 or nueva)
            self.ant.setEnabled(self._hoja > 0)
            self.sig.setEnabled(self._hoja < total - 1)
            self.b_lugar.setEnabled(self.sitio is not None)
            try:
                letra = pn.poner(doc, self._hoja, caja, *nota)
            except ValueError as e:
                self._aviso(str(e), True)
                return
            self.hoja.nota = self._foto(doc[self._hoja], 130, caja)
            self._sitio_final = (self._hoja, caja)
            self._doc_ok = True
            self.b1.setEnabled(True)
            self.b2.setEnabled(True)
            if tapa:
                self._aviso("⚠ La nota está tapando parte de la factura. Muévela o achícala un poco.", True)
            elif nueva:
                self._aviso("La nota es muy larga y no cabe en la primera hoja, así que va en una hoja nueva.", False)
            elif letra < 8:
                self._aviso("La letra quedó chica para que quepa. Puedes estirar la nota o borrar texto en el paso 2.", True)
            else:
                self._aviso("Tu factura original no se cambia: se crea una copia «CON NOTA».", False)
        except Exception as e:
            self._mensaje("No pude usar este PDF.\n" + (str(e) if isinstance(e, ValueError) else "Puede estar dañado. Prueba con otro."))
        finally:
            if doc:
                doc.close()
            self.hoja.update()
        if mirar:
            QTimer.singleShot(0, self._mirar_nota)

    def _aviso(self, t, fuerte):
        self.info.setText(t)
        self.info.setStyleSheet("color: #B3261E; font-weight: bold;" if fuerte else "")

    def _mirar_nota(self):
        self._ajustar()
        r = self.hoja._pant()
        self.zona.verticalScrollBar().setValue(int(r.center().y() - self.zona.viewport().height() / 2))

    def _ajustar(self):
        self.hoja.acomodar(self.zona.viewport().width())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self._ajustar)

    def _guardar(self, abrir):
        if not self._doc_ok:
            return
        try:
            destino, _ = pn.pegar(self._ruta(), *self._nota(), sitio=self._sitio_final)
        except Exception as e:
            QMessageBox.warning(self, "No se pudo guardar", f"No pude guardar la factura con la nota.\n\n{e}")
            return
        self.guardado = destino
        if abrir:
            try:
                sistema.abrir(destino)
            except OSError as e:
                QMessageBox.warning(self, "Se guardó, pero no se pudo abrir", f"La factura está en:\n{destino}\n\n{e}")
        self.accept()


# ---------------------------------------------------------------- mensaje viejo o de otro chat
class VentanaCopiado(QDialog):
    """Trae un mensaje de cualquier día o chat: se copia en WhatsApp y se pega aquí."""

    def __init__(self, chats, padre=None):
        super().__init__(padre)
        self.resultado, self.a_factura = None, False
        self.setWindowTitle("Traer mensaje copiado de WhatsApp")
        self.resize(760, 640)
        v = QVBoxLayout(self)
        v.setSpacing(9)
        v.addWidget(QLabel("1. En WhatsApp copia el mensaje", objectName="paso"))
        v.addWidget(QLabel("Uno solo: clic derecho en el mensaje › Copiar.\nVarios: clic derecho › Seleccionar, marca los que quieras y toca Copiar.", objectName="gris", wordWrap=True))
        f = QHBoxLayout()
        f.addWidget(QLabel("2. Revisa el mensaje", objectName="paso"), 1)
        f.addWidget(boton("📋 Pegar aquí", self.traer))
        v.addLayout(f)
        self.texto = QPlainTextEdit(placeholderText="Aquí sale el mensaje que copiaste.")
        v.addWidget(self.texto, 1)
        v.addWidget(QLabel("3. ¿De quién o de qué chat es?", objectName="paso"))
        self.chat = QLineEdit(placeholderText="Por ejemplo: Bodega")
        c = QCompleter(chats, self)
        c.setCaseSensitivity(Qt.CaseInsensitive)
        c.setFilterMode(Qt.MatchContains)
        self.chat.setCompleter(c)
        v.addWidget(self.chat)
        v.addWidget(QLabel("4. Fecha del mensaje (si no la sabes, déjala vacía)", objectName="paso"))
        self.fecha = QLineEdit(placeholderText="Por ejemplo: 14/12/2026 16:20")
        v.addWidget(self.fecha)
        self.aviso = QLabel("", objectName="gris", wordWrap=True)
        v.addWidget(self.aviso)
        b = QHBoxLayout()
        b.addWidget(boton("Cancelar", self.reject))
        b.addStretch()
        self.b1 = boton("💾 Guardar en la lista", lambda: self._listo(False))
        self.b2 = boton("📎 Pegar en factura", lambda: self._listo(True), True)
        b.addWidget(self.b1)
        b.addWidget(self.b2)
        v.addLayout(b)
        for x in self.findChildren(QPushButton):
            x.setAutoDefault(False)
        self.texto.textChanged.connect(self._revisar)
        self.traer()
        self._revisar()

    def traer(self):
        t = QApplication.clipboard().text()
        if not t.strip():
            self.aviso.setText("Todavía no has copiado nada. Copia el mensaje en WhatsApp y toca «Pegar aquí».")
            return
        r = motor.leer_copiado(t[:20000])
        self.texto.setPlainText(r["texto"])
        self.chat.setText(r["chat"])
        self.fecha.setText(r["fecha"])
        self.aviso.setText("Puse el nombre y la fecha que traía el mensaje." if r["chat"] and r["fecha"] else
                           "Son mensajes de varias personas: escribe el nombre del chat." if r["fecha"] else
                           "WhatsApp no dice el nombre ni la fecha cuando copias un solo mensaje: escríbelos tú.")

    def _revisar(self):
        for b in (self.b1, self.b2):
            b.setEnabled(bool(self.texto.toPlainText().strip()))

    def _listo(self, factura):
        self.resultado = motor.nota_a_mano(self.chat.text(), self.texto.toPlainText(), self.fecha.text())
        self.a_factura = factura
        self.accept()


# ---------------------------------------------------------------- aviso emergente
class Aviso(QWidget):
    """Una sola nota abajo a la derecha. Si llegan varios mensajes se pasan con ◀ ▶ (antes salía una ventana por cada uno)."""
    pegar = Signal(dict)
    ver = Signal(dict)

    def __init__(self):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setObjectName("aviso")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setStyleSheet("#aviso { background: #FFF7C7; border: 3px solid %s; } QScrollArea, #dentro { background: #FFF7C7; border: 0; }" % VERDE)
        self.cola, self.i = [], 0
        self.setFixedSize(520, 330)
        v = QVBoxLayout(self)
        v.setContentsMargins(14, 10, 14, 12)
        arriba = QHBoxLayout()
        self.cuenta = QLabel(objectName="gris")
        self.ant, self.sig = boton("◀", lambda: self._mover(-1)), boton("▶", lambda: self._mover(1))
        arriba.addWidget(self.ant)
        arriba.addWidget(self.cuenta)
        arriba.addWidget(self.sig)
        arriba.addStretch()
        arriba.addWidget(boton("✕ Cerrar", self.cerrar))
        v.addLayout(arriba)
        self.nombre = QLabel(objectName="nombre")
        self.nombre.setTextFormat(Qt.PlainText)
        v.addWidget(self.nombre)
        self.texto = QLabel(wordWrap=True, alignment=Qt.AlignTop | Qt.AlignLeft, objectName="dentro")
        self.texto.setTextFormat(Qt.PlainText)
        z = QScrollArea(widgetResizable=True)
        z.setWidget(self.texto)
        v.addWidget(z, 1)            # solo el texto se encoge: los botones siempre se ven
        b = QHBoxLayout()
        self.copiar = boton("📋 Copiar", self._copiar)
        b.addWidget(self.copiar)
        b.addWidget(boton("📎 Factura", lambda: self._emitir(self.pegar), True, "Pegar esta nota en una factura PDF"))
        b.addWidget(boton("📖 Ver", lambda: self._emitir(self.ver), ayuda="Abrir Alertas JAT"))
        v.addLayout(b)
        self._xy = None

    def recibir(self, nuevos):
        if not self.isVisible():
            self.cola = []
        primero = len(self.cola)
        self.cola += nuevos
        if not self.isVisible():
            self.i = primero
        self._pintar()
        if not self.isVisible():
            p = QApplication.primaryScreen().availableGeometry()
            self.move(p.right() - self.width() - 16, p.bottom() - self.height() - 16)
            self.show()

    def _mover(self, d):
        self.i = max(0, min(len(self.cola) - 1, self.i + d))
        self._pintar()

    def _pintar(self):
        m = self.cola[self.i]
        varios = len(self.cola) > 1
        self.ant.setVisible(varios)
        self.sig.setVisible(varios)
        self.ant.setEnabled(self.i > 0)
        self.sig.setEnabled(self.i < len(self.cola) - 1)
        self.cuenta.setText(f"{self.i + 1} de {len(self.cola)}" if varios else fecha_amable(m["hora"]))
        self.nombre.setText(QFontMetrics(self.nombre.font()).elidedText(m["chat"], Qt.ElideRight, 480))
        self.texto.setText(m["texto"])
        self.copiar.setText("📋 Copiar")

    def _copiar(self):
        QApplication.clipboard().setText(self.cola[self.i]["texto"])
        self.copiar.setText("✔ Copiado")

    def _emitir(self, s):
        m = self.cola[self.i]
        self.cerrar()
        s.emit(m)

    def cerrar(self):
        self.hide()
        self.cola = []

    def mousePressEvent(self, e):
        self._xy = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        if self._xy is not None:
            self.move(e.globalPosition().toPoint() - self._xy)

    def mouseReleaseEvent(self, _):
        self._xy = None


# ---------------------------------------------------------------- ventana principal
class Puente(QObject):
    avisos = Signal(object)
    version = Signal(object)
    instalada = Signal(bool)


class Principal(QMainWindow):
    def __init__(self, datos, docs, descargas, ruta_db=None, vigilar=True):
        super().__init__()
        self.docs, self.descargas = docs, descargas
        self.aj = sistema.Ajustes(datos, docs)
        primera = not os.path.exists(os.path.join(datos, "historial.jsonl"))
        self.hist = motor.Historial(datos, docs, socket.gethostname())
        self._callado = primera and not self.hist.mensajes   # la primera vez no avisa de mensajes viejos
        self.lector = motor.LectorAvisos(ruta_db)
        self._leyendo = False
        self._salir = False
        self._nueva = None
        self.puente = Puente()
        self.puente.avisos.connect(self._llegaron)
        self.puente.version.connect(self._hay_version)
        self.puente.instalada.connect(self._instalada)
        self.setWindowTitle(sistema.NOMBRE)
        self.setWindowIcon(QIcon(hacer_icono()))
        self.resize(1180, 760)
        self.setMinimumSize(860, 560)
        self._armar()
        self.aviso = Aviso()
        self.aviso.pegar.connect(self.pegar_en_factura)
        self.aviso.ver.connect(self._ver)
        self._bandeja()
        self.refrescar()
        self._estado()
        self.reloj = QTimer(self)
        self.reloj.timeout.connect(self._revisar)
        if vigilar:
            self.reloj.start(2000)
            QTimer.singleShot(200, self._revisar)
            if sistema.EMPACADO:
                QTimer.singleShot(5000, self._buscar_version)

    # ---- armado
    def _armar(self):
        c = QWidget(objectName="fondo")
        self.setCentralWidget(c)
        v = QVBoxLayout(c)
        v.setContentsMargins(14, 12, 14, 8)
        a = QHBoxLayout()
        self.buscar = QLineEdit(placeholderText="🔍 Buscar por nombre o por lo que dice el mensaje…", clearButtonEnabled=True)
        self.buscar.textChanged.connect(lambda: self.refrescar())
        a.addWidget(self.buscar, 1)
        a.addWidget(boton("A−", lambda: self._letra(-1), ayuda="Letra más chica"))
        a.addWidget(boton("A+", lambda: self._letra(1), ayuda="Letra más grande"))
        a.addWidget(boton("⚙ Opciones", self._opciones))
        v.addLayout(a)
        f = QHBoxLayout()
        self.tipos = {}
        for t in ("", "Factura", "Guía", "Pago", "Pedido", "Cliente"):
            b = QPushButton(t or "Todos", checkable=True, checked=not t)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _, t=t: self._tipo(t))
            self.tipos[t] = b
            f.addWidget(b)
        f.addStretch()
        v.addLayout(f)
        self.tipo = ""
        self._marcar_tipos()
        s = QSplitter()
        s.setChildrenCollapsible(False)
        self.modelo = Modelo()
        self.lista = QListView()
        self.lista.setModel(self.modelo)
        self.lista.setItemDelegate(Pintor(self.lista))
        self.lista.setVerticalScrollMode(QListView.ScrollPerPixel)
        self.lista.setUniformItemSizes(True)
        self.lista.setMinimumWidth(380)
        self.lista.selectionModel().currentChanged.connect(lambda *_: self._mostrar())
        izq = QWidget()
        iv = QVBoxLayout(izq)
        iv.setContentsMargins(0, 0, 0, 0)
        iv.addWidget(self.lista, 1)
        iv.addWidget(boton("➕ Traer mensaje viejo o de otro chat", self.traer_copiado, ayuda="Cópialo en WhatsApp y tráelo aquí"))
        s.addWidget(izq)
        d = QFrame()
        d.setStyleSheet(f"QFrame#det {{ background: white; border: 1px solid {BORDE}; border-radius: 9px; }}")
        d.setObjectName("det")
        dv = QVBoxLayout(d)
        dv.setContentsMargins(18, 14, 18, 14)
        self.nombre = QLabel(objectName="nombre", wordWrap=True)
        self.nombre.setTextFormat(Qt.PlainText)
        self.cuando = QLabel(objectName="gris")
        self.texto = QPlainTextEdit(readOnly=True)
        self.texto.setStyleSheet("QPlainTextEdit { border: 0; background: #FFF7C7; padding: 12px; }")
        dv.addWidget(self.nombre)
        dv.addWidget(self.cuando)
        dv.addWidget(self.texto, 1)
        self.b_factura = boton("📎 Pegar en factura", lambda: self.pegar_en_factura(self.actual()), True, "Pone esta nota en una factura PDF")
        self.b_copiar = boton("📋 Copiar", self._copiar)
        b = QHBoxLayout()
        b.addWidget(self.b_copiar, 1)
        b.addWidget(self.b_factura, 2)
        dv.addLayout(b)
        s.addWidget(d)
        s.setSizes([560, 560])
        v.addWidget(s, 1)
        self.estado = QLabel(wordWrap=True)
        v.addWidget(self.estado)
        p = QHBoxLayout()
        self.firma_caja = p
        self._firma = firma(self.aj["letra"])
        p.addWidget(self._firma)
        p.addStretch()
        self.b_version = boton("⬆ Versión nueva", self._instalar, True)
        self.b_version.hide()
        p.addWidget(self.b_version)
        v.addLayout(p)
        QShortcut(QKeySequence("Ctrl+F"), self, self.buscar.setFocus)
        QShortcut(QKeySequence("Ctrl++"), self, lambda: self._letra(1))
        QShortcut(QKeySequence("Ctrl+-"), self, lambda: self._letra(-1))

    def _bandeja(self):
        self.ban = QSystemTrayIcon(QIcon(hacer_icono(64)), self)
        self.ban.setToolTip("Alertas JAT: atento a WhatsApp")
        self._menu = QMenu()
        for t, x in (("Abrir Alertas JAT", self.traer), ("Traer mensaje copiado de WhatsApp", self.traer_copiado), ("Salir (deja de avisar)", self.salir)):
            ac = QAction(t, self._menu)
            ac.triggered.connect(lambda *_, x=x: x())
            self._menu.addAction(ac)
        self.ban.setContextMenu(self._menu)
        self.ban.activated.connect(lambda r: self.traer() if r != QSystemTrayIcon.Context else None)
        self.ban.show()

    def traer(self):
        self.showNormal() if self.isMinimized() or not self.isVisible() else None
        self.raise_()
        self.activateWindow()

    def salir(self):
        self._salir = True
        self.hist.guardar_pendiente()
        self.ban.hide()
        QApplication.quit()

    def closeEvent(self, e):
        if self._salir:
            e.accept()
            self.salir()
            return
        e.ignore()
        self.showMinimized()          # nunca se esconde: queda en la barra de abajo
        if not getattr(self, "_dicho", False):
            self._dicho = True
            self.ban.showMessage("Alertas JAT sigue atento", "Está en la barra de abajo. Para cerrarlo del todo: Opciones › Cerrar el programa.", QIcon(hacer_icono(64)))

    # ---- mensajes
    def _revisar(self):
        if self._leyendo:
            return
        self._leyendo = True

        def leer():
            try:
                r = self.lector.leer()
            except Exception:
                sistema.anotar_error(self.docs, traceback.format_exc())
                r = None
            self.puente.avisos.emit(r)
        threading.Thread(target=leer, daemon=True).start()

    def _llegaron(self, avisos):
        self._leyendo = False
        if avisos is not None:
            nuevos = self.hist.agregar(avisos)
            if nuevos:
                self.refrescar()
                if not self._callado and self.aj["aviso"]:
                    self.aviso.recibir(nuevos)
                    if self.aj["sonido"]:
                        QApplication.beep()
            self._callado = False
        if any(self.hist.pendiente.values()):
            self.hist.guardar_pendiente()
        self._estado()

    def _estado(self):
        e, n = self.lector.estado, len(self.hist.mensajes)
        t = {"buscando": ("🔎", "Buscando los avisos de WhatsApp…", GRIS),
             "bien": ("🟢", f"Atento a WhatsApp. {n} mensajes guardados.", "#14713D"),
             "sin_archivo": ("🔴", "No encuentro los avisos de Windows en esta computadora.", "#B3261E"),
             "sin_whatsapp": ("🟠", "WhatsApp todavía no ha mandado ningún aviso a Windows. Revisa en WhatsApp: Configuración › Notificaciones, que estén activadas.", "#8A4B08"),
             "error": ("🟠", "Windows está ocupado. Sigo intentando…", "#8A4B08")}[e]
        extra = ""
        if self.hist.pendiente["excel"]:
            extra = "  Cierra el historial en Excel para que se actualice (no se pierde nada)."
        elif self.hist.pendiente["respaldo"]:
            extra = "  ⚠ No pude escribir el respaldo en Documentos."
        self.estado.setText(f"{t[0]} {t[1]}{extra}")
        self.estado.setStyleSheet(f"color: {t[2]}; font-weight: bold;")

    def refrescar(self):
        m = self.actual()
        arriba = self.lista.currentIndex().row() <= 0 and self.lista.verticalScrollBar().value() == 0
        self.modelo.poner(self.hist.buscar(self.buscar.text(), self.tipo))
        fila = 0
        if m and not (arriba and not self.buscar.text()):
            fila = next((i for i, x in enumerate(self.modelo.m) if x["k"] == m["k"]), 0)
        if self.modelo.m:
            self.lista.setCurrentIndex(self.modelo.index(fila))
        self._mostrar()

    def actual(self):
        i = self.lista.currentIndex()
        return self.modelo.m[i.row()] if i.isValid() and i.row() < len(self.modelo.m) else None

    def _mostrar(self):
        m = self.actual()
        for b in (self.b_factura, self.b_copiar):
            b.setEnabled(bool(m))
        self.b_copiar.setText("📋 Copiar")
        if m:
            self.nombre.setText(m["chat"])
            self.cuando.setText(cuando(m) + (f" · {m['cat']}" if m["cat"] else ""))
            self.texto.setPlainText(m["texto"])
        else:
            busca = self.buscar.text() or self.tipo
            self.nombre.setText("No encontré mensajes" if busca else "Todavía no hay mensajes")
            self.cuando.setText("")
            self.texto.setPlainText("Prueba con otra palabra o toca «Todos»." if busca else
                                    "Cuando te llegue un WhatsApp aparecerá aquí solo.\n\nDeja WhatsApp abierto en la computadora. Si tienes ese mismo chat abierto en pantalla, Windows no avisa y no se puede guardar.\n\nPara un mensaje de otro día o de otro chat, toca «➕ Traer mensaje viejo o de otro chat».")

    def _ver(self, m):
        self.buscar.clear()
        self._tipo("")
        for i, x in enumerate(self.modelo.m):
            if x["k"] == m["k"]:
                self.lista.setCurrentIndex(self.modelo.index(i))
                self.lista.scrollTo(self.modelo.index(i))
                break
        self.traer()

    def _copiar(self):
        if m := self.actual():
            QApplication.clipboard().setText(m["texto"])
            self.b_copiar.setText("✔ Copiado")

    def _tipo(self, t):
        self.tipo = t
        self._marcar_tipos()
        self.refrescar()

    def _marcar_tipos(self):
        for t, b in self.tipos.items():
            b.setChecked(t == self.tipo)
            b.setStyleSheet(f"background: {AZUL}; color: white; border-color: {AZUL};" if t == self.tipo else "")

    def traer_copiado(self):
        if getattr(self, "_copiado", None):
            self._copiado.activateWindow()
            return
        self.traer()
        chats = list(dict.fromkeys(m["chat"] for m in reversed(self.hist.mensajes)))
        d = self._copiado = VentanaCopiado(chats, self)
        d.finished.connect(lambda _: self._traido(d))
        d.open()

    def _traido(self, d):
        self._copiado = None
        if d.resultado:
            self.hist.agregar([d.resultado])
            self._ver(d.resultado)
            self._estado()
            if d.a_factura:
                QTimer.singleShot(0, lambda: self.pegar_en_factura(d.resultado))

    def pegar_en_factura(self, m):
        if not m:
            return
        d = VentanaFactura(m, self.aj, self.descargas, self if self.isVisible() else None)
        if not self.isVisible():
            d.setWindowIcon(self.windowIcon())
        self._dialogo = d
        d.finished.connect(lambda _: self._pegada(d))
        d.open() if self.isVisible() else d.show()
        d.raise_()
        d.activateWindow()

    def _pegada(self, d):
        if d.guardado:
            self.estado.setText(f"✔ Guardada: {os.path.basename(d.guardado)}  (en la misma carpeta de la factura)")
            self.estado.setStyleSheet("color: #14713D; font-weight: bold;")
        self._dialogo = None

    # ---- opciones
    def _letra(self, d):
        self.aj["letra"] = min(26, max(12, self.aj["letra"] + d))
        QApplication.instance().setStyleSheet(estilo(self.aj["letra"]))
        n = firma(self.aj["letra"])
        self.firma_caja.replaceWidget(self._firma, n)
        self._firma.deleteLater()
        self._firma = n
        self.lista.doItemsLayout()

    def _opciones(self):
        d = QDialog(self)
        d.setWindowTitle("Opciones")
        v = QVBoxLayout(d)
        v.setSpacing(12)
        for clave, t in (("aviso", "Mostrar la nota cuando llegue un mensaje"), ("sonido", "Sonar cuando llegue un mensaje")):
            c = QCheckBox(t, checked=self.aj[clave])
            c.toggled.connect(lambda x, k=clave: self.aj.__setitem__(k, x))
            v.addWidget(c)
        c = QCheckBox("Abrir junto con Windows", checked=sistema.abre_con_windows())

        def con_windows(x):
            try:
                sistema.poner_con_windows(x)
            except OSError as e:
                QMessageBox.warning(d, "No se pudo", str(e))
        c.toggled.connect(con_windows)
        v.addWidget(c)
        v.addWidget(boton("📊 Abrir el historial en Excel", self._excel))
        v.addWidget(boton("📁 Abrir la carpeta del respaldo", self._carpeta))
        v.addWidget(boton("✖ Cerrar el programa (deja de avisar)", self.salir))
        v.addWidget(QLabel(f"Tus mensajes se guardan solos y tienen respaldo en:\n{self.docs}", objectName="gris", wordWrap=True))
        v.addWidget(firma(self.aj["letra"]))
        f = QHBoxLayout()
        f.addWidget(QLabel(f"Versión {sistema.VERSION}", objectName="gris"))
        f.addStretch()
        f.addWidget(boton("Cerrar", d.accept, True))
        v.addLayout(f)
        self._d_op = d
        d.open()

    def _abrir(self, ruta):
        try:
            sistema.abrir(ruta)
        except OSError as e:
            QMessageBox.warning(self, "No se pudo abrir", str(e))

    def _excel(self):
        if not os.path.exists(self.hist.excel):
            QMessageBox.information(self, "Todavía no hay mensajes", "El historial se crea cuando llegue el primer mensaje.")
            return
        self._abrir(self.hist.excel)

    def _carpeta(self):
        os.makedirs(self.docs, exist_ok=True)
        self._abrir(self.docs)

    # ---- versión nueva
    def _buscar_version(self):
        threading.Thread(target=lambda: self.puente.version.emit(sistema.buscar_version()), daemon=True).start()

    def _hay_version(self, n):
        if n:
            self._nueva = n
            self.b_version.setText(f"⬆ Versión {n[0]}")
            self.b_version.show()

    def _instalar(self):
        self.b_version.setEnabled(False)
        self.b_version.setText("Bajando…")

        def bajar():
            try:
                ok = sistema.instalar_version(self._nueva[1])
            except Exception:
                sistema.anotar_error(self.docs, traceback.format_exc())
                ok = False
            self.puente.instalada.emit(ok)
        threading.Thread(target=bajar, daemon=True).start()

    def _instalada(self, ok):
        if ok:
            self.salir()
        else:
            self.b_version.setEnabled(True)
            self.b_version.setText("No se pudo. Tocar para reintentar")


def hablar(clave, que):
    """Le habla a la copia que ya está abierta. False si no hay ninguna."""
    k = QLocalSocket()
    k.connectToServer(clave)
    if not k.waitForConnected(400):
        return False
    k.write(que)
    k.waitForBytesWritten(400)
    k.waitForReadyRead(1500)          # espera el "ok": si se corta antes, Windows pierde el mensaje
    return True


def atender(srv, v):
    k = srv.nextPendingConnection()
    if not k.bytesAvailable():
        k.waitForReadyRead(1500)
    que = bytes(k.readAll())
    k.write(b"ok")
    k.waitForBytesWritten(400)
    v.salir() if que == b"salir" else v.traer()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(sistema.NOMBRE)
    app.setQuitOnLastWindowClosed(False)
    s = QStandardPaths.writableLocation
    docs = os.path.join(s(QStandardPaths.DocumentsLocation), sistema.NOMBRE)
    datos = sistema.carpeta_datos()

    def falla(tipo, valor, tb):
        sistema.anotar_error(docs, "".join(traceback.format_exception(tipo, valor, tb)))
    sys.excepthook = falla

    # una sola copia abierta: la segunda trae al frente a la primera
    clave = "AlertasJAT_" + (os.environ.get("USERNAME") or os.environ.get("USER") or "x")
    if not sistema.en_lugar_fijo():          # recién descargado: se instala, deja su icono y abre esa copia
        try:
            if hablar(clave, b"salir"):
                time.sleep(2)
            sistema.cerrar_copias()
            sistema.instalarse()
            return 0
        except Exception:
            sistema.anotar_error(docs, traceback.format_exc())      # igual funciona desde donde está
    if hablar(clave, b"abrir"):
        return 0
    try:
        sistema.poner_iconos()
        sistema.anotar_version()
    except Exception:
        sistema.anotar_error(docs, traceback.format_exc())
    QLocalServer.removeServer(clave)
    srv = QLocalServer()
    srv.listen(clave)

    app.setStyleSheet(estilo(sistema.Ajustes(datos, docs)["letra"]))
    v = Principal(datos, docs, s(QStandardPaths.DownloadLocation))
    srv.newConnection.connect(lambda: atender(srv, v))
    v.showMinimized() if "--oculto" in sys.argv else v.show()
    return app.exec()
