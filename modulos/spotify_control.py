import os
import time

from dotenv import load_dotenv

load_dotenv()

_sp = None

def _cliente():
    """Conecta con Spotify solo cuando se usa. Sin claves, solo falla la música, no todo el asistente."""
    global _sp
    if _sp is None:
        faltan = [v for v in ("SPOTIFY_CLIENT_ID", "SPOTIFY_CLIENT_SECRET", "SPOTIFY_REDIRECT_URI")
                  if not os.getenv(v)]
        if faltan:
            raise RuntimeError(f"Faltan en el .env: {', '.join(faltan)}")

        import spotipy
        from spotipy.oauth2 import SpotifyOAuth

        _sp = spotipy.Spotify(auth_manager=SpotifyOAuth(
            client_id=os.getenv("SPOTIFY_CLIENT_ID"),
            client_secret=os.getenv("SPOTIFY_CLIENT_SECRET"),
            redirect_uri=os.getenv("SPOTIFY_REDIRECT_URI"),
            scope=("user-modify-playback-state user-read-playback-state "
                   "playlist-read-private playlist-read-collaborative"),
        ))
    return _sp


def _dispositivo_activo(sp):
    """Devuelve el id del dispositivo a usar. Si no hay ninguno, intenta abrir Spotify."""
    for intento in range(2):
        dispositivos = sp.devices()["devices"]
        if dispositivos:
            activos = [d for d in dispositivos if d.get("is_active")]
            return (activos or dispositivos)[0]["id"]

        if intento == 0:
            try:
                os.startfile("spotify:")
                time.sleep(6)
            except Exception:
                break
    return None


def reproducir_cancion(nombre_cancion):
    """Devuelve (ok, mensaje)."""
    try:
        sp = _cliente()
        items = sp.search(q=nombre_cancion, limit=5, type="track")["tracks"]["items"]
        if not items:
            return False, f"No encontré la canción {nombre_cancion}"

        cancion = items[0]
        dispositivo = _dispositivo_activo(sp)
        if not dispositivo:
            return False, "No hay ningún Spotify abierto"

        sp.start_playback(device_id=dispositivo, uris=[cancion["uri"]])
        return True, f"Reproduciendo {cancion['name']}, de {cancion['artists'][0]['name']}"
    except Exception as e:
        return False, f"No pude reproducir la canción: {e}"


def reproducir_playlist(nombre_playlist):
    """Devuelve (ok, mensaje)."""
    try:
        sp = _cliente()
        playlists = [p for p in sp.current_user_playlists(limit=50)["items"] if p]

        encontrada = next(
            (p for p in playlists if nombre_playlist.lower() in p["name"].lower()), None
        )
        if not encontrada:
            return False, f"No encontré ninguna playlist tuya llamada {nombre_playlist}"

        dispositivo = _dispositivo_activo(sp)
        if not dispositivo:
            return False, "No hay ningún Spotify abierto"

        sp.start_playback(device_id=dispositivo, context_uri=encontrada["uri"])
        return True, f"Reproduciendo la playlist {encontrada['name']}"
    except Exception as e:
        return False, f"No pude reproducir la playlist: {e}"


def pausar():
    try:
        sp = _cliente()
        sp.pause_playback()
        return True, "Música pausada."
    except Exception as e:
        return False, "No he podido pausar la música."


def reanudar():
    try:
        sp = _cliente()
        sp.start_playback()
        return True, "Reanudando la música."
    except Exception as e:
        return False, "No he podido reanudar la música."


def siguiente():
    try:
        sp = _cliente()
        sp.next_track()
        return True, "Pasando a la siguiente canción."
    except Exception as e:
        return False, "No he podido pasar de canción."


def anterior():
    try:
        sp = _cliente()
        sp.previous_track()
        return True, "Volviendo a la canción anterior."
    except Exception as e:
        return False, "No he podido volver a la canción anterior."


if __name__ == "__main__":
    print(reproducir_cancion(input("¿Qué canción? ")))