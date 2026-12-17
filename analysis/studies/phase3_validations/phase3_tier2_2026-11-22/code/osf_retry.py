"""O.call with retries on OSF's intermittent gateway errors (502/503/504)."""
import sys, time
import osf_register as O
def call(*a, **k):
    for i in range(6):
        try:
            return O.call(*a, **k)
        except SystemExit as e:
            if any(f"HTTP {c}" in str(e) for c in (502, 503, 504)) and i < 5:
                time.sleep(5 * (i + 1)); continue
            raise
