#!/usr/bin/env python3
"""Track where maumoya.github.io ranks in web search, so SEO work has a number.

  python3 tools/rank.py            # search every line of seo/queries.txt, print the table
  python3 tools/rank.py --save     # also append today's rows to seo/rankings.csv
  python3 tools/rank.py --ping     # tell IndexNow (Bing, Yandex, Seznam, Naver) every sitemap URL

Search uses the Firecrawl API (FIRECRAWL_API_KEY). Without a key it says so and exits 0.
A rank is the 1-based position in the results checked; empty means not found.
"""
import csv, datetime, json, os, pathlib, re, sys, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE, HOST = "https://maumoya.github.io", "maumoya.github.io"
LIMIT = 30
FIELDS = ["date", "engine", "query", "site_rank", "github_rank", "linkedin_rank", "results_checked"]


def post(url, body, headers):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.read()


def queries():
    lines = (ROOT / "seo" / "queries.txt").read_text().splitlines()
    return [l.strip() for l in lines if l.strip() and not l.startswith("#")]


def rank(urls, pat):
    for i, u in enumerate(urls, 1):
        if re.search(pat, u, re.I):
            return str(i)
    return ""


def search(key):
    today = datetime.date.today().isoformat()
    rows = []
    for q in queries():
        _, body = post("https://api.firecrawl.dev/v2/search", {"query": q, "limit": LIMIT},
                       {"Authorization": "Bearer " + key})
        data = json.loads(body).get("data", {})
        web = data.get("web", []) if isinstance(data, dict) else data
        urls = [w.get("url", "") for w in web or []]
        site = rank(urls, r"//maumoya\.github\.io")
        if q.startswith("site:"):
            site = "%d indexed" % len(urls)
        rows.append({"date": today, "engine": "firecrawl-web", "query": q, "site_rank": site,
                     "github_rank": rank(urls, r"github\.com/maumoya"),
                     "linkedin_rank": rank(urls, r"linkedin\.com/in/"), "results_checked": len(urls)})
    return rows


def ping():
    key = next(p.stem for p in ROOT.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}", p.stem))
    urls = re.findall(r"<loc>([^<]+)</loc>", (ROOT / "sitemap.xml").read_text())
    status, _ = post("https://api.indexnow.org/indexnow",
                     {"host": HOST, "key": key, "keyLocation": "%s/%s.txt" % (SITE, key), "urlList": urls}, {})
    print("IndexNow: %d URLs, HTTP %d" % (len(urls), status))


def main(argv):
    if "--ping" in argv:
        return ping()
    key = os.environ.get("FIRECRAWL_API_KEY")
    if not key:
        print("FIRECRAWL_API_KEY not set; nothing searched.")
        return
    rows = search(key)
    print("| Query | Site | GitHub | LinkedIn |\n|---|---|---|---|")
    for r in rows:
        print("| %s | %s | %s | %s |" % (r["query"], r["site_rank"] or "-", r["github_rank"] or "-", r["linkedin_rank"] or "-"))
    if "--save" in argv:
        with open(ROOT / "seo" / "rankings.csv", "a", newline="") as f:
            csv.DictWriter(f, FIELDS).writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1:])
