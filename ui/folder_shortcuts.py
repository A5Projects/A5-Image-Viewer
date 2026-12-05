from PyQt6.QtCore import QEvent, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QListWidget, QSizePolicy, QStyledItemDelegate, QWidget


class ShortcutDelegate(QStyledItemDelegate):
    def sizeHint(self, option, index):
        return self.parent().gridSize()


class ShrinkableButtonStrip(QWidget):
    resized = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    def minimumSizeHint(self):
        return QSize(0, 0)

    def sizeHint(self):
        return QSize(0, 22)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.resized.emit()


class FolderShortcutList(QListWidget):
    """Compact text cells, always two columns, with optional pinned rows."""

    preferred_height_changed = pyqtSignal()
    MAX_AUTO_ROWS = 6

    def __init__(self, parent=None, pinned=False):
        super().__init__(parent)
        self.pinned = pinned
        self.setProperty("folderShortcuts", True)
        self.setFlow(QListWidget.Flow.LeftToRight)
        self.setWrapping(True)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setMovement(QListWidget.Movement.Static)
        self.setUniformItemSizes(True)
        self.setWordWrap(False)
        self.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.setSpacing(0)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setItemDelegate(ShortcutDelegate(self))
        self._layout_timer = QTimer(self)
        self._layout_timer.setSingleShot(True)
        self._layout_timer.timeout.connect(self.update_cell_geometry)
        self.viewport().installEventFilter(self)
        self.update_cell_geometry()

    def sizeHint(self):
        size = super().sizeHint()
        if hasattr(self, "_preferred_height"):
            size.setHeight(self._preferred_height)
        return size

    def minimumSizeHint(self):
        return QSize(0, self.minimumHeight())

    def update_cell_geometry(self):
        metrics = self.fontMetrics()
        row_height = metrics.height() + 6
        frame = 2 * self.frameWidth()
        self.setMinimumWidth(0)
        content_rows = (self.count() + 1) // 2
        rows = 3 if self.pinned else max(1, min(self.MAX_AUTO_ROWS, content_rows))
        height = rows * row_height + frame
        if self.pinned:
            self.setFixedHeight(height)
        else:
            self.setMinimumHeight(min(rows, 2) * row_height + frame)
            # Decide from the row count before measuring the two columns.
            # Qt's automatic scrollbar can otherwise change the wrap width
            # while QListView is still laying out the previous grid size.
            policy = (Qt.ScrollBarPolicy.ScrollBarAlwaysOn
                      if content_rows * row_height > self.height() - frame
                      else Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            if self.verticalScrollBarPolicy() != policy:
                self.setVerticalScrollBarPolicy(policy)
        # QListView wraps an exact-fit final cell; leave one pixel of slack.
        size = QSize(max(1, (self.viewport().width() - 1) // 2), row_height)
        if self.gridSize() != size:
            self.setGridSize(size)
        if height != getattr(self, "_preferred_height", None):
            self._preferred_height = height
            self.updateGeometry()
            self.preferred_height_changed.emit()

    def eventFilter(self, obj, event):
        if obj is self.viewport() and event.type() == QEvent.Type.Resize:
            self._layout_timer.start(0)
        return super().eventFilter(obj, event)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            if hasattr(self, "_layout_timer"):
                self._layout_timer.start(0)
