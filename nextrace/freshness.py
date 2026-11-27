"""Event-time ageing without deleting or relabelling historical source records."""
from dataclasses import dataclass, field
from datetime import datetime
from math import isfinite

@dataclass(frozen=True)
class FreshnessPolicy:
    max_age_days: dict = field(default_factory=lambda: {
        'tender':45,'project':180,'hiring':60,'import_export':120,'news':90,'website_update':90})
    half_life_days: dict = field(default_factory=lambda: {'tender':21,'project':90})
    confirmation_ttl_days: float = 90
    default_max_age_days: float = 90
    default_half_life_days: float = 60

    def __post_init__(self):
        values=[*self.max_age_days.values(),*self.half_life_days.values(),self.confirmation_ttl_days,
                self.default_max_age_days,self.default_half_life_days]
        if any(not isfinite(float(value)) or float(value)<=0 for value in values):
            raise ValueError('Age limits and half-lives must be finite positive days')

DEFAULT_POLICY=FreshnessPolicy()

def utc(value):
    parsed=datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset().total_seconds()!=0:
        raise ValueError('Use timezone-aware UTC ISO 8601 timestamps')
    return parsed

def signal_state(signal, source, as_of, policy=None):
    policy=policy or DEFAULT_POLICY
    cutoff=utc(as_of)
    age=(cutoff-utc(signal.published_at)).total_seconds()/86400
    confirmation_age=max(0,(cutoff-utc(signal.last_seen)).total_seconds()/86400)
    status=signal.status
    if age<0 or utc(signal.discovered_at)>cutoff:
        status='not_yet_observed'
    elif getattr(signal,'project_status','unknown') in ('completed','withdrawn','cancelled','awarded'):
        status='completed'
    elif signal.status=='expired' or (signal.expires_at and cutoff>=utc(signal.expires_at)):
        status='expired'
    elif age>=policy.max_age_days.get(signal.signal_type,policy.default_max_age_days):
        status='expired'
    elif confirmation_age>=policy.confirmation_ttl_days:
        status='stale'
    half_life=policy.half_life_days.get(signal.signal_type,policy.default_half_life_days)
    reliability=source.reliability*{'available':1,'unreachable':.5,'retired':.2}[source.status]
    weight=signal.confidence*signal.relevance*reliability*(.5**(max(0,age)/half_life))*(.5**(confirmation_age/policy.confirmation_ttl_days))
    return dict(effective_status=status,age_days=round(max(0,age),2),
        days_since_confirmation=round(confirmation_age,2),source_status=source.status,
        effective_weight=round(weight,6) if status in ('active','conflicting') else 0,
        eligible=status=='active')
