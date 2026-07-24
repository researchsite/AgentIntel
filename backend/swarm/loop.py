"""Self-evolution loop — runs the swarm continuously, improving each iteration."""
import asyncio
import time
import json
import os
from typing import Callable, Optional
from sponsors.actian import get_actian
from sponsors.guild import get_monitor
from config import EVOLUTION_INTERVAL_SECONDS, MAX_ITERATIONS

LEARNINGS_PATH = "./data/learnings.json"


class EvolutionLoop:
    """
    Runs the swarm in a continuous loop.
    After each iteration, it:
    1. Scores the quality of recommendations
    2. Extracts learnings (what made this iteration better/worse)
    3. Injects learnings into the next iteration's context
    4. Tracks improvement over time
    """

    def __init__(self, query: str, on_step: Optional[Callable] = None):
        self.query = query
        self.on_step = on_step
        self.iteration = 0
        self.quality_scores: list[float] = []
        self.learnings: list[str] = []
        self._running = False
        self._current_result: Optional[dict] = None
        os.makedirs("./data", exist_ok=True)
        self._load_learnings()

    def _load_learnings(self):
        if os.path.exists(LEARNINGS_PATH):
            with open(LEARNINGS_PATH, "r") as f:
                data = json.load(f)
            self.learnings = data.get("learnings", [])
            self.quality_scores = data.get("quality_scores", [])
            self.iteration = data.get("iteration", 0)

    def _save_learnings(self):
        with open(LEARNINGS_PATH, "w") as f:
            json.dump({
                "learnings": self.learnings[-20:],
                "quality_scores": self.quality_scores[-20:],
                "iteration": self.iteration,
            }, f, indent=2)

    def _score_quality(self, result: dict) -> float:
        """Score this iteration's output quality (0-10)."""
        score = 0.0
        recs = result.get("recommendations", [])
        gaps = result.get("gaps", [])
        geo = result.get("avg_geo_score", 0)

        # More recommendations = more thorough
        score += min(len(recs) * 0.8, 4.0)
        # More gaps found = more thorough analysis
        score += min(len(gaps) * 0.3, 2.0)
        # Better GEO scores tracked = better understanding
        score += min(geo * 0.3, 2.0)
        # Executive summary = coherent synthesis
        if result.get("executive_summary") and len(result["executive_summary"]) > 50:
            score += 1.0
        # Quick wins = actionable
        score += min(len(result.get("quick_wins", [])) * 0.5, 1.0)

        return round(min(score, 10.0), 1)

    def _extract_learnings(self, result: dict, quality: float, prev_quality: float) -> list[str]:
        """Extract learnings to improve the next iteration."""
        new_learnings = []
        recs = result.get("recommendations", [])
        gaps = result.get("gaps", [])

        if quality > prev_quality:
            new_learnings.append(
                f"Iteration {self.iteration}: quality improved to {quality}/10 (+{round(quality - prev_quality, 1)})"
            )

        # Learn which gap types appear most
        gap_types = {}
        for g in gaps:
            t = g.get("type", "unknown")
            gap_types[t] = gap_types.get(t, 0) + 1
        if gap_types:
            top_gap = max(gap_types, key=gap_types.get)
            new_learnings.append(f"Most common gap type: {top_gap} ({gap_types[top_gap]} instances)")

        # Learn from recommendations
        high_impact = [r for r in recs if r.get("impact") in ("high", "critical")]
        if high_impact:
            new_learnings.append(
                f"Top recommendation: '{high_impact[0].get('title', '')}' "
                f"({high_impact[0].get('improvement', '')} expected improvement)"
            )

        # Learn from GEO scores
        avg_geo = result.get("avg_geo_score", 0)
        if avg_geo < 6:
            new_learnings.append(f"GEO score is low ({avg_geo}/10) — focus on directness and FAQ coverage")
        elif avg_geo >= 8:
            new_learnings.append(f"GEO score is strong ({avg_geo}/10) — shift focus to content depth")

        return new_learnings

    async def run_once(self) -> dict:
        """Run one complete swarm iteration."""
        from swarm.orchestrator import SwarmOrchestrator

        self.iteration += 1
        orch = SwarmOrchestrator(on_step=self.on_step)
        result = orch.run(
            query=self.query,
            learnings=self.learnings[-8:],
            iteration=self.iteration,
        )

        quality = self._score_quality(result)
        prev_quality = self.quality_scores[-1] if self.quality_scores else 0.0
        delta = quality - prev_quality

        new_learnings = self._extract_learnings(result, quality, prev_quality)
        self.learnings.extend(new_learnings)
        self.quality_scores.append(quality)

        actian = get_actian()
        guild = get_monitor()

        actian.store_result(
            session_id=result.get("session_id", str(self.iteration)),
            iteration=self.iteration,
            query=self.query,
            result=result,
            quality_score=quality,
        )
        guild.complete_run(
            result_summary={
                "recommendations_count": len(result.get("recommendations", [])),
                "gaps_found": len(result.get("gaps", [])),
                "avg_geo_score": result.get("avg_geo_score", 0),
            },
            quality_score=quality,
        )

        result["evolution"] = {
            "quality_score": quality,
            "delta": f"+{round(delta, 1)}" if delta >= 0 else str(round(delta, 1)),
            "learnings_applied": len(self.learnings) - len(new_learnings),
            "next_focus": new_learnings[-1] if new_learnings else "continue refinement",
            "history": self.quality_scores[-5:],
        }

        self._current_result = result
        self._save_learnings()
        return result

    async def run_forever(self):
        """Main loop — runs continuously until stopped."""
        self._running = True
        while self._running:
            try:
                result = await self.run_once()
                iteration = result.get("iteration", self.iteration)
                if MAX_ITERATIONS > 0 and iteration >= MAX_ITERATIONS:
                    self._running = False
                    break
                if self._running:
                    await asyncio.sleep(EVOLUTION_INTERVAL_SECONDS)
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[EvolutionLoop] Error in iteration {self.iteration}: {e}")
                await asyncio.sleep(30)

    def stop(self):
        self._running = False

    @property
    def status(self) -> dict:
        return {
            "running": self._running,
            "iteration": self.iteration,
            "quality_scores": self.quality_scores[-10:],
            "learnings_count": len(self.learnings),
            "latest_quality": self.quality_scores[-1] if self.quality_scores else None,
        }

    @property
    def latest_result(self) -> Optional[dict]:
        return self._current_result
