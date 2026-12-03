from django.core.management.base import BaseCommand
from django.db import transaction

from devices.models import Device

SEED_LOCATIONS = (
    ("Chennai", "10.80.1", "Edge Router", "Core Switch", "DNS Server", Device.Type.ROUTER),
    ("Bengaluru", "10.80.2", "WAN Router", "Access Switch", "Build Server", None),
    ("Hyderabad", "10.80.3", "Border Router", "Access Switch", "Cache Server", Device.Type.SWITCH),
    ("Coimbatore", "10.80.4", "Branch Router", "Floor Switch", "File Server", Device.Type.SERVER),
    ("Mumbai", "10.80.5", "Transit Router", "Core Switch", "Backup Server", Device.Type.SERVER),
)


class Command(BaseCommand):
    help = "Add 15 NetPulse demo devices while preserving all existing records."

    @transaction.atomic
    def handle(self, *args, **options):
        created_count = 0
        for number, location_data in enumerate(SEED_LOCATIONS, start=801):
            location, network, router, switch, server, offline_type = location_data
            devices = (
                ("RTR", router, Device.Type.ROUTER, 1),
                ("SW", switch, Device.Type.SWITCH, 2),
                ("SRV", server, Device.Type.SERVER, 3),
            )
            for prefix, role, device_type, host in devices:
                status = Device.Status.OFFLINE if device_type == offline_type else Device.Status.ONLINE
                _, created = Device.objects.get_or_create(
                    device_id=f"{prefix}-{number}",
                    defaults={
                        "device_name": f"{location} {role}",
                        "device_type": device_type,
                        "ip_address": f"{network}.{host}",
                        "status": status,
                        "location": location,
                    },
                )
                created_count += int(created)

        seed_count = len(SEED_LOCATIONS) * 3
        self.stdout.write(f"Created: {created_count}")
        self.stdout.write(f"Existing seed IDs: {seed_count - created_count}")
        self.stdout.write(f"Total devices: {Device.objects.count()}")
