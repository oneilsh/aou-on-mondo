"""Spike: build per-Mondo-label provenance trees from the dashboard payload and the r2 SSSOM
release, for the mock-up artifact. Throwaway; not part of the repository."""
import csv, json, sys, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

REPO = "/Users/oneilsh/Documents/projects/tislab/monarch/aou-on-mondo"
SSSOM = "/private/tmp/claude-501/s/833792508737/scratchpad/sssom-r2/aou_mondo.sssom.tsv"
OUT = "/private/tmp/claude-501/s/833792508737/scratchpad/prov/data.json"
PICK = [("small", "MONDO:0000190"), ("medium", "MONDO:0000437"), ("large", "MONDO:0005178")]

d = json.load(open(f"{REPO}/dashboard/mondo_usage.json"))
nodes = {n["id"]: n for n in d["nodes"]}
concepts = d["concepts"]                       # id -> [vocab, code]

def curie(cid):
    v, c = concepts.get(str(cid), [None, None])
    return f"SCTID:{c}" if v == "SNOMED" else f"OMOP:{cid}"

def cinfo(cid):
    v, c = concepts.get(str(cid), ["concept", str(cid)])
    return {"id": cid, "vocab": v, "code": c}

links = {}                                      # (subject curie, mondo) -> row
with open(SSSOM) as h:
    for r in csv.DictReader((l for l in h if not l.startswith("#")), delimiter="\t"):
        if r["aou_rung"] == "standard_exact":
            links[(r["subject_id"], r["object_id"])] = r

def parse_chain(chain):
    """'MONDO:x same_as SCTID:a >Maps to> SCTID:b | ...' -> list of xref curies (None = direct)."""
    alts = []
    for part in chain.split(" | "):
        toks = part.split(" same_as ", 1)[1]
        alts.append(toks.split(" >Maps to> ")[0] if " >Maps to> " in toks else None)
    return alts

def tree_for(mid):
    L = nodes[mid]
    root = {"t": "label", "id": mid, "label": L["label"], "count": L.get("count"), "kids": {}}
    def child(parent, key, make):
        k = parent["kids"]
        if key not in k:
            k[key] = make()
            k[key]["kids"] = {}
        return k[key]
    def anchor_node(aid):
        sub = curie(aid)
        row = links.get((sub, mid))
        alts = parse_chain(row["mapping_chain"]) if row else [None]
        xref = None if None in alts else alts[0]          # prefer Mondo's direct SNOMED same_as
        flag = None
        if row and row["hierarchy_flag"]:
            flag = {"level": row["hierarchy_flag"], "review": row["link_review"]}
        if xref is None:
            a = child(root, f"a{aid}", lambda: {"t": "anchor", **cinfo(aid), "rel": "Mondo same_as",
                                                "known": row is not None})
        else:
            v, c = xref.split(":", 1)
            x = child(root, f"x{xref}", lambda: {"t": "xref", "vocab": "SNOMED" if v == "SCTID" else v,
                                                 "code": c, "rel": "Mondo same_as"})
            a = child(x, f"a{aid}", lambda: {"t": "anchor", **cinfo(aid), "rel": "OMOP Maps to",
                                             "known": True})
        if len(alts) > 1:
            a["also_via"] = [x for x in alts if x != xref]
        if flag:
            a["flag"] = flag
        return a
    for c in L.get("source_codes") or []:
        src = {"t": "src", "id": c.get("id"), "vocab": "local" if c["vocab"] == "?" else c["vocab"], "code": str(c["code"]),
               "n": c.get("n"), "step": c.get("step")}
        st = c.get("step")
        if st == 1:
            src["rel"] = "Mondo same_as"
            root["kids"][f"s{c['id']}"] = {**src, "kids": {}}
        elif st == 2:
            a = anchor_node(c["std"])
            src["rel"] = "same concept" if c.get("id") == c["std"] else "OMOP Maps to"
            a["kids"][f"s{c['id']}"] = {**src, "kids": {}}
        elif st == 4 and c.get("path"):
            path = c["path"]                    # [standard concept, ..., anchor]
            cur = anchor_node(path[-1])
            for cid in reversed(path[:-1]):
                cur = child(cur, f"i{cid}", lambda cid=cid: {"t": "isa", **cinfo(cid), "rel": "SNOMED Is a"})
            cur["std"] = True
            src["rel"] = "same concept" if c.get("id") == path[0] else "OMOP Maps to"
            cur["kids"][f"s{c['id']}"] = {**src, "kids": {}}
    def finish(n):
        n["kids"] = [finish(k) for k in n["kids"].values()]
        return n
    kids = [k for k in nodes.values() if mid in (k.get("parents") or [])]
    return {"id": mid, "label": L["label"], "count": L.get("count"),
            "n_source_codes": L.get("n_source_codes"), "shown_codes": len(L.get("source_codes") or []),
            "flag": L.get("flag"),
            "parents": [{"id": p, "label": nodes[p]["label"], "count": nodes[p].get("count")}
                        for p in L.get("parents") or [] if p in nodes],
            "children": sorted([{"id": k["id"], "label": k["label"], "count": k.get("count")} for k in kids],
                               key=lambda x: -(x["count"] or 0)),
            "tree": finish(root)}

out = {size: tree_for(mid) for size, mid in PICK}

# ICD names, as the dashboard fetches them live (NIH Clinical Tables; public domain names)
EP = {"ICD10CM": "icd10cm", "ICD9CM": "icd9cm_dx"}
want = set()
def walk(n):
    if n.get("t") in ("src", "xref") and n.get("vocab") in EP:
        want.add((n["vocab"], n["code"]))
    for k in n.get("kids", []):
        walk(k)
for v in out.values():
    walk(v["tree"])
norm = lambda s: str(s).replace(".", "").upper()
def look(vc):
    v, c = vc
    term = norm(c) if v == "ICD9CM" else c
    url = f"https://clinicaltables.nlm.nih.gov/api/{EP[v]}/v3/search?sf=code&maxList=12&terms={urllib.parse.quote(term)}"
    try:
        j = json.load(urllib.request.urlopen(url, timeout=20))
        for row in j[3] or []:
            if norm(row[0]) == norm(c):
                return vc, row[1]
    except Exception as e:
        print("miss", vc, e, file=sys.stderr)
    return vc, None
with ThreadPoolExecutor(8) as ex:
    names = {f"{v}:{c}": nm for (v, c), nm in ex.map(look, sorted(want)) if nm}
print(f"names {len(names)}/{len(want)}", file=sys.stderr)
for size, v in out.items():
    v["names"] = names
json.dump({"labels": out, "names": names}, open(OUT, "w"), separators=(",", ":"))
for size, v in out.items():
    def cnt(n, t): return (n["t"] == t) + sum(cnt(k, t) for k in n["kids"])
    print(size, v["label"], {t: cnt(v["tree"], t) for t in ("src", "anchor", "xref", "isa")},
          "unknown anchors", sum(1 for k in v["tree"]["kids"] if k.get("t") == "anchor" and not k.get("known")))

# ---- flag discordance: the Mondo labels behind each flag, and where Mondo files them ----
sys.path.insert(0, REPO)
import os
os.chdir(REPO)
from collections import deque
from aou_mondo.ontology import load_mondo
M = load_mondo()
PA, LBL = M.parent_adj, M.label_of
nd = M.nodes_df.set_index("id")
review = json.load(open("/private/tmp/claude-501/s/833792508737/scratchpad/prov/review.json"))["rows"]

def up(x):
    """Shortest is_a distances from x to each ancestor, and the child on that path."""
    dist, prev, q = {x: 0}, {}, deque([x])
    while q:
        a = q.popleft()
        for p in sorted(PA.get(a, ())):
            if p not in dist:
                dist[p] = dist[a] + 1; prev[p] = a; q.append(p)
    return dist, prev

def sct(mid):
    n = nodes.get(mid)
    if n:
        s = [c["code"] for c in n.get("codes") or [] if c.get("vocab") == "SNOMED"]
        if s:
            return s
    try:
        xr = str(nd.loc[mid, "xref"])
    except KeyError:
        return []
    return [x.split(":", 1)[1] for x in xr.split("|") if x.startswith("SCTID:")]

def flags_for(mid):
    rows = [r for r in review if r["mondo_id"] == mid and r.get("unrelated")]
    out = {}
    dL, pL = up(mid)
    for r in rows:
        t = r["standard_concept_id"]
        f = out.setdefault(t, {"concept": cinfo(t), "n": r["n_unrelated"], "level": r["level"],
                               "links": [], "groups": {}})
        f["links"].append({"vocab": r["source_vocabulary_id"], "code": r["source_concept_code"],
                           "review": r["review"]})
        if f["groups"]:
            continue
        for uid, ulabel in r["unrelated"]:
            du, pu = up(uid)
            common = [a for a in du if a in dL]
            if not common:
                continue
            lca = min(common, key=lambda a: (dL[a] + du[a], dL[a], a))
            path, a = [], lca                    # lca -> ... -> u
            while a != uid:
                a = pu[a]; path.append(a)
            lpath, a = [], lca                   # lca -> ... -> this label
            while a != mid:
                a = pL[a]; lpath.append(a)
            g = f["groups"].setdefault(lca, {"lca": lca, "lca_label": LBL.get(lca, lca), "up": dL[lca],
                                             "lpath": [[x, LBL.get(x, x)] for x in lpath], "u": []})
            n = nodes.get(uid)
            g["u"].append({"id": uid, "label": ulabel, "count": n.get("count") if n else None,
                           "sct": sct(uid), "path": [[x, LBL.get(x, x)] for x in path]})
    for f in out.values():
        f["groups"] = sorted(f["groups"].values(), key=lambda g: (-len(g["u"]), g["up"]))
        for g in f["groups"]:
            g["u"].sort(key=lambda u: -(u["count"] or 0))
    return list(out.values())

data = json.load(open(OUT))
for size, mid in PICK:
    data["labels"][size]["flags"] = flags_for(mid)
    for f in data["labels"][size]["flags"]:
        print(size, f["concept"]["code"], f["n"], [(g["lca_label"], g["up"], len(g["u"])) for g in f["groups"]])
json.dump(data, open(OUT, "w"), separators=(",", ":"))

# ---- side-by-side layout: how the shared ancestors connect, up to their common top ----
for size, mid in PICK:
    for f in data["labels"][size].get("flags", []):
        lcas = [g["lca"] for g in f["groups"]]
        ups = {a: up(a) for a in lcas}
        common = set.intersection(*[set(d) for d, _ in ups.values()]) if lcas else set()
        top = min(common, key=lambda a: (sum(ups[l][0][a] for l in lcas), a)) if common else None
        f["top"] = [top, LBL.get(top, top)] if top else None
        for g in f["groups"]:
            d, p = ups[g["lca"]]
            path, a = [], top                     # top -> ... -> lca (lca included, top excluded)
            while top and a != g["lca"]:
                a = p[a]; path.append([a, LBL.get(a, a)])
            g["toppath"] = path
        print(size, "top", f["top"], [(g["lca_label"], len(g["toppath"])) for g in f["groups"]])
json.dump(data, open(OUT, "w"), separators=(",", ":"))

# ---- the real SNOMED side, from the workbench export (experiment flag-neighbourhood) ----
import gzip
NB = json.loads(gzip.decompress(open(
    "/private/tmp/claude-501/s/833792508737/scratchpad/nb-dl/flag_neighbourhood.json.gz", "rb").read()))
nbf = {f["concept"]: f for f in NB["flags"]}
for size, mid in PICK:
    for f in data["labels"][size].get("flags", []):
        t = f["concept"]["id"]; g = nbf.get(t)
        if not g:
            continue
        gnodes = set(g["nodes"])
        par = {}
        for c, p in NB["edges"]:
            if c in gnodes and p in gnodes:
                par.setdefault(c, set()).add(p)
        uids = {u["id"] for gr in f["groups"] for u in gr["u"]}
        of = {}                                       # flagged Mondo label -> its concepts here
        for c, ms in g["labelled"].items():
            for m in ms:
                if m in uids:
                    of.setdefault(m, []).append(int(c))
        keep, stack = {t}, [c for cs in of.values() for c in cs]
        while stack:                                  # every concept up from them to t
            c = stack.pop()
            if c in keep:
                continue
            keep.add(c); stack += [p for p in par.get(c, ()) if p in gnodes]
        f["snomed"] = {"nodes": sorted(keep),
                       "edges": sorted([c, p] for c in keep for p in par.get(c, ()) if p in keep),
                       "codes": {str(c): NB["concepts"][str(c)][1] for c in keep},
                       "of": of}
        print(size, "snomed side: nodes", len(keep), "edges", len(f["snomed"]["edges"]),
              "labels with concepts", len(of), "of", len(uids))
json.dump(data, open(OUT, "w"), separators=(",", ":"))

# ---- merged view: the agreeing labels (Mondo files them under the label) and their paths ----
for size, mid in PICK:
    for f in data["labels"][size].get("flags", []):
        t = f["concept"]["id"]; g = nbf.get(t)
        if not g:
            continue
        gnodes = set(g["nodes"]); par = {}
        for c, p in NB["edges"]:
            if c in gnodes and p in gnodes:
                par.setdefault(c, set()).add(p)
        uids = {u["id"] for gr in f["groups"] for u in gr["u"]}
        agree, of_a = [], {}
        for c, ms in g["labelled"].items():
            for m in ms:
                if m in uids or m == mid:
                    continue
                dist, prev = up(m)
                if mid not in dist:
                    continue
                path, a = [], mid                     # label -> ... -> m (m included)
                while a != m:
                    a = prev[a]; path.append([a, LBL.get(a, a)])
                of_a.setdefault(m, []).append(int(c))
                if not any(x["id"] == m for x in agree):
                    nd_ = nodes.get(m)
                    agree.append({"id": m, "label": LBL.get(m, m), "path": path,
                                  "count": nd_.get("count") if nd_ else None})
        keep, stack = {t}, [c for cs in of_a.values() for c in cs]
        while stack:
            c = stack.pop()
            if c in keep:
                continue
            keep.add(c); stack += [p for p in par.get(c, ()) if p in gnodes]
        agree.sort(key=lambda a: -(a["count"] or 0))
        f["agree"] = {"labels": agree, "of": of_a, "nodes": sorted(keep),
                      "edges": sorted([c, p] for c in keep for p in par.get(c, ()) if p in keep),
                      "codes": {str(c): NB["concepts"][str(c)][1] for c in keep}}
        print(size, "agreeing labels", len(agree), "snomed nodes", len(keep))
json.dump(data, open(OUT, "w"), separators=(",", ":"))

# ---- merged view: the flows into the other labels' concepts (their own source codes) ----
CAP = 25
ccodes = {}
extra = set()
for size, mid in PICK:
    for f in data["labels"][size].get("flags", []):
        cons = {}                                   # label -> its concepts in this neighbourhood
        for m, cs in f.get("snomed", {}).get("of", {}).items():
            cons.setdefault(m, set()).update(cs)
        for m, cs in f.get("agree", {}).get("of", {}).items():
            cons.setdefault(m, set()).update(cs)
        flows = {}
        for m, cs in cons.items():
            n = nodes.get(m)
            if not n:
                continue
            rows, direct = [], 0
            for c in n.get("source_codes") or []:
                st, anc = c.get("step"), None
                if st == 2:
                    anc = c.get("std")
                elif st == 4 and c.get("path"):
                    anc = c["path"][-1]
                if st == 1:
                    direct += c.get("n") or 0
                if anc in cs:
                    rows.append({k: c[k] for k in ("id", "vocab", "code", "n", "step", "std", "path") if k in c})
            rows.sort(key=lambda r: -(r.get("n") or 0))
            for r in rows[:CAP]:
                if r["vocab"] == "?":
                    r["vocab"] = "local"
                for pid in r.get("path") or []:
                    ccodes[str(pid)] = concepts.get(str(pid), ["", str(pid)])[1]
                if r["vocab"] in EP and f"{r['vocab']}:{r['code']}" not in names:
                    extra.add((r["vocab"], r["code"]))
            flows[m] = {"codes": rows[:CAP], "more": max(0, len(rows) - CAP), "direct": direct}
        f["flows"] = flows
        print(size, "flows for", len(flows), "labels;", sum(len(v["codes"]) for v in flows.values()), "codes")
with ThreadPoolExecutor(8) as ex:
    for (v, c), nm in ex.map(look, sorted(extra)):
        if nm:
            names[f"{v}:{c}"] = nm
data["names"] = names
data["ccodes"] = ccodes
json.dump(data, open(OUT, "w"), separators=(",", ":"))
print("names", len(names), "extra looked up", len(extra))
