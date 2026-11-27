from datetime import datetime, timedelta
from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.core.exceptions import ValidationError
from booking.models import Equipment, Reservation


class ReservationModelTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="tester", password="Test-pass-123"
        )
        self.eq = Equipment.objects.create(
            name="Ноутбук", inventory_number="NB-001"
        )
        self.start = timezone.make_aware(datetime(2026, 12, 1, 10, 0))
        self.end = self.start + timedelta(hours=2)

    def test_valid_reservation_is_saved(self):
        """тест: успешное сохранение валидной брони"""
        item = Reservation(
            equipment=self.eq, user=self.user,
            start=self.start, end=self.end, purpose="Тест", confirmed=True
        )
        item.full_clean()
        item.save()
        self.assertEqual(Reservation.objects.count(), 1)

    def test_overlapping_reservation_is_rejected(self):
        """тест: пересекающаяся бронь отклоняется с ValidationError"""
        # создаем первую бронь
        item1 = Reservation(
            equipment=self.eq, user=self.user,
            start=self.start, end=self.end, purpose="Первая", confirmed=True
        )
        item1.full_clean()
        item1.save()

        # пытаемся создать пересекающуюся бронь
        item2 = Reservation(
            equipment=self.eq, user=self.user,
            start=self.start + timedelta(minutes=30),
            end=self.end + timedelta(minutes=30),
            purpose="Вторая", confirmed=True
        )
        with self.assertRaises(ValidationError):
            item2.full_clean()

        # в базе должна остаться только первая бронь
        self.assertEqual(Reservation.objects.count(), 1)

    def test_touching_intervals_are_allowed(self):
        """конец одной брони - начало другой"""
        Reservation.objects.create(
            equipment=self.eq, user=self.user,
            start=self.start, end=self.end, purpose="Первая", confirmed=True
        )
        second = Reservation(
            equipment=self.eq, user=self.user,
            start=self.end, end=self.end + timedelta(hours=1),
            purpose="Вторая", confirmed=True
        )
        second.full_clean()
        second.save()
        self.assertEqual(Reservation.objects.count(), 2)

    def test_zero_duration_is_rejected(self):
        """интервал нулевой длины запрещён"""
        item = Reservation(
            equipment=self.eq, user=self.user,
            start=self.start, end=self.start, purpose="Тест", confirmed=True
        )
        with self.assertRaises(ValidationError):
            item.full_clean()

    def test_same_time_different_equipment_is_allowed(self):
        """тест: одно и то же время на разное оборудование"""
        other_eq = Equipment.objects.create(
            name="Проектор", inventory_number="PR-777"
        )
        Reservation.objects.create(
            equipment=self.eq, user=self.user,
            start=self.start, end=self.end, purpose="Первая", confirmed=True
        )
        second = Reservation(
            equipment=other_eq, user=self.user,
            start=self.start, end=self.end, purpose="Вторая", confirmed=True
        )
        second.full_clean()
        second.save()
        self.assertEqual(Reservation.objects.count(), 2)
