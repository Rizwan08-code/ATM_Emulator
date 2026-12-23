"""
banks.py
========
Bank domain objects for the ATM Simulation System.

This module demonstrates the four pillars of Object-Oriented Programming:

- Encapsulation
- Abstraction
- Inheritance
- Polymorphism
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, List, Tuple, Type

from exceptions import (
    InsufficientBalanceError,
    InvalidAmountError,
    MaxLimitExceeded,
)
from logger import get_logger

log = get_logger("banks")

# Note denominations the ATM is stocked with, highest first. Withdrawals
# are always multiples of Rs. 100, so these two denominations are enough
# to dispense any valid amount using the fewest possible notes.
NOTE_DENOMINATIONS: Tuple[int, ...] = (500, 100)


def denomination_breakdown(amount: int) -> List[Tuple[int, int]]:
    """
    Break an amount into the minimum number of ATM notes.

    Parameters
    ----------
    amount : int
        Amount to break down. Must be a positive multiple of Rs. 100.

    Returns
    -------
    List[Tuple[int, int]]
        A list of ``(denomination, count)`` pairs, largest note first,
        omitting any denomination that isn't needed.
    """
    remaining = amount
    breakdown: List[Tuple[int, int]] = []

    for note in NOTE_DENOMINATIONS:
        count, remaining = divmod(remaining, note)
        if count:
            breakdown.append((note, count))

    return breakdown


class Bank(ABC):
    """Abstract base class for all supported banks."""

    name = "Bank"

    def __init__(self, max_amount: int, max_transactions: int, opening_balance: int):
        self.__max_amount = max_amount
        self.__max_transactions = max_transactions
        self.__balance = opening_balance

        self.__initial_amount_cap = max_amount
        self.__initial_txn_cap = max_transactions

        # Session-level running totals, used by the dashboard.
        self.__total_deposited = 0
        self.__total_withdrawn = 0

    @property
    def remaining_amount_limit(self) -> int:
        return self.__max_amount

    @property
    def remaining_transactions(self) -> int:
        return self.__max_transactions

    @property
    def balance(self) -> int:
        return self.__balance

    @property
    def total_deposited(self) -> int:
        return self.__total_deposited

    @property
    def total_withdrawn(self) -> int:
        return self.__total_withdrawn

    def snapshot(self) -> Dict[str, int]:
        """Return the current account state."""
        return {
            "bank": self.name,
            "balance": self.__balance,
            "remaining_amount_limit": self.__max_amount,
            "remaining_transactions": self.__max_transactions,
            "initial_amount_cap": self.__initial_amount_cap,
            "initial_txn_cap": self.__initial_txn_cap,
            "total_deposited": self.__total_deposited,
            "total_withdrawn": self.__total_withdrawn,
        }

    def _validate_amount(self, amount: int) -> None:
        """Validate that an amount is a positive multiple of Rs. 100."""
        if not isinstance(amount, int) or isinstance(amount, bool):
            raise InvalidAmountError("Amount must be a whole number.")

        if amount <= 0:
            raise InvalidAmountError("Amount must be greater than zero.")

        if amount % 100 != 0:
            raise InvalidAmountError("Amount must be in multiples of Rs. 100 only.")

    def _debit(self, amount: int) -> None:
        """Update balance and limits after a successful withdrawal."""
        self.__balance -= amount
        self.__max_amount -= amount
        self.__max_transactions -= 1
        self.__total_withdrawn += amount

        log.debug(
            "%s debited Rs.%s | New State: %s",
            self.name,
            amount,
            self.snapshot(),
        )

    def _credit(self, amount: int) -> None:
        """Update balance after a successful deposit."""
        self.__balance += amount
        self.__total_deposited += amount

        log.debug(
            "%s credited Rs.%s | New State: %s",
            self.name,
            amount,
            self.snapshot(),
        )

    def deposit(self, amount: int) -> str:
        """
        Deposit cash into the account.

        Deposits share the same Rs. 100 multiple rule as withdrawals but
        do not count against the withdrawal amount/transaction limits,
        matching how real ATMs treat the two operations separately.
        """
        self._validate_amount(amount)
        self._credit(amount)
        return f"Rs. {amount} deposited successfully into {self.name}."

    @abstractmethod
    def withdraw(self, amount: int) -> str:
        """Withdraw money from the account."""
        pass


class HDFCBank(Bank):
    """HDFC Bank implementation."""

    name = "HDFC Bank"

    def __init__(self, opening_balance: int = 50000):
        super().__init__(
            max_amount=20000,
            max_transactions=3,
            opening_balance=opening_balance,
        )

    def withdraw(self, amount: int) -> str:
        self._validate_amount(amount)

        if self.remaining_transactions <= 0:
            raise MaxLimitExceeded(
                "HDFC: Maximum transaction limit reached."
            )

        if amount > self.remaining_amount_limit:
            raise MaxLimitExceeded(
                "HDFC: Per-session withdrawal limit exceeded."
            )

        if amount > self.balance:
            raise InsufficientBalanceError(
                "HDFC: Insufficient account balance."
            )

        self._debit(amount)

        return f"Rs. {amount} withdrawn successfully from HDFC Bank."


class AXISBank(Bank):
    """AXIS Bank implementation."""

    name = "AXIS Bank"

    def __init__(self, opening_balance: int = 75000):
        super().__init__(
            max_amount=30000,
            max_transactions=5,
            opening_balance=opening_balance,
        )

    def withdraw(self, amount: int) -> str:
        self._validate_amount(amount)

        if self.remaining_transactions <= 0:
            raise MaxLimitExceeded(
                "AXIS: Maximum transaction limit reached."
            )

        if amount > self.remaining_amount_limit:
            raise MaxLimitExceeded(
                "AXIS: Per-session withdrawal limit exceeded."
            )

        if amount > self.balance:
            raise InsufficientBalanceError(
                "AXIS: Insufficient account balance."
            )

        self._debit(amount)

        return f"Rs. {amount} withdrawn successfully from AXIS Bank."


# -----------------------------
# Bank Registry
# -----------------------------

BANK_REGISTRY: Dict[str, Type[Bank]] = {
    "HDFC": HDFCBank,
    "AXIS": AXISBank,
}


def available_banks() -> List[str]:
    """Return all supported bank codes."""
    return list(BANK_REGISTRY.keys())


def create_bank(code: str) -> Bank:
    """
    Factory function to create a bank instance.

    Parameters
    ----------
    code : str
        Bank code (HDFC or AXIS).

    Returns
    -------
    Bank
        Bank object.
    """
    code = code.upper().strip()

    if code not in BANK_REGISTRY:
        raise ValueError(f"Unknown bank code: {code}")

    bank = BANK_REGISTRY[code]()

    log.info(
        "[%s] Bank instance created at %s",
        bank.name,
        datetime.now().isoformat(timespec="seconds"),
    )

    return bank
