"""Liest /.well-known/openid-configuration eines Identity-Providers und gibt die passenden
Umgebungsvariablen für OIDC_PROVIDER=generic aus (Werte in ConfigMap übernehmen).

    python manage.py oidc_endpunkte https://sso.example.com/realms/firma
"""
import requests
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Endpunkte eines OpenID-Connect-Anbieters aus seiner Discovery-Adresse ermitteln."

    def add_arguments(self, parser):
        parser.add_argument("issuer")

    def handle(self, *args, **options):
        issuer = options["issuer"].rstrip("/")
        try:
            response = requests.get(f"{issuer}/.well-known/openid-configuration", timeout=10)
            response.raise_for_status()
            doc = response.json()
        except (requests.RequestException, ValueError) as exc:
            raise CommandError(f"Discovery nicht lesbar: {exc}") from exc
        lines = {
            "OIDC_PROVIDER": "generic", "OIDC_ISSUER": doc.get("issuer", issuer),
            "OIDC_AUTHORIZATION_ENDPOINT": doc.get("authorization_endpoint", ""),
            "OIDC_TOKEN_ENDPOINT": doc.get("token_endpoint", ""),
            "OIDC_USERINFO_ENDPOINT": doc.get("userinfo_endpoint", ""),
            "OIDC_JWKS_ENDPOINT": doc.get("jwks_uri", ""),
            "OIDC_LOGOUT_ENDPOINT": doc.get("end_session_endpoint", ""),
        }
        for key, value in lines.items():
            self.stdout.write(f'{key}: "{value}"')
        if "RS256" not in (doc.get("id_token_signing_alg_values_supported") or ["RS256"]):
            self.stderr.write("Achtung: Der Anbieter nennt RS256 nicht als Signaturverfahren.")
