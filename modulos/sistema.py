import psutil
import json
import subprocess
from functools import lru_cache

def obtener_bateria():
    """Devuelve {'porcentaje', 'cargando'} o None si es un PC de sobremesa."""
    bateria = psutil.sensors_battery()
    if bateria is None:
        return None
    return {"porcentaje": round(bateria.percent), "cargando": bateria.power_plugged}



_SCRIPT_PC = r"""
$cs = Get-CimInstance Win32_ComputerSystem
$csp = Get-CimInstance Win32_ComputerSystemProduct
$os = Get-CimInstance Win32_OperatingSystem
[pscustomobject]@{
    fabricante = $cs.Manufacturer
    modelo = $cs.Model
    version = $csp.Version
    cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name)
    gpu = @(Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name)
    sistema = $os.Caption
} | ConvertTo-Json -Compress
"""

_GENERICOS = {"", "none", "to be filled by o.e.m.", "system version", "system product name",
              "system manufacturer", "default string", "not applicable"}


def _valido(valor):
    return bool(valor) and str(valor).strip().lower() not in _GENERICOS


@lru_cache(maxsize=1)
def descripcion_pc():
    partes = []
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", _SCRIPT_PC],
                           capture_output=True, text=True, timeout=20)
        d = json.loads(r.stdout)

        nombre = d.get("version") if _valido(d.get("version")) else d.get("modelo")
        fabricante = d.get("fabricante") if _valido(d.get("fabricante")) else ""
        if _valido(nombre):
            if fabricante and fabricante.lower() not in str(nombre).lower():
                nombre = f"{fabricante} {nombre}"
            partes.append(f"ordenador {nombre}")

        if _valido(d.get("cpu")):
            partes.append(f"procesador {d['cpu'].strip()}")

        gpus = d.get("gpu") or []
        if isinstance(gpus, str):
            gpus = [gpus]
        if gpus:
            partes.append("gráfica " + " y ".join(g.strip() for g in gpus))

        if _valido(d.get("sistema")):
            partes.append(d["sistema"].strip())
    except Exception as e:
        print(f"No pude leer los datos del PC: {e}")

    partes.append(f"{round(psutil.virtual_memory().total / 1024 ** 3)} GB de RAM")
    return ", ".join(partes)

if __name__ == "__main__":
    print(obtener_bateria())
