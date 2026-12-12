"""Analytics must retain metrics for both legacy and ContentPlan reels."""

from datetime import datetime
from types import SimpleNamespace

import pytest

from src.analytics.performance_analyzer import PerformanceAnalyzer
from src.database.models import GeneratedReel, PostMetrics, PublishedPost


@pytest.fixture()
def mixed_posts(db_session, make_reel):
    legacy = make_reel()
    legacy.video.theme = "motivation"
    plan = GeneratedReel(
        output_path="plan.mp4",
        content_plan_id="analytics-plan",
        content_plan_json='{"plan_id": "analytics-plan"}',
        status="published",
    )
    posts = [
        PublishedPost(reel=legacy, caption="Legacy", published_at=datetime.utcnow()),
        PublishedPost(reel=plan, caption="ContentPlan", published_at=datetime.utcnow()),
    ]
    db_session.add_all(posts)
    db_session.flush()
    for post, likes, comments, shares, reach, rate in [
        (posts[0], 10, 2, 1, 100, 0.13),
        (posts[1], 30, 4, 2, 200, 0.18),
    ]:
        db_session.add(PostMetrics(
            post_id=post.id, likes=likes, comments=comments, shares=shares,
            reach=reach, engagement_rate=rate,
        ))
    db_session.commit()
    assert plan.video is None
    return posts


@pytest.fixture()
def analyzer(db_session, mixed_posts):
    analyzer = PerformanceAnalyzer(session=db_session)
    # Isolate the analyzer's expected repository interface; the production
    # repositories currently lack get_all and model (a separate legacy issue).
    analyzer.pub_repo = SimpleNamespace(get_all=lambda: mixed_posts)
    analyzer.metrics_repo = SimpleNamespace(session=db_session, model=PostMetrics)
    return analyzer


def test_theme_analysis_retains_legacy_and_content_plan_metrics(analyzer):

    assert analyzer.analyze_by_theme() == {
        "motivation": {
            "post_count": 1, "avg_likes": 10, "avg_comments": 2,
            "avg_reach": 100, "avg_engagement": 0.13, "total_reach": 100,
        },
        "unknown": {
            "post_count": 1, "avg_likes": 30, "avg_comments": 4,
            "avg_reach": 200, "avg_engagement": 0.18, "total_reach": 200,
        },
    }


def test_top_performers_retains_and_ranks_both_reel_types(analyzer, mixed_posts):
    results = analyzer.find_top_performers()

    assert [result["id"] for result in results] == [mixed_posts[1].id, mixed_posts[0].id]
    assert [result["theme"] for result in results] == ["unknown", "motivation"]
    assert [result["total_engagement"] for result in results] == [36, 13]
    assert [result["avg_engagement_rate"] for result in results] == [0.18, 0.13]
    assert analyzer.find_top_performers(limit=1) == results[:1]
