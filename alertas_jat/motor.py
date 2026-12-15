"""Motor de Alertas JAT (sin ventanas, se prueba solo): lee los avisos de WhatsApp y guarda el historial."""
import csv, hashlib, html, json, os, re, shutil, sqlite3, tempfile, unicodedata, uuid
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta

RUTA_DB = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Notifications", "wpndatabase.db")


# ---------------------------------------------------------------- texto
def sin_tildes(s):
    return "".join(c for c in unicodedata.normalize("NFD", (s or "").lower()) if unicodedata.category(c) != "Mn")


# Palabras completas (no pedazos): "apago la luz" ya no cuenta como pago.
_CATEGORIAS = [
    ("Factura", r"factur(a|as|ar|ado|ada|acion|ame)"),
    ("Guía", r"guias?|servientrega|laar|tramaco|courier"),
    ("Pago", r"pag(o|os|ue|ar|aron|ado|ados|ada|amos|aste|ame)|transferencias?|deposit(o|os|e|ar|aron|ado)|abon(o|os|e|ar|ado)"),
    ("Pedido", r"pedidos?|despach(o|os|ar|e|en|ado|ados)|envi(o|os|ar|en|ado)|proformas?|cotizacion(es)?"),
    ("Cliente", r"clientes?"),
]
_CATEGORIAS = [(n, re.compile(rf"\b({p})\b")) for n, p in _CATEGORIAS]


def categoria(titulo, texto):
    t = sin_tildes(texto)
    for nombre, patron in _CATEGORIAS:
        if patron.search(t):
            return nombre
    return ""


# ---------------------------------------------------------------- mensajes copiados de WhatsApp
_COPIADO = re.compile(r"^[\u200e\u200f\s]*\[([^\]\n]{6,40})\][ \u00a0]([^:\n]{1,80}): ?", re.M)


def _fecha_copiada(s):
    """"14:09, 15/12/2026" o "2:09 p. m., 15/12/2026" -> datetime (o None)."""
    f = re.search(r"(\d{1,4})[/.-](\d{1,2})[/.-](\d{2,4})", s)
    h = re.search(r"(\d{1,2}):(\d{2})", s)
    if not f or not h:
        return None
    a, b, c = (int(x) for x in f.groups())
    d, m, y = (c, b, a) if a > 31 else (a, b, c)
    if m > 12:                           # WhatsApp en inglés: mes/día/año
        d, m = m, d
    hora = int(h[1])
    t = re.sub(r"[\W\d_]", "", s.lower())
    if t == "pm" and hora < 12:
        hora += 12
    if t == "am" and hora == 12:
        hora = 0
    try:
        return datetime(y + 2000 if y < 100 else y, m, d, hora, int(h[2]))
    except ValueError:
        return None


def leer_copiado(texto):
    """Ordena lo copiado de WhatsApp. Devuelve {"chat", "texto", "fecha"}; lo que no se sabe va vacío."""
    texto = (texto or "").replace("\r\n", "\n").strip()
    marcas = list(_COPIADO.finditer(texto))
    partes = []
    if marcas and marcas[0].start() == 0:
        for i, m in enumerate(marcas):
            fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(texto)
            partes.append((_fecha_copiada(m[1]), m[2].strip(), texto[m.end():fin].strip()))
    if not partes or any(p[0] is None for p in partes):     # un solo mensaje copiado: WhatsApp no pone nombre ni fecha
        return {"chat": "", "texto": texto, "fecha": ""}
    nombres, dias = {p[1] for p in partes}, {p[0].date() for p in partes}
    if len(nombres) == 1 and len(dias) == 1:
        cuerpo = "\n".join(p[2] for p in partes)
    else:
        cuerpo = "\n".join(p[0].strftime("%d/%m %H:%M ") + (f"{p[1]}: " if len(nombres) > 1 else "") + p[2] for p in partes)
    a, b = partes[0][0], partes[-1][0]
    fecha = a.strftime("%d/%m/%Y %H:%M") if len(dias) == 1 else f"{a:%d/%m/%Y} al {b:%d/%m/%Y}"
    return {"chat": nombres.pop() if len(nombres) == 1 else "", "texto": cuerpo, "fecha": fecha}


def nota_a_mano(chat, texto, fecha):
    """Mensaje agregado por la persona. "f" es la fecha que ella puso (vacía = no se sabe, y así se queda)."""
    d = None
    f = re.match(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2}))?", fecha or "")
    if f:
        try:
            d = datetime(int(f[3]), int(f[2]), int(f[1]), int(f[4] or 0), int(f[5] or 0))
        except ValueError:
            pass
    d = d or datetime.now()
    return {"k": "m" + uuid.uuid4().hex[:15], "hora": d.strftime("%Y-%m-%d %H:%M:%S"), "chat": chat.strip() or "WhatsApp",
            "texto": texto.strip(), "cat": categoria(chat, texto), "f": (fecha or "").strip()}


# ---------------------------------------------------------------- avisos de Windows
def leer_payload(payload):
    """Devuelve (titulo, texto, es_whatsapp_web) o None si el aviso no trae mensaje."""
    if isinstance(payload, (bytes, bytearray)):
        payload = bytes(payload)
        cod = "utf-16" if payload[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8"
        payload = payload.decode(cod, "replace")
    payload = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", payload or "")
    web = "web.whatsapp.com" in payload.lower()
    textos = []
    try:
        if "<!DOCTYPE" in payload:
            raise ET.ParseError("no permitido")
        payload = re.sub(r"^\s*<\?xml[^>]*\?>", "", payload)
        for e in ET.fromstring(payload).iter():
            if e.tag.split("}")[-1] == "text" and e.get("placement") != "attribution":
                t = "".join(e.itertext()).strip()
                if t:
                    textos.append(t)
    except ET.ParseError:
        textos = [html.unescape(t).strip() for t in re.findall(r"<text(?![^>]*attribution)[^>]*>([^<]*)</text>", payload)]
        textos = [t for t in textos if t]
    if len(textos) < 2:      # sin nombre o sin mensaje: numerito de no leídos, sincronización, etc.
        return None
    return textos[0], "\n".join(textos[1:]), web


def _hora(filetime):
    try:
        h = datetime(1601, 1, 1) + timedelta(microseconds=int(filetime) // 10)
        h = h + (datetime.now() - datetime.utcnow())
        if 2015 < h.year < 2100:
            return h.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        pass
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class LectorAvisos:
    """Lee los avisos de WhatsApp. `estado` explica en palabras simples cómo va."""

    def __init__(self, ruta=None):
        self.ruta = ruta or RUTA_DB
        self._huella = None
        self.estado = "buscando"     # buscando | sin_archivo | sin_whatsapp | bien | error
        self.detalle = ""

    def _huella_actual(self):
        h = hashlib.blake2b(digest_size=16)
        for s in ("", "-wal"):
            try:
                with open(self.ruta + s, "rb") as f:
                    while b := f.read(1 << 20):
                        h.update(b)
            except FileNotFoundError:
                pass
            h.update(b"|")
        return h.digest()

    def leer(self, forzar=False):
        """Lista de avisos (dict) o None si nada cambió desde la última vez."""
        if not os.path.exists(self.ruta):
            self.estado = "sin_archivo"
            return None
        carpeta = None
        try:
            huella = self._huella_actual()
            if huella == self._huella and not forzar:
                return None
            carpeta = tempfile.mkdtemp(prefix="alertasjat_")
            copia = os.path.join(carpeta, "a.db")
            shutil.copyfile(self.ruta, copia)
            # Windows escribe primero lo más nuevo en el archivo -wal: sin él los avisos salen tarde.
            if os.path.exists(self.ruta + "-wal"):
                shutil.copyfile(self.ruta + "-wal", copia + "-wal")
            avisos = self._consultar(copia)
            self._huella = huella
            return avisos
        except Exception as e:           # Windows estaba escribiendo en ese instante: se reintenta solo
            self.estado, self.detalle = "error", str(e)
            return None
        finally:
            if carpeta:
                shutil.rmtree(carpeta, ignore_errors=True)

    def _consultar(self, copia):
        con = sqlite3.connect(copia)
        try:
            cols = {f[1] for f in con.execute("PRAGMA table_info(Notification)")}
            hora = "n.ArrivalTime" if "ArrivalTime" in cols else "NULL"
            tipo = "AND n.Type='toast'" if "Type" in cols else ""
            filas = con.execute(f"""SELECT n.Id, n.Payload, {hora}, h.PrimaryId FROM Notification n
                JOIN NotificationHandler h ON n.HandlerId=h.RecordId WHERE 1=1 {tipo} ORDER BY n.Id""").fetchall()
            conocido = con.execute("SELECT 1 FROM NotificationHandler WHERE PrimaryId LIKE '%whatsapp%' LIMIT 1").fetchone()
        finally:
            con.close()
        avisos = []
        for id_, payload, h, app in filas:
            es_app = "whatsapp" in (app or "").lower()
            if not es_app and b"whatsapp" not in (payload if isinstance(payload, bytes) else str(payload).encode()).lower():
                continue
            r = leer_payload(payload)
            if not r or not (es_app or r[2]):
                continue
            avisos.append({"k": hashlib.sha1(f"{id_}|{r[0]}|{r[1]}".encode("utf-8", "replace")).hexdigest()[:16],
                           "hora": _hora(h), "chat": r[0], "texto": r[1], "cat": categoria(r[0], r[1])})
        self.estado = "bien" if (avisos or conocido) else "sin_whatsapp"
        return avisos


# ---------------------------------------------------------------- historial con respaldo
class Historial:
    """Guarda cada mensaje apenas llega, en dos sitios:
    - principal: carpeta de datos del programa
    - respaldo:  Documentos\\Alertas JAT (sobrevive aunque se borre el programa) + un archivo para Excel
    """

    def __init__(self, datos, documentos, equipo="PC"):
        self.datos, self.docs = datos, documentos
        equipo = re.sub(r"[^\w-]", "_", equipo) or "PC"
        # El nombre de la PC evita choques si Documentos está en OneDrive con dos computadoras.
        self.principal = os.path.join(datos, "historial.jsonl")
        self.respaldo = os.path.join(documentos, f"respaldo_historial_{equipo}.jsonl")
        self.excel = os.path.join(documentos, f"Historial WhatsApp {equipo}.csv")
        self.pendiente = {"principal": False, "respaldo": False, "excel": False}
        os.makedirs(datos, exist_ok=True)
        a, b = self._leer(self.principal), self._leer(self.respaldo)
        vistos, todos = set(), []
        for m in a + b:
            if m["k"] not in vistos:
                vistos.add(m["k"])
                todos.append(m)
        todos.sort(key=lambda m: m["hora"])
        self.mensajes, self._claves = todos, vistos
        self._normales = {}
        self.recuperados = len(todos) - len(a)
        if len(todos) != len(a):
            self.pendiente["principal"] = True
        if len(todos) != len(b):
            self.pendiente["respaldo"] = True
        if todos and not os.path.exists(self.excel):
            self.pendiente["excel"] = True
        self.guardar_pendiente()

    @staticmethod
    def _leer(ruta):
        salida = []
        try:
            with open(ruta, encoding="utf-8", errors="replace") as f:
                for linea in f:
                    try:
                        m = json.loads(linea)
                        salida.append({c: str(m[c]) for c in ("k", "hora", "chat", "texto")} | {"cat": str(m.get("cat", ""))} | ({"f": str(m["f"])} if "f" in m else {}))
                    except Exception:
                        continue         # renglón dañado (se fue la luz): se salta y se conserva el resto
        except OSError:
            pass
        return salida

    def agregar(self, avisos):
        nuevos = []
        for m in avisos or []:
            if m["k"] not in self._claves:
                self._claves.add(m["k"])
                nuevos.append(m)
        if not nuevos:
            return []
        self.mensajes += nuevos
        self.mensajes.sort(key=lambda m: m["hora"])
        texto = "".join(json.dumps(m, ensure_ascii=False) + "\n" for m in nuevos)
        for nombre in ("principal", "respaldo"):
            if not self.pendiente[nombre]:
                try:
                    ruta = getattr(self, nombre)
                    os.makedirs(os.path.dirname(ruta), exist_ok=True)
                    corte = os.path.exists(ruta) and os.path.getsize(ruta) and not self._termina_bien(ruta)
                    with open(ruta, "a", encoding="utf-8", errors="replace") as f:
                        f.write(("\n" if corte else "") + texto)
                        f.flush()
                        os.fsync(f.fileno())
                except OSError:
                    self.pendiente[nombre] = True
        if not self.pendiente["excel"]:
            try:
                self._csv(nuevos, "a" if os.path.exists(self.excel) else "w")
            except OSError:              # lo tiene abierto Excel: se escribe cuando lo cierre
                self.pendiente["excel"] = True
        return nuevos

    @staticmethod
    def _termina_bien(ruta):
        with open(ruta, "rb") as f:
            f.seek(-1, 2)
            return f.read(1) == b"\n"

    def _csv(self, mensajes, modo, ruta=None):
        def celda(s):                    # que Excel no lo tome como fórmula
            return "'" + s if s[:1] in "=+-@" and s else s
        os.makedirs(self.docs, exist_ok=True)
        with open(ruta or self.excel, modo, encoding="utf-8-sig" if modo == "w" else "utf-8", newline="", errors="replace") as f:
            w = csv.writer(f, delimiter=";")
            if modo == "w":
                w.writerow(["Fecha", "Hora", "Chat", "Tipo", "Mensaje"])
            for m in mensajes:
                sin = m.get("f") == ""        # nota a mano sin fecha: no se inventa una
                w.writerow(["" if sin else m["hora"][:10], "" if sin else m["hora"][11:], celda(m["chat"]), m["cat"], celda(m["texto"])])

    def guardar_pendiente(self):
        """Reescribe completo lo que antes no se pudo guardar. Se llama cada rato."""
        for nombre in ("principal", "respaldo", "excel"):
            if not self.pendiente[nombre]:
                continue
            ruta = getattr(self, nombre)
            temp = ruta + ".tmp"
            try:
                os.makedirs(os.path.dirname(ruta), exist_ok=True)
                if nombre == "excel":
                    self._csv(self.mensajes, "w", temp)
                else:
                    with open(temp, "w", encoding="utf-8", errors="replace") as f:
                        for m in self.mensajes:
                            f.write(json.dumps(m, ensure_ascii=False) + "\n")
                os.replace(temp, ruta)
                self.pendiente[nombre] = False
            except OSError:
                try:
                    os.remove(temp)
                except OSError:
                    pass

    def buscar(self, texto="", tipo=""):
        palabras = sin_tildes(texto).split()
        return [m for m in reversed(self.mensajes)
                if (not tipo or m["cat"] == tipo)
                and all(p in self._normal(m) for p in palabras)]

    def _normal(self, m):                # texto sin tildes ya listo: buscar no se vuelve lento con los años
        n = self._normales.get(m["k"])
        if n is None:
            n = self._normales[m["k"]] = sin_tildes(m["chat"] + " " + m["texto"])
        return n


# ---------------------------------------------------------------- facturas
def listar_pdf(carpeta, limite=3000):
    salida = []
    try:
        with os.scandir(carpeta) as it:
            for e in it:
                if e.name.lower().endswith(".pdf") and " - CON NOTA" not in e.name and e.is_file():
                    salida.append((e.stat().st_mtime, e.path))
    except OSError:
        pass
    salida.sort(reverse=True)
    return [r for _, r in salida[:limite]]


def sugerir(rutas, chat, texto):
    """Facturas que parecen ser de este mensaje: mismo número (4+ cifras) o dos palabras del nombre."""
    t = sin_tildes(chat + " " + texto)
    numeros = {n.lstrip("0") for n in re.findall(r"\d{4,}", t)} - {""}
    palabras = {p for p in re.findall(r"[a-z]{4,}", t)}
    salida = []
    for r in rutas:
        n = sin_tildes(os.path.splitext(os.path.basename(r))[0])
        nums = {x.lstrip("0") for x in re.findall(r"\d{4,}", n)}
        comunes = palabras & set(re.findall(r"[a-z]{4,}", n))
        if (numeros & nums) or len(comunes) >= 2:
            salida.append(r)
    return salida[:5]
