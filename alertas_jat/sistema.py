"""Cosas de Windows: carpetas, abrir con Windows, abrir archivos, ajustes y actualizaciones."""
import json, os, subprocess, sys, tempfile, time, urllib.request

NOMBRE = "Alertas JAT"
VERSION = "1.1.0"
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


# ------------------------------------------------ abrir junto con Windows
_CLAVE = r"Software\Microsoft\Windows\CurrentVersion\Run"


def comando_arranque():
    if EMPACADO:
        return f'"{sys.executable}" --oculto'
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


def poner_con_windows(si):
    if not WIN:
        return
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _CLAVE, 0, winreg.KEY_SET_VALUE) as k:
        if si:
            winreg.SetValueEx(k, "AlertasJAT", 0, winreg.REG_SZ, comando_arranque())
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
    entorno = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
    subprocess.Popen(["cmd.exe", "/c", cmd], creationflags=0x08000000, env=entorno)
    return True
