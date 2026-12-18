# RQ3: How viewers talk about music in music-centered K-dramas

This folder holds everything behind our answer to RQ3 (RQ1 and RQ2 are in the other folders of the repo). We worked in two passes: `bert/` finds the themes in about 3,650 Reddit comments, and `qwen/` checks whether those themes still hold when an AI model labels 67,595 comments.

Start with the two notebooks, `bert/rq3_bertopic.ipynb` and `qwen/rq3_qwen.ipynb`. They explain each step in plain words and show the results. The `.py` files next to them are the scripts that made the data, and each `data/` folder has the saved results.

The Reddit comments belong to Professor Mustafaraj's course corpus, so they are not here. The data files only have comment IDs and labels (no comment text or usernames), which means the notebooks run as they are, but the scripts that read the corpus need the original database.
