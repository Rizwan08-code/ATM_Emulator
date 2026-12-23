"""
app.py
======
Flask web front-end for the ATM Simulation System.

This layer purposefully contains no business logic - it only orchestrates
user input, delegates to :mod:`banks` / :mod:`auth`, and renders Jinja
templates.  A per-user session dictionary stores the currently
authenticated card and the active :class:`Bank` instance (serialised
via its ``snapshot`` payload).

Run with::

    cd ATM_Simulation_System-main
    python src/app.py

The server binds to ``0.0.0.0:5000`` by default; override with the
``ATM_PORT`` environment variable if needed.
"""

from __future__ import annotations

import os
import sys
from typing import Optional

# Allow ``python src/app.py`` to import sibling modules cleanly.
sys.path.insert(0, os.path.dirname(__file__))

from flask import (  # noqa: E402
    Flask, flash, redirect, render_template, request, session, url_for,
)

from auth import AUTHENTICATOR, is_admin  # noqa: E402
from banks import BANK_REGISTRY, create_bank, denomination_breakdown  # noqa: E402
from exceptions import (  # noqa: E402
    AccountLockedError, ATMException, AuthenticationError,
    InsufficientBalanceError, InvalidAmountError, MaxLimitExceeded,
)
from logger import get_logger  # noqa: E402
from transaction_history import DEPOSIT, HISTORY, WITHDRAW, Transaction  # noqa: E402

log = get_logger("web")

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)
app.secret_key = os.environ.get("ATM_SECRET_KEY", "atm-internship-secret")

# Concrete bank instances live here, keyed by Flask session id, so that
# a user's withdrawal counters survive across HTTP requests.
_BANK_INSTANCES = {}


# -- Helpers ---------------------------------------------------------------------
def _current_card_number() -> Optional[str]:
    return session.get("card_number")


def _current_bank():
    key = session.get("bank_session_key")
    return _BANK_INSTANCES.get(key)


def _require_login():
    if not _current_card_number():
        return redirect(url_for("login"))
    return None


# -- Routes ----------------------------------------------------------------------
@app.route("/")
def index():
    if _current_card_number():
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        card_number = request.form.get("card_number", "").strip()
        pin = request.form.get("pin", "").strip()
        try:
            card = AUTHENTICATOR.authenticate(card_number, pin)
        except (AuthenticationError, AccountLockedError) as exc:
            flash(str(exc), "error")
            log.warning("Login failed for card %s: %s", card_number, exc)
            return render_template("login.html", cards=AUTHENTICATOR.list_cards())

        session.clear()
        session["card_number"] = card.card_number
        session["holder"] = card.holder
        session["default_bank"] = card.bank_code
        log.info("User %s logged in", card.holder)
        flash(f"Welcome {card.holder}!", "success")
        return redirect(url_for("select_bank"))

    return render_template("login.html", cards=AUTHENTICATOR.list_cards())


@app.route("/logout")
def logout():
    key = session.get("bank_session_key")
    if key and key in _BANK_INSTANCES:
        _BANK_INSTANCES.pop(key, None)
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/select-bank", methods=["GET", "POST"])
def select_bank():
    redirect_response = _require_login()
    if redirect_response:
        return redirect_response

    if request.method == "POST":
        code = request.form.get("bank_code", "").upper().strip()
        try:
            bank = create_bank(code)
        except ValueError as exc:
            flash(str(exc), "error")
            return redirect(url_for("select_bank"))

        session_key = f"{session['card_number']}::{code}"
        _BANK_INSTANCES[session_key] = bank
        session["bank_session_key"] = session_key
        session["bank_code"] = code
        return redirect(url_for("dashboard"))

    return render_template(
        "select_bank.html",
        banks=list(BANK_REGISTRY.keys()),
        default_bank=session.get("default_bank"),
    )


@app.route("/dashboard")
def dashboard():
    redirect_response = _require_login()
    if redirect_response:
        return redirect_response

    bank = _current_bank()
    if not bank:
        return redirect(url_for("select_bank"))

    totals = HISTORY.totals_for_card(session["card_number"])

    return render_template(
        "dashboard.html",
        bank=bank.snapshot(),
        holder=session["holder"],
        card_number=session["card_number"],
        totals=totals,
        recent=HISTORY.recent(limit=5, card_number=session["card_number"]),
    )


def _record_and_redirect(txn_kwargs, status, balance_after, message, category):
    """Shared helper: log a transaction, flash a message, go to dashboard."""
    txn = Transaction.now(
        **txn_kwargs,
        status=status,
        balance_after=str(balance_after),
        message=message,
    )
    HISTORY.record(txn)
    flash(message, category)
    return txn


@app.route("/withdraw", methods=["POST"])
def withdraw():
    redirect_response = _require_login()
    if redirect_response:
        return redirect_response

    bank = _current_bank()
    if not bank:
        flash("Please choose a bank first.", "error")
        return redirect(url_for("select_bank"))

    try:
        amount = int(request.form.get("amount", "").strip())
    except ValueError:
        flash("Amount must be a whole number.", "error")
        return redirect(url_for("dashboard"))

    txn_kwargs = dict(
        card_number=session["card_number"],
        holder=session["holder"],
        bank=bank.name,
        txn_type=WITHDRAW,
        amount=amount,
    )

    try:
        message = bank.withdraw(amount)
        txn = _record_and_redirect(txn_kwargs, "SUCCESS", bank.balance, message, "success")
        return redirect(url_for("receipt", txn_id=txn.txn_id))
    except MaxLimitExceeded as exc:
        _record_and_redirect(txn_kwargs, "FAILED", bank.balance, str(exc), "error")
        flash("Session terminated because a limit was reached.", "error")
        session.pop("bank_session_key", None)
        _BANK_INSTANCES.pop(session.get("bank_session_key", ""), None)
        return redirect(url_for("select_bank"))
    except (InvalidAmountError, InsufficientBalanceError, ATMException) as exc:
        _record_and_redirect(txn_kwargs, "FAILED", bank.balance, str(exc), "error")

    return redirect(url_for("dashboard"))


@app.route("/deposit", methods=["POST"])
def deposit():
    redirect_response = _require_login()
    if redirect_response:
        return redirect_response

    bank = _current_bank()
    if not bank:
        flash("Please choose a bank first.", "error")
        return redirect(url_for("select_bank"))

    try:
        amount = int(request.form.get("amount", "").strip())
    except ValueError:
        flash("Amount must be a whole number.", "error")
        return redirect(url_for("dashboard"))

    txn_kwargs = dict(
        card_number=session["card_number"],
        holder=session["holder"],
        bank=bank.name,
        txn_type=DEPOSIT,
        amount=amount,
    )

    try:
        message = bank.deposit(amount)
        txn = _record_and_redirect(txn_kwargs, "SUCCESS", bank.balance, message, "success")
        return redirect(url_for("receipt", txn_id=txn.txn_id))
    except (InvalidAmountError, ATMException) as exc:
        _record_and_redirect(txn_kwargs, "FAILED", bank.balance, str(exc), "error")

    return redirect(url_for("dashboard"))


@app.route("/balance")
def balance():
    redirect_response = _require_login()
    if redirect_response:
        return redirect_response

    bank = _current_bank()
    if not bank:
        flash("Please choose a bank first.", "error")
        return redirect(url_for("select_bank"))

    return render_template(
        "balance.html",
        bank=bank.snapshot(),
        holder=session["holder"],
        card_number=session["card_number"],
    )


@app.route("/mini-statement")
def mini_statement():
    redirect_response = _require_login()
    if redirect_response:
        return redirect_response

    rows = HISTORY.recent(limit=5, card_number=session["card_number"])
    return render_template("mini_statement.html", rows=rows, holder=session["holder"])


@app.route("/receipt/<txn_id>")
def receipt(txn_id):
    redirect_response = _require_login()
    if redirect_response:
        return redirect_response

    row = HISTORY.find(txn_id, session["card_number"])
    if row is None:
        flash("Receipt not found.", "error")
        return redirect(url_for("dashboard"))

    denominations = None
    if row["txn_type"] == WITHDRAW and row["status"] == "SUCCESS":
        denominations = denomination_breakdown(int(row["amount"]))

    return render_template("receipt.html", row=row, denominations=denominations)


@app.route("/history")
def history():
    redirect_response = _require_login()
    if redirect_response:
        return redirect_response
    rows = HISTORY.by_card(session["card_number"])
    rows.reverse()
    return render_template("history.html", rows=rows, holder=session["holder"])


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST":
        if is_admin(request.form.get("pin", "")):
            session["is_admin"] = True
        else:
            flash("Invalid admin PIN.", "error")
            return render_template("admin_login.html")

    if not session.get("is_admin"):
        return render_template("admin_login.html")

    return render_template(
        "admin.html",
        summary=HISTORY.summary(),
        rows=HISTORY.recent(limit=25),
        cards=AUTHENTICATOR.list_cards(),
    )


# -- Health check for automated tests --------------------------------------------
@app.route("/health")
def health():
    return {"status": "ok", "banks": list(BANK_REGISTRY.keys())}


if __name__ == "__main__":  # pragma: no cover
    port = int(os.environ.get("ATM_PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
