"""Härtung: Anmelde-Drosselung, Content-Security-Policy, API-Begrenzung, Sitzungen, E-Mail."""
from django.core.cache import cache
from django.test import override_settings

from .base import Base


class LoginThrottleTests(Base):
    def setUp(self):
        super().setUp()
        cache.clear()

    def _login(self, password, url="/login/"):
        return self.client.post(url, {"username": "nutzer", "password": password})

    @override_settings(BAUKASTEN_LOGIN_MAX_FAILURES=3, BAUKASTEN_LOGIN_LOCK_MINUTES=15)
    def test_account_is_locked_after_failures_even_with_right_password(self):
        for _ in range(3):
            self.assertEqual(self._login("falsch").status_code, 200)
        response = self._login("x")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Zu viele fehlgeschlagene Anmeldungen")
        self.assertNotIn("_auth_user_id", self.client.session)

    @override_settings(BAUKASTEN_LOGIN_MAX_FAILURES=3)
    def test_success_before_limit_resets_counter(self):
        self._login("falsch")
        self._login("falsch")
        self.assertEqual(self._login("x").status_code, 302)
        self.client.logout()
        self._login("falsch")
        self._login("falsch")
        self.assertEqual(self._login("x").status_code, 302)

    @override_settings(BAUKASTEN_LOGIN_MAX_FAILURES=2)
    def test_admin_login_is_throttled_too(self):
        for _ in range(2):
            self.client.post("/admin/login/", {"username": "designer", "password": "falsch"})
        response = self.client.post("/admin/login/", {"username": "designer", "password": "x"})
        self.assertContains(response, "Zu viele fehlgeschlagene Anmeldungen")

    @override_settings(BAUKASTEN_LOGIN_MAX_FAILURES=0)
    def test_zero_switches_throttling_off(self):
        for _ in range(20):
            self._login("falsch")
        self.assertEqual(self._login("x").status_code, 302)
