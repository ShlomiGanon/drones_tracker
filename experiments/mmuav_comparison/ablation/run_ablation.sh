cd /d/mmuav_work/drones_tracker; export PYTHONDONTWRITEBYTECODE=1 TEMP='D:\mmuav_work\temp' TMP='D:\mmuav_work\temp' PYTHONWARNINGS=ignore
A=$(cat /d/mmuav_work/temp/ablation_dir.txt)
for r in 1_MREID_OFF 2_A2_OFF 3_AREID_OFF; do mkdir -p $A/$r/logs; .venv/Scripts/python.exe -m mmuav_eval.ablation track --out $A --run $r > $A/$r/logs/run.log 2>&1 || { echo "STOPPED $r"; exit 1; }; tail -1 $A/$r/logs/run.log; done
echo ALL RUNS FINISHED
