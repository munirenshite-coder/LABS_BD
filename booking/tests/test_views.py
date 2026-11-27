from datetime import datetime, timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from booking.models import Equipment, Reservation


class BookingAccessTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user("owner", password="pass-12345")
        self.other = User.objects.create_user("other", password="pass-12345")

        self.eq1 = Equipment.objects.create(
            name="Проектор", inventory_number="PR-001"
        )
        self.eq2 = Equipment.objects.create(
            name="Планшет", inventory_number="PL-002"
        )

        start = timezone.make_aware(datetime(2026, 11, 12, 9, 0))
        self.item = Reservation.objects.create(
            equipment=self.eq1, user=self.owner,
            start=start, end=start + timedelta(hours=1),
            purpose="Лекция", confirmed=True
        )

    # права доступа
    def test_other_user_cannot_open_edit_form(self):
        self.client.force_login(self.other)
        url = reverse("reservation_edit", args=[self.item.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_owner_can_open_edit_form(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse("reservation_edit", args=[self.item.pk])
        )
        self.assertEqual(response.status_code, 200)

    # отмена бронирования
    def test_other_user_cannot_cancel_reservation(self):
        """тест: чужая бронь не может быть отменена другим пользователем"""
        self.client.force_login(self.other)
        url = reverse("reservation_cancel", args=[self.item.pk])
        response = self.client.post(url)
        self.assertEqual(response.status_code, 404)

        # проверяем, что статус остался подтвержденным
        self.item.refresh_from_db()
        self.assertTrue(self.item.confirmed)

    def test_owner_can_cancel_without_deleting(self):
        """тест: своя бронь отменяется, запись остаётся в БД"""
        self.client.force_login(self.owner)
        response = self.client.post(reverse("reservation_cancel", args=[self.item.pk]))
        self.assertRedirects(response, reverse("reservation_list"))
        self.item.refresh_from_db()
        self.assertFalse(self.item.confirmed)
        self.assertEqual(Reservation.objects.count(), 1)

    def test_cancelled_interval_becomes_available(self):
        """тест: после отмены интервал можно забронировать заново"""
        self.client.force_login(self.owner)
        self.client.post(reverse("reservation_cancel", args=[self.item.pk]))
        new = Reservation(
            equipment=self.eq1, user=self.other,
            start=self.item.start, end=self.item.end,
            purpose="Новая", confirmed=True
        )
        new.full_clean()
        new.save()
        self.assertEqual(Reservation.objects.filter(confirmed=True).count(), 1)

    # фильтрация и изоляция данных
    def test_filtering_by_equipment(self):
        """тест: фильтрация списка бронирований по оборудованию работает корректно"""
        start2 = timezone.make_aware(datetime(2026, 11, 13, 9, 0))
        Reservation.objects.create(
            equipment=self.eq2, user=self.owner,
            start=start2, end=start2 + timedelta(hours=1),
            purpose="Другое", confirmed=True
        )
        start3 = timezone.make_aware(datetime(2026, 11, 14, 9, 0))
        Reservation.objects.create(
            equipment=self.eq2, user=self.owner,
            start=start3, end=start3 + timedelta(hours=1),
            purpose="Третья", confirmed=True
        )  # вместе с self.item из setUp получается 3 брони

        self.client.force_login(self.owner)
        url = reverse("reservation_list")

        # запрос с фильтром
        response = self.client.get(url, {"equipment": self.eq1.pk})
        self.assertEqual(response.status_code, 200)

        # проверяем по целям бронирования
        self.assertContains(response, "Лекция")
        self.assertNotContains(response, "Другое")
        self.assertNotContains(response, "Третья")

    def test_filter_by_date(self):
        """тест: фильтр по дате начала отсекает более ранние брони"""
        later = timezone.make_aware(datetime(2026, 11, 20, 9, 0))
        Reservation.objects.create(
            equipment=self.eq1, user=self.owner,
            start=later, end=later + timedelta(hours=1),
            purpose="Поздняя", confirmed=True
        )
        self.client.force_login(self.owner)
        response = self.client.get(reverse("reservation_list"), {"start_date": "2026-11-15"})
        self.assertContains(response, "Поздняя")
        self.assertNotContains(response, "Лекция")

    def test_filter_does_not_reveal_other_users_reservation(self):
        """тест: фильтр по оборудованию не раскрывает чужую бронь"""
        t = timezone.make_aware(datetime(2026, 11, 14, 9, 0))
        Reservation.objects.create(
            equipment=self.eq1, user=self.other,
            start=t, end=t + timedelta(hours=1),
            purpose="Чужая цель", confirmed=True
        )
        self.client.force_login(self.owner)
        response = self.client.get(reverse("reservation_list"), {"equipment": self.eq1.pk})
        self.assertContains(response, "Лекция")
        self.assertNotContains(response, "Чужая цель")

    def test_data_isolation_in_list(self):
        """тест: пользователь не видит чужие бронирования в списке"""
        start_other = timezone.make_aware(datetime(2026, 11, 14, 9, 0))
        Reservation.objects.create(
            equipment=self.eq1, user=self.other,
            start=start_other, end=start_other + timedelta(hours=1),
            purpose="Чужая цель", confirmed=True
        )

        self.client.force_login(self.owner)
        response = self.client.get(reverse("reservation_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Лекция")
        self.assertNotContains(response, "Чужая цель")

    # негативные проверки
    def test_invalid_interval_is_rejected_by_server(self):
        """тест: запись не создаётся, есть сообщение об ошибке"""
        self.client.force_login(self.owner)
        response = self.client.post(reverse("reservation_create"), {
            "equipment": self.eq2.pk,
            "start": "2026-11-20T12:00",
            "end": "2026-11-20T10:00",  # конец раньше начала
            "purpose": "Ошибка",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Reservation.objects.count(), 1)
        self.assertContains(response, "Конец должен быть позже начала")

    def test_overlapping_booking_is_rejected_via_http(self):
        """тест: пересекающаяся бронь через HTTP отклоняется"""
        self.client.force_login(self.other)
        response = self.client.post(reverse("reservation_create"), {
            "equipment": self.eq1.pk,
            "start": "2026-11-12T09:30",
            "end": "2026-11-12T10:30",
            "purpose": "Конфликт",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Reservation.objects.count(), 1)
        self.assertContains(response, "Оборудование занято")

    def test_delete_via_get_not_allowed(self):
        """тест: удаление через GET-метод не выполняется"""
        self.client.force_login(self.owner)
        url = reverse("reservation_delete", args=[self.item.pk])

        response = self.client.get(url)
        self.assertEqual(response.status_code, 405)
        # объект не должен быть удален из базы данных при GET-запросе
        self.assertTrue(Reservation.objects.filter(pk=self.item.pk).exists())

    # некорректные значения фильтра
    def test_invalid_filter_values_do_not_crash(self):
        """регрессионный тест: мусор в параметрах фильтра не должен давать 500"""
        self.client.force_login(self.owner)
        for params in ({"start_date": "abc"}, {"equipment": "abc"}, {"start_date": "2026-13-45"}):
            with self.subTest(params=params):
                response = self.client.get(reverse("reservation_list"), params)
                self.assertEqual(response.status_code, 200)