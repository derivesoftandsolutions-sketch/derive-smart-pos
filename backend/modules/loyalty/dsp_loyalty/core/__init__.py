"""Loyalty rules. Points are whole numbers; money is whole paise. Nothing here touches the database."""

KINDS = ("earn", "redeem", "earn_cancel", "redeem_cancel", "adjust")


class RuleError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def earned_points(total_paise: int, per_100: int) -> int:
    """Points a bill earns: `per_100` points for every whole 100 rupees... worked out on the paise so 1499 rupees still earns on its 1400 part."""
    if total_paise <= 0 or per_100 <= 0:
        return 0
    return total_paise * per_100 // 10000


def max_redeemable(balance: int, pool_paise: int, value_paise: int, max_bp: int, min_points: int) -> int:
    """The most points that can be used on a bill: not more than the balance, the share of the bill the shop allows, or the bill itself.
    Below the shop's smallest redemption it is 0."""
    if value_paise <= 0 or balance <= 0 or pool_paise <= 0:
        return 0
    by_share = (pool_paise * max_bp // 10000) // value_paise
    n = min(balance, by_share, pool_paise // value_paise)
    return n if n >= max(min_points, 1) else 0


def clean_int(value, what: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not (low <= value <= high):
        raise RuleError("BAD_VALUE", f"{what}: a whole number from {low} to {high}.")
    return value


def clean_note(value) -> str:
    text = " ".join(value.split()) if isinstance(value, str) else ""
    if len(text) < 3 or len(text) > 200:
        raise RuleError("BAD_NOTE", "Write why the points change (3 to 200 characters).")
    return text
