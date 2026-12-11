
"""
ThreatLens - Cyber Threat Intelligence

Application entry point for the foundational
intelligence collection and processing pipeline.

Cyber Grad Chronicles
"""

import logging
import sys
import time

from src.collectors.cisa_collector import CollectionError
from src.config_loader import ConfigurationError, load_settings
from src.storage import StorageError
from src.workflow import PipelineError, run_full_pipeline as run_pipeline


logger = logging.getLogger("threatlens")


def configure_logging(settings: dict) -> None:
    """Initialize application logging."""

    logging_settings = settings.get("logging", {})

    if not isinstance(logging_settings, dict):
        raise ConfigurationError(
            "Invalid logging configuration."
        )

    level_name = str(
        logging_settings.get("level", "INFO")
    ).upper()

    allowed_levels = {
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    }

    if level_name not in allowed_levels:
        raise ConfigurationError(
            "Invalid application logging level."
        )

    logging.basicConfig(
        level=getattr(logging, level_name),
        format=(
            "%(asctime)sZ | "
            "%(levelname)s | "
            "%(name)s | "
            "%(message)s"
        ),
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    logging.Formatter.converter = time.gmtime

    # Reduce unnecessary third-party HTTP logging.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def print_banner() -> None:
    """Display application identification."""

    print()
    print("=" * 60)
    print("THREATLENS")
    print("Cyber Threat Intelligence")
    print("Version 0.1.0 | Cyber Grad Chronicles")
    print("=" * 60)
    print()


def print_summary(summary: dict) -> None:
    """Display intelligence collection statistics."""

    print()
    print("=" * 60)
    print("INTELLIGENCE COLLECTION SUMMARY")
    print("=" * 60)

    print(f"Source:             {summary['source']}")
    print(f"Catalog version:    {summary['catalog_version']}")
    print(f"Collected at:       {summary['collected_at']}")
    print(f"Records collected:  {summary['records_collected']:,}")
    print(f"Records normalized: {summary['records_normalized']:,}")
    print(f"Unique records:     {summary['unique_records']:,}")
    print(f"Duplicates removed: {summary['duplicates_removed']:,}")
    print(f"Records reloaded:   {summary['records_reloaded']:,}")

    print(
        "Integrity verified: "
        f"{summary['integrity_verified']}"
    )

    print(
        "Execution time:     "
        f"{summary['duration_seconds']} seconds"
    )

    print(f"Pipeline status:    {summary['status']}")

    print()
    print("GENERATED SNAPSHOTS")
    print("-" * 60)
    print(f"Raw:       {summary['raw_snapshot']}")
    print(f"Processed: {summary['processed_snapshot']}")

    print("=" * 60)
    print()


def main() -> int:
    """Initialize and execute ThreatLens."""

    try:

        settings = load_settings()

        configure_logging(settings)

        print_banner()

        summary = run_pipeline()

        print_summary(summary)

        return 0

    except ConfigurationError:
        logger.error("Application configuration failed.")
        return 1

    except CollectionError:
        logger.error("Intelligence collection failed.")
        return 2

    except StorageError:
        logger.error("Intelligence storage failed.")
        return 3

    except PipelineError:
        logger.error("Pipeline integrity verification failed.")
        return 4

    except KeyboardInterrupt:
        logger.warning("Execution interrupted by user.")
        return 130

    except Exception as exc:
        logger.error(
            "Unexpected application failure: %s",
            type(exc).__name__,
        )
        return 5


if __name__ == "__main__":
    sys.exit(main())
