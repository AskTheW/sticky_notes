import sys
from pathlib import Path
from typing import Dict

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QAction, QIcon, QTextCharFormat, QColor
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSystemTrayIcon,
    QTextEdit,
    QToolBar,
    QVBoxLayout,
    QWidget,
    QInputDialog,
)

from .db import NotesDB, Note
from .startup import current_exec_path, get_startup, set_startup
from .sync import upload_webdav, check_update

APP_VERSION = "0.1.0"
DATA_DIR = Path.home() / ".py_desktop_notes"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "notes.db"

THEME_COLORS = {
    "yellow": "#fef08a",
    "blue": "#bfdbfe",
    "pink": "#fbcfe8",
    "green": "#bbf7d0",
}


class NoteWindow(QMainWindow):
    def __init__(self, db: NotesDB, note_id: int, on_change) -> None:
        super().__init__()
        self.db = db
        self.note_id = note_id
        self.on_change = on_change
        self.note = self.db.get_note(note_id)
        self.setWindowTitle("Sticky Note")
        self.resize(500, 620)

        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)

        top = QHBoxLayout()
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Title")
        top.addWidget(self.title_edit)

        self.top_check = QCheckBox("Always on top")
        self.top_check.stateChanged.connect(self.toggle_top)
        top.addWidget(self.top_check)
        layout.addLayout(top)

        toolbar = QToolBar("Format")
        self.addToolBar(toolbar)
        bold_action = QAction("B", self)
        bold_action.triggered.connect(self.toggle_bold)
        toolbar.addAction(bold_action)

        color_action = QAction("Text Color", self)
        color_action.triggered.connect(self.pick_text_color)
        toolbar.addAction(color_action)

        self.editor = QTextEdit()
        layout.addWidget(self.editor)

        bottom = QHBoxLayout()
        for name in ("yellow", "blue", "pink", "green"):
            btn = QPushButton(name.title())
            btn.clicked.connect(lambda checked=False, n=name: self.set_note_color(n))
            bottom.addWidget(btn)
        save_btn = QPushButton("Save now")
        save_btn.clicked.connect(self.save)
        bottom.addWidget(save_btn)
        layout.addLayout(bottom)

        self.autosave_timer = QTimer(self)
        self.autosave_timer.setInterval(3000)
        self.autosave_timer.timeout.connect(self.save)
        self.autosave_timer.start()

        self.reload_note()

    def reload_note(self) -> None:
        self.note = self.db.get_note(self.note_id)
        if not self.note:
            self.close()
            return
        self.title_edit.setText(self.note.title)
        self.editor.setHtml(self.note.content_html)
        self.top_check.setChecked(bool(self.note.always_on_top))
        self.setWindowFlag(Qt.WindowStaysOnTopHint, bool(self.note.always_on_top))
        self.setStyleSheet(f"background-color: {THEME_COLORS.get(self.note.color, '#fff')};")
        self.show()

    def save(self) -> None:
        updated = self.db.update_note(
            self.note_id,
            title=self.title_edit.text().strip() or "Untitled",
            content_html=self.editor.toHtml(),
        )
        if updated:
            self.note = updated
            self.on_change()

    def toggle_top(self) -> None:
        value = 1 if self.top_check.isChecked() else 0
        self.db.update_note(self.note_id, always_on_top=value)
        self.setWindowFlag(Qt.WindowStaysOnTopHint, bool(value))
        self.show()
        self.on_change()

    def toggle_bold(self) -> None:
        cursor = self.editor.textCursor()
        fmt = QTextCharFormat()
        fmt.setFontWeight(700)
        cursor.mergeCharFormat(fmt)

    def pick_text_color(self) -> None:
        color = QColorDialog.getColor(parent=self)
        if not color.isValid():
            return
        cursor = self.editor.textCursor()
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color))
        cursor.mergeCharFormat(fmt)

    def set_note_color(self, color_name: str) -> None:
        self.db.update_note(self.note_id, color=color_name)
        self.setStyleSheet(f"background-color: {THEME_COLORS.get(color_name, '#fff')};")
        self.on_change()


class NotesMainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.db = NotesDB(DB_PATH)
        self.note_windows: Dict[int, NoteWindow] = {}

        self.setWindowTitle("Desktop Notes")
        self.resize(420, 680)
        self._build_ui()
        self._build_tray()
        self.refresh_list()
        self.check_updates()

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)

        search_row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Search notes")
        self.search_edit.textChanged.connect(self.refresh_list)
        search_row.addWidget(self.search_edit)
        new_btn = QPushButton("New")
        new_btn.clicked.connect(self.new_note)
        search_row.addWidget(new_btn)
        layout.addLayout(search_row)

        self.list_widget = QListWidget()
        self.list_widget.itemDoubleClicked.connect(self.open_note_from_item)
        layout.addWidget(self.list_widget)

        action_row = QHBoxLayout()
        export_btn = QPushButton("Export")
        export_btn.clicked.connect(self.export_notes)
        action_row.addWidget(export_btn)
        import_btn = QPushButton("Import")
        import_btn.clicked.connect(self.import_notes)
        action_row.addWidget(import_btn)
        webdav_btn = QPushButton("Sync WebDAV")
        webdav_btn.clicked.connect(self.sync_webdav)
        action_row.addWidget(webdav_btn)
        layout.addLayout(action_row)

        startup_row = QHBoxLayout()
        self.startup_check = QCheckBox("Start with Windows")
        self.startup_check.setChecked(get_startup())
        self.startup_check.stateChanged.connect(self.change_startup)
        startup_row.addWidget(self.startup_check)
        hint = QLabel("Double click empty area to create note")
        startup_row.addWidget(hint)
        layout.addLayout(startup_row)

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(QIcon(), self)
        self.tray.setToolTip("Desktop Notes")
        menu = QMenu()
        toggle_action = QAction("Show/Hide", self)
        toggle_action.triggered.connect(self.toggle_visibility)
        menu.addAction(toggle_action)
        new_action = QAction("New Note", self)
        new_action.triggered.connect(self.new_note)
        menu.addAction(new_action)
        menu.addSeparator()
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(QApplication.instance().quit)
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self.toggle_visibility() if reason == QSystemTrayIcon.Trigger else None)
        self.tray.show()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.LeftButton:
            self.new_note()
        super().mouseDoubleClickEvent(event)

    def refresh_list(self) -> None:
        self.list_widget.clear()
        keyword = self.search_edit.text().strip()
        for note in self.db.list_notes(keyword):
            item = QListWidgetItem(f"{note.title}   [{note.color}]")
            item.setData(Qt.UserRole, note.id)
            self.list_widget.addItem(item)

    def new_note(self) -> None:
        note = self.db.create_note()
        self.open_note_window(note)
        self.refresh_list()

    def open_note_from_item(self, item: QListWidgetItem) -> None:
        note_id = int(item.data(Qt.UserRole))
        note = self.db.get_note(note_id)
        if note:
            self.open_note_window(note)

    def open_note_window(self, note: Note) -> None:
        win = self.note_windows.get(note.id)
        if win and win.isVisible():
            win.raise_()
            win.activateWindow()
            return
        win = NoteWindow(self.db, note.id, self.refresh_list)
        self.note_windows[note.id] = win
        win.show()

    def export_notes(self) -> None:
        file_name, _ = QFileDialog.getSaveFileName(self, "Export Notes", str(DATA_DIR / "notes-export.json"), "JSON Files (*.json)")
        if file_name:
            self.db.export_json(Path(file_name))
            QMessageBox.information(self, "Done", "Export completed.")

    def import_notes(self) -> None:
        file_name, _ = QFileDialog.getOpenFileName(self, "Import Notes", str(DATA_DIR), "JSON Files (*.json)")
        if file_name:
            self.db.import_json(Path(file_name))
            self.refresh_list()
            QMessageBox.information(self, "Done", "Import completed.")

    def sync_webdav(self) -> None:
        url, ok = QInputDialog.getText(self, "WebDAV", "Base URL (e.g. https://dav.example.com):")
        if not ok or not url.strip():
            return
        username, ok = QInputDialog.getText(self, "WebDAV", "Username:")
        if not ok:
            return
        password, ok = QInputDialog.getText(self, "WebDAV", "Password:")
        if not ok:
            return
        remote_file, ok = QInputDialog.getText(self, "WebDAV", "Remote path:", text="desktop-notes.json")
        if not ok:
            return
        try:
            upload_webdav(url.strip(), username.strip(), password, remote_file.strip(), self.db.list_notes(""))
            QMessageBox.information(self, "Done", "WebDAV upload success.")
        except Exception as exc:
            QMessageBox.critical(self, "Error", f"WebDAV upload failed: {exc}")

    def change_startup(self) -> None:
        set_startup(self.startup_check.isChecked(), current_exec_path())

    def toggle_visibility(self) -> None:
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.raise_()
            self.activateWindow()

    def check_updates(self) -> None:
        version_url = "https://example.com/desktop-notes/version.txt"
        remote = check_update(version_url, APP_VERSION)
        if remote:
            self.tray.showMessage("Update", f"New version available: {remote}", QSystemTrayIcon.Information, 5000)

    def closeEvent(self, event) -> None:  # noqa: N802
        event.ignore()
        self.hide()
        self.tray.showMessage("Desktop Notes", "Still running in system tray.", QSystemTrayIcon.Information, 3000)


def run() -> None:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    window = NotesMainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    run()
