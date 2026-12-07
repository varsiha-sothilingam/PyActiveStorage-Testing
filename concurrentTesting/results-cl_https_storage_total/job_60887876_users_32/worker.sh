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

