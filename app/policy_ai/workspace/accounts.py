"""People, passwords, one-time links and sessions.

Passwords use scrypt. Session and link tokens are random, and only their hashes
are stored, so a copy of the database cannot be used to sign in.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError

from policy_ai.db.models import User, UserSession, Workspace
from policy_ai.workspace.google import GoogleIdentity

# Guests of a public demo get addresses here; .invalid can never receive mail.
GUEST_DOMAIN = "@guest.invalid"

ROLES = ("admin", "employee")
SESSION_DAYS = 14
LINK_DAYS = 7
MIN_PASSWORD = 10
_EMAIL = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")


class AccountError(Exception):
    def __init__(self, code: str, message: str, status: int = 422) -> None:
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


@dataclass(frozen=True)
class Principal:
    """Who is making a request: a signed-in person, or an API token (``user_id`` is None)."""

    name: str
    role: str
    user_id: str | None = None
    email: str | None = None

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=5, maxmem=64 * 1024 * 1024)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${_scrypt(password, salt).hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    # Do the same work for an unknown account, so timing does not reveal who has one.
    salt, _, digest = (stored or f"{'00' * 16}${'00' * 64}").partition("$")
    actual = _scrypt(password, bytes.fromhex(salt)).hex()
    return hmac.compare_digest(actual, digest) and stored is not None


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)  # SQLite drops the offset


def clean_email(email: str) -> str:
    email = email.strip().lower()
    if len(email) > 254 or not _EMAIL.match(email):
        raise AccountError("invalid_email", f"“{email[:80]}” is not a valid email address.")
    return email


def name_from_email(email: str) -> str:
    """A first guess, which the person can change."""
    local = email.split("@")[0]
    return (re.sub(r"[\d._+-]+", " ", local).strip().title() or local)[:120]


def check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD:
        raise AccountError("weak_password", f"Use a password of at least {MIN_PASSWORD} characters.")


class AccountService:
    def __init__(self, session_factory) -> None:
        self.session_factory = session_factory

    # ------------------------------------------------------------- workspace
    def workspace(self) -> Workspace | None:
        with self.session_factory() as db:
            return db.get(Workspace, "default")

    def create_workspace(
        self, company: str, name: str, email: str, password: str | None = None, *, google_sub: str | None = None
    ) -> tuple[User, str]:
        """The first admin signs in with a password or with Google."""
        email = clean_email(email)
        user = User(email=email, name=name.strip() or name_from_email(email), role="admin", google_sub=google_sub)
        if google_sub is None:
            check_password(password or "")
            user.password_hash = hash_password(password or "")
        taken = AccountError("already_set_up", "This workspace is already set up. Sign in instead.", 409)
        with self.session_factory() as db:
            if db.get(Workspace, "default") is not None:
                raise taken
            db.add(Workspace(name=company.strip(), hr_contact=user.email))
            db.add(user)
            try:
                db.commit()
            except IntegrityError:  # two setups at once: the fixed primary key lets one win
                raise taken from None
        return user, self.start_session(user.id)

    def update_workspace(self, name: str, hr_contact: str, suggestions: list[str] | None = None) -> Workspace:
        """``suggestions`` are HR's own questions: they are kept until HR clears them, and then the
        app picks questions from the documents again. Leave it out to keep the questions as they are."""
        with self.session_factory() as db:
            workspace = db.get(Workspace, "default")
            if workspace is None:
                raise AccountError("not_set_up", "Set up the workspace first.", 409)
            workspace.name = name.strip()
            workspace.hr_contact = hr_contact.strip() or None
            if suggestions is not None:
                written = [s.strip() for s in suggestions if s.strip()][:6]
                if written != (workspace.suggestions or []):
                    workspace.suggestions = written
                    workspace.suggestions_pinned = bool(written)
            db.commit()
        return workspace

    # -------------------------------------------------------------- sessions
    def sign_in(self, email: str, password: str) -> tuple[User, str]:
        with self.session_factory() as db:
            user = db.scalar(select(User).where(User.email == email.strip().lower()))
        valid = verify_password(password, user.password_hash if user else None)
        if user is None or not valid or not user.active:
            raise AccountError("sign_in_failed", "That email and password don’t match an active account.", 401)
        return user, self.start_session(user.id)

    def google_sign_in(
        self, identity: GoogleIdentity, *, link: str | None = None, signup_domain: str = "", open_signup: bool = False
    ) -> str:
        """Let in someone Google has identified, if this workspace knows them.

        The Google id decides who it is. The address is used once, to connect a known
        person, and only when Google runs that mailbox or they also hold their link.
        """
        owner = self.link_owner(link) if link else None
        with self.session_factory() as db:
            user = db.scalar(select(User).where(User.google_sub == identity.sub))
            if owner is not None and owner.email != identity.email:
                raise AccountError("wrong_account", "Use the Google account this invitation was sent to.", 403)
            if user is None:
                user = db.scalar(select(User).where(User.email == identity.email))
                if user is None:
                    user = self._from_domain(identity, signup_domain, open_signup)
                    db.add(user)
                elif user.google_sub is not None:
                    # The address now belongs to a different Google account.
                    raise AccountError("wrong_account", "This address is connected to another Google account.", 403)
                elif user.active and owner is None and not identity.owns_email:
                    raise AccountError("link_needed", "Google can’t confirm that this address is still yours.", 403)
            if not user.active:
                raise AccountError("no_account", "That account can’t be used here.", 403)
            if not user.joined:
                user.name = identity.name or user.name
            user.google_sub = identity.sub
            if owner is not None and owner.id == user.id:
                # A link is also how HR resets access: the old password and sessions end.
                user.password_hash = None
                db.execute(delete(UserSession).where(UserSession.user_id == user.id))
            user.link_hash = user.link_expires = None
            try:
                db.commit()
            except IntegrityError:  # the same person in two windows at once
                raise AccountError("failed", "Try again.", 409) from None
        return self.start_session(user.id)

    @staticmethod
    def _from_domain(identity: GoogleIdentity, signup_domain: str, open_signup: bool = False) -> User:
        """Google vouches for membership in ``hd``. The end of an address proves nothing.
        A public demo lets anyone sign up as an employee."""
        if not open_signup and (not signup_domain or identity.hosted_domain != signup_domain):
            raise AccountError("no_account", "That account can’t be used here.", 403)
        return User(email=identity.email, name=identity.name or name_from_email(identity.email), role="employee", active=True)

    def sign_up(self, name: str, email: str, password: str) -> str:
        """An employee account made by its owner. Only a public demo allows it."""
        check_password(password)
        address = clean_email(email)
        with self.session_factory() as db:
            if db.scalar(select(User).where(User.email == address)) is not None:
                raise AccountError("already_joined", "That address already has an account. Sign in instead.", 409)
            user = User(email=address, name=name.strip() or name_from_email(address), role="employee", active=True,
                        password_hash=hash_password(password))
            db.add(user)
            try:
                db.commit()
            except IntegrityError:
                raise AccountError("already_joined", "That address already has an account. Sign in instead.", 409) from None
            user_id = user.id
        return self.start_session(user_id)

    def start_guest(self) -> str:
        """A throwaway employee account for one visitor of a public demo."""
        with self.session_factory() as db:
            user = User(email=f"guest-{secrets.token_hex(8)}{GUEST_DOMAIN}", name="Guest", role="employee", active=True)
            db.add(user)
            db.commit()
            user_id = user.id
        return self.start_session(user_id)

    def start_session(self, user_id: str) -> str:
        token = secrets.token_urlsafe(32)
        now = datetime.now(UTC)
        with self.session_factory() as db:
            db.execute(delete(UserSession).where(UserSession.expires_at < now))
            db.add(UserSession(token_hash=_digest(token), user_id=user_id, expires_at=now + timedelta(days=SESSION_DAYS)))
            db.commit()
        return token

    def resolve(self, token: str) -> Principal | None:
        with self.session_factory() as db:
            session = db.get(UserSession, _digest(token))
            if session is None or _aware(session.expires_at) < datetime.now(UTC):
                return None
            user = db.get(User, session.user_id)
        if user is None or not user.active:
            return None
        return Principal(name=user.name, role=user.role, user_id=user.id, email=user.email)

    def sign_out(self, token: str) -> None:
        with self.session_factory() as db:
            db.execute(delete(UserSession).where(UserSession.token_hash == _digest(token)))
            db.commit()

    # ---------------------------------------------------------------- people
    def people(self) -> list[User]:
        with self.session_factory() as db:
            return list(db.scalars(select(User).where(User.email.not_like(f"%{GUEST_DOMAIN}")).order_by(User.name)))

    def invite(self, emails: list[str], role: str) -> list[tuple[User, str]]:
        """Create accounts and their one-time links. Nothing is saved if any address is bad."""
        cleaned = list(dict.fromkeys(clean_email(e) for e in emails))
        invited: list[tuple[User, str]] = []
        with self.session_factory() as db:
            taken = db.scalars(select(User.email).where(User.email.in_(cleaned))).all()
            if taken:
                raise AccountError("already_invited", f"Already added: {', '.join(sorted(taken)[:5])}.", 409)
            for email in cleaned:
                user = User(email=email, name=name_from_email(email), role=role)
                invited.append((user, self._set_link(user)))
                db.add(user)
            db.commit()
        return invited

    @staticmethod
    def _set_link(user: User) -> str:
        token = secrets.token_urlsafe(32)
        user.link_hash = _digest(token)
        user.link_expires = datetime.now(UTC) + timedelta(days=LINK_DAYS)
        return token

    def new_link(self, user_id: str) -> tuple[User, str]:
        with self.session_factory() as db:
            user = self._get(db, user_id)
            token = self._set_link(user)
            db.commit()
        return user, token

    def link_owner(self, token: str) -> User:
        with self.session_factory() as db:
            user = db.scalar(select(User).where(User.link_hash == _digest(token)))
        expired = user is None or user.link_expires is None or _aware(user.link_expires) < datetime.now(UTC)
        if user is None or expired or not user.active:
            raise AccountError("link_invalid", "This link has expired or was already used. Ask HR for a new one.", 404)
        return user

    def accept(self, token: str, name: str, password: str) -> tuple[User, str]:
        check_password(password)
        owner = self.link_owner(token)
        with self.session_factory() as db:
            user = self._get(db, owner.id)
            user.name = name.strip() or user.name
            user.password_hash = hash_password(password)
            user.link_hash = user.link_expires = None
            # A reset signs out every other device.
            db.execute(delete(UserSession).where(UserSession.user_id == user.id))
            db.commit()
        return user, self.start_session(user.id)

    def rename(self, user_id: str, name: str) -> None:
        with self.session_factory() as db:
            self._get(db, user_id).name = name.strip()
            db.commit()

    def update(self, user_id: str, role: str | None, active: bool | None) -> User:
        with self.session_factory() as db:
            user = self._get(db, user_id)
            loses_admin = user.role == "admin" and user.active and (role == "employee" or active is False)
            others = db.scalar(
                select(func.count())
                .select_from(User)
                .where(
                    User.role == "admin",
                    User.active,
                    or_(User.password_hash.is_not(None), User.google_sub.is_not(None)),
                    User.id != user_id,
                )
            )
            if loses_admin and not others:
                raise AccountError("last_admin", "Make someone else an admin first.", 409)
            if role is not None:
                user.role = role
            if active is not None:
                user.active = active
                if not active:
                    user.link_hash = user.link_expires = None
                    db.execute(delete(UserSession).where(UserSession.user_id == user_id))
            db.commit()
        return user

    @staticmethod
    def _get(db, user_id: str) -> User:
        user = db.get(User, user_id)
        if user is None:
            raise AccountError("not_found", "That person was not found.", 404)
        return user
