"""
End-to-end evaluation. Calls the LLM and is meant for version cuts.

Skipped by default so CI does not spend tokens:
  pytest tests/e2e/ -m e2e

Run it by hand:
  python scripts/run_eval.py
"""

import pytest

pytestmark = pytest.mark.e2e


@pytest.mark.skip(reason="Run end-to-end evaluation with scripts/run_eval.py so pytest does not spend LLM tokens by default")
class TestE2EEval:
    def test_placeholder(self):
        """The end-to-end evaluation lives in scripts/run_eval.py."""
        pass
