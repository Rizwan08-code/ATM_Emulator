"""
atm.py
======
Command line interface for the ATM Simulation System.

This module ties every component of the project together and can be
launched with ``python src/atm.py``.  It is intentionally kept small
because the heavy lifting lives in :mod:`banks`, :mod:`auth` and
:mod:`transaction_history`.
"""

from __future__ import annotations

import sys
from typing import Optional

from auth import AUTHENTICATOR, Card
from banks import BANK_REGISTRY, Bank, create_bank, denomination_breakdown
from exceptions import (
    AccountLockedError,
    AuthenticationError,
    ATMException,
    MaxLimitExceeded,
)
from logger import get_logger
from transaction_history import DEPOSIT, HISTORY, WITHDRAW, Transaction, format_receipt

log = get_logger("atm")

BANNER = r"""
============================================================
                 ATM SIMULATION SYSTEM
============================================================
"""

MENU = """
--------------------------------------------
 1. Balance Enquiry
 2. Withdraw Cash
 3. Deposit Cash
 4. Mini Statement
 5. Exit
--------------------------------------------
"""


class ATM:
    """Interactive ATM terminal offering a realistic menu-driven session."""

    def __init__(self, stdin=sys.stdin, stdout=sys.stdout) -> None:
        self._stdin = stdin
        self._stdout = stdout
        self.card: Optional[Card] = None
        self.bank: Optional[Bank] = None

    # -- IO helpers ---------------------------------------------------------------
    def _print(self, *args) -> None:
        print(*args, file=self._stdout)

    def _prompt(self, message: str) -> str:
        self._print(message)
        self._stdout.flush()
        line = self._stdin.readline()
        if not line:
            raise EOFError
        return line.strip()

    # -- Screens ------------------------------------------------------------------
    def run(self) -> None:
        self._print(BANNER)
        try:
            self._login()
            self._select_bank()
            self._main_menu()
        except (EOFError, KeyboardInterrupt):
            self._print("\nSession aborted by user. Bye!")
        except ATMException as exc:
            log.error("Session terminated: %s", exc)
            self._print(f"[!] {exc}")
        self._print("Thank you for using our ATM.")

    def _login(self) -> None:
        self._print("Registered demo cards:")
        for entry in AUTHENTICATOR.list_cards():
            self._print(
                f"  * {entry['card_number']}  {entry['holder']:<15} ({entry['bank']})"
            )
        card_number = self._prompt("\nEnter card number: ")
        pin = self._prompt("Enter 4-digit PIN: ")
        try:
            self.card = AUTHENTICATOR.authenticate(card_number, pin)
        except (AuthenticationError, AccountLockedError) as exc:
            raise ATMException(str(exc)) from exc
        self._print(f"Welcome {self.card.holder}!")

    def _select_bank(self) -> None:
        assert self.card is not None
        self._print("\nAvailable banks:")
        for idx, code in enumerate(BANK_REGISTRY, start=1):
            self._print(f"  {idx}. {code} Bank")
        self._print(f"  (Enter defaults to your card's bank: {self.card.bank_code})")
        raw = self._prompt("Select bank: ") or self.card.bank_code
        if raw.isdigit():
            code = list(BANK_REGISTRY.keys())[int(raw) - 1]
        else:
            code = raw
        self.bank = create_bank(code)
        self._print(f"Connected to {self.bank.name}. Opening balance: Rs. {self.bank.balance}")

    # -- Main menu loop -------------------------------------------------------------
    def _main_menu(self) -> None:
        assert self.bank and self.card
        while True:
            self._print(MENU)
            choice = self._prompt("Select an option (1-5): ").strip()

            if choice == "1":
                self._balance_enquiry()
            elif choice == "2":
                self._withdraw()
            elif choice == "3":
                self._deposit()
            elif choice == "4":
                self._mini_statement()
            elif choice == "5":
                self._print("Have a nice day!")
                break
            else:
                self._print("[!] Invalid option. Please choose 1-5.")

    # -- Option 1: Balance Enquiry ---------------------------------------------------
    def _balance_enquiry(self) -> None:
        assert self.bank
        self._print(
            f"\nAccount balance for {self.bank.name}: Rs. {self.bank.balance}"
        )

    # -- Option 2: Withdraw -----------------------------------------------------------
    def _withdraw(self) -> None:
        assert self.bank and self.card
        try:
            amount = int(self._prompt("\nEnter amount to withdraw: "))
        except ValueError:
            self._print("[!] Amount must be a whole number.")
            return

        txn_kwargs = dict(
            card_number=self.card.card_number,
            holder=self.card.holder,
            bank=self.bank.name,
            txn_type=WITHDRAW,
            amount=amount,
        )

        try:
            message = self.bank.withdraw(amount)
            self._print(message)
            self._print(
                f"  Remaining amount limit  : Rs. {self.bank.remaining_amount_limit}\n"
                f"  Remaining transactions  : {self.bank.remaining_transactions}\n"
                f"  Account balance         : Rs. {self.bank.balance}"
            )
            self._print("\nCash Denomination:")
            for note, count in denomination_breakdown(amount):
                self._print(f"  Rs.{note} x {count}")

            txn = Transaction.now(
                **txn_kwargs,
                status="SUCCESS",
                balance_after=str(self.bank.balance),
                message=message,
            )
            HISTORY.record(txn)
            self._print(f"\nTransaction ID: {txn.txn_id}")
            self._print("\n" + format_receipt(vars(txn)))
        except MaxLimitExceeded as exc:
            txn = Transaction.now(
                **txn_kwargs, status="FAILED",
                balance_after=str(self.bank.balance), message=str(exc),
            )
            HISTORY.record(txn)
            self._print(f"[!] {exc}")
            self._print("Session terminated because a limit was reached.")
            raise ATMException("Session ended: withdrawal limit reached.")
        except ATMException as exc:
            txn = Transaction.now(
                **txn_kwargs, status="FAILED",
                balance_after=str(self.bank.balance), message=str(exc),
            )
            HISTORY.record(txn)
            self._print(f"[!] {exc}")

    # -- Option 3: Deposit --------------------------------------------------------
    def _deposit(self) -> None:
        assert self.bank and self.card
        try:
            amount = int(self._prompt("\nEnter amount to deposit: "))
        except ValueError:
            self._print("[!] Amount must be a whole number.")
            return

        txn_kwargs = dict(
            card_number=self.card.card_number,
            holder=self.card.holder,
            bank=self.bank.name,
            txn_type=DEPOSIT,
            amount=amount,
        )

        try:
            message = self.bank.deposit(amount)
            self._print(message)
            self._print(f"  Account balance : Rs. {self.bank.balance}")

            txn = Transaction.now(
                **txn_kwargs,
                status="SUCCESS",
                balance_after=str(self.bank.balance),
                message=message,
            )
            HISTORY.record(txn)
            self._print(f"\nTransaction ID: {txn.txn_id}")
            self._print("\n" + format_receipt(vars(txn)))
        except ATMException as exc:
            txn = Transaction.now(
                **txn_kwargs, status="FAILED",
                balance_after=str(self.bank.balance), message=str(exc),
            )
            HISTORY.record(txn)
            self._print(f"[!] {exc}")

    # -- Option 4: Mini Statement ---------------------------------------------------
    def _mini_statement(self) -> None:
        assert self.card
        rows = HISTORY.recent(limit=5, card_number=self.card.card_number)

        if not rows:
            self._print("\nNo transactions yet.")
            return

        self._print("\nMini Statement (latest 5 transactions):")
        self._print("-" * 70)
        for row in rows:
            self._print(
                f"{row['timestamp']} | {row['txn_id']} | {row['txn_type']:<8} | "
                f"Rs.{row['amount']:>6} | {row['status']:<7} | "
                f"Bal: Rs.{row['balance_after']}"
            )
        self._print("-" * 70)


def main() -> None:  # pragma: no cover - manual entry point
    ATM().run()


if __name__ == "__main__":  # pragma: no cover
    main()
