# scoring.py — Einsatz-Statistik & Wertung (S bis F) für "Projekt Zugriff"

from dataclasses import dataclass
import config


@dataclass
class MissionReport:
    status: str              # "COMPLETED" | "FAILED" | "ABORTED"
    grade: str               # "S", "A", "B", "C", "D", "F"
    score: int
    restrained: int
    total_suspects: int
    civilians_safe: int
    total_civilians: int
    civilian_shots: int
    shots_fired: int
    shots_hit: int
    accuracy: float
    elapsed_seconds: float
    reason: str


class MissionEvaluator:
    def __init__(self, total_suspects: int, total_civilians: int = 0):
        self.total_suspects = max(1, total_suspects)
        self.total_civilians = total_civilians
        self.shots_fired = 0
        self.shots_hit = 0
        self.excess_shots = 0
        self.civilian_shots = 0
        self.elapsed_seconds = 0.0
        self.status = "ACTIVE"       # "ACTIVE" | "COMPLETED" | "FAILED"
        self.fail_reason = ""
        self._counted_restrained_ids = set()

    def record_shot(self, hit_entity=None):
        if self.status != "ACTIVE":
            return
        self.shots_fired += 1
        if hit_entity is not None:
            self.shots_hit += 1
            suspect = getattr(hit_entity, "suspect_owner", None)
            if suspect is not None and suspect.state in ("surrendered", "restrained"):
                self.excess_shots += 1
            civ = getattr(hit_entity, "civilian_owner", None)
            if civ is not None:
                self.civilian_shots += 1
                if self.civilian_shots >= config.MAX_CIVILIAN_SHOTS_BEFORE_FAIL:
                    self.fail_mission("Zu viele Regelverstöße gegen Zivilisten")

    def tick(self, dt: float, suspects):
        if self.status != "ACTIVE":
            return
        self.elapsed_seconds += max(0.0, dt)

        for s in suspects:
            if s.state == "restrained":
                self._counted_restrained_ids.add(id(s))

        if len(self._counted_restrained_ids) >= len(suspects) and len(suspects) > 0:
            self.status = "COMPLETED"

    def fail_mission(self, reason: str):
        if self.status == "ACTIVE":
            self.status = "FAILED"
            self.fail_reason = reason

    def build_report(self, suspects, civilians=None) -> MissionReport:
        civ_list = civilians or []
        restrained = sum(1 for s in suspects if s.state == "restrained")
        civ_safe = sum(1 for c in civ_list if c.state == "secured" or (c.state != "injured" and c.shots_taken == 0))
        accuracy = (self.shots_hit / self.shots_fired * 100.0) if self.shots_fired > 0 else 100.0

        raw_score = restrained * config.SCORE_PER_ARREST
        raw_score += civ_safe * config.SCORE_PER_CIVILIAN_SAFE
        raw_score += self.shots_hit * config.SCORE_PER_HIT
        misses = max(0, self.shots_fired - self.shots_hit)
        raw_score -= misses * config.PENALTY_MISS_SHOT
        raw_score -= self.excess_shots * config.PENALTY_EXCESS_SHOT_SURRENDERED
        raw_score -= self.civilian_shots * config.PENALTY_CIVILIAN_SHOT

        if self.elapsed_seconds < config.MISSION_PAR_TIME:
            ratio = (config.MISSION_PAR_TIME - self.elapsed_seconds) / config.MISSION_PAR_TIME
            raw_score += int(round(ratio * config.SCORE_TIME_BONUS_MAX))

        score = max(0, int(raw_score))

        if self.status == "FAILED" or restrained < len(suspects):
            grade = "F"
        else:
            grade = "F"
            for letter, threshold in config.GRADE_THRESHOLDS:
                if score >= threshold:
                    grade = letter
                    break
            if self.civilian_shots > 0 and grade == "S":
                grade = "A"

        reason = (
            "Alle Verdächtigen festgenommen"
            if self.status == "COMPLETED"
            else (self.fail_reason or "Einsatz abgebrochen (Kein Respawn)")
        )

        return MissionReport(
            status=self.status if self.status != "ACTIVE" else "ABORTED",
            grade=grade,
            score=score,
            restrained=restrained,
            total_suspects=len(suspects),
            civilians_safe=civ_safe,
            total_civilians=len(civ_list),
            civilian_shots=self.civilian_shots,
            shots_fired=self.shots_fired,
            shots_hit=self.shots_hit,
            accuracy=accuracy,
            elapsed_seconds=self.elapsed_seconds,
            reason=reason,
        )