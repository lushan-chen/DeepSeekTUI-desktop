"""
文件名: project_panel.py
模块名: code_whale.ui.project_panel
作者: Code Whale Refactor
版本号: 1.1.0
创建日期: 2026-05-17
修改日期: 2026-05-31
功能描述: 项目浏览面板，提供"打开文件夹"、"刷新文件树"、文件树浏览以及工作区/模型/状态元信息卡片。
         本组件通过 Qt 信号将用户操作传递给上层主窗口。
         v1.1 参照 Hermes Desktop 修复布局稳定性：使用 setFixedWidth 锁定面板宽度，
         所有子控件设置 setMinimumWidth(0) + QSizePolicy.Ignored 阻止 sizeHint 向上传播。
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSizePolicy,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)


def make_meta_block(title: str, value: QLabel) -> QWidget:
    """
    函数名: make_meta_block
    参数:
        title (str): 元信息卡片的标题。
        value (QLabel): 显示具体值的标签，调用方可持有引用以便后续更新文本。
    返回值:
        QWidget: 组装好的元信息卡片控件。
    功能描述: 创建标题+值结构的元信息卡片，用于侧栏底部展示工作区/模型/状态。
    """
    box = QFrame()
    box.setObjectName("MetaBlock")
    layout = QVBoxLayout(box)
    layout.setContentsMargins(10, 8, 10, 8)
    label = QLabel(title)
    label.setObjectName("MetaTitle")
    layout.addWidget(label)
    layout.addWidget(value)
    return box


class ProjectPanel(QWidget):
    """
    类名: ProjectPanel
    功能描述: 左侧项目浏览面板，包含项目标题、打开/刷新按钮、文件树、工作区/模型/状态卡片。
             双击目录节点以展开/收起，由 QTreeWidget 原生处理。
             面板宽度通过 setFixedWidth 锁定，所有子控件 sizeHint 被忽略，
             确保加载项目文件夹后面板宽度不会发生变化。
    属性:
    open_folder_clicked (Signal): "打开文件夹"按钮被点击时发出。
    refresh_clicked (Signal): "刷新"按钮被点击时发出。
    file_open_requested (Signal[str]): 文件节点双击时发出，参数为工作区相对路径。
        file_tree (QTreeWidget): 文件树控件。
        sidebar_cwd / sidebar_model / sidebar_status (QLabel): 元信息卡片中的值标签。
    """

    open_folder_clicked = Signal()
    refresh_clicked = Signal()
    file_open_requested = Signal(str)

    def __init__(self, initial_cwd: str, initial_model: str, parent: QWidget | None = None) -> None:
        """
        函数名: __init__
        参数:
            initial_cwd (str): 初始工作区路径，用于显示。
            initial_model (str): 初始模型名称，用于显示。
            parent (QWidget | None): 父控件。
        返回值: 无
        功能描述: 构造项目浏览面板及其子控件。面板宽度固定为 247px，
                 文件树支持横向滚动，避免因文件名过长导致面板宽度变化。
        """
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(296)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        title = QLabel("Project")
        title.setObjectName("AppTitle")
        layout.addWidget(title)

        open_button = QPushButton("Open Folder")
        open_button.clicked.connect(self.open_folder_clicked.emit)
        refresh_button = QPushButton("Refresh")
        refresh_button.clicked.connect(self.refresh_clicked.emit)
        row = QHBoxLayout()
        row.addWidget(open_button)
        row.addWidget(refresh_button)
        layout.addLayout(row)

        self.file_tree = QTreeWidget()
        self.file_tree.setHeaderHidden(True)
        self.file_tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.file_tree.setTextElideMode(Qt.ElideRight)
        self.file_tree.setMinimumWidth(0)
        self.file_tree.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
        self.file_tree.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.file_tree.header().setStretchLastSection(False)
        self.file_tree.itemDoubleClicked.connect(self._item_double_clicked)
        layout.addWidget(self.file_tree, 1)

        self.sidebar_cwd = QLabel(initial_cwd)
        self.sidebar_cwd.setWordWrap(True)
        self.sidebar_cwd.setMinimumWidth(0)
        self.sidebar_cwd.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.sidebar_model = QLabel(initial_model)
        self.sidebar_model.setWordWrap(True)
        self.sidebar_model.setMinimumWidth(0)
        self.sidebar_model.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.sidebar_status = QLabel("Starting")
        self.sidebar_status.setWordWrap(True)
        self.sidebar_status.setMinimumWidth(0)
        self.sidebar_status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        layout.addWidget(make_meta_block("Workspace", self.sidebar_cwd))
        layout.addWidget(make_meta_block("Model", self.sidebar_model))
        layout.addWidget(make_meta_block("Status", self.sidebar_status))

    def sizeHint(self) -> QSize:
        """
        函数名: sizeHint
        参数: 无
        返回值:
            QSize: 固定尺寸 QSize(296, 0)，阻止 QSplitter 根据内容重分配宽度。
        功能描述: 重写 QWidget.sizeHint()，返回固定宽度以确保三栏布局稳定性。
        """
        return QSize(296, 0)

    def populate(self, root: str, files: list[dict[str, object]]) -> None:
        """
        函数名: populate
        参数:
            root (str): 工作区根路径，会显示在工作区元信息卡片中。
            files (list[dict]): 文件列表，每个元素至少包含 path 字段。
        返回值: 无
        功能描述: 根据后端返回的文件列表填充文件树，并按目录层级建立树形结构。
                 填充完成后自适应列宽，配合横向滚动条显示超长文件名。
        """
        self.sidebar_cwd.setText(root)
        self.file_tree.clear()
        nodes: dict[str, QTreeWidgetItem] = {}
        if not files:
            empty = QTreeWidgetItem(["No files indexed"])
            empty.setDisabled(True)
            self.file_tree.addTopLevelItem(empty)
            return
        for info in files:
            path = str(info.get("path", ""))
            if not path:
                continue
            is_dir = bool(info.get("is_dir", False))
            parts = path.split("/")
            parent = self.file_tree.invisibleRootItem()
            prefix = ""
            for part in parts:
                prefix = f"{prefix}/{part}" if prefix else part
                item = nodes.get(prefix)
                if item is None:
                    item = QTreeWidgetItem([part])
                    item.setData(0, Qt.UserRole, prefix)
                    item.setData(0, Qt.UserRole + 1, True if len(parts) > 1 and prefix != path else is_dir)
                    nodes[prefix] = item
                    parent.addChild(item)
                parent = item
        self.file_tree.expandToDepth(1)

    def set_loading(self) -> None:
        """
        函数名: set_loading
        返回值: 无
        功能描述: 在刷新工作区文件树时显示一个临时加载状态。
        """
        self.file_tree.clear()
        item = QTreeWidgetItem(["Loading files..."])
        item.setDisabled(True)
        self.file_tree.addTopLevelItem(item)

    def update_status(self, cwd: str, model: str, status: str) -> None:
        """
        函数名: update_status
        参数:
            cwd (str): 当前工作区路径。
            model (str): 当前模型名称。
            status (str): 当前状态文本。
        返回值: 无
        功能描述: 同步更新三张元信息卡片上的值。
        """
        self.sidebar_cwd.setText(cwd)
        self.sidebar_model.setText(model)
        self.sidebar_status.setText(status)

    def _item_double_clicked(self, item: QTreeWidgetItem, _column: int) -> None:
        path = str(item.data(0, Qt.UserRole) or "")
        if not path:
            return
        is_dir = bool(item.data(0, Qt.UserRole + 1))
        if is_dir:
            item.setExpanded(not item.isExpanded())
            return
        self.file_open_requested.emit(path)
