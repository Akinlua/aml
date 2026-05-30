"""
Provider factory
================
Usage:
    from providers import get_provider
    provider = get_provider()          # reads AML_PROVIDER from .env
    result   = provider.screen_person(...)
    result   = provider.screen_transaction(...)

Set AML_PROVIDER in .env to:
    didit          → uses Didit   (https://docs.didit.me)
    circlescheck   → uses CirclesCheck (https://api.circlescheck.com)
"""

import os
from dotenv import load_dotenv

load_dotenv()


def get_provider():
    """Return the configured compliance provider adapter."""
    name = os.getenv("AML_PROVIDER", "circlescheck").strip().lower()

    if name == "didit":
        from providers.didit import DiditProvider
        return DiditProvider()

    if name == "circlescheck":
        from providers.circlescheck import CirclesCheckProvider
        return CirclesCheckProvider()

    raise ValueError(
        f"Unknown AML_PROVIDER='{name}'. "
        "Valid options: didit | circlescheck"
    )


__all__ = ["get_provider"]
