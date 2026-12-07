#!/usr/bin/env bash
# Prueba P12: la topología de validacion/topologia.json con batman-adv, el
# módulo B.A.T.M.A.N. del núcleo de Linux. Cada nodo es un espacio de red
# (netns) con su interfaz bat0; cada enlace, un par veth cuyas pérdidas pone
# netem (pérdida = 1 - fiabilidad, en cada sentido). Un nodo "cae" cuando
# sus enlaces pierden el 100 % (como un radio apagado: los vecinos no ven
# caer la portadora). El ping de 1 a 5 y la tabla de originadores de 1
# quedan en <salida>/rep<k>/, que lee analysis/validacion_batman.py.
#
# Uso (necesita root): sudo bash validacion/emular_batman_adv.sh [reps] [salida]
set -euo pipefail
REPS=${1:-3}
DIR=$(cd "$(dirname "$0")" && pwd)
SALIDA=${2:-$DIR/resultados_batman_adv}
TOPO=$DIR/topologia.json
[ "$(id -u)" -eq 0 ] || { echo "Correr con sudo"; exit 1; }
command -v batctl >/dev/null || { echo "Falta batctl (apt install batctl)"; exit 1; }
modprobe batman-adv

py() { python3 -c "import json,sys; t=json.load(open('$TOPO')); $1"; }
NODOS=$(py "print(*t['nodos'])")
ENLACES=$(py "print('\n'.join(f'{a} {b} {round((1-r)*100,3)}' for a,b,r in t['enlaces']))")
EVENTOS=$(py "print('\n'.join(f'{e} {n} {s}' for e,n,s in t['eventos']))")
DUR=$(py "print(t['duracion'])")
OGM_MS=$(py "print(int(t['intervalo_ogm_s']*1000))")
ORIG=$(py "print(t['ping']['origen'])"); DEST=$(py "print(t['ping']['destino'])")
CADA=$(py "print(t['ping']['cada'])")

limpiar() { for n in $NODOS; do ip netns del bv$n 2>/dev/null || true; done; }
trap limpiar EXIT

perdida() {  # perdida <nodo> <iface> <porcentaje>
  ip netns exec bv$1 tc qdisc change dev $2 root netem loss $3%
}
caer() {  # caer|volver <nodo>: 100 % o la pérdida original en sus enlaces
  local n=$1 modo=$2
  while read -r a b p; do
    [ -z "$a" ] && continue
    if [ "$a" = "$n" ] || [ "$b" = "$n" ]; then
      local q=$p; [ "$modo" = caer ] && q=100
      perdida $a e$b $q; perdida $b e$a $q
    fi
  done <<< "$ENLACES"
}

echo "batman-adv $(modinfo -F version batman-adv), batctl $(batctl -v | awk '{print $2}')"
for k in $(seq 1 "$REPS"); do
  limpiar
  OUT=$SALIDA/rep$k; rm -rf "$OUT"; mkdir -p "$OUT"
  for n in $NODOS; do
    ip netns add bv$n
    ip netns exec bv$n ip link set lo up
    ip netns exec bv$n ip link add bat0 type batadv
  done
  while read -r a b p; do
    ip link add e$b netns bv$a type veth peer name e$a netns bv$b
    for par in "$a $b" "$b $a"; do
      set -- $par
      ip netns exec bv$1 ip link set e$2 mtu 1560
      ip netns exec bv$1 tc qdisc add dev e$2 root netem loss $p%
      ip netns exec bv$1 ip link set e$2 master bat0
      ip netns exec bv$1 ip link set e$2 up
    done
  done <<< "$ENLACES"
  for n in $NODOS; do
    ip netns exec bv$n batctl meshif bat0 orig_interval $OGM_MS
    ip netns exec bv$n ip link set bat0 up
    ip netns exec bv$n ip addr add 10.9.0.$n/24 dev bat0
  done
  ip netns exec bv$ORIG batctl meshif bat0 hop_penalty > "$OUT/hop_penalty.txt"
  for n in $NODOS; do   # MAC de cada interfaz de cada nodo, para leer batctl o
    for i in $(ip netns exec bv$n ls /sys/class/net); do
      echo "$n $(ip netns exec bv$n cat /sys/class/net/$i/address)"
    done
  done | grep -v "00:00:00:00:00:00" > "$OUT/macs.txt"
  T0=$(date +%s.%N); echo "$T0" > "$OUT/t0.txt"
  # ping con marca de tiempo; -O avisa de cada eco sin respuesta. Con -c y
  # no con -w: con -w, ping termina en el primer "Destination Host
  # Unreachable", que es normal mientras la malla se forma.
  NPING=$(python3 -c "print(int($DUR / $CADA))")
  ip netns exec bv$ORIG timeout $((DUR + 5)) ping -D -O -n -i "$CADA" -W 1 \
    -c "$NPING" 10.9.0.$DEST > "$OUT/ping.txt" 2>&1 &
  PING=$!
  # tabla de originadores del nodo de origen, cada segundo
  ( while kill -0 $PING 2>/dev/null; do
      echo "## $(date +%s.%N)"; ip netns exec bv$ORIG batctl o -H 2>/dev/null || true
      sleep 1
    done ) > "$OUT/originadores.txt" &
  while read -r ev n s; do
    espera=$(python3 -c "import time; print(max(0, $T0 + $s - time.time()))")
    sleep "$espera"
    if [ "$ev" = fail ]; then caer $n caer; else caer $n volver; fi
    echo "$ev $n $(date +%s.%N)" >> "$OUT/eventos.txt"
  done <<< "$EVENTOS"
  wait $PING || true
  sleep 1
  ip netns exec bv$ORIG batctl o -H > "$OUT/originadores_final.txt" 2>&1 || true
  echo "repetición $k lista: $OUT"
done
chown -R "${SUDO_UID:-0}:${SUDO_GID:-0}" "$SALIDA"
echo "Listo. Resultados en $SALIDA"
