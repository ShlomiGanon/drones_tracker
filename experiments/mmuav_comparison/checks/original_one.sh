# original authors' loop on one sequence, staged with hard links
set -e
S=$1; W=/d/mmuav_work/temp/equal_$S; mkdir -p $W/test/seq01
/d/mmuav_work/python310/python.exe -I - $S <<'P'
import os,sys
s=sys.argv[1]; a=f'D:/mmuav_work/data/MMMUAV/test/{s}'; b=f'D:/mmuav_work/temp/equal_{s}/test/seq01'
for d in ('rgb_frame','ir_frame','event_frame'):
    os.makedirs(f'{b}/{d}',exist_ok=True)
    for n in os.listdir(f'{a}/{d}'):
        if not os.path.exists(f'{b}/{d}/{n}'): os.link(f'{a}/{d}/{n}',f'{b}/{d}/{n}')
P
cd /d/mmuav_work/drones_tracker/repo; export PYTHONDONTWRITEBYTECODE=1
time ../.venv/Scripts/python.exe -m mmuav_adapter.tracker_run --data-path D:/mmuav_work/temp/equal_$S --use-event --device gpu > /d/mmuav_work/notes/original_$S.log 2>&1
tail -5 /d/mmuav_work/notes/original_$S.log
