"""Passwords, sessions and slowing down repeated guesses."""
import collections
import hashlib
import hmac
import os
import secrets
import threading
import time

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

SHORTEST, LONGEST = 15, 128
HOURS = 12
# OWASP's suggested Argon2id settings for a small server: 19 MiB, two passes.
hasher = PasswordHasher(time_cost=2, memory_cost=19 * 1024, parallelism=1)
busy = threading.BoundedSemaphore(2)  # each check costs memory, so only a few run at once
NOBODY = hasher.hash(secrets.token_hex())


class Busy(Exception):
    """Too many passwords are being checked just now."""


def _limited(work, *args):
    if not busy.acquire(timeout=3):
        raise Busy
    try:
        return work(*args)
    finally:
        busy.release()


def hash_password(password):
    return _limited(hasher.hash, password)


def matches(stored, password):
    """Check a password. With no such user it does the same work, so the time taken gives nothing away."""
    def check():
        try:
            return hasher.verify(stored or NOBODY, password) and stored is not None
        except (VerificationError, InvalidHashError):
            return False
    return _limited(check)


def problem(password, username):
    """Why a new password is not good enough, or None."""
    if len(password) < SHORTEST:
        return f"Use at least {SHORTEST} characters. A few unrelated words work well."
    if len(password) > LONGEST:
        return f"Use at most {LONGEST} characters."
    if len(set(password)) < 6:
        return "Use a wider mix of characters."
    if username in password.lower():
        return "Leave your username out of the password."
    return None


def temporary_password():
    """Random, about 95 bits, and without letters that look alike. Replaced at first sign-in."""
    letters = "abcdefghjkmnpqrstuvwxyz23456789"
    return "-".join("".join(secrets.choice(letters) for _ in range(5)) for _ in range(4))


def token():
    """(cookie value, what the database keeps)"""
    value = secrets.token_urlsafe(32)
    return value, token_hash(value)


def token_hash(value):
    return hashlib.sha256(value.encode()).digest()


class Throttle:
    """Counts recent failed sign-ins for a username from one address, for a username from anywhere, and for an address.

    Kept in memory and scrambled with a key that dies with the process, so no address or mistyped password is stored.
    """

    WINDOW, PAIR, NAME, ADDRESS, MOST = 15 * 60, 5, 50, 100, 20_000

    def __init__(self, clock=time.monotonic):
        self.clock, self.key, self.lock = clock, os.urandom(32), threading.Lock()
        self.seen = collections.OrderedDict()

    def _keys(self, username, address):
        scramble = lambda *parts: hmac.digest(self.key, "\0".join(parts).encode("utf-8", "replace"), "sha256")
        return (scramble("pair", username, address), self.PAIR), (scramble("name", username), self.NAME), (scramble("address", address), self.ADDRESS)

    def start(self, username, address):
        """Count an attempt before checking it, so many at once cannot slip through. False if there were too many."""
        now = self.clock()
        with self.lock:
            keys = self._keys(username, address)
            for key, most in keys:
                recent = [t for t in self.seen.get(key, ()) if now - t < self.WINDOW]
                if len(recent) >= most:
                    return False
            for key, _ in keys:
                self.seen[key] = [t for t in self.seen.get(key, ()) if now - t < self.WINDOW] + [now]
                self.seen.move_to_end(key)
            while len(self.seen) > self.MOST:
                self.seen.popitem(last=False)
            return True

    def forget(self, username, address):
        """Take one attempt back, when the password was never checked because something here failed."""
        with self.lock:
            for key, _ in self._keys(username, address):
                if self.seen.get(key):
                    self.seen[key].pop()

    def succeeded(self, username, address):
        """A correct password clears this address's count and takes its own attempt off the other two."""
        with self.lock:
            pair, *others = (key for key, _ in self._keys(username, address))
            self.seen.pop(pair, None)
            for key in others:
                if self.seen.get(key):
                    self.seen[key].pop()
