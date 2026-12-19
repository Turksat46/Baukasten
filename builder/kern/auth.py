"""Anmeldung über OpenID Connect: Keycloak, Microsoft Entra ID oder ein anderer Anbieter (config/oidc.py).

Aktiv, sobald die Umgebungsvariablen OIDC_ISSUER, OIDC_CLIENT_ID und
OIDC_CLIENT_SECRET gesetzt sind (siehe README). Nutzer werden beim ersten
Login angelegt; Name, E-Mail, Gruppen und die Designer-Rolle kommen bei jedem
Login aus Keycloak. Teams (Gruppen, die im Baukasten gepflegt werden, models.GroupInfo) fasst
die Anmeldung nicht an.
"""
import logging

from django.conf import settings
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import SuspiciousOperation
from mozilla_django_oidc.auth import OIDCAuthenticationBackend

DESIGNER_GROUP = "Baukasten-Designer"

logger = logging.getLogger(__name__)


def provider_logout(request):
    """Meldet nach dem Abmelden hier auch bei Keycloak ab."""
    from urllib.parse import urlencode

    params = {
        "client_id": settings.OIDC_RP_CLIENT_ID,
        "post_logout_redirect_uri": request.build_absolute_uri("/"),
    }
    id_token = request.session.get("oidc_id_token")
    if id_token:
        params["id_token_hint"] = id_token
    return f"{settings.OIDC_OP_LOGOUT_ENDPOINT}?{urlencode(params)}"


def claim_names(claims, key, prefix=""):
    """Liest Gruppen- oder Rollennamen; Keycloak liefert Gruppen oft als Pfad („/Labor“), Entra ID als
    Objekt-ID (Namen über OIDC_GROUP_MAP)."""
    from config.oidc import group_map

    values = claims.get(key) or []
    if isinstance(values, str):
        values = [values]
    mapping = group_map(getattr(settings, "OIDC_GROUP_MAP", ""))
    values = [mapping.get(str(v).strip(), v) for v in values]
    names = set()
    for v in values:
        if not v:
            continue
        cleaned = str(v).strip().strip("/").rsplit("/", 1)[-1].strip()
        if not cleaned:
            continue
        if prefix and not cleaned.startswith(prefix):
            continue
        names.add(cleaned)
    return names


def _username_from_claims(claims):
    """Bestimmt einen eindeutigen Benutzernamen aus preferred_username oder sub."""
    for key in ("preferred_username", "sub"):
        val = str(claims.get(key) or "").strip()
        if val:
            return val[:150]
    return ""


class KeycloakBackend(OIDCAuthenticationBackend):
    def filter_users_by_claims(self, claims):
        username = _username_from_claims(claims)
        if not username:
            return self.UserModel.objects.none()
        users = self.UserModel.objects.filter(username__iexact=username)
        # Ein lokales Konto mit Passwort wird nie von einem gleichnamigen Keycloak-Konto übernommen.
        if any(user.has_usable_password() for user in users):
            raise SuspiciousOperation("Der Benutzername gehört zu einem lokalen Konto.")
        return users

    def create_user(self, claims):
        user = self.UserModel(username=_username_from_claims(claims))
        user.set_unusable_password()
        return self.update_user(user, claims)

    def update_user(self, user, claims):
        user.email = claims.get("email") or ""
        user.first_name = (claims.get("given_name") or "")[:150]
        user.last_name = (claims.get("family_name") or "")[:150]
        user.save()
        self.sync_groups(user, claims)
        return user

    def verify_claims(self, claims):
        return bool(_username_from_claims(claims))

    def sync_groups(self, user, claims):
        prefix = getattr(settings, "OIDC_GROUP_PREFIX", "")
        names = claim_names(claims, settings.OIDC_GROUPS_CLAIM, prefix=prefix)
        all_groups = claim_names(claims, settings.OIDC_GROUPS_CLAIM)
        roles = claim_names(claims, "roles") | claim_names(claims.get("realm_access") or {}, "roles")
        if settings.OIDC_DESIGNER_ROLE in all_groups | roles:
            names.add(DESIGNER_GROUP)
        else:
            names.discard(DESIGNER_GROUP)
        names |= set(settings.DEFAULT_USER_GROUPS)  # Standardgruppen bleiben immer erhalten
        names = {name[:150] for name in names}
        # Teams pflegt der Baukasten selbst: Die Anmeldung ersetzt nur Gruppen aus dem IdP und lässt
        # Teams stehen. Schickt das IdP eine Gruppe mit dem Namen eines Teams, kommt die Person
        # dadurch NICHT ins Team (sonst könnte jede gleichnamige Gruppe im IdP ein Team füllen).
        from ..models import GroupInfo

        team_ids = GroupInfo.team_ids()
        teams = {g.name: g.pk for g in Group.objects.filter(pk__in=team_ids)} if team_ids else {}
        blocked = names & set(teams)
        if blocked:
            logger.warning("Anmeldung %s: Gruppen %s aus dem IdP heißen wie Teams und werden übergangen.",
                           user.get_username(), ", ".join(sorted(blocked)))
            names -= blocked
        groups = [Group.objects.get_or_create(name=name)[0] for name in sorted(names)]
        kept = list(user.groups.filter(pk__in=team_ids)) if team_ids else []
        user.groups.set(groups + kept)
        # Nie einem Team das Designer-Recht geben (ein Team gleichen Namens bliebe sonst ein Hintertürchen).
        designer = Group.objects.filter(name=DESIGNER_GROUP).exclude(pk__in=team_ids).first()
        if designer:
            designer.permissions.add(Permission.objects.get(codename="design_apps"))
