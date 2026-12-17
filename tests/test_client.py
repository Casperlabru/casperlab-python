import json
import os
import unittest
from decimal import Decimal
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from casperlab import APIError, CasperLab, ResponseError, TransportError


def response(data, status=200, retry=None):
    res = Mock(status=status)
    res.read.return_value = json.dumps(data).encode()
    res.getheader.return_value = retry
    return res


class ClientTest(unittest.TestCase):
    def setUp(self):
        patcher = patch("casperlab.client.HTTPSConnection")
        self.connect = patcher.start()
        self.addCleanup(patcher.stop)
        self.conn = self.connect.return_value
        self.client = CasperLab("1|test")

    def test_account(self):
        self.conn.getresponse.return_value = response({"userData": {"balance": "123.45"}})
        with patch.dict(os.environ, CASPERLAB_API_TOKEN="2|env"):
            self.assertEqual(CasperLab(timeout=7).account.balance(), Decimal("123.45"))
        self.connect.assert_called_once_with("lk.casperlab.ru", timeout=7)
        call = self.conn.request.call_args
        self.assertEqual(call.args, ("GET", "/api/auth/user"))
        self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer 2|env")
        self.conn.close.assert_called_once()

    def test_invalid_input(self):
        for token in ("", "a\nb", "  "):
            with self.assertRaises(ValueError):
                CasperLab(token)
        for value in (True, 0, -1, "1/stop"):
            with self.assertRaises(ValueError):
                self.client.vps.restart(value)
        self.connect.assert_not_called()

    def test_lazy_pages(self):
        self.conn.getresponse.side_effect = [
            response({"current_page": p, "last_page": 2, "data": [{"id": p}],
                      "next_page_url": "https://example.org/"})
            for p in (1, 2)
        ]
        rows = self.client.vps.list()
        self.connect.assert_not_called()
        self.assertEqual(next(rows), {"id": 1})
        self.assertEqual(self.connect.call_count, 1)
        self.assertEqual(list(rows), [{"id": 2}])
        self.assertEqual([c.args for c in self.conn.request.call_args_list], [
            ("GET", "/api/vms?page=1"), ("GET", "/api/vms?page=2")
        ])

    def test_filters(self):
        for resource, path in [(self.client.services.list, "services"),
                               (self.client.billing.transactions, "transactions")]:
            self.conn.getresponse.return_value = response(
                {"data": [], "current_page": 1, "last_page": 1}
            )
            self.assertEqual(list(resource(search="тест & +")), [])
            url = urlsplit(self.conn.request.call_args.args[1])
            self.assertEqual(url.path, "/api/" + path)
            self.assertEqual(parse_qs(url.query), {"search": ["тест & +"], "page": ["1"]})

    def test_unpaged(self):
        self.conn.getresponse.return_value = response([{"id": 5}])
        self.assertEqual(self.client.domains.list(), [{"id": 5}])
        self.assertEqual(self.conn.request.call_args.args, ("GET", "/api/domains"))
        self.assertEqual(self.client.billing.invoices(number="A#1"), [{"id": 5}])
        self.assertEqual(self.conn.request.call_args.args, ("GET", "/api/invoices?number=A%231"))
        self.conn.getresponse.return_value = response({"results": []})
        self.assertEqual(self.client.domains.check("test.ru"), {"results": []})
        self.assertEqual(self.conn.request.call_args.args, ("GET", "/api/domains/check?q=test.ru"))

    def test_details_and_power(self):
        self.conn.getresponse.return_value = response({"message": "ok"})
        for action, path in [(self.client.services.get, "services/7"),
                             (self.client.vps.get, "vms/7"),
                             (self.client.vps.live, "vms/7/live")]:
            action(7)
            self.assertEqual(self.conn.request.call_args.args, ("GET", "/api/" + path))
        for name in ("start", "stop", "restart"):
            self.assertEqual(getattr(self.client.vps, name)(7), {"message": "ok"})
            self.assertEqual(self.conn.request.call_args.args, ("POST", f"/api/vms/7/{name}"))

    def test_errors(self):
        for status in (302, 401, 403, 422, 429, 500):
            self.conn.getresponse.return_value = response({"message": "1|test"}, status, "60")
            with self.assertRaises(APIError) as caught:
                self.client.vps.get(1)
            error = caught.exception
            self.assertEqual(error.status, status)
            self.assertEqual(error.retry_after, "60")
            self.assertNotIn("1|test", str(error))
        self.assertEqual(self.connect.call_count, 6)

    def test_bad_response(self):
        res = response({})
        self.conn.getresponse.return_value = res
        with self.assertRaises(ResponseError):
            list(self.client.vps.list())
        res.read.return_value = b"<html>"
        with self.assertRaises(ResponseError):
            self.client.vps.get(1)

    def test_no_retry_after_timeout(self):
        self.conn.getresponse.side_effect = TimeoutError()
        with self.assertRaises(TransportError):
            self.client.vps.restart(1)
        self.conn.request.assert_called_once()
        self.conn.close.assert_called_once()
