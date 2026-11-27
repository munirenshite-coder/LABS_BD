from datetime import datetime, timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from booking.models import Equipment, Reservation


class ReservationAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user1 = User.objects.create_user("api-user1", password="pass-12345")
        self.user2 = User.objects.create_user("api-user2", password="pass-12345")
        self.eq = Equipment.objects.create(name="Сервер", inventory_number="SRV-99")
        self.start = timezone.make_aware(datetime(2026, 12, 10, 12, 0))
        self.url = reverse("reservation_api")

    def make_reservation(self, user, start, purpose, confirmed=True):
        return Reservation.objects.create(
            equipment=self.eq, user=user,
            start=start, end=start + timedelta(hours=1),
            purpose=purpose, confirmed=confirmed
        )

    # ---------- Шаг 7 (учебный) ----------
    def test_authenticated_user_gets_json_array(self):
        """авторизованный пользователь без броней получает пустой JSON-массив"""
        self.client.force_login(self.user1)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    # ---------- Задание 4 ----------
    def test_api_unauthorized_access_denied(self):
        """тест (Задание 4.лр2): запрос без входа получает отказ 403.
        DRF по умолчанию использует SessionAuthentication, у неё нет заголовка
        WWW-Authenticate, поэтому вместо 401 возвращается 403."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)

    def test_api_returns_json_with_expected_fields(self):
        """тест (Задание 4.лр2): ответ в формате JSON, у каждой записи ровно нужные поля"""
        res = self.make_reservation(self.user1, self.start, "Съёмка")
        self.client.force_login(self.user1)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/json")
        data = response.json()
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 1)
        self.assertEqual(set(data[0].keys()), {"id", "purpose", "confirmed"})
        self.assertEqual(data[0], {"id": res.pk, "purpose": "Съёмка", "confirmed": True})

    def test_api_user_sees_only_own_data(self):
        """тест (Задание 4.лр2): авторизованный пользователь видит только свои данные"""
        res1 = self.make_reservation(self.user1, self.start, "Задача 1")
        self.make_reservation(self.user2, self.start + timedelta(hours=2), "Задача 2")

        self.client.force_login(self.user1)
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        # проверяем изоляцию: в ответе ровно 1 запись и она своя
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["id"], res1.pk)
        self.assertEqual(data[0]["purpose"], "Задача 1")
        self.assertNotIn("Задача 2", [row["purpose"] for row in data])

    def test_api_shows_cancelled_reservation_with_flag(self):
        """отменённая бронь остаётся в API с confirmed=False (история сохраняется)"""
        self.make_reservation(self.user1, self.start, "Отменённая", confirmed=False)
        self.client.force_login(self.user1)
        data = self.client.get(self.url).json()
        self.assertEqual(len(data), 1)
        self.assertFalse(data[0]["confirmed"])
