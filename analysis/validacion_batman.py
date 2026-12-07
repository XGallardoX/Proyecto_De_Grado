"""Prueba P12: el simulador frente a batman-adv con la misma topología.

La topología, los eventos y el ping están en validacion/topologia.json. El
lado de batman-adv lo corre validacion/emular_batman_adv.sh (con root): deja
el ping de 1 a 5 y la tabla de originadores del nodo 1 de cada repetición. Este
módulo corre lo mismo en el simulador (medio "tabla", con la fiabilidad de
cada enlace igual a 1 - pérdida de netem), mide las mismas cosas en los dos
y escribe la tabla de la tesis.

Para que la comparación sea justa, en el simulador los datos no tienen
reintentos por salto (los veth de la emulación no los tienen): la pérdida de
un salto es la misma para los OGM y para los datos, como en netem.

    venv/bin/python -m analysis.validacion_batman [carpeta_batman_adv]
"""
import glob
import json
import os
import random
import re
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sim.datos as datos  # noqa: E402
from main import DEFAULTS, construir_simulacion, fijar_semilla  # noqa: E402,F401

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOPOLOGIA = os.path.join(RAIZ, "validacion", "topologia.json")
CARPETA_EMULACION = os.path.join(RAIZ, "validacion", "resultados_batman_adv")
TABLA = os.path.join(RAIZ, "Plantilla", "MainMatter", "Cap5", "tablas",
                     "validacion.tex")
SEMILLAS = range(1, 11)


def leer_topologia(ruta=TOPOLOGIA):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def escenario(topo):
    """El escenario del simulador para la topología: Gateway fijos con el
    medio "tabla" y los eventos de caída y vuelta."""
    return {
        "name": "validacion_rombo",
        "medium": {"modelo_medio": "tabla", "enlaces": topo["enlaces"],
                   "rango_comm": 12, "batman_cada": topo["intervalo_ogm_s"]},
        "protocol": {"static": True},
        "nodes": [{"id": n, "role": "G", "x": 4 * i + 2, "y": 5}
                  for i, n in enumerate(topo["nodos"])],
        "events": [{"type": e, "node_id": n, "t": t}
                   for e, n, t in topo["eventos"]],
    }


# ── lo que se mide, igual en los dos lados ──────────────────────────────
def medir(pings, rutas, topo):
    """`pings`: [(t, llegó)] del eco de origen a destino. `rutas`: [(t,
    {destino: siguiente salto})] de la tabla del origen. Devuelve las
    métricas de la prueba P12 (None si no aplica)."""
    ev = {(e, n): t for e, n, t in topo["eventos"]}
    otros = [n for n in topo["nodos"] if n != topo["ping"]["origen"]]
    dest = topo["ping"]["destino"]
    redundante = [n for (e, n) in ev if e == "fail"][0]
    puente = [n for (e, n) in ev if e == "fail"][1]
    t_caida_r, t_vuelta_r = ev[("fail", redundante)], ev[("recover", redundante)]
    t_caida_p, t_vuelta_p = ev[("fail", puente)], ev[("recover", puente)]

    def primero(cond, desde=0.0, lista=pings):
        return next((t for t, x in lista if t >= desde and cond(x)), None)

    def entrega(t0, t1):
        xs = [ok for t, ok in pings if t0 <= t < t1]
        return sum(xs) / len(xs) if xs else None

    t_rutas = next((t for t, tabla in rutas
                    if all(o in tabla for o in otros)), None)
    t_ping = primero(lambda ok: ok)
    hop_antes = next((tabla.get(dest) for t, tabla in reversed(rutas)
                      if t < t_caida_r), None)
    t_cambio = next((t for t, tabla in rutas if t >= t_caida_r
                     and tabla.get(dest) not in (None, redundante)), None)
    t_vuelve_ping = primero(lambda ok: ok, t_vuelta_p)
    con_ruta = [t for t, tabla in rutas if t >= t_caida_p and dest in tabla]
    return {
        "t_rutas_completas": t_rutas,
        "t_primer_eco": t_ping,
        "salto_antes": hop_antes,
        "cambio_de_ruta": None if t_cambio is None else t_cambio - t_caida_r,
        "entrega_estable": entrega(t_ping or 0.0, t_caida_r),
        # desde 1 s después de cada evento, para no contar ecos del borde
        "entrega_sin_redundante": entrega(t_caida_r + 1, t_vuelta_r),
        "entrega_sin_puente": entrega(t_caida_p + 1, t_vuelta_p),
        "vuelta_tras_puente": (None if t_vuelve_ping is None
                               else t_vuelve_ping - t_vuelta_p),
        "ruta_hasta_fin_sin_puente": bool(con_ruta) and any(
            t_caida_p + 5 <= t < t_vuelta_p for t in con_ruta),
        "entrega_total": entrega(0.0, topo["duracion"] + 1),
    }


# ── el simulador ─────────────────────────────────────────────────────────
def correr_simulador(topo, semilla, estricto=False):
    """Una corrida: (pings, rutas) con el mismo formato que la emulación."""
    import main as main_mod
    ruta = os.path.join(RAIZ, "validacion", "_escenario_sim.json")
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(escenario(topo), f)
    fijar_semilla(semilla)
    sim, _ = construir_simulacion(ruta, static=True,
                                  parametros={"batman_estricto": int(estricto)})
    os.remove(ruta)
    origen, dest = topo["ping"]["origen"], topo["ping"]["destino"]
    cada = topo["ping"]["cada"]
    pings, rutas = [], []
    proximo_ping = cada
    proxima_tabla = 1.0
    antes = datos.REINTENTOS_MAC
    datos.REINTENTOS_MAC = 0
    try:
        while sim.t < topo["duracion"] - 1e-9:
            sim.step()
            if sim.t + 1e-9 >= proximo_ping:
                r = sim.datos.enviar(origen, dest, "icmp")
                pings.append((sim.t, bool(r["entregado"])))
                proximo_ping += cada
            if sim.t + 1e-9 >= proxima_tabla:
                rt = sim.nodes[origen].router.routes
                rutas.append((sim.t, {d: e.via_id for d, e in rt.items()}))
                proxima_tabla += 1.0
    finally:
        datos.REINTENTOS_MAC = antes
    del main_mod
    return pings, rutas


# ── la emulación con batman-adv ──────────────────────────────────────────
def leer_emulacion(carpeta, topo):
    """(pings, rutas) de una repetición de emular_batman_adv.sh."""
    with open(os.path.join(carpeta, "t0.txt")) as f:
        t0 = float(f.read().strip())
    cada = topo["ping"]["cada"]
    pings = {}
    with open(os.path.join(carpeta, "ping.txt"), errors="replace") as f:
        for linea in f:
            m = re.search(r"icmp_seq=(\d+)", linea)
            if not m:
                continue
            seq = int(m.group(1))
            ok = "bytes from" in linea
            pings[seq] = pings.get(seq, False) or ok
    # el eco número `seq` sale a los (seq - 1) * cada s del inicio
    pings = sorted(((seq - 1) * cada + cada, ok) for seq, ok in pings.items())
    ip_a_nodo = {}
    for n in topo["nodos"]:
        ip_a_nodo[f"10.9.0.{n}"] = n
    rutas, actual, t = [], None, None
    mac = re.compile(r"([0-9a-f]{2}(?::[0-9a-f]{2}){5})")
    macs = mapa_macs(carpeta, topo)
    with open(os.path.join(carpeta, "originadores.txt"), errors="replace") as f:
        for linea in f:
            if linea.startswith("## "):
                if actual is not None:
                    rutas.append((t, actual))
                t = float(linea.split()[1]) - t0
                actual = {}
                continue
            if actual is None or not linea.lstrip().startswith("*"):
                continue
            # " * <originador> <última vez>s (<tq>) <siguiente salto> [ <iface>]"
            ms = mac.findall(linea)
            if len(ms) >= 2 and ms[0] in macs and ms[1] in macs:
                actual[macs[ms[0]]] = macs[ms[1]]
    if actual is not None:
        rutas.append((t, actual))
    return pings, rutas


def mapa_macs(carpeta, topo):
    """{mac: nodo} a partir de macs.txt, que escribe el script de emulación
    (la MAC de cada interfaz de cada nodo)."""
    ruta = os.path.join(carpeta, "macs.txt")
    macs = {}
    if os.path.exists(ruta):
        with open(ruta) as f:
            for linea in f:
                partes = linea.split()
                if len(partes) == 2:
                    macs[partes[1].lower()] = int(partes[0])
    return macs


# ── resumen y tabla ──────────────────────────────────────────────────────
CLAVES = [
    ("t_rutas_completas", "El nodo 1 conoce a los otros cuatro (s)", 1),
    ("t_primer_eco", "Primer eco que vuelve (s)", 1),
    ("salto_antes", "Siguiente salto hacia 5 antes de la caída de 2", None),
    ("cambio_de_ruta", "Cambio de ruta tras la caída de 2 (s)", 1),
    ("entrega_estable", "Entrega del eco, red completa", 3),
    ("entrega_sin_redundante", "Entrega del eco, con 2 caído", 3),
    ("entrega_sin_puente", "Entrega del eco, con el puente 4 caído", 3),
    ("vuelta_tras_puente", "Primer eco tras la vuelta del puente (s)", 1),
    ("ruta_hasta_fin_sin_puente", "Ruta vieja hacia 5 con el puente caído", None),
    ("entrega_total", "Entrega del eco, toda la prueba", 3),
]


def resumir(medidas):
    """{clave: texto} con media ± desviación (o la moda para lo que no es
    número) de una lista de dicts de medir()."""
    salida = {}
    for clave, _txt, dec in CLAVES:
        vals = [m[clave] for m in medidas if m[clave] is not None]
        if not vals:
            salida[clave] = "no aplica"
        elif dec is None:
            moda = max(set(vals), key=vals.count)
            if isinstance(moda, bool):
                moda = "sí" if moda else "no"
            salida[clave] = f"{moda} ({vals.count(max(set(vals), key=vals.count))}/{len(medidas)})"
        else:
            media = statistics.mean(vals)
            desv = statistics.stdev(vals) if len(vals) > 1 else 0.0
            salida[clave] = f"{media:.{dec}f} ± {desv:.{dec}f}"
    return salida


def escribir_tabla(columnas, ruta=TABLA):
    """columnas: [(título, {clave: texto})]. Tabla LaTeX (generada)."""
    lineas = ["% Generada por analysis/validacion_batman.py; no editar a mano.",
              "\\begin{tabular}{p{5.6cm}" + "p{2.9cm}" * len(columnas) + "}",
              "\\hline",
              "Medida & " + " & ".join(t for t, _ in columnas) + " \\\\",
              "\\hline"]
    for clave, txt, _dec in CLAVES:
        lineas.append(txt + " & " + " & ".join(
            c[clave].replace("±", "$\\pm$") for _, c in columnas) + " \\\\")
    lineas += ["\\hline", "\\end{tabular}", ""]
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    topo = leer_topologia()
    carpeta = argv[0] if argv else CARPETA_EMULACION
    columnas = []
    for estricto, titulo in ((False, "Simulador"),
                             (True, "Simulador, estricto")):
        medidas = [medir(*correr_simulador(topo, s, estricto), topo)
                   for s in SEMILLAS]
        columnas.append((titulo + f" ({len(medidas)} semillas)", resumir(medidas)))
    reps = sorted(glob.glob(os.path.join(carpeta, "rep*")))
    if reps:
        medidas = [medir(*leer_emulacion(r, topo), topo) for r in reps]
        columnas.append((f"batman-adv ({len(reps)} repeticiones)",
                         resumir(medidas)))
    else:
        print(f"(sin resultados de batman-adv en {carpeta})")
    for clave, txt, _ in CLAVES:
        print(f"{txt:<50}" + "".join(f"{c[clave]:>26}" for _, c in columnas))
    escribir_tabla(columnas)
    print(f"Tabla en {os.path.relpath(TABLA, RAIZ)}")


if __name__ == "__main__":
    random.seed(0)
    main()
