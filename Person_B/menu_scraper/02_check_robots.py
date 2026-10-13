"""Day 5: robots.txt check, then assign scraping batches.
Output: data/sample_ok.csv (use this from now on), data/robots_dropped.csv (cite in your report).
Also open the Terms of Service of any site you are unsure about and note it in the terms_checked column.
"""
import time
from urllib import robotparser
from urllib.parse import urlparse

import pandas as pd
import requests
from config import *

cache = {}


def robots_for(base):
    if base in cache:
        return cache[base]
    rp = robotparser.RobotFileParser()
    try:
        r = requests.get(base + "/robots.txt", headers=HEADERS, timeout=10)
        if r.status_code in (401, 403):
            rp.disallow_all = True
        elif r.status_code >= 400:
            rp.allow_all = True          # no robots.txt = no restrictions
        else:
            rp.parse(r.text.splitlines())
            rp.modified()                # required, otherwise can_fetch() returns False
    except requests.RequestException:
        rp.allow_all = True              # unreachable now; will show up as an error in the scrape log
    cache[base] = rp
    time.sleep(1)
    return rp


def allowed(url):
    p = urlparse(url)
    return robots_for(f"{p.scheme}://{p.netloc}").can_fetch(USER_AGENT, url)


sample = pd.read_csv(SAMPLE_FILE)
sample["robots_ok"] = sample["website"].map(allowed)

dropped = sample[~sample["robots_ok"]]
dropped.to_csv(DATA / "robots_dropped.csv", index=False)

ok = sample[sample["robots_ok"]].sample(frac=1, random_state=SEED).reset_index(drop=True)
ok["batch"] = ok.index % N_BATCHES + 1       # evenly mixed batches
ok["terms_checked"] = ""                      # fill by hand where you read the ToS
ok.to_csv(SAMPLE_OK, index=False)

print(f"Checked {len(sample)} | allowed {len(ok)} | dropped {len(dropped)}")
print(ok["batch"].value_counts().sort_index().to_string())
