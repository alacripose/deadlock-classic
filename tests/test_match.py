import json
import tempfile
import time
import unittest
from pathlib import Path

from classic import botfleet, bots, civilian, match, signing
from classic.errors import Refusal


class MatchTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.a = signing.keygen(self.root / "pub.key", self.root / "pub.pem")
        self.b = signing.keygen(self.root / "stream.key", self.root / "stream.pem")
        self.trust = self.root / "trust.json"
        signing.trust_write(self.trust, {
            "popit-publisher": (self.root / "pub.pem").read_text(encoding="utf-8"),
            "restore-stream": (self.root / "stream.pem").read_text(encoding="utf-8"),
        })

    def tearDown(self):
        self.folder.cleanup()

    def manifest(self, ttl=3600):
        return match.build("match-01", {"name": "deadlock_classic", "identity": "blake3:00"},
                           {"role": "debian", "origin": "https://bots.example.test"},
                           [{"resident_id": "civ01", "hero": "haze", "body_id": "debian-wine"}],
                           {"account_id": "7656119"}, ttl_s=ttl)

    def dual(self, manifest):
        match.sign(manifest, "popit-publisher", self.root / "pub.key",
                   (self.root / "pub.pem").read_text(encoding="utf-8"))
        match.sign(manifest, "restore-stream", self.root / "stream.key",
                   (self.root / "stream.pem").read_text(encoding="utf-8"))
        return manifest

    def test_a_dual_signed_manifest_verifies(self):
        body = self.dual(self.manifest())
        result = match.verify(body, self.trust)
        self.assertTrue(result["ok"])
        self.assertEqual(result["signers"], ["popit-publisher", "restore-stream"])
        self.assertTrue(result["identity"].startswith("blake3:"))

    def test_tampering_breaks_the_identity(self):
        body = self.dual(self.manifest())
        body["addon"]["name"] = "someone_else"
        with self.assertRaises(Refusal) as caught:
            match.verify(body, self.trust)
        self.assertEqual(caught.exception.code, "match-identity")

    def test_one_signature_is_not_enough(self):
        body = self.manifest()
        match.sign(body, "popit-publisher", self.root / "pub.key",
                   (self.root / "pub.pem").read_text(encoding="utf-8"))
        with self.assertRaises(Refusal) as caught:
            match.verify(body, self.trust)
        self.assertEqual(caught.exception.code, "signature-absent")

    def test_the_two_signers_must_hold_different_keys(self):
        body = self.manifest()
        public = (self.root / "pub.pem").read_text(encoding="utf-8")
        signing.trust_write(self.trust, {"popit-publisher": public, "restore-stream": public})
        match.sign(body, "popit-publisher", self.root / "pub.key", public)
        match.sign(body, "restore-stream", self.root / "pub.key", public)
        with self.assertRaises(Refusal) as caught:
            match.verify(body, self.trust)
        self.assertEqual(caught.exception.code, "signature-not-dual")

    def test_an_expired_manifest_is_refused(self):
        body = self.dual(self.manifest(ttl=-30))
        with self.assertRaises(Refusal) as caught:
            match.verify(body, self.trust)
        self.assertEqual(caught.exception.code, "match-expired")

    def test_an_unregistered_signer_is_refused(self):
        body = self.manifest()
        match.sign(body, "popit-publisher", self.root / "pub.key",
                   (self.root / "pub.pem").read_text(encoding="utf-8"))
        match.sign(body, "restore-stream", self.root / "stream.key",
                   (self.root / "stream.pem").read_text(encoding="utf-8"))
        signing.trust_write(self.trust, {"popit-publisher": (self.root / "pub.pem").read_text(encoding="utf-8")})
        with self.assertRaises(Refusal) as caught:
            match.verify(body, self.trust)
        self.assertEqual(caught.exception.code, "signature-unknown-signer")

    def test_the_endpoint_verifies_a_manifest_and_seeds_the_civilian(self):
        with tempfile.TemporaryDirectory() as folder:
            host = Path(folder)
            client = host / "deadlock.exe"
            client.write_bytes(b"")
            source = host / "citadel_heroes_english.txt"
            source.write_text('"lang"\n{\n    "Tokens"\n    {\n        "haze_smoke_bomb" "Smoke Bomb"\n        "haze_smoke_bomb_desc" "Throw a smoke bomb."\n    }\n}\n',
                              encoding="utf-8")
            manifest = self.dual(self.manifest())
            saved = host / "match.json"
            match.save(manifest, saved)
            server, _body = bots.serve(port=8813, out=host, trust=self.trust, client=client,
                                       root=host / "host", localization_reference=source, receipts=host)
            try:
                result = bots.request("http://127.0.0.1:8813", saved, self.trust)
            finally:
                server.shutdown()
                server.server_close()
            self.assertTrue(result["ok"])
            self.assertEqual(result["assignment"]["match_id"], "match-01")
            seeded = result["assignment"]["materialised"]["civilians"]
            self.assertEqual(seeded[0]["hero"], "haze")
            status = civilian.status(host / "host", "civ01")
            self.assertEqual(status["identity"]["hero"], "haze")
            self.assertGreaterEqual(status["facts"], 2)
            rows = (host / "match-receipts.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(json.loads(rows[-1])["kind"], "match.assigned")

    def test_a_resident_slot_needs_identity_hero_and_body(self):
        with self.assertRaises(Refusal) as caught:
            match.build("m", {"name": "x"}, {"role": "debian"}, [{"resident_id": "civ01"}], {})
        self.assertEqual(caught.exception.code, "resident-field-absent")


class AssignmentTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.root = Path(self.folder.name)
        self.client = self.root / "deadlock.exe"
        self.client.write_bytes(b"")

    def tearDown(self):
        self.folder.cleanup()

    def test_assignment_keeps_resident_state_per_slot(self):
        body = match.build("m1", {"name": "deadlock_classic"}, {"role": "debian"},
                           [{"resident_id": "civ01", "hero": "haze", "body_id": "debian-wine"},
                            {"resident_id": "civ02", "hero": "bebop", "body_id": "debian-wine"}],
                           {"account_id": "1"})
        assigned = botfleet.assignment(body, self.client, root=self.root / "host")
        self.assertEqual(assigned["count"], 2)
        first, second = assigned["slots"]
        self.assertNotEqual(first["state_dir"], second["state_dir"])
        self.assertNotEqual(first["net_port"], second["net_port"])
        self.assertEqual(first["hidden"], "virtual-display")
        self.assertIn("-netconport", first["args"])
        self.assertTrue(first["launch"][0].endswith("xvfb-run"))
        self.assertEqual(first["launch"][-1], str(self.client))

    def test_assignment_refuses_a_missing_client(self):
        body = match.build("m1", {"name": "deadlock_classic"}, {"role": "debian"},
                           [{"resident_id": "civ01", "hero": "haze", "body_id": "debian-wine"}], {})
        with self.assertRaises(Refusal) as caught:
            botfleet.assignment(body, self.root / "absent.exe", root=self.root)
        self.assertEqual(caught.exception.code, "client-absent")

    def test_assignment_refuses_an_unverified_manifest(self):
        body = match.build("m1", {"name": "deadlock_classic"}, {"role": "debian"},
                           [{"resident_id": "civ01", "hero": "haze", "body_id": "debian-wine"}], {})
        body.pop("identity")
        with self.assertRaises(Refusal) as caught:
            botfleet.assignment(body, self.client, root=self.root)
        self.assertEqual(caught.exception.code, "match-unverified")

    def test_materialise_writes_a_resident_record(self):
        body = match.build("m1", {"name": "deadlock_classic"}, {"role": "debian"},
                           [{"resident_id": "civ01", "hero": "haze", "body_id": "debian-wine"}], {})
        assigned = botfleet.assignment(body, self.client, root=self.root / "host")
        result = botfleet.materialise(assigned["slots"])
        self.assertEqual(result["residents"], 1)
        record = Path(assigned["slots"][0]["state_dir"]) / "resident.json"
        self.assertEqual(json.loads(record.read_text(encoding="utf-8"))["resident_id"], "civ01")

    def test_host_report_names_every_missing_piece(self):
        report = botfleet.host_report(client=None)
        codes = {item["code"] for item in report["refusals"]}
        self.assertIn("client-absent", codes)
        if not botfleet.sys.platform.startswith("linux"):
            self.assertIn("host-not-linux", codes)


class HostGateTest(unittest.TestCase):
    def test_the_players_machine_is_not_a_bot_host(self):
        with self.assertRaises(Refusal) as caught:
            bots.up(root=".", count=1)
        self.assertEqual(caught.exception.code, "bot-host-player-machine")

    def test_a_local_harness_needs_an_explicit_flag(self):
        with self.assertRaises(Refusal) as caught:
            bots.up(root=".", count=1, host="local-dev")
        self.assertEqual(caught.exception.code, "local-dev-not-authorized")


if __name__ == "__main__":
    unittest.main()
