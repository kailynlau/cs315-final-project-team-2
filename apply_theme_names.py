"""
apply_theme_names.py -- run AFTER you have typed theme names into {group}_topics.csv.

    python3 apply_theme_names.py --group music

How to fill in {group}_topics.csv (column `your_theme_name`):
  * a short phrase for what viewers are doing/saying, e.g.  Asking what song is playing
  * topics that say the same thing: type the EXACT same name on each row (they get merged)
  * topics that are not about music (moderator notices, one character, etc.): type  NOT MUSIC
  * leave it blank only if you have not decided yet (shows up as "(unnamed)")

Reads : {group}_topics.csv, {group}_topic_assignments.csv
Writes: {group}_theme_summary.csv      one row per theme: size, shows, 3 example comments
        {group}_theme_assignments.csv  every comment with its theme (NOT MUSIC rows removed)
"""
import argparse
import re

import pandas as pd


def is_not_music(name):
    return bool(re.match(r"\s*(not (about )?music|junk)", name.lower()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="music", choices=["music", "control"])
    args = ap.parse_args()
    g = args.group

    topics = pd.read_csv(f"{g}_topics.csv").fillna("")
    a = pd.read_csv(f"{g}_topic_assignments.csv")
    names = {int(t): str(n).strip() for t, n in zip(topics["topic"], topics["your_theme_name"])}

    def theme(t):
        if t == -1:
            return "(no topic)"
        return names.get(int(t), "") or "(unnamed)"

    a["theme"] = a["topic"].map(theme)
    drop = a["theme"].map(is_not_music)
    print(f"{int(drop.sum()):,} comments in topics you marked NOT MUSIC were removed")
    a = a[~drop].copy()

    unnamed = sorted(topics.loc[topics["your_theme_name"].str.strip() == "", "topic"])
    if unnamed:
        print(f"\nWARNING: topics with no name yet: {unnamed}")

    special = {"(no topic)", "(unnamed)"}
    named = a[~a["theme"].isin(special)]
    print(f"{len(named):,} comments are in named themes; "
          f"{int((a['theme'] == '(no topic)').sum()):,} fit no topic; "
          f"{int((a['theme'] == '(unnamed)').sum()):,} are in unnamed topics")

    if named.empty:
        raise SystemExit("No named themes yet. Type a name for each topic in the `your_theme_name` "
                         f"column of {g}_topics.csv, save the file as CSV, and run this again.")

    shows = named.assign(show=named["show_names"].str.split("|")).explode("show")
    rows = []
    for th, d in named.groupby("theme"):
        sh = shows.loc[shows["theme"] == th, "show"].value_counts()
        ex = d.sample(min(3, len(d)), random_state=0)["text"].str.slice(0, 300).tolist()
        row = dict(theme=th, n_comments=len(d), pct_of_named=100 * len(d) / len(named),
                   n_topics_merged=d["topic"].nunique(),
                   topic_ids=" ".join(str(t) for t in sorted(d["topic"].unique())),
                   n_shows=len(sh), top_show=sh.index[0], top_show_share=sh.iloc[0] / sh.sum(),
                   pct_from_ost_threads=100 * (d["thread_type"] == "ost").mean())
        for i, e in enumerate(ex, 1):
            row[f"example_{i}"] = e
        rows.append(row)
    summary = pd.DataFrame(rows).sort_values("n_comments", ascending=False)

    summary.to_csv(f"{g}_theme_summary.csv", index=False, encoding="utf-8-sig")
    a.to_csv(f"{g}_theme_assignments.csv", index=False, encoding="utf-8-sig")

    pd.set_option("display.width", 200)
    print("\n", summary[["theme", "n_comments", "pct_of_named", "n_topics_merged", "n_shows",
                         "top_show_share"]].round(2).to_string(index=False))
    print(f"\nsaved {g}_theme_summary.csv and {g}_theme_assignments.csv")


if __name__ == "__main__":
    main()
