import unittest
from unittest import mock

from classic import server_body


class ServerBodyTest(unittest.TestCase):
    def test_status_parses_body(self):
        body = server_body.ServerBody(port=27118)
        reply = ("civilian civ01 slot=7 hero=Viscous pawn=12.5,3,9 health=120 "
                 "goal=none brain=fake-client")
        with mock.patch.object(server_body.bots, "netconsole", return_value={"reply": reply}):
            result = body.status("civ01")
        self.assertTrue(result["ok"])
        self.assertEqual(result["body"]["resident"], "civ01")
        self.assertEqual(result["body"]["slot"], "7")
        self.assertEqual(result["body"]["brain"], "fake-client")

    def test_unknown_command_is_refused(self):
        body = server_body.ServerBody(port=27118)
        with mock.patch.object(server_body.bots, "netconsole",
                               return_value={"reply": "Unknown command: dw_civ_status"}):
            result = body.status("civ01")
        self.assertFalse(result["ok"])
        self.assertIsNone(result["body"])

    def test_spawn_keeps_the_resident_name(self):
        body = server_body.ServerBody(port=27118)
        with mock.patch.object(server_body.bots, "netconsole",
                               return_value={"reply": "civilian civ01 spawned"}) as send:
            result = body.spawn("civ01", "viscous", 2)
        self.assertTrue(result["ok"])
        self.assertEqual(send.call_args.args[1], "dw_civ_spawn civ01 viscous 2")

    def test_capabilities_names_the_plugin_transport(self):
        body = server_body.ServerBody(port=27118)
        report = body.capabilities()
        self.assertEqual(report["transport"], "netconport")
        self.assertIn("dw_civ_spawn", report["commands"])
        self.assertIn("dw_civ_action", report["commands"])


if __name__ == "__main__":
    unittest.main()
