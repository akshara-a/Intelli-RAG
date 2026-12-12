"""PostgreSQL-backed signup, login, and session authentication."""

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
import psycopg

class AuthStore:
    """Stores users and opaque sessions in PostgreSQL."""

    def __init__(self, dsn: str | None = None):
        self.dsn = dsn or os.getenv("POSTGRES_DSN")
        if not self.dsn:
            raise RuntimeError("POSTGRES_DSN must be configured for authentication")
        self._initialize()

    def _connect(self):
        """Open a PostgreSQL connection for one transaction."""
        return psycopg.connect(self.dsn)

    def _initialize(self):
        """Create auth tables and unique email constraints."""
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS users(
                    id UUID PRIMARY KEY, email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS auth_sessions(
                    token_hash TEXT PRIMARY KEY, user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), expires_at TIMESTAMPTZ NOT NULL
                );
            """)

    def _hash_password(self, password: str, salt: bytes | None = None) -> str:
        """Hash passwords with PBKDF2-HMAC-SHA256 and a unique salt."""
        salt = salt or secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
        return f"pbkdf2_sha256$310000${salt.hex()}${digest.hex()}"

    def _verify_password(self, password: str, encoded: str) -> bool:
        """Verify a password without exposing timing differences."""
        _, rounds, salt, expected = encoded.split("$")
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(rounds)).hex()
        return hmac.compare_digest(actual, expected)

    def signup(self, email: str, password: str) -> dict:
        """Create a user and return a session token once."""
        import uuid
        if len(password) < 8: raise ValueError("Password must be at least 8 characters")
        user_id, token = str(uuid.uuid4()), secrets.token_urlsafe(32)
        with self._connect() as db:
            db.execute("INSERT INTO users(id,email,password_hash) VALUES(%s,%s,%s)", (user_id, email.lower().strip(), self._hash_password(password)))
        # Issue the session through the same validation path used by login.
        return self.login(email, password)

    def login(self, email: str, password: str) -> dict:
        """Validate credentials and issue a seven-day opaque session token."""
        token = secrets.token_urlsafe(32)
        with self._connect() as db:
            row = db.execute("SELECT id,password_hash FROM users WHERE email=%s", (email.lower().strip(),)).fetchone()
            if not row or not self._verify_password(password, row[1]): raise ValueError("Invalid email or password")
            expires = datetime.now(timezone.utc) + timedelta(days=7)
            db.execute("INSERT INTO auth_sessions(token_hash,user_id,expires_at) VALUES(%s,%s,%s)", (hashlib.sha256(token.encode()).hexdigest(), row[0], expires))
        return {"user_id": str(row[0]), "token": token}

    def user_for_token(self, token: str | None) -> dict | None:
        """Return the authenticated user for a live opaque bearer token."""
        if not token:
            return None
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        with self._connect() as db:
            row = db.execute("""SELECT u.id, u.email FROM auth_sessions s JOIN users u ON u.id=s.user_id
                WHERE s.token_hash=%s AND s.expires_at>NOW()""", (token_hash,)).fetchone()
        return {"id": str(row[0]), "email": row[1]} if row else None

    def revoke(self, token: str | None) -> None:
        """Revoke one session without exposing or storing its plaintext token."""
        if token:
            with self._connect() as db:
                db.execute("DELETE FROM auth_sessions WHERE token_hash=%s", (hashlib.sha256(token.encode()).hexdigest(),))
