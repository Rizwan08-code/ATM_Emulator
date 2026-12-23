# ATM Simulation System


A professional Object-Oriented ATM Simulation System built using **Python** and **Flask**. The project demonstrates the four pillars of Object-Oriented Programming while implementing a realistic ATM workflow including PIN authentication, withdrawal limits, transaction history, logging, and an interactive web dashboard.

---

# Features

* Object-Oriented Programming principles:

  * Abstraction
  * Encapsulation
  * Inheritance
  * Polymorphism
* Supports **HDFC Bank** and **AXIS Bank**
* PIN-based authentication with secure password hashing (PBKDF2-HMAC SHA-256)
* Automatic account lock after three incorrect PIN attempts
* Cash withdrawal with validation and bank-wise limits
* Cash deposit (multiples of Rs. 100, no negative/zero amounts)
* Dedicated Balance Enquiry screen
* Mini Statement showing the latest 5 transactions
* Unique Transaction ID for every transaction (e.g. `ATM202607150001`)
* Printable / on-screen transaction receipts
* Cash denomination breakdown for withdrawals (minimum number of notes)
* Persistent transaction history using CSV
* Rotating log files
* Flask web application with Jinja2 templates
* Menu-driven Command Line Interface (CLI)
* Pytest unit testing
* Responsive user interface

---

# Project Structure

```text
ATM_Simulation_System-main/
│
├── src/
│   ├── app.py
│   ├── atm.py
│   ├── auth.py
│   ├── banks.py
│   ├── exceptions.py
│   ├── logger.py
│   └── transaction_history.py
│
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── select_bank.html
│   ├── dashboard.html
│   ├── balance.html
│   ├── mini_statement.html
│   ├── receipt.html
│   ├── history.html
│   ├── admin.html
│   └── admin_login.html
│
├── static/
│   └── style.css
│
├── tests/
│   └── test_atm.py
│
├── logs/
│
├── requirements.txt
└── README.md
```

---

# Technologies Used

* Python 3.10+
* Flask
* HTML5
* CSS3
* Jinja2
* Pytest
* Python Logging
* CSV

---

# Installation

Clone or extract the project.

Create a virtual environment (optional):

```bash
python -m venv .venv
```

### Windows

```cmd
.venv\Scripts\activate
```

### Linux / macOS

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

---

# Running the Web Application

```bash
python src/app.py
```

Open your browser and visit:

```text
http://localhost:5000
```

---

# Running the CLI Version

```bash
python src/atm.py
```

The CLI presents a realistic ATM menu after login:

```text
1. Balance Enquiry
2. Withdraw Cash
3. Deposit Cash
4. Mini Statement
5. Exit
```

---

# Running Tests

```bash
python -m pytest tests/ -v
```

---

# Demo Cards

The system ships with a 50-record demo dataset (25 HDFC + 25 AXIS cards)
so the login screen, dashboard and admin panel behave like a real
multi-customer deployment. All 50 cards are generated automatically at
startup inside `src/auth.py -> PinAuthenticator._seed_demo_cards()`.

Use any demo row below to sign in:

| Card Number         | Holder            | Bank | PIN  |
| -------------------- | ----------------- | ---- | ---- |
| 1111-2222-3333-4444 | Nikhil Rao      | HDFC | 1234 |
| 5555-6666-7777-8888 | Riya Shah         | AXIS | 4321 |
| 9999-0000-1111-2222 | Rahul Patel       | HDFC | 0000 |
| 6468-0791-1186-8779 | Tanvi Joshi       | AXIS | 1542 |
| 0950-8313-3517-0614 | Vikram Amin       | HDFC | 1408 |

> The full card number and holder name (but never the PIN) are also listed
> live on the **/login** page, since the app reads them straight from
> `AUTHENTICATOR.list_cards()`.

---

# Admin Access

Default Admin PIN:

```text
9999
```

You can override it using the environment variable:

```text
ATM_ADMIN_PIN
```

---

# Business Rules

| Bank      | Maximum Transactions | Session Withdrawal Limit |
| --------- | -------------------- | ------------------------ |
| HDFC Bank | 3                    | Rs. 20,000               |
| AXIS Bank | 5                    | Rs. 30,000               |

---

# Transaction IDs & Receipts

Every deposit and withdrawal (successful or failed) is assigned a unique
transaction ID in the format `ATM<YYYYMMDD><4-digit sequence>`, e.g.
`ATM202607150001`. Successful transactions redirect to an on-screen
receipt showing the transaction ID, masked card number, amount, and
resulting balance. Withdrawal receipts also show the cash denomination
breakdown (minimum number of notes). The CLI prints an equivalent
text receipt after every transaction.

---

# Logging

Application logs are stored in:

```text
logs/atm.log
```

Transaction history is stored in:

```text
logs/transactions.csv
```

---

# Future Enhancements

* Fund transfer between accounts
* SQLite / PostgreSQL database support
* QR-based transactions
* UPI integration
* REST API
* Mobile application
* User self-registration

---

# License

This project was developed for educational purposes and may be used for academic learning.
