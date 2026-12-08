"""Resumen del día ("briefing").

Recoge los datos reales (hora, tiempo, agenda, recordatorios y batería) y los manda al
modelo para que lo cuente con palabras naturales. Antes era una plantilla fija, así que
sonaba igual todos los días ("muy monótono").

Si el modelo no responde, se usa un texto de respaldo corto y sin adornos.
"""
from datetime import datetime

from modulos import agenda, recordatorios
from modulos.clima import obtener_clima
from modulos.sistema import obtener_bateria
from modulos.tts import decir

DIAS_SEMANA = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]


def frase_hora(hora, minuto):
    inicio = "Es la" if hora == 1 else "Son las"
    if minuto == 0:
        return f"{inicio} {hora} en punto."
    if minuto == 1:
        return f"{inicio} {hora} y 1 minuto."
    return f"{inicio} {hora} y {minuto} minutos."


def _clima_resumido(clima):
    """Solo lo que de verdad interesa del tiempo (sin luna ni amanecer)."""
    if not clima:
        return None
    resumen = {
        "temperatura": round(float(clima.get("temperatura", 0))),
        "sensacion": round(float(clima.get("sensacion_termica", 0))),
        "descripcion": clima.get("descripcion", ""),
        "lluvia": clima.get("lluvia"),
    }
    calidad = str(clima.get("calidad_aire") or "").lower()
    if calidad and calidad not in ("buena", "aceptable", "bueno"):
        resumen["calidad_aire"] = clima.get("calidad_aire")
    return resumen


def _recordatorios_resumidos():
    lista = []
    for recordatorio in recordatorios.pendientes()[:4]:
        que = str(recordatorio.get("que") or "").strip()
        cuando = str(recordatorio.get("cuando") or "").strip()
        if que:
            lista.append({"que": que, "cuando": cuando})
    return lista


def _correos_resumidos():
    """'3 correos sin leer' si el correo está configurado; '' si no."""
    try:
        from modulos import correo
        return correo.linea_para_briefing()
    except Exception:  # noqa: BLE001
        return ""


def datos_del_dia(ahora=None):
    """Todo lo que el briefing necesita, en un solo diccionario."""
    ahora = ahora or datetime.now()
    return {
        "hora": ahora.strftime("%H:%M"),
        "dia": f"{DIAS_SEMANA[ahora.weekday()]} {ahora.day} de {MESES[ahora.month - 1]}",
        "clima": _clima_resumido(obtener_clima()),
        "agenda": agenda.planes_del_dia("hoy"),
        "recordatorios": _recordatorios_resumidos(),
        "correos": _correos_resumidos(),
        "bateria": obtener_bateria(),
    }


def construir_texto(datos=None, ahora=None):
    """Texto de respaldo (si el modelo no contesta): breve y sin adornos."""
    ahora = ahora or datetime.now()
    datos = datos or {}

    if ahora.hour < 12:
        saludo = "Buenos días"
    elif ahora.hour < 20:
        saludo = "Buenas tardes"
    else:
        saludo = "Buenas noches"

    partes = [
        f"{saludo}. Hoy es {DIAS_SEMANA[ahora.weekday()]} {ahora.day}.",
        frase_hora(ahora.hour, ahora.minute),
    ]

    clima = datos.get("clima")
    if clima:
        partes.append(f"Hace {clima['temperatura']} grados y hay {clima['descripcion']}.")
        if clima.get("calidad_aire"):
            partes.append(f"La calidad del aire es {clima['calidad_aire']}.")
    else:
        partes.append("No he podido mirar el tiempo ahora mismo.")

    planes = datos.get("agenda") or []
    if planes:
        partes.append("Tienes " + "; ".join(planes[:4]) + ".")
    else:
        partes.append("No tienes nada apuntado para hoy.")

    pendientes = datos.get("recordatorios") or []
    if pendientes:
        partes.append("Recordatorios: " + "; ".join(p["que"] for p in pendientes[:3]) + ".")

    correos = datos.get("correos")
    if correos:
        partes.append(f"Tienes {correos}.")

    bateria = datos.get("bateria")
    if bateria:
        partes.append(f"La batería está al {bateria['porcentaje']} por ciento.")

    return " ".join(partes)


def dar_briefing():
    """Cuenta el día: primero con el modelo, y si falla, con el texto de respaldo."""
    datos = datos_del_dia()
    texto = ""
    try:
        from modulos import conversacion
        texto = conversacion.redactar_briefing(datos)
    except Exception as e:  # noqa: BLE001
        print(f"[briefing] el modelo no respondió ({e}); uso el texto de respaldo.")

    decir(texto or construir_texto(datos))


if __name__ == "__main__":
    dar_briefing()
