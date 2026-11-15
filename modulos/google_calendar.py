"""Google Calendar sin librerías: OAuth 2.0 + API REST con `requests`.

Necesita dos variables en el `.env` (se sacan en Google Cloud Console):

    GOOGLE_CLIENT_ID=...apps.googleusercontent.com
    GOOGLE_CLIENT_SECRET=...

La primera vez hay que autorizar una vez (abre el navegador):

    python -m modulos.google_calendar --autorizar

El token se guarda en datos/google_token.json y se renueva solo.
"""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

import requests
from dotenv import load_dotenv

from config import settings

load_dotenv()

_AUTORIZACION = "https://accounts.google.com/o/oauth2/v2/auth"
_TOKEN = "https://oauth2.googleapis.com/token"
_API = "https://www.googleapis.com/calendar/v3"
_SCOPE = "https://www.googleapis.com/auth/calendar"
_PUERTO = 8765
_REDIRECT = f"http://127.0.0.1:{_PUERTO}/"
_ARCHIVO_TOKEN = settings.CARPETA_DATOS / "google_token.json"


def _cliente():
    return ((os.getenv("GOOGLE_CLIENT_ID") or "").strip(),
            (os.getenv("GOOGLE_CLIENT_SECRET") or "").strip())


def configurado():
    identificador, secreto = _cliente()
    return bool(identificador and secreto)


def autorizado():
    return _leer_token() is not None


# ------------------------------------------------------------------ token
def _leer_token():
    try:
        datos = json.loads(_ARCHIVO_TOKEN.read_text(encoding="utf-8"))
        return datos if isinstance(datos, dict) and datos.get("access_token") else None
    except Exception:  # noqa: BLE001
        return None


def _guardar_token(datos):
    _ARCHIVO_TOKEN.parent.mkdir(parents=True, exist_ok=True)
    _ARCHIVO_TOKEN.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")


def _token_valido():
    """Token de acceso vigente (lo renueva si ha caducado). Devuelve None si no hay."""
    datos = _leer_token()
    if not datos:
        return None

    caduca = float(datos.get("expira_en") or 0)
    if caduca and time.time() < caduca - 60:
        return datos.get("access_token")

    refresco = datos.get("refresh_token")
    if not refresco:
        return None

    identificador, secreto = _cliente()
    try:
        respuesta = requests.post(_TOKEN, data={
            "client_id": identificador,
            "client_secret": secreto,
            "refresh_token": refresco,
            "grant_type": "refresh_token",
        }, timeout=15).json()
        nuevo = respuesta.get("access_token")
        if not nuevo:
            print(f"[google] no pude renovar el token: {respuesta.get('error')}")
            return None
        datos["access_token"] = nuevo
        datos["expira_en"] = time.time() + float(respuesta.get("expires_in", 3600))
        _guardar_token(datos)
        return nuevo
    except Exception as e:  # noqa: BLE001
        print(f"[google] error renovando el token: {e}")
        return None


# ------------------------------------------------------------------ autorización
class _Receptor(BaseHTTPRequestHandler):
    codigo = None

    def do_GET(self):  # noqa: N802
        parametros = parse_qs(urlparse(self.path).query)
        _Receptor.codigo = (parametros.get("code") or [None])[0]
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(("Ya puedes cerrar esta ventana y volver a Jarvis."
                          if _Receptor.codigo else "No me ha llegado el permiso.").encode("utf-8"))

    def log_message(self, *args):  # silencio
        pass


def autorizar(abrir_navegador=True):
    """Pide permiso a Google una vez y guarda el token. Devuelve True si fue bien."""
    if not configurado():
        print("Faltan GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET en el .env")
        return False

    identificador, secreto = _cliente()
    parametros = {
        "client_id": identificador,
        "redirect_uri": _REDIRECT,
        "response_type": "code",
        "scope": _SCOPE,
        "access_type": "offline",
        "prompt": "consent",
    }
    url = f"{_AUTORIZACION}?{urlencode(parametros)}"
    print("Abre esta dirección en el navegador y dale permiso:\n")
    print(url)
    if abrir_navegador:
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass

    servidor = HTTPServer(("127.0.0.1", _PUERTO), _Receptor)
    hilo = threading.Thread(target=servidor.handle_request, daemon=True)
    hilo.start()
    hilo.join(timeout=180)
    servidor.server_close()

    if not _Receptor.codigo:
        print("No llegó la autorización (tiempo agotado o cerraste la ventana).")
        return False

    try:
        respuesta = requests.post(_TOKEN, data={
            "code": _Receptor.codigo,
            "client_id": identificador,
            "client_secret": secreto,
            "redirect_uri": _REDIRECT,
            "grant_type": "authorization_code",
        }, timeout=20).json()
    except Exception as e:  # noqa: BLE001
        print(f"No pude cambiar el código por un token: {e}")
        return False

    if not respuesta.get("access_token"):
        print(f"Google respondió: {respuesta.get('error_description') or respuesta.get('error')}")
        return False

    _guardar_token({
        "access_token": respuesta["access_token"],
        "refresh_token": respuesta.get("refresh_token"),
        "expira_en": time.time() + float(respuesta.get("expires_in", 3600)),
    })
    print("Listo: Google Calendar autorizado.")
    return True


# ------------------------------------------------------------------ API
def _cabeceras():
    token = _token_valido()
    if not token:
        return None
    return {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}


def _fecha_iso(momento):
    return momento.astimezone().isoformat()


def listar_eventos(inicio, fin, maximo=10):
    """Eventos del calendario principal entre dos datetimes. [] si no se puede."""
    cabeceras = _cabeceras()
    if not cabeceras:
        return []
    try:
        respuesta = requests.get(f"{_API}/calendars/primary/events", headers=cabeceras,
                                 params={
                                     "timeMin": _fecha_iso(inicio),
                                     "timeMax": _fecha_iso(fin),
                                     "singleEvents": "true",
                                     "orderBy": "startTime",
                                     "maxResults": maximo,
                                 }, timeout=15)
        if respuesta.status_code != 200:
            print(f"[google] listar {respuesta.status_code}: {respuesta.text[:120]}")
            return []
        return respuesta.json().get("items", [])
    except Exception as e:  # noqa: BLE001
        print(f"[google] error listando: {e}")
        return []


def crear_evento(titulo, inicio, fin=None, descripcion=""):
    """Crea un evento. Devuelve el id de Google o None."""
    cabeceras = _cabeceras()
    if not cabeceras:
        return None
    fin = fin or (inicio + timedelta(hours=1))
    cuerpo = {
        "summary": titulo[:200],
        "description": descripcion[:1000],
        "start": {"dateTime": _fecha_iso(inicio)},
        "end": {"dateTime": _fecha_iso(fin)},
    }
    try:
        respuesta = requests.post(f"{_API}/calendars/primary/events", headers=cabeceras,
                                  json=cuerpo, timeout=15)
        if respuesta.status_code not in (200, 201):
            print(f"[google] crear {respuesta.status_code}: {respuesta.text[:120]}")
            return None
        return respuesta.json().get("id")
    except Exception as e:  # noqa: BLE001
        print(f"[google] error creando: {e}")
        return None


def borrar_evento(identificador):
    cabeceras = _cabeceras()
    if not cabeceras or not identificador:
        return False
    try:
        respuesta = requests.delete(
            f"{_API}/calendars/primary/events/{identificador}", headers=cabeceras, timeout=15)
        return respuesta.status_code in (200, 204)
    except Exception:  # noqa: BLE001
        return False


def resumen_dia(momento=None):
    """Eventos de un día, en texto ('10:30 Dentista; 18:00 Gym')."""
    momento = momento or datetime.now()
    inicio = momento.replace(hour=0, minute=0, second=0, microsecond=0)
    fin = inicio + timedelta(days=1)
    eventos = listar_eventos(inicio, fin)
    trozos = []
    for evento in eventos:
        comienzo = (evento.get("start") or {}).get("dateTime") or \
                   (evento.get("start") or {}).get("date") or ""
        hora = ""
        if "T" in comienzo:
            try:
                hora = datetime.fromisoformat(comienzo).strftime("%H:%M") + " "
            except Exception:  # noqa: BLE001
                hora = ""
        titulo = evento.get("summary") or "(sin título)"
        trozos.append(f"{hora}{titulo}")
    return "; ".join(trozos)


if __name__ == "__main__":
    import sys

    if "--autorizar" in sys.argv:
        autorizar()
    elif "--estado" in sys.argv:
        print("configurado:", configurado())
        print("autorizado:", autorizado())
        if autorizado():
            print("hoy:", resumen_dia() or "(nada)")
    else:
        print("Uso:")
        print("  python -m modulos.google_calendar --autorizar   # dar permiso una vez")
        print("  python -m modulos.google_calendar --estado      # ver si está conectado")
        print("configurado:", configurado(), "| autorizado:", autorizado())
