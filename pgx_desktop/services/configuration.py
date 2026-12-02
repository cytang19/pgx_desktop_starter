from pathlib import Path
import yaml

def load_app_config(path: Path) -> dict:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}

def write_run_config(
    destination: Path,
    sample_sheet: Path,
    output_dir: Path,
    threads: int,
    reference_index: Path,
    app_config: dict,
) -> Path:
    payload = {
        "samples": str(sample_sheet.resolve()),
        "outdir": str(output_dir.resolve()),
        "threads": int(threads),
        "ref_mmi": str(reference_index.resolve()),
        "tools": app_config.get("tools", {}),
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(payload, handle, sort_keys=False)
    return destination
