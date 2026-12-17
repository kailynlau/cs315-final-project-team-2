# Beyond the Soundtrack: Exploring the Interaction Between Music, Narrative, and Audience Reception in K-Dramas
## CS315, Fall 2026 - Kailyn, Anisa, Sophia

## Project Overview

This project explores the relationship between music, storytelling, and audience engagement in Korean television dramas (K-dramas). In particular, we examine whether dramas that place music at the center of their narratives differ from those that use music primarily as background accompaniment, and how viewers respond to music in these shows. Our project combines quantitative analysis of soundtrack popularity and audience engagement with qualitative analysis of online discussions to investigate how music contributes to the K-drama viewing experience.

## Research Questions

1. **RQ1:** To what extent is the popularity (streams, views, etc.) of original soundtracks associated with music-centered Ko-
rean dramas?
2. **RQ2:** Within music-centered Korean dramas, do OST tracks that characters perform on screen (diegetically) gain more popularity than tracks used as background music (non-diegetically)?
3. **RQ3:** How do viewers discuss the role of music in music-centered Korean dramas, and what themes emerge in their responses
regarding the relationship between music, storytelling, and emotional engagement?

## Repository Structure

### Datasets

The collected datasets live in top-level `dataset*` folders:

- **`dataset1_mdl/`** — MyDramaList (MDL) scrape for the 220-drama analysis sample (110 music-centered, 110 control).
  - `sample_full.csv` — the full sample with music-relevant tag/genre flags and group assignments; `sample_music.csv`, `sample_control.csv`, and `sample_ambiguous.csv` are the component draws.
  - `kdramas_mdl_scrape.csv` / `kdramas_mdl_scrape_raw.csv` — parsed drama metadata for the whole sample.
  - `mdl_html/music/` and `mdl_html/control/` — cached raw HTML pages (gitignored).
  - `mdl_manifest.csv`, `mdl_url_map.csv` — records of which pages were fetched and from where.
- **`dataset2_mediawiki/`** — Wiki Addicts (`wiki.d-addicts.com`) scrape for show, OST, and actor pages.
  - `raw_html/` — cached HTML organized into `shows/`, `osts/`, and `actors/` subdirectories, with `manifest.csv`, `missing_show_pages.csv`, and `not_found_cache.json` tracking results (gitignored).
  - `dramas_with_show_pages.csv`, `dramas_with_show_ost_pages.csv`, `dramas_with_show_ost_actor_pages.csv`, `drama_summary.csv` — per-drama coverage summaries.
- **`dataset3_netflix/`** — Netflix Global Top 10 weekly rankings (`all-weeks-global.tsv`), used as a supplementary measure of overall drama viewership.
- **`dataset4_streaming/`** — OST track inventory and cross-platform popularity data.
  - `ost_tracks.csv` — one row per OST track parsed from Wiki Addicts pages.
  - `circle.csv`, `kworb.csv`, `youtube.csv` — platform chart/streaming data (Circle Chart, Spotify via Kworb, YouTube).
  - `master_track_popularity.csv` — track-level master table joining the OST inventory to platform metrics.
  - `drama_level_popularity.csv`, `group_popularity_comparison.csv`, `platform_coverage_summary.csv` — drama-level medians, music-vs-control comparisons, and per-platform coverage.

### Analysis sample

- **`final_drama_set.csv`** — the final set of 94 dramas (47 music-centered, 47 control) for which Wiki Addicts show and OST pages were found, with per-drama page-status columns.

### Milestones

#### Milestone 2: Initial Dataset

Contains the initial dataset provided by Professor Eni Mustafaraj as a CSV export of a Google Sheet, along with an early notebook created by Sophia to identify potentially relevant dramas.

The dataset includes information such as:

- Drama titles in English and Korean
- Release year and original network
- Popularity rankings, scores, votes, and watchers
- Genres, episode counts, and tags
- Cast and production information
- Air dates, duration, content rating, and summaries
- Related content and alternate titles

The original discovery notebook is retained for reference, but we are *no longer* using this notebook for identifying music-centered dramas.

#### Milestone 3: MDL Data Collection (superseded)

Early attempts to identify music-centered dramas on MyDramaList. These notebooks are marked `(old)` and were replaced by the `dataset1_mdl`/`dataset2_mediawiki` pipeline built in Milestone 4:

1. `m3_1` — identify 100–150 music-centered dramas via MDL tag IDs (`mdl_tag_ids.json`), saving candidates to `mdl_music_kdrama_candidates.csv`
2. `m3_2` — partner notebook manually reviewing candidates into `mdl_music_kdrama_cleaned.csv`
3. `m3_3` — scrape DramaWiki pages into `raw_html/` with a `manifest.csv`
4. `m3_4` — partner notebook manually reviewing scraped dramas

#### Milestone 4: Final Samples, Wiki Scrape, and RQ3 Analysis

Kailyn rebuilt the music-vs-control samples on top of `dataset1_mdl`, scraped Wiki Addicts into `dataset2_mediawiki`, checked Netflix overlap (`dataset3_netflix`). Sophia also ran the full RQ3 pipeline on Reddit comments.

- `m4_1_mdl_datasets_take_2_kailyn.ipynb` — builds the final 220-drama sample (110 music / 110 control) with music-relevance flags
- `m4_2_dramawiki_raw_html_take_2_kailyn.ipynb` — downloads Wiki Addicts HTML into `dataset2_mediawiki/raw_html/`
- `m4_3_netflix.ipynb` — matches the sample against Netflix Global Top 10 data
- `kdramas_mdl_scrape_final.csv`, `MediaWiki_success.csv`, `scrape_check.csv`, `check_sample.csv` — intermediate sample/tracking tables
- `show_titles.csv`, `make_show_titles.py` — English/Korean/alternate titles and cast names for thread search
- `app_threads_music.py`, `app_threads_control.py` — Streamlit apps used to collect Reddit threads and comments per drama group
- `prepare_comments.py` — cleans collected comments, keeps music-related ones, masks titles/cast, caps at 400 comments per drama
- `topic_model.py`, `music_topic_params.json` — BERTopic phase (MiniLM embeddings, UMAP, HDBSCAN)
- `apply_theme_names.py`, `music_topics.csv`, `music_theme_summary.csv` — merges and names the BERTopic topics as 7 themes
- `make_label_sample.py` — draws the 30-per-theme sample for hand and AI coding
- `classify_ost_themes.py`, `run_ost_classify.sbatch` — Qwen2.5-14B-Instruct labeling of `ost_music_narrative` comments via vLLM on the university cluster
- `compare_to_bertopic.py` — compares Qwen themes against BERTopic themes
- `parsed/` — parsed Wiki Addicts tables (`shows.csv`, `ost_tracks.csv`, `ost_releases.csv`, `ost_insert_songs.csv`, `actors.csv`, `show_cast.csv`, `actor_credits.csv`, `show_credits.csv`)

#### Milestone 5: OST Popularity Analysis

- `m5_1_ost_popularity_analysis_kailyn.ipynb` — compares track-level OST popularity across music-centered and control dramas using the `dataset4_streaming` platform data (Circle, Spotify, YouTube), with drama-level medians as the primary group comparison.

### Root-level files

- `requirements.txt` — Python dependencies for the notebooks and scripts
- `topic_model.py`, `prepare_comments.py`, `apply_theme_names.py` — copies of the Milestone 4 scripts (identical to `Milestone 4/` versions)

## Data Collection and Analysis

The project uses multiple sources to examine different aspects of K-drama music and audience reception.

| Source | Purpose |
|---|---|
| MyDramaList (MDL) | Identify candidate dramas and collect drama-level metadata (`dataset1_mdl`) |
| Wiki Addicts (wiki.d-addicts.com) | Collect drama synopses, cast-character mappings, OST information, and actor profiles (`dataset2_mediawiki`) |
| Netflix Global Top 10 | Supplementary measure of overall drama viewership (`dataset3_netflix`) - was ultimately discarded |
| Circle Chart, Spotify (via Kworb), YouTube | Track-level OST popularity metrics (`dataset4_streaming`) |
| Reddit discussions (course corpus) | Analyze how viewers describe music's role in storytelling and emotional engagement (Milestone 4) |

**Note:** Diegetic and non-diegetic classifications follow the project's definitions! In this project, diegetic songs refer specifically to songs performed by characters on screen, while non-diegetic songs refer to background OST tracks.

**Note:** Comment-level Reddit data and cached HTML pages are not included in this repository (the Reddit corpus belongs to the course; HTML caches are gitignored).

## Methodology

The project follows a mixed-methods approach:

- **Quantitative analysis:** Compare OST popularity and audience engagement across music-centered and non-music-centered dramas (Milestone 5, `dataset4_streaming`), as well as between different types of songs within music-centered dramas.
- **Qualitative analysis:** Examine online audience discussions to identify recurring themes in how viewers perceive music's contribution to the narrative and emotional experience (Milestone 4).
- **Comparative analysis:** Investigate whether the narrative prominence and use of music correspond with differences in soundtrack engagement.