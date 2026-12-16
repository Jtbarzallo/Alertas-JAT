"""Cosas de Windows: carpetas, abrir con Windows, abrir archivos, ajustes y actualizaciones."""
import json, os, subprocess, sys, tempfile, time, urllib.request

NOMBRE = "Alertas JAT"
VERSION = "1.4.0"
REPO = "Jtbarzallo/Alertas-JAT"
WIN = sys.platform == "win32"
EMPACADO = getattr(sys, "frozen", False)


def carpeta_datos():
    return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "AlertasJAT")


def recurso(nombre):
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), nombre)


def abrir(ruta):
    if WIN:
        os.startfile(ruta)
    else:
        subprocess.Popen(["xdg-open", ruta])


def anotar_error(docs, texto):
    try:
        os.makedirs(docs, exist_ok=True)
        ruta = os.path.join(docs, "errores.log")
        if os.path.exists(ruta) and os.path.getsize(ruta) > 500_000:
            os.remove(ruta)
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(time.strftime("[%Y-%m-%d %H:%M:%S] ") + texto + "\n")
    except OSError:
        pass


class Ajustes:
    BASE = {"letra": 15, "sonido": True, "aviso": True, "carpeta_facturas": ""}

    def __init__(self, datos, docs):
        self.rutas = [os.path.join(datos, "ajustes.json"), os.path.join(docs, "respaldo_ajustes.json")]
        self.v = dict(self.BASE)
        for r in self.rutas:
            try:
                with open(r, encoding="utf-8") as f:
                    leido = json.load(f)
                self.v.update({k: leido[k] for k in self.BASE if type(leido.get(k)) is type(self.BASE[k])})
                break
            except Exception:
                continue
        self.v["letra"] = min(26, max(12, self.v["letra"]))

    def __getitem__(self, k):
        return self.v[k]

    def __setitem__(self, k, valor):
        self.v[k] = valor
        for r in self.rutas:
            try:
                os.makedirs(os.path.dirname(r), exist_ok=True)
                with open(r + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(self.v, f, ensure_ascii=False, indent=1)
                os.replace(r + ".tmp", r)
            except OSError:
                pass


# ------------------------------------------------ lugar fijo e iconos
def _carpeta_windows(nombre, defecto):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            return os.path.expandvars(winreg.QueryValueEx(k, nombre)[0])
    except OSError:
        return defecto


def acceso_directo(lnk, destino):
    """Crea un icono .lnk con las funciones propias de Windows (IShellLink)."""
    import ctypes
    from ctypes import wintypes as w
    class GUID(ctypes.Structure):
        _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]
    ole = ctypes.OleDLL("ole32")
    def guid(t):
        g = GUID(); ole.CLSIDFromString(ctypes.c_wchar_p(t), ctypes.byref(g)); return g
    def llamar(obj, n, tipos, *a):
        tabla = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *tipos)(tabla[n])(obj, *a)
    P = ctypes.c_wchar_p
    try:
        ole.CoInitialize(None)
    except OSError:
        pass                                  # ya estaba iniciado de otra forma: sirve igual
    link, arch = ctypes.c_void_p(), ctypes.c_void_p()
    ole.CoCreateInstance(ctypes.byref(guid("{00021401-0000-0000-C000-000000000046}")), None, 1,
                         ctypes.byref(guid("{000214F9-0000-0000-C000-000000000046}")), ctypes.byref(link))
    try:
        for n, tipos, a in ((20, [P], [destino]), (9, [P], [os.path.dirname(destino)]), (17, [P, ctypes.c_int], [destino, 0]), (7, [P], [NOMBRE])):
            if llamar(link, n, tipos, *a) < 0:
                raise OSError("acceso directo")
        iid = guid("{0000010B-0000-0000-C000-000000000046}")
        if llamar(link, 0, [ctypes.c_void_p, ctypes.c_void_p], ctypes.addressof(iid), ctypes.addressof(arch)) < 0:
            raise OSError("acceso directo")
        try:
            if llamar(arch, 6, [P, w.BOOL], lnk, True) < 0:
                raise OSError("acceso directo")
        finally:
            llamar(arch, 2, [])
    finally:
        llamar(link, 2, [])


def entorno_limpio():
    return {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))} | {"PYINSTALLER_RESET_ENVIRONMENT": "1"}


def lugar_fijo():
    return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Programs", "AlertasJAT", "AlertasJAT.exe")


def en_lugar_fijo():
    n = lambda x: os.path.normcase(os.path.abspath(x))
    return not (WIN and EMPACADO) or n(sys.executable) == n(lugar_fijo())


def poner_iconos():
    """Icono en el Escritorio y en el menú Inicio. Si la persona lo borra a propósito, no vuelve."""
    if not (WIN and EMPACADO):
        return
    marca = os.path.join(carpeta_datos(), "icono_puesto")
    if en_lugar_fijo() and os.path.exists(marca):
        return
    for c in (_carpeta_windows("Desktop", os.path.expanduser(r"~\Desktop")),
              _carpeta_windows("Programs", os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs"))):
        if os.path.isdir(c):
            acceso_directo(os.path.join(c, NOMBRE + ".lnk"), lugar_fijo())
    os.makedirs(carpeta_datos(), exist_ok=True)
    open(marca, "w").close()


def instalarse():
    """Se copia al lugar fijo (sin cambiar una versión más nueva), pone los iconos y abre esa copia."""
    import shutil
    fijo = lugar_fijo()
    nota = os.path.join(os.path.dirname(fijo), "version.txt")
    try:
        with open(nota) as f:
            hay = f.read() if os.path.exists(fijo) else "0"
    except OSError:
        hay = "0"
    if _v(hay) <= _v(VERSION):
        os.makedirs(os.path.dirname(fijo), exist_ok=True)
        shutil.copyfile(sys.executable, fijo + ".tmp")
        for n in range(20):                  # la copia anterior puede tardar un momento en cerrarse
            try:
                os.replace(fijo + ".tmp", fijo)
                break
            except PermissionError:
                if n == 19:
                    raise
                time.sleep(0.5)
    poner_iconos()
    if abre_con_windows():
        poner_con_windows(True, fijo)
    subprocess.Popen([fijo, *sys.argv[1:]], env=entorno_limpio(), cwd=os.path.dirname(fijo))


def anotar_version():
    if WIN and EMPACADO and en_lugar_fijo():
        with open(os.path.join(os.path.dirname(sys.executable), "version.txt"), "w") as f:
            f.write(VERSION)


def cerrar_copias():
    """Cierra las copias de versiones anteriores, que no saben cerrarse cuando se les pide."""
    if WIN:
        subprocess.run(["taskkill", "/F", "/IM", "AlertasJAT*", "/FI", f"PID ne {os.getpid()}", "/FI", f"PID ne {os.getppid()}"],
                       creationflags=0x08000000, capture_output=True, timeout=20)


# ------------------------------------------------ abrir junto con Windows
_CLAVE = r"Software\Microsoft\Windows\CurrentVersion\Run"


def comando_arranque(exe=None):
    if EMPACADO:
        return f'"{exe or sys.executable}" --oculto'
    py = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    principal = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "AlertasJAT.pyw")
    return f'"{py}" "{principal}" --oculto'


def abre_con_windows():
    if not WIN:
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CLAVE) as k:
            return bool(winreg.QueryValueEx(k, "AlertasJAT")[0])
    except OSError:
        return False


def poner_con_windows(si, exe=None):
    if not WIN:
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CLAVE, 0, winreg.KEY_SET_VALUE) as k:
        if si:
            winreg.SetValueEx(k, "AlertasJAT", 0, winreg.REG_SZ, comando_arranque(exe))
        else:
            try:
                winreg.DeleteValue(k, "AlertasJAT")
            except OSError:
                pass


# ------------------------------------------------ actualizaciones desde GitHub
def _v(s):
    try:
        return tuple(int(x) for x in s.strip().lstrip("vV").split("."))
    except ValueError:
        return (0,)


def buscar_version():
    """(versión, dirección del .exe) si hay una más nueva; si no, None."""
    try:
        pet = urllib.request.Request(f"https://api.github.com/repos/{REPO}/releases/latest", headers={"User-Agent": "AlertasJAT"})
        with urllib.request.urlopen(pet, timeout=15) as r:
            d = json.load(r)
        if _v(d["tag_name"]) <= _v(VERSION):
            return None
        for a in d["assets"]:
            if a["name"].lower() == "alertasjat.exe":
                return d["tag_name"].lstrip("v"), a["browser_download_url"]
    except Exception:
        pass
    return None


def instalar_version(url):
    """Baja el .exe nuevo; al cerrarse este programa se reemplaza y se abre otra vez."""
    if not (WIN and EMPACADO):
        return False
    actual, nuevo = sys.executable, os.path.join(os.path.dirname(sys.executable), "AlertasJAT.nuevo.exe")
    pet = urllib.request.Request(url, headers={"User-Agent": "AlertasJAT"})
    with urllib.request.urlopen(pet, timeout=60) as r, open(nuevo, "wb") as f:
        while b := r.read(1 << 16):
            f.write(b)
    if os.path.getsize(nuevo) < 1_000_000:
        os.remove(nuevo)
        return False
    cmd = os.path.join(tempfile.gettempdir(), "actualizar_alertasjat.cmd")
    with open(cmd, "w", encoding="utf-8", newline="") as f:
        f.write("@echo off\r\nchcp 65001 >nul\r\nsetlocal enabledelayedexpansion\r\nset n=0\r\n:esperar\r\ntimeout /t 1 /nobreak >nul\r\n"
                f'move /y "{nuevo}" "{actual}" >nul 2>&1\r\nif errorlevel 1 (\r\n  set /a n+=1\r\n  if !n! lss 30 goto esperar\r\n)\r\n'
                f'start "" "{actual}"\r\ndel "%~f0"\r\n')
    subprocess.Popen(["cmd.exe", "/c", cmd], creationflags=0x08000000, env=entorno_limpio())
    return True
