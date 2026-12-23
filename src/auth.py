"""
auth.py
=======
PIN-based authentication for the ATM Simulation System.

Passwords / PINs are never stored as plain text. The
PinAuthenticator uses hashlib.pbkdf2_hmac with a per-user
salt and 100,000 iterations.

Three failed attempts lock the card for the current session.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from dataclasses import dataclass, field
from typing import Dict, List

from exceptions import AccountLockedError, AuthenticationError
from logger import get_logger

log = get_logger("auth")

# Security constants
_ITERATIONS = 100_000
_MAX_ATTEMPTS = 3


def _hash_pin(pin: str, salt: bytes) -> bytes:
    """Hash a PIN using PBKDF2-HMAC SHA-256."""
    return hashlib.pbkdf2_hmac(
        "sha256",
        pin.encode("utf-8"),
        salt,
        _ITERATIONS,
    )


@dataclass
class Card:
    """Represents a debit/ATM card."""

    card_number: str
    holder: str
    bank_code: str
    salt: bytes
    pin_hash: bytes
    failed_attempts: int = 0
    locked: bool = False
    metadata: Dict[str, str] = field(default_factory=dict)

    def verify(self, pin: str) -> bool:
        """Verify the entered PIN."""
        candidate = _hash_pin(pin, self.salt)
        return hmac.compare_digest(candidate, self.pin_hash)


class PinAuthenticator:
    """In-memory PIN authentication manager."""

    def __init__(self) -> None:
        self._cards: Dict[str, Card] = {}
        self._seed_demo_cards()

    def authenticate(self, card_number: str, pin: str) -> Card:
        """
        Authenticate a card using its PIN.

        Returns:
            Card object on success.

        Raises:
            AuthenticationError
            AccountLockedError
        """
        card = self._cards.get(card_number)

        if card is None:
            raise AuthenticationError("Card not recognised.")

        if card.locked:
            raise AccountLockedError(
                "Card is locked. Please contact your bank."
            )

        if not card.verify(pin):
            card.failed_attempts += 1

            remaining = _MAX_ATTEMPTS - card.failed_attempts

            log.warning(
                "Failed PIN attempt for %s (remaining=%d)",
                card_number,
                remaining,
            )

            if card.failed_attempts >= _MAX_ATTEMPTS:
                card.locked = True
                raise AccountLockedError(
                    "Card locked after 3 failed attempts."
                )

            raise AuthenticationError(
                f"Incorrect PIN. {remaining} attempt(s) remaining."
            )

        # Successful login
        card.failed_attempts = 0

        log.info(
            "Card %s authenticated for %s",
            card.card_number,
            card.holder,
        )

        return card

    def register(
        self,
        card_number: str,
        holder: str,
        bank_code: str,
        pin: str,
    ) -> None:
        """Register a new card."""

        if card_number in self._cards:
            raise AuthenticationError("Card already exists.")

        if len(pin) != 4 or not pin.isdigit():
            raise AuthenticationError(
                "PIN must be exactly 4 digits."
            )

        salt = secrets.token_bytes(16)

        self._cards[card_number] = Card(
            card_number=card_number,
            holder=holder,
            bank_code=bank_code.upper(),
            salt=salt,
            pin_hash=_hash_pin(pin, salt),
        )

    def list_cards(self) -> List[Dict[str, str]]:
        """Return card details without exposing PIN information."""
        return [
            {
                "card_number": card.card_number,
                "holder": card.holder,
                "bank": card.bank_code,
            }
            for card in self._cards.values()
        ]

    def reset_attempts(self, card_number: str) -> None:
        """Reset failed login attempts."""
        if card_number in self._cards:
            self._cards[card_number].failed_attempts = 0
            self._cards[card_number].locked = False

    def _seed_demo_cards(self) -> None:
        """Create demo cards for testing.

        The dataset below contains 50 unique customer cards spread across
        the two supported banks (HDFC / AXIS), used to make the dashboard,
        login screen and admin panel feel like a realistic multi-user
        deployment rather than a 2-3 record toy dataset. The full list is
        also documented in README.md under "Demo Cards".
        """

        demo_cards = [
            ("1111-2222-3333-4444", "Nikhil Rao", "HDFC", "1234"),
            ("5555-6666-7777-8888", "Riya Shah", "AXIS", "4321"),
            ("9999-0000-1111-2222", "Rahul Patel", "HDFC", "0000"),
            ("6468-0791-1186-8779", "Tanvi Joshi", "AXIS", "1542"),
            ("0950-8313-3517-0614", "Vikram Amin", "HDFC", "1408"),
            ("1144-3943-1486-9028", "Aryan Thakkar", "AXIS", "6955"),
            ("9264-2028-3657-9551", "Ishaan Nair", "HDFC", "1013"),
            ("6499-0812-3622-0763", "Jigar Amin", "AXIS", "9120"),
            ("6867-2363-8858-1929", "Priya Rana", "HDFC", "9353"),
            ("2961-1688-9528-9358", "Manav Chokshi", "AXIS", "3078"),
            ("8974-1028-9246-0976", "Vikram Desai", "HDFC", "3374"),
            ("8711-7005-5146-7628", "Esha Dave", "AXIS", "9593"),
            ("4911-4070-2945-3999", "Chirag Parekh", "HDFC", "1341"),
            ("8604-8111-5627-7353", "Jigar Rana", "AXIS", "4717"),
            ("1934-8387-6850-2702", "Lata Mehta", "HDFC", "5604"),
            ("6909-0642-1271-9143", "Rohan Rathod", "AXIS", "9388"),
            ("5737-9738-8137-9501", "Tanvi Bhatt", "HDFC", "7474"),
            ("1533-4422-7767-1064", "Diya Nair", "AXIS", "0994"),
            ("5072-9469-7301-4662", "Urvi Gohil", "HDFC", "6320"),
            ("0369-7564-5823-2753", "Preeti Parekh", "AXIS", "1918"),
            ("3575-4709-2119-4056", "Esha Patel", "HDFC", "6519"),
            ("8134-1320-2725-7359", "Nikhil Oza", "AXIS", "6580"),
            ("2243-7053-9014-4561", "Imran Vyas", "HDFC", "6804"),
            ("6233-3780-2472-1359", "Sunita Dave", "AXIS", "2887"),
            ("3822-0197-7945-9652", "Rohan Solanki", "HDFC", "2987"),
            ("0067-2386-6864-8758", "Kavya Rana", "AXIS", "6049"),
            ("5220-2056-8445-0884", "Mohit Amin", "HDFC", "7481"),
            ("9163-6428-6521-6536", "Ravi Malhotra", "AXIS", "6457"),
            ("6560-1019-3122-1103", "Meera Rathod", "HDFC", "3420"),
            ("1801-5571-9842-0861", "Bhavna Trivedi", "AXIS", "1677"),
            ("2478-8791-1662-5957", "Aarav Amin", "HDFC", "0417"),
            ("3407-6164-2433-4132", "Diya Oza", "AXIS", "5691"),
            ("7768-2012-1889-7996", "Lata Parekh", "HDFC", "7634"),
            ("5109-1407-2361-1674", "Deepika Rathod", "AXIS", "5613"),
            ("7841-2645-8459-0378", "Bhargav Vyas", "HDFC", "3362"),
            ("2401-8899-0443-8652", "Gaurav Parekh", "AXIS", "4883"),
            ("1491-4278-8493-6008", "Om Oza", "HDFC", "2736"),
            ("3650-8725-8873-8236", "Sunita Lakhani", "AXIS", "5401"),
            ("3197-3922-6564-3714", "Naina Solanki", "HDFC", "3275"),
            ("5825-0474-0457-4577", "Gaurav Rathod", "AXIS", "7737"),
            ("9914-5640-7327-5726", "Kavya Chauhan", "HDFC", "5974"),
            ("1673-3716-7701-3222", "Kabir Solanki", "AXIS", "5533"),
            ("9998-0031-7855-5636", "Arjun Rathod", "HDFC", "1389"),
            ("6365-3265-7832-2924", "Preeti Desai", "AXIS", "7109"),
            ("1421-6485-7588-6576", "Naina Bhatt", "HDFC", "1391"),
            ("2785-2081-0451-2476", "Urvi Trivedi", "AXIS", "9679"),
            ("2394-9762-7771-5741", "Chirag Malhotra", "HDFC", "2554"),
            ("2146-0350-0233-1683", "Imran Chokshi", "AXIS", "8627"),
            ("7107-3191-3457-0458", "Bhargav Joshi", "HDFC", "4126"),
            ("8211-3940-9608-5341", "Arjun Rana", "AXIS", "4249"),
        ]

        for card_number, holder, bank, pin in demo_cards:
            self.register(card_number, holder, bank, pin)

        log.info("Seeded %d demo cards.", len(demo_cards))


# Singleton authenticator
AUTHENTICATOR = PinAuthenticator()

# Admin PIN (can be overridden using an environment variable)
_ADMIN_PIN = os.environ.get("ATM_ADMIN_PIN", "9999")


def is_admin(pin: str) -> bool:
    """Return True if the supplied PIN matches the admin PIN."""
    return hmac.compare_digest(pin, _ADMIN_PIN)
