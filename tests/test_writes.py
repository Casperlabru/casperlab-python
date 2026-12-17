import json
import unittest
from unittest.mock import patch

from casperlab import CasperLab


class Writes(unittest.TestCase):
    def setUp(self):
        patcher = patch("casperlab.client.HTTPSConnection")
        self.addCleanup(patcher.stop)
        self.conn = patcher.start().return_value
        response = self.conn.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"records":[],"message":"ok"}'
        self.client = CasperLab("test")

    def test_confirm(self):
        for fn in (self.client.services.cancel, self.client.vps.delete):
            with self.assertRaises(ValueError):
                fn(42, confirm_id=43)
        self.conn.request.assert_not_called()

    def test_services(self):
        self.client.services.set_auto_renew(5, False)
        self.assertEqual(json.loads(self.conn.request.call_args.kwargs["body"]), {"auto_renew": False})
        self.client.services.cancel_preview(5)
        self.client.services.cancel(5, confirm_id=5)
        self.client.vps.delete(9, confirm_id=9)
        self.assertEqual([x.args for x in self.conn.request.call_args_list], [
            ("PUT", "/api/services/5"), ("GET", "/api/services/5/cancel"),
            ("DELETE", "/api/services/5"), ("DELETE", "/api/vms/9")])

    def test_dns(self):
        record = {"type": "MX", "content": "mail.example.org", "subdomain": "@"}
        new = dict(record, priority=0, ttl=600)
        dns = self.client.dns
        self.assertEqual(dns.list(5), [])
        dns.create(5, new)
        dns.update(5, new, new)
        self.assertEqual(json.loads(self.conn.request.call_args.kwargs["body"]), dict(new, old=record))
        dns.delete(5, new)
        self.assertEqual(json.loads(self.conn.request.call_args.kwargs["body"]), record)
        self.assertEqual([x.args[0] for x in self.conn.request.call_args_list], ["GET", "POST", "PUT", "DELETE"])
