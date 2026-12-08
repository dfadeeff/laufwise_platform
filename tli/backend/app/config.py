"""Settings from the environment. Nothing secret has a default."""

from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # postgresql+asyncpg://user:pass@host:5432/tli — its own database and role (ADR-0001 D3).
    database_url: str = "postgresql+asyncpg://tli:tli@localhost:5433/tli"
    # "local" runs without login. Anything else requires Entra ID (stage 1) — see main.py.
    umgebung: str = "local"
    # umgebung=vorschau: the preview for the client. Invented data only, one shared password, no real
    # credentials allowed (main.create_app refuses them). At least 12 characters.
    vorschau_passwort: str | None = Field(None, repr=False)
    zeitzone: str = "Europe/Berlin"
    # The clock (ladder, sending, day links). Off by default: while Cockpit is still live, running the
    # imported ladders here would queue a second round of mails for the same owners.
    worker_an: bool = False
    # Stage 3. Without a key every KI function says it is off; nothing else changes. The SDK reads the
    # same variable, so the key is never passed around in code.
    anthropic_api_key: str | None = Field(None, repr=False)  # never in a log or an error message
    ki_modell: str = "claude-opus-5-5"
    # Stage 4: Microsoft 365 of TLI, one app registration (ARCHITECTURE §7). Without all four, mail stays
    # `simuliert` and nothing touches Graph. The admin limits the app to these mailboxes (Application Access Policy).
    m365_tenant_id: str | None = None
    m365_client_id: str | None = None
    m365_client_secret: str | None = Field(None, repr=False)
    m365_postfach: str | None = None  # termin@tli-technik.de
    # Stage 4e: sign-in with TLI's Entra ID (ADR-0003). The same app registration as Graph unless set.
    # Outside "local" the app does not start without it.
    entra_tenant_id: str | None = None
    entra_client_id: str | None = None
    entra_client_secret: str | None = Field(None, repr=False)
    basis_url: str = "http://localhost:8077"  # public address; the redirect URI is <basis_url>/auth/callback
    admin_emails: str = ""  # comma-separated: the first admins, invited on their first sign-in
    lokal_rolle: str = "admin"  # local only, without Entra: "buero" shows the app as the office sees it
    mfa_pflicht: bool = True  # refuse a sign-in Microsoft did not confirm with a second factor (amr: mfa)

    def entra(self) -> tuple[str, str, str] | None:
        t = self.entra_tenant_id or self.m365_tenant_id
        c = self.entra_client_id or self.m365_client_id
        k = self.entra_client_secret or self.m365_client_secret
        return (t, c, k) if t and c and k else None


settings = Settings()
