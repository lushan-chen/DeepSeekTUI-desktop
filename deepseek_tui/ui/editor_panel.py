"""
Compatibility wrapper for the editor tab.

The active workbench uses RightPanel, but this name is kept for external imports.
It exposes only the preview-first editing path.
"""

from __future__ import annotations

from deepseek_tui.ui.right_panel import EditorTab


class EditorPanel(EditorTab):
    pass
