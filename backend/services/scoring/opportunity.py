"""
B Scout — Opportunity Scorer
Transparent, explainable multi-factor opportunity scoring.

Components and weights:
  traffic_component       = traffic_score × 0.25
  saturation_component    = (10 - saturation_score) × 0.20
  anchor_component        = anchor_score × 0.20
  demographics_component  = normalized_population × 0.15
  events_component        = min(events, 5) × 0.4 × 0.10
  competition_gap         = competition_gap_score × 0.10
  
Final score clamped to [0, 10].
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from services.research.base import AnchorResearch, Demographics, LocalEvent, Zone


@dataclass
class OpportunityScore:
    score: float
    components: dict[str, float] = field(default_factory=dict)
    explanations: dict[str, str] = field(default_factory=dict)
    confidence: str = "medium"

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": round(self.score, 2),
            "components": {k: round(v, 3) for k, v in self.components.items()},
            "explanations": self.explanations,
            "confidence": self.confidence,
        }


class OpportunityScorer:
    """Transparent, explainable opportunity scoring system."""

    def calculate(
        self,
        zone: Zone,
        demographics: Demographics,
        anchor_research: AnchorResearch,
        events: list[LocalEvent],
        competitor_data: dict[str, Any] | None = None,
    ) -> OpportunityScore:
        """Calculate a weighted opportunity score for a zone."""

        # 1. Traffic component
        traffic_c = zone.traffic_score * 0.25
        traffic_exp = (
            f"Traffic score {zone.traffic_score:.1f}/10 — "
            f"{'High' if zone.traffic_score >= 7 else 'Moderate' if zone.traffic_score >= 5 else 'Low'} "
            f"foot traffic evidence from {zone.traffic_source}."
        )

        # 2. Saturation component
        saturation_c = (10.0 - zone.saturation_score) * 0.20
        saturation_exp = (
            f"Saturation score {zone.saturation_score:.1f}/10 with {zone.competitor_count} competitors found. "
            f"{'Low competition gap.' if zone.saturation_score >= 7 else 'Moderate competition gap.' if zone.saturation_score >= 4 else 'Strong competition gap — blue ocean opportunity.'}"
        )

        # 3. Anchor component
        anchor_c = anchor_research.anchor_score * 0.20
        top_cats = [k for k, v in anchor_research.categories.items() if len(v.evidence) > 0]
        anchor_exp = (
            f"Anchor score {anchor_research.anchor_score:.1f}/10. "
            f"Demand anchors found: {', '.join(top_cats[:3]) or 'none'} ({anchor_research.confidence} confidence)."
        )

        # 4. Demographics component
        pop = demographics.population or 0
        pop_score = min(10.0, math.log10(max(pop, 1)) / math.log10(10_000_000) * 10) if pop > 0 else 0.0
        demographics_c = pop_score * 0.15
        demographics_exp = (
            f"City population: {pop:,} ({demographics.population_confidence} confidence). "
            f"{'Large metro demand base.' if pop >= 1_000_000 else 'Mid-size market.' if pop >= 200_000 else 'Smaller market — niche focus advised.'}"
        )
        if demographics.student_population:
            demographics_exp += f" Student market: ~{demographics.student_population:,}."

        # 5. Events component
        event_count = len(events)
        events_c = min(event_count, 5) * 0.4 * 0.10
        events_exp = (
            f"{event_count} local event{'s' if event_count != 1 else ''} identified. "
            f"{'Strong seasonal demand spikes expected.' if event_count >= 4 else 'Some seasonal uplift possible.' if event_count >= 2 else 'Limited event-driven demand.'}"
        )

        # 6. Competition gap
        gap_score = max(0.0, 10.0 - zone.saturation_score) if zone.competitor_count > 0 else 5.0
        competition_gap_c = gap_score * 0.10
        gap_exp = (
            f"Competition gap index: {gap_score:.1f}. "
            f"{'Clear market gap available.' if gap_score >= 7 else 'Moderate differentiation required.' if gap_score >= 4 else 'Highly competitive — strong UVP essential.'}"
        )

        raw_score = (
            traffic_c + saturation_c + anchor_c + demographics_c + events_c + competition_gap_c
        )
        final_score = round(max(0.0, min(10.0, raw_score)), 2)

        # Confidence
        data_points = sum([
            1 if zone.traffic_score > 0 else 0,
            1 if demographics.population else 0,
            1 if anchor_research.anchor_score > 0 else 0,
            1 if event_count > 0 else 0,
            1 if zone.competitor_count > 0 else 0,
        ])
        confidence = "high" if data_points >= 4 else ("medium" if data_points >= 2 else "low")

        return OpportunityScore(
            score=final_score,
            components={
                "traffic": traffic_c,
                "saturation": saturation_c,
                "anchor": anchor_c,
                "demographics": demographics_c,
                "events": events_c,
                "competition_gap": competition_gap_c,
            },
            explanations={
                "traffic": traffic_exp,
                "saturation": saturation_exp,
                "anchor": anchor_exp,
                "demographics": demographics_exp,
                "events": events_exp,
                "competition_gap": gap_exp,
            },
            confidence=confidence,
        )

    def explain(self, score: OpportunityScore) -> str:
        """Generate a paragraph explaining the opportunity score."""
        rating = (
            "Exceptional" if score.score >= 8.5 else
            "Strong" if score.score >= 7.0 else
            "Moderate" if score.score >= 5.5 else
            "Below Average" if score.score >= 4.0 else
            "Challenging"
        )
        parts = [
            f"Opportunity Score: {score.score:.1f}/10 ({rating}, {score.confidence} confidence).",
            score.explanations.get("traffic", ""),
            score.explanations.get("saturation", ""),
            score.explanations.get("anchor", ""),
            score.explanations.get("demographics", ""),
            score.explanations.get("events", ""),
        ]
        return " ".join(p for p in parts if p)
