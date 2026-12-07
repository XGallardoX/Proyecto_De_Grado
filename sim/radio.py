import math
import random

# Modelos del medio (clave "modelo_medio" de cfg):
#   lineal        -> la fiabilidad baja en línea recta con la distancia y se
#                    multiplica por floor_atten por piso (el de siempre, por
#                    defecto; con él salen todos los resultados del Cap. 6);
#   log_distancia -> pérdida en decibelios con exponente de trayecto y factor
#                    de atenuación por piso (FAF) de Seidel y Rappaport
#                    (1992); ver fiabilidad_db();
#   tabla         -> cada enlace con una fiabilidad fija (clave "enlaces":
#                    [[a, b, r], ...]); sólo para comparar contra batman-adv
#                    con la misma topología (analysis/validacion_batman.py).
MODELOS_MEDIO = ("lineal", "log_distancia", "tabla")

# Valores por defecto del modelo en dB. FAF: Seidel y Rappaport (1992),
# edificio de oficinas 1, a 914 MHz: 12.9 dB a través de un piso y 18.7 dB a
# través de dos. El exponente de 3.0 y la desviación de 6 dB son supuestos
# del experimento (declarados en la tesis), no una calibración.
DB_DEFECTO = {"exponente_n": 3.0, "faf1_db": 12.9, "faf2_db": 18.7,
              "faf_extra_db": 5.7, "sombra_db": 6.0, "p_min": 0.05}


def _phi(z):
    """Función de distribución de la normal estándar."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def faf_db(df, cfg):
    """Factor de atenuación por piso (dB) para `df` pisos de diferencia."""
    if df <= 0:
        return 0.0
    f1 = cfg.get('faf1_db', DB_DEFECTO['faf1_db'])
    f2 = cfg.get('faf2_db', DB_DEFECTO['faf2_db'])
    extra = cfg.get('faf_extra_db', DB_DEFECTO['faf_extra_db'])
    return f1 if df == 1 else f2 + extra * (df - 2)


def margen_db(d, df, cfg):
    """Margen (dB) de la potencia recibida sobre la sensibilidad.

    PL(d) = PL(d0) + 10·n·log10(d/d0) + FAF(Δf). El presupuesto del enlace
    (potencia transmitida menos sensibilidad) se fija para que en un mismo
    piso el margen sea 0 dB justo a la distancia `rango_comm`: así el
    alcance mediano coincide con el del modelo lineal y la comparación aísla
    la forma de la curva y la pérdida entre pisos. Entonces
    M = 10·n·log10(R/d) − FAF(Δf)."""
    n = cfg.get('exponente_n', DB_DEFECTO['exponente_n'])
    d = max(d, 0.5)
    return 10.0 * n * math.log10(cfg['rango_comm'] / d) - faf_db(df, cfg)


def fiabilidad_db(d, df, cfg):
    """Probabilidad de recepción del modelo en dB: la potencia recibida
    varía alrededor de su media con desviación `sombra_db` (sombreado
    log-normal), así que P = (1 − p₀)·Φ(M/σ). Por debajo de `p_min` el
    enlace no existe (0), para no tener enlaces de alcance infinito."""
    sigma = cfg.get('sombra_db', DB_DEFECTO['sombra_db'])
    p = (1.0 - cfg.get('perdida_base', 0.0)) * _phi(margen_db(d, df, cfg) / sigma)
    return p if p >= cfg.get('p_min', DB_DEFECTO['p_min']) else 0.0


def fiabilidad(d, df, cfg):
    """Probabilidad de entrega entre dos puntos a distancia `d` (m) y con
    `df` pisos de diferencia, según el modelo del medio de `cfg`
    (rango_comm, falloff, perdida_base, floor_atten). 0 fuera de rango.
    Con modelo_medio="log_distancia", la del modelo en dB."""
    if cfg.get('modelo_medio', 'lineal') == 'log_distancia':
        return fiabilidad_db(d, df, cfg)
    rango = cfg['rango_comm']
    if d > rango:
        return 0.0
    # fiabilidad cae con la distancia normalizada
    rel = 1.0 - cfg['falloff'] * (d / rango)
    rel -= cfg['perdida_base']
    # atenuación adicional si están en pisos distintos
    if df:
        rel *= cfg['floor_atten'] ** df
    return max(0.0, min(1.0, rel))


# ══════════════════════════════════════════════════════════════════════════
#  MEDIO DE RADIOFRECUENCIA SIMULADO  
# ══════════════════════════════════════════════════════════════════════════
class RadioMedium:
    """
    Único componente "no real": entrega los mensajes broadcast entre
    nodos según la distancia (euclídea en el corte vertical del edificio:
    x horizontal, y altura) y la diferencia de piso. La pérdida de paquetes hace
    que la calidad de enlace y el TQ de BATMAN se comporten como en la
    realidad.  Lleva la cuenta de paquetes intentados/entregados para
    el análisis posterior.
    """

    def __init__(self, sim, cfg):
        self.sim = sim
        self.cfg = cfg
        self.attempted = 0      # acumulado total
        self.delivered = 0
        self._step_attempt = 0  # contadores del paso actual
        self._step_deliver = 0
        self.packets_visual = []  # animación

    def reset_step_counters(self):
        self._step_attempt = 0
        self._step_deliver = 0

    def reliability(self, a, b):
        """Probabilidad de que un paquete de a llegue a b (0 si fuera de rango)."""
        if self.cfg.get('modelo_medio', 'lineal') == 'tabla':
            return self._tabla().get((a.id, b.id), 0.0)
        return fiabilidad(a.dist_to(b), abs(a.piso - b.piso), self.cfg)

    def _tabla(self):
        """{(a, b): r} simétrico a partir de cfg["enlaces"] ([[a, b, r]])."""
        enlaces = self.cfg.get('enlaces') or []
        clave = id(enlaces)
        if getattr(self, '_tabla_clave', None) != clave:
            t = {}
            for a, b, r in enlaces:
                t[(int(a), int(b))] = t[(int(b), int(a))] = float(r)
            self._tabla_cache, self._tabla_clave = t, clave
        return self._tabla_cache

    def broadcast(self, sender, msg, visual_color=None):
        """
        Difunde msg a todos los nodos vivos en rango (como un broadcast
        UDP en la red ad-hoc real). Devuelve la lista de receptores que
        sí recibieron el paquete.
        """
        recibidos = []
        for node in self.sim.nodes.values():
            if node is sender or not node.alive:
                continue
            rel = self.reliability(sender, node)
            if rel <= 0.0:
                continue
            self.attempted += 1
            self._step_attempt += 1
            if random.random() <= rel:
                self.delivered += 1
                self._step_deliver += 1
                recibidos.append(node)
                node._inbox.append((dict(msg), sender.ip))
        if recibidos and visual_color:
            tipo = msg.get('type')
            origen = msg.get('origin_id', msg.get('node_id'))
            ttl = msg.get('ttl')
            for r in recibidos:
                self.packets_visual.append(
                    _Packet(sender.x, sender.y, r.x, r.y, visual_color,
                            tipo=tipo, origen=origen, ttl=ttl,
                            emisor=sender.id, receptor=r.id))
        return recibidos


class _Packet:
    """Paquete sólo para la animación (no afecta al protocolo). `tipo`
    ('OGM'/'BCN'), `origen` (quien originó el mensaje, no quien lo
    reenvía), `ttl`, `emisor` y `receptor` son informativos. `proto`
    sólo lo llevan los de datos: "udp", "icmp", "icmp-r" (respuesta de
    eco), "tcp" o "tcp-ack" (ver sim/datos.py)."""
    __slots__ = ('x', 'y', 'tx', 'ty', 'color', 'age', 'life',
                 'tipo', 'origen', 'ttl', 'emisor', 'receptor', 'proto')

    def __init__(self, x, y, tx, ty, color, tipo=None, origen=None,
                 ttl=None, emisor=None, receptor=None, proto=None):
        self.proto = proto
        self.x, self.y, self.tx, self.ty = x, y, tx, ty
        self.color = color
        self.age = 0.0
        self.life = 1.4
        self.tipo, self.origen, self.ttl = tipo, origen, ttl
        self.emisor, self.receptor = emisor, receptor

    @property
    def progress(self):
        return min(self.age / self.life, 1.0)

    @property
    def pos(self):
        t = self.progress
        return (self.x + (self.tx - self.x) * t,
                self.y + (self.ty - self.y) * t)