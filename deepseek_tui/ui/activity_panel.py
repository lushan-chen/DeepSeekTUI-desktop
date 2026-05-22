"""
Compatibility wrapper for the activity tab.

The active workbench uses RightPanel, but this name is kept for external imports.
"""

from __future__ import annotations

from deepseek_tui.ui.right_panel import ActivityTab


class ActivityPanel(ActivityTab):
    pass
