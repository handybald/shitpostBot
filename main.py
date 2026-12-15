#!/usr/bin/env python3
"""
ShitPostBot Main Entry Point

Autonomous Instagram content generation and publishing bot.
Controlled via Telegram, powered by AI and smart content selection.

Usage:
    python3 main.py                                                          # Start with Telegram bot
    python3 main.py --generate 10                                            # Generate 10 reels manually
    python3 main.py --analytics                                              # Show analytics report
    python3 main.py --render-local --plans plans/*.json --manifest m.json    # Render local plans (resumable)
    python3 main.py --render-local --plans plans/*.json --regenerate-assets  # Force regeneration of mflux assets
    python3 main.py --render-local --count 3 --theme sigma_mindset           # Plan with Gemini and render locally
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

# Load environment variables first, before anything else
from dotenv import load_dotenv
load_dotenv()

from src.utils.logger import get_logger
from src.utils.config_loader import get_config_instance
from src.utils.paths import ensure_runtime_dirs

logger = get_logger(__name__)


def setup_database():
    """Initialize database."""
    from src.database import get_engine

    logger.info("Setting up database...")
    try:
        engine = get_engine()
        logger.info("✅ Database ready")
        return engine
    except Exception as e:
        logger.error(f"❌ Database setup failed: {e}")
        sys.exit(1)


async def run_bot():
    """Run Telegram bot with orchestrator."""
    from src.controllers import BotOrchestrator, TelegramBot

    logger.info("Starting ShitPostBot...")

    # Setup
    setup_database()

    # Create instances
    telegram_bot = TelegramBot()
    orchestrator = BotOrchestrator(telegram_bot=telegram_bot)
    telegram_bot.orchestrator = orchestrator

    # Start
    logger.info("🚀 Starting bot...")
    try:
        await orchestrator.start()
    except KeyboardInterrupt:
        logger.info("Shutdown requested")
        await orchestrator.stop()


async def generate_content(count: int):
    """Generate content manually."""
    from src.controllers import BotOrchestrator

    logger.info(f"Generating {count} reels...")

    setup_database()

    orchestrator = BotOrchestrator()
    await orchestrator.start(blocking=False)
    results = await orchestrator.generate_content(count=count)

    print(f"\n✅ Generated {len(results)} reels:")
    for result in results:
        print(f"  • Reel #{result['id']}: {result['output_path']}")

    await orchestrator.stop()


async def show_analytics(days: int):
    """Show analytics report."""
    from src.analytics import PerformanceAnalyzer
    from src.database import get_session

    logger.info(f"Showing analytics for last {days} days...")

    setup_database()

    session = get_session()
    analyzer = PerformanceAnalyzer(session)

    report = analyzer.get_summary_report(days=days)
    print(f"\n{report}")

    session.close()


def main(argv: list[str] | None = None) -> None:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="ShitPostBot - Autonomous Instagram content generation"
    )

    parser.add_argument(
        "--generate",
        type=int,
        metavar="COUNT",
        help="Generate N reels and exit"
    )

    parser.add_argument(
        "--analytics",
        action="store_true",
        help="Show analytics report for last 7 days"
    )

    parser.add_argument(
        "--analytics-days",
        type=int,
        default=7,
        metavar="DAYS",
        help="Days to include in analytics (default: 7)"
    )

    parser.add_argument(
        "--version",
        action="store_true",
        help="Show version and exit"
    )

    parser.add_argument(
        "--render-local",
        action="store_true",
        help="Render local hard-quality-gated MP4 reels without Telegram, S3, Instagram, SQLite, or APScheduler"
    )

    parser.add_argument(
        "--count",
        type=int,
        metavar="N",
        help="Number of plans to generate and render locally (requires --render-local)"
    )

    parser.add_argument(
        "--theme",
        metavar="THEME",
        help="Content theme for --render-local --count mode"
    )

    parser.add_argument(
        "--language",
        choices=["en", "tr"],
        default=None,
        help="Content language for --render-local --count mode (default: en)"
    )

    parser.add_argument(
        "--plans",
        nargs="+",
        metavar="PATH",
        help="Plan JSON file paths or glob patterns to render (requires --render-local)"
    )

    parser.add_argument(
        "--manifest",
        metavar="PATH",
        help="Path to resumable batch manifest JSON (requires --render-local)"
    )

    parser.add_argument(
        "--asset-provider",
        metavar="NAME",
        help="Override asset provider for all scenes in --render-local mode (e.g. fake, local, mflux)"
    )

    parser.add_argument(
        "--regenerate-assets",
        action="store_true",
        help="Force regeneration of generated scene assets instead of reusing cached ones (requires --render-local)"
    )

    parser.add_argument("--allow-paid-video", action="store_true",
                        help="Allow paid cloud ai_video API calls subject to per-video cost cap (requires --render-local)")
    args = parser.parse_args(argv)

    # Validate --render-local flag combinations before any side effects
    local_only_flags = (
        args.count is not None
        or args.plans is not None
        or args.manifest is not None
        or args.asset_provider is not None
        or args.theme is not None
        or args.language is not None
        or args.regenerate_assets
        or args.allow_paid_video
    )
    if args.render_local:
        if args.generate is not None or args.analytics:
            parser.error("--render-local cannot be combined with --generate or --analytics")
        if (args.count is None) == (args.plans is None):
            parser.error("--render-local requires exactly one of --count or --plans")
        if args.count is not None and args.count < 1:
            parser.error("--count must be >= 1")
        if args.plans is not None and (args.theme is not None or args.language is not None):
            parser.error("--theme and --language can only be used with --count")
    elif local_only_flags:
        parser.error(
            "--count, --plans, --manifest, --asset-provider, --theme, --language, "
            "--regenerate-assets and --allow-paid-video require --render-local"
        )

    # Check version
    if args.version:
        print("ShitPostBot v1.0")
        print("Autonomous Instagram Content Generation & Publishing")
        sys.exit(0)

    # Isolated --render-local path: no DB, Telegram, S3, Instagram, or APScheduler
    if args.render_local:
        try:
            config = get_config_instance()
        except Exception as e:
            logger.error(f"Configuration error: {e}")
            sys.exit(1)

        try:
            ensure_runtime_dirs(config)
        except OSError as e:
            logger.error(f"Runtime directory setup failed: {e}")
            sys.exit(1)

        from src.rendering.local_runner import run_render_local

        try:
            exit_code = run_render_local(
                plan_paths=[Path(p) for p in args.plans] if args.plans is not None else None,
                count=args.count,
                theme=args.theme,
                language=args.language or "en",
                manifest_path=Path(args.manifest) if args.manifest is not None else None,
                asset_provider=args.asset_provider,
                regenerate_assets=args.regenerate_assets,
                allow_paid_video=args.allow_paid_video,
                config=config,
            )
        except KeyboardInterrupt:
            logger.info("Shutdown requested by user")
            sys.exit(130)
        sys.exit(exit_code)

    # Verify configuration
    try:
        config = get_config_instance()
        logger.info(f"Configuration loaded: {config.get('llm.provider')} LLM, "
                   f"Instagram API v{config.get('instagram.api_version')}")
    except Exception as e:
        logger.error(f"Configuration error: {e}")
        sys.exit(1)

    try:
        ensure_runtime_dirs(config)
    except OSError as e:
        logger.error(f"Runtime directory setup failed: {e}")
        sys.exit(1)

    try:
        # Run requested operation
        if args.generate:
            asyncio.run(generate_content(args.generate))
        elif args.analytics:
            asyncio.run(show_analytics(args.analytics_days))
        else:
            # Default: run bot - use manual loop to avoid asyncio.run() closing issues
            if sys.platform == 'win32':
                asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            try:
                loop.run_until_complete(run_bot())
            except KeyboardInterrupt:
                logger.info("Keyboard interrupt received")
            finally:
                # Don't close the loop - let it finish properly
                pass

    except KeyboardInterrupt:
        logger.info("Shutdown requested by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
