import json
import os
from collections.abc import Iterator
from decimal import Decimal, InvalidOperation
from http.client import HTTPException, HTTPSConnection
from typing import Any
from urllib.parse import urlencode

from .operations import prepare

Record = dict[str, Any]


class CasperLabError(Exception):
    """Base error for CasperLab requests."""


class TransportError(CasperLabError):
    """Connection failed. A submitted operation may still have run."""


class ResponseError(CasperLabError):
    """The response did not match the API format."""


class APIError(CasperLabError):
    def __init__(self, status: int, details: Record, retry_after: str | None):
        self.status = status
        self.details = details
        self.retry_after = retry_after
        super().__init__(f"CasperLab API returned HTTP {status}")


def _record(value: Any) -> Record:
    if not isinstance(value, dict):
        raise ResponseError("Expected a JSON object")
    return value


def _records(value: Any) -> list[Record]:
    if not isinstance(value, list):
        raise ResponseError("Expected a JSON array")
    return [_record(item) for item in value]


def _id(value: int) -> int:
    if type(value) is not int or value < 1:
        raise ValueError("Expected a positive integer ID")
    return value


def _dns(record: Record, *, identity: bool = False) -> Record:
    result = {key: record.get(key) for key in ("type", "subdomain", "content")}
    if not all(isinstance(value, str) and value.strip() for value in result.values()):
        raise ValueError("Expected DNS type, subdomain and content")
    if not identity:
        for key in ("ttl", "priority"):
            if record.get(key) is not None:
                result[key] = record[key]
    return result


class _HTTP:
    def __init__(self, token: str, timeout: float):
        self._token = token
        self._timeout = timeout

    def request(self, method: str, path: str, /, *, body: Record | None = None, signed=False, binary=False,
                **params: str | int | None) -> Any:
        query = urlencode({k: v for k, v in params.items() if v is not None})
        url = "/api/" + path + ("?" + query if query else "")
        conn = HTTPSConnection("lk.casperlab.ru", timeout=self._timeout)
        try:
            headers = {"Accept": "application/json", "User-Agent": "casperlab-python/1.0.0"}
            if not signed:
                headers["Authorization"] = f"Bearer {self._token}"
            if isinstance(body, tuple):
                payload, headers["Content-Type"] = body
            else:
                headers["Content-Type"] = "application/json"
                payload = json.dumps(body) if body is not None else None
            conn.request(method, url, body=payload, headers=headers)
            response = conn.getresponse()
            raw = response.read()
        except (OSError, HTTPException) as exc:
            raise TransportError("CasperLab request failed") from exc
        finally:
            conn.close()

        ok = 200 <= response.status < 300
        if ok and binary:
            import base64
            return {"base64": base64.b64encode(raw).decode()}
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeError):
            if ok:
                raise ResponseError("Invalid JSON response") from None
            data = {}
        if not ok:
            details = data if isinstance(data, dict) else {}
            raise APIError(response.status, details, response.getheader("Retry-After"))
        return data

    def pages(self, path: str, **params: str | None) -> Iterator[Record]:
        page = 1
        while True:
            result = _record(self.request("GET", path, page=page, **params))
            last = result.get("last_page")
            if result.get("current_page") != page or type(last) is not int or last < 1:
                raise ResponseError("Invalid pagination metadata")
            yield from _records(result.get("data"))
            if page >= last:
                return
            page += 1


class _Resource:
    def __init__(self, http: _HTTP):
        self._http = http


class Account(_Resource):
    def get(self) -> Record:
        return _record(_record(self._http.request("GET", "auth/user")).get("userData"))

    def balance(self) -> Decimal:
        try:
            amount = Decimal(str(self.get()["balance"]))
        except (KeyError, InvalidOperation):
            raise ResponseError("Invalid account balance") from None
        if not amount.is_finite():
            raise ResponseError("Invalid account balance")
        return amount


class Services(_Resource):
    def list(self, *, status: str | None = None, search: str | None = None) -> Iterator[Record]:
        return self._http.pages("services", status=status, search=search)

    def get(self, service_id: int) -> Record:
        return _record(self._http.request("GET", f"services/{_id(service_id)}"))

    def set_auto_renew(self, service_id: int, enabled: bool) -> Record:
        if type(enabled) is not bool:
            raise ValueError("Expected a boolean")
        return _record(self._http.request("PUT", f"services/{_id(service_id)}", body={"auto_renew": enabled}))

    def cancel_preview(self, service_id: int) -> Record:
        return _record(self._http.request("GET", f"services/{_id(service_id)}/cancel"))

    def cancel(self, service_id: int, *, confirm_id: int) -> Record:
        if _id(service_id) != _id(confirm_id):
            raise ValueError("Service ID confirmation mismatch")
        return _record(self._http.request("DELETE", f"services/{service_id}"))


class VPS(_Resource):
    def list(self) -> Iterator[Record]:
        return self._http.pages("vms")

    def get(self, vm_id: int) -> Record:
        return _record(self._http.request("GET", f"vms/{_id(vm_id)}"))

    def live(self, vm_id: int) -> Record:
        return _record(self._http.request("GET", f"vms/{_id(vm_id)}/live"))

    def start(self, vm_id: int) -> Record:
        return _record(self._http.request("POST", f"vms/{_id(vm_id)}/start"))

    def stop(self, vm_id: int) -> Record:
        return _record(self._http.request("POST", f"vms/{_id(vm_id)}/stop"))

    def restart(self, vm_id: int) -> Record:
        return _record(self._http.request("POST", f"vms/{_id(vm_id)}/restart"))

    def delete(self, vm_id: int, *, confirm_id: int) -> Record:
        if _id(vm_id) != _id(confirm_id):
            raise ValueError("VM ID confirmation mismatch")
        return _record(self._http.request("DELETE", f"vms/{vm_id}"))


class DNS(_Resource):
    def list(self, domain_id: int) -> list[Record]:
        zone = _record(self._http.request("GET", f"domains/{_id(domain_id)}/dns"))
        return _records(zone.get("records"))

    def create(self, domain_id: int, record: Record) -> Record:
        return _record(self._http.request("POST", f"domains/{_id(domain_id)}/dns", body=_dns(record)))

    def update(self, domain_id: int, old: Record, record: Record) -> Record:
        body = {**_dns(record), "old": _dns(old, identity=True)}
        return _record(self._http.request("PUT", f"domains/{_id(domain_id)}/dns", body=body))

    def delete(self, domain_id: int, record: Record) -> Record:
        return _record(self._http.request("DELETE", f"domains/{_id(domain_id)}/dns",
                                         body=_dns(record, identity=True)))


class Domains(_Resource):
    def list(self) -> list[Record]:
        return _records(self._http.request("GET", "domains"))

    def check(self, query: str) -> Record:
        return _record(self._http.request("GET", "domains/check", q=query))


class Billing(_Resource):
    def invoices(self, *, number: str | None = None) -> list[Record]:
        return _records(self._http.request("GET", "invoices", number=number))

    def transactions(self, *, status: str | None = None, search: str | None = None) -> Iterator[Record]:
        return self._http.pages("transactions", status=status, search=search)


class CasperLab:
    def __init__(self, token: str | None = None, *, timeout: float = 30):
        if token is None:
            token = os.getenv("CASPERLAB_API_TOKEN", "")
        if not token or not token.isascii() or not token.isprintable() or " " in token:
            raise ValueError("Provide a valid token or set CASPERLAB_API_TOKEN")
        if timeout <= 0:
            raise ValueError("Timeout must be positive")
        http = _HTTP(token, timeout)
        self.account = Account(http)
        self.services = Services(http)
        self.vps = VPS(http)
        self.domains = Domains(http)
        self.dns = DNS(http)
        self.billing = Billing(http)
        self._http = http

    def execute(self, name: str, params: Record | None = None, *, confirmation: str | None = None) -> Any:
        """Run an operation from OPERATIONS.md. Writes require the exact operation name."""
        method, path, data = prepare(name, params if params is not None else {}, confirmation)
        from .operations import SIGNED
        if method == "GET" or name == "delete_file":
            return self._http.request(method, path, signed=name in SIGNED,
                                      binary=name.startswith("download_"), **data)
        return self._http.request(method, path, body=data or None)
