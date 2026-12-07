#!/usr/bin/env bash
export PYTHONWARNINGS="ignore:Unverified HTTPS request"
python scripts/run_new_tenancy.py --maxThreads 30 --slice 100 3>&1 1>>"reduceChunkTimes-s3-noReductionist-f_reduce_chunk-$(date +%Y%m%d-%H%M%S).output" 2>&1
