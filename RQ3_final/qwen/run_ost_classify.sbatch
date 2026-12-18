#!/bin/bash
# TEMPLATE. Do not guess the lines marked CHANGE: copy the #SBATCH header and the
# environment/module lines from the sbatch file your professor's class script uses
# (look in /home/shared/cs315/character-discussion for a *.sbatch or *.sh file).
#SBATCH --job-name=ost_classify
#SBATCH --output=ost_%j.out
#SBATCH --gres=gpu:1                 # CHANGE if your cluster names GPUs differently
#SBATCH --time=04:00:00              # smoke test needs ~30 min; the full run ~3 h
#SBATCH --partition=CHANGE_ME        # copy from the professor's file
#SBATCH --mem=64G

# CHANGE: copy the module load / conda activate lines from the professor's file, e.g.
# module load ...
# source activate ...

cd "$HOME/ost"        # the folder where you put classify_ost_themes.py

# 1) SMOKE TEST (run this first):
python classify_ost_themes.py --smoke_test 1000 --ids_csv music_theme_assignments.csv

# 2) FULL RUN (comment out the smoke test above and use these instead):
# python classify_ost_themes.py --shard_id 0 --num_shards 1
# python classify_ost_themes.py --merge_only --num_shards 1
