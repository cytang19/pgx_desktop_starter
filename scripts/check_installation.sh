#!/usr/bin/env bash
set -euo pipefail

echo "Checking PGx offline installation..."
for tool in snakemake minimap2 samtools; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "MISSING: $tool"
        exit 1
    fi
    echo "FOUND: $tool -> $(command -v "$tool")"
done

snakemake --version
minimap2 --version
samtools --version | head -n 1
echo "Basic executable checks passed."
