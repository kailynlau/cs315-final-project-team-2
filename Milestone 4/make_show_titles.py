"""
make_show_titles.py -- joins your show list to the MyDramaList CSV and writes
show_titles.csv, which the two Streamlit apps read.

Columns written:
  show, group, title (English, no year), year,
  title_korean  (Hangul title; anthology prefixes like "X - Title" are cut to "Title"),
  alt_titles    (Latin-script 'Also Known As' names, separated by |)
  cast          (actor names from the d-addicts wiki, separated by |; used to mask names in topic modeling)

Run once:  python make_show_titles.py
"""
import ast
import re
import pandas as pd

SHOWS = "MediaWiki_success.csv"
MDL = "Kdrama_on_MyDramaList_-_all_dramas.csv"
OUT = "show_titles.csv"

norm = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())
LATIN_ONLY = re.compile(r"[A-Za-z0-9\u00C0-\u024F'’!?.,:;#&()\-/ ]+")


def korean_title(raw):
    if pd.isna(raw):
        return ""
    return str(raw).split(" - ")[-1].strip()


def alt_titles(raw, english_title):
    if pd.isna(raw):
        return ""
    out, seen = [], {norm(english_title)}
    for a in re.split(r"\s+,\s+", str(raw)):
        a = a.strip()
        if len(a) < 4 or not LATIN_ONLY.fullmatch(a) or norm(a) in seen:
            continue
        seen.add(norm(a))
        out.append(a)
    return "|".join(out)


shows = pd.read_csv(SHOWS)
mdl = pd.read_csv(MDL)
shows["key"] = shows["show"].map(norm)
mdl["key"] = mdl["Title_English"].map(norm)

dups = mdl[mdl["key"].duplicated(keep=False) & mdl["key"].isin(shows["key"])]
if len(dups):
    print("WARNING: these shows match more than one MyDramaList row (first kept):")
    print(dups[["Title_English", "Title_Korean"]].to_string())

m = shows.merge(mdl.drop_duplicates("key")[["key", "Title_Korean", "Also Known As"]],
                on="key", how="left")
m["title"] = m["show"].str.replace(r"\s*\(\d{4}\)\s*$", "", regex=True).str.strip()
m["year"] = m["show"].str.extract(r"\((\d{4})\)\s*$")[0]
m["title_korean"] = m["Title_Korean"].map(korean_title)
m["alt_titles"] = [alt_titles(a, t) for a, t in zip(m["Also Known As"], m["title"])]



def cast_names(cell):
    try:
        return "|".join(n for n in ast.literal_eval(cell) if isinstance(n, str))
    except (ValueError, SyntaxError):
        return ""


m["cast"] = m["actor_pages_found"].map(cast_names)

m[["show", "group", "title", "year", "title_korean", "alt_titles", "cast"]].to_csv(OUT, index=False)

print(f"matched {(m['title_korean'] != '').sum()} of {len(m)} shows to a Korean title")
print("not matched:", m.loc[m["title_korean"] == "", "show"].tolist())
print(f"wrote {OUT}")
