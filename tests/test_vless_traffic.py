import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load_backend_namespace():
    source = (ROOT / "app" / "server.py").read_text(encoding="utf-8")
    namespace = {"__name__": "hy2_aio_vless_traffic_test"}
    exec(compile(source, "server.py", "exec"), namespace)
    return namespace


class XrayApiPortTests(unittest.TestCase):
    def setUp(self):
        self.ns = load_backend_namespace()

    def test_default_api_port_is_10085(self):
        self.assertEqual(10085, self.ns["resolve_xray_api_port"]({}))

    def test_explicit_api_port_is_respected(self):
        self.assertEqual(12345, self.ns["resolve_xray_api_port"]({"XRAY_API_PORT": "12345"}))

    def test_avoids_collision_with_existing_ports(self):
        env = {"PANEL_PORT": "443", "STATS_PORT": "10085", "XRAY_PORT": "10086"}
        self.assertEqual(10087, self.ns["resolve_xray_api_port"](env))


class XrayStatsParsingTests(unittest.TestCase):
    def setUp(self):
        self.ns = load_backend_namespace()

    def test_parse_xray_stats_payload(self):
        payload = {
            "stat": [
                {"name": "inbound>>>vless-in>>>traffic>>>uplink", "value": 999},
                {"name": "user>>>alice>>>traffic>>>uplink", "value": 1200},
                {"name": "user>>>alice>>>traffic>>>downlink", "value": "3400"},
                {"name": "user>>>bob>>>traffic>>>downlink", "value": 500},
            ]
        }
        parsed = self.ns["parse_xray_stats_payload"](payload)
        self.assertEqual(
            {
                "alice": {"tx": 1200, "rx": 3400},
                "bob": {"tx": 0, "rx": 500},
            },
            parsed,
        )

    def test_parse_xray_stats_payload_handles_empty(self):
        self.assertEqual({}, self.ns["parse_xray_stats_payload"]({}))
        self.assertEqual({}, self.ns["parse_xray_stats_payload"]({"stat": []}))
        self.assertEqual({}, self.ns["parse_xray_stats_payload"](None))

    def test_parse_xray_online_payload_dict_and_list(self):
        self.assertEqual(
            ["203.0.113.5", "203.0.113.6"],
            self.ns["parse_xray_online_payload"](
                {"name": "user>>>alice>>>online", "ips": {"203.0.113.5": 1700000000, "203.0.113.6": 1700000001}}
            ),
        )
        self.assertEqual(
            ["198.51.100.2"],
            self.ns["parse_xray_online_payload"](
                {"ips": [{"ip": "198.51.100.2", "time": 1700000000}, {"ip": "198.51.100.2"}]}
            ),
        )
        self.assertEqual([], self.ns["parse_xray_online_payload"]({}))


class XrayRebuildStatsConfigTests(unittest.TestCase):
    def test_rebuild_enables_stats_api_and_keeps_single_inbound(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env_file = root / "config.env"
            users_file = root / "users.json"
            out_file = root / "xray.json"
            env_file.write_text(
                "\n".join(
                    [
                        "HY2_PORT=8443",
                        "PANEL_PORT=443",
                        "XRAY_PORT=8443",
                        "REALITY_PRIVATE_KEY=priv-key",
                        "REALITY_SHORT_ID=abcd1234",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            users_file.write_text(
                json.dumps(
                    {
                        "alice": {
                            "password": "x",
                            "vless_id": "11111111-2222-4333-8444-555555555555",
                            "disabled": False,
                        }
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            source = (ROOT / "app" / "rebuild_xray.py").read_text(encoding="utf-8")
            keys = {
                "HY2_ENV_FILE": str(env_file),
                "HY2_USERS_FILE": str(users_file),
                "HY2_XRAY_CONFIG": str(out_file),
            }
            with patch.dict(os.environ, keys, clear=False):
                exec(compile(source, "rebuild_xray.py", "exec"), {"__name__": "test"})
            config = json.loads(out_file.read_text(encoding="utf-8"))
            self.assertEqual({}, config["stats"])
            self.assertEqual("127.0.0.1:10085", config["api"]["listen"])
            self.assertIn("StatsService", config["api"]["services"])
            lvl0 = config["policy"]["levels"]["0"]
            self.assertTrue(lvl0["statsUserUplink"])
            self.assertTrue(lvl0["statsUserDownlink"])
            self.assertTrue(lvl0["statsUserOnline"])
            self.assertEqual(1, len(config["inbounds"]))
            self.assertEqual(0, config["inbounds"][0]["settings"]["clients"][0]["level"])


class CollectVlessTrafficTests(unittest.TestCase):
    def setUp(self):
        self.ns = load_backend_namespace()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.env_file = self.root / "config.env"
        self.users_file = self.root / "users.json"
        self.mode_file = self.root / "client-mode.json"
        self.state_file = self.root / "state.json"
        self.data_file = self.root / "data.json"
        self.users_csv = self.root / "users.csv"
        self.history_csv = self.root / "history.csv"
        self.hy2_off = self.root / "hy2.off"
        self.xray_off = self.root / "xray.off"
        self.apply_err = self.root / "apply-error.txt"
        self.fake_xray_bin = self.root / "xray"
        self.fake_xray_bin.write_text("#!/bin/sh\n", encoding="utf-8")

        self.env_file.write_text(
            "\n".join(
                [
                    "PUBLIC_IP=203.0.113.10",
                    "DOMAIN=example.com",
                    "NETWORK_INTERFACE=eth0",
                    "TOTAL_BYTES=1000000000",
                    "API_SECRET=sec",
                    "HY2_PORT=8443",
                    "XRAY_PORT=8443",
                    "PANEL_PORT=443",
                    "STATS_PORT=9999",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        self.users_file.write_text(
            json.dumps(
                {
                    "alice": {
                        "password": "p",
                        "token": "t",
                        "vless_id": "11111111-2222-4333-8444-555555555555",
                        "disabled": False,
                    }
                }
            )
            + "\n",
            encoding="utf-8",
        )
        self.mode_file.write_text('{"default":{"mode":"bbr"},"users":{}}\n', encoding="utf-8")

        self.ns.update(
            {
                "ENV_FILE": self.env_file,
                "USERS_FILE": self.users_file,
                "MODE_FILE": self.mode_file,
                "STATE_FILE": self.state_file,
                "DATA_FILE": self.data_file,
                "USERS_CSV": self.users_csv,
                "HISTORY_CSV": self.history_csv,
                "HY2_OFF_FILE": self.hy2_off,
                "XRAY_OFF_FILE": self.xray_off,
                "APPLY_ERROR_FILE": self.apply_err,
                "XRAY_BIN": self.fake_xray_bin,
                "net_counters": lambda _iface: (10000, 20000),
                "hysteria_connect_log_lines": lambda: [],
                "service_status": lambda _name: "active",
                "cpu_percent": lambda: 5.0,
                "memory_info": lambda: {"total": 1000, "used": 200, "percent": 20.0},
                "server_country_code": lambda _env: "US",
                "apply_web_permissions": lambda: None,
                "hysteria_instance_marker": lambda: "100@1",
                "xray_instance_marker": lambda: "200@1",
            }
        )

    def tearDown(self):
        self.tmp.cleanup()

    def _run_collect(self):
        with patch.object(self.ns["os"], "getloadavg", return_value=(0.1, 0.1, 0.1), create=True):
            real_read_text = Path.read_text

            def fake_read_text(path_obj, *args, **kwargs):
                if str(path_obj).replace("\\", "/") == "/proc/uptime":
                    return "1234.5 0.0\n"
                return real_read_text(path_obj, *args, **kwargs)

            with patch.object(Path, "read_text", fake_read_text):
                return self.ns["collect"](run_backup=False)

    def test_combines_hy2_and_vless_traffic_and_online(self):
        self.ns["hysteria_api"] = lambda path, _secret, **_kw: (
            {"alice": {"tx": 100, "rx": 400}}
            if path == "/traffic"
            else {"alice": 1}
            if path == "/online"
            else {}
        )
        self.ns["xray_traffic_stats"] = lambda _env: {"alice": {"tx": 300, "rx": 700}}
        self.ns["xray_online_ips"] = lambda _env, _names: {"alice": ["198.51.100.9"]}

        data = self._run_collect()
        alice = data["users"][0]
        self.assertEqual(400, alice["upload"])
        self.assertEqual(1100, alice["download"])
        self.assertEqual(1500, alice["total"])
        self.assertEqual(1500, alice["lifetime_total"])
        self.assertEqual(2, alice["online"])
        self.assertEqual("198.51.100.9", alice["client_ip"])
        self.assertNotEqual("从未", alice["last_active"])
        self.assertEqual([], data["errors"])

    def test_vless_only_when_hy2_is_off(self):
        self.hy2_off.write_text("1\n", encoding="utf-8")
        self.ns["hysteria_api"] = lambda *_a, **_kw: (_ for _ in ()).throw(AssertionError("should not call hy2"))
        self.ns["xray_traffic_stats"] = lambda _env: {"alice": {"tx": 250, "rx": 750}}
        self.ns["xray_online_ips"] = lambda _env, _names: {"alice": ["198.51.100.7"]}

        data = self._run_collect()
        alice = data["users"][0]
        self.assertEqual(250, alice["upload"])
        self.assertEqual(750, alice["download"])
        self.assertEqual(1000, alice["total"])
        self.assertEqual(1, alice["online"])
        self.assertEqual("198.51.100.7", alice["client_ip"])

    def test_xray_restart_resets_only_xray_baseline(self):
        self.ns["hysteria_api"] = lambda path, _secret, **_kw: (
            {"alice": {"tx": 500, "rx": 500}} if path == "/traffic" else {}
        )
        self.ns["xray_traffic_stats"] = lambda _env: {"alice": {"tx": 200, "rx": 300}}
        self.ns["xray_online_ips"] = lambda _env, _names: {}

        first = self._run_collect()
        self.assertEqual(700, first["users"][0]["upload"])
        self.assertEqual(800, first["users"][0]["download"])

        # Xray restarts (new PID@starttime), counter resets from 200/300 to 250/350
        # Hysteria did NOT restart and stays at 500/500
        self.ns["xray_instance_marker"] = lambda: "300@2"
        self.ns["xray_traffic_stats"] = lambda _env: {"alice": {"tx": 250, "rx": 350}}

        second = self._run_collect()
        # Full 250/350 post-restart bytes are added, while Hysteria adds 0 (not re-counted)
        self.assertEqual(950, second["users"][0]["upload"])
        self.assertEqual(1150, second["users"][0]["download"])

    def test_skips_xray_api_when_vless_is_off(self):
        self.xray_off.write_text("1\n", encoding="utf-8")
        self.ns["hysteria_api"] = lambda path, _secret, **_kw: {}
        self.ns["xray_traffic_stats"] = lambda *_a, **_kw: (_ for _ in ()).throw(AssertionError("should not call xray"))

        data = self._run_collect()
        self.assertEqual([], data["errors"])
        self.assertEqual(0, data["users"][0]["total"])


if __name__ == "__main__":
    unittest.main()
