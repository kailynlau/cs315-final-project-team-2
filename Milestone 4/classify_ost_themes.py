"""
classify_ost_themes.py  --  Phase 2 of RQ3.

Adapted from the course's classify_characters.py (Prof. Eni Mustafaraj): same structure
(vLLM + Qwen2.5-14B-Instruct, structured JSON output, checkpoints), but the labels are
our RQ3 themes instead of characters/tropes.

Input : kdramas_themes_all_projects.parquet  (the rows the class run tagged "ost_music_narrative")
Output: written to OUT_DIR (your own folder, NOT the shared project folder)

Usage on the cluster (inside an sbatch job, see run_ost_classify.sbatch):
  python classify_ost_themes.py --smoke_test 1000 --ids_csv music_theme_assignments.csv
  python classify_ost_themes.py --shard_id 0 --num_shards 1        # full run, one GPU
  python classify_ost_themes.py --merge_only --num_shards 1        # write the final files

Each comment gets: themes (one or more), emotion, music_focus, links_music_to_story.
Everything that needs vLLM is imported inside run_shard(), so the rest of the file
(filtering, prompts, parsing) can be tested without a GPU.
"""
import argparse
import json
import os
import re
from typing import List, Literal

import pandas as pd
from pydantic import BaseModel, Field

PROJECT_DIR = "/home/shared/cs315/character-discussion"
DEFAULT_INPUT = os.path.join(PROJECT_DIR, "kdramas_themes_all_projects.parquet")
OUT_DIR = "ost_run"                       # your own folder; keeps the shared files safe

MODEL_NAME = "Qwen/Qwen2.5-14B-Instruct"
BATCH_SIZE = 1024
REQUIRED_TAG = "ost_music_narrative"      # the class run's tag for OST/music talk

THEMES = {
    "music_in_overall_appeal": "Music praised or listed as ONE part of a drama's overall appeal (next to story, characters, acting).",
    "real_singing_or_singing_as_plot": "Actors' real singing voices (do they really sing?), or singing/performing used as a plot device, including a song a character writes, sings or performs for someone in the story.",
    "asking_what_song": "Asking what song or music is playing, or where to find a song heard in a scene.",
    "classical_instruments_musicianship": "Classical music, instruments, music genre or style (e.g. asking what kind of music it is), and how realistic or skilled the playing/musicianship is.",
    "ost_praise_where_to_listen": "Praising or discussing the OST/soundtrack in general ('the OST', 'the music'), looping it, or discussing where to stream or buy it.",
    "fictional_band_wants_real_music": "Fans of a fictional band wanting real songs, releases, concerts or chart success from it.",
    "love_specific_song": "Loving ONE particular song that the comment points to ('this song', or a song title): catchy, stuck in my head, singing along. If the comment is about the OST or the music in general, use ost_praise_where_to_listen instead.",
    "other_music": "Mentions music in some other way that fits none of the themes above.",
    "not_about_music": "Does not really discuss music (e.g. a name or title containing a music word, or a plot comment).",
}
ThemeTag = Literal[
    "music_in_overall_appeal", "real_singing_or_singing_as_plot", "asking_what_song",
    "classical_instruments_musicianship", "ost_praise_where_to_listen",
    "fictional_band_wants_real_music", "love_specific_song", "other_music", "not_about_music",
]
Emotion = Literal["excited", "moved", "admiring", "amused", "curious", "critical", "neutral"]
MusicFocus = Literal["main", "passing", "none"]


class MusicAnnotation(BaseModel):
    themes: List[ThemeTag] = Field(
        description="One or more themes that apply to the TARGET text. Use ['not_about_music'] if it is not about music.")
    emotion: Emotion = Field(description="The main emotion of the TARGET text.")
    music_focus: MusicFocus = Field(
        description="main = says something about the music itself; passing = music mentioned but the comment is about something else; none = not about music.")
    links_music_to_story: bool = Field(
        description="True only if the TARGET text ties music, a song or a performance to a specific scene, character, emotion or plot moment.")


JSON_SCHEMA = MusicAnnotation.model_json_schema()

_theme_lines = "\n".join(f'   - "{k}": {v}' for k, v in THEMES.items())
SYSTEM_PROMPT = f"""You are an expert K-drama researcher labeling how Reddit viewers talk about music in K-dramas.

### TASK
Label ONLY the `TARGET POST/COMMENT`. Use `THREAD CONTEXT` just to understand what it refers to (pronouns, which drama, which song). Never label something that only appears in the thread context.

### THEMES (choose every theme that applies; usually 1 or 2)
{_theme_lines}

### OTHER LABELS
- emotion (pick one): excited (delight, hype, love, obsession: strong enthusiasm, exclamations, 'on repeat', 'obsessed', 'I love this'); moved (touched, teary, nostalgic, comforted); admiring (calm, measured praise or compliments without strong enthusiasm, e.g. 'well made', 'nice composition'). If a comment shows love or obsession, choose excited, not admiring; amused (funny, playful); curious (asking a question or wanting information); critical (annoyed, disappointed); neutral (informational, no clear emotion).
- music_focus: "main" if the comment says something about the music itself (an opinion, a question, a reaction), even if it is one sentence of a longer comment; "passing" if music is mentioned but the comment is about something else, such as the plot or characters; "none" if the music word is part of a name/title or used in another sense.
- links_music_to_story: true ONLY if the comment ties music, a song or a performance to a specific scene, character, emotion or plot moment. Otherwise false. Be strict.

### EXAMPLES (invented, not real comments)
1. Target: "What's the song that plays when they say goodbye at the train station in ep 9?"
   Output: {{"themes": ["asking_what_song"], "emotion": "curious", "music_focus": "main", "links_music_to_story": true}}
2. Target: "Great acting, great story, and the OST is amazing too. Easily one of my favorites this year."
   Output: {{"themes": ["music_in_overall_appeal", "ost_praise_where_to_listen"], "emotion": "admiring", "music_focus": "passing", "links_music_to_story": false}}
3. Target: "I wish the fictional band would release a real album and tour. I would buy tickets right now!"
   Output: {{"themes": ["fictional_band_wants_real_music"], "emotion": "excited", "music_focus": "main", "links_music_to_story": false}}
4. Target: "I'm obsessed!! Been playing the OST on repeat all week, I can't stop."
   Output: {{"themes": ["ost_praise_where_to_listen"], "emotion": "excited", "music_focus": "main", "links_music_to_story": false}}
5. Target: "The song the lead wrote for her in episode 8 is so sweet, the lyrics are all about her."
   Output: {{"themes": ["real_singing_or_singing_as_plot"], "emotion": "moved", "music_focus": "main", "links_music_to_story": true}}
6. Target: "What kind of music is this? Sounds like old-time jazz to me."
   Output: {{"themes": ["classical_instruments_musicianship"], "emotion": "curious", "music_focus": "main", "links_music_to_story": false}}
7. Target: "Song Joong-ki looked so good in this episode, the whole second lead storyline dragged though."
   Output: {{"themes": ["not_about_music"], "emotion": "neutral", "music_focus": "none", "links_music_to_story": false}}

Return valid JSON matching the schema."""


# ----------------------------------------------------------------------------- data
def load_ost_rows(path: str, tag: str = REQUIRED_TAG) -> pd.DataFrame:
    df = pd.read_parquet(path)
    for col in ("doc_id", "target_text", "context_block", "subreddit", "doc_type", "thematic_tags"):
        if col not in df.columns:
            raise SystemExit(f"Column '{col}' not found. Columns are: {df.columns.tolist()}")
    keep = df["thematic_tags"].map(lambda t: tag in list(t) if t is not None else False)
    out = df[keep].reset_index(drop=True)
    print(f"{len(df):,} theme rows in the file -> {len(out):,} tagged '{tag}'")
    return out


def norm_id(x) -> str:
    return re.sub(r"^t[1-3]_", "", str(x))


def pick_smoke_rows(df: pd.DataFrame, n: int, ids_csv=None, id_col="comment_id", seed=42) -> pd.DataFrame:
    """Put our BERTopic-labeled comments first (so we can compare), then fill with random rows."""
    chosen = pd.DataFrame()
    if ids_csv:
        ours = pd.read_csv(ids_csv)
        ids = set(ours[id_col].map(norm_id))
        chosen = df[df["doc_id"].map(norm_id).isin(ids)]
        print(f"{len(chosen):,} of {len(ids):,} BERTopic comments found in the parquet "
              f"(if this is 0, the doc_id format differs from comment_id: tell Claude)")
        chosen = chosen.head(n)
    rest = df.drop(chosen.index) if len(chosen) else df
    fill = rest.sample(n=min(max(n - len(chosen), 0), len(rest)), random_state=seed)
    return pd.concat([chosen, fill]).reset_index(drop=True)


def build_user_msg(row) -> str:
    ctx = str(row["context_block"])[:1400]
    tgt = str(row["target_text"])[:1500]
    return (f"THREAD CONTEXT:\n{ctx}\n\n"
            f"TARGET POST/COMMENT ({row['subreddit']} | {row['doc_type']}):\n{tgt}")


def parse_output(raw: str) -> dict:
    try:
        p = json.loads(raw)
        ann = MusicAnnotation(**p)
        themes = list(dict.fromkeys(ann.themes)) or ["other_music"]
        return dict(themes=themes, emotion=ann.emotion, music_focus=ann.music_focus,
                    links_music_to_story=bool(ann.links_music_to_story), parse_error="")
    except Exception as e:
        return dict(themes=[], emotion="", music_focus="", links_music_to_story=False,
                    parse_error=f"{type(e).__name__}: {raw[:150]}")


# ----------------------------------------------------------------------------- model
def run_rows(df: pd.DataFrame, ckpt_path: str, tag: str):
    """Label every row of df with Qwen; resume from ckpt_path if it exists."""
    from vllm import LLM, SamplingParams                     # only needed on the GPU node
    from vllm.sampling_params import StructuredOutputsParams

    done_rows = []
    if os.path.exists(ckpt_path):
        done_df = pd.read_parquet(ckpt_path)
        done_ids = set(done_df["doc_id"])
        df = df[~df["doc_id"].isin(done_ids)].reset_index(drop=True)
        done_rows = done_df.to_dict("records")
        print(f"[{tag}] resuming: {len(done_ids):,} done, {len(df):,} left")
    if len(df) == 0:
        print(f"[{tag}] nothing left to do")
        return

    llm = LLM(model=MODEL_NAME, tensor_parallel_size=1, max_model_len=4096,
              gpu_memory_utilization=0.90, dtype="bfloat16")
    tok = llm.get_tokenizer()
    params = SamplingParams(temperature=0.0, max_tokens=300,
                            structured_outputs=StructuredOutputsParams(json=JSON_SCHEMA))
    records = df.to_dict("records")
    for start in range(0, len(records), BATCH_SIZE):
        batch = records[start:start + BATCH_SIZE]
        prompts = [tok.apply_chat_template(
            [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": build_user_msg(r)}],
            tokenize=False, add_generation_prompt=True) for r in batch]
        outs = llm.generate(prompts, params)
        for r, o in zip(batch, outs):
            r.update(parse_output(o.outputs[0].text.strip()))
            done_rows.append(r)
        pd.DataFrame(done_rows).to_parquet(ckpt_path, index=False)
        print(f"[{tag}] checkpoint: {len(done_rows):,} labeled")


def summarize(out: pd.DataFrame):
    print(f"\nrows: {len(out):,}   parse errors: {(out['parse_error'] != '').sum()}")
    print("themes:\n", out["themes"].explode().value_counts().to_string())
    print("emotion:\n", out["emotion"].value_counts().to_string())
    print("links_music_to_story:", out["links_music_to_story"].mean().round(3))


def to_csv_safe(out: pd.DataFrame, path: str):
    c = out.drop(columns=[x for x in ["context_block"] if x in out.columns]).copy()
    for col in c.columns:
        if c[col].map(lambda v: hasattr(v, "__len__") and not isinstance(v, str)).any():
            c[col] = c[col].map(lambda v: "|".join(map(str, list(v))) if v is not None else "")
    c.to_csv(path, index=False, encoding="utf-8-sig")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=DEFAULT_INPUT)
    ap.add_argument("--out_dir", default=OUT_DIR)
    ap.add_argument("--shard_id", type=int, default=0)
    ap.add_argument("--num_shards", type=int, default=1)
    ap.add_argument("--merge_only", action="store_true")
    ap.add_argument("--smoke_test", type=int, default=0, help="label N comments and stop (e.g. 1000)")
    ap.add_argument("--ids_csv", default=None, help="CSV of our BERTopic comments (music_theme_assignments.csv)")
    ap.add_argument("--id_col", default="comment_id")
    ap.add_argument("--seed", type=int, default=42, help="random fill for the smoke test; use 7 for a fresh sample")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)

    if a.merge_only:
        parts = []
        for s in range(a.num_shards):
            p = os.path.join(a.out_dir, f"ckpt_shard_{s}.parquet")
            if not os.path.exists(p):
                raise SystemExit(f"missing {p}")
            parts.append(pd.read_parquet(p))
        out = pd.concat(parts, ignore_index=True)
        out.to_parquet(os.path.join(a.out_dir, "ost_labels_all.parquet"), index=False)
        to_csv_safe(out, os.path.join(a.out_dir, "ost_labels_all.csv"))
        summarize(out)
        return

    df = load_ost_rows(a.input)
    if a.smoke_test:
        sample = pick_smoke_rows(df, a.smoke_test, a.ids_csv, a.id_col, seed=a.seed)
        ckpt = os.path.join(a.out_dir, "smoke_ckpt.parquet")
        if os.path.exists(ckpt):
            os.remove(ckpt)
        run_rows(sample, ckpt, "smoke")
        out = pd.read_parquet(ckpt)
        to_csv_safe(out, os.path.join(a.out_dir, f"smoke_test_{a.smoke_test}_seed{a.seed}_labels.csv"))
        summarize(out)
        return

    shard = df.iloc[a.shard_id::a.num_shards].reset_index(drop=True)
    print(f"[shard {a.shard_id}/{a.num_shards}] {len(shard):,} comments")
    run_rows(shard, os.path.join(a.out_dir, f"ckpt_shard_{a.shard_id}.parquet"), f"shard {a.shard_id}")


if __name__ == "__main__":
    main()
