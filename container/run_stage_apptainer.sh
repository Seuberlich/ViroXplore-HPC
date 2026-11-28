#!/usr/bin/env bash
# ViroXplore-HPC v1.1.0
# Portable Apptainer execution inside a SLURM allocation.
set -Eeuo pipefail

if [[ $# -ne 7 ]]; then
    echo "ERROR: Expected image, stage and five configured paths." >&2
    exit 2
fi

if [[ -z "${SLURM_JOB_ID:-}" ]]; then
    echo "ERROR: Requires an active SLURM allocation." >&2
    exit 2
fi

command -v apptainer >/dev/null 2>&1 || {
    echo "ERROR: Apptainer not available." >&2
    exit 1
}

image="$1"
stage="$2"
project="$3"
references="$4"
host_genome="$5"
viral_db="$6"
cellular_db="$7"

[[ "$image" = /* && -s "$image" ]] || {
    echo "ERROR: Container image missing." >&2
    exit 1
}

[[ "$stage" = /* && -s "$stage" ]] || {
    echo "ERROR: Stage script missing." >&2
    exit 1
}

binds=()
declare -A seen=()

add_bind() {
    local path="$1"
    local dir

    [[ "$path" = /* ]] || {
        echo "ERROR: Nonabsolute path: $path" >&2
        exit 1
    }

    if [[ -d "$path" ]]; then
        dir="$path"
    elif [[ -f "$path" ]]; then
        dir="$(dirname "$path")"
    else
        echo "ERROR: Missing required path: $path" >&2
        exit 1
    fi

    dir="$(cd "$dir" && pwd -P)"

    [[ "$dir" != "/" ]] || {
        echo "ERROR: Refusing to bind entire host filesystem." >&2
        exit 1
    }

    if [[ -z "${seen[$dir]+x}" ]]; then
        binds+=(--bind "$dir:$dir")
        seen["$dir"]=1
    fi
}

add_bind "$(dirname "$stage")"
add_bind "$project"
add_bind "$references"
add_bind "$host_genome"
add_bind "$viral_db"
add_bind "$cellular_db"

export APPTAINERENV_SLURM_JOB_ID="$SLURM_JOB_ID"
export APPTAINERENV_SLURM_ARRAY_JOB_ID="${SLURM_ARRAY_JOB_ID:-$SLURM_JOB_ID}"
export APPTAINERENV_SLURM_ARRAY_TASK_ID="${SLURM_ARRAY_TASK_ID:-1}"
export APPTAINERENV_SLURM_CPUS_PER_TASK="${SLURM_CPUS_PER_TASK:-1}"
export APPTAINERENV_SLURM_NPROCS="${SLURM_NPROCS:-${SLURM_CPUS_PER_TASK:-1}}"
export APPTAINERENV_BASH_ENV=/opt/viroxplore/module_compat.sh

exec apptainer exec --cleanenv \
    "${binds[@]}" \
    "$image" /bin/bash "$stage"
