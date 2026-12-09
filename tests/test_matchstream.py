import json
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from classic import matchstream, signing
from classic.errors import Refusal


class MatchstreamTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        signing.keygen(self.root / "pub.key", self.root / "pub.pem")
        signing.keygen(self.root / "stream.key", self.root / "stream.pem")
        self.trust = self.root / "trust.json"
        signing.trust_write(self.trust, {
            "popit-publisher": (self.root / "pub.pem").read_text(encoding="utf-8"),
            "restore-stream": (self.root / "stream.pem").read_text(encoding="utf-8"),
        })

    def tearDown(self):
        self.folder.cleanup()

    def record(self, **overrides):
        values = {"server_id": "dock-01", "name": "Deadlock Dock 01", "region": "eu-west",
                  "players": 3, "tags": ["eu", "casual"], "ttl_s": 600}
        values.update(overrides)
        return matchstream.build(**values)

    def dual(self, record):
        matchstream.sign(record, "popit-publisher", self.root / "pub.key",
                         (self.root / "pub.pem").read_text(encoding="utf-8"))
        matchstream.sign(record, "restore-stream", self.root / "stream.key",
                         (self.root / "stream.pem").read_text(encoding="utf-8"))
        return record

    def test_a_dual_signed_registration_verifies(self):
        result = matchstream.verify(self.dual(self.record()), self.trust)
        self.assertTrue(result["ok"])
        self.assertEqual(result["signers"], ["popit-publisher", "restore-stream"])
        self.assertTrue(result["identity"].startswith("blake3:"))

    def test_tampering_breaks_the_registration_identity(self):
        record = self.dual(self.record())
        record["players"] = 8
        with self.assertRaises(Refusal) as caught:
            matchstream.verify(record, self.trust)
        self.assertEqual(caught.exception.code, "server-identity")

    def test_one_signature_is_not_enough(self):
        record = self.record()
        matchstream.sign(record, "popit-publisher", self.root / "pub.key",
                         (self.root / "pub.pem").read_text(encoding="utf-8"))
        with self.assertRaises(Refusal) as caught:
            matchstream.verify(record, self.trust)
        self.assertEqual(caught.exception.code, "signature-absent")

    def test_the_two_signers_must_hold_different_keys(self):
        record = self.record()
        public = (self.root / "pub.pem").read_text(encoding="utf-8")
        signing.trust_write(self.trust, {"popit-publisher": public, "restore-stream": public})
        matchstream.sign(record, "popit-publisher", self.root / "pub.key", public)
        matchstream.sign(record, "restore-stream", self.root / "pub.key", public)
        with self.assertRaises(Refusal) as caught:
            matchstream.verify(record, self.trust)
        self.assertEqual(caught.exception.code, "signature-not-dual")

    def test_an_expired_registration_is_refused(self):
        record = self.dual(self.record(ttl_s=-30))
        with self.assertRaises(Refusal) as caught:
            matchstream.verify(record, self.trust)
        self.assertEqual(caught.exception.code, "server-expired")

    def test_four_versus_four_carries_eight_slots(self):
        record = self.record()
        self.assertEqual(record["max_players"], 8)
        self.assertEqual(record["format"], "4v4")
        self.assertEqual([team["size"] for team in record["teams"]], [4, 4])

    def test_a_ninth_player_does_not_fit(self):
        with self.assertRaises(Refusal) as caught:
            self.record(players=9)
        self.assertEqual(caught.exception.code, "server-players")

    def test_an_insecure_intake_is_refused(self):
        with self.assertRaises(Refusal) as caught:
            self.record(intake="http://bots.example.test")
        self.assertEqual(caught.exception.code, "server-intake-insecure")

    def test_the_sequence_resumes_after_a_restart(self):
        first = self.root / "stream"
        registry = matchstream.Registry(first)
        registry.register(self.dual(self.record()), self.trust)
        second = self.dual(self.record(server_id="dock-02", name="Deadlock Dock 02"))
        registry.register(second, self.trust)
        reloaded = matchstream.Registry(first)
        self.assertEqual(reloaded.sequence, 2)
        self.assertEqual(reloaded.snapshot()["count"], 2)
        newer = reloaded.events_since(1)
        self.assertEqual(len(newer), 1)
        self.assertEqual(newer[0]["sequence"], 2)
        self.assertEqual(newer[0]["server_id"], "dock-02")

    def test_a_closed_registration_leaves_the_snapshot(self):
        registry = matchstream.Registry(self.root / "stream")
        registry.register(self.dual(self.record()), self.trust)
        closed = self.dual(self.record(state="closed"))
        answer = registry.register(closed, self.trust)
        self.assertEqual(answer["event"]["kind"], "server.closed")
        self.assertEqual(registry.snapshot()["count"], 0)

    def test_a_replayed_nonce_is_refused(self):
        registry = matchstream.Registry(self.root / "stream")
        record = self.dual(self.record())
        registry.register(record, self.trust)
        with self.assertRaises(Refusal) as caught:
            registry.register(record, self.trust)
        self.assertEqual(caught.exception.code, "nonce-replayed")

    def test_a_public_bind_without_tls_is_refused(self):
        with self.assertRaises(Refusal) as caught:
            matchstream.start(port=0, root=self.root / "stream", trust=self.trust, host="0.0.0.0")
        self.assertEqual(caught.exception.code, "matchmaker-tls-required")


class MatchstreamHttpTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        signing.keygen(self.root / "pub.key", self.root / "pub.pem")
        signing.keygen(self.root / "stream.key", self.root / "stream.pem")
        self.trust = self.root / "trust.json"
        signing.trust_write(self.trust, {
            "popit-publisher": (self.root / "pub.pem").read_text(encoding="utf-8"),
            "restore-stream": (self.root / "stream.pem").read_text(encoding="utf-8"),
        })

    def tearDown(self):
        self.folder.cleanup()

    def record(self):
        record = matchstream.build("dock-01", "Deadlock Dock 01", region="eu-west", players=3)
        matchstream.sign(record, "popit-publisher", self.root / "pub.key",
                         (self.root / "pub.pem").read_text(encoding="utf-8"))
        matchstream.sign(record, "restore-stream", self.root / "stream.key",
                         (self.root / "stream.pem").read_text(encoding="utf-8"))
        return record

    def test_the_stream_serves_health_snapshot_and_events(self):
        server, body = matchstream.start(port=0, root=self.root / "stream", trust=self.trust)
        origin = f"http://127.0.0.1:{body['port']}"
        try:
            with urllib.request.urlopen(origin + "/health.json", timeout=10) as answer:
                health = json.loads(answer.read().decode("utf-8"))
            saved = matchstream.save(self.record(), self.root / "server.json")
            registered = matchstream.register(origin, saved["path"], self.trust)
            snap = matchstream.snapshot(origin)
            events = matchstream.events(origin, since=0)
            unsigned = matchstream.build("dock-99", "Unsigned", region="eu-west")
            ask = urllib.request.Request(origin + "/register", data=json.dumps(unsigned).encode("utf-8"),
                                         method="POST")
            ask.add_header("Content-Type", "application/json")
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(ask, timeout=10)
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(health["sequence"], 0)
        self.assertEqual(registered["answer"]["sequence"], 1)
        self.assertEqual(snap["snapshot"]["count"], 1)
        self.assertEqual(len(events["events"]), 1)
        self.assertEqual(caught.exception.code, 403)
