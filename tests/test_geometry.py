"""Host-free validation and transaction failure tests; not a native Max smoke test."""
import importlib.util
import sys
import unittest
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "live" / "drs_geometry.py"
MOVE = {"op": "move", "handles": [11, 22], "delta_mm": [0, 0, 108]}
BOX = {"op": "box", "name": "A", "size_mm": [10, 20, 30], "position_mm": [0, 0, 0]}
MESH = {"op": "mesh", "name": "B", "position_mm": [2, 3, 4],
        "vertices_mm": [[0, 0, 0], [1, 0, 0], [0, 1, 0]], "faces": [[1, 2, 3]]}


def module():
    spec = importlib.util.spec_from_file_location("drs_geometry", SOURCE)
    geom = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {"pymxs": NS(runtime=NS())}):
        spec.loader.exec_module(geom)
    return geom


class Commands(unittest.TestCase):
    def test_allowlist_and_scope(self):
        g = module()
        self.assertEqual(g._validate([MOVE, MOVE, BOX, MESH], {11, 22}, True), [11, 22])
        for bad in ([], [MOVE] * 33, [dict(MOVE, handles=[11] * 2)],
                    [dict(MOVE, handles=[True])], [dict(MOVE, handles=[33])],
                    [dict(MOVE, delta_mm=[float("nan"), 0, 0])], [dict(MOVE, delta_mm=[0, 0, 0])],
                    [dict(MOVE, op="reset")], [dict(BOX, code="print(1)")], [dict(BOX, name="")],
                    [dict(BOX, size_mm=[-1, 2, 3])],
                    [dict(op="material", handles=[11], name="paint", rgb=[0, 1, 256])],
                    [dict(MESH, faces=[[0, 1, 2]])], [dict(MESH, faces=[[1, 1, 2]])],
                    [dict(MESH, faces=[[2, 3, 4]])], [dict(MESH, vertices_mm=[[1, 2, 3]] * 3)],
                    [dict(MESH, vertices_mm=[[0, 0, 0]] * 4097)]):
            with self.assertRaises(ValueError):
                g._validate(bad, {11, 22}, True)
        with self.assertRaises(ValueError):
            g._validate([MOVE, BOX], {11, 22}, False)
        with self.assertRaises(ValueError):
            g._validate([dict(MOVE, handles=list(range(1, 66)))] * 2, set(range(1, 66)), False)

    def test_pagination(self):
        g = module()
        g.units = lambda: {"system_units_per_mm": 1}
        g.rt.objects, g.rt.selection = range(5000), [12, 17]
        g._snapshot = lambda n, u: n
        self.assertEqual(g.inspect_scene(offset=33, limit=2)["objects"], [33, 34])
        self.assertEqual(g.inspect_scene(selected=True)["objects"], [12, 17])
        for args in (dict(limit=129), dict(limit=True), dict(offset=-1), dict(selected=True, handles=[12])):
            with self.assertRaises(ValueError):
                g.inspect_scene(**args)


class Transactions(unittest.TestCase):
    def setUp(self):
        g = self.g = module()
        self.labels = []
        self.rollback = True
        self.nodes = {h: NS(index=h, value=NS(x=0, y=0, z=0)) for h in MOVE["handles"]}
        self.expected = {"11": "11:0", "22": "22:0"}
        g.rt.objects, g.rt.selection = self.nodes, []
        g.rt.Point3 = lambda x, y, z: NS(x=x, y=y, z=z)
        g.rt.getNodeTM = lambda n: NS(row4=n.value)
        g._node = self.nodes.__getitem__
        g._snapshot = lambda n, u: {"handle": n.index, "fingerprint": f"{n.index}:{n.value.z}"}
        g._ready = lambda: None
        g._static_position = lambda n: n
        g.units = lambda: {"system_units_per_mm": 0.1}
        g.pymxs.animate = lambda _: nullcontext()

        @contextmanager
        def undo(enabled, label):
            self.labels.append(label)
            old = {h: n.value for h, n in self.nodes.items()}
            try:
                yield
            except Exception:
                if self.rollback:
                    for h, v in old.items():
                        self.nodes[h].value = v
                # Real pymxs.undo can swallow the original exception.

        g.pymxs.undo = undo

    def edit(self, *ops):
        return self.g.apply(list(ops), self.expected, set(self.nodes), False, "one record")

    def test_one_undo_and_stale_after_manual_change(self):
        receipt = self.edit(MOVE, MOVE)
        self.assertEqual(receipt["changed"], [11, 22])
        self.assertEqual(self.nodes[11].value.z, 21.6)
        self.assertEqual(self.nodes[22].value.z, 21.6)
        self.expected = {str(r["handle"]): r["fingerprint"] for r in receipt["after"]}
        self.nodes[22].value.z = 75
        with self.assertRaisesRegex(ValueError, "Stale target"):
            self.edit(MOVE)
        self.assertEqual(self.labels, ["one record"])
        self.assertEqual(self.nodes[11].value.z, 21.6)
        self.assertEqual(self.nodes[22].value.z, 75)

    def test_suppressed_host_error_and_incomplete_rollback(self):
        self.g.rt.Color = lambda *args: None
        # No material constructor on the test runtime: second operation fails.
        paint = dict(op="material", name="test", handles=[11], rgb=[0, 1, 2])
        with self.assertRaisesRegex(ValueError, "Edit cancelled"):
            self.edit(MOVE, paint)
        self.assertEqual(self.nodes[11].value.z, 0)
        self.rollback = False
        with self.assertRaisesRegex(RuntimeError, "Rollback unverified"):
            self.edit(MOVE, paint)
        self.assertEqual(self.nodes[11].value.z, 10.8)

    def test_unauthorized_or_stale_target_prevents_every_write(self):
        with self.assertRaisesRegex(ValueError, "Out of scope"):
            self.edit(MOVE, dict(MOVE, handles=[99]))
        self.expected.pop("22")
        with self.assertRaisesRegex(ValueError, "fingerprints"):
            self.edit(MOVE)
        self.assertEqual(self.labels, [])


if __name__ == "__main__":
    unittest.main()
