#!/bin/bash
set -eu
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
py=${PYTHON:-python}
run_one(){
 "$py" generate.py "$1.json"
 if [[ "$1" == can ]];then "$py" verify.py ../cat-can;return;fi
 "$py" compare.py "$1.json"
 "$py" rgb_sweep.py "$1.json"
 for folder in "../$1" "../$1/adaptive" "../$1/rgb";do "$py" verify.py "$folder";done
 "$py" stability.py "$1"
}
if [[ "$1" == petites ]];then "$py" plan_tray.py;run_one petites
else
 "$py" plan_cans.py
 ids=()
 for k in beef-profile beef-pate ocean-pate can;do run_one "$k" > "$2/$k.log" 2>&1 & ids+=($!);done
 for i in "${ids[@]}";do wait "$i";done
 "$py" geometry_report.py
fi
