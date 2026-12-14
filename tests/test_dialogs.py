import os
import unittest
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import QApplication, QDialog, QMessageBox
from PyQt6.QtTest import QTest

from ui.dialogs import CopyMoveDialog, RenameDialog
from ui.main_window import MainWindow
from utils import file_ops


class CopyMoveDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(file_ops, "CONFIG_FILE", os.path.join(folder, "config.json")))
        self.enterContext(patch.object(CopyMoveDialog, "_session_size", None))
        self.recent = os.path.join(folder, "Recent")
        self.favorite = os.path.join(folder, "Favorite")
        file_ops.add_recent_folder(self.recent)
        file_ops.add_favorite_folder(self.favorite)
        file_ops.set_favorite_display_name(self.favorite, "My destination")

    def test_selecting_a_favorite_uses_its_path_and_supports_relative_destinations(self):
        dialog = CopyMoveDialog()
        self.addCleanup(dialog.close)
        self.assertEqual(dialog.path_edit.text(), self.recent)
        dialog.path_edit.setText("typed destination")
        dialog.tabs.setCurrentWidget(dialog.favorites_list)
        self.assertEqual(dialog.path_edit.text(), "typed destination")
        item = dialog.favorites_list.item(0)
        self.assertIn("My destination", item.text())
        self.assertEqual(item.toolTip(), self.favorite)

        dialog.favorites_list.setCurrentRow(0)
        self.assertEqual(dialog.path_edit.text(), self.favorite)
        self.assertEqual(dialog.path_edit.toolTip(), self.favorite)
        with patch("ui.dialogs.QFileDialog.getExistingDirectory", return_value="") as browse:
            dialog.browse_folder()
            self.assertEqual(browse.call_args.args[2], self.favorite)
        dialog.path_edit.setText("Subfolder")
        QTest.keyClick(dialog.path_edit, Qt.Key.Key_Return)
        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)
        self.assertEqual(dialog.selected_folder, os.path.join(self.favorite, "Subfolder"))

    def test_double_clicking_favorite_confirms_move_with_the_actual_path(self):
        dialog = CopyMoveDialog(is_move=True)
        self.addCleanup(dialog.close)
        dialog.tabs.setCurrentWidget(dialog.favorites_list)
        item = dialog.favorites_list.item(0)
        dialog.favorites_list.itemDoubleClicked.emit(item)
        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)
        self.assertEqual(dialog.selected_folder, self.favorite)

    def test_resized_dialog_is_remembered_for_copy_and_move_after_close(self):
        dialog = CopyMoveDialog()
        self.addCleanup(dialog.close)
        available = dialog.screen().availableGeometry().size()
        if available.width() >= 700:
            self.assertGreaterEqual(dialog.width(), 650)
        size = QSize(640, 380).boundedTo(available - QSize(40, 66))
        saved_config = file_ops.load_config()
        dialog.resize(size)
        dialog.show()
        self.app.processEvents()
        dialog.close()

        move = CopyMoveDialog(is_move=True)
        self.addCleanup(move.close)
        self.assertEqual(move.size(), size)
        self.assertEqual(file_ops.load_config(), saved_config)


class RenameDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def finish_attempt(self, dialog):
        deadline = time.monotonic() + 3
        while dialog.worker is not None and time.monotonic() < deadline:
            QTest.qWait(10)
        if dialog.worker is not None:
            dialog.reject()
            dialog.worker.wait(2000)
            self.app.processEvents()
            self.fail("Rename did not finish in time")

    def test_splits_basename_and_extension_and_recombines_edits(self):
        dialog = RenameDialog("photo.final.webp")
        self.assertEqual(dialog.name_edit.text(), "photo.final")
        self.assertEqual(dialog.extension_edit.text(), "webp")

        dialog.name_edit.setText("renamed")
        dialog.extension_edit.setText("png")
        dialog.accept_rename()

        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)
        self.assertEqual(dialog.new_filename, "renamed.png")

    def test_extension_accepts_an_optional_leading_period(self):
        dialog = RenameDialog("photo.jpg")
        dialog.extension_edit.setText(".webp")
        dialog.accept_rename()
        self.assertEqual(dialog.new_filename, "photo.webp")

    def test_rejects_windows_invalid_names(self):
        dialog = RenameDialog("photo.jpg")
        dialog.name_edit.setText("bad/name")
        with patch.object(QMessageBox, "warning") as warning:
            dialog.accept_rename()
        warning.assert_called_once()
        self.assertEqual(dialog.result(), QDialog.DialogCode.Rejected)

    def test_collision_keeps_attempted_name_and_allows_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "source.txt")
            existing = os.path.join(folder, "existing.txt")
            for path, content in ((source, "source"), (existing, "keep")):
                with open(path, "w") as file:
                    file.write(content)
            updates = []
            owner = SimpleNamespace(
                current_image_path=source,
                selected_image_paths=lambda: [],
                row_for_path=lambda path: 0,
                update_renamed_thumbnail_item=lambda *args: updates.append(args),
                refocus_fullscreen_if_visible=lambda: None,
                pause_file_access=lambda paths: False,
                resume_file_access=Mock(),
                thumbnail_view=SimpleNamespace(
                    interactive_background_paused=False, file_access_paused=False,
                    set_background_activity_paused=Mock(), set_file_access_paused=Mock(),
                ),
            )

            def run_dialog(dialog):
                dialog.show()
                dialog.name_edit.setText("existing")
                dialog.accept_rename()
                self.finish_attempt(dialog)
                self.assertTrue(dialog.isVisible())
                self.assertIn("already exists", dialog.error_label.text())
                self.assertEqual(dialog.name_edit.text(), "existing")
                self.assertEqual(dialog.extension_edit.text(), "txt")
                self.assertEqual(dialog.name_edit.selectedText(), "existing")
                self.assertTrue(os.path.exists(source))
                dialog.name_edit.setText("corrected")
                dialog.accept_rename()
                self.finish_attempt(dialog)
                return dialog.result()

            parent = QDialog()
            with patch.object(RenameDialog, "exec", run_dialog):
                MainWindow.rename_file(owner, parent_override=parent)
            target = os.path.join(folder, "corrected.txt")
            self.assertEqual(updates, [(0, source, target)])
            self.assertTrue(os.path.exists(target))
            self.assertFalse(os.path.exists(source))
            with open(existing) as file:
                self.assertEqual(file.read(), "keep")
            parent.close()

    def test_failed_rename_can_be_cancelled_without_accepting(self):
        dialog = RenameDialog("photo.png", rename_callback=lambda name: "Name is already in use.")
        dialog.name_edit.setText("attempted")
        dialog.accept_rename()
        self.finish_attempt(dialog)
        dialog.reject()
        self.assertEqual(dialog.result(), QDialog.DialogCode.Rejected)
        self.assertEqual(dialog.new_filename, "photo.png")


if __name__ == "__main__":
    unittest.main()
