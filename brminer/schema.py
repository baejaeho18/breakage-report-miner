"""Typed records produced by the LLM. Pydantic models double as JSON schemas
for structured outputs, so every LLM answer is validated before it is stored."""
from __future__ import annotations

from typing import List, Literal, Optional

from pydantic import BaseModel, Field

BrokenFeature = Literal[
    "page_load", "login_auth", "video_audio", "checkout_payment", "comments_social",
    "images_media", "navigation_links", "search_forms", "consent_cmp",
    "layout_rendering", "account_settings", "other",
]
CulpritList = Literal[
    "uBO_filters", "EasyList", "EasyPrivacy", "AdGuard", "regional_list",
    "other_list", "unknown",
]
ResourceKind = Literal[
    "first_party_script", "third_party_tracker_script", "third_party_ad_script",
    "third_party_functional_script", "cdn_library", "api_endpoint",
    "cosmetic_element", "other", "unknown",
]
FixType = Literal[
    "exception_filter", "scriptlet", "redirect_or_surrogate",
    "rule_removed_or_narrowed", "cosmetic_exception", "site_fixed_itself",
    "not_fixed", "other",
]
Tri = Literal["yes", "no", "unclear"]


class Evidence(BaseModel):
    field: str = Field(description="Which record field this quote supports")
    quote: str = Field(description="Verbatim substring copied from the thread or patch (max ~200 chars)")


class BreakageRecord(BaseModel):
    """One structured entry of the breakage dataset (mining mode)."""
    site: str = Field(description="Registrable domain of the broken site, e.g. delfi.ee")
    broken_feature: BrokenFeature
    symptom: str = Field(description="One sentence: what the user could not do")
    culprit_list: CulpritList = Field(description="Filter list whose rule caused the breakage")
    culprit_filter: Optional[str] = Field(description="The offending filter rule text if stated, else null")
    culprit_resource: Optional[str] = Field(description="URL or hostname of the blocked resource, else null")
    culprit_resource_kind: ResourceKind
    fix_type: FixType
    fix_filters: List[str] = Field(description="Filter lines added/changed by the fix (from the patch if present)")
    mixed_script: Tri = Field(description="Does the blocked resource serve BOTH site functionality and tracking/ads?")
    mixed_script_rationale: str
    functional_dependency: str = Field(description="How the broken feature depended on the blocked resource")
    evidence: List[Evidence]
    confidence: float = Field(ge=0.0, le=1.0)


class TriagePrediction(BaseModel):
    """Prediction for a NEW report, before maintainers have answered (triage mode)."""
    culprit_list: CulpritList
    culprit_resource: Optional[str] = Field(description="Most likely blocked URL/hostname")
    suspected_filter: Optional[str]
    proposed_fix_filters: List[str] = Field(description="uBO-syntax filters that would likely fix it")
    mixed_script_hypothesis: Tri
    reasoning: str = Field(description="Short chain of evidence, citing past cases as #<issue>")
    cited_cases: List[int] = Field(description="Issue numbers of retrieved past cases actually used")
    next_debug_steps: List[str]
    confidence: float = Field(ge=0.0, le=1.0)


class PatternFinding(BaseModel):
    pattern: str
    issues: List[int]
    research_implication: str


class Synthesis(BaseModel):
    """Cross-record synthesis for the researcher (report mode)."""
    recurring_patterns: List[PatternFinding]
    mixed_script_candidates: List[PatternFinding]
    dataset_gaps: List[str]
