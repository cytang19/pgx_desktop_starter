# PGx Desktop Starter

An offline-first PySide6 desktop application scaffold for running a local Snakemake PGx workflow inside Ubuntu on WSL2.

## Architecture

- PySide6: desktop interface
- Local Python controller: creates per-run configuration and launches Snakemake
- Snakemake: workflow execution
- SQLite: local analysis history
- Pre-installed Linux tools: invoked by absolute executable paths from `config.yaml`
- WSLg: displays the Linux desktop application on Windows

This starter intentionally does not use FastAPI, Redis, Docker Hub, or online package installation during analysis.

## Important status

This is a development starter, not a validated clinical/diagnostic application. The included workflow only demonstrates ONT read mapping with minimap2 and samtools. It does not implement variant calling, phasing, star-allele calling, or clinical interpretation.

## 1. Prepare WSL2 Ubuntu

Install the required packages while the development machine is online:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git
```

Create a Python environment and install GUI/controller dependencies:

```bash
cd pgx_desktop_starter
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Install Snakemake, minimap2 and samtools in a development environment, or point the GUI to their absolute executable paths.

For a quick development setup, use a Conda/Mamba environment containing Snakemake, minimap2 and samtools. The final offline deployment should use pre-built, tested environments.

## 2. Configure executable paths

Copy the example configuration:

```bash
cp config/app_config.example.yaml config/app_config.yaml
```

Edit `config/app_config.yaml` and set real paths:

```yaml
snakemake: /absolute/path/to/snakemake
tools:
  minimap2: /absolute/path/to/minimap2
  samtools: /absolute/path/to/samtools
```

The application also allows choosing the minimap2 index, sample sheet and output directory in the GUI.

## 3. Start the application

```bash
source .venv/bin/activate
python -m pgx_desktop.main
```

The GUI runs inside WSL Ubuntu and is displayed through WSLg. No browser is required.

## 4. Sample sheet

TSV format:

```text
sample  fastq
SAMPLE01 /data/fastq/SAMPLE01.fastq.gz
SAMPLE02 /data/fastq/SAMPLE02.fastq.gz
```

Use absolute Linux paths (`/mnt/...` or `/data/...`) rather than Windows paths (`C:\\...`) in the sample sheet.

## 5. Run behaviour

- Each submission receives a unique run directory.
- The sample sheet and generated configuration are copied into that run directory.
- Snakemake runs as a separate local process.
- Standard output and standard error are streamed into the GUI log.
- The local SQLite database records run metadata and status.
- Stop sends a terminate request to the Snakemake process. It does not guarantee that every child process has exited; production cancellation should use a process group and explicit child-process cleanup.

## 6. Offline packaging strategy

Do not try to copy a live Conda environment directory blindly.

For each environment:
1. Build and test it on an internet-connected Linux machine matching the target Ubuntu/WSL architecture.
2. Use `conda-pack` to create a relocatable archive.
3. Transfer the archive and resource bundles by USB.
4. Unpack into the final installation location.
5. Run `conda-unpack` in each unpacked environment.
6. Verify every executable and its version.
7. Run an end-to-end test with network access disabled.

For example:

```bash
conda-pack -p /opt/conda/envs/pgx-snakemake -o pgx-snakemake.tar.gz
mkdir -p /opt/pgx/environment/pgx-snakemake
tar -xzf pgx-snakemake.tar.gz -C /opt/pgx/environment/pgx-snakemake
/opt/pgx/environment/pgx-snakemake/bin/conda-unpack
```

A practical deployment will likely contain multiple packed environments because Clair3, Dorado, PharmCAT and other tools may have incompatible dependencies. Keep the Snakemake controller environment separate from individual tool environments where needed.

The mapping example invokes minimap2 and samtools using absolute paths from the run configuration. This avoids Snakemake trying to create Conda environments during an offline run.

## 7. WSL2 and GUI notes

- WSLg is required for Linux GUI windows to appear on the Windows desktop.
- The analysis executes in Linux, not in Windows.
- Keep active workflow data in the Linux filesystem (for example `/data/pgx`) for better I/O performance. Accessing large sequencing files under `/mnt/c` can be slower.
- Ensure the WSL distribution has sufficient memory, CPU and swap configured.
- Do not run multiple copies of the GUI against the same run directory.
- If several people use the same physical workstation simultaneously, use separate Linux accounts and filesystem permissions. A shared Windows/WSL Linux account is not a secure multi-user boundary.

## 8. Next implementation milestones

1. Add a resource manager and software-version verification.
2. Add robust process-group cancellation and restart/resume controls.
3. Add local OS-user authentication / role mapping and audit events.
4. Add per-rule CPU and memory declarations.
5. Add Clair3, WhatsHap, pb-StarPhase and PharmCAT workflow modules.
6. Add coverage, variant, diplotype and PharmCAT result viewers.
7. Build signed offline update bundles with manifests and SHA-256 checksums.

## 9. Validation warning

Before laboratory use, validate:
- Reference genome identity and checksum
- Model and database versions
- Tool versions and parameters
- Pipeline reproducibility
- Sample-to-result traceability
- Failure and interruption behaviour
- Access controls and audit trail
- Positive, negative and known-reference test samples

This starter is not a medical device and must not be used for clinical reporting without appropriate validation and governance.
