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


ICONS = {
    "book": '<path d="M12 7c-2.5-2-5.5-2-9-1v13c3.5-1 6.5-1 9 1s5.5-2 9-1V6c-3.5-1-6.5-1-9 1Z"/><path d="M12 7v13"/>',
    "git": '<circle cx="6" cy="5" r="2"/><circle cx="18" cy="6" r="2"/><circle cx="6" cy="19" r="2"/><path d="M6 7v10M18 8v2a4 4 0 0 1-4 4H6"/>',
    "file": '<path d="M7 3h7l4 4v14H7zM14 3v5h5M10 12h5m-5 4h5"/>',
    "search": '<circle cx="11" cy="11" r="6"/><path d="m16 16 4 4"/>',
    "menu": '<path d="M4 6h16M4 12h16M4 18h16"/>',
    "theme": '<circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 1 0 18Z" fill="currentColor" stroke="none"/>',
    "list": '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
    "github": '<path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.87a3.37 3.37 0 0 0-.94-2.61c3.14-.35 6.44-1.54 6.44-7A5.44 5.44 0 0 0 20 4.77A5.07 5.07 0 0 0 19.91 1S18.73.65 16 2.48a13.4 13.4 0 0 0-7 0C6.27.65 5.09 1 5.09 1A5.07 5.07 0 0 0 5 4.77a5.44 5.44 0 0 0-1.5 3.78c0 5.42 3.3 6.61 6.44 7A3.37 3.37 0 0 0 9 18.13V22"/>',
}

def icon(key):
    return '<svg class="ui-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'+ICONS[key]+'</svg>'


def page(cfg,current,content,toc,title,nav,source,home=False):
    root=rel("index.html",current).removesuffix("index.html")
    def url(target): return esc(rel(target,current))
    def item(label,target,kind="file"):
        active=' aria-current="page"' if target==current else ""
        return f'<a href="{url(target)}"{active}>{icon(kind)}<span>{esc(label)}</span></a>'
    docs_link=nav[0][1] if nav else "index.html"
    top=item("Documentation",docs_link,"book")+f'<a href="{esc(cfg["github"])}">{icon("github")}<span>View on GitHub</span></a>'
    # Brand provides home navigation; docs sidebar is for page-level links only.
    sidebar='<div class="side-label">Documentation</div>'+''.join(item(a,b) for a,b in nav)
    outline='<aside class="toc"><strong>'+icon("list")+' On this page</strong>'+''.join(f'<a class="level{level}" href="#{esc(id_)}">{esc(text)}</a>' for id_,text,level in toc)+'</aside>' if toc else '<aside></aside>'
    if home:
        # Keep every README block, but render its opening section as the hero.
        # No added slogan or duplicate project description.
        tree=lx.fragment_fromstring(content,create_parent="div")
        opening=[]; rest=[]; section_started=False
        for node in tree:
            if node.tag in ("h2","h3"): section_started=True
            (rest if section_started else opening).append(lx.tostring(node,encoding="unicode",method="html"))
        intro=(esc(tree.text) if tree.text else "")+"".join(opening)
        remainder="".join(rest)
        hero=f'<section class="hero"><article class="markdown">{intro}</article></section>'
        main=hero+f'<article class="markdown landing-content">{remainder}</article>'
        if source and source.startswith("<span>"): main+=f'<div class="source-note">{source}</div>'
    else:
        main=f'<article class="markdown">{content}</article>'
    menu='' if home else f'<button id="menu" class="menu icon-button" aria-label="Toggle documentation navigation" title="Toggle documentation navigation" aria-expanded="false">{icon("menu")}</button>'
    sidebar_html='' if home else f'<aside class="sidebar"><label class="search-wrap">{icon("search")}<input class="search" id="search" type="search" aria-label="Search documentation" placeholder="Search docs…"></label><div class="search-results" id="results" aria-live="polite" hidden></div><nav aria-label="Documentation">{sidebar}</nav></aside>'
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><link rel="icon" type="image/png" href="{url('assets/icon.png')}">
<title>{esc(cfg["name"])} — {esc("Open Avatar Protocol" if home else title)}</title><meta name="description" content="{esc(cfg["description"])}">
<link rel="stylesheet" href="{url("assets/style.css")}"><script defer src="{url("assets/site.js")}"></script></head>
<body data-root="{esc(root)}">
<header class="header"><div class="header-inner">{menu}<a class="brand" href="{url("index.html")}" aria-label="{esc(cfg["name"])} home"><img class="logo" src="{url('assets/icon.png')}" alt="">{esc(cfg["name"])}</a><nav class="top-nav" aria-label="Main">{top}</nav><div class="header-actions"><button class="theme icon-button" id="theme" aria-label="Switch color theme" title="Theme: Auto">{icon("theme")}</button></div></div></header>
<div class="layout{" landing-layout" if home else ""}">{sidebar_html}<main class="{"home" if home else "docs"}">{main}</main>{"" if home else outline}</div>
</body></html>'''


def build(sync=False):
    cfg=json.loads((ROOT/"site.json").read_text())
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(exist_ok=True)
    shutil.copytree(ROOT/"assets",OUT/"assets",dirs_exist_ok=True)
    readme={"text":(ROOT/"content/README.md").read_text(),"label":"Overview","source_path":"content/README.md"}
    with tempfile.TemporaryDirectory() as temp:
        clones={}
        def clone_source(src):
            key=(repository(src),src.get("ref","main"))
            if key not in clones:
                destination=Path(temp)/f"repo-{len(clones)}"
                subprocess.run(["git","clone","--depth","1","--branch",key[1],
                                f"https://github.com/{key[0]}.git",str(destination)],check=True,
                                env={**os.environ,"GIT_TERMINAL_PROMPT":"0"})
                clones[key]=destination
            return clones[key]

        def resolve_case(root,path):
            current=root
            for part in PurePosixPath(safe_path(path)).parts:
                if (current/part).exists(): current/=part; continue
                matches=[p for p in current.iterdir() if p.name.casefold()==part.casefold()] if current.is_dir() else []
                if len(matches)==1: current=matches[0]
                else: return current/part
            return current

        if sync and cfg.get("readme"):
            src=cfg["readme"]; repo=clone_source(src)
            path=resolve_case(repo,src["path"])
            if path.is_file() and not path.is_symlink():
                readme.update(text=path.read_text(encoding="utf-8"),source_path=path.relative_to(repo).as_posix(),remote=src)
            else:
                print(f"WARNING: README {src['path']} not found in {src['repository']}; using local starter.")
        docs_dir=ROOT/"docs"; external=None; missing_docs=False
        if sync and cfg.get("external_docs"):
            external=cfg["external_docs"]; clone=clone_source(external)
            docs_dir=resolve_case(clone,external.get("path","docs"))
            missing_docs=not docs_dir.is_dir()
            if missing_docs:
                print(f"WARNING: No docs folder at {external.get('path','docs')} in {external['repository']}; publishing landing page and documentation availability message.")
            else:
                actual_prefix=docs_dir.relative_to(clone).as_posix()
                if readme.get("remote") and (repository(readme["remote"]),readme["remote"].get("ref","main"))==(repository(external),external.get("ref","main")):
                    readme["docs_prefix"]=actual_prefix
        files=sorted(p for p in docs_dir.rglob("*") if p.is_file() and not p.is_symlink() and p.suffix.lower()==".md") if not missing_docs else []
        keys={p.relative_to(docs_dir).as_posix():p for p in files}
        docs_map={k:output_doc(k) for k in keys}
        labels={x["file"]:x["label"] for x in cfg.get("navigation",[]) if x["file"] in keys}
        order=list(labels)+sorted(keys.keys()-labels.keys())
        docs=[]
        for key in order:
            path=keys[key]; source_path="docs/"+key
            doc={"text":path.read_text(encoding="utf-8"),"source_path":source_path,"label":labels.get(key,path.stem.replace("-"," ").title())}
            if external:
                prefix=actual_prefix
                doc.update(source_path=prefix+"/"+key,remote=external,docs_prefix=prefix)
            docs.append((docs_map[key],doc))
        if not docs:
            docs=[("docs/index.html",{"text":"# Documentation\n\nDocumentation is not available in the configured source yet. Check the project repository for updates.","source_path":"docs/index.md","label":"Documentation"})]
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
