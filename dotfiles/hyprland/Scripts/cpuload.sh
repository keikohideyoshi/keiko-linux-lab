#!/usr/bin/env bash
# One-shot CPU load from two /proc/stat samples.
set -u
read_cpu() {
    awk '/^cpu / {idle=$5+$6; total=0; for(i=2;i<=9;i++)total+=$i; printf "%.0f %.0f\n",total,idle; exit}' /proc/stat
}
read -r t1 i1 < <(read_cpu)
sleep 0.5
read -r t2 i2 < <(read_cpu)
if [[ "${t1:-}" =~ ^[0-9]+$ && "${t2:-}" =~ ^[0-9]+$ && "${i1:-}" =~ ^[0-9]+$ && "${i2:-}" =~ ^[0-9]+$ ]] && ((t2>t1 && i2>=i1 && i2-i1<=t2-t1)); then
    printf '%d%%\n' "$((100*(t2-t1-i2+i1)/(t2-t1)))"
else
    printf 'N/A\n'
fi
