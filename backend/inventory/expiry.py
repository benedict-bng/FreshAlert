"""Pure expiry logic with no Django dependencies, so it is easy to test and explain.

Days Remaining = Expiry Date - Today's Date

    < 0                  -> expired
    == 0                 -> today (expires today)
    1 .. warning_days    -> soon  (expiring soon)
    > warning_days       -> safe
"""

EXPIRED = "expired"
TODAY = "today"
SOON = "soon"
SAFE = "safe"

AT_RISK_STATUSES = (EXPIRED, TODAY, SOON)

DEFAULT_WARNING_DAYS = 7


def days_remaining(expiry_date, today):
    return (expiry_date - today).days


def expiry_status(days, warning_days=DEFAULT_WARNING_DAYS):
    if days < 0:
        return EXPIRED
    if days == 0:
        return TODAY
    if days <= warning_days:
        return SOON
    return SAFE


def is_at_risk(status):
    return status in AT_RISK_STATUSES
