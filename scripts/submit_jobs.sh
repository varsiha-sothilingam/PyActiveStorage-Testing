#!/bin/bash

#SBATCH --job-name=concurrency_testing
#SBATCH --account=ncas_cms
#SBATCH --partition=standard
#SBATCH --qos=standard
#SBATCH --time=04:00:00
#SBATCH --reservation=varsiha

# Run 30 identical tests concurrently.
# %30 allows up to 30 array tasks to run at the same time.
#SBATCH --array=1-30%30
#SBATCH --cpus-per-task=1

#SBATCH --output=/home/users/varsiha/PyActiveStorage-Testing/maxThreadsTesting/logs-sameDataSize-nocache/log_%A_%a.out
#SBATCH --error=/home/users/varsiha/PyActiveStorage-Testing/maxThreadsTesting/logs-sameDataSize-nocache/log_%A_%a.err


echo "------------------------------------------------"
echo "Job ID:          $SLURM_JOB_ID"
echo "Array Job ID:    $SLURM_ARRAY_JOB_ID"
echo "Array Task ID:   $SLURM_ARRAY_TASK_ID"
echo "Host:            $(hostname)"
echo "Start Time:      $(date)"
echo "------------------------------------------------"


source ~/miniconda3/etc/profile.d/conda.sh
conda activate activestorage

export PYTHONWARNINGS="ignore:Unverified HTTPS request"

# Fixed values
MT=30
SLICE=0


RESULT_DIR=/home/users/varsiha/PyActiveStorage-Testing/maxThreadsTesting/results-sameDataSize-nocache

# Each array task gets its own result file.
RESULT_FILE="${RESULT_DIR}/timings_${SLURM_ARRAY_JOB_ID}_task_${SLURM_ARRAY_TASK_ID}_mt_${MT}.csv"


# CSV header
echo "slice,runtime_seconds,cpu_percentage,max_rss_kb,user_time_secs,system_time_secs,voluntary_ctx_switches,involuntary_ctx_switches" > "${RESULT_FILE}"


echo "Test ${SLURM_ARRAY_TASK_ID}/30"
echo "Testing max_threads=${MT}"
echo "Testing slice=${SLICE}"
echo "Result file=${RESULT_FILE}"


# Run test
/usr/bin/time \
    -f "${SLICE},%e,%P,%M,%U,%S,%w,%c" \
    -a \
    -o "${RESULT_FILE}" \
    python scripts/run_new_tenancy.py \
        --maxThreads "${MT}" \
        --slice "${SLICE}"


echo "Slice ${SLICE} completed at $(date)."


echo "------------------------------------------------"
echo "Job Finished at $(date)"
echo "Array Task ID: ${SLURM_ARRAY_TASK_ID}"
echo "Results written to:"
echo "${RESULT_FILE}"
echo "------------------------------------------------"