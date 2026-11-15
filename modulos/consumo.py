"""Control de lo que se gasta en Groq.

Guarda en datos/consumo.json:
  - el total histórico (no se reinicia nunca),
  - el detalle por día (para ver cómo va hoy),
  - cuándo fue la última petición y de qué tipo (cerebro o conversación).

Formato:
    {
      "total": {"peticiones": 42, "entrada": 12000, "salida": 900},
      "dias": {
        "2026-11-03": {"peticiones": 5, "entrada": 1500, "salida": 120}
      },
      "ultima": "2026-11-03 14:55:12",
      "ultimo_origen": "cerebro"
    }

Admite el formato viejo ({"fecha": ..., "peticiones": ..., "tokens": ...}) y lo convierte.
"""
import json
from datetime import date, datetime

from config import settings

ARCHIVO = settings.ARCHIVO_CONSUMO
_avisado = False


def _vacio():
    return {"total": {"peticiones": 0, "entrada": 0, "salida": 0}, "dias": {}, "ultima": ""}


def _entero(valor):
    try:
        return int(valor or 0)
    except (TypeError, ValueError):
        return 0


def _cargar():
    """Lee el archivo (o devuelve una estructura vacía si no existe o está roto)."""
    try:
        datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
    except Exception:
        return _vacio()
    if not isinstance(datos, dict):
        return _vacio()

    if "total" not in datos:
        # Formato antiguo: solo había un día y un total de tokens sin desglose.
        nuevo = _vacio()
        peticiones = _entero(datos.get("peticiones"))
        tokens = _entero(datos.get("tokens"))
        if peticiones or tokens:
            dia = str(datos.get("fecha") or date.today().isoformat())
            nuevo["total"] = {"peticiones": peticiones, "entrada": tokens, "salida": 0}
            nuevo["dias"][dia] = {"peticiones": peticiones, "entrada": tokens, "salida": 0}
        return nuevo

    total = datos.get("total") if isinstance(datos.get("total"), dict) else {}
    dias = datos.get("dias") if isinstance(datos.get("dias"), dict) else {}
    return {
        "total": {
            "peticiones": _entero(total.get("peticiones")),
            "entrada": _entero(total.get("entrada")),
            "salida": _entero(total.get("salida")),
        },
        "dias": {
            str(dia): {
                "peticiones": _entero(valores.get("peticiones")),
                "entrada": _entero(valores.get("entrada")),
                "salida": _entero(valores.get("salida")),
            }
            for dia, valores in dias.items()
            if isinstance(valores, dict)
        },
        "ultima": str(datos.get("ultima") or ""),
        "ultimo_origen": str(datos.get("ultimo_origen") or ""),
    }


def _guardar(datos):
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVO.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")


def _uso(respuesta):
    """(tokens de entrada, tokens de salida) de una respuesta de Groq."""
    uso = getattr(respuesta, "usage", None)
    if uso is not None:
        return (_entero(getattr(uso, "prompt_tokens", 0)),
                _entero(getattr(uso, "completion_tokens", 0)))
    # Restos del tiempo de Gemini, por si alguna respuesta antigua llega aquí.
    uso = getattr(respuesta, "usage_metadata", None)
    return (_entero(getattr(uso, "total_token_count", 0)), 0)


def registrar(respuesta, origen="cerebro"):
    """Suma una petición y sus tokens al total y al día de hoy. Nunca lanza excepción."""
    global _avisado
    try:
        entrada, salida = _uso(respuesta)
        if entrada == 0 and salida == 0 and getattr(respuesta, "usage", None) is None:
            return

        datos = _cargar()
        hoy = date.today().isoformat()
        dia = datos["dias"].setdefault(hoy, {"peticiones": 0, "entrada": 0, "salida": 0})
        for bloque in (datos["total"], dia):
            bloque["peticiones"] += 1
            bloque["entrada"] += entrada
            bloque["salida"] += salida
        datos["ultima"] = f"{datetime.now():%Y-%m-%d %H:%M:%S}"
        datos["ultimo_origen"] = origen
        _guardar(datos)
        _comprobar_limite(datos)
    except Exception as e:  # noqa: BLE001
        if not _avisado:
            print(f"No pude anotar el consumo en {ARCHIVO}: {e}")
            _avisado = True


_avisado_limite = None  # día en el que ya avisamos de que se pasó del límite


def _comprobar_limite(datos):
    """Avisa una vez al día si se pasa del límite de tokens configurado."""
    global _avisado_limite
    limite = int(getattr(settings, "LIMITE_TOKENS_DIA", 0) or 0)
    if limite <= 0:
        return
    hoy = date.today().isoformat()
    if _avisado_limite == hoy:
        return
    dia = datos["dias"].get(hoy, {})
    usados = dia.get("entrada", 0) + dia.get("salida", 0)
    if usados >= limite:
        _avisado_limite = hoy
        print(f"[consumo] aviso: hoy llevas {usados} tokens (límite diario {limite}).")
        try:
            from modulos import diagnostico
            diagnostico.anotar(f"consumo: límite diario alcanzado ({usados}/{limite})")
        except Exception:  # noqa: BLE001
            pass


def _cuando(texto):
    """'2026-11-03 14:55:12' -> 'hoy a las 14:55' o 'el 03/11/2026'."""
    try:
        momento = datetime.strptime(texto, "%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError):
        return ""
    if momento.date() == date.today():
        return f"La última fue hoy a las {momento:%H:%M}."
    return f"La última fue el {momento:%d/%m/%Y}."


def resumen():
    """Frase corta para decir en voz alta: hoy y total histórico."""
    datos = _cargar()
    total = datos["total"]

    if total["peticiones"] == 0:
        return "Todavía no has gastado ninguna petición en Groq."

    tokens_total = total["entrada"] + total["salida"]
    hoy = datos["dias"].get(date.today().isoformat(),
                            {"peticiones": 0, "entrada": 0, "salida": 0})

    if hoy["peticiones"] == total["peticiones"]:
        texto = f"Llevas {total['peticiones']} peticiones en total, {tokens_total} tokens."
    elif hoy["peticiones"]:
        tokens_hoy = hoy["entrada"] + hoy["salida"]
        texto = (f"Hoy llevas {hoy['peticiones']} peticiones y {tokens_hoy} tokens. "
                 f"En total, {total['peticiones']} peticiones y {tokens_total} tokens.")
    else:
        texto = (f"Hoy todavía no has hecho ninguna petición. "
                 f"En total llevas {total['peticiones']} peticiones y {tokens_total} tokens.")

    cierre = _cuando(datos.get("ultima", ""))
    texto = f"{texto} {cierre}".strip()

    limite = int(getattr(settings, "LIMITE_TOKENS_DIA", 0) or 0)
    if limite:
        usados = hoy["entrada"] + hoy["salida"]
        texto += f" Te quedan {max(0, limite - usados)} tokens del límite de hoy."
    return texto


def detalle_dias():
    """Lista de días ordenada de más reciente a más antiguo (para la consola)."""
    return sorted(_cargar()["dias"].items(), reverse=True)


if __name__ == "__main__":
    datos = _cargar()
    print(f"Archivo: {ARCHIVO}")
    print(f"Total: {datos['total']['peticiones']} peticiones, "
          f"{datos['total']['entrada']} tokens de entrada, "
          f"{datos['total']['salida']} de salida")
    print("-" * 58)
    for dia, valores in detalle_dias():
        total_dia = valores["entrada"] + valores["salida"]
        print(f"{dia}  {valores['peticiones']:4d} peticiones  {total_dia:7d} tokens "
              f"({valores['entrada']} ent / {valores['salida']} sal)")
    print("-" * 58)
    print(resumen())
