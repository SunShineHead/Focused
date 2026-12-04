"""Temporary probe for the required CI ruleset."""

import sys


def test_required_ci_probe():
    assert sys.version_info >= (3, 12)
