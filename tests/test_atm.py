"""
test_atm.py
===========
Pytest suite for the ATM Simulation System.

Run with::

    cd ATM_Simulation_System-main
    python -m pytest tests/ -v
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from auth import AUTHENTICATOR  # noqa: E402
from banks import AXISBank, HDFCBank, create_bank, denomination_breakdown  # noqa: E402
from exceptions import (  # noqa: E402
    AccountLockedError, AuthenticationError, InsufficientBalanceError,
    InvalidAmountError, MaxLimitExceeded,
)
from transaction_history import (  # noqa: E402
    DEPOSIT, HISTORY, WITHDRAW, Transaction, format_receipt,
)


# ------------------------- Bank tests -----------------------------------------
class TestHDFCBank:
    def test_successful_withdrawal_reduces_limits(self):
        bank = HDFCBank(opening_balance=50_000)
        bank.withdraw(5_000)
        assert bank.remaining_amount_limit == 15_000
        assert bank.remaining_transactions == 2
        assert bank.balance == 45_000

    def test_amount_above_limit_raises(self):
        bank = HDFCBank()
        with pytest.raises(MaxLimitExceeded):
            bank.withdraw(25_000)

    def test_transaction_count_enforced(self):
        bank = HDFCBank()
        for _ in range(3):
            bank.withdraw(1_000)
        with pytest.raises(MaxLimitExceeded):
            bank.withdraw(500)

    def test_non_multiple_of_100_rejected(self):
        with pytest.raises(InvalidAmountError):
            HDFCBank().withdraw(150)

    def test_negative_amount_rejected(self):
        with pytest.raises(InvalidAmountError):
            HDFCBank().withdraw(-500)

    def test_insufficient_balance_raises(self):
        bank = HDFCBank(opening_balance=1_000)
        with pytest.raises(InsufficientBalanceError):
            bank.withdraw(2_000)

    def test_encapsulation_uses_name_mangling(self):
        bank = HDFCBank()
        assert not hasattr(bank, "__max_amount")
        assert hasattr(bank, "_Bank__max_amount")


class TestAXISBank:
    def test_defaults(self):
        bank = AXISBank()
        assert bank.remaining_amount_limit == 30_000
        assert bank.remaining_transactions == 5

    def test_polymorphic_withdraw_returns_message(self):
        bank = AXISBank()
        assert "AXIS" in bank.withdraw(1_000)


# ------------------------- Deposit tests ----------------------------------------
class TestDeposit:
    def test_successful_deposit_increases_balance(self):
        bank = HDFCBank(opening_balance=10_000)
        bank.deposit(5_000)
        assert bank.balance == 15_000
        assert bank.total_deposited == 5_000

    def test_deposit_does_not_affect_withdrawal_limits(self):
        bank = HDFCBank(opening_balance=10_000)
        bank.deposit(2_000)
        assert bank.remaining_amount_limit == 20_000
        assert bank.remaining_transactions == 3

    def test_deposit_zero_rejected(self):
        with pytest.raises(InvalidAmountError):
            HDFCBank().deposit(0)

    def test_deposit_negative_rejected(self):
        with pytest.raises(InvalidAmountError):
            HDFCBank().deposit(-100)

    def test_deposit_non_multiple_of_100_rejected(self):
        with pytest.raises(InvalidAmountError):
            HDFCBank().deposit(250)

    def test_deposit_message_mentions_bank(self):
        bank = AXISBank()
        assert "AXIS" in bank.deposit(1_000)


# ------------------------- Denomination tests ------------------------------------
class TestDenominations:
    def test_uses_minimum_number_of_notes(self):
        assert denomination_breakdown(3200) == [(500, 6), (100, 2)]

    def test_exact_hundred_note(self):
        assert denomination_breakdown(100) == [(100, 1)]

    def test_exact_five_hundred_notes_only(self):
        assert denomination_breakdown(1000) == [(500, 2)]


# ------------------------- Factory --------------------------------------------
class TestFactory:
    def test_create_bank_by_code(self):
        assert isinstance(create_bank("HDFC"), HDFCBank)
        assert isinstance(create_bank("AXIS"), AXISBank)

    def test_unknown_bank_raises(self):
        with pytest.raises(ValueError):
            create_bank("SBI")


# ------------------------- Auth tests -----------------------------------------
class TestAuthentication:
    def test_valid_pin(self):
        card = AUTHENTICATOR.authenticate("1111-2222-3333-4444", "1234")
        assert card.holder == "Nikhil Rao"

    def test_invalid_pin_raises(self):
        with pytest.raises(AuthenticationError):
            AUTHENTICATOR.authenticate("1111-2222-3333-4444", "0000")

    def test_unknown_card(self):
        with pytest.raises(AuthenticationError):
            AUTHENTICATOR.authenticate("0000-0000-0000-0000", "1234")

    def test_lockout_after_three_failures(self):
        AUTHENTICATOR.register("2222-3333-4444-5555", "Locky", "HDFC", "1111")
        for _ in range(2):
            with pytest.raises(AuthenticationError):
                AUTHENTICATOR.authenticate("2222-3333-4444-5555", "9999")
        with pytest.raises(AccountLockedError):
            AUTHENTICATOR.authenticate("2222-3333-4444-5555", "9999")


# ------------------------- History tests --------------------------------------
class TestTransactionHistory:
    def setup_method(self):
        HISTORY.clear()

    def test_record_and_read(self):
        HISTORY.record(Transaction.now(
            card_number="1111-2222-3333-4444", holder="Nikhil Rao",
            bank="HDFC Bank", txn_type=WITHDRAW, amount=1000,
            status="SUCCESS", balance_after="44000", message="ok",
        ))
        recent = HISTORY.recent()
        assert len(recent) == 1
        assert recent[0]["status"] == "SUCCESS"
        assert recent[0]["txn_type"] == "WITHDRAW"

    def test_summary_totals(self):
        HISTORY.record(Transaction.now(
            card_number="a", holder="A", bank="HDFC Bank",
            txn_type=WITHDRAW, amount=1000, status="SUCCESS",
            balance_after="49000", message="",
        ))
        HISTORY.record(Transaction.now(
            card_number="a", holder="A", bank="HDFC Bank",
            txn_type=WITHDRAW, amount=500, status="FAILED",
            balance_after="49000", message="err",
        ))
        HISTORY.record(Transaction.now(
            card_number="a", holder="A", bank="HDFC Bank",
            txn_type=DEPOSIT, amount=2000, status="SUCCESS",
            balance_after="51000", message="",
        ))
        summary = HISTORY.summary()
        assert summary["successful"] == 2
        assert summary["failed"] == 1
        assert summary["total_cash_withdrawn"] == 1000
        assert summary["total_cash_deposited"] == 2000
        assert summary["total_deposits"] == 1
        assert summary["total_withdrawals"] == 1

    def test_totals_for_card(self):
        HISTORY.record(Transaction.now(
            card_number="c1", holder="A", bank="HDFC Bank",
            txn_type=WITHDRAW, amount=1000, status="SUCCESS",
            balance_after="49000", message="",
        ))
        HISTORY.record(Transaction.now(
            card_number="c1", holder="A", bank="HDFC Bank",
            txn_type=DEPOSIT, amount=3000, status="SUCCESS",
            balance_after="52000", message="",
        ))
        totals = HISTORY.totals_for_card("c1")
        assert totals["total_withdrawals"] == 1000
        assert totals["total_deposits"] == 3000

    def test_transaction_ids_are_unique_and_sequential(self):
        txn1 = Transaction.now(
            card_number="c1", holder="A", bank="HDFC Bank",
            txn_type=WITHDRAW, amount=100, status="SUCCESS",
            balance_after="49900", message="",
        )
        HISTORY.record(txn1)
        txn2 = Transaction.now(
            card_number="c1", holder="A", bank="HDFC Bank",
            txn_type=WITHDRAW, amount=200, status="SUCCESS",
            balance_after="49700", message="",
        )
        HISTORY.record(txn2)

        assert txn1.txn_id != txn2.txn_id
        assert txn1.txn_id.startswith("ATM")
        assert txn2.txn_id.endswith("0002")

    def test_find_returns_matching_transaction(self):
        txn = Transaction.now(
            card_number="c1", holder="A", bank="HDFC Bank",
            txn_type=WITHDRAW, amount=500, status="SUCCESS",
            balance_after="49500", message="ok",
        )
        HISTORY.record(txn)
        found = HISTORY.find(txn.txn_id, "c1")
        assert found is not None
        assert found["txn_id"] == txn.txn_id

    def test_find_returns_none_for_wrong_card(self):
        txn = Transaction.now(
            card_number="c1", holder="A", bank="HDFC Bank",
            txn_type=WITHDRAW, amount=500, status="SUCCESS",
            balance_after="49500", message="ok",
        )
        HISTORY.record(txn)
        assert HISTORY.find(txn.txn_id, "someone-else") is None


# ------------------------- Receipt tests ------------------------------------
class TestReceipt:
    def test_receipt_contains_key_fields(self):
        txn = Transaction.now(
            card_number="1111-2222-3333-4444", holder="Nikhil Rao",
            bank="HDFC Bank", txn_type=WITHDRAW, amount=1000,
            status="SUCCESS", balance_after="44000", message="ok",
        )
        receipt_text = format_receipt(vars(txn))
        assert txn.txn_id in receipt_text
        assert "Nikhil Rao" in receipt_text
        assert "HDFC Bank" in receipt_text
        assert "Rs. 1000" in receipt_text

    def test_receipt_masks_card_number(self):
        txn = Transaction.now(
            card_number="1111-2222-3333-4444", holder="Nikhil Rao",
            bank="HDFC Bank", txn_type=WITHDRAW, amount=1000,
            status="SUCCESS", balance_after="44000", message="ok",
        )
        receipt_text = format_receipt(vars(txn))
        assert "1111-2222-3333-4444" not in receipt_text
        assert "4444" in receipt_text
