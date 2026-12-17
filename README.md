# CasperLab Python SDK

[Release 1.0.0](CHANGELOG.md) · [Security](SECURITY.md) · [MIT](LICENSE)

Python 3.10+ client for the [CasperLab API](https://lk.casperlab.ru/docs/api).
No runtime dependencies.

Install from the SDK directory with `python -m pip install .`.
Set `CASPERLAB_API_TOKEN` in your environment using a personal API token from the portal.

```python
from casperlab import CasperLab

client = CasperLab()
for vm in client.vps.list():
    print(vm["id"], vm["name"], vm["status"])
```

This example requires `vps:read`. [Русская версия](README.ru.md)

## Methods

| Call on `client` | Token permission | Result |
| --- | --- | --- |
| `account.get()`, `account.balance()` | `billing:read` | User dictionary or Decimal balance |
| `billing.invoices(number=None)` | `billing:read` | Up to 500 newest invoices, optionally filtered by number |
| `billing.transactions(status=None, search=None)` | `billing:read` | Lazy iterator |
| `services.list(status=None, search=None)` | `services:read` | Lazy iterator |
| `services.get(service_id)` | `services:read` | Service dictionary |
| `vps.list()` | `vps:read` | Lazy iterator |
| `vps.get(vm_id)`, `vps.live(vm_id)` | `vps:read` | VM details or live status dictionary |
| `vps.start(vm_id)`, `vps.stop(vm_id)`, `vps.restart(vm_id)` | `vps:write` | Sends a power command immediately and returns the API message dictionary |
| `domains.list()`, `domains.check(query)` | `domains:read` | Up to 500 newest domains or a dictionary with availability results |

Iterators fetch pages on demand and yield dictionaries. Avoid logging full responses, which may contain private data or credentials.

## Errors

`CasperLab(timeout=30)` sets the socket timeout in seconds. Catch `APIError` for HTTP failures
(`status`, `details`, and the raw `retry_after` header), `ResponseError` for malformed
responses, or `TransportError` for network failures. All inherit from `CasperLabError`.
The client does not retry automatically. Check VM state before repeating a power command.

## Development

After installation, run `python -m unittest discover -s tests -v`. Tests use simulated responses.
See [examples](examples/) for read-only scripts.

## Changes and deletion (1.0.0)

Cancellation of a VPS service destroys the linked VM. Deleting a VM can also cancel its service. Use one operation only. Check the cancellation preview first. Never automatically retry a write after a timeout. The calls below are independent. For cancellation or VM deletion supply the same ID twice. Autopay and cancellation need `services:write`, the preview needs `services:read`. VM deletion requires `vps:write`. DNS reads and changes use `domains:read` and `domains:write`.

```
client.services.set_auto_renew(service_id, False)
client.services.cancel_preview(service_id)
client.services.cancel(service_id, confirm_id=confirmed_service_id)
client.vps.delete(vm_id, confirm_id=confirmed_vm_id)
client.dns.list(domain_id)
client.dns.create(domain_id, record)
client.dns.update(domain_id, old, record)
client.dns.delete(domain_id, record)
```

Use the exact original DNS type, subdomain and content for matching. New records can include ttl and priority. Example JSON `{"type":"A","subdomain":"www","content":"192.0.2.1"}`.

## Operations in 1.0.0

See the [operation and token scope reference](OPERATIONS.md) for VPS orders and plans, backups, snapshots, firewall, hosting databases and email, domains, SSL, tickets and webhooks. Confirm writes with the exact operation name. Check IDs and prices before ordering. Restores overwrite data. Check state after timeouts before retrying. Keep responses out of logs as they can contain secrets.



```python
client.execute('list_backups', {'vm_id': 7})
# client.execute('create_snapshot', {'vm_id': 7, 'name': 'before'}, confirmation='create_snapshot')
```

## Infrastructure in 0.4.0

The [catalog](OPERATIONS.md) adds 30 operations for monitoring, disks, IPs, PTR, offsite backups, billing and offers. Use additional GB for disk_quote and the final size for grow_disk or grow_system_disk. Growth is irreversible. set_alerts replaces all five settings. Disk deletion and offsite restore require confirm=true and operation confirmation. Verify prices and check remote state before retrying.

```python
client.execute('disk_quote', {'vm_id': 7, 'size_gb': 20})
```

## VPS management in 0.5.0

See the [catalog](OPERATIONS.md) for 18 new operations. Choose one node image for reinstall or rescue. Provide a public SSH key or password for clones and reinstalls. Reinstallation erases data. Both reinstall and network reset require confirm=true and operation confirmation. Check clone and image storage fees. Pass mbps, monthly and charge from one vps_traffic offer to set_speed. Keep passwords, user_data, app output and console sessions out of logs.



```python
client.execute('node_images', {'vm_id': 7})
# session = client.execute('vps_console', {'vm_id': 7}, confirmation='vps_console')
```

## Hosting in 0.6.0

See the [catalog](OPERATIONS.md) for all 84 additions. Use the hosting service_id and confirm writes by name. Select web, db, mail, cron and dns explicitly for restores. Review plan and add-on charges. Deployment and uploads can overwrite files. Use paths under web/. File transfers are buffered in memory with base64 content. Keep passwords and signed links out of logs.



```python
client.execute('hosting_domains', {'service_id': 7})
# client.execute('deploy_git', {'service_id': 7, 'domain': 'example.org'}, confirmation='deploy_git')
```

## Domains, monitoring, billing and support in 0.7.0

The [catalog](OPERATIONS.md) adds 52 operations. Confirm writes with the exact operation name. Review the invoice and billing profile before paying. After a timeout check invoice_status before retrying. Domain transfer and WHOIS privacy can incur charges.

Use the message attachment's stored_name for download_attachment. SDK downloads return base64. The download_ssl archive may include a private key. Reading webhook_secret requires webhooks:write. Keep files and passwords out of logs.



```python
from casperlab import CasperLab

client = CasperLab()
report = client.execute("spend_report", {"months": 3, "group": "category"})
monitor = client.execute("get_monitor", {"service_id": 7})
```
