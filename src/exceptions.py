"""
exceptions.py
=============
Custom exception hierarchy for the ATM Simulation System.

This module defines project-specific exceptions that make the business
logic clearer and easier to test. Using explicit exception classes
instead of generic Exception allows callers (Flask routes, CLI,
unit tests) to distinguish between different error conditions.

"""


class ATMException(Exception):
    """Base class for all ATM-related exceptions."""

    def __init__(self, message: str = "An ATM error occurred"):
        super().__init__(message)
        self.message = message

    def __str__(self) -> str:
        return self.message


class MaxLimitExceeded(ATMException):
    """Raised when either the per-session amount or transaction cap is hit."""


class InvalidAmountError(ATMException):
    """Raised when the user supplies a non-positive or invalid amount."""


class AuthenticationError(ATMException):
    """Raised when PIN authentication fails."""


class AccountLockedError(ATMException):
    """Raised after too many failed PIN attempts."""


class InsufficientBalanceError(ATMException):
    """Raised when the requested amount exceeds the available balance."""
