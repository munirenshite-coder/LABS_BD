from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Equipment(models.Model):
    name = models.CharField(max_length=120, verbose_name="Название")
    inventory_number = models.CharField(max_length=30, unique=True, verbose_name="Инвентарный номер")
    is_active = models.BooleanField(default=True, verbose_name="Активно")

    def __str__(self):
        return f"{self.name} ({self.inventory_number})"


class Reservation(models.Model):
    equipment = models.ForeignKey(
        Equipment, on_delete=models.PROTECT, related_name="reservations", verbose_name="Оборудование"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, verbose_name="Пользователь"
    )
    start = models.DateTimeField(verbose_name="Начало")
    end = models.DateTimeField(verbose_name="Окончание")
    confirmed = models.BooleanField(default=True, verbose_name="Подтверждено")
    purpose = models.CharField(max_length=250, verbose_name="Цель")

    def clean(self):
        super().clean()
        # проверка правильности хронологии
        if self.start and self.end and self.start >= self.end:
            raise ValidationError({"end": "Конец должен быть позже начала."})

        if self.equipment_id and self.confirmed:
            # проверка активности оборудования
            if not self.equipment.is_active:
                raise ValidationError("Нельзя бронировать неактивное оборудование.")

            # проверка пересечения интервалов
            if self.start and self.end:
                conflicts = Reservation.objects.filter(
                    equipment_id=self.equipment_id,
                    confirmed=True,
                    start__lt=self.end,
                    end__gt=self.start
                )
                # исключаем текущую запись при редактировании
                if self.pk:
                    conflicts = conflicts.exclude(pk=self.pk)

                if conflicts.exists():
                    raise ValidationError("Оборудование занято в выбранное время. Выберите другое время.")

    def __str__(self):
        return f"{self.equipment} / {self.start} - {self.end}"
