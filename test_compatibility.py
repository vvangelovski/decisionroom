import unittest
from dataclasses import dataclass, replace
from decimal import Decimal
from enum import StrEnum
from http.client import HTTPConnection
from http.server import HTTPServer
from threading import Thread

from decisionroom import MISSING, Case, Matrix, Policy
from decisionroom.dsl import Rules, boolean, category, integer
from decisionroom.examples import cases, example
from decisionroom.studio import Handler, simulate
from decisionroom.tables import publish


class Route(StrEnum):
    STOP = "stop"
    GO = "go"


@dataclass
class Input:
    code: int
    urgent: bool


class Local(Handler):
    def log_message(self, *args):
        pass


class Compatibility(unittest.TestCase):
    def test_legacy(self):
        old = Policy(
            domain="prior",
            version=1,
            facts=Input,
            routes=Route,
            metric="code",
            flag="urgent",
            stop=100,
            cases=(
                Case("urgent", Route.STOP, flag=True),
                Case("ordinary", Route.GO, flag=False),
            ),
        )
        d = old.decide(Input(9, False))
        self.assertEqual(old.replay(d.evidence), d)
        self.assertIn("ordinary", d.explain())
        with self.assertRaises(ValueError):
            old.replay({})
        with self.assertRaises(ValueError):
            replace(old, version=2).replay(d.evidence)
        with self.assertRaises(ValueError):
            old.from_dict({"code": 1})
        with self.assertRaises(ValueError):
            old.from_dict({"code": True, "urgent": True})
        with self.assertRaises(TypeError):
            old.decide(1)
        with self.assertRaises(ValueError):
            old.table.__class__("x", 1, "a", "b", 3, ()).evaluate({"a": 2, "b": True})
        for bad in [
            {"version": 0},
            {"stop": 0},
            {"metric": "wrong"},
            {"cases": old.cases[:1]},
            {"cases": [Case("", 1)]},
            {"cases": [Case("a", Route.GO, minimum=100)]},
        ]:
            with self.assertRaises(ExceptionGroup):
                replace(old, **bad)
        with self.assertRaises(ValueError):
            publish(replace(old.table, rules=()))
        with self.assertRaises(ValueError):
            replace(d, _json='{"table":0,"facts":1}').explain()

    def test_http(self):
        with HTTPServer(("127.0.0.1", 0), Local) as server:
            t = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
            t.start()

            def request(
                path,
                code,
                body=None,
                host="127.0.0.1:8813",
                origin="http://127.0.0.1:8813",
                *,
                length=None,
            ):
                c = HTTPConnection(*server.server_address, timeout=3)
                try:
                    c.request(
                        "POST" if body is not None else "GET",
                        path,
                        body=body,
                        headers={
                            "Host": host,
                            "Content-Type": "application/json",
                            "Origin": origin,
                            **({"Content-Length": str(length)} if length is not None else {}),
                        },
                    )
                    r = c.getresponse()
                    data = r.read()
                    self.assertEqual(r.status, code)
                    return data
                finally:
                    c.close()

            try:
                self.assertIn(b"Decisionroom", request("/", 200))
                self.assertIn(b"<svg", request("/icon.svg", 200))
                request("/", 403, host="invalid")
                request("/other", 404)
                payload = request("/maintenance", 200)
                request("/simulate", 403, payload, origin="invalid")
                request("/simulate", 400, b"{")
                # Reject from headers before reading a body. Sending 64 KiB of
                # unread bytes can reset the connection before the client sees 400.
                request("/simulate", 400, b"", length=65537)
                self.assertIn(b"receipt", request("/simulate", 200, payload))
            finally:
                server.shutdown()
                t.join()

    def test_simulator(self):
        doc = example("maintenance")
        facts = next(cases("maintenance"))
        self.assertTrue(
            simulate({"draft": doc | {"mode": "unique"}, "facts": facts})["report"]["issues"]
        )
        self.assertIn(
            "nearest",
            simulate(
                {"draft": doc | {"mode": "collect"}, "facts": facts, "target": ["manager"]}
            ),
        )
        m = Matrix(doc)
        with self.assertRaises(ValueError):
            m.decide(facts | {"cost": "no"})
        with self.assertRaises(ValueError):
            m.compare(m, facts | {"cost": Decimal("NaN")})
        self.assertEqual(
            m.compare(m, facts), m.compare(m, __import__("types").MappingProxyType(facts))
        )
        self.assertIn("MISSING", repr(MISSING))

    def test_operators(self):
        x = integer("x", 0, 10)
        c = category("c", "a", "b", "c", "d")
        m = (
            Rules("filters", 1, x, c)
            .when("several", x > 1, x <= 9, c.is_not("d"), c.one_of("b", "c"), then="yes")
            .when("else", then="no")
            .build()
        )
        self.assertEqual(m.evaluate({"x": 2, "c": "c"}), "yes")
        self.assertEqual(
            m.alternatives({"x": 5, "c": "a"}, "yes", count=1)[0]["facts"], {"x": 5, "c": "b"}
        )
        self.assertIn("condition 0.3", m.generate_tests().mutations()["killed"])
        redundant = Rules("same", 1, x).when("A", x > 2, then=1).when("B", then=1).build()
        self.assertTrue(redundant.generate_tests().mutations()["equivalent"])
        with self.assertRaises(TypeError):
            Rules("bad", 1, x).when("wrong", False, then=0)
        flag = boolean("b")
        with self.assertRaises(ValueError):
            Rules("bad", 1, flag).when("incomplete", flag.is_(True), then=1).build()
        draft = m.document
        draft["rules"].pop()
        self.assertGreater(m.diff(Matrix(draft)).changed, 0)
