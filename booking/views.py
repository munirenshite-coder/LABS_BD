from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from .forms import ReservationForm
from .models import Equipment, Reservation
from django.utils.dateparse import parse_date


@login_required
def reservation_list(request):
    # отображаем только записи текущего пользователя
    items = Reservation.objects.filter(user=request.user).select_related("equipment")
    # получение параметров фильтрации из GET-запроса
    equipment_id = request.GET.get("equipment")
    start_date = request.GET.get("start_date")
    if equipment_id and equipment_id.isdigit():
        items = items.filter(equipment_id=equipment_id)
    if start_date:
        try:
            parsed = parse_date(start_date)
        except ValueError:
            parsed = None
        if parsed:
            items = items.filter(start__date__gte=parsed)
    items = items.order_by("start")
    equipments = Equipment.objects.all()

    return render(
        request,
        "booking/list.html",
        {
            "items": items,
            "equipments": equipments,
            "selected_equipment": str(equipment_id) if equipment_id else "",  # приводим к строке здесь
            "selected_date": start_date,
        }
    )


@login_required
def reservation_create(request):
    form = ReservationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.user = request.user  # установка владельца на сервере
        obj.save()
        return redirect("reservation_list")
    return render(request, "booking/form.html", {"form": form})


@login_required
def reservation_edit(request, pk):
    # проверка принадлежности записи (защита от изменения чужих броней)
    item = get_object_or_404(Reservation, pk=pk, user=request.user)
    form = ReservationForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("reservation_list")
    return render(request, "booking/form.html", {"form": form})


@login_required
@require_POST
def reservation_delete(request, pk):
    item = get_object_or_404(Reservation, pk=pk, user=request.user)
    item.delete()
    return redirect("reservation_list")


@login_required
@require_POST
def reservation_cancel(request, pk):
    # задание 1: отмена бронирования без удаления из базы данных
    item = get_object_or_404(Reservation, pk=pk, user=request.user)
    item.confirmed = False
    item.save()
    return redirect("reservation_list")