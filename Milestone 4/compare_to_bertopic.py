"""
compare_to_bertopic.py -- run on your laptop (or the cluster) after the smoke test.

Compares Qwen's themes with our BERTopic themes for the same comments and writes the
disagreements to a CSV for you and your partner to review (about 15 each).

  python compare_to_bertopic.py --smoke smoke_test_1000_labels.csv --ours music_theme_assignments.csv
"""
import argparse
import re

import pandas as pd

# our BERTopic theme name -> the tag Qwen uses
MAP = {
    "Music praised as one part of a drama's overall appeal": "music_in_overall_appeal",
    "Actors' real singing voices and singing as plot": "real_singing_or_singing_as_plot",
    "Asking what song is playing": "asking_what_song",
    "Classical music, instruments, and realistic musicianship": "classical_instruments_musicianship",
    "OST praise and where to listen": "ost_praise_where_to_listen",
    "Fictional bands: wanting real songs and concerts": "fictional_band_wants_real_music",
    "Loving a specific song: catchy, stuck in my head": "love_specific_song",
}
norm = lambda x: re.sub(r"^t[1-3]_", "", str(x))

ap = argparse.ArgumentParser()
ap.add_argument("--smoke", required=True)
ap.add_argument("--ours", required=True)
ap.add_argument("--id_col", default=None, help="id column in our file (auto-detected)")
a = ap.parse_args()

q = pd.read_csv(a.smoke)
o = pd.read_csv(a.ours)
idc = a.id_col or next(c for c in ["comment_id", "id", "comment_identifier", "name"] if c in o.columns)
o["key"] = o[idc].map(norm)
q["key"] = q["doc_id"].map(norm)
o = o[o["theme"].isin(MAP)].copy()
o["our_tag"] = o["theme"].map(MAP)

m = q.merge(o[["key", "theme", "our_tag"]], on="key", how="inner")
if m.empty:
    raise SystemExit("No overlap: the ids do not match. Send Claude a few doc_id and comment_id values.")
m["qwen_has_our_theme"] = [t in str(s).split("|") for t, s in zip(m["our_tag"], m["themes"])]
print(f"{len(m)} comments in both. Qwen's themes include our BERTopic theme for "
      f"{m['qwen_has_our_theme'].mean():.0%} of them")
print(m.groupby("theme")["qwen_has_our_theme"].agg(["mean", "size"]).round(2).to_string())

bad = m[~m["qwen_has_our_theme"]][["doc_id", "theme", "themes", "emotion", "target_text"]]
bad = bad.rename(columns={"theme": "bertopic_theme", "themes": "qwen_themes"})
bad["who_is_right (bertopic/qwen/both/neither)"] = ""
bad.to_csv("disagreements_to_review.csv", index=False, encoding="utf-8-sig")
print(f"\nwrote disagreements_to_review.csv ({len(bad)} rows): split it between you and your partner")
