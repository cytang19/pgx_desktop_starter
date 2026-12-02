import os
import shlex
import getpass
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import QObject, QProcess, Signal

class JobManager(QObject):
    log_line = Signal(str)
    job_started = Signal(str)
    job_finished = Signal(str, int)
    job_error = Signal(str)

    def __init__(self, database, project_root: Path, app_config: dict):
        super().__init__()
        self.database = database
        self.project_root = project_root
        self.app_config = app_config
        self.process = None
        self.current_run_id = None

    def is_running(self):
        return self.process is not None and self.process.state() != QProcess.NotRunning

    def start(self, sample_sheet: Path, reference_index: Path, output_root: Path, threads: int):
        if self.is_running():
            raise RuntimeError("An analysis is already running in this application instance.")

        snakemake = self.app_config.get("snakemake", "")
        tools = self.app_config.get("tools", {})
        minimap2 = tools.get("minimap2", "")
        samtools = tools.get("samtools", "")

        for label, value in [
            ("Snakemake", snakemake),
            ("minimap2", minimap2),
            ("samtools", samtools),
        ]:
            if not value or not Path(value).is_file():
                raise FileNotFoundError(f"{label} executable not found: {value}")

        if not sample_sheet.is_file():
            raise FileNotFoundError(f"Sample sheet not found: {sample_sheet}")
        if not reference_index.is_file():
            raise FileNotFoundError(f"Reference index not found: {reference_index}")

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_id = f"PGX_{stamp}"
        run_dir = output_root / "_runs" / run_id
        run_dir.mkdir(parents=True, exist_ok=False)

        copied_sheet = run_dir / "samples.tsv"
        copied_sheet.write_bytes(sample_sheet.read_bytes())

        # The actual results are stored under the selected output root, per run.
        result_dir = run_dir / "results"
        config_file = run_dir / "config.yaml"

        import yaml
        payload = {
            "samples": str(copied_sheet),
            "outdir": str(result_dir),
            "threads": int(threads),
            "ref_mmi": str(reference_index.resolve()),
            "tools": {
                "minimap2": str(Path(minimap2).resolve()),
                "samtools": str(Path(samtools).resolve()),
            },
        }
        with config_file.open("w", encoding="utf-8") as handle:
            yaml.safe_dump(payload, handle, sort_keys=False)

        self.database.add_run(
            run_id, getpass.getuser(), copied_sheet, result_dir, "development"
        )

        process = QProcess(self)
        process.setProgram(str(Path(snakemake).resolve()))
        process.setArguments([
            "--snakefile", str((self.project_root / "pipeline" / "Snakefile").resolve()),
            "--configfile", str(config_file.resolve()),
            "--cores", str(int(threads)),
            "--printshellcmds",
            "--rerun-incomplete",
        ])
        process.setWorkingDirectory(str(self.project_root))
        env = process.processEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        process.setProcessEnvironment(env)
        process.readyReadStandardOutput.connect(self._read_output)
        process.readyReadStandardError.connect(self._read_output)
        process.finished.connect(self._finished)
        process.errorOccurred.connect(self._process_error)

        self.process = process
        self.current_run_id = run_id
        process.start()
        if not process.waitForStarted(5000):
            self.database.finish_run(run_id, "FAILED_TO_START", -1)
            self.process = None
            self.current_run_id = None
            raise RuntimeError("Snakemake could not be started.")

        self.job_started.emit(run_id)
        self.log_line.emit(f"Run ID: {run_id}")
        self.log_line.emit(f"Run directory: {run_dir}")
        self.log_line.emit("Starting Snakemake...")
        return run_id

    def _read_output(self):
        if not self.process:
            return
        data = bytes(self.process.readAllStandardOutput()).decode(errors="replace")
        if data:
            for line in data.splitlines():
                self.log_line.emit(line)
        data = bytes(self.process.readAllStandardError()).decode(errors="replace")
        if data:
            for line in data.splitlines():
                self.log_line.emit(line)

    def _finished(self, exit_code, exit_status):
        run_id = self.current_run_id
        status = "COMPLETED" if exit_code == 0 else "FAILED"
        if run_id:
            self.database.finish_run(run_id, status, int(exit_code))
        self.log_line.emit(f"Snakemake finished: {status} (exit code {exit_code})")
        self.job_finished.emit(status, int(exit_code))
        self.process = None
        self.current_run_id = None

    def _process_error(self, error):
        message = f"Process error: {error}"
        self.log_line.emit(message)
        self.job_error.emit(message)

    def stop(self):
        if self.is_running():
            self.log_line.emit("Stop requested. Terminating Snakemake...")
            self.process.terminate()
            if not self.process.waitForFinished(10000):
                self.log_line.emit("Snakemake did not stop within 10 seconds; requesting kill.")
                self.process.kill()
