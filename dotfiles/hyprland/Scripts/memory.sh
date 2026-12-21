#!/usr/bin/env bash
# One-shot memory use; exclude reclaimable cache (MemAvailable).
awk '/^MemTotal:/ {total=$2} /^MemAvailable:/ {available=$2; have_available=1}
END {if (total>0 && have_available && available>=0 && available<=total) printf "%.1f / %.1f GiB\n",(total-available)/1048576,total/1048576; else print "N/A"}' /proc/meminfo
