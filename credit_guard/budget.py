"""Stop spending before it goes over a daily or monthly budget."""

from datetime import date


class BudgetExceededError(Exception):
    """Raised when a cost would go over a budget limit."""


class BudgetGuard:
    """Keep track of spending and compare it with two limits (US dollars)."""

    def __init__(self, daily_limit, monthly_limit, today=date.today):
        self.daily_limit = daily_limit
        self.monthly_limit = monthly_limit
        # A function that returns today's date. Tests pass in a fake one.
        self._today = today
        # Spending is kept in memory, so it is lost when the program stops.
        self._daily = {}  # date -> dollars
        self._monthly = {}  # (year, month) -> dollars

    def check(self, cost):
        """Raise BudgetExceededError if this cost does not fit. Records nothing."""
        self._reject_negative(cost)
        self._check_limit("Daily", self.spent_today(), cost, self.daily_limit)
        self._check_limit("Monthly", self.spent_this_month(), cost, self.monthly_limit)

    def record(self, cost):
        """Add a cost that has been spent, even if it goes over a limit."""
        self._reject_negative(cost)
        day = self._today()
        month = (day.year, day.month)
        self._daily[day] = self._daily.get(day, 0) + cost
        self._monthly[month] = self._monthly.get(month, 0) + cost

    def spent_today(self):
        return self._daily.get(self._today(), 0)

    def spent_this_month(self):
        day = self._today()
        return self._monthly.get((day.year, day.month), 0)

    def _reject_negative(self, cost):
        if cost < 0:
            raise ValueError("Cost cannot be negative.")

    def _check_limit(self, name, spent, cost, limit):
        # Computers add decimals slightly wrong (0.1 + 0.2 is a bit over 0.3),
        # so round before comparing.
        if round(spent + cost, 10) > limit:
            raise BudgetExceededError(
                f"{name} budget exceeded: spent ${spent:.6f}, "
                f"this call costs ${cost:.6f}, limit is ${limit:.2f}."
            )
