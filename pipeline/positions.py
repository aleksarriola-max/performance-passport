"""The eight position groups (spec Section 3.3)."""

GROUPS = ["GK", "CB", "FB", "DM", "CM", "AM", "W", "ST"]

GROUP_NAMES = {
    "GK": "goalkeeper",
    "CB": "centre-back",
    "FB": "full-back",
    "DM": "defensive midfielder",
    "CM": "central midfielder",
    "AM": "attacking midfielder",
    "W": "winger",
    "ST": "striker",
}


def main_group(by_group):
    """The group in which the player spent the most minutes."""
    return max(by_group.items(), key=lambda kv: kv[1])[0]
