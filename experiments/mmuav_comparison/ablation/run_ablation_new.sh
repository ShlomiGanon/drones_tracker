cd /d/mmuav_work/drones_tracker; export PYTHONDONTWRITEBYTECODE=1 TEMP='D:\mmuav_work\temp' TMP='D:\mmuav_work\temp' PYTHONWARNINGS=ignore
A=$(cat /d/mmuav_work/temp/ablation_dir.txt); W=/d/mmuav_work/ablation_work

for r in KalmanFilter_OFF Association1_OFF Association3_OFF; do ( .venv/Scripts/python.exe -m mmuav_eval.ablation_six track --work D:/mmuav_work/ablation_work --run $r > $W/$r/run.log 2>&1; echo "$r exit $?: $(tail -1 $W/$r/run.log)" ) & done; wait
echo NEW RUNS ENDED
