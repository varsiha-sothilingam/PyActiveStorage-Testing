#!/bin/bash

#SBATCH --job-name=concurrent_testing
#SBATCH --account=ncas_cms
#SBATCH --partition=standard
#SBATCH --qos=high
#SBATCH --time=04:00:00
#SBATCH --reservation=varsiha
#SBATCH --ntasks=48
#SBATCH --cpus-per-task=1
#SBATCH --mem=1000G

#SBATCH --output=/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/logs-concurrent-test/concurrent-test_%j.out
#SBATCH --error=/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/logs-concurrent-test/concurrent-test_%j.err

# ============================================================
# EXPERIMENT CONFIGURATION
# ============================================================

# Number of concurrent users/requests.
# Change this to 1, 2, 4, 8, 16, 32, 48, 64, 96

NUM_USERS=48
# Fixed workload
SLICE=100

# One request / one Python thread per user
MAX_THREADS=30

# ============================================================
# DIRECTORIES
# ============================================================

RESULT_DIR=/home/users/varsiha/PyActiveStorage-Testing/concurrentTesting/results-cacheTesting-cl-s3-chunktimes
mkdir -p "${RESULT_DIR}"

# Each experiment gets its own directory.
EXPERIMENT_DIR="${RESULT_DIR}/job_${SLURM_JOB_ID}_users_${NUM_USERS}"

mkdir -p "${EXPERIMENT_DIR}"

echo "============================================================"
echo "Concurrent user experiment"
echo "============================================================"
echo "Slurm Job ID:       ${SLURM_JOB_ID}"
echo "Host:               $(hostname)"
echo "Number of users:    ${NUM_USERS}"
echo "Slice:              ${SLICE}"
echo "Threads per user:   ${MAX_THREADS}"
echo "CPUs allocated:     ${SLURM_CPUS_PER_TASK}"
echo "Experiment dir:     ${EXPERIMENT_DIR}"
echo "Start time:         $(date)"
echo "============================================================"

# ============================================================
# ENVIRONMENT
# ============================================================

source ~/miniconda3/etc/profile.d/conda.sh
conda activate activestorage

export PYTHONWARNINGS="ignore:Unverified HTTPS request"


# ============================================================
# CREATE THE WORKER SCRIPT
# ============================================================

WORKER_SCRIPT="${EXPERIMENT_DIR}/worker.sh"

cat > "${WORKER_SCRIPT}" << 'EOF'
#!/bin/bash

USER_ID=$1
NUM_USERS=$2
SLICE=$3
MAX_THREADS=$4
EXPERIMENT_DIR=$5

RESULT_FILE="${EXPERIMENT_DIR}/user_${USER_ID}.csv"

echo "slice,runtime_seconds,cpu_percentage,max_rss_kb,user_time_secs,system_time_secs,voluntary_ctx_switches,involuntary_ctx_switches" > "${RESULT_FILE}"


echo "[User ${USER_ID}] Ready at $(date +%s.%N)"


# ------------------------------------------------------------
# Barrier
#
# Every worker creates a READY file.
# Workers wait until every user has arrived.
# ------------------------------------------------------------

touch "${EXPERIMENT_DIR}/ready_${USER_ID}"


while true; do

    READY_COUNT=$(find "${EXPERIMENT_DIR}" \
        -maxdepth 1 \
        -name "ready_*" \
        -type f | wc -l)

    if [ "${READY_COUNT}" -ge "${NUM_USERS}" ]; then
        break
    fi

    sleep 0.01

done


# ------------------------------------------------------------
# Wait for the release signal.
#
# User 1 creates RELEASE after seeing all workers ready.
# ------------------------------------------------------------

if [ "${USER_ID}" -eq 1 ]; then

    touch "${EXPERIMENT_DIR}/RELEASE"

fi


# Everyone waits for RELEASE.
while [ ! -f "${EXPERIMENT_DIR}/RELEASE" ]; do
    sleep 0.001
done


# ------------------------------------------------------------
# IMPORTANT:
# Start measuring immediately after the barrier.
# ------------------------------------------------------------

START_TIME=$(date +%s.%N)

echo "[User ${USER_ID}] RELEASED at ${START_TIME}"


# ------------------------------------------------------------
# Execute exactly one request.
#
# maxThreads=1 means this user has one thread.
# ------------------------------------------------------------

/usr/bin/time \
    -f "${SLICE},%e,%P,%M,%U,%S,%w,%c" \
    -a \
    -o "${RESULT_FILE}" \
    python scripts/run_new_tenancy.py \
        --maxThreads "${MAX_THREADS}" \
        --slice "${SLICE}"


END_TIME=$(date +%s.%N)

echo "[User ${USER_ID}] Finished at ${END_TIME}"
echo "[User ${USER_ID}] Result: ${RESULT_FILE}"

EOF

chmod +x "${WORKER_SCRIPT}"


# ============================================================
# LAUNCH ALL USERS
# ============================================================

echo ""
echo "Launching ${NUM_USERS} concurrent users..."
echo ""


PIDS=()

for ((USER_ID=1; USER_ID<=NUM_USERS; USER_ID++)); do

    echo "Launching user ${USER_ID}/${NUM_USERS}"

    "${WORKER_SCRIPT}" \
        "${USER_ID}" \
        "${NUM_USERS}" \
        "${SLICE}" \
        "${MAX_THREADS}" \
        "${EXPERIMENT_DIR}" \
        > "${EXPERIMENT_DIR}/user_${USER_ID}.log" \
        2>&1 &

    PIDS+=($!)

done


# ============================================================
# WAIT FOR ALL USERS
# ============================================================

echo ""
echo "All ${NUM_USERS} users have been launched."
echo "Waiting for all users to finish..."
echo ""


FAILED=0

for PID in "${PIDS[@]}"; do

    if ! wait "${PID}"; then
        FAILED=$((FAILED + 1))
    fi

done


# ============================================================
# CLEANUP / SUMMARY
# ============================================================

echo ""
echo "============================================================"
echo "Experiment complete"
echo "============================================================"
echo "Slurm Job ID:       ${SLURM_JOB_ID}"
echo "Number of users:    ${NUM_USERS}"
echo "Slice:              ${SLICE}"
echo "Threads per user:   ${MAX_THREADS}"
echo "Failed processes:   ${FAILED}"
echo "Experiment dir:"
echo "${EXPERIMENT_DIR}"
echo "End time:           $(date)"
echo "============================================================"


echo ""
echo "Result files:"
ls -lh "${EXPERIMENT_DIR}"/user_*.csv
