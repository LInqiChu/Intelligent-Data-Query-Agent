"""
端到端评测 — 调用 LLM，仅版本迭代时运行。

默认跳过（避免 CI 消耗 token）:
  pytest tests/e2e/ -m e2e

手动运行:
  python scripts/run_eval.py
"""

import pytest

pytestmark = pytest.mark.e2e


@pytest.mark.skip(reason="端到端评测请使用 scripts/run_eval.py，避免 pytest 默认消耗 LLM token")
class TestE2EEval:
    def test_placeholder(self):
        """端到端评测逻辑在 scripts/run_eval.py 中实现"""
        pass
