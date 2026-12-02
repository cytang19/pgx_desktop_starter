import getpass
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QLabel, QPushButton, QLineEdit, QSpinBox, QFileDialog,
    QPlainTextEdit, QMessageBox, QTabWidget, QTableWidget,
    QTableWidgetItem, QHeaderView
)
from pgx_desktop.services.configuration import load_app_config
from pgx_desktop.services.database import RunDatabase
from pgx_desktop.services.job_manager import JobManager

PROJECT_ROOT = Path(__file__).resolve().parents[2]
APP_CONFIG_PATH = PROJECT_ROOT / "config" / "app_config.yaml"
DATA_DIR = Path.home() / ".local" / "share" / "pgx-desktop"

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PGx Desktop – Offline Analysis")
        self.resize(1100, 760)

        self.app_config = load_app_config(APP_CONFIG_PATH)
        self.database = RunDatabase(DATA_DIR / "pgx_history.sqlite")
        self.jobs = JobManager(self.database, PROJECT_ROOT, self.app_config)
        self.jobs.log_line.connect(self.append_log)
        self.jobs.job_started.connect(self.on_job_started)
        self.jobs.job_finished.connect(self.on_job_finished)
        self.jobs.job_error.connect(self.on_job_error)

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self._build_analysis_tab()
        self._build_history_tab()
        self._build_about_tab()
        self.statusBar().showMessage(f"Local user: {getpass.getuser()}")

    def _file_row(self, initial="", directory=False):
        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        edit = QLineEdit(initial)
        button = QPushButton("Browse…")
        button.clicked.connect(lambda: self._browse(edit, directory))
        layout.addWidget(edit)
        layout.addWidget(button)
        return container, edit

    def _browse(self, edit, directory=False):
        if directory:
            value = QFileDialog.getExistingDirectory(self, "Select directory", edit.text() or str(Path.home()))
        else:
            value, _ = QFileDialog.getOpenFileName(self, "Select file", edit.text() or str(Path.home()))
        if value:
            edit.setText(value)

    def _build_analysis_tab(self):
        page = QWidget()
        root = QVBoxLayout(page)

        title = QLabel("New ONT PGx analysis")
        title.setStyleSheet("font-size: 22px; font-weight: 600;")
        root.addWidget(title)
        intro = QLabel("Select a TSV sample sheet, reference index and output location.")
        intro.setWordWrap(True)
        root.addWidget(intro)

        form = QFormLayout()
        self.sample_widget, self.sample_edit = self._file_row()
        self.ref_widget, self.ref_edit = self._file_row()
        self.out_widget, self.out_edit = self._file_row(str(Path.home() / "pgx-results"), True)

        form.addRow("Sample sheet (TSV)", self.sample_widget)
        form.addRow("Minimap2 reference index", self.ref_widget)
        form.addRow("Output root", self.out_widget)

        self.threads_spin = QSpinBox()
        self.threads_spin.setRange(1, 24)
        self.threads_spin.setValue(int(self.app_config.get("defaults", {}).get("threads", 8)))
        form.addRow("Snakemake CPU threads", self.threads_spin)
        root.addLayout(form)

        self.start_button = QPushButton("Start analysis")
        self.start_button.setMinimumHeight(40)
        self.start_button.clicked.connect(self.start_analysis)
        self.stop_button = QPushButton("Stop analysis")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_analysis)

        buttons = QHBoxLayout()
        buttons.addWidget(self.start_button)
        buttons.addWidget(self.stop_button)
        root.addLayout(buttons)

        root.addWidget(QLabel("Execution log"))
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(5000)
        root.addWidget(self.log, 1)

        self.tabs.addTab(page, "New analysis")

    def _build_history_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel("Recent analyses")
        heading.setStyleSheet("font-size: 20px; font-weight: 600;")
        layout.addWidget(heading)

        refresh = QPushButton("Refresh history")
        refresh.clicked.connect(self.refresh_history)
        layout.addWidget(refresh)

        self.history_table = QTableWidget(0, 5)
        self.history_table.setHorizontalHeaderLabels(
            ["Run ID", "User", "Status", "Started (UTC)", "Output directory"]
        )
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.history_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.history_table)
        self.tabs.addTab(page, "History")
        self.refresh_history()

    def _build_about_tab(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(QLabel(
            "PGx Desktop – offline-first development starter\n\n"
            "The current prototype runs the example minimap2 mapping workflow.\n"
            "Variant calling, phasing, star-allele interpretation and clinical reporting "
            "must be added and validated separately."
        ))
        self.tabs.addTab(page, "About")

    def start_analysis(self):
        try:
            run_id = self.jobs.start(
                Path(self.sample_edit.text()).expanduser(),
                Path(self.ref_edit.text()).expanduser(),
                Path(self.out_edit.text()).expanduser(),
                self.threads_spin.value(),
            )
            self.append_log(f"Submitted {run_id}")
            self.start_button.setEnabled(False)
            self.stop_button.setEnabled(True)
        except Exception as exc:
            QMessageBox.critical(self, "Cannot start analysis", str(exc))

    def stop_analysis(self):
        self.jobs.stop()

    def append_log(self, line):
        self.log.appendPlainText(line)

    def on_job_started(self, run_id):
        self.statusBar().showMessage(f"Running {run_id}")

    def on_job_finished(self, status, exit_code):
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.statusBar().showMessage(f"Analysis {status}; exit code {exit_code}")
        self.refresh_history()
        QMessageBox.information(self, "Analysis finished", f"{status}\nExit code: {exit_code}")

    def on_job_error(self, message):
        self.append_log(message)

    def refresh_history(self):
        if not hasattr(self, "history_table"):
            return
        rows = self.database.recent_runs()
        self.history_table.setRowCount(len(rows))
        for row_idx, row in enumerate(rows):
            for col_idx, value in enumerate(row):
                self.history_table.setItem(row_idx, col_idx, QTableWidgetItem(str(value)))
