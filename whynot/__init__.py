"""WhyNot: an explainable guess at why a fresh graduate's job application was rejected."""

from .report import Report, diagnose_file, diagnose_text

__all__ = ["Report", "diagnose_file", "diagnose_text"]
