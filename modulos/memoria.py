import json
import re
import unicodedata
from datetime import datetime
from pathlib import Path

from config import settings

ARCHIVO = settings.ARCHIVO_MEMORIA
MAX_DATOS = 100


def _normalizar(texto):
    """Minúsculas y sin tildes, para que 'Perro' y 'perró' cuenten igual."""
    texto = unicodedata.normalize("NFD", str(texto).lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def _clave(texto):
    return re.sub(r"[^a-z0-9]+", "_", _normalizar(texto)).strip("_")[:40]


def _cargar():
    try:
        datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        return datos if isinstance(datos, dict) else {}
    except Exception:
        return {}


def _guardar(datos):
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVO.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")


def _valor(entrada):
    return entrada.get("valor", "") if isinstance(entrada, dict) else str(entrada)


def guardar_dato(clave, valor):
    """Guarda un dato con nombre ('nombre' -> 'Salah'). Si ya existía, lo sobrescribe."""
    clave = _clave(clave)
    valor = str(valor or "").strip()[:300]
    if not clave or not valor:
        return "No he entendido qué tengo que recordar."
    try:
        datos = _cargar()
        if clave not in datos and len(datos) >= MAX_DATOS:
            return "Ya tengo demasiados datos guardados."
        datos[clave] = {"valor": valor, "fecha": datetime.now().strftime("%d/%m/%Y")}
        _guardar(datos)
        return "Vale, lo recordaré."
    except Exception as e:
        print(f"Error guardando el dato: {e}")
        return "No he podido guardarlo."


def olvidar_dato(referencia):
    datos = _cargar()
    if not datos:
        return "No tengo ningún dato tuyo guardado."

    clave = _clave(referencia)
    if not clave:
        return "No sé qué dato quieres que olvide."

    try:
        if clave in datos:
            elegido = clave
        else:
            palabras = [p for p in clave.split("_") if len(p) >= 3]
            candidatos = [k for k, v in datos.items()
                          if any(p in k.split("_") or p in _normalizar(_valor(v)) for p in palabras)]
            if not candidatos:
                return "No encuentro ese dato."
            if len(candidatos) > 1:
                return f"Hay {len(candidatos)} datos que encajan, dime cuál quieres que olvide."
            elegido = candidatos[0]

        del datos[elegido]
        _guardar(datos)
        return f"Vale, he olvidado {elegido.replace('_', ' ')}."
    except Exception as e:
        print(f"Error olvidando el dato: {e}")
        return "No he podido olvidarlo."


def datos_del_usuario():
    """Lo que Jarvis sabe del usuario, en texto, para dárselo al modelo al conversar."""
    return "\n".join(f"- {k.replace('_', ' ')}: {_valor(v)}" for k, v in _cargar().items())


# ------------------------------------------------------------------ memoria automática
# Lo que se puede deducir de una frase normal, sin que diga "recuerda que...".
_PATRONES = [
    (r"\bme llamo ([a-záéíóúñ][a-záéíóúñ]{1,25})", "nombre"),
    (r"\bmi nombre es ([a-záéíóúñ][a-záéíóúñ]{1,25})", "nombre"),
    (r"\bvivo en ([^.,;!?]{2,40})", "vive_en"),
    (r"\bmi cumpleaños es (?:el )?([^.,;!?]{2,30})", "cumpleanos"),
    (r"\btengo (\d{1,2}) años\b", "edad"),
    (r"\btrabajo en ([^.,;!?]{2,40})", "trabajo"),
    (r"\bmi (perro|gato|hermano|hermana|madre|padre|mujer|marido|novia|novio|hijo|hija) "
     r"se llama ([a-záéíóúñ][a-záéíóúñ]{1,25})", None),
]

ARCHIVO_CORRECCIONES = settings.CARPETA_DATOS / "correcciones.json"
MAX_CORRECCIONES = 10


def guardar_automatico(texto):
    """Saca datos personales de una frase normal y los guarda. Devuelve lo guardado."""
    guardados = []
    bajo = str(texto or "").lower()
    actuales = _cargar()

    for patron, clave in _PATRONES:
        coincidencia = re.search(patron, bajo)
        if not coincidencia:
            continue
        if clave is None:  # "mi perro se llama Toby" -> clave "perro"
            clave = coincidencia.group(1)
            valor = coincidencia.group(2).strip()
        else:
            valor = coincidencia.group(1).strip()
        valor = valor.strip(" ,.;!?")
        if not valor:
            continue
        if clave in actuales and _normalizar(_valor(actuales[clave])) == _normalizar(valor):
            continue  # ya lo sabía
        guardar_dato(clave, valor)
        guardados.append((clave, valor))

    if guardados:
        print(f"[memoria] aprendido: {guardados}")
    return guardados


def _es_correccion(texto):
    """True si el usuario está corrigiendo algo que dijo Jarvis."""
    bajo = _normalizar(texto).strip()
    señales = ("te equivocas", "estas equivocado", "estas equivocada", "no es asi",
               "te has confundido", "eso no es", "no era eso", "no es correcto")
    if any(s in bajo for s in señales):
        return True
    # "no, la capital es Lisboa" / "no, es al revés": un "no," seguido de una afirmación.
    if re.match(r"^no[,;: ]+\S", bajo) and re.search(
            r"\b(es|son|era|eran|fue|esta|estan|tiene|hay|se llama)\b", bajo):
        return True
    return bool(re.match(r"^no[,;: ]+(es|era|son|esta|estan)\b", bajo))


def anotar_correccion(texto):
    """Guarda la corrección para no volver a equivocarse igual. Devuelve True si la anotó."""
    if not _es_correccion(texto):
        return False
    frase = str(texto or "").strip()[:200]
    try:
        lista = correcciones()
        if any(frase == c.get("texto") for c in lista):
            return False
        lista.append({"texto": frase, "fecha": datetime.now().strftime("%d/%m/%Y")})
        ARCHIVO_CORRECCIONES.parent.mkdir(parents=True, exist_ok=True)
        ARCHIVO_CORRECCIONES.write_text(
            json.dumps(lista[-MAX_CORRECCIONES:], ensure_ascii=False, indent=2),
            encoding="utf-8")
        print(f"[memoria] corrección anotada: {frase[:60]}")
        return True
    except Exception as e:  # noqa: BLE001
        print(f"No pude anotar la corrección: {e}")
        return False


def correcciones():
    """Últimas correcciones del usuario (lista de dicts con 'texto' y 'fecha')."""
    try:
        lista = json.loads(ARCHIVO_CORRECCIONES.read_text(encoding="utf-8"))
        return lista if isinstance(lista, list) else []
    except Exception:  # noqa: BLE001
        return []


def texto_correcciones():
    """Correcciones en texto, para el prompt."""
    lista = correcciones()
    if not lista:
        return ""
    return "\n".join(f"- {c.get('texto', '')}" for c in lista[-5:])