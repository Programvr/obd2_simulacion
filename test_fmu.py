"""Prueba el OBDReplay.fmu sin MATLAB usando FMPy.

    python test_fmu.py

Simula la ventana t=270-350 s de la captura (donde ya hay datos de
motor: el primer rpm del log aparece en t=279 s), imprime las salidas
y, si matplotlib está instalado, abre una gráfica con las señales.
"""

import fmpy

result = fmpy.simulate_fmu(
    "OBDReplay.fmu",
    start_time=270.0,
    stop_time=350.0,
    step_size=1.0,
    output=["rpm", "speed", "coolant_temp", "elm_voltage"],
)
print("rows:", len(result))
print("t:      ", result["time"][:5], "...")
print("rpm:    ", result["rpm"][:10])
print("speed:  ", result["speed"][:10])
print("coolant:", result["coolant_temp"][:10])
print("volt:   ", result["elm_voltage"][:10])

try:
    import matplotlib.pyplot as plt
except ImportError:
    print("\nPara graficar: pip install matplotlib")
else:
    fig, axs = plt.subplots(4, 1, sharex=True, figsize=(9, 8))
    axs[0].plot(result["time"], result["rpm"])
    axs[0].set_ylabel("rpm")
    axs[1].plot(result["time"], result["speed"])
    axs[1].set_ylabel("km/h")
    axs[2].plot(result["time"], result["coolant_temp"])
    axs[2].set_ylabel("coolant °C")
    axs[3].plot(result["time"], result["elm_voltage"])
    axs[3].set_ylabel("voltaje")
    axs[3].set_xlabel("tiempo de simulación (s)")
    plt.suptitle("OBDReplay.fmu — captura real t=270-350 s")
    plt.tight_layout()
    plt.show()
