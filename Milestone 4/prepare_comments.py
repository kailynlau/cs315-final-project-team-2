"""
prepare_comments.py -- Step 3: clean the collected comments and keep the ones
that talk about music. Reads the database a Streamlit app wrote.

    python prepare_comments.py --group music
    python prepare_comments.py --group control
    python prepare_comments.py --group music --cap-per-show 300   # optional cap

Reads : {group}_kdrama_threads.duckdb  (table `comments`, `threads`)
        show_titles.csv                (so show titles can be ignored by the music filter)
Writes: {group}_music_comments.csv     (cleaned, music-related, one row per comment)
        {group}_excluded_sample.csv    (200 random comments the filter REJECTED -- read these!)
"""
import argparse
import re
from collections import Counter

import duckdb
import pandas as pd

URL_RE = re.compile(r"https?://\S+|www\.\S+")
BOT_AUTHORS = {"automoderator", "[deleted]", "[removed]"}
# moderator boilerplate ("your post has been removed ... modmail")
MOD_RE = re.compile(r"modmail|message the moderators|(?:your|this) (?:post|comment|submission) "
                    r"(?:has been|was) removed|(?:has been|was) removed (?:by|because|for)", re.I)
# Korean names that contain music words: "Song-hwa", "Song Hye Kyo", "Sung-jae", "Tae-sung"
NAME_RE = re.compile(r"\b(?:Song|Sung)(?:-[A-Za-z]+|\s+[A-Z][a-z]+)"       # Song-hwa, Song Hye Kyo
                     r"|\b[A-Z][a-z]+-(?:[Ss]ong|[Ss]ung)\b")              # Tae-sung, Eun-sung

# Starting list. "score", "theme", "performance", "stage", "track" are left out on
# purpose: in K-drama talk they mostly mean rating / theme of the show / acting.
MUSIC_WORDS = [
    "ost", "osts", "soundtrack", "soundtracks", "song", "songs", "music", "bgm",
    "sing", "sings", "sang", "sung", "singing", "singer", "singers",
    "lyric", "lyrics", "vocal", "vocals", "melody", "melodies", "instrumental",
    "composer", "ballad", "piano", "violin", "cello", "guitar", "concert",
    "album", "playlist", "spotify", "chorus", "band", "orchestra", "choir",
]
MUSIC_RE = re.compile(r"(?<![A-Za-z])(?:" + "|".join(MUSIC_WORDS) + r")(?![A-Za-z])", re.I)


def pick(cols, options):
    return next((o for o in options if o in cols), None)


def mostly_english(t):
    letters = [c for c in t if c.isalpha()]
    return bool(letters) and sum(c.isascii() for c in letters) / len(letters) >= 0.9


def title_regex(group):
    """Show titles are removed before keyword matching, so 'Hospital Playlist'
    or 'Wish You: Your Melody From My Heart' don't count as music talk."""
    s = pd.read_csv("show_titles.csv").fillna("")
    s = s[s["group"] == group]
    titles = [t for t in list(s["title"]) + list(s["title_korean"]) if t]
    if "cast" in s.columns:   # full actor names, e.g. "Song Joong Ki"
        titles += [n for cell in s["cast"] for n in cell.split("|") if " " in n.strip()]
    titles = sorted(set(titles), key=len, reverse=True)
    return re.compile("|".join(re.escape(t) for t in titles), re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="music", choices=["music", "control"])
    ap.add_argument("--min-words", type=int, default=5)
    ap.add_argument("--cap-per-show", type=int, default=None)
    args = ap.parse_args()
    g = args.group

    con = duckdb.connect(f"{g}_kdrama_threads.duckdb", read_only=True)
    df = con.execute("SELECT * FROM comments").fetchdf()
    thread_total = con.execute(
        "SELECT SUM(comment_count) FROM (SELECT DISTINCT thread_identifier, comment_count FROM threads)"
    ).fetchone()[0]
    con.close()

    cols = set(df.columns)
    print("comment columns:", sorted(cols))
    c_id = pick(cols, ["comment_id", "id", "comment_identifier", "name"])
    c_author = pick(cols, ["comment_author", "author", "author_code", "user"])
    c_score = pick(cols, ["comment_score", "score"])
    print(f"\nrows in comments table: {len(df):,}  "
          f"(threads report {int(thread_total or 0):,} comments in total; if the table has far "
          f"fewer, the database holds only part of each thread)")

    # 1. deleted / removed / bots
    body = df["comment_body"].fillna("")
    keep = ~body.str.strip().str.lower().isin(["[deleted]", "[removed]", ""])
    if c_author:
        keep &= ~df[c_author].astype(str).str.lower().isin(BOT_AUTHORS)
    keep &= ~body.str.contains(r"\bi am a bot\b", case=False, regex=True)
    is_mod = body.str.contains(MOD_RE)
    keep &= ~is_mod
    df = df[keep].copy()
    print(f"after removing deleted/removed/bots/moderator notices: {len(df):,}  "
          f"({int(is_mod.sum()):,} moderator notices)")

    # 2. clean text: drop quoted lines (> ...) and URLs
    def clean(t):
        t = "\n".join(l for l in str(t).splitlines() if not l.lstrip().startswith(">"))
        return re.sub(r"\s+", " ", URL_RE.sub(" ", t)).strip()
    df["text"] = df["comment_body"].map(clean)

    # 3. too short, not English
    df = df[df["text"].str.split().str.len() >= args.min_words]
    print(f"after dropping comments under {args.min_words} words: {len(df):,}")
    df = df[df["text"].map(mostly_english)]
    print(f"after keeping mostly-English comments: {len(df):,}")

    # 4. one row per comment. A thread matched to 2 shows (e.g. 'Miracle' and
    #    'The Miracle') appears twice; keep one row and list both shows.
    key = [c_id] if c_id else ["thread_identifier", "comment_body"]
    shows = df.groupby(key)["show_name"].agg(lambda s: "|".join(sorted(set(s)))).rename("show_names")
    df = df.drop_duplicates(key).merge(shows, left_on=key, right_index=True)
    df["n_shows"] = df["show_names"].str.count(r"\|") + 1
    print(f"after one row per comment: {len(df):,}  "
          f"({(df['n_shows'] > 1).sum():,} tied to more than one show title)")

    # 5. music filter (show titles removed first)
    tre = title_regex(g)
    match_raw = df["text"].map(lambda t: tre.sub(" ", t))
    match_text = match_raw.map(lambda t: NAME_RE.sub(" ", t))
    n_collide = int((match_raw.map(lambda t: bool(MUSIC_RE.search(t)))
                     & ~match_text.map(lambda t: bool(MUSIC_RE.search(t)))).sum())
    print(f"removed {n_collide:,} false 'music' hits caused by names like Song-hwa / Sung-jae")
    hits = match_text.map(lambda t: [m.lower() for m in MUSIC_RE.findall(t)])
    df["matched_terms"] = hits.map(lambda h: "|".join(sorted(set(h))))
    is_music = hits.map(len) > 0

    excluded = df[~is_music]
    excluded.sample(min(200, len(excluded)), random_state=0).to_csv(
        f"{g}_excluded_sample.csv", index=False, encoding="utf-8-sig")
    out = df[is_music].copy()
    print(f"\nmusic-related comments: {len(out):,} of {len(df):,} ({len(out)/max(len(df),1):.1%})")

    # 6. optional per-show cap, so a few huge shows don't dominate the topics
    if args.cap_per_show:
        out = (out.groupby("show_names", group_keys=False)
                  .apply(lambda d: d.sample(min(len(d), args.cap_per_show), random_state=0)))
        print(f"after capping at {args.cap_per_show} per show: {len(out):,}")

    # reports
    per_show = out.assign(show=out["show_names"].str.split("|")).explode("show")
    print("\ncomments per show (top 10):\n", per_show["show"].value_counts().head(10).to_string())
    print("shows with music comments:", per_show["show"].nunique())
    print("\nby thread type:\n", out["thread_type"].value_counts().to_string())
    kw = Counter(t for ts in out["matched_terms"] for t in ts.split("|"))
    print("\nkeywords driving the filter:", kw.most_common(12))

    keep_cols = [c for c in [c_id, "thread_identifier", "show_names", "n_shows", "thread_type",
                             c_author, c_score, "matched_terms", "text"] if c]
    out[keep_cols].to_csv(f"{g}_music_comments.csv", index=False, encoding="utf-8-sig")
    print(f"\nsaved {g}_music_comments.csv and {g}_excluded_sample.csv")


if __name__ == "__main__":
    main()
