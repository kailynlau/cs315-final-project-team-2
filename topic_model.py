"""
topic_model.py -- Step 4: cluster the music-related comments into topics.

    pip install bertopic sentence-transformers          (one time)
    python3 topic_model.py --group music

Reads : {group}_music_comments.csv   (from prepare_comments.py)
        show_titles.csv                (to mask show titles and cast names)
Writes: {group}_topic_viewer.html      <- OPEN THIS. Read each topic's comments and name it.
        {group}_topics.csv             one row per topic (size, shows, keywords, blank name column)
        {group}_topic_assignments.csv  every comment with its topic number
        {group}_topic_keywords.html    bar chart of keywords (like your prof's)
        {group}_topic_params.json      settings used, so you can report them

The topics are only groups of similar comments. The THEMES are what you decide
each group is about after reading it -- the viewer is built for that.

Useful knobs:
  --min-topic-size 40   smaller = more, finer topics; larger = fewer, broader ones
  --cluster-method leaf finer, more numerous topics (use if you get only a handful of topics)
  --nr-topics 12        merge down to about this many topics afterwards
  --reduce-outliers     push the "no topic" (-1) comments into their nearest topic
  --embedder tfidf      quick fallback without downloading the language model (lower quality)
"""
import argparse
import hashlib
import html
import json
import os
import re
from collections import Counter

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, CountVectorizer

from prepare_comments import MUSIC_WORDS

GENERIC = {  # words that say nothing about a theme; edit freely
    "drama", "dramas", "show", "shows", "episode", "episodes", "ep", "eps", "watch",
    "watched", "watching", "season", "korean", "kdrama", "kdramas", "really", "just",
    "like", "also", "think", "would", "one", "get", "got", "know", "tbh", "lol",
    "thread", "https", "www", "com", "amp", "ve", "don", "didn", "doesn", "isn",
}


def load_masks(group):
    """Show titles + cast names: masked out of the text before embedding, and their
    words kept out of the keyword lists (otherwise topics become 'Se-ri', 'Yoon', etc.)."""
    names = []
    st = pd.read_csv("show_titles.csv").fillna("")
    st = st[st["group"] == group]
    names += [t for t in list(st["title"]) + list(st["title_korean"]) if t]
    if "cast" in st.columns:
        # full names only: single stage names like "Joy" are also ordinary words
        names += [n for cell in st["cast"] for n in cell.split("|") if " " in n.strip()]
    else:
        print("show_titles.csv has no 'cast' column: cast names will not be masked "
              "(rerun make_show_titles.py or download the newest show_titles.csv)")
    names = sorted(set(n.strip() for n in names if len(n.strip()) >= 3), key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(n) for n in names), re.I) if names else None
    keep = set(MUSIC_WORDS)
    tokens = {w.lower() for n in names for w in re.findall(r"[A-Za-z]{3,}", n)} - keep
    return pattern, tokens


def find_show_specific_names(df, min_count=8, min_cap_rate=0.7, min_show_share=0.5):
    """Character names (Ik-jun, Sunjae, Rara...) make topics that are about one show, not about
    music. We spot them without a list: words that are capitalized in the middle of sentences
    AND show up mostly in one show's comments."""
    tok = re.compile(r"(?<![A-Za-z])[A-Za-z][A-Za-z'’]+(?:-[A-Za-z]+)*")
    stats = {}
    skip = ENGLISH_STOP_WORDS | GENERIC | set(MUSIC_WORDS)
    for text, shows in zip(df["text"], df["show_names"]):
        shows = shows.split("|")
        for m in tok.finditer(text):
            if not text[:m.start()].strip() or text[:m.start()].rstrip()[-1] in ".!?:\n":
                continue                                   # sentence start: capital means nothing
            w = m.group(0); lw = w.lower()
            if len(lw) < 3 or lw in skip:
                continue
            e = stats.setdefault(lw, [0, 0, Counter()])
            e[0] += 1; e[1] += w[0].isupper(); e[2].update(shows)
    names = []
    for lw, (n, caps, sh) in stats.items():
        if n >= min_count and caps / n >= min_cap_rate and sh.most_common(1)[0][1] / sum(sh.values()) >= min_show_share:
            names.append(lw)
    return sorted(names)


def get_embeddings(texts, embedder, tag):
    key = hashlib.md5("\n".join(texts).encode("utf-8")).hexdigest()[:10]
    cache = f"{tag}_embeddings_{embedder}_{key}.npy"
    if os.path.exists(cache):
        print("loading cached embeddings:", cache)
        return np.load(cache)
    if embedder == "tfidf":
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.preprocessing import normalize
        x = TfidfVectorizer(max_features=8000, stop_words="english", sublinear_tf=True).fit_transform(texts)
        emb = normalize(TruncatedSVD(n_components=min(100, x.shape[1] - 1), random_state=42).fit_transform(x))
    else:
        from sentence_transformers import SentenceTransformer
        emb = SentenceTransformer("all-MiniLM-L6-v2").encode(
            texts, batch_size=64, show_progress_bar=True, normalize_embeddings=True)
    np.save(cache, emb)
    return emb


def central_and_random(emb, idx, k_central=15, k_random=10, seed=0):
    sub = emb[idx]
    c = sub.mean(axis=0)
    c = c / (np.linalg.norm(c) + 1e-12)
    order = np.argsort(-(sub @ c))
    central = [idx[i] for i in order[:k_central]]
    rest = [i for i in idx if i not in set(central)]
    rng = np.random.default_rng(seed)
    rand = list(rng.choice(rest, size=min(k_random, len(rest)), replace=False)) if rest else []
    return central, rand


def comment_html(row):
    tag = f'<span class="tag">{html.escape(str(row["show_names"]).replace("|", " / "))}</span>'
    tag += f'<span class="tag t-{row["thread_type"]}">{row["thread_type"]}</span>'
    return f'<li>{tag}<span class="txt">{html.escape(str(row["text"]))}</span></li>'


def write_viewer(path, group, df, info, params):
    parts = []
    for t in info.itertuples():
        warn = ' <span class="warn">one show dominates</span>' if t.top_show_share > 0.5 else ""
        parts.append(f"""<details data-topic="{t.topic}"><summary>
<b>Topic {t.topic}</b> &middot; {t.n:,} comments ({t.pct:.1f}%) &middot; {t.n_shows} shows{warn}
<div class="kw">{html.escape(t.keywords)}</div></summary>
<div class="meta">Top show: {html.escape(t.top_show)} ({t.top_show_share:.0%}) &middot; from OST-titled threads: {t.share_ost_threads:.0%}</div>
<h4>Closest to the center of the topic</h4><ul>{''.join(comment_html(df.loc[i]) for i in t.central)}</ul>
<h4>Random sample (to see the spread)</h4><ul>{''.join(comment_html(df.loc[i]) for i in t.random)}</ul>
</details>""")
    outlier = int((df["topic"] == -1).sum())
    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>{group} topics</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><style>
:root{{--bg:#fff;--fg:#1d2330;--mut:#667;--card:#f5f6f9;--bd:#dde1ea;--acc:#c24d44}}
@media (prefers-color-scheme:dark){{:root{{--bg:#12151c;--fg:#e8eaf0;--mut:#9aa3b5;--card:#1b1f29;--bd:#2c3240;--acc:#ef7b72}}}}
body{{font-family:-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--fg);max-width:1000px;margin:24px auto;padding:0 16px;line-height:1.45}}
details{{background:var(--card);border:1px solid var(--bd);border-radius:10px;margin:10px 0;padding:10px 14px}}
summary{{cursor:pointer}} .kw{{color:var(--mut);font-size:.92em;margin-top:2px}} .meta{{color:var(--mut);font-size:.9em;margin:8px 0}}
h4{{margin:14px 0 4px}} ul{{padding-left:0;list-style:none;margin:0}} li{{padding:7px 0;border-top:1px solid var(--bd)}}
.tag{{display:inline-block;font-size:.75em;border:1px solid var(--bd);border-radius:6px;padding:1px 6px;margin-right:6px;color:var(--mut)}}
.t-ost{{color:var(--acc);border-color:var(--acc)}} .warn{{color:var(--acc);font-size:.85em;margin-left:6px}}
input{{width:100%;padding:8px 10px;border:1px solid var(--bd);border-radius:8px;background:var(--card);color:var(--fg);box-sizing:border-box}}
</style></head><body>
<h1>{group.title()} dramas: topics in music comments</h1>
<p>{len(df):,} comments &middot; {len(info)} topics &middot; {outlier:,} comments ({outlier/len(df):.0%}) fit no topic (-1).
Open a topic, read the comments, then write down in your own words what the theme is.</p>
<p class="meta">Settings: {html.escape(json.dumps(params))}</p>
<input id="q" placeholder="Filter: show only topics whose comments contain..." oninput="f(this.value.toLowerCase())">
{''.join(parts)}
<script>function f(v){{document.querySelectorAll('details').forEach(d=>{{d.style.display=(!v||d.textContent.toLowerCase().includes(v))?'':'none'}})}}</script>
</body></html>"""
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(page)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="music", choices=["music", "control"])
    ap.add_argument("--input", default=None)
    ap.add_argument("--min-topic-size", type=int, default=40)
    ap.add_argument("--nr-topics", type=int, default=None)
    ap.add_argument("--reduce-outliers", action="store_true")
    ap.add_argument("--cluster-method", default="eom", choices=["eom", "leaf"])
    ap.add_argument("--embedder", default="minilm", choices=["minilm", "tfidf"])
    ap.add_argument("--no-auto-names", action="store_true",
                    help="do not mask automatically detected character names")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    g = args.group

    from bertopic import BERTopic
    from hdbscan import HDBSCAN
    from umap import UMAP

    df = pd.read_csv(args.input or f"{g}_music_comments.csv").reset_index(drop=True)
    print(f"{len(df):,} comments loaded")

    pattern, name_tokens = load_masks(g)
    if not args.no_auto_names:
        auto = find_show_specific_names(df)
        print(f"auto-detected {len(auto)} show-specific names to mask, e.g.: {auto[:25]}")
        open(f"{g}_masked_names.txt", "w", encoding="utf-8").write("\n".join(auto))
        name_tokens |= {p for a in auto for p in re.findall(r"[a-z]{3,}", a)}
        if auto:
            auto_re = re.compile(r"(?<![A-Za-z])(?:" + "|".join(re.escape(a) for a in
                                 sorted(auto, key=len, reverse=True)) + r")(?![A-Za-z])", re.I)
            full = pattern.pattern + "|" + auto_re.pattern if pattern else auto_re.pattern
            pattern = re.compile(full, re.I)
    masked = df["text"].map(lambda t: pattern.sub(" ", t) if pattern else t)
    masked = masked.map(lambda t: re.sub(r"\s+", " ", t).strip())
    masked = masked.where(masked.str.split().str.len() >= 3, df["text"])
    docs = masked.tolist()

    emb = get_embeddings(docs, args.embedder, g)

    stops = list(ENGLISH_STOP_WORDS | GENERIC | name_tokens)
    vec = CountVectorizer(stop_words=stops, ngram_range=(1, 2), min_df=1,
                          token_pattern=r"(?u)\b[A-Za-z][A-Za-z']+\b")
    tm = BERTopic(
        umap_model=UMAP(n_neighbors=15, n_components=5, min_dist=0.0,
                        metric="cosine", random_state=args.seed),
        hdbscan_model=HDBSCAN(min_cluster_size=args.min_topic_size, metric="euclidean",
                              cluster_selection_method=args.cluster_method, prediction_data=True),
        vectorizer_model=vec, nr_topics=args.nr_topics, top_n_words=10,
        calculate_probabilities=False, verbose=True)
    topics, _ = tm.fit_transform(docs, embeddings=emb)

    if args.reduce_outliers:
        topics = tm.reduce_outliers(docs, topics, strategy="embeddings", embeddings=emb)
        tm.update_topics(docs, topics=topics, vectorizer_model=vec)
    df["topic"] = topics

    found = sorted(set(topics) - {-1})
    print(f"\nclustering found {len(found)} topics; {sum(t == -1 for t in topics):,} comments in no topic")
    if len(found) == 0:
        raise SystemExit("No topics found. Try a smaller size, e.g. --min-topic-size 20 "
                         "(then --cluster-method leaf if still too few)")
    if len(found) < 8:
        print("Only a few topics. For finer themes lower the size first, e.g. --min-topic-size 20; "
              "if that is still too coarse also add --cluster-method leaf "
              "(and --nr-topics 20 to merge back down)")

    # one row per topic
    shows_long = df.assign(show=df["show_names"].str.split("|")).explode("show")
    rows = []
    for t in sorted(set(topics) - {-1}):
        idx = df.index[df["topic"] == t].tolist()
        sh = Counter(shows_long.loc[shows_long["topic"] == t, "show"])
        top_show, top_n = sh.most_common(1)[0]
        central, rand = central_and_random(emb, idx, seed=args.seed)
        rows.append(dict(
            topic=t, n=len(idx), pct=100 * len(idx) / len(df), n_shows=len(sh),
            top_show=top_show, top_show_share=top_n / len(idx),
            share_ost_threads=(df.loc[idx, "thread_type"] == "ost").mean(),
            keywords=", ".join(w for w, _ in tm.get_topic(t)[:10]),
            central=central, random=rand))
    info = pd.DataFrame(rows).sort_values("n", ascending=False)

    params = dict(group=g, embedder=args.embedder, min_topic_size=args.min_topic_size,
                  nr_topics=args.nr_topics, cluster_method=args.cluster_method,
                  reduce_outliers=args.reduce_outliers, seed=args.seed)
    write_viewer(f"{g}_topic_viewer.html", g, df, info, params)
    info.drop(columns=["central", "random"]).assign(your_theme_name="").to_csv(
        f"{g}_topics.csv", index=False, encoding="utf-8-sig")
    df.merge(info[["topic", "keywords"]], on="topic", how="left").to_csv(
        f"{g}_topic_assignments.csv", index=False, encoding="utf-8-sig")
    json.dump(params, open(f"{g}_topic_params.json", "w"), indent=2)
    try:
        tm.visualize_barchart(top_n_topics=min(16, len(info)), n_words=8).write_html(
            f"{g}_topic_keywords.html")
    except Exception as e:  # chart is a nice-to-have
        print("keyword chart skipped:", e)

    out = int((df["topic"] == -1).sum())
    print(f"\n{len(info)} topics; {out:,} comments ({out/len(df):.0%}) in no topic")
    print(info[["topic", "n", "n_shows", "top_show_share", "keywords"]].to_string(index=False))
    print(f"\nOpen {g}_topic_viewer.html in your browser and read the topics.")


if __name__ == "__main__":
    main()
