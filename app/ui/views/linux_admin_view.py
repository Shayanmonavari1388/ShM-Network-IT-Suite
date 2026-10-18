"""SSH shell, SFTP browser, remote system snapshot."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QCheckBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QSpinBox, QTabWidget, QTableWidget, QTableWidgetItem,
    QTextEdit, QVBoxLayout, QWidget,
)

from app.ui.i18n import tr


class _Worker(QThread):
    ok = Signal(object)
    fail = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self._fn = fn

    def run(self):
        try:
            self.ok.emit(self._fn())
        except Exception as e:
            self.fail.emit(str(e))


def _L(t: str) -> QLabel:
    lab = QLabel(t)
    lab.setStyleSheet("background: transparent; border: none; color: #cdd6f4;")
    return lab


class LinuxAdminView(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self._w = None
        self._cwd = "."
        self._entries = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 16)

        title = _L("Linux Server Manager")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #cdd6f4; background: transparent; border: none;")
        lay.addWidget(title)
        note = _L("SSH + SFTP: shell commands, file manager, system snapshot. Real remote operations only.")
        note.setStyleSheet("color: #6c7086; font-size: 11px; background: transparent; border: none;")
        lay.addWidget(note)

        # Connection bar
        form = QFormLayout()
        self.host = QLineEdit("127.0.0.1")
        self.port = QSpinBox(); self.port.setRange(1, 65535); self.port.setValue(22)
        self.user = QLineEdit("root")
        self.password = QLineEdit(); self.password.setEchoMode(QLineEdit.Password)
        self.key_path = QLineEdit(); self.key_path.setPlaceholderText("Optional private key path")
        self.allow_unknown = QCheckBox("Allow unknown host key (lab only)")
        form.addRow(_L("Host"), self.host)
        form.addRow(_L("Port"), self.port)
        form.addRow(_L("User"), self.user)
        form.addRow(_L("Password"), self.password)
        form.addRow(_L("Key file"), self.key_path)
        form.addRow("", self.allow_unknown)
        lay.addLayout(form)

        tabs = QTabWidget()

        sh = QWidget()
        sl = QVBoxLayout(sh)
        row = QHBoxLayout()
        self.cmd = QLineEdit("uname -a")
        row.addWidget(self.cmd, 1)
        self.run_btn = QPushButton(tr("btn.run"))
        self.run_btn.setObjectName("primaryBtn")
        self.run_btn.clicked.connect(self._run_cmd)
        row.addWidget(self.run_btn)
        sl.addLayout(row)
        presets = QHBoxLayout()
        for label, c in [
            ("uname", "uname -a"),
            ("df", "df -h"),
            ("free", "free -h"),
            ("ss", "ss -tlnp | head -30"),
            ("uptime", "uptime"),
            ("ps", "ps aux --sort=-%mem | head -20"),
        ]:
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, cc=c: self.cmd.setText(cc))
            presets.addWidget(b)
        presets.addStretch()
        sl.addLayout(presets)
        self.shell_out = QTextEdit(); self.shell_out.setReadOnly(True)
        sl.addWidget(self.shell_out)
        tabs.addTab(sh, "Shell")

        files = QWidget()
        fl = QVBoxLayout(files)
        path_row = QHBoxLayout()
        self.path_edit = QLineEdit(".")
        path_row.addWidget(_L("Path"))
        path_row.addWidget(self.path_edit, 1)
        self.ls_btn = QPushButton("List")
        self.ls_btn.setObjectName("primaryBtn")
        self.ls_btn.clicked.connect(self._list)
        path_row.addWidget(self.ls_btn)
        self.up_btn = QPushButton("Up")
        self.up_btn.clicked.connect(self._up)
        path_row.addWidget(self.up_btn)
        fl.addLayout(path_row)

        self.file_table = QTableWidget(0, 4)
        self.file_table.setHorizontalHeaderLabels(["Name", "Type", "Size", "Mode"])
        self.file_table.horizontalHeader().setStretchLastSection(True)
        self.file_table.setAlternatingRowColors(True)
        self.file_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.file_table.verticalHeader().setVisible(False)
        self.file_table.doubleClicked.connect(self._dbl)
        fl.addWidget(self.file_table)

        act = QHBoxLayout()
        self.mkdir_name = QLineEdit(); self.mkdir_name.setPlaceholderText("new folder name")
        self.mkdir_btn = QPushButton("Mkdir")
        self.mkdir_btn.clicked.connect(self._mkdir)
        self.del_btn = QPushButton("Delete")
        self.del_btn.clicked.connect(self._delete)
        self.dl_btn = QPushButton("Download")
        self.dl_btn.clicked.connect(self._download)
        self.ul_btn = QPushButton("Upload")
        self.ul_btn.clicked.connect(self._upload)
        self.view_btn = QPushButton("View/Edit")
        self.view_btn.clicked.connect(self._view_file)
        for w in (self.mkdir_name, self.mkdir_btn, self.del_btn, self.dl_btn, self.ul_btn, self.view_btn):
            act.addWidget(w)
        act.addStretch()
        fl.addLayout(act)

        self.file_editor = QTextEdit()
        self.file_editor.setPlaceholderText("File content – View/Edit then Save")
        fl.addWidget(self.file_editor)
        self.save_btn = QPushButton("Save remote file")
        self.save_btn.clicked.connect(self._save_file)
        fl.addWidget(self.save_btn)
        self.file_meta = _L("")
        fl.addWidget(self.file_meta)
        tabs.addTab(files, "Files (SFTP)")

        sysw = QWidget()
        syl = QVBoxLayout(sysw)
        row2 = QHBoxLayout()
        self.snap_btn = QPushButton("System snapshot")
        self.snap_btn.setObjectName("primaryBtn")
        self.snap_btn.clicked.connect(self._snapshot)
        self.svc_name = QLineEdit("nginx")
        self.svc_btn = QPushButton("Service status")
        self.svc_btn.clicked.connect(self._svc)
        row2.addWidget(self.snap_btn)
        row2.addWidget(self.svc_name)
        row2.addWidget(self.svc_btn)
        row2.addStretch()
        syl.addLayout(row2)
        self.sys_out = QTextEdit(); self.sys_out.setReadOnly(True)
        syl.addWidget(self.sys_out)
        tabs.addTab(sysw, "System")

        lay.addWidget(tabs)
        self._edit_path = ""

    def _cred(self) -> dict:
        return {
            "port": self.port.value(),
            "username": self.user.text().strip(),
            "password": self.password.text(),
            "key_path": self.key_path.text().strip(),
            "allow_unknown_host": self.allow_unknown.isChecked(),
        }

    def _run_cmd(self) -> None:
        host = self.host.text().strip()
        cmd = self.cmd.text().strip()
        if not host or not cmd:
            return
        self.run_btn.setEnabled(False)
        self.shell_out.setPlainText("Running…")
        cred = self._cred()

        def work():
            from app.services.ssh import SSHService
            return SSHService().exec_command(host=host, command=cmd, **cred)

        self._w = _Worker(work)
        self._w.ok.connect(self._cmd_done)
        self._w.fail.connect(lambda m: (self.run_btn.setEnabled(True), self.shell_out.setPlainText(m)))
        self._w.start()

    def _cmd_done(self, r) -> None:
        self.run_btn.setEnabled(True)
        self.shell_out.setPlainText(
            f"exit={r.exit_code}  {r.elapsed_ms}ms\n\n{r.stdout}\n{r.stderr}\n{r.error or ''}"
        )

    def _list(self) -> None:
        host = self.host.text().strip()
        path = self.path_edit.text().strip() or "."
        self.ls_btn.setEnabled(False)
        cred = self._cred()

        def work():
            from app.services.ssh.sftp_manager import SftpManager
            return SftpManager().listdir(host, path, **cred)

        self._w = _Worker(work)
        self._w.ok.connect(self._list_done)
        self._w.fail.connect(lambda m: (self.ls_btn.setEnabled(True), self.file_meta.setText(m)))
        self._w.start()

    def _list_done(self, r) -> None:
        self.ls_btn.setEnabled(True)
        if not r.success:
            self.file_meta.setText(r.error)
            return
        self._cwd = r.path
        self.path_edit.setText(r.path)
        self._entries = r.entries
        self.file_table.setRowCount(0)
        for e in r.entries:
            row = self.file_table.rowCount()
            self.file_table.insertRow(row)
            for c, v in enumerate([e.name, "dir" if e.is_dir else "file", str(e.size), e.mode]):
                self.file_table.setItem(row, c, QTableWidgetItem(v))
        self.file_meta.setText(f"{len(r.entries)} items")

    def _selected(self):
        rows = self.file_table.selectionModel().selectedRows()
        if not rows:
            return None
        return self._entries[rows[0].row()]

    def _dbl(self) -> None:
        e = self._selected()
        if not e:
            return
        if e.is_dir:
            self.path_edit.setText(e.path)
            self._list()
        else:
            self._view_file()

    def _up(self) -> None:
        path = self.path_edit.text().strip().rstrip("/")
        if not path or path == ".":
            self.path_edit.setText(".")
            self._list()
            return
        parent = str(Path(path).parent).replace("\\", "/")
        if parent == path:
            parent = "."
        self.path_edit.setText(parent)
        self._list()

    def _mkdir(self) -> None:
        name = self.mkdir_name.text().strip()
        if not name:
            return
        base = self.path_edit.text().strip() or "."
        remote = base.rstrip("/") + "/" + name
        host = self.host.text().strip()
        cred = self._cred()

        def work():
            from app.services.ssh.sftp_manager import SftpManager
            return SftpManager().mkdir(host, remote, **cred)

        self._w = _Worker(work)
        self._w.ok.connect(lambda r: (self.file_meta.setText("OK" if r.success else r.error), self._list()))
        self._w.fail.connect(lambda m: self.file_meta.setText(m))
        self._w.start()

    def _delete(self) -> None:
        e = self._selected()
        if not e:
            return
        if QMessageBox.question(self, "Delete", f"Delete {e.path}?") != QMessageBox.Yes:
            return
        host = self.host.text().strip()
        cred = self._cred()

        def work():
            from app.services.ssh.sftp_manager import SftpManager
            return SftpManager().remove(host, e.path, is_dir=e.is_dir, **cred)

        self._w = _Worker(work)
        self._w.ok.connect(lambda r: (self.file_meta.setText("OK" if r.success else r.error), self._list()))
        self._w.fail.connect(lambda m: self.file_meta.setText(m))
        self._w.start()

    def _download(self) -> None:
        e = self._selected()
        if not e or e.is_dir:
            self.file_meta.setText("Select a file")
            return
        local, _ = QFileDialog.getSaveFileName(self, "Save as", e.name)
        if not local:
            return
        host = self.host.text().strip()
        cred = self._cred()

        def work():
            from app.services.ssh.sftp_manager import SftpManager
            return SftpManager().download(host, e.path, local, **cred)

        self._w = _Worker(work)
        self._w.ok.connect(lambda r: self.file_meta.setText(f"Downloaded → {r.text}" if r.success else r.error))
        self._w.fail.connect(lambda m: self.file_meta.setText(m))
        self._w.start()

    def _upload(self) -> None:
        local, _ = QFileDialog.getOpenFileName(self, "Upload file")
        if not local:
            return
        base = self.path_edit.text().strip() or "."
        remote = base.rstrip("/") + "/" + Path(local).name
        host = self.host.text().strip()
        cred = self._cred()

        def work():
            from app.services.ssh.sftp_manager import SftpManager
            return SftpManager().upload(host, local, remote, **cred)

        self._w = _Worker(work)
        self._w.ok.connect(lambda r: (self.file_meta.setText("Uploaded" if r.success else r.error), self._list()))
        self._w.fail.connect(lambda m: self.file_meta.setText(m))
        self._w.start()

    def _view_file(self) -> None:
        e = self._selected()
        if not e or e.is_dir:
            return
        host = self.host.text().strip()
        cred = self._cred()
        self._edit_path = e.path

        def work():
            from app.services.ssh.sftp_manager import SftpManager
            return SftpManager().read_text(host, e.path, **cred)

        self._w = _Worker(work)
        self._w.ok.connect(self._view_done)
        self._w.fail.connect(lambda m: self.file_meta.setText(m))
        self._w.start()

    def _view_done(self, r) -> None:
        if r.success:
            self.file_editor.setPlainText(r.text)
            self.file_meta.setText(f"Loaded {r.path}")
        else:
            self.file_meta.setText(r.error)

    def _save_file(self) -> None:
        if not self._edit_path:
            self.file_meta.setText("No file loaded")
            return
        host = self.host.text().strip()
        cred = self._cred()
        content = self.file_editor.toPlainText()
        path = self._edit_path

        def work():
            from app.services.ssh.sftp_manager import SftpManager
            return SftpManager().write_text(host, path, content, **cred)

        self._w = _Worker(work)
        self._w.ok.connect(lambda r: self.file_meta.setText("Saved" if r.success else r.error))
        self._w.fail.connect(lambda m: self.file_meta.setText(m))
        self._w.start()

    def _snapshot(self) -> None:
        host = self.host.text().strip()
        self.snap_btn.setEnabled(False)
        cred = self._cred()

        def work():
            from app.services.ssh import SSHService
            return SSHService().admin_snapshot(host=host, **cred)

        self._w = _Worker(work)
        self._w.ok.connect(lambda r: (
            self.snap_btn.setEnabled(True),
            self.sys_out.setPlainText(f"{r.stdout}\n{r.stderr}\n{r.error or ''}"),
        ))
        self._w.fail.connect(lambda m: (self.snap_btn.setEnabled(True), self.sys_out.setPlainText(m)))
        self._w.start()

    def _svc(self) -> None:
        host = self.host.text().strip()
        svc = self.svc_name.text().strip()
        cred = self._cred()

        def work():
            from app.services.ssh import SSHService
            return SSHService().service_status(host=host, service=svc, **cred)

        self._w = _Worker(work)
        self._w.ok.connect(lambda r: self.sys_out.setPlainText(f"{r.stdout}\n{r.stderr}\n{r.error or ''}"))
        self._w.fail.connect(lambda m: self.sys_out.setPlainText(m))
        self._w.start()
