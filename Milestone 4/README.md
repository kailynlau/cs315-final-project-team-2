# RQ3: How viewers discuss music in music-centered K-dramas

Data come from Reddit threads in the K-drama corpus provided by Professor Eni Mustafaraj. The corpus itself is not included in this repository.

| File | Description |
|---|---|
| `app_threads_music.py`, `app_threads_control.py` | Streamlit search apps used to collect threads and comments, one per drama group. Adapted from the original KDRAMA Reddit Search Engine app (`app_threads_v2.py`) by Professor Eni Mustafaraj |
| `make_show_titles.py`, `show_titles.csv` | Builds the table of English, Korean and alternate titles and cast names for the 122 dramas (58 music-centered, 64 control) |
| `prepare_comments.py` | Cleans the collected comments and keeps music-related ones (keyword filter, title and cast masking, cap of 400 comments per drama) |
| `topic_model.py` | Phase 1: BERTopic on the music comments (MiniLM embeddings, UMAP, HDBSCAN). Settings are saved in `music_topic_params.json` |
| `apply_theme_names.py`, `music_topics.csv` | Merges and names the BERTopic topics as 7 themes |
| `music_theme_summary.csv` | Size, top shows and example comments for each of the 7 themes |
| `make_label_sample.py` | Draws the 30-per-theme sample used for hand and AI coding |
| `classify_ost_themes.py`, `run_ost_classify.sbatch` | Phase 2: labels all comments tagged `ost_music_narrative` (67,601) with Qwen2.5-14B-Instruct using vLLM on the university cluster. Adapted from `classify_characters.py` by Professor Eni Mustafaraj |
| `compare_to_bertopic.py` | Compares Qwen's themes with the BERTopic themes and writes the disagreements for human review |

Comment-level data files are not included because the corpus belongs to the course.
