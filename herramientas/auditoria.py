"""Auditoría del proyecto: qué falta, qué sobra y qué está incoherente.

    python herramientas/auditoria.py

Comprueba:
  1. Paquetes que se importan y no están en requirements.txt.
  2. Ajustes de settings.py que se usan y no existen (petaría en ejecución), y viceversa.
  3. Acciones del prompt del cerebro que no tienen código que las atienda.
  4. Archivos sin test propio.
  5. Restos en la raíz y carpetas __pycache__.
  6. Marcas TODO/FIXME.
  7. Documentación: piezas nuevas que no salen en README o en COMANDOS.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
LOCALES = {"modulos", "config", "jarvis_orb", "herramientas", "tests", "main",
           "example_main", "datos"}
STDLIB = set(sys.stdlib_module_names)

MAPA_PAQUETES = {
    "speech_recognition": "SpeechRecognition",
    "dotenv": "python-dotenv",
    "fish_audio_sdk": "fish-audio-sdk",
    "OpenGL": "PyOpenGL",
    "pyaudio": "pyaudio",
    "ormsgpack": "ormsgpack",
    "PIL": "Pillow",
}

# Herramientas de documentación: sus dependencias no son del asistente.
ARCHIVOS_DEV = {"crear_guia.py"}

# Piezas que deben aparecer en la documentación
DOCUMENTABLES = {
    "Telegram": ("telegram", "Telegram"),
    "Agenda": ("agenda", "Agenda"),
    "Dictado": ("dictado", "Dictado"),
    "Google Calendar": ("google_calendar", "Google Calendar"),
    "Cine": ("cine", "Cine"),
    "Juegos": ("launchers", "Juegos"),
    "Panel de ajustes": ("ajustes", "Panel de ajustes"),
    "Prueba general": ("prueba_general", "prueba_general"),
    "Wake-on-LAN": ("wol", "Wake-on-LAN"),
    "Portero": ("portero", "portero"),
}


def archivos_py():
    for archivo in RAIZ.rglob("*.py"):
        if "__pycache__" in archivo.parts or ".verify_tmp" in archivo.parts:
            continue
        yield archivo


def usos_imports():
    usos = {}
    for archivo in archivos_py():
        if archivo.name in ARCHIVOS_DEV:
            continue
        try:
            arbol = ast.parse(archivo.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Import):
                for alias in nodo.names:
                    usos.setdefault(alias.name.split(".")[0], set()).add(archivo)
            elif isinstance(nodo, ast.ImportFrom) and not nodo.level and nodo.module:
                usos.setdefault(nodo.module.split(".")[0], set()).add(archivo)
    return usos


def revisar_requirements():
    usos = usos_imports()
    terceros = {MAPA_PAQUETES.get(m, m) for m in usos if m not in STDLIB and m not in LOCALES}
    lineas = [l.strip() for l in (RAIZ / "requirements.txt").read_text(encoding="utf-8").splitlines()
              if l.strip() and not l.startswith("#")]
    listados = {re.split(r"[=<>!~ ]", l, maxsplit=1)[0].lower() for l in lineas}
    faltan = sorted(p for p in terceros if p.lower() not in listados)
    print("1) REQUIREMENTS")
    print("   faltan:", ", ".join(faltan) or "(nada)")
    return faltan


def revisar_ajustes():
    texto = (RAIZ / "config" / "settings.py").read_text(encoding="utf-8")
    definidos = set(re.findall(r"^([A-Z][A-Z0-9_]+)\s*=", texto, re.M))

    usados = set()
    for archivo in archivos_py():
        if archivo.name == "test_cerebro_prompt.py":
            continue  # menciona un ajuste de ejemplo en un comentario
        contenido = archivo.read_text(encoding="utf-8", errors="replace")
        usados |= set(re.findall(r"settings\.([A-Z][A-Z0-9_]+)", contenido))
        usados |= set(re.findall(r'getattr\(\s*settings\s*,\s*"([A-Z][A-Z0-9_]+)"', contenido))

    inexistentes = sorted(usados - definidos)
    sin_usar = sorted(definidos - usados)
    print("\n2) AJUSTES")
    print("   usados y NO definidos (peta):", ", ".join(inexistentes) or "(ninguno)")
    print("   definidos y sin usar:", ", ".join(sin_usar) or "(ninguno)")
    return inexistentes


def revisar_prompt():
    texto = (RAIZ / "modulos" / "cerebro.py").read_text(encoding="utf-8")
    inicio = texto.index("PLANTILLA_INSTRUCCIONES")
    primeras = texto.index('"""', inicio)
    fin = texto.index('"""', primeras + 3) + 3
    plantilla, codigo = texto[:fin], texto[fin:]
    acciones = set(re.findall(r'"accion":\s*"([a-z_]+)"', plantilla))
    # "desconocido" es el cajón de sastre, no necesita rama
    faltan = sorted(a for a in acciones - {"desconocido"} if f'"{a}"' not in codigo)
    print("\n3) CEREBRO")
    print(f"   {len(acciones)} acciones en el prompt; sin código:", ", ".join(faltan) or "(ninguna)")
    return faltan


def revisar_tests():
    """Qué módulos usa (importa) algún test, sin depender del nombre del archivo."""
    modulos = {a.stem for a in (RAIZ / "modulos").glob("*.py") if a.stem != "__init__"}
    herramientas = {a.stem for a in (RAIZ / "herramientas").glob("*.py")}
    alcanzados = set()
    archivos_test = list((RAIZ / "tests").glob("test_*.py"))

    for archivo in archivos_test:
        try:
            arbol = ast.parse(archivo.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.ImportFrom) and nodo.module:
                partes = nodo.module.split(".")
                if partes[0] in ("modulos", "herramientas") and len(partes) >= 2:
                    alcanzados.add(partes[1])
                for alias in nodo.names:
                    alcanzados.add(alias.name)
            elif isinstance(nodo, ast.Import):
                for alias in nodo.names:
                    partes = alias.name.split(".")
                    if partes[0] in ("modulos", "herramientas") and len(partes) >= 2:
                        alcanzados.add(partes[1])

    sin_tests = sorted((modulos | herramientas) - alcanzados
                       - {Path(nombre).stem for nombre in ARCHIVOS_DEV})
    print("\n4) TESTS")
    print(f"   {len(archivos_test)} archivos de test; sin test que los use:",
          ", ".join(sin_tests) or "(nada)")
    return sin_tests


def revisar_restos():
    sueltos = sorted(a.name for a in RAIZ.iterdir()
                     if a.is_file() and (a.name.startswith("_") or a.name.startswith(".")))
    pycache = len(list(RAIZ.rglob("__pycache__")))
    print("\n5) RESTOS")
    print("   en la raíz:", ", ".join(sueltos) or "(nada)")
    print(f"   carpetas __pycache__: {pycache}")
    return sueltos, pycache


def revisar_pendientes():
    marcas = []
    for archivo in archivos_py():
        if archivo.name == "auditoria.py":
            continue
        for numero, linea in enumerate(archivo.read_text(encoding="utf-8", errors="replace")
                                      .splitlines(), 1):
            if re.search(r"\b(TODO|FIXME|XXX|HACK)\b", linea):
                marcas.append(f"{archivo.relative_to(RAIZ)}:{numero}")
    print("\n6) PENDIENTES EN EL CÓDIGO")
    print("   " + (", ".join(marcas) if marcas else "(ninguno)"))
    return marcas


def revisar_docs():
    readme = (RAIZ / "README.md").read_text(encoding="utf-8").lower()
    comandos = (RAIZ / "COMANDOS_JARVIS.txt").read_text(encoding="utf-8").lower()
    faltan = []
    print("\n7) DOCUMENTACIÓN")
    for etiqueta, (_, palabra) in DOCUMENTABLES.items():
        en_readme = palabra.lower() in readme
        en_comandos = palabra.lower() in comandos
        if not en_readme:
            faltan.append(f"{etiqueta} (README)")
        print(f"   {etiqueta:18} README={'sí' if en_readme else 'NO':3} "
              f"COMANDOS={'sí' if en_comandos else 'NO'}")
    return faltan


def revisar_copias():
    """La copia de seguridad no debe intentar empaquetar carpetas problemáticas."""
    texto = (RAIZ / "herramientas" / "copia_seguridad.py").read_text(encoding="utf-8")
    bloque = texto[texto.index("CARPETAS_EXCLUIDAS"):texto.index("SUFIJOS_EXCLUIDOS")]
    obligatorias = {"__pycache__", "logs", ".verify_tmp", ".venv"}
    faltan = sorted(c for c in obligatorias if f'"{c}"' not in bloque)
    print("\n8) COPIA DE SEGURIDAD")
    print("   exclusiones que faltan:", ", ".join(faltan) or "(ninguna)")
    return faltan


def revisar_datos_doc():
    """Todo archivo que escribe Jarvis en datos/ debe estar en datos/README.md."""
    readme = (RAIZ / "datos" / "README.md").read_text(encoding="utf-8").lower()
    nombres = set()
    for archivo in archivos_py():
        if "tests" in archivo.parts:
            continue  # los tests usan archivos temporales (_agenda_test.json...)
        contenido = archivo.read_text(encoding="utf-8", errors="replace")
        nombres |= set(re.findall(r'"([a-z_]+\.json)"', contenido))
        nombres |= set(re.findall(r'"(latido\.txt|cerrado\.txt)"', contenido))
    # ajustes_usuario.json vive en config/, no en datos/
    nombres.discard("ajustes_usuario.json")
    sin_doc = sorted(n for n in nombres if not n.startswith("_") and n not in readme)
    print("\n9) DATOS DOCUMENTADOS")
    print("   archivos sin documentar:", ", ".join(sin_doc) or "(ninguno)")
    return sin_doc


def revisar_panel():
    """Ajustes simples que no están en el panel (informativo)."""
    sys.path.insert(0, str(RAIZ))
    from herramientas import ajustes as modulo_ajustes
    from config import settings

    panel = set(modulo_ajustes.CLAVES)
    texto = (RAIZ / "config" / "settings.py").read_text(encoding="utf-8")
    definidos = set(re.findall(r"^([A-Z][A-Z0-9_]+)\s*=", texto, re.M))
    fuera = []
    for clave in sorted(definidos - panel):
        if clave.startswith(("ARCHIVO_", "CARPETA_", "RUTA_")):
            continue  # son rutas: no se cambian desde una casilla
        valor = getattr(settings, clave, None)
        if isinstance(valor, (bool, int, float, str)) and not isinstance(valor, type(None)):
            fuera.append(clave)
    print("\n10) PANEL DE AJUSTES")
    print("   ajustes simples fuera del panel:", ", ".join(fuera) or "(ninguno)")
    return []


def revisar_env():
    """Variables de entorno usadas en el código y que deben estar documentadas."""
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    # Variables que pone Windows: no hay que documentarlas.
    sistema = {"APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "USERPROFILE", "TEMP", "TMP",
               "PATH", "WINDIR", "SYSTEMROOT", "COMPUTERNAME", "USERNAME", "HOMEDRIVE",
               "HOMEPATH", "NUMBER_OF_PROCESSORS", "PROCESSOR_IDENTIFIER"}
    claves = set()
    for archivo in archivos_py():
        contenido = archivo.read_text(encoding="utf-8", errors="replace")
        claves |= set(re.findall(r'os\.getenv\(\s*"([A-Z][A-Z0-9_]+)"', contenido))
        claves |= set(re.findall(r'os\.environ\.get\(\s*"([A-Z][A-Z0-9_]+)"', contenido))
    sin_doc = sorted(c for c in claves - sistema if c not in readme)
    print("\n11) VARIABLES DE ENTORNO")
    print("   usadas y no documentadas:", ", ".join(sin_doc) or "(ninguna)")
    return sin_doc


def main():
    print("AUDITORÍA DEL PROYECTO JARVIS")
    print("=" * 64)
    problemas = []
    problemas += [f"requirements: {p}" for p in revisar_requirements()]
    problemas += [f"ajuste inexistente: {p}" for p in revisar_ajustes()]
    problemas += [f"acción sin código: {p}" for p in revisar_prompt()]
    revisar_tests()
    revisar_restos()
    revisar_pendientes()
    problemas += [f"docs: {p}" for p in revisar_docs()]
    problemas += [f"copias: falta excluir {p}" for p in revisar_copias()]
    problemas += [f"datos sin documentar: {p}" for p in revisar_datos_doc()]
    revisar_panel()
    problemas += [f"variable sin documentar: {p}" for p in revisar_env()]

    print("\n" + "=" * 64)
    if problemas:
        print("COSAS A ARREGLAR:")
        for problema in problemas:
            print("  -", problema)
    else:
        print("Todo coherente: nada pendiente.")
    return 0 if not problemas else 1


if __name__ == "__main__":
    sys.exit(main())
