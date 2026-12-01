import json
import socket
import tempfile
import unittest
from pathlib import Path

from classic import bots
from classic.errors import Refusal


def sdk(folder, line=".\\deadlock.exe -tools -clientonly -insecure", name="deadlock with Tools.bat"):
    root = Path(folder) / "csdk"
    binary = root / "game" / "bin" / "win64" / "deadlock.exe"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"")
    script = root / "game" / "bin" / "win64" / name
    script.write_text(f"set VPROJECT=1\r\n{line}\r\n", encoding="utf-8")
    return root


class LauncherTest(unittest.TestCase):
    def test_reads_the_sdk_launcher(self):
        with tempfile.TemporaryDirectory() as folder:
            root = sdk(folder)
            found = bots.launcher(root)
            self.assertTrue(found["exe"].endswith("deadlock.exe"))
            self.assertIn("-clientonly", found["args"])
            self.assertTrue(Path(found["source"]).is_file())

    def test_missing_launcher_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(Refusal) as caught:
                bots.launcher(Path(folder))
            self.assertEqual(caught.exception.code, "launcher-absent")

    def test_missing_args_line_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            root = sdk(folder, line="echo nothing")
            with self.assertRaises(Refusal) as caught:
                bots.launcher(root)
            self.assertEqual(caught.exception.code, "launcher-args-absent")

    def test_unknown_group_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(Refusal) as caught:
                bots.launcher(Path(folder), group="spectator")
            self.assertEqual(caught.exception.code, "bot-group-unknown")


class PlanTest(unittest.TestCase):
    def test_plan_is_headless_and_per_bot(self):
        with tempfile.TemporaryDirectory() as folder:
            root = sdk(folder)
            body = bots.plan(root, count=2, out=Path(folder) / "fleet")
            self.assertEqual(body["count"], 2)
            first, second = body["bots"]
            for flag in ("-novid", "-nosound", "-console", "-condebug", "-windowed", "-insecure"):
                self.assertIn(flag, first["args"])
            self.assertEqual(first["hidden"], "offscreen")
            self.assertNotEqual(first["log"], second["log"])
            self.assertEqual([bot["bot_id"] for bot in body["bots"]], ["civ01", "civ02"])
            self.assertIn("+name", first["args"])

    def test_zero_bots_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = sdk(folder)
            with self.assertRaises(Refusal) as caught:
                bots.plan(root, count=0)
            self.assertEqual(caught.exception.code, "bot-count-invalid")

    def test_map_and_extra_arguments_are_appended(self):
        with tempfile.TemporaryDirectory() as folder:
            root = sdk(folder)
            body = bots.plan(root, count=1, out=Path(folder) / "fleet", map_name="citadel_classic", extra=["-high"])
            args = body["bots"][0]["args"]
            self.assertIn("-high", args)
            self.assertEqual(args[-2:], ["+map", "citadel_classic"])

    def test_server_group_uses_the_server_launcher(self):
        with tempfile.TemporaryDirectory() as folder:
            root = sdk(folder, line=".\\deadlock.exe -vulkan", name="deadlock with Tools - server.bat")
            body = bots.plan(root, count=1, out=Path(folder) / "fleet", group="server")
            self.assertEqual(body["group"], "server")
            self.assertIn("-vulkan", body["bots"][0]["args"])


class RegistryTest(unittest.TestCase):
    def test_latest_row_wins(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            bots._record(bots.registry(out), {"bot_id": "civ01", "kind": "bot.started", "pid": 10})
            bots._record(bots.registry(out), {"bot_id": "civ01", "kind": "bot.exited", "pid": 10})
            state = bots.fleet_state(out)
            self.assertEqual(state["civ01"]["kind"], "bot.exited")
            self.assertEqual(len(bots.rows(out)), 2)

    def test_report_names_a_recorded_but_dead_bot(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            bots._record(bots.registry(out), {"bot_id": "civ09", "kind": "bot.started", "pid": 999999,
                                              "log": str(out / "civ09" / "console.log"), "headless": True})
            body = bots.report(out)
            self.assertEqual(body["count"], 1)
            self.assertFalse(body["bots"][0]["alive"])
            self.assertTrue(body["bots"][0]["headless"])

    def test_command_for_an_unrecorded_bot_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(Refusal) as caught:
                bots.command("civ01", "status", out=Path(folder))
            self.assertEqual(caught.exception.code, "bot-not-recorded")

    def test_down_for_an_unrecorded_bot_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(Refusal) as caught:
                bots.down("civ01", out=Path(folder))
            self.assertEqual(caught.exception.code, "bot-not-recorded")


class TunnelTest(unittest.TestCase):
    def test_reads_the_quick_tunnel_url(self):
        text = "INF |  https://plain-voice-1234.trycloudflare.com  |\n"
        self.assertEqual(bots._tunnel_url(text), "https://plain-voice-1234.trycloudflare.com")

    def test_no_url_is_none(self):
        self.assertIsNone(bots._tunnel_url("no tunnel here"))


class ProbeTest(unittest.TestCase):
    def test_probe_reads_the_page_and_the_report(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            bots._record(bots.registry(out), {"bot_id": "civ01", "kind": "bot.ready", "pid": 999999})
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            result = bots.probe(port=port, out=out)
            self.assertTrue(result["ok"], json.dumps(result["checks"]))
            self.assertEqual(result["count"], 1)


if __name__ == "__main__":
    unittest.main()
