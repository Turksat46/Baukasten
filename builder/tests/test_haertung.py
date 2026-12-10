"""Härtung: Anmelde-Drosselung, Content-Security-Policy, API-Begrenzung, Sitzungen, E-Mail."""
import re

from django.conf import settings
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse

from ..models import ApiKey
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


class ClientAddressBehindIngressTests(Base):
    """Hinter dem Ingress haben alle Anfragen dieselbe REMOTE_ADDR (die des Ingress-Controllers)."""

    INGRESS = "10.1.0.7"

    def setUp(self):
        super().setUp()
        cache.clear()

    def _login(self, username, password, person):
        return self.client.post(
            "/login/",
            {"username": username, "password": password},
            REMOTE_ADDR=self.INGRESS,
            HTTP_X_FORWARDED_FOR=person,
        )

    def _request(self, remote, forwarded=None):
        from django.test import RequestFactory

        extra = {"REMOTE_ADDR": remote}
        if forwarded is not None:
            extra["HTTP_X_FORWARDED_FOR"] = forwarded
        return RequestFactory().get("/", **extra)

    @override_settings(BAUKASTEN_PROXY_HOPS=1)
    def test_address_comes_from_last_forwarded_entry(self):
        from ..kern.security import client_ip

        self.assertEqual(client_ip(self._request(self.INGRESS, "203.0.113.5")), "203.0.113.5")
        # Was die Person selbst mitschickt, steht links und zählt nicht.
        self.assertEqual(client_ip(self._request(self.INGRESS, "1.2.3.4, 203.0.113.5")), "203.0.113.5")
        # Ohne Header: die Adresse der Verbindung.
        self.assertEqual(client_ip(self._request(self.INGRESS)), self.INGRESS)

    @override_settings(BAUKASTEN_PROXY_HOPS=2)
    def test_two_hops_skip_load_balancer_entry(self):
        from ..kern.security import client_ip

        request = self._request(self.INGRESS, "1.2.3.4, 203.0.113.5, 10.2.0.1")
        self.assertEqual(client_ip(request), "203.0.113.5")
        self.assertEqual(client_ip(self._request(self.INGRESS, "203.0.113.5")), self.INGRESS)

    @override_settings(BAUKASTEN_PROXY_HOPS=0)
    def test_without_hops_header_is_ignored(self):
        from ..kern.security import client_ip

        self.assertEqual(client_ip(self._request(self.INGRESS, "203.0.113.5")), self.INGRESS)

    @override_settings(BAUKASTEN_PROXY_HOPS=1, BAUKASTEN_LOGIN_MAX_FAILURES=2)
    def test_failures_of_others_do_not_lock_everyone(self):
        # Viele Fehlversuche von einer Adresse auf wechselnde Konten: Adress-Grenze (2 × 5) erreicht.
        for i in range(10):
            self._login(f"unbekannt{i}", "falsch", "198.51.100.9")
        blocked = self._login("designer", "x", "198.51.100.9")
        self.assertContains(blocked, "Zu viele fehlgeschlagene Anmeldungen")
        # Eine andere Person hinter demselben Ingress meldet sich normal an.
        response = self._login("nutzer", "x", "203.0.113.5")
        self.assertEqual(response.status_code, 302)


class ContentSecurityPolicyTests(Base):
    def test_pages_send_policy_with_nonce_for_inline_scripts(self):
        self.client.force_login(self.designer)
        response = self.client.get(reverse("help"))
        policy = response["Content-Security-Policy"]
        nonce = re.search(r"'nonce-([^']+)'", policy).group(1)
        self.assertIn(f'<script nonce="{nonce}">', response.content.decode())
        for part in ("default-src 'self'", "object-src 'none'", "frame-ancestors 'self'", "base-uri 'self'"):
            self.assertIn(part, policy)
        self.assertNotIn("unsafe-eval", policy)
        self.assertNotIn("'unsafe-inline'", policy.split("script-src", 1)[1].split(";", 1)[0])

    def test_nonce_changes_per_request(self):
        first = self.client.get("/login/")["Content-Security-Policy"]
        second = self.client.get("/login/")["Content-Security-Policy"]
        self.assertNotEqual(first, second)

    def test_sandbox_keeps_its_own_stricter_policy(self):
        self.client.force_login(self.user)
        policy = self.client.get(reverse("script_sandbox"))["Content-Security-Policy"]
        self.assertIn("default-src 'none'", policy)

    @override_settings(BAUKASTEN_TABLEAU_HOSTS=["tableau.example.com"], OIDC_ISSUER="https://sso.example.com/realms/x")
    def test_tableau_and_identity_provider_are_allowed(self):
        policy = self.client.get("/login/")["Content-Security-Policy"]
        self.assertIn("https://tableau.example.com", policy.split("script-src", 1)[1].split(";", 1)[0])
        self.assertIn("https://sso.example.com", policy.split("form-action", 1)[1].split(";", 1)[0])

    @override_settings(BAUKASTEN_EMBED_HOSTS=["app.powerbi.com"])
    def test_embed_hosts_may_be_framed(self):
        policy = self.client.get("/login/")["Content-Security-Policy"]
        self.assertIn("https://app.powerbi.com", policy.split("frame-src", 1)[1].split(";", 1)[0])

    @override_settings(BAUKASTEN_CSP="report-only")
    def test_report_only(self):
        response = self.client.get("/login/")
        self.assertNotIn("Content-Security-Policy", response)
        self.assertIn("Content-Security-Policy-Report-Only", response)

    @override_settings(BAUKASTEN_CSP="off")
    def test_off(self):
        self.assertNotIn("Content-Security-Policy", self.client.get("/login/"))


class ApiRateTests(Base):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.entity.api_enabled = True
        self.entity.save()
        _obj, self.key = ApiKey.issue(self.app, "Lesen")
        self.url = reverse("api_collection", args=["inventar", self.entity.slug])

    @override_settings(BAUKASTEN_API_RATE=2)
    def test_too_many_requests_per_key(self):
        auth = {"HTTP_AUTHORIZATION": f"Bearer {self.key}"}
        self.assertEqual(self.client.get(self.url, **auth).status_code, 200)
        self.assertEqual(self.client.get(self.url, **auth).status_code, 200)
        response = self.client.get(self.url, **auth)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response["Retry-After"], "60")

    @override_settings(BAUKASTEN_API_RATE=1)
    def test_unknown_key_is_401_not_429(self):
        for _ in range(3):
            self.assertEqual(self.client.get(self.url, HTTP_AUTHORIZATION="Bearer bk_falsch").status_code, 401)


class SettingsTests(Base):
    def test_defaults(self):
        self.assertEqual(settings.SESSION_COOKIE_AGE, 14 * 24 * 3600)
        self.assertFalse(settings.SESSION_SAVE_EVERY_REQUEST)
        self.assertTrue(settings.EMAIL_HOST)
        self.assertGreater(settings.BAUKASTEN_LOGIN_MAX_FAILURES, 0)
