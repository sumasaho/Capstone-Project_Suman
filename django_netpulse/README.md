# NetPulse Django

By **Suman Kalyan Sahoo**

NetPulse is a standalone Django workspace for the Hands-on 8 device inventory lab. It stores the dashboard records and Django Admin accounts in `django_netpulse/db.sqlite3`. The dashboard and inventory are rendered with Django templates and plain CSS.

## Run locally

From the repository root on macOS or Linux, activate the dedicated virtual environment.

```sh
cd django_netpulse
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, use the following commands.

```powershell
cd django_netpulse
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Apply the migrations, create your own Admin account at the interactive prompts, and run the local server. Keep the password private.

```sh
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8085
```

| Page | What it shows |
| --- | --- |
| [Overview](http://127.0.0.1:8085/) | Total, online and offline devices, plus the distinct location count. |
| [Device inventory](http://127.0.0.1:8085/devices/) | Saved devices with search by name, ID, IP address or location, and filters by type and status. |
| [Django Admin](http://127.0.0.1:8085/admin/) | Sign in as your superuser to create, read, change and delete devices. |

Use **Add device** on the overview or inventory to open the Django Admin device form. In Admin, the Devices list supports searching by device ID, name or IP address and filtering by type and status. Use **Clear** on the public inventory to remove all active filters.

## Migrations and sample devices

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py showmigrations devices
python manage.py seed_devices
python manage.py seed_devices
python manage.py test
```

The first seed run on an empty database creates 15 devices. The second run creates zero and reports 15 existing seed IDs. The overview then shows 15 devices, 11 online, 4 offline and 5 locations. The seed provides five routers, five switches and five servers across Chennai, Bengaluru, Hyderabad, Coimbatore and Mumbai. It uses `get_or_create()` by device ID, so any existing devices keep their saved data and still count toward the live totals. Django tests use their own database.

## Django project and request flow

The `netpulse_django` project configures the runtime, database and top-level routes. The `devices` app owns the device model, views, templates, Admin registration and seed command. The migration under `devices/migrations/` gives SQLite the schema defined by the `Device` model. After a model change, generate migrations with `python manage.py makemigrations devices` and apply them with `python manage.py migrate`.

In Django’s Model-Template-View flow, the browser sends a request to a URL pattern. The pattern calls a view, which queries SQLite through the model and ORM. The view passes the results to a template, and Django sends the rendered HTML back to the browser. In the ORM examples below, `all()` selects records, `filter()` expresses SQL conditions, and `count()` asks SQLite to count the matches.

Run `python manage.py shell` from this workspace and try these queries.

```python
from devices.models import Device

Device.objects.all()
Device.objects.count()
Device.objects.filter(status=Device.Status.OFFLINE)
Device.objects.filter(device_type=Device.Type.ROUTER)
Device.objects.filter(location="Hyderabad")
Device.objects.filter(device_name__icontains="switch")
```

## Verification evidence

The [terminal transcript](../evidence/hands-on-8/django-verification.txt) records the migration status, both seed runs, the ORM results and 15 passing tests. Browser verification confirmed the dashboard and inventory counts, combined filters, the **Clear** control, narrow-screen table scrolling, and Admin create, read, change and delete using one disposable device. The 15 seeded records remained afterward.

### Overview before seeding

![The Django overview before seeding, with four zero counts](../evidence/hands-on-8/django-empty-dashboard.png)

### Overview after seeding

![The Django overview showing 15 devices, 11 online, 4 offline and 5 locations](../evidence/hands-on-8/django-dashboard.png)

### Inventory search and filters

![The inventory filtered by Hyderabad, Switch and Offline, showing SW-803](../evidence/hands-on-8/django-inventory-filtered.png)

### Admin and device creation

![Django Admin device list with searchable rows and device management controls](../evidence/hands-on-8/django-admin-devices.png)

![The Django Admin device list filtered by IP range, Switch and Offline](../evidence/hands-on-8/django-admin-filtered.png)

![The default Django Admin Add device form reached from the inventory](../evidence/hands-on-8/django-admin-add-device.png)

### Seed and test output

![Terminal output showing the two seed runs, ORM queries and passing Django tests](../evidence/hands-on-8/django-verification.png)
