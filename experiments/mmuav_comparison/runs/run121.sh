cd /d/mmuav_work/drones_tracker; export PYTHONDONTWRITEBYTECODE=1 TEMP='D:\mmuav_work\temp' TMP='D:\mmuav_work\temp' PYTHONWARNINGS=ignore
P=.venv/Scripts/python.exe; W=D:/mmuav_work/outputs/20261224-1715_compare_121; S=https://www.modelscope.cn/datasets/JinjieGu/MM-UAV/resolve/master
/d/mmuav_work/python310/python.exe -I mmuav_eval/fetch_sequences.py get $S --cache D:/mmuav_work/data/cache --seqs mmuav_eval/configs/rest_seqs.txt --out D:/mmuav_work/data > /d/mmuav_work/notes/get81.log 2>&1 || { echo "STOPPED download"; exit 1; }
$P -m mmuav_eval.check_data 121 || { echo "STOPPED data check"; exit 1; }
$P -m mmuav_eval.cli detect --out $W --fixed-list 121 --workers 3 || { echo "STOPPED detection"; exit 1; }
for t in mmasort botsort ocsort botsort_shipped ocsort_030; do $P -m mmuav_eval.cli track --tracker $t --out $W --fixed-list 121 --workers 6 || { echo "STOPPED $t"; exit 1; }; done
echo ALL STAGES FINISHED
