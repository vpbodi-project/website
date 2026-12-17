"""Static Markdown site for GitHub Pages; no runtime backend."""
from __future__ import annotations
import argparse, html, json, os, posixpath, re, shutil, subprocess, tempfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit, urlunsplit, quote, unquote
from urllib.request import urlopen
from lxml import html as lx

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"_site"
SAFE_TAGS=set("a abbr b blockquote br caption code dd del details div dl dt em h1 h2 h3 h4 h5 h6 hr i img input kbd li ol p picture pre s samp small source span strong sub summary sup table tbody td th thead tr ul".split())
SAFE_ATTRS=set("id class href src srcset alt title media width height align colspan rowspan start type checked disabled".split())
VOID={"img","source","br","hr","input"}
esc=lambda s:html.escape(str(s),quote=True)


def repository(src):
    value=src["repository"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",value):
        raise ValueError("Invalid repository identifier")
    return value


def safe_path(value):
    p=PurePosixPath(value)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError("Source path must be relative")
    return p.as_posix()


def remote_url(src,path,raw=False):
    repo=repository(src)
    suffix=f'{quote(src.get("ref","main"),safe="")}/{quote(path,safe="/")}'
    return f"https://raw.githubusercontent.com/{repo}/{suffix}" if raw else f"https://github.com/{repo}/blob/{suffix}"


def rel(target,current):
    return posixpath.relpath(target,posixpath.dirname(current) or ".")


def output_doc(filename):
    return "docs/"+str(PurePosixPath(filename).with_suffix(".html"))


def local_link(value, current, doc, docs_map, image=False):
    parts=urlsplit(value)
    if parts.scheme or parts.netloc:
        return value if parts.scheme in ("https","http","mailto") else None
    if not parts.path:
        return value
    path=unquote(parts.path)
    if path.startswith("/"):
        if doc.get("remote"):
            path=path.lstrip("/")
        else:
            return None
    else:
        path=posixpath.normpath(posixpath.join(posixpath.dirname(doc["source_path"]),path))
    if path.startswith("../") or path=="..":
        return None
    if doc.get("remote"):
        remote=doc["remote"]
        # Route links within external docs to their local published equivalents.
        if doc.get("docs_prefix") is not None:
            prefix=doc["docs_prefix"].rstrip("/")+"/"
            candidate=path[len(prefix):] if path.startswith(prefix) else path
            if candidate in docs_map:
                return urlunsplit(("", "",rel(docs_map[candidate],current),parts.query,parts.fragment))
        url=remote_url(remote,path,raw=image)
        return urlunsplit((*urlsplit(url)[:3],parts.query,parts.fragment))
    if path.startswith("docs/"):
        key=path[5:]
        if key in docs_map:
            return urlunsplit(("", "",rel(docs_map[key],current),parts.query,parts.fragment))
        return urlunsplit(("", "",rel("media/"+path,current),parts.query,parts.fragment))
    if path=="content/README.md" or path=="README.md":
        return rel("index.html",current)+(("#"+parts.fragment) if parts.fragment else "")
    return value


def convert(doc,current,docs_map):
    result=subprocess.run(["pandoc","-f","gfm","-t","html5","--no-highlight"],
                          input=doc["text"],capture_output=True,text=True,check=True)
    tree=lx.fragment_fromstring(result.stdout,create_parent="div")
    for element in list(tree.iterdescendants()):
        if not isinstance(element.tag,str):
            if element.getparent() is not None: element.drop_tree()
            continue
        tag=element.tag.lower()
        if tag in {"script","style","iframe","object","embed","form","svg","math"}:
            element.drop_tree(); continue
        if tag not in SAFE_TAGS:
            element.drop_tag(); continue
        for key in list(element.attrib):
            if key not in SAFE_ATTRS:
                del element.attrib[key]
        for attr in ("href","src"):
            if attr in element.attrib:
                try: dest=local_link(element.attrib[attr],current,doc,docs_map,attr=="src")
                except ValueError: dest=None
                if dest is None: del element.attrib[attr]
                else: element.attrib[attr]=dest
        if "srcset" in element.attrib:
            replacements=[]
            for item in element.attrib["srcset"].split(","):
                fields=item.strip().split()
                if not fields: continue
                try: dest=local_link(fields[0],current,doc,docs_map,True)
                except ValueError: dest=None
                if dest: replacements.append(" ".join([dest,*fields[1:]]))
            if replacements: element.attrib["srcset"]=", ".join(replacements)
            else: del element.attrib["srcset"]
        if tag=="input":
            if element.get("type")!="checkbox": element.drop_tree(); continue
            element.attrib["disabled"]="disabled"
    toc=[]
    used=set()
    for element in tree.xpath(".//h1|.//h2|.//h3"):
        title=element.text_content().strip()
        id_=element.get("id") or re.sub(r"[^a-z0-9]+","-",title.lower()).strip("-") or "section"
        original=id_; i=2
        while id_ in used: id_=f"{original}-{i}"; i+=1
        used.add(id_); element.set("id",id_)
        if element.tag!="h1": toc.append((id_,title,element.tag[-1]))
    title=next((x.text_content().strip() for x in tree.xpath(".//h1")),doc["label"])
    rendered=(esc(tree.text) if tree.text else "")+"".join(lx.tostring(x,encoding="unicode",method="html") for x in tree)
    return rendered,toc,title," ".join(tree.text_content().split())


def page(cfg,current,content,toc,title,nav,source,home=False):
    root=rel("index.html",current).removesuffix("index.html")
    def url(target): return esc(rel(target,current))
    def item(label,target):
        active=' aria-current="page"' if target==current else ""
        return f'<a href="{url(target)}"{active}>{esc(label)}</a>'
    docs_link=nav[0][1] if nav else "index.html"
    top=item("Overview","index.html")+item("Documentation",docs_link)+f'<a href="{esc(cfg["github"])}">GitHub ↗</a>'
    sidebar='<div class="side-label">Project</div>'+item("Overview","index.html")+'<div class="side-label">Documentation</div>'+''.join(item(a,b) for a,b in nav)
    sidebar+=f'<div class="side-external"><a href="{esc(cfg["project"])}">Project board ↗</a><a href="{esc(cfg["github"])}">Source on GitHub ↗</a></div>'
    outline='<aside class="toc"><strong>On this page</strong>'+''.join(f'<a class="level{level}" href="#{esc(id_)}">{esc(text)}</a>' for id_,text,level in toc)+'</aside>' if toc else '<aside></aside>'
    if home:
        hero=f'''<section class="hero"><h1>Intelligence takes shape.</h1><p>{esc(cfg["description"])}</p><div class="cta"><a class="button primary" href="{url(docs_link)}">Read documentation →</a><a class="button" href="{esc(cfg["github"])}">View on GitHub ↗</a></div></section>'''
        card=f'<section class="card"><div class="card-head"><span>README.md</span>{source}</div><article class="markdown">{content}</article></section>'
        cards='<div class="doc-grid">'+''.join(f'<a class="doc-link" href="{url(target)}"><strong>{esc(label)} →</strong><span>Documentation</span></a>' for label,target in nav[:4])+'</div>' if nav else ''
        main=hero+card+cards
    else:
        main=f'<div class="breadcrumb"><a href="{url("index.html")}">Home</a><span>/</span><span>{esc(title)}</span></div><article class="markdown">{content}</article><div class="breadcrumb">{source}</div>'
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(cfg["name"])} — {esc("Open Avatar Protocol" if home else title)}</title><meta name="description" content="{esc(cfg["description"])}">
<link rel="stylesheet" href="{url("assets/style.css")}"><script defer src="{url("assets/site.js")}"></script></head>
<body data-root="{esc(root)}">
<header class="header"><div class="header-inner"><button id="menu" class="menu" aria-label="Toggle navigation" aria-expanded="false">Menu</button><a class="brand" href="{url("index.html")}"><span class="mark" aria-hidden="true">vP</span>{esc(cfg["name"])}</a><nav class="top-nav" aria-label="Main">{top}</nav><div class="header-actions"><button class="theme" id="theme" aria-label="Switch color theme">Theme: Auto</button></div></div></header>
<div class="layout"><aside class="sidebar"><input class="search" id="search" type="search" aria-label="Search documentation" placeholder="Search docs…"><div class="search-results" id="results" aria-live="polite" hidden></div><nav aria-label="Documentation">{sidebar}</nav></aside><main class="{"home" if home else "docs"}">{main}</main>{outline}</div>
<footer class="footer"><span>{esc(cfg["name"])} · Open protocol</span><a href="{esc(cfg["github"])}">GitHub organization ↗</a></footer>
</body></html>'''


def build(sync=False):
    cfg=json.loads((ROOT/"site.json").read_text())
    OUT.mkdir(exist_ok=True)
    shutil.copytree(ROOT/"assets",OUT/"assets",dirs_exist_ok=True)
    readme={"text":(ROOT/"content/README.md").read_text(),"label":"Overview","source_path":"content/README.md"}
    if sync and cfg.get("readme"):
        src=cfg["readme"]; path=safe_path(src["path"])
        try:
            with urlopen(remote_url(src,path,True),timeout=15) as response:
                text=response.read(2_000_001)
                if len(text)>2_000_000: raise ValueError("README too large")
                readme.update(text=text.decode(),source_path=path,remote=src)
        except (OSError,ValueError) as error:
            print(f"WARNING: Organization README unavailable; using local starter. ({type(error).__name__})")
    with tempfile.TemporaryDirectory() as temp:
        docs_dir=ROOT/"docs"; external=None
        if sync and cfg.get("external_docs"):
            external=cfg["external_docs"]; clone=Path(temp)/"repository"
            subprocess.run(["git","clone","--depth","1","--branch",external.get("ref","main"),
                            f'https://github.com/{repository(external)}.git',str(clone)],check=True,
                            env={**os.environ,"GIT_TERMINAL_PROMPT":"0"})
            docs_dir=clone/safe_path(external.get("path","docs"))
            if not docs_dir.is_dir(): raise ValueError("External docs folder not found")
        files=sorted(p for p in docs_dir.rglob("*.md") if p.is_file() and not p.is_symlink())
        keys={p.relative_to(docs_dir).as_posix():p for p in files}
        if not keys: raise ValueError("No Markdown docs found")
        docs_map={k:output_doc(k) for k in keys}
        labels={x["file"]:x["label"] for x in cfg.get("navigation",[]) if x["file"] in keys}
        order=list(labels)+sorted(keys.keys()-labels.keys())
        docs=[]
        for key in order:
            path=keys[key]; source_path="docs/"+key
            doc={"text":path.read_text(encoding="utf-8"),"source_path":source_path,"label":labels.get(key,path.stem.replace("-"," ").title())}
            if external:
                prefix=safe_path(external.get("path","docs"))
                doc.update(source_path=prefix+"/"+key,remote=external,docs_prefix=prefix)
            docs.append((docs_map[key],doc))
        nav=[(d["label"],target) for target,d in docs]
        index=[]
        for target,doc in [("index.html",readme),*docs]:
            markup,toc,title,plain=convert(doc,target,docs_map)
            source=f'<a href="{esc(remote_url(doc["remote"],doc["source_path"]))}">View source ↗</a>' if doc.get("remote") else ('<span>Local starter README</span>' if target=="index.html" else "")
            path=OUT/target;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(page(cfg,target,markup,toc,title,nav,source,target=="index.html"),encoding="utf-8")
            index.append({"title":title,"url":target,"text":plain})
        for asset in docs_dir.rglob("*"):
            if asset.is_file() and not asset.is_symlink() and asset.suffix.lower() in {".png",".jpg",".jpeg",".gif",".webp",".pdf"}:
                output=OUT/"media/docs"/asset.relative_to(docs_dir);output.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(asset,output)
        (OUT/"search.json").write_text(json.dumps(index,ensure_ascii=False),encoding="utf-8")
        (OUT/".nojekyll").touch()
        print(f"Built {len(index)} pages in {OUT}")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--sync",action="store_true",help="Fetch configured public GitHub sources")
    build(parser.parse_args().sync)
