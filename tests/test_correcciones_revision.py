"""Comprobaciones del código añadido tras la revisión del tutor: el medio en
decibelios, el medio por tabla y la variante estricta del enrutador."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mesh.router import BatmanRouter  # noqa: E402
from sim.radio import faf_db, fiabilidad, margen_db  # noqa: E402

LINEAL = {"rango_comm": 12, "falloff": 0.5, "perdida_base": 0.02,
          "floor_atten": 0.8}
DB = dict(LINEAL, modelo_medio="log_distancia")


class MedioDbTests(unittest.TestCase):
    def test_por_defecto_sigue_el_lineal(self):
        self.assertAlmostEqual(fiabilidad(6, 0, LINEAL),
                               (1 - 0.5 * 0.5 - 0.02))
        self.assertAlmostEqual(fiabilidad(6, 1, LINEAL),
                               (1 - 0.5 * 0.5 - 0.02) * 0.8)

    def test_margen_cero_en_el_alcance_mediano(self):
        self.assertAlmostEqual(margen_db(12, 0, DB), 0.0)
        self.assertAlmostEqual(fiabilidad(12, 0, DB), 0.98 * 0.5)

    def test_faf_de_seidel_y_rappaport(self):
        self.assertEqual(faf_db(0, DB), 0.0)
        self.assertEqual(faf_db(1, DB), 12.9)
        self.assertEqual(faf_db(2, DB), 18.7)

    def test_baja_con_la_distancia_y_con_los_pisos(self):
        self.assertGreater(fiabilidad(4, 0, DB), fiabilidad(8, 0, DB))
        self.assertGreater(fiabilidad(4, 0, DB), fiabilidad(4, 1, DB))

    def test_enlaces_debiles_no_existen(self):
        # un piso y 11 m: margen de unos -12 dB, por debajo de p_min
        self.assertEqual(fiabilidad(11.3, 1, DB), 0.0)


class _Nodo:
    def __init__(self, nid):
        self.id = nid


class MedioTablaTests(unittest.TestCase):
    def test_tabla_simetrica(self):
        from sim.radio import RadioMedium
        m = RadioMedium(None, {"modelo_medio": "tabla",
                               "enlaces": [[1, 2, 0.9]]})
        self.assertEqual(m.reliability(_Nodo(1), _Nodo(2)), 0.9)
        self.assertEqual(m.reliability(_Nodo(2), _Nodo(1)), 0.9)
        self.assertEqual(m.reliability(_Nodo(1), _Nodo(3)), 0.0)


def ogm(origen, seq, tq=1.0, path=None):
    return {"origin_id": origen, "seq": seq, "tq": tq,
            "path": path or [origen]}


class EnrutadorEstrictoTests(unittest.TestCase):
    def test_actual_reenvia_la_primera_copia(self):
        r = BatmanRouter(1)
        r.receive_ogm(ogm(9, 1, 0.9, [9, 2]), "10.0.0.2", 0.0)
        self.assertTrue(r.reenviar_ultimo)
        r.receive_ogm(ogm(9, 1, 0.5, [9, 3]), "10.0.0.3", 0.1)
        self.assertFalse(r.reenviar_ultimo)

    def test_estricto_reenvia_solo_desde_el_mejor_vecino(self):
        r = BatmanRouter(1, estricto=True)
        r.receive_ogm(ogm(9, 1, 0.9, [9, 2]), "10.0.0.2", 0.0)
        self.assertTrue(r.reenviar_ultimo)          # mejor vecino: 2
        r.receive_ogm(ogm(9, 2, 0.5, [9, 3]), "10.0.0.3", 4.0)
        # llega primero por 3, que no es mejor que 2: no se reenvía
        self.assertEqual(r.routes[9].via_id, 2)
        self.assertFalse(r.reenviar_ultimo)
        r.receive_ogm(ogm(9, 2, 0.9, [9, 2]), "10.0.0.2", 4.1)
        self.assertTrue(r.reenviar_ultimo)          # la misma secuencia, por 2
        r.receive_ogm(ogm(9, 2, 0.9, [9, 2]), "10.0.0.2", 4.2)
        self.assertFalse(r.reenviar_ultimo)         # una vez por secuencia

    def test_penalizacion_por_salto(self):
        r = BatmanRouter(1)
        e = BatmanRouter(1, estricto=True)
        for x in (r, e):
            x.receive_ogm(ogm(2, 1), "10.0.0.2", 0.0)
        self.assertAlmostEqual(e.tq_reenvio(1.0, "10.0.0.2"),
                               r.tq_reenvio(1.0, "10.0.0.2") * (1 - 30 / 255))

    def test_purga_a_los_200_s(self):
        r = BatmanRouter(1, estricto=True)
        r.receive_ogm(ogm(9, 1), "10.0.0.2", 0.0)
        self.assertEqual(r.purgar(199.0), 0)
        self.assertEqual(r.purgar(201.0), 1)
        self.assertNotIn(9, r.routes)
        sin = BatmanRouter(1)
        sin.receive_ogm(ogm(9, 1), "10.0.0.2", 0.0)
        self.assertEqual(sin.purgar(1000.0), 0)


if __name__ == "__main__":
    unittest.main()
