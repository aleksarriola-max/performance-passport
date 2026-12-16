"""The per player-match counts every source adapter must fill (spec Section 3.5)."""

COUNT_FIELDS = [
    "passes", "passes_completed", "progressive_passes", "final_third_passes",
    "penalty_area_passes", "key_passes", "assists", "xa", "sca",
    "carries", "progressive_carries", "final_third_carries", "penalty_area_carries",
    "dribbles", "dribbles_completed",
    "tackles", "tackles_won", "interceptions", "blocks", "clearances", "recoveries",
    "ground_duels_won", "ground_duels_lost", "aerials_won", "aerials_lost",
    "dribbled_past", "decisive_def",
    "shots", "shots_on_target", "np_xg", "goals", "np_goals", "pen_goals", "own_goals",
    # penalty shoot-outs (informational: never part of the score)
    "so_taken", "so_scored", "so_faced", "so_saved",
    "fouls_committed", "fouls_won", "yellow", "red", "errors",
    # goalkeeper
    "gk_on_target_faced", "gk_saves", "gk_goals_conceded_on_target", "gk_xg_on_target_faced",
    "gk_long_passes", "gk_long_completed", "gk_claims", "gk_sweeper",
]


def _new():
    return {k: 0.0 for k in COUNT_FIELDS}
