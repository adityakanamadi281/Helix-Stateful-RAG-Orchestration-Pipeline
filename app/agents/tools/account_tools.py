from datetime import datetime
from dataclasses import dataclass


@dataclass
class BuildSummary:
    build_id: str
    pipeline: str
    status: str
    branch: str
    started_at: datetime
    duration_seconds: int


@dataclass
class AccountStatus:
    user_id: str
    plan_tier: str
    concurrent_builds_used: int
    concurrent_builds_limit: int
    storage_used_gb: float
    storage_limit_gb: float


async def get_recent_builds(user_id: str, limit: int = 5):
    return [
        BuildSummary(
            build_id=f"bld_{i}",
            pipeline="deploy",
            status="failed" if i % 2 == 0 else "passed",
            branch="main",
            started_at=datetime.utcnow(),
            duration_seconds=120,
        )
        for i in range(limit)
    ]


async def get_account_status(user_id: str):
    return AccountStatus(
        user_id=user_id,
        plan_tier="pro",
        concurrent_builds_used=2,
        concurrent_builds_limit=5,
        storage_used_gb=2.5,
        storage_limit_gb=10,
    )

