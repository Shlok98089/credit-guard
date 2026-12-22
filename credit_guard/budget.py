"""Stop spending before it goes over a daily or monthly budget."""

import json
import math
import os
from datetime import date


class BudgetExceededError(Exception):
    """Raised when a cost would go over a budget limit."""


class UserLimitExceededError(BudgetExceededError):
    """Raised when one user would go over their own daily limit."""


class SpendingFileError(Exception):
    """Raised when the spending file exists but cannot be understood."""


class BudgetGuard:
    """Keep track of spending and compare it with two limits (US dollars)."""

    def __init__(
        self,
        daily_limit,
        monthly_limit,
        path=None,
        today=date.today,
        per_user_daily_limit=None,
    ):
        self.daily_limit = daily_limit
        self.monthly_limit = monthly_limit
        self.per_user_daily_limit = per_user_daily_limit  # None means no limit
        # Where to save spending. With no path it is kept in memory only.
        self.path = path
        # A function that returns today's date. Tests pass in a fake one.
        self._today = today
        self._daily = {}  # "2026-01-15" -> dollars
        self._monthly = {}  # "2026-01" -> dollars
        self._extras = []  # log of emergency overrides
        self._users = {}  # "2026-01-15" -> {user name: dollars}
        self._saved = 0  # dollars not spent thanks to cached answers, all time
        self.saved_limits = {}  # limits found in the file, for the report command
        if path is not None:
            self._load()

    def check(self, cost, user=None):
        """Raise BudgetExceededError if this cost does not fit. Records nothing."""
        self._reject_negative(cost)
        self._reject_bad_user(user)
        self._check_limit("Daily", self.spent_today(), cost, self.limit_today())
        self._check_limit("Monthly", self.spent_this_month(), cost, self.monthly_limit)
        if user is not None and self.per_user_daily_limit is not None:
            self._check_limit(
                f"User '{user}' daily",
                self.spent_by_user(user),
                cost,
                self.per_user_daily_limit,
                UserLimitExceededError,
            )

    def record(self, cost, user=None):
        """Add a cost that has been spent, even if it goes over a limit."""
        self._reject_negative(cost)
        self._reject_bad_user(user)
        day, month = self._day_key(), self._month_key()
        self._daily[day] = self._daily.get(day, 0) + cost
        self._monthly[month] = self._monthly.get(month, 0) + cost
        if user is not None:
            users = self._users.setdefault(day, {})
            users[user] = users.get(user, 0) + cost
        if self.path is not None:
            self._save()

    def allow_extra(self, amount, reason):
        """Emergency override: raise the daily limit by amount, for today only.

        The monthly limit does not change.
        """
        if not self._is_amount(amount) or amount == 0:
            raise ValueError("Extra amount must be a number above 0.")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("Please give a reason for the extra budget.")
        self._extras.append(
            {"date": self._day_key(), "amount": amount, "reason": reason.strip()}
        )
        if self.path is not None:
            self._save()

    def record_saving(self, cost):
        """Count a cost that was avoided. It does not use up any budget."""
        self._reject_negative(cost)
        self._saved += cost
        if self.path is not None:
            self._save()

    def total_saved(self):
        return self._saved

    def spent_today(self):
        return self._daily.get(self._day_key(), 0)

    def spent_this_month(self):
        return self._monthly.get(self._month_key(), 0)

    def spent_by_user(self, user):
        """What this user has spent today."""
        return self._users.get(self._day_key(), {}).get(user, 0)

    def _reject_bad_user(self, user):
        if user is not None and (not isinstance(user, str) or not user):
            raise ValueError("User must be a non-empty piece of text.")

    def users_today(self):
        """Return {user: dollars spent today}."""
        return dict(self._users.get(self._day_key(), {}))

    def extra_log(self):
        """Return every emergency override, oldest first."""
        return [dict(entry) for entry in self._extras]

    def limit_today(self):
        """Today's daily limit, including any emergency extra."""
        today = self._day_key()
        extra = sum(e["amount"] for e in self._extras if e["date"] == today)
        return self.daily_limit + extra

    def _day_key(self):
        return self._today().isoformat()  # like "2026-01-15"

    def _month_key(self):
        return self._day_key()[:7]  # like "2026-01"

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as file:
                data = json.load(file)
        except FileNotFoundError:
            return  # first run: nothing spent yet
        except ValueError as error:  # not valid JSON or not readable text
            raise self._broken_file() from error

        # Never guess: starting from 0 would forget money already spent.
        if not isinstance(data, dict):
            raise self._broken_file()
        self._daily = self._read_totals(data.get("daily"))
        self._monthly = self._read_totals(data.get("monthly"))
        # Files saved before overrides existed have no "extras".
        self._extras = self._read_extras(data.get("extras", []))
        saved = data.get("saved", 0)
        if not self._is_amount(saved):
            raise self._broken_file()
        self._saved = saved
        self.saved_limits = self._read_totals(data.get("limits", {}))
        # Files saved before per-user limits existed have no "users".
        users = data.get("users", {})
        if not isinstance(users, dict):
            raise self._broken_file()
        self._users = {day: self._read_totals(names) for day, names in users.items()}

    def _read_extras(self, extras):
        if not isinstance(extras, list):
            raise self._broken_file()
        for entry in extras:
            if not (
                isinstance(entry, dict)
                and isinstance(entry.get("date"), str)
                and isinstance(entry.get("reason"), str)
                and self._is_amount(entry.get("amount"))
            ):
                raise self._broken_file()
        return extras

    def _read_totals(self, totals):
        if not isinstance(totals, dict):
            raise self._broken_file()
        if not all(self._is_amount(value) for value in totals.values()):
            raise self._broken_file()
        return totals

    def _is_amount(self, value):
        return isinstance(value, (int, float)) and math.isfinite(value) and value >= 0

    def _broken_file(self):
        return SpendingFileError(
            f"Spending file '{self.path}' is broken. Fix it, or delete it to "
            "start again from $0 (your spending history will be lost)."
        )

    def _save(self):
        data = {
            "daily": self._daily,
            "monthly": self._monthly,
            "extras": self._extras,
            "users": self._users,
            "saved": self._saved,
            # Kept so "python -m credit_guard report" can show percentages.
            "limits": {
                name: value
                for name, value in (
                    ("daily", self.daily_limit),
                    ("monthly", self.monthly_limit),
                )
                if self._is_amount(value)
            },
        }
        # Write a temporary file first, then swap it in. If the program stops
        # halfway, the old file is still complete.
        temporary = f"{self.path}.tmp"
        with open(temporary, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
        os.replace(temporary, self.path)

    def _reject_negative(self, cost):
        if cost < 0:
            raise ValueError("Cost cannot be negative.")

    def _check_limit(
        self, name, spent, cost, limit, error=BudgetExceededError
    ):
        # Computers add decimals slightly wrong (0.1 + 0.2 is a bit over 0.3),
        # so round before comparing.
        if round(spent + cost, 10) > limit:
            raise error(
                f"{name} budget exceeded: spent ${spent:.6f}, "
                f"this call costs ${cost:.6f}, limit is ${limit:.6f}."
            )
