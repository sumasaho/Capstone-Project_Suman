from io import StringIO

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import Device


def create_router(**changes):
    fields = {
        "device_id": "RTR-TEST",
        "device_name": "Branch Router",
        "device_type": Device.Type.ROUTER,
        "ip_address": "10.8.1.1",
        "location": "Chennai",
    }
    fields.update(changes)
    return Device.objects.create(**fields)


class DeviceModelTests(TestCase):
    def test_default_status_and_created_timestamp(self):
        device = create_router()
        self.assertEqual(device.status, Device.Status.ONLINE)
        self.assertIsNotNone(device.created_at)

    def test_device_id_is_unique(self):
        create_router()
        with self.assertRaises(IntegrityError), transaction.atomic():
            create_router(device_name="Duplicate")

    def test_string_representation_identifies_device(self):
        self.assertEqual(str(create_router()), "RTR-TEST — Branch Router")


class DeviceAdminTests(TestCase):
    def test_is_registered(self):
        self.assertTrue(admin.site.is_registered(Device))

    def test_admin_list_and_add_actions_are_available(self):
        device = create_router()
        account = get_user_model().objects.create_superuser(username="test-admin")
        self.client.force_login(account)

        listing = self.client.get(reverse("admin:devices_device_changelist"))
        self.assertContains(listing, device.device_id)
        self.assertContains(listing, reverse("admin:devices_device_add"))
        self.assertContains(listing, reverse("admin:devices_device_change", args=[device.pk]))
        form = self.client.get(reverse("admin:devices_device_add"))
        self.assertContains(form, "Add device")

    def test_admin_search_and_type_status_filters(self):
        create_router()
        switch = create_router(
            device_id="SW-TEST",
            device_name="Floor Switch",
            device_type=Device.Type.SWITCH,
            ip_address="10.8.1.2",
            status=Device.Status.OFFLINE,
        )
        self.client.force_login(get_user_model().objects.create_superuser(username="test-admin"))
        response = self.client.get(
            reverse("admin:devices_device_changelist"),
            {"q": "10.8.1", "device_type__exact": "switch", "status__exact": "offline"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["cl"].result_list), [switch])


class EmptyInventoryTests(TestCase):
    def test_empty_dashboard_reports_zero_counts(self):
        response = self.client.get(reverse("devices:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["counts"], {"total": 0, "online": 0, "offline": 0, "locations": 0}
        )

    def test_empty_inventory_offers_admin_creation(self):
        response = self.client.get(reverse("devices:inventory"))
        self.assertContains(response, "No devices have been added.")
        self.assertContains(response, reverse("admin:devices_device_add"))


class DeviceViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.router = create_router()
        cls.switch = create_router(
            device_id="SW-TEST",
            device_name="Floor Switch",
            device_type=Device.Type.SWITCH,
            ip_address="10.8.1.2",
            status=Device.Status.OFFLINE,
        )
        cls.server = create_router(
            device_id="SRV-TEST",
            device_name="Backup Server",
            device_type=Device.Type.SERVER,
            ip_address="10.8.2.1",
            location="Mumbai",
        )

    def test_dashboard_uses_live_counts_and_distinct_locations(self):
        response = self.client.get(reverse("devices:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["counts"], {"total": 3, "online": 2, "offline": 1, "locations": 2}
        )

    def test_inventory_lists_device_fields(self):
        response = self.client.get(reverse("devices:inventory"))
        self.assertContains(response, self.router.device_id)
        self.assertContains(response, self.router.device_name)
        self.assertContains(response, self.router.get_device_type_display())
        self.assertContains(response, self.router.ip_address)
        self.assertContains(response, self.router.get_status_display())
        self.assertContains(response, self.router.location)
        self.assertContains(response, "Created")
        self.assertEqual(list(response.context["devices"]), [self.router, self.server, self.switch])

    def test_search_covers_name_id_ip_and_location(self):
        for query, matches in (
            ("bRaNcH", [self.router]),
            ("srv-test", [self.server]),
            ("10.8.1.2", [self.switch]),
            ("chennai", [self.router, self.switch]),
        ):
            with self.subTest(query=query):
                response = self.client.get(reverse("devices:inventory"), {"q": query})
                self.assertEqual(list(response.context["devices"]), matches)

    def test_search_and_type_status_filters_combine_and_leave_rows_unchanged(self):
        url = reverse("devices:inventory")
        response = self.client.get(url, {"q": "Chennai", "device_type": "switch", "status": "offline"})
        self.assertEqual(list(response.context["devices"]), [self.switch])
        self.assertContains(response, '<option value="switch" selected>Switch</option>')
        self.assertContains(response, '<option value="offline" selected>Offline</option>')
        self.assertContains(response, f'<a class="clear-link" href="{url}">Clear</a>')
        self.assertEqual(Device.objects.count(), 3)

    def test_search_term_is_escaped_and_no_match_explained(self):
        response = self.client.get(reverse("devices:inventory"), {"q": "<script>"})
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, "<script>")
        self.assertContains(response, "No devices match these filters.")


class SeedDevicesTests(TestCase):
    def test_seed_is_idempotent_and_meets_distribution(self):
        first = StringIO()
        second = StringIO()
        call_command("seed_devices", stdout=first)
        call_command("seed_devices", stdout=second)

        self.assertIn("Created: 15", first.getvalue())
        self.assertIn("Existing seed IDs: 0", first.getvalue())
        self.assertIn("Created: 0", second.getvalue())
        self.assertIn("Existing seed IDs: 15", second.getvalue())
        self.assertEqual(Device.objects.count(), 15)
        for device_type in Device.Type.values:
            self.assertEqual(Device.objects.filter(device_type=device_type).count(), 5)
        self.assertEqual(Device.objects.filter(status=Device.Status.ONLINE).count(), 11)
        self.assertEqual(Device.objects.filter(status=Device.Status.OFFLINE).count(), 4)
        self.assertEqual(
            set(Device.objects.values_list("location", flat=True)),
            {"Chennai", "Bengaluru", "Hyderabad", "Coimbatore", "Mumbai"},
        )

    def test_seed_preserves_an_existing_seed_id_and_extra_learner_device(self):
        existing = create_router(
            device_id="RTR-801", device_name="Learner Router", location="Learner Lab"
        )
        extra = create_router(device_id="RTR-EXTRA", device_name="Extra Learner Router")
        output = StringIO()
        call_command("seed_devices", stdout=output)

        self.assertIn("Created: 14", output.getvalue())
        self.assertIn("Existing seed IDs: 1", output.getvalue())
        self.assertEqual(Device.objects.count(), 16)
        existing.refresh_from_db()
        extra.refresh_from_db()
        self.assertEqual(existing.device_name, "Learner Router")
        self.assertEqual(existing.location, "Learner Lab")
        self.assertEqual(existing.status, Device.Status.ONLINE)
        self.assertEqual(extra.device_name, "Extra Learner Router")
