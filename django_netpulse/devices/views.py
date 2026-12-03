from django.db.models import Count, Q
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_safe

from .models import Device


@require_safe
def dashboard(request: HttpRequest) -> HttpResponse:
    counts = Device.objects.aggregate(
        total=Count("pk"),
        online=Count("pk", filter=Q(status=Device.Status.ONLINE)),
        offline=Count("pk", filter=Q(status=Device.Status.OFFLINE)),
        locations=Count("location", distinct=True),
    )
    return render(request, "devices/dashboard.html", {"counts": counts, "page": "dashboard"})


@require_safe
def device_list(request: HttpRequest) -> HttpResponse:
    query = request.GET.get("q", "").strip()
    selected_type = request.GET.get("device_type", "")
    selected_status = request.GET.get("status", "")
    if selected_type not in Device.Type.values:
        selected_type = ""
    if selected_status not in Device.Status.values:
        selected_status = ""

    inventory = Device.objects.order_by("device_id")
    if query:
        inventory = inventory.filter(
            Q(device_name__icontains=query)
            | Q(device_id__icontains=query)
            | Q(ip_address__icontains=query)
            | Q(location__icontains=query)
        )
    if selected_type:
        inventory = inventory.filter(device_type=selected_type)
    if selected_status:
        inventory = inventory.filter(status=selected_status)

    return render(
        request,
        "devices/device_list.html",
        {
            "devices": inventory,
            "query": query,
            "selected_type": selected_type,
            "selected_status": selected_status,
            "device_types": Device.Type.choices,
            "statuses": Device.Status.choices,
            "is_filtered": bool(query or selected_type or selected_status),
            "page": "inventory",
        },
    )
