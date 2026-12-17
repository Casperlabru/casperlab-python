# CasperLab Python SDK

[Релиз 1.0.0](CHANGELOG.md) · [Безопасность](SECURITY.md) · [MIT](LICENSE)

Клиент [API кабинета CasperLab](https://lk.casperlab.ru/docs/api) для Python 3.10+.

Из каталога SDK выполните `python -m pip install .`. Создайте в кабинете персональный токен с правом `vps:read` и передайте его через переменную окружения `CASPERLAB_API_TOKEN`.

```python
from casperlab import CasperLab

for vm in CasperLab().vps.list():
    print(vm["id"], vm["name"], vm["status"])
```

[Справочник методов и прав](README.md) · [Примеры](examples/)

Списки VPS, услуг и транзакций загружаются по мере обхода. Для доменов и счетов кабинет возвращает до 500 последних записей. Более старый счёт можно запросить по номеру через `client.billing.invoices(number="...")`.

Методы `start`, `stop` и `restart` сразу отправляют команду серверу. После сетевого сбоя проверьте состояние VPS перед повторным вызовом. В ответах могут быть персональные данные и реквизиты доступа. Не записывайте полные ответы в журнал.

## Изменения и удаление (1.0.0)

Отмена услуги VPS уничтожает привязанную машину. Удаление VPS также может отменить услугу. Выберите одну операцию. Сначала проверьте расчёт возврата. После сетевого сбоя проверьте результат перед повтором. Ниже приведены независимые вызовы. Для отмены услуги и удаления VPS повторите соответствующий ID. Автопродление и отмена требуют `services:write`, предпросмотр — `services:read`. Для удаления VPS нужен `vps:write`, для чтения и записи DNS — `domains:read` и `domains:write`.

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

Для поиска DNS-записи используйте исходные type, subdomain и content. При записи можно передать ttl и priority. Пример JSON `{"type":"A","subdomain":"www","content":"192.0.2.1"}`.

## Операции в 1.0.0

[Каталог операций и прав токена](OPERATIONS.md) охватывает заказ VPS и смену тарифа, резервные копии, снапшоты, Firewall, базы и почту хостинга, домены, SSL, тикеты и вебхуки. Для записи подтвердите точное имя операции. Проверьте ID и стоимость перед заказом. Восстановление перезаписывает данные. После тайм-аута проверьте состояние до повтора. Ответы могут содержать секреты, не записывайте их в журнал.



```python
client.execute('list_backups', {'vm_id': 7})
# client.execute('create_snapshot', {'vm_id': 7, 'name': 'before'}, confirmation='create_snapshot')
```

## Инфраструктура в 0.4.0

Добавлены 30 операций. В [каталоге](OPERATIONS.md) указаны параметры и права для мониторинга, дисков, IP и PTR, копий в другом дата-центре, управления оплатой услуг и проверки скидок. Для disk_quote укажите прибавку в ГБ, для grow_disk и grow_system_disk задайте итоговый размер. Расширение необратимо. set_alerts заменяет все пять настроек. Удаление диска и восстановление копии требуют confirm=true и подтверждения имени операции. Перед списанием проверьте цену, после сбоя проверьте состояние услуги.

```python
client.execute('disk_quote', {'vm_id': 7, 'size_gb': 20})
```

## Управление VPS в 0.5.0

[Каталог](OPERATIONS.md) включает 18 новых операций. Перед переустановкой или Rescue выберите один источник из node_images или node_iso_images. Для клона и переустановки нужен публичный SSH-ключ или пароль. Переустановка уничтожает данные. Сброс сети и переустановка требуют confirm=true и имени операции. Сверяйте стоимость клона и хранения образа. Для set_speed скопируйте mbps, monthly и charge из одного предложения vps_traffic. Не записывайте в журнал пароли, user_data, вывод приложения или данные консоли.



```python
client.execute('node_images', {'vm_id': 7})
# session = client.execute('vps_console', {'vm_id': 7}, confirmation='vps_console')
```

## Хостинг в 0.6.0

Добавлены 84 маршрута. См. [каталог](OPERATIONS.md) для прав и параметров. Укажите service_id хостинга. Для записи повторите имя операции. Перед восстановлением явно выберите web, db, mail, cron и dns. Проверьте стоимость тарифа и опций. Git-деплой и загрузка могут перезаписать файлы. Используйте пути внутри web/. Файлы передаются в памяти, содержимое кодируется в base64. Временные ссылки и пароли храните вне журналов.



```python
client.execute('hosting_domains', {'service_id': 7})
# client.execute('deploy_git', {'service_id': 7, 'domain': 'example.org'}, confirmation='deploy_git')
```

## Домены, мониторинг, финансы и поддержка в 0.7.0

В [каталог](OPERATIONS.md) добавлены 52 операции. Для записи укажите точное имя операции в подтверждении. Перед оплатой проверьте счёт и платёжный профиль. После тайм-аута проверьте invoice_status до повтора. Перенос домена и приватность WHOIS могут быть платными.

Для download_attachment используйте stored_name из сообщения. Скачивания в SDK возвращают base64. Архив download_ssl может содержать закрытый ключ. Для webhook_secret нужен доступ webhooks:write. Храните файлы и пароли вне журналов.



```python
from casperlab import CasperLab

client = CasperLab()
report = client.execute("spend_report", {"months": 3, "group": "category"})
monitor = client.execute("get_monitor", {"service_id": 7})
```
