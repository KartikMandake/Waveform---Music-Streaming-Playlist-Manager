"""Pure, explainable scoring. History ages exponentially with a 14-day half-life."""
import math
from datetime import datetime, timezone


def decay(occurred_at, now, half_life_days=14):
    age = max(0, (now - occurred_at).total_seconds() / 86400)
    return 2 ** (-age / half_life_days)


def mood_fit(valence, energy, target):
    return max(0.0, 1 - math.hypot(valence - target.valence, energy - target.energy) / math.sqrt(2))


def score_track(track, semantic_similarity, target, signals, weights, cold_start=False, popularity=0):
    fit = mood_fit(track.valence, track.energy, target)
    if cold_start:
        breakdown = {"semantic":0.0, "mood":.7 * fit, "affinity":0.0, "novelty":0.0, "popularity":.3 * popularity, "skip_penalty":0.0}
        reason = "A popular pick that fits your mood"
    else:
        affinity = max(0.0, min(1.0, signals.get("affinity", 0)))
        novelty = max(0.0, min(1.0, signals.get("novelty", 1)))
        penalty = max(0.0, min(.4, signals.get("skip_penalty", 0)))
        breakdown = {"semantic":weights["semantic"] * max(0.0,min(1.0,semantic_similarity)), "mood":weights["mood"] * fit, "affinity":weights["affinity"] * affinity, "novelty":weights["novelty"] * novelty, "popularity":0.0, "skip_penalty":penalty}
        reason = "Similar to music you save" if affinity >= .6 else "A fresh sound for you" if novelty > .8 else "Fits your listening mood"
    score = sum(value for key,value in breakdown.items() if key != "skip_penalty") - breakdown["skip_penalty"]
    return {"track_id":str(track.id), "score":score, "score_breakdown":breakdown, "why":reason, "strategy":"cold_start" if cold_start else "personalized"}
