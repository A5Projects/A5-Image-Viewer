import os
from PyQt6.QtCore import QSize, Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QListWidget, QPushButton, QHBoxLayout, QFileDialog,
    QLabel, QLineEdit, QMessageBox, QGridLayout, QListWidgetItem, QTabWidget,
)
from utils.file_ops import get_favorite_display_name, get_favorite_folders, get_recent_folders


WINDOWS_INVALID_FILENAME_CHARS = set('<>:"/\\|?*')
WINDOWS_RESERVED_FILENAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{number}" for number in range(1, 10)),
    *(f"LPT{number}" for number in range(1, 10)),
}


class _RenameWorker(QThread):
    def __init__(self, callback, filename, parent):
        super().__init__(parent)
        self.callback = callback
        self.filename = filename
        self.error = ""
        self.cancelled = False

    def run(self):
        try:
            self.error = self.callback(self.filename) or ""
        except InterruptedError:
            self.cancelled = True
        except Exception as error:
            self.error = f"Could not rename the file: {error}"


class RenameDialog(QDialog):
    rename_started = pyqtSignal()
    rename_finished = pyqtSignal(bool)

    def __init__(self, filename, parent=None, rename_callback=None):
        super().__init__(parent)
        self.rename_callback = rename_callback
        self.worker = None
        self._cancel_requested = False
        self.original_filename = filename
        self.new_filename = filename
        basename, extension = os.path.splitext(filename)

        self.setWindowTitle("Rename")
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)
        fields = QGridLayout()
        fields.setColumnStretch(0, 1)

        fields.addWidget(QLabel("Name:"), 0, 0)
        fields.addWidget(QLabel("Extension:"), 0, 1)

        self.name_edit = QLineEdit(basename)
        self.extension_edit = QLineEdit(extension.lstrip("."))
        self.extension_edit.setMaximumWidth(110)
        fields.addWidget(self.name_edit, 1, 0)
        fields.addWidget(self.extension_edit, 1, 1)
        layout.addLayout(fields)

        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setProperty("error", True)
        self.error_label.hide()
        layout.addWidget(self.error_label)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.rename_button = QPushButton("&Rename")
        self.rename_button.setDefault(True)
        self.rename_button.clicked.connect(self.accept_rename)
        self.cancel_button = QPushButton("&Cancel")
        self.cancel_button.clicked.connect(self.reject)
        buttons.addWidget(self.rename_button)
        buttons.addWidget(self.cancel_button)
        layout.addLayout(buttons)

        self.name_edit.selectAll()
        self.name_edit.setFocus()

    def composed_filename(self):
        basename = self.name_edit.text().strip()
        extension = self.extension_edit.text().strip().lstrip(".")
        return f"{basename}.{extension}" if extension else basename

    @staticmethod
    def filename_error(filename):
        if not filename:
            return "The filename cannot be empty."
        if filename.endswith((" ", ".")):
            return "Windows filenames cannot end with a space or period."
        if any(
            character in WINDOWS_INVALID_FILENAME_CHARS or ord(character) < 32
            for character in filename
        ):
            return "The filename contains a character Windows does not allow."
        basename = filename.split(".", 1)[0].upper()
        if basename in WINDOWS_RESERVED_FILENAMES:
            return f"{basename} is a reserved Windows filename."
        return ""

    def accept_rename(self):
        if self.worker is not None:
            return
        filename = self.composed_filename()
        error = self.filename_error(filename)
        if error:
            QMessageBox.warning(self, "Rename", error)
            return
        if self.rename_callback is not None:
            self._cancel_requested = False
            self.set_rename_busy(True)
            self.error_label.hide()
            self.worker = _RenameWorker(self.rename_callback, filename, self)
            self.worker.finished.connect(self.finish_rename)
            self.rename_started.emit()
            self.worker.start()
            return
        self.new_filename = filename
        self.accept()

    def set_rename_busy(self, busy):
        self.name_edit.setEnabled(not busy)
        self.extension_edit.setEnabled(not busy)
        self.rename_button.setEnabled(not busy)
        self.rename_button.setText("Renaming…" if busy else "&Rename")
        self.cancel_button.setEnabled(True)

    def finish_rename(self):
        worker, self.worker = self.worker, None
        self.set_rename_busy(False)
        succeeded = not worker.error and not worker.cancelled
        self.rename_finished.emit(succeeded)
        worker.deleteLater()
        # A completed filesystem rename wins a simultaneous Cancel request.
        # The caller must still update its paths to match the actual file.
        if succeeded:
            self.new_filename = worker.filename
            self.accept()
        elif self._cancel_requested or worker.cancelled:
            super().reject()
        else:
            self.error_label.setText(worker.error)
            self.error_label.show()
            self.adjustSize()
            self.name_edit.setFocus()
            self.name_edit.selectAll()

    def reject(self):
        if self.worker is not None:
            self._cancel_requested = True
            self.worker.requestInterruption()
            self.cancel_button.setEnabled(False)
            self.rename_button.setText("Cancelling…")
            return
        super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            self.reject()
            event.ignore()
            return
        super().closeEvent(event)

class CopyMoveDialog(QDialog):
    _session_size = None

    def __init__(self, parent=None, is_move=False):
        super().__init__(parent)
        self.is_move = is_move
        self.selected_folder = None
        self.base_folder = ""
        self.setWindowTitle("Move To..." if is_move else "Copy To...")
        self.setSizeGripEnabled(True)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Destination:"))
        destination_layout = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("Destination folder")
        self.path_edit.textChanged.connect(self.path_edit.setToolTip)
        self.path_edit.returnPressed.connect(self.accept_action)
        destination_layout.addWidget(self.path_edit, 1)
        browse_btn = QPushButton("Browse...")
        browse_btn.setAutoDefault(False)
        browse_btn.clicked.connect(self.browse_folder)
        destination_layout.addWidget(browse_btn)
        layout.addLayout(destination_layout)

        self.tabs = QTabWidget()
        self.list_widget = self.add_folder_tab("Recent Folders", get_recent_folders())
        self.favorites_list = self.add_folder_tab("Favorites", get_favorite_folders(), favorites=True)
        layout.addWidget(self.tabs, 1)
        if self.list_widget.count():
            self.list_widget.setCurrentRow(0)

        btn_layout = QHBoxLayout()
        action_btn = QPushButton("Move" if is_move else "Copy")
        action_btn.setDefault(True)
        action_btn.clicked.connect(self.accept_action)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addStretch()
        btn_layout.addWidget(action_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

        screen = parent.screen() if parent is not None else self.screen()
        available = screen.availableGeometry().size() - QSize(24, 56)
        self.resize((CopyMoveDialog._session_size or QSize(800, 440)).boundedTo(available))
        self.path_edit.setFocus()

    def add_folder_tab(self, label, folders, *, favorites=False):
        folder_list = QListWidget()
        folder_list.setHorizontalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        folder_list.setTextElideMode(Qt.TextElideMode.ElideNone)
        for folder in folders:
            alias = get_favorite_display_name(folder) if favorites else ""
            item = QListWidgetItem(f"{alias}  —  {folder}" if alias else folder, folder_list)
            item.setData(Qt.ItemDataRole.UserRole, folder)
            item.setToolTip(folder)
        folder_list.currentItemChanged.connect(self.select_folder)
        folder_list.itemClicked.connect(self.select_folder)
        folder_list.itemDoubleClicked.connect(self.accept_folder)
        self.tabs.addTab(folder_list, label)
        return folder_list

    def browse_folder(self):
        start_folder = self.current_folder_text()
        folder = QFileDialog.getExistingDirectory(self, "Select Directory", start_folder)
        if folder:
            self.path_edit.setText(folder)
            
    def accept_action(self):
        folder = self.resolved_folder_text()
        if not folder:
            self.reject()
            return
        self.selected_folder = folder
        self.accept()

    def select_folder(self, item, previous=None):
        if item is not None:
            self.base_folder = item.data(Qt.ItemDataRole.UserRole)
            self.path_edit.setText(self.base_folder)

    def accept_folder(self, item):
        self.select_folder(item)
        self.accept_action()

    def current_folder_text(self):
        return self.path_edit.text().strip() or self.base_folder

    def resolved_folder_text(self):
        text = os.path.expandvars(os.path.expanduser(self.current_folder_text()))
        if not text:
            return ""

        base_folder = self.base_folder or os.getcwd()
        drive, _ = os.path.splitdrive(text)
        if text[:1] in ("\\", "/") and not text.startswith(("\\\\", "//")) and not drive:
            return os.path.normpath(base_folder + text)

        if os.path.isabs(text):
            return os.path.normpath(text)

        return os.path.normpath(os.path.join(base_folder, text))

    def done(self, result):
        CopyMoveDialog._session_size = self.size()
        super().done(result)
