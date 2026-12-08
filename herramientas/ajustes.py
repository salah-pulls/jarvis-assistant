"""Panel de ajustes con ventana (tkinter, viene con Python).

    python herramientas/ajustes.py

Los cambios se guardan en `config/ajustes_usuario.json` (no se toca `settings.py`) y se
aplican la próxima vez que arranques Jarvis.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from config import settings  # noqa: E402

ARCHIVO = RAIZ / "config" / "ajustes_usuario.json"

# (clave, etiqueta, tipo, opciones)
#   tipo "bool"   -> casilla
#   tipo "int"    -> número entero (opciones = mínimo, máximo)
#   tipo "float"  -> número decimal (opciones = mínimo, máximo)
#   tipo "texto"  -> texto libre
#   tipo "lista"  -> desplegable (opciones = valores)
GRUPOS = [
    ("Escucha", [
        ("PAUSA_FIN_FRASE", "Silencio para acabar la frase (s)", "float", (0.5, 5.0)),
        ("LIMITE_FRASE", "Duración máxima de una frase (s)", "int", (3, 60)),
        ("CONTINUAR_TRAS_WAKE_WORD", "Intentos extra tras decir «Jarvis»", "int", (0, 5)),
        ("UMBRAL_ENERGIA", "Umbral de voz (si se pone rojo solo, súbelo)", "int", (40, 1000)),
        ("USAR_GROQ_WHISPER", "Transcribir con Groq Whisper", "bool", None),
    ]),
    ("Voz", [
        ("RESPONDER_POR_VOZ", "Contestar hablando", "bool", None),
        ("VOZ_DE_EMERGENCIA", "Voz de Windows si Fish falla", "bool", None),
        ("INTERRUMPIR_POR_VOZ", "Dejarse interrumpir con «para»", "bool", None),
    ]),
    ("Conversación", [
        ("USAR_BUSQUEDA_WEB", "Buscar en internet antes de contestar", "bool", None),
        ("MEMORIA_AUTOMATICA", "Aprender datos y correcciones solo", "bool", None),
        ("MAX_TURNOS_MEMORIA", "Intercambios que recuerda", "int", (1, 20)),
        ("CONVERSACION_RAZONAMIENTO", "Esfuerzo de razonamiento",
         "lista", ("low", "medium", "high")),
        ("CIUDAD", "Ciudad (clima y previsión)", "texto", None),
    ]),
    ("Orbe", [
        ("ORBE_ACTIVADO", "Mostrar el orbe", "bool", None),
        ("ORBE_TAMANO", "Tamaño de la ventana (px)", "int", (200, 600)),
        ("ORBE_MARGEN", "Separación del borde (px)", "int", (0, 200)),
        ("ORBE_FPS", "Fotogramas por segundo", "int", (15, 144)),
        ("ORBE_ESQUINA", "Esquina",
         "lista", ("bottom-left", "bottom-right", "top-left", "top-right")),
        ("ORBE_REACCIONA_AUDIO", "Latir con el micrófono (puede cerrar el programa)",
         "bool", None),
        ("ORBE_MOSTRAR_ESCUCHA", "Ponerse rojo mientras escucha (confunde)", "bool", None),
    ]),
    ("Avisos", [
        ("RECORDATORIOS_ACTIVADOS", "Recordatorios", "bool", None),
        ("TELEGRAM_ACTIVADO", "Bot de Telegram", "bool", None),
        ("TELEGRAM_RESPUESTA_VOZ", "Contestar con nota de voz a una nota de voz",
         "bool", None),
        ("AVISO_ARRANQUE_ACTIVADO", "Avisar al encender el equipo", "bool", None),
        ("AVISOS_APPS_ACTIVADOS", "Avisar al abrir aplicaciones", "bool", None),
        ("VIGILANTE_INTERVALO", "Revisar ventanas cada (s)", "float", (1.0, 30.0)),
    ]),
    ("Atajos", [
        ("ATAJOS_ACTIVADOS", "Usar atajos globales", "bool", None),
        ("ATAJO_ORBE", "Mostrar / ocultar orbe", "texto", None),
        ("ATAJO_CALLAR", "Callar a Jarvis", "texto", None),
        ("ATAJO_PAUSA", "Micrófono on/off", "texto", None),
    ]),
    ("Seguridad y gasto", [
        ("CONFIRMAR_ACCIONES_DELICADAS", "Preguntar antes de cerrar/apagar", "bool", None),
        ("LIMITE_TOKENS_DIA", "Aviso de tokens al día (0 = sin límite)", "int", (0, 1000000)),
    ]),
    ("Avanzado", [
        ("RECARGA_AUTOMATICA", "Reiniciarse solo al cambiar el código", "bool", None),
        ("AVISO_ACTUALIZACION", "Avisar en voz alta de las actualizaciones", "bool", None),
        ("BRIEFING_AL_ARRANCAR", "Contar el día al encenderse", "bool", None),
        ("CORREO_ACTIVADO", "Leer el correo (no leídos)", "bool", None),
        ("CORREO_BRIEFING", "Incluir correos en el resumen del día", "bool", None),
        ("VOLUMEN_PASO", "Cuánto sube/baja el volumen (%)", "int", (1, 50)),
        ("CONVERSACION_MAX_TOKENS", "Tokens máximos por respuesta", "int", (100, 2000)),
        ("RECORDATORIO_POR_DEFECTO_MIN", "Minutos si no se entiende la hora", "int", (1, 60)),
        ("WIFI_REENCENDER_MIN", "Reencender wifi tras (min, 0 = no)", "int", (0, 120)),
        ("MANTENER_COPIAS", "Copias de seguridad a conservar", "int", (1, 60)),
        ("GROQ_MODELO_CEREBRO", "Modelo de las órdenes",
         "lista", ("openai/gpt-oss-20b", "openai/gpt-oss-120b")),
        ("GROQ_MODELO_CHARLA", "Modelo de la conversación",
         "lista", ("openai/gpt-oss-120b", "openai/gpt-oss-20b")),
        ("GROQ_WHISPER_MODELO", "Modelo de transcripción",
         "lista", ("whisper-large-v3-turbo", "whisper-large-v3")),
        ("FISH_MODELO", "Modelo de voz", "texto", None),
    ]),
]

CLAVES = [clave for _, grupo in GRUPOS for clave, *_ in grupo]


# ------------------------------------------------------------------ lógica (sin ventana)
def valores_actuales():
    """Valores que tiene ahora mismo Jarvis."""
    return {clave: getattr(settings, clave) for clave in CLAVES if hasattr(settings, clave)}


def por_defecto():
    """Valores originales de settings.py (sin los cambios del panel)."""
    return getattr(settings, "VALORES_POR_DEFECTO", valores_actuales())


def convertir(clave, valor, tipo, opciones):
    """Convierte y valida un valor del formulario. Lanza ValueError si no vale."""
    if tipo == "bool":
        return bool(valor)

    if tipo in ("int", "float"):
        texto = str(valor).replace(",", ".").strip()
        if not texto:
            raise ValueError(f"{clave}: falta un número")
        numero = float(texto) if tipo == "float" else int(float(texto))
        if opciones:
            minimo, maximo = opciones
            if not minimo <= numero <= maximo:
                raise ValueError(f"{clave}: debe estar entre {minimo} y {maximo}")
        return numero

    if tipo == "lista":
        if opciones and valor not in opciones:
            raise ValueError(f"{clave}: elige una de {', '.join(opciones)}")
        return valor

    texto = str(valor).strip()
    if not texto:
        raise ValueError(f"{clave}: no puede estar vacío")
    return texto


def diferencias(valores):
    """Solo lo que cambia respecto a los valores originales."""
    base = por_defecto()
    cambios = {}
    for clave, valor in valores.items():
        if clave not in base:
            continue
        if valor != base[clave]:
            cambios[clave] = valor
    return cambios


def guardar(valores):
    """Escribe config/ajustes_usuario.json. Devuelve cuántos ajustes cambian."""
    cambios = diferencias(valores)
    ARCHIVO.parent.mkdir(parents=True, exist_ok=True)
    if cambios:
        ARCHIVO.write_text(json.dumps(cambios, ensure_ascii=False, indent=2), encoding="utf-8")
    elif ARCHIVO.exists():
        ARCHIVO.unlink()
    return len(cambios)


def leer_guardados():
    """Lo que hay guardado en el JSON (para comprobar en los tests)."""
    try:
        datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        return datos if isinstance(datos, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def borrar_guardados():
    if ARCHIVO.exists():
        ARCHIVO.unlink()


# ------------------------------------------------------------------ ventana
def main():
    import tkinter as tk
    from tkinter import messagebox, ttk

    actuales = valores_actuales()

    raiz = tk.Tk()
    raiz.title("Ajustes de Jarvis")
    raiz.geometry("620x680")
    raiz.minsize(520, 480)

    cabecera = ttk.Frame(raiz, padding=(12, 10))
    cabecera.pack(fill="x")
    ttk.Label(cabecera, text="Ajustes de Jarvis",
              font=("Segoe UI", 15, "bold")).pack(anchor="w")
    ttk.Label(cabecera, foreground="#666",
              text="Se guardan aparte (config/ajustes_usuario.json). "
                   "Reinicia Jarvis para aplicarlos.").pack(anchor="w")

    contenedor = ttk.Frame(raiz)
    contenedor.pack(fill="both", expand=True)

    lienzo = tk.Canvas(contenedor, borderwidth=0, highlightthickness=0)
    barra = ttk.Scrollbar(contenedor, orient="vertical", command=lienzo.yview)
    lienzo.configure(yscrollcommand=barra.set)
    barra.pack(side="right", fill="y")
    lienzo.pack(side="left", fill="both", expand=True)

    marco = ttk.Frame(lienzo, padding=(14, 6))
    ventana = lienzo.create_window((0, 0), window=marco, anchor="nw")
    marco.bind("<Configure>", lambda e: lienzo.configure(scrollregion=lienzo.bbox("all")))
    lienzo.bind("<Configure>", lambda e: lienzo.itemconfigure(ventana, width=e.width))

    def rueda(evento):
        lienzo.yview_scroll(int(-1 * (evento.delta / 120)), "units")

    lienzo.bind_all("<MouseWheel>", rueda)

    variables = {}

    for titulo, grupo in GRUPOS:
        ttk.Label(marco, text=titulo, font=("Segoe UI", 11, "bold")).pack(
            anchor="w", pady=(12, 4))
        ttk.Separator(marco, orient="horizontal").pack(fill="x", pady=(0, 6))
        for clave, etiqueta, tipo, opciones in grupo:
            valor = actuales.get(clave, "")
            fila = ttk.Frame(marco)
            fila.pack(fill="x", pady=2)

            if tipo == "bool":
                variable = tk.BooleanVar(value=bool(valor))
                ttk.Checkbutton(fila, text=etiqueta, variable=variable).pack(anchor="w")
            else:
                ttk.Label(fila, text=etiqueta, width=42).pack(side="left")
                variable = tk.StringVar(value=str(valor))
                if tipo == "lista":
                    ttk.Combobox(fila, textvariable=variable, values=list(opciones or []),
                                 state="readonly", width=18).pack(side="left")
                elif tipo in ("int", "float") and opciones:
                    ttk.Spinbox(fila, textvariable=variable, from_=opciones[0], to=opciones[1],
                                increment=1 if tipo == "int" else 0.1, width=10).pack(side="left")
                else:
                    ttk.Entry(fila, textvariable=variable, width=26).pack(side="left")
            variables[clave] = (variable, tipo, opciones)

    pie = ttk.Frame(raiz, padding=(12, 10))
    pie.pack(fill="x")

    def al_guardar():
        valores = {}
        for clave, (variable, tipo, opciones) in variables.items():
            try:
                valores[clave] = convertir(clave, variable.get(), tipo, opciones)
            except ValueError as e:
                messagebox.showerror("Revisa ese ajuste", str(e))
                return
        try:
            cuantos = guardar(valores)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("No he podido guardar", str(e))
            return
        if cuantos:
            messagebox.showinfo("Guardado",
                                f"{cuantos} ajuste(s) guardados.\n\n"
                                "Reinicia Jarvis para que se apliquen.")
        else:
            messagebox.showinfo("Sin cambios", "Todo está como los valores por defecto.")

    def al_restaurar():
        if not messagebox.askyesno("Restaurar", "¿Volver a los valores por defecto?"):
            return
        borrar_guardados()
        messagebox.showinfo("Restaurado",
                            "Ajustes por defecto. Reinicia Jarvis para aplicarlos.")
        raiz.destroy()

    ttk.Button(pie, text="Guardar", command=al_guardar).pack(side="right", padx=(8, 0))
    ttk.Button(pie, text="Restaurar", command=al_restaurar).pack(side="right")
    ttk.Button(pie, text="Cerrar", command=raiz.destroy).pack(side="left")

    raiz.mainloop()


if __name__ == "__main__":
    main()
