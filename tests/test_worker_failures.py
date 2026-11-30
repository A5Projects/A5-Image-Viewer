import os
from pathlib import Path
import tempfile
import unittest
from threading import Event
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import QApplication

from ui.thumbnail_view import (
    FolderPreviewQueue, FolderPreviewWorker, FolderScan, ThumbnailDecodeBudget,
    ThumbnailTaskQueue, ThumbnailWorker,
)


class BrowserWorkerFailures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_scan_reports_unexpected_failure_only_for_current_request(self):
        for cancelled in (False, True):
            with self.subTest(cancelled=cancelled):
                stop = Event()
                results = Mock()
                scan = FolderScan((), 12, stop, results)

                def fail(**_kwargs):
                    if cancelled:
                        stop.set()
                    raise ValueError("scan failed")

                with patch("ui.thumbnail_view.scan_folder", side_effect=fail), \
                        patch("ui.thumbnail_view.report_worker_error") as report:
                    scan.run()
                report.assert_called_once()
                if cancelled:
                    results.scan.emit.assert_not_called()
                else:
                    results.scan.emit.assert_called_once_with(12, [], "scan failed", {})

    def test_failed_thumbnail_delivery_releases_slot_and_continues(self):
        records = [(p, p, "png", 0, "image", 0, None) for p in ("a.png", "b.png")]
        queue = ThumbnailTaskQueue(records, [0, 1], 2, ThumbnailDecodeBudget(1, 1 << 28))
        results, history = Mock(), Mock()
        history.get.return_value = None
        worker = ThumbnailWorker(records, queue, 2, 16, history, results)
        image = QImage(16, 16, QImage.Format.Format_RGB32)

        def deliver(_generation, row, *_args):
            if row == 0:
                raise RuntimeError("delivery failed")
            queue.acknowledge(row, True)
            queue.stop()

        results.thumbnail.emit.side_effect = deliver
        with patch("ui.thumbnail_view._read_thumbnail_image", return_value=(QSize(16, 16), image)), \
                patch("ui.thumbnail_view.report_worker_error") as report:
            worker.run()
        report.assert_called_once()
        self.assertEqual(results.thumbnail.emit.call_count, 2)
        self.assertEqual(queue.failed_rows, {0})
        self.assertFalse(queue.in_flight or queue.awaiting_delivery)

    def test_failed_mosaic_does_not_stop_the_following_folder(self):
        results = Mock()
        worker = FolderPreviewWorker(FolderPreviewQueue(["a", "b"]), 1, 32, {"png"},
                                     start_delay_ms=0, results=results)
        image = QImage(32, 32, QImage.Format.Format_RGB32)
        with patch.object(worker, "build_preview", side_effect=[RuntimeError("decode failed"), image]), \
                patch("ui.thumbnail_view.report_worker_error") as report:
            worker.run()
        report.assert_called_once()
        results.folder.emit.assert_called_once_with(1, "b", image)

    def test_failed_tile_keeps_other_images_in_the_same_mosaic(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("first.png", "second.png", "third.png"):
                (Path(folder) / name).touch()
            tile = QImage(16, 16, QImage.Format.Format_RGB32)
            tile.fill(Qt.GlobalColor.red)
            worker = FolderPreviewWorker(FolderPreviewQueue([folder]), 1, 100, {"png"})
            with patch("ui.thumbnail_view._read_folder_preview_image",
                       side_effect=[ValueError("bad image"), tile, tile]) as read, \
                    patch("ui.thumbnail_view.report_worker_error") as report:
                mosaic = worker.build_preview(folder)
            report.assert_called_once_with("Folder preview image", read.call_args_list[0].args[0])
            self.assertEqual(read.call_count, 3)
            self.assertEqual(mosaic.pixelColor(25, 30), Qt.GlobalColor.red)
            self.assertEqual(mosaic.pixelColor(70, 30), Qt.GlobalColor.red)

    def test_scheduler_failure_is_contained_at_qrunnable_boundary(self):
        queue = Mock()
        queue.take_next.side_effect = RuntimeError("queue failed")
        worker = ThumbnailWorker([], queue, 1, 32, Mock(), Mock())
        with patch("ui.thumbnail_view.report_worker_error") as report:
            worker.run()
        report.assert_called_once_with("ThumbnailWorker")
