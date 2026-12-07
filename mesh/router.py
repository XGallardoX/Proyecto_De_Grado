import logging
import threading
from collections import deque, defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Tuple


# ══════════════════════════════════════════════════════════════════════
#  BATMAN ROUTER
# ══════════════════════════════════════════════════════════════════════
@dataclass
class RouteEntry:
    dest: int; via_ip: str; via_id: int; hops: int
    tq: float; last_seen: float; seq: int

@dataclass
class PeerInfo:
    node_id: int; ip: str; last_seen: float
    battery: float = 100.0; load: int = 0; reputation: float = 1.0
    hops: int = 1; tq: float = 1.0
    survivors: list = field(default_factory=list)
    in_alert: bool = False

    def is_lost(self, now: float, TIMEOUT_ALERT) -> bool:
        return (now - self.last_seen) > TIMEOUT_ALERT


class BatmanRouter:
    """
    Enrutador B.A.T.M.A.N. con Transmit Quality (TQ).
    Cada nodo emite sus propios OGMs y reenvía los ajenos.
    La tabla de rutas se actualiza eligiendo siempre la ruta con mayor TQ.
    Thread-safe.
    """
    def __init__(self, node_id: int, estricto: bool = False):
        self.node_id = node_id
        # estricto=True acerca el enrutador a batman-adv (B.A.T.M.A.N. IV):
        # reenvía sólo la copia de un OGM que llega por el mejor vecino hacia
        # su origen, descuenta HOP_PENALTY por salto al reenviar y borra las
        # rutas sin OGM nuevos tras PURGE_TIMEOUT (ver reenviar_ultimo,
        # tq_reenvio y purgar). Por defecto False: el comportamiento con el
        # que salen los resultados del Cap. 6.
        self.estricto = estricto
        # tras cada receive_ogm: si esa copia se debe reenviar
        self.reenviar_ultimo = False
        self._reenviados: Dict[int, int] = {}
        self._lock   = threading.RLock()
        self.peers:     Dict[int, PeerInfo]   = {}
        self.routes:    Dict[int, RouteEntry] = {}
        self.seen_ogms: Dict[int, int]        = {}
        # sliding window de OGMs recibidos por (origin, via_ip): 1 por
        # secuencia recibida, 0 por secuencia salteada
        self._windows: Dict[Tuple[int,str], deque] = \
            defaultdict(lambda: deque(maxlen=self.WINDOW))
        self._last_seq: Dict[Tuple[int,str], int] = {}
        self.log = logging.getLogger(f"Router[N{node_id}]")

    WINDOW = 16
    # valores de batman-adv (net/batman-adv/main.h y mesh-interface.c):
    # BATADV_PURGE_TIMEOUT = 200 s; hop_penalty = 30 sobre TQ máximo 255
    PURGE_TIMEOUT = 200.0
    HOP_PENALTY = 30 / 255

    def _window_update(self, key, seq: int):
        """Desliza la ventana de `key` con la secuencia `seq`: un 0 por
        cada secuencia salteada desde la última vista por ese vecino (hasta
        el tamaño de la ventana) y un 1 por ésta. Las copias duplicadas o
        viejas no la tocan."""
        last = self._last_seq.get(key)
        if last is not None and seq <= last:
            return
        dq = self._windows[key]
        if last is not None:
            for _ in range(min(seq - last - 1, self.WINDOW)):
                dq.append(0)
        dq.append(1)
        self._last_seq[key] = seq

    def _route_tq_now(self, route: RouteEntry, seq: int) -> float:
        """TQ de la ruta vigente si su vecino se perdió las secuencias
        entre la de la ruta y `seq` (sin contar `seq`, que todavía puede
        llegar por él)."""
        dq = self._windows.get((route.dest, route.via_ip))
        missed = seq - route.seq - 1
        if not dq or missed <= 0:
            return route.tq
        lq_now = sum(dq) / len(dq)
        vals = (list(dq) + [0] * min(missed, self.WINDOW))[-self.WINDOW:]
        return route.tq * (sum(vals) / len(vals)) / lq_now

    def receive_ogm(self, ogm: dict, from_ip: str, now: float) -> bool:
        """Procesa OGM. True = es nuevo, debe reenviarse.

        La ventana del vecino se actualiza con toda copia, aunque la
        secuencia ya haya llegado por otro vecino, y la ruta se queda con
        el vecino de mayor TQ: el actual la refresca, otro la reemplaza
        sólo si su TQ es mayor que el del actual, descontadas las
        secuencias que el actual se perdió. Cualquier copia que no sea
        vieja refresca el last_seen de la ruta: la ruta hacia un origen
        sigue vigente mientras lleguen sus OGM, por el vecino que sea."""
        origin = ogm['origin_id']; seq = ogm['seq']
        with self._lock:
            key = (origin, from_ip)
            self._window_update(key, seq)
            lq     = sum(self._windows[key]) / len(self._windows[key])
            acc_tq = ogm.get('tq', 1.0) * lq
            path = ogm.get('path', [origin])
            route = self.routes.get(origin)
            if route is None or route.via_ip == from_ip:
                mejor = route is None or seq >= route.seq
            else:
                mejor = seq >= route.seq and \
                    acc_tq > self._route_tq_now(route, seq)
            if mejor:
                self.routes[origin] = RouteEntry(
                    dest=origin, via_ip=from_ip,
                    via_id=path[-1] if path else origin,
                    hops=len(path), tq=acc_tq,
                    last_seen=now, seq=seq)
            elif seq >= route.seq:
                # el origen sigue vivo y alcanzable, aunque esta copia no
                # llegó por el mejor vecino: la ruta se mantiene vigente
                route.last_seen = now
            if self.estricto:
                # batman-adv (bat_iv_ogm.c): sólo se reenvía el OGM que
                # llegó por el mejor siguiente salto hacia su origen, una
                # vez por secuencia
                actual = self.routes.get(origin)
                self.reenviar_ultimo = (
                    actual is not None and actual.via_ip == from_ip
                    and self._reenviados.get(origin, -1) < seq)
                if self.reenviar_ultimo:
                    self._reenviados[origin] = seq
            if self.seen_ogms.get(origin, -1) >= seq:
                if not self.estricto:
                    self.reenviar_ultimo = False
                return False
            self.seen_ogms[origin] = seq
            if not self.estricto:
                self.reenviar_ultimo = True
            if origin not in self.peers:
                self.peers[origin] = PeerInfo(node_id=origin, ip=from_ip, last_seen=now)
            p = self.peers[origin]
            p.last_seen  = now;  p.ip         = from_ip
            p.battery    = ogm.get('battery',   100.0)
            p.load       = ogm.get('load',       0)
            p.reputation = ogm.get('reputation', 1.0)
            p.hops       = len(ogm.get('path',  []))
            p.tq         = acc_tq
            p.survivors  = ogm.get('survivors',  [])
            p.in_alert   = False
            return True

    def tq_reenvio(self, tq: float, from_ip: str) -> float:
        """TQ que lleva la copia reenviada de un OGM que llegó con `tq`
        por `from_ip`: por la calidad del enlace con ese vecino y, en modo
        estricto, menos la penalización por salto de batman-adv."""
        nuevo = tq * self.link_quality(from_ip)
        if self.estricto:
            nuevo *= 1.0 - self.HOP_PENALTY
        return nuevo

    def purgar(self, now: float) -> int:
        """En modo estricto, borra las rutas cuyo origen no manda un OGM
        nuevo hace más de PURGE_TIMEOUT (como batman-adv con los
        originadores). Devuelve cuántas borró; sin modo estricto, 0."""
        if not self.estricto:
            return 0
        with self._lock:
            viejas = [d for d, r in self.routes.items()
                      if now - r.last_seen > self.PURGE_TIMEOUT]
            for d in viejas:
                del self.routes[d]
            return len(viejas)

    def next_hop(self, dest: int):
        """Decisión de reenvío de BATMAN hacia `dest`: (via_id, via_ip) del
        vecino por el que llegó el mejor OGM de `dest`, o None si la tabla
        no tiene ruta. Cada nodo decide sólo con su propia tabla; nadie
        conoce el camino completo."""
        with self._lock:
            r = self.routes.get(dest)
            return (r.via_id, r.via_ip) if r is not None else None

    def link_quality(self, from_ip: str) -> float:
        with self._lock:
            vals = [v for (o,ip),dq in self._windows.items()
                    if ip == from_ip for v in dq]
            return sum(vals)/len(vals) if vals else 0.8

    def alive_peers(self, now: float,TIMEOUT_ALERT) -> List[PeerInfo]:
        with self._lock:
            return [p for p in self.peers.values() if not p.is_lost(now,TIMEOUT_ALERT)]

    def mark_alert(self, pid: int):
        with self._lock:
            if pid in self.peers: self.peers[pid].in_alert = True

    def mark_recovered(self, pid: int, now: float):
        with self._lock:
            if pid in self.peers: self.peers[pid].in_alert = False