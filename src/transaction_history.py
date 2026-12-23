"""
transaction_history.py
======================
Persistence layer for ATM transactions.

All successful and failed transactions are stored in a CSV file so that
the transaction history survives application restarts. Every transaction
also gets a unique, human-readable transaction ID (e.g. ATM202607150001)
which is what gets printed on receipts and shown in the admin dashboard.
"""

from __future__ import annotations

import csv
import os
from dataclasses import asdict, dataclass
from datetime import datetime
from threading import Lock
from typing import Dict, List, Optional

from logger import get_logger

log = get_logger("history")

# ---------------------------------------------------------------------
# File location
# ---------------------------------------------------------------------

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(BASE_DIR, "logs")
os.makedirs(LOG_DIR, exist_ok=True)

HISTORY_FILE = os.path.join(LOG_DIR, "transactions.csv")

# Transaction "type" values (distinct from the SUCCESS/FAILED status).
WITHDRAW = "WITHDRAW"
DEPOSIT = "DEPOSIT"


# ---------------------------------------------------------------------
# Transaction Model
# ---------------------------------------------------------------------

@dataclass
class Transaction:
    """Represents a single ATM transaction."""

    txn_id: str
    timestamp: str
    card_number: str
    holder: str
    bank: str
    txn_type: str
    amount: int
    status: str
    balance_after: str = ""
    message: str = ""

    @classmethod
    def now(cls, **kwargs) -> "Transaction":
        """Create a transaction with the current timestamp and a fresh ID."""
        return cls(
            txn_id=HISTORY.next_transaction_id(),
            timestamp=datetime.now().isoformat(timespec="seconds"),
            **kwargs,
        )


# ---------------------------------------------------------------------
# Transaction History Manager
# ---------------------------------------------------------------------

class TransactionHistory:
    """Thread-safe transaction history stored in CSV format."""

    FIELDS = [
        "txn_id",
        "timestamp",
        "card_number",
        "holder",
        "bank",
        "txn_type",
        "amount",
        "status",
        "balance_after",
        "message",
    ]

    def __init__(self, path: str = HISTORY_FILE) -> None:
        self.path = path
        self._lock = Lock()
        self._counter_lock = Lock()
        self._ensure_file()

    # -----------------------------------------------------------------

    def _ensure_file(self) -> None:
        """Create the CSV file if it does not exist."""

        os.makedirs(os.path.dirname(self.path), exist_ok=True)

        if not os.path.exists(self.path):
            with open(
                self.path,
                "w",
                newline="",
                encoding="utf-8",
            ) as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=self.FIELDS,
                )
                writer.writeheader()

            log.info(
                "Transaction history created at %s",
                self.path,
            )

    # -----------------------------------------------------------------

    def next_transaction_id(self) -> str:
        """
        Generate the next unique transaction ID.

        Format: ATM<YYYYMMDD><4-digit sequence>, e.g. ATM202607150001.
        The sequence resets every day and is derived from how many
        transactions already exist for today, so IDs stay unique even
        across app restarts.
        """
        today = datetime.now().strftime("%Y%m%d")

        with self._counter_lock:
            rows = self._read_all()
            todays_count = sum(
                1 for row in rows if row.get("txn_id", "").startswith(f"ATM{today}")
            )
            sequence = todays_count + 1

        return f"ATM{today}{sequence:04d}"

    # -----------------------------------------------------------------

    def record(self, transaction: Transaction) -> None:
        """Append a transaction to the CSV file."""

        with self._lock:
            with open(
                self.path,
                "a",
                newline="",
                encoding="utf-8",
            ) as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=self.FIELDS,
                )
                writer.writerow(asdict(transaction))

        log.info(
            "Recorded %s %s transaction %s of Rs.%s (%s)",
            transaction.status,
            transaction.txn_type,
            transaction.txn_id,
            transaction.amount,
            transaction.bank,
        )

    # -----------------------------------------------------------------

    def _read_all(self) -> List[Dict[str, str]]:
        """Return all transactions."""

        with open(
            self.path,
            "r",
            newline="",
            encoding="utf-8",
        ) as file:
            return list(csv.DictReader(file))

    # -----------------------------------------------------------------

    def recent(
        self,
        limit: int = 10,
        card_number: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        """Return the most recent transactions (mini statement source)."""

        with self._lock:
            rows = self._read_all()

        if card_number is not None:
            rows = [
                row
                for row in rows
                if row["card_number"] == card_number
            ]

        rows.reverse()

        return rows[:limit]

    # -----------------------------------------------------------------

    def by_card(
        self,
        card_number: str,
    ) -> List[Dict[str, str]]:
        """Return all transactions for a specific card."""

        with self._lock:
            rows = self._read_all()

        return [row for row in rows if row["card_number"] == card_number]

    # -----------------------------------------------------------------

    def find(self, txn_id: str, card_number: str) -> Optional[Dict[str, str]]:
        """Look up a single transaction by ID, scoped to a card (for receipts)."""

        with self._lock:
            rows = self._read_all()

        for row in rows:
            if row["txn_id"] == txn_id and row["card_number"] == card_number:
                return row

        return None

    # -----------------------------------------------------------------

    def totals_for_card(self, card_number: str) -> Dict[str, int]:
        """Return this session's deposit/withdrawal totals for one card."""

        rows = [
            row
            for row in self.by_card(card_number)
            if row["status"] == "SUCCESS"
        ]

        deposits = [row for row in rows if row["txn_type"] == DEPOSIT]
        withdrawals = [row for row in rows if row["txn_type"] == WITHDRAW]

        return {
            "total_deposits": sum(int(row["amount"]) for row in deposits),
            "total_withdrawals": sum(int(row["amount"]) for row in withdrawals),
        }

    # -----------------------------------------------------------------

    def summary(self) -> Dict[str, int]:
        """Return summary statistics for the admin dashboard."""

        with self._lock:
            rows = self._read_all()

        successful = [row for row in rows if row["status"] == "SUCCESS"]
        failed = [row for row in rows if row["status"] == "FAILED"]

        deposits = [row for row in successful if row["txn_type"] == DEPOSIT]
        withdrawals = [row for row in successful if row["txn_type"] == WITHDRAW]

        today = datetime.now().strftime("%Y-%m-%d")
        todays_transactions = [
            row for row in rows if row["timestamp"].startswith(today)
        ]

        return {
            "total_transactions": len(rows),
            "successful": len(successful),
            "failed": len(failed),
            "todays_transactions": len(todays_transactions),
            "total_deposits": len(deposits),
            "total_withdrawals": len(withdrawals),
            "total_cash_deposited": sum(int(row["amount"]) for row in deposits),
            "total_cash_withdrawn": sum(int(row["amount"]) for row in withdrawals),
            # Kept for backwards compatibility with anything expecting the
            # old key name.
            "total_withdrawn": sum(int(row["amount"]) for row in withdrawals),
        }

    # -----------------------------------------------------------------

    def clear(self) -> None:
        """Clear all transaction history."""

        with self._lock:
            with open(
                self.path,
                "w",
                newline="",
                encoding="utf-8",
            ) as file:
                writer = csv.DictWriter(
                    file,
                    fieldnames=self.FIELDS,
                )
                writer.writeheader()

        log.info("Transaction history cleared.")


# ---------------------------------------------------------------------
# Receipt formatting
# ---------------------------------------------------------------------

RECEIPT_WIDTH = 42


def _mask_card(card_number: str) -> str:
    """Mask all but the last 4 digits of a card number."""
    digits_only = card_number.replace("-", "")
    last_four = digits_only[-4:] if len(digits_only) >= 4 else digits_only
    return f"XXXX-XXXX-XXXX-{last_four}"


def format_receipt(row: Dict[str, str]) -> str:
    """
    Render a plain-text ATM receipt for a transaction row (as returned by
    TransactionHistory.recent()/find()/by_card(), or asdict(Transaction)).

    Used by both the CLI (printed to the terminal) and the Flask app
    (displayed inside a <pre> block after a successful transaction).
    """
    line = "-" * RECEIPT_WIDTH
    lines = [
        line,
        "ATM SIMULATION SYSTEM".center(RECEIPT_WIDTH),
        "TRANSACTION RECEIPT".center(RECEIPT_WIDTH),
        line,
        f"Txn ID       : {row['txn_id']}",
        f"Date & Time  : {row['timestamp']}",
        f"Card Number  : {_mask_card(row['card_number'])}",
        f"Holder Name  : {row['holder']}",
        f"Bank         : {row['bank']}",
        f"Type         : {row['txn_type']}",
        f"Amount       : Rs. {row['amount']}",
        f"Balance      : Rs. {row['balance_after']}",
        f"Status       : {row['status']}",
        line,
        "Thank you for banking with us!".center(RECEIPT_WIDTH),
        line,
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------
# Singleton Instance
# ---------------------------------------------------------------------

HISTORY = TransactionHistory()
