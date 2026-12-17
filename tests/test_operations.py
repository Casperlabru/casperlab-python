import json
import unittest
from pathlib import Path

from unittest.mock import patch

from casperlab import CasperLab
from casperlab.catalog import CATALOG

PORTAL = json.loads(Path(__file__).with_name("portal.json").read_text())
HOSTING = json.loads(Path(__file__).with_name("hosting.json").read_text())


class Operations(unittest.TestCase):
    @patch("casperlab.client.HTTPSConnection")
    def test_contract(self, connect):
        client = CasperLab("test")
        conn = connect.return_value
        res = conn.getresponse.return_value
        res.status = 200
        res.read.return_value = b'{"ok":true}'
        for name, spec in CATALOG.items():
            with self.subTest(operation=name):
                values = {"s": "demo", "i": 7, "b": True, "a": [], "o": {}}
                args = PORTAL.get(name) or HOSTING.get(name) or {k: values[spec["fields"][k]] for k in spec["required"]}
                for key, value in dict(cpu=80, mem=85, disk=90, mode="hourly", billing_period=3).items():
                    if name not in HOSTING and key in args:
                        args[key] = value
                if name in {"reinstall_vps", "enter_rescue"}:
                    args["iso_image_id"] = 2
                if name in {"reinstall_vps", "clone_vps"}:
                    args["ssh_keys"] = "public-test-key"
                if name == "format_disk":
                    args["mount"] = "/mnt/data"
                if name == "set_speed":
                    args["mbps"] = 500
                if name == "import_iso":
                    args["url"] = "https://example.org/demo.iso"
                if spec["method"] != "GET":
                    with self.assertRaises(ValueError):
                        client.execute(name, args)
                result = client.execute(name, args, confirmation=name)
                signed = name in HOSTING and "url" in args
                if name.startswith("download_"):
                    self.assertIn("base64", result)
                else:
                    self.assertEqual(result, {"ok": True})
                if signed:
                    self.assertNotIn("Authorization", conn.request.call_args.kwargs["headers"])
                    self.assertEqual(conn.request.call_args.args[1], args["url"].split(".ru")[1])
                    continue
                call = conn.request.call_args
                query = "?size_gb=7" if name == "disk_quote" else ""
                if name in {"read_file", "download_file", "delete_file"}:
                    from urllib.parse import urlencode
                    query = "?" + urlencode({"path": args["path"]})
                if name in PORTAL and spec["method"] == "GET":
                    from urllib.parse import urlencode
                    fields = {k: v for k, v in args.items() if "{" + k + "}" not in spec["path"]}
                    query = "?" + urlencode(fields) if fields else ""
                    self.assertIn("Authorization", call.kwargs["headers"])
                from urllib.parse import quote
                route = spec["path"].format(**args)
                self.assertEqual(call.args, (spec["method"], "/api/" + quote(route, safe="/@+-") + query))
                if name == "upload_files":
                    self.assertIn(b'filename="demo.txt"', call.kwargs["body"])
                    self.assertIn(b"Hello", call.kwargs["body"])
                    continue
                body = {k: v for k, v in args.items() if "{" + k + "}" not in spec["path"]}
                self.assertEqual(json.loads(call.kwargs["body"] or "{}"), {} if query else body)

    @patch("casperlab.client.HTTPSConnection")
    def test_guards(self, connect):
        client = CasperLab("test")
        for name, args in [
            ("delete_snapshot", {"vm_id": 1, "snapshot": "../app"}),
            ("register_domain", {"name": "example.ru", "domain_contact_id": 1}),
            ("restore_backup", {"vm_id": 1, "volid": "copy", "confirm": False}),
            ("set_firewall", {"vm_id": 1, "enabled": "false", "policy_in": "DROP", "rules": []}),
            ("list_ssl", {"url": "bad"}),
            ("download_site_export", dict(HOSTING["download_site_export"], service_id=8)),
            ("download_database_dump", dict(service_id=7, url="https://example.org/")),
            ("upload_files", dict(service_id=7, path="web", files=[dict(name="../x", base64="")])) ,
            ("clone_vps", dict(vm_id=1, billing_period=0)),
            ("reinstall_vps", dict(vm_id=1, confirm=True, password="test-pass")),
            ("enter_rescue", dict(vm_id=1, image_id=2, iso_image_id=3)),
            ("set_speed", dict(vm_id=1, mbps=100, monthly=10, charge=1)),
            ("reset_network", dict(vm_id=1, confirm=False)),
            ("format_disk", dict(vm_id=1, volume_id=2, mount="/mnt/../etc")),
            ("delete_disk", dict(vm_id=1, volume_id=2, confirm=False)),
            ("restore_offsite_backup", dict(vm_id=1, volid="store:backup/copy", confirm=False)),
            ("add_disk", dict(vm_id=2, size_gb=0)),
            ("change_period", dict(service_id=1, billing_period=7)),
            ("change_billing", dict(service_id=1, mode="daily")),
            ("set_alerts", dict(vm_id=1, cpu=49, mem=90, disk=90, down=True, cooldown_hours=1)),
        ]:
            with self.assertRaises(ValueError):
                client.execute(name, args, confirmation=name)
        connect.assert_not_called()
