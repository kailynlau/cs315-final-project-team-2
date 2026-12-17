"""
make_label_sample.py -- makes the two small files for the emotion-labeling step.

    python3 make_label_sample.py --group music

Reads : {group}_theme_assignments.csv   (from apply_theme_names.py)
Writes: label_sample.csv   ~30 comments per theme (id, theme, text). Upload this one.
        check_sample.csv   30 of those, WITHOUT themes, with blank columns for YOU to fill in
                           by hand BEFORE looking at anyone else's labels. Upload this too.

Long comments are cut down to the sentences that mention music (plus the first sentence),
so the music part is not lost when the comment is mostly about the plot.
"""
import argparse
import re

import pandas as pd

PER_THEME = 30
N_CHECK = 30


def excerpt(text, terms, limit=450):
    text = str(text)
    if len(text) <= limit:
        return text
    sents = re.split(r"(?<=[.!?])\s+", text)
    keys = [t for t in str(terms).split("|") if t]
    pat = re.compile("|".join(re.escape(k) for k in keys), re.I) if keys else None
    keep = [s for i, s in enumerate(sents) if i == 0 or (pat and pat.search(s))]
    out = " ... ".join(keep)
    return out[:limit] + ("..." if len(out) > limit else "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="music", choices=["music", "control"])
    args = ap.parse_args()
    g = args.group

    a = pd.read_csv(f"{g}_theme_assignments.csv")
    a = a[~a["theme"].isin(["(no topic)", "(unnamed)"])].copy()
    if a.empty:
        raise SystemExit("No named themes found. Run apply_theme_names.py first.")
    if "matched_terms" not in a.columns:
        a["matched_terms"] = ""

    s = pd.concat([d.sample(min(PER_THEME, len(d)), random_state=1)
                   for _, d in a.groupby("theme")]).reset_index(drop=True)
    s["sample_id"] = range(1, len(s) + 1)
    s["text_for_labeling"] = [excerpt(t, m) for t, m in zip(s["text"], s["matched_terms"])]
    s[["sample_id", "theme", "text_for_labeling"]].rename(
        columns={"text_for_labeling": "text"}).to_csv("label_sample.csv", index=False, encoding="utf-8-sig")

    chk = s.sample(min(N_CHECK, len(s)), random_state=7)[["sample_id", "text_for_labeling"]]
    chk = chk.rename(columns={"text_for_labeling": "text"}).sort_values("sample_id")
    for c in ("emotion", "music_focus", "links_music_to_story"):
        chk[c] = ""
    chk.to_csv("check_sample.csv", index=False, encoding="utf-8-sig")

    print(f"label_sample.csv: {len(s)} comments")
    print(s["theme"].value_counts().to_string())
    print(f"\ncheck_sample.csv: {len(chk)} comments for you to label by hand")


if __name__ == "__main__":
    main()
