"""Endpunkte des Identity-Providers für die Anmeldung über OpenID Connect.

OIDC_PROVIDER wählt eine Vorlage, einzelne Endpunkte lassen sich immer überschreiben:

- keycloak (Standard): <issuer>/protocol/openid-connect/…
- entra: Microsoft Entra ID, issuer https://login.microsoftonline.com/<tenant>/v2.0
- generic: jeder andere Anbieter; Endpunkte aus OIDC_*_ENDPOINT. Die Werte liefert
  „python manage.py oidc_endpunkte <issuer>“ aus /.well-known/openid-configuration.

Läuft beim Laden der Einstellungen, also ohne Netzzugriff und ohne Django.
"""

NAMES = ("authorization", "token", "user", "jwks", "logout")
ENV = {
    "authorization": "OIDC_AUTHORIZATION_ENDPOINT", "token": "OIDC_TOKEN_ENDPOINT",
    "user": "OIDC_USERINFO_ENDPOINT", "jwks": "OIDC_JWKS_ENDPOINT", "logout": "OIDC_LOGOUT_ENDPOINT",
}


def endpoints(provider, issuer, environ):
    """Gibt {authorization, token, user, jwks, logout} zurück; fehlende sind leer."""
    issuer = (issuer or "").rstrip("/")
    provider = (provider or "keycloak").strip().lower()
    if provider == "keycloak":
        base = f"{issuer}/protocol/openid-connect"
        result = {"authorization": f"{base}/auth", "token": f"{base}/token", "user": f"{base}/userinfo",
                  "jwks": f"{base}/certs", "logout": f"{base}/logout"}
    elif provider == "entra":
        base = issuer[:-len("/v2.0")] if issuer.endswith("/v2.0") else issuer
        result = {"authorization": f"{base}/oauth2/v2.0/authorize", "token": f"{base}/oauth2/v2.0/token",
                  "user": "https://graph.microsoft.com/oidc/userinfo", "jwks": f"{base}/discovery/v2.0/keys",
                  "logout": f"{base}/oauth2/v2.0/logout"}
    elif provider == "generic":
        result = dict.fromkeys(NAMES, "")
    else:
        raise ValueError(f"Unbekannter OIDC_PROVIDER „{provider}“ (keycloak, entra oder generic)")
    for name, env in ENV.items():
        if environ.get(env):
            result[name] = environ[env].strip()
    missing = [ENV[name] for name in ("authorization", "token", "jwks") if not result[name]]
    if missing:
        raise ValueError("Für OIDC fehlen: " + ", ".join(missing))
    return result


def group_map(raw):
    """OIDC_GROUP_MAP „id=Name,id2=Name2“ → dict. Entra liefert Gruppen als Objekt-IDs."""
    result = {}
    for part in filter(None, (p.strip() for p in (raw or "").split(","))):
        key, sep, value = part.partition("=")
        if sep and key.strip() and value.strip():
            result[key.strip()] = value.strip()
    return result
