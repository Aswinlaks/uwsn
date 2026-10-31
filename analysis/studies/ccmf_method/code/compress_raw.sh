#!/bin/sh
# Lossless in-place gzip of one raw simulation file. The original is removed only after the decompressed copy matches
# its md5 and the compressed file has been flushed to disk; "<md5>  <path>" is appended to
# <study>/RAW_MD5_BEFORE_COMPRESSION.md5 (paths relative to <study>) before the original is removed.
# Restore a study: cd <study>; gunzip -r sims; md5sum -c RAW_MD5_BEFORE_COMPRESSION.md5
# Usage: compress_raw.sh <study_dir> <path_relative_to_study_dir>
set -eu
cd "$1"; f=$2
[ -e ../STOP_COMPRESSION ] && exit 0
[ -e "$f.gz" ] && { echo "exists: $f.gz" >> COMPRESSION_ERRORS.txt; exit 1; }
m=$(md5sum < "$f" | cut -d' ' -f1)
gzip -6 -k "$f"
v=$(gzip -dc "$f.gz" | md5sum | cut -d' ' -f1)
if [ "$m" = "$v" ]; then
    sync "$f.gz"
    echo "$m  $f" >> RAW_MD5_BEFORE_COMPRESSION.md5
    rm -f "$f"
else
    rm "$f.gz"
    echo "md5 mismatch: $f" >> COMPRESSION_ERRORS.txt
    exit 1
fi
