"""Tablas de las pruebas P13 (modelo del medio en decibelios) y P14
(enrutador estricto, más cercano a batman-adv).

Lee los lotes de reportes/ y escribe en Plantilla/MainMatter/Cap5/tablas/:
  - medio_enlaces.tex: los enlaces entre Gateway del despliegue de referencia
    con el medio lineal y con el medio en dB;
  - sensibilidad_medio.tex: P4 y P8 con el medio lineal (lotes oficiales) y
    con el medio en dB (lotes sensibilidad_medio y robustez_db);
  - estricto.tex: P4, P7 y P8 con el enrutador actual y con el estricto.

    venv/bin/python -m analysis.sensibilidad
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from analysis.capitulo5 import (diferencia_pareada, leer_corridas,  # noqa: E402
                                leer_resumen, p_pareada, ultimo_lote)
from sim.config_loader import load_scenario  # noqa: E402
from sim.radio import fiabilidad  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLAS = os.path.join(RAIZ, "Plantilla", "MainMatter", "Cap5", "tablas")
CABECERA = "% Generada por analysis/sensibilidad.py; no editar a mano.\n"


def _m(entrada, clave, dec=3):
    v = entrada["metricas"].get(clave, {}) if "metricas" in entrada else {}
    media = v.get("media")
    return "--" if media is None else f"{media:.{dec}f}"


def _piso(y, piso_h=10.0, n_pisos=3):
    return max(1, min(n_pisos, int(y // piso_h) + 1))


def tabla_enlaces():
    esc = load_scenario(os.path.join(RAIZ, "escenarios", "fallos",
                                     "cobertura_edificio.txt"))
    cfg = {"rango_comm": 12, "falloff": 0.5, "perdida_base": 0.02,
           "floor_atten": 0.8}
    cfg.update(esc.get("medium", {}))
    db = dict(cfg, modelo_medio="log_distancia")
    g = {n["id"]: (n["x"], n["y"]) for n in esc["nodes"] if n["role"] == "G"}
    filas = []
    ids = sorted(g)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            (xa, ya), (xb, yb) = g[a], g[b]
            d = math.hypot(xa - xb, ya - yb)
            df = abs(_piso(ya) - _piso(yb))
            r1, r2 = fiabilidad(d, df, cfg), fiabilidad(d, df, db)
            if r1 > 0 or r2 > 0:
                filas.append(f"G{a}--G{b} & {d:.1f} & {df} & {r1:.2f} & {r2:.2f} \\\\")
    texto = (CABECERA + "\\begin{tabular}{lcccc}\n\\hline\n"
             "Enlace & $d$ (m) & $\\Delta f$ & Lineal & En dB \\\\\n\\hline\n"
             + "\n".join(filas) + "\n\\hline\n\\end{tabular}\n")
    return texto


def _fila(nombre, lin, db, claves):
    return (nombre + " & " + " & ".join(
        f"{_m(lin, c, d)} & {_m(db, c, d)}" for c, d in claves) + " \\\\")


def tabla_medio():
    lin = leer_resumen(ultimo_lote("capitulo5_fallos"))
    db = leer_resumen(ultimo_lote("sensibilidad_medio"))
    claves = [("tiempo_particionado_s", 1), ("cobertura_media", 3),
              ("tiempo_reconvergencia_rutas_s", 1), ("tasa_entrega", 3)]
    filas = [_fila(e.replace("_", "\\_"), lin[e], db[e + "_db"], claves)
             for e in ("cobertura_edificio", "fallo_redundante", "fallo_puente",
                       "fallo_borde", "fallo_cascada")]
    rl = leer_resumen(ultimo_lote("robustez"))
    rd = leer_resumen(ultimo_lote("robustez_db"))
    c2 = [("tiempo_particionado_s", 1), ("cobertura_media", 3),
          ("entrega_datos", 3), ("tasa_entrega", 3)]
    filas2 = [_fila(f"robustez, {e}", rl[e], rd[e + "_db"], c2)
              for e in ("azar", "dirigida")]
    cab = ("\\begin{tabular}{l" + "cc" * 4 + "}\n\\hline\n"
           " & \\multicolumn{2}{c}{Partida (s)} & \\multicolumn{2}{c}{Cobertura}"
           " & \\multicolumn{2}{c}{%s} & \\multicolumn{2}{c}{Entrega del radio} \\\\\n"
           "Escenario" + " & Lineal & dB" * 4 + " \\\\\n\\hline\n")
    texto = (CABECERA + cab % "Rutas (s)" + "\n".join(filas) + "\n\\hline\n"
             + " & \\multicolumn{2}{c}{} & \\multicolumn{2}{c}{} & "
             "\\multicolumn{2}{c}{Entrega de datos} & \\multicolumn{2}{c}{} \\\\\n"
             + "\n".join(filas2) + "\n\\hline\n\\end{tabular}\n")
    return texto


def tabla_estricto():
    pares = [("capitulo5_fallos", "capitulo5_fallos_estricto",
              [("tiempo_reconvergencia_rutas_s", 1), ("exactitud_conocimiento", 3),
               ("t_primera_alerta_s", 1)]),
             ("robustez", "robustez_estricto",
              [("entrega_datos", 3), ("perdida_bucle", 3),
               ("exactitud_conocimiento", 3)]),
             ("movilidad_datos", "movilidad_datos_estricto",
              [("entrega_datos", 3), ("perdida_bucle", 3),
               ("exactitud_conocimiento", 3)])]
    bloques = []
    for oficial, estricto, claves in pares:
        a = leer_resumen(ultimo_lote(oficial))
        b = leer_resumen(ultimo_lote(estricto))
        nombres = {"tiempo_reconvergencia_rutas_s": "Rutas (s)",
                   "exactitud_conocimiento": "Exactitud",
                   "t_primera_alerta_s": "1.ª alerta (s)",
                   "entrega_datos": "Entrega", "perdida_bucle": "Bucles"}
        cab = (" & " + " & ".join(f"\\multicolumn{{2}}{{c}}{{{nombres[c]}}}"
                                  for c, _ in claves) + " \\\\\n"
               + f"\\texttt{{{oficial.replace('_', chr(92) + '_')}}}"
               + " & Actual & Estricto" * len(claves) + " \\\\\n\\hline\n")
        filas = [_fila(ea.replace("_trafico6", "").replace("_", "\\_"),
                       a[ea], b[eb], claves)
                 for ea, eb in zip(a, b)]
        bloques.append(cab + "\n".join(filas))
    return (CABECERA + "\\begin{tabular}{l" + "cc" * 3 + "}\n\\hline\n"
            + "\n\\hline\n".join(bloques) + "\n\\hline\n\\end{tabular}\n")


def diferencias():
    """Diferencias pareadas que cita el texto (imprime; no hay tabla)."""
    salida = []
    c = leer_corridas(ultimo_lote("robustez_db"))
    salida.append(("P13 azar - dirigida, entrega (dB)",
                   diferencia_pareada(c, "azar_db", "dirigida_db", "entrega_datos"),
                   p_pareada(c, "azar_db", "dirigida_db", "entrega_datos")))
    salida.append(("P13 azar - dirigida, cobertura (dB)",
                   diferencia_pareada(c, "azar_db", "dirigida_db", "cobertura_media"),
                   p_pareada(c, "azar_db", "dirigida_db", "cobertura_media")))
    c = leer_corridas(ultimo_lote("robustez_estricto"))
    k = list(c)
    salida.append(("P14 azar - dirigida, entrega (estricto)",
                   diferencia_pareada(c, k[0], k[1], "entrega_datos"),
                   p_pareada(c, k[0], k[1], "entrega_datos")))
    c = leer_corridas(ultimo_lote("movilidad_datos_estricto"))
    for esc in ("base", "colapso_progresivo", "denso"):
        for otro in ("seguir", "repartir"):
            a = next(x for x in c if x.startswith(esc + "_descentralizada"))
            b = next(x for x in c if x.startswith(esc + "_" + otro))
            salida.append((f"P14 {esc}: descentralizada - {otro}",
                           diferencia_pareada(c, a, b, "entrega_datos"),
                           p_pareada(c, a, b, "entrega_datos")))
    for nombre, (m, h, n), p in salida:
        print(f"{nombre:<48} {m:+.3f}  IC [{m - h:+.3f}, {m + h:+.3f}]  n={n}  p={p:.2g}")


def main():
    os.makedirs(TABLAS, exist_ok=True)
    for archivo, texto in (("medio_enlaces.tex", tabla_enlaces()),
                           ("sensibilidad_medio.tex", tabla_medio()),
                           ("estricto.tex", tabla_estricto())):
        with open(os.path.join(TABLAS, archivo), "w", encoding="utf-8") as f:
            f.write(texto)
        print("escrita", archivo)
    diferencias()


if __name__ == "__main__":
    main()
