cd /d/mmuav_work/drones_tracker; export PYTHONDONTWRITEBYTECODE=1 TEMP='D:\mmuav_work\temp' TMP='D:\mmuav_work\temp' PYTHONWARNINGS=ignore
P=.venv/Scripts/python.exe; W=D:/mmuav_work/outputs/20261224-1525_compare_40
$P -m mmuav_eval.cli detect --out $W --workers 3 || exit 1
for t in mmasort botsort ocsort botsort_shipped ocsort_030; do $P -m mmuav_eval.cli track --tracker $t --out $W --workers 6 || exit 1; done
echo ALL STAGES FINISHED
