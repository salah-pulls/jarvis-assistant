import subprocess
import threading
import ctypes
import time

_SCRIPT = r"""
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}
[Windows.Devices.Radios.Radio,Windows.System.Devices,ContentType=WindowsRuntime] | Out-Null
[Windows.Devices.Radios.RadioAccessStatus,Windows.System.Devices,ContentType=WindowsRuntime] | Out-Null
Await ([Windows.Devices.Radios.Radio]::RequestAccessAsync()) ([Windows.Devices.Radios.RadioAccessStatus]) | Out-Null
$radios = Await ([Windows.Devices.Radios.Radio]::GetRadiosAsync()) ([System.Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]])
$radio = $radios | Where-Object { $_.Kind -eq '__TIPO__' }
if (-not $radio) { 'SIN_RADIO'; exit }
$resultado = Await ($radio.SetStateAsync('__ESTADO__')) ([Windows.Devices.Radios.RadioAccessStatus])
$resultado.ToString()
"""

_TIPOS = {"wifi": "WiFi", "bluetooth": "Bluetooth"}


def cambiar_radio(nombre, encender):
    """Enciende o apaga el wifi o el bluetooth. Devuelve (ok, mensaje_de_error)."""
    tipo = _TIPOS.get(nombre)
    if not tipo:
        return False, "Eso no lo sé encender ni apagar."

    script = _SCRIPT.replace("__TIPO__", tipo).replace("__ESTADO__", "On" if encender else "Off")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", script],
                           capture_output=True, text=True, timeout=30)
        lineas = r.stdout.strip().splitlines()
        salida = lineas[-1].strip() if lineas else ""
        if not salida:
            print(f"PowerShell no devolvió nada. Error: {r.stderr.strip()[:300]}")
    except Exception as e:
        print(f"Error cambiando {nombre}: {e}")
        return False, f"No he podido cambiar el {nombre}."

    if salida == "Allowed":
        return True, ""
    if salida == "SIN_RADIO":
        return False, f"Este ordenador no tiene {nombre}."
    print(f"Resultado inesperado: {salida}")
    return False, f"Windows no me ha dejado cambiar el {nombre}."


_pendientes = {}


def programar_encendido(nombre, minutos):
    """Vuelve a encender el wifi/bluetooth pasado un tiempo (en segundo plano)."""
    def encender():
        _pendientes.pop(nombre, None)
        cambiar_radio(nombre, True)

    temporizador = threading.Timer(minutos * 60, encender)
    temporizador.daemon = True
    temporizador.start()
    _pendientes[nombre] = temporizador


def restaurar_pendientes():
    """Si Jarvis se cierra con el wifi/bluetooth apagado por temporizador, lo enciende ya."""
    for nombre, temporizador in list(_pendientes.items()):
        temporizador.cancel()
        cambiar_radio(nombre, True)
    _pendientes.clear()

# ---------------------------------------------------------------------------
# VOLUMEN (simula las teclas de volumen del teclado)
# ---------------------------------------------------------------------------
_VK_SILENCIO = 0xAD
_VK_BAJAR = 0xAE
_VK_SUBIR = 0xAF
_KEYEVENTF_KEYUP = 0x0002
_PORCENTAJE_POR_PULSACION = 2  # cada pulsación mueve un 2 % en Windows


def _pulsar(tecla, veces=1):
    user32 = ctypes.windll.user32
    for _ in range(veces):
        user32.keybd_event(tecla, 0, 0, 0)
        user32.keybd_event(tecla, 0, _KEYEVENTF_KEYUP, 0)
        time.sleep(0.01)


def _pulsaciones(porcentaje):
    return max(1, round(porcentaje / _PORCENTAJE_POR_PULSACION))


def volumen_subir(porcentaje=10):
    _pulsar(_VK_SUBIR, _pulsaciones(porcentaje))


def volumen_bajar(porcentaje=10):
    _pulsar(_VK_BAJAR, _pulsaciones(porcentaje))


def volumen_silenciar():
    """Activa o desactiva el silencio (es un interruptor)."""
    _pulsar(_VK_SILENCIO)


def volumen_fijar(nivel):
    """Pone el volumen entre 0 y 100: baja al mínimo y sube hasta el nivel."""
    nivel = max(0, min(100, int(nivel)))
    _pulsar(_VK_BAJAR, 50)
    if nivel:
        _pulsar(_VK_SUBIR, round(nivel / _PORCENTAJE_POR_PULSACION))