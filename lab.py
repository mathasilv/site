#!/usr/bin/env python3
"""
MATHASILV's LAB — Publisher Studio & CLI (zero external dependencies)

Uso rápido:
  python lab.py                      # Abre o Studio visual no navegador (Posts + Fotos + Deploy)
  python lab.py post "Meu Projeto"   # Cria post em Markdown e atualiza posts/posts.json
  python lab.py photo img.jpg "Desc" # Copia foto para photos/ e atualiza photos/photos.json
  python lab.py sync                 # Sincroniza pastas posts/ e photos/ com os arquivos JSON
  python lab.py publish "msg"        # Faz git add, commit e push para publicar na Vercel
"""

import argparse
import base64
import datetime
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.parse
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POSTS_DIR = ROOT / "posts"
POSTS_JSON = POSTS_DIR / "posts.json"
PHOTOS_DIR = ROOT / "photos"
PHOTOS_JSON = PHOTOS_DIR / "photos.json"

VALID_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}
# Arquivos auxiliares/legados em photos/ que não entram automaticamente na galeria pelo sync
LEGACY_PHOTO_IGNORE = {"spinning-planet.gif", "satellite.gif", "sattracker-demo.gif"}


def today_str() -> str:
    return datetime.date.today().isoformat()


def slugify(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", norm.lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)[:48]
    return slug or f"post-{today_str()}"


def safe_filename(name: str) -> str:
    base = Path(name).name
    stem = slugify(Path(base).stem)
    ext = Path(base).suffix.lower()
    if ext not in VALID_IMAGE_EXTS:
        raise ValueError(f"Extensão não suportada: {ext}")
    return f"{stem}{ext}"


def validate_slug(slug: str) -> str:
    if not re.match(r"^[a-z0-9][a-z0-9-]*$", slug):
        raise ValueError(f"Slug inválido: '{slug}'. Use apenas letras minúsculas, números e hífen.")
    return slug


def load_json(path: Path, default):
    if not path.is_file():
        return default
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def load_posts():
    posts = load_json(POSTS_JSON, [])
    posts.sort(key=lambda p: p.get("date", ""), reverse=True)
    return posts


def save_posts(posts):
    posts.sort(key=lambda p: p.get("date", ""), reverse=True)
    save_json(POSTS_JSON, posts)


def load_photos():
    raw = load_json(PHOTOS_JSON, [])
    out = []
    for item in raw:
        if isinstance(item, str):
            out.append({"file": item, "caption": item, "tag": "", "date": ""})
        elif isinstance(item, dict) and item.get("file"):
            out.append({
                "file": item["file"],
                "caption": item.get("caption") or item["file"],
                "tag": item.get("tag", ""),
                "date": item.get("date", ""),
            })
    return out


def save_photos(photos):
    save_json(PHOTOS_JSON, photos)


def parse_frontmatter(text: str):
    """Lê frontmatter YAML simples (title, date, excerpt, tags, cover) de um .md."""
    meta = {}
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        return meta
    lines = text.splitlines()
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx is None:
        return meta
    for line in lines[1:end_idx]:
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip().lower()
        v = v.strip().strip('"').strip("'")
        if k == "tags":
            meta[k] = [t.strip() for t in v.strip("[]").split(",") if t.strip()]
        elif v:
            meta[k] = v
    return meta


def create_or_update_post(
    slug: str,
    title: str,
    date: str,
    excerpt: str,
    tags,
    cover: str,
    content: str,
    fmt: str = "md",
):
    slug = validate_slug(slug)
    fmt = "html" if fmt == "html" else "md"
    POSTS_DIR.mkdir(parents=True, exist_ok=True)
    target = POSTS_DIR / f"{slug}.{fmt}"
    target.write_text(content, encoding="utf-8")

    # Se converteu formato, mantém o arquivo antigo intacto apenas se for igual; remove conflito de extensão diferente
    other = POSTS_DIR / f"{slug}.{'html' if fmt == 'md' else 'md'}"
    if other.exists() and other != target:
        other.unlink()

    clean_tags = [t.strip() for t in (tags or []) if t and t.strip()]
    entry = {
        "id": slug,
        "title": title.strip() or slug.upper(),
        "date": date.strip() or today_str(),
        "excerpt": excerpt.strip() or "Sem descrição.",
        "tags": clean_tags,
        "format": fmt,
    }
    if cover and cover.strip():
        entry["cover"] = cover.strip()

    posts = load_posts()
    replaced = False
    for i, p in enumerate(posts):
        if p.get("id") == slug:
            posts[i] = entry
            replaced = True
            break
    if not replaced:
        posts.insert(0, entry)
    save_posts(posts)
    return entry


def delete_post(slug: str):
    slug = validate_slug(slug)
    posts = [p for p in load_posts() if p.get("id") != slug]
    save_posts(posts)
    for ext in ("md", "html"):
        p = POSTS_DIR / f"{slug}.{ext}"
        if p.exists():
            p.unlink()


def add_photo_bytes(filename: str, raw_bytes: bytes, caption: str, tag: str = "", date: str = ""):
    PHOTOS_DIR.mkdir(parents=True, exist_ok=True)
    fname = safe_filename(filename)
    dest = PHOTOS_DIR / fname
    # Evita sobrescrever arquivo diferente por acidente
    if dest.exists():
        stem = dest.stem
        ext = dest.suffix
        n = 2
        while (PHOTOS_DIR / f"{stem}-{n}{ext}").exists():
            n += 1
        fname = f"{stem}-{n}{ext}"
        dest = PHOTOS_DIR / fname

    dest.write_bytes(raw_bytes)
    photos = load_photos()
    entry = {
        "file": fname,
        "caption": caption.strip() or Path(fname).stem.replace("-", " ").title(),
        "tag": tag.strip(),
        "date": date.strip() or today_str(),
    }
    photos.insert(0, entry)
    save_photos(photos)
    return entry


def sync_all():
    """Sincroniza automaticamente arquivos soltos em posts/ e photos/ com os JSONs."""
    posts = load_posts()
    by_id = {p["id"]: p for p in posts if p.get("id")}
    added_posts = []
    removed_posts = []

    # Remove entradas do JSON cujo arquivo não existe mais
    kept_posts = []
    for p in posts:
        pid = p.get("id", "")
        md_file = POSTS_DIR / f"{pid}.md"
        html_file = POSTS_DIR / f"{pid}.html"
        if md_file.is_file():
            p["format"] = "md"
            kept_posts.append(p)
        elif html_file.is_file():
            p["format"] = "html"
            kept_posts.append(p)
        else:
            removed_posts.append(pid)

    kept_ids = {p["id"] for p in kept_posts}

    # Descobre novos arquivos .md ou .html em posts/
    if POSTS_DIR.is_dir():
        for f in sorted(POSTS_DIR.iterdir()):
            if f.name.startswith("_") or f.suffix.lower() not in {".md", ".html"}:
                continue
            slug = f.stem
            if not re.match(r"^[a-z0-9][a-z0-9-]*$", slug) or slug in kept_ids:
                continue
            fmt = "md" if f.suffix.lower() == ".md" else "html"
            text = f.read_text(encoding="utf-8", errors="replace")
            fm = parse_frontmatter(text) if fmt == "md" else {}
            entry = {
                "id": slug,
                "title": fm.get("title") or slug.replace("-", " ").upper(),
                "date": fm.get("date") or today_str(),
                "excerpt": fm.get("excerpt") or "Novo post adicionado via sync.",
                "tags": fm.get("tags") or [],
                "format": fmt,
            }
            if fm.get("cover"):
                entry["cover"] = fm["cover"]
            kept_posts.append(entry)
            kept_ids.add(slug)
            added_posts.append(slug)

    save_posts(kept_posts)

    # Sincroniza fotos
    photos = load_photos()
    valid_photos = [p for p in photos if (PHOTOS_DIR / p["file"]).is_file()]
    removed_photos = [p["file"] for p in photos if not (PHOTOS_DIR / p["file"]).is_file()]
    known_files = {p["file"] for p in valid_photos}
    added_photos = []

    if PHOTOS_DIR.is_dir():
        for f in sorted(PHOTOS_DIR.iterdir()):
            if (
                not f.is_file()
                or f.suffix.lower() not in VALID_IMAGE_EXTS
                or f.name in LEGACY_PHOTO_IGNORE
                or f.name in known_files
            ):
                continue
            valid_photos.insert(0, {
                "file": f.name,
                "caption": f.stem.replace("-", " ").replace("_", " ").title(),
                "tag": "Lab",
                "date": today_str(),
            })
            known_files.add(f.name)
            added_photos.append(f.name)

    save_photos(valid_photos)

    return {
        "added_posts": added_posts,
        "removed_posts": removed_posts,
        "added_photos": added_photos,
        "removed_photos": removed_photos,
        "total_posts": len(kept_posts),
        "total_photos": len(valid_photos),
    }


def run_git(args):
    res = subprocess.run(
        ["git"] + args,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return res.returncode, (res.stdout + res.stderr).strip()


def git_status_summary():
    code, out = run_git(["status", "--short"])
    return {"ok": code == 0, "status": out}


def git_publish(message: str = ""):
    sync_all()
    code, status = run_git(["status", "--short"])
    if code != 0:
        return {"ok": False, "log": status}
    if not status.strip():
        return {"ok": True, "log": "Nenhuma alteração pendente para publicar."}

    msg = message.strip() or f"content: update site ({today_str()})"
    logs = []
    for cmd in (["add", "-A"], ["commit", "-m", msg], ["push", "origin", "main"]):
        c, o = run_git(cmd)
        logs.append(f"$ git {' '.join(cmd)}\n{o}")
        if c != 0:
            return {"ok": False, "log": "\n\n".join(logs)}
    return {"ok": True, "log": "\n\n".join(logs)}


# ==========================================================================
# STUDIO WEB UI (SERVED ONLY ON 127.0.0.1)
# ==========================================================================

STUDIO_HTML = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>LAB STUDIO — Publicador Local</title>
  <link rel="stylesheet" href="/assets/style.css" />
  <style>
    .studio-tabs { display:flex; gap:8px; flex-wrap:wrap; }
    .studio-grid { display:grid; grid-template-columns:280px minmax(0,1fr); gap:16px; align-items:start; }
    .item-list { display:flex; flex-direction:column; gap:6px; max-height:600px; overflow:auto; }
    .list-row {
      display:flex; align-items:center; justify-content:space-between; gap:8px;
      padding:8px 10px; border-radius:8px; background:#142034; border:1px solid #2f4563;
      cursor:pointer; text-align:left; font-family:var(--font-body); font-size:12px; color:#dcebf9;
    }
    .list-row:hover { border-color:#20c8f5; background:#1b2c47; }
    .list-row.is-active { background:linear-gradient(180deg,#124a78 0%,#0b3257 100%); border-color:#6ef2ff; color:#ffffff; font-weight:bold; }
    .field-grid { display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:10px; }
    .field { display:flex; flex-direction:column; gap:4px; margin-bottom:10px; }
    .field label { font-family:var(--font-mono); font-size:11px; color:#8fb2d6; text-transform:uppercase; }
    .field input, .field select, .field textarea {
      width:100%; padding:8px 10px; border-radius:7px; border:1px solid #355073;
      background:#081224; color:#e4f2ff; font-family:var(--font-body); font-size:12.5px;
    }
    .field input:focus, .field select:focus, .field textarea:focus {
      outline:none; border-color:#20c8f5; box-shadow:0 0 8px rgba(32,200,245,0.3);
    }
    .field textarea { font-family:var(--font-mono); min-height:260px; resize:vertical; line-height:1.55; }
    .md-toolbar { display:flex; gap:6px; flex-wrap:wrap; margin-bottom:8px; }
    .editor-split { display:grid; grid-template-columns:1fr 1fr; gap:12px; }
    .preview-pane {
      padding:12px 14px; border-radius:8px; border:1px solid #314b6e; background:#0b1424;
      min-height:260px; max-height:460px; overflow:auto;
    }
    .drop-zone {
      border:2px dashed #20c8f5; border-radius:12px; padding:26px 16px; text-align:center;
      background:linear-gradient(180deg,#0c1b33 0%,#081326 100%); color:#dcebf9; cursor:pointer;
      transition:all 0.15s ease; margin-bottom:12px;
    }
    .drop-zone.is-drag { background:#112c52; border-color:#6ef2ff; transform:scale(1.01); }
    .photo-admin-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(230px,1fr)); gap:12px; }
    .photo-admin-card {
      padding:10px; border-radius:10px; background:#142034; border:1px solid #314866;
      display:flex; flex-direction:column; gap:7px;
    }
    .photo-admin-card input {
      background:#081224; color:#e4f2ff; border:1px solid #355073 !important;
    }
    .photo-admin-card img { width:100%; aspect-ratio:4/3; object-fit:cover; border-radius:6px; border:1px solid #355275; }
    .toast {
      position:fixed; bottom:18px; right:18px; padding:10px 16px; border-radius:999px;
      background:linear-gradient(180deg,#051430 0%,#0b295c 100%); color:#6ef2ff;
      border:1.5px solid #20c8f5; font-family:var(--font-mono); font-size:12px;
      box-shadow:0 8px 24px rgba(0,0,0,0.65); display:none; z-index:9999;
    }
    .danger-btn {
      padding:5px 12px; border-radius:999px; border:1px solid #b83b4e; background:#38121b;
      color:#ff9aa8; font-family:var(--font-pixel); font-size:8.5px; cursor:pointer;
    }
    .danger-btn:hover { background:#541a28; color:#ffffff; }
    .hidden { display:none !important; }
    @media (max-width:900px) { .studio-grid, .editor-split, .field-grid { grid-template-columns:1fr; } }
  </style>
</head>
<body>
  <div class="lab-shell">
    <header class="lab-masthead">
      <div class="brand-lockup">
        <span class="brand-text">
          <span class="brand-name">MATHASILV LAB STUDIO</span>
          <span class="brand-sub">LOCAL PUBLISHER // MARKDOWN + PHOTOS + GIT PUSH</span>
        </span>
      </div>
      <div class="studio-tabs">
        <button class="nav-tab is-active" data-tab="posts" type="button"><span class="tab-idx">01</span><span>POSTS</span></button>
        <button class="nav-tab" data-tab="photos" type="button"><span class="tab-idx">02</span><span>FOTOS</span></button>
        <button class="nav-tab" data-tab="publish" type="button"><span class="tab-idx">03</span><span>PUBLICAR</span></button>
        <a class="silver-btn" href="/index.html" target="_blank">VER SITE ↗</a>
      </div>
    </header>

    <!-- TAB 1: POSTS -->
    <section id="tab-posts" class="studio-grid">
      <aside class="chrome-panel">
        <div class="panel-header">
          <h2 class="panel-title">SEUS POSTS</h2>
          <button class="aqua-btn" id="btn-new-post" type="button">+ NOVO</button>
        </div>
        <div class="panel-body">
          <div class="item-list" id="studio-post-list"></div>
        </div>
      </aside>

      <main class="chrome-panel">
        <div class="panel-header panel-header--accent">
          <h2 class="panel-title" id="post-form-heading">NOVO POST (MARKDOWN)</h2>
          <span class="panel-meta" id="post-fmt-badge">MD</span>
        </div>
        <div class="panel-body">
          <div class="field-grid">
            <div class="field">
              <label>Título</label>
              <input id="p-title" type="text" placeholder="Ex: Estação LoRa v6" />
            </div>
            <div class="field">
              <label>Slug (URL do post)</label>
              <input id="p-slug" type="text" placeholder="estacao-lora-v6" />
            </div>
          </div>

          <div class="field-grid">
            <div class="field">
              <label>Data</label>
              <input id="p-date" type="date" />
            </div>
            <div class="field">
              <label>Tags (separadas por vírgula)</label>
              <input id="p-tags" type="text" placeholder="ESP32, Satélite, C++" />
            </div>
          </div>

          <div class="field-grid">
            <div class="field">
              <label>Resumo (aparece nos cards)</label>
              <input id="p-excerpt" type="text" placeholder="Breve descrição do projeto..." />
            </div>
            <div class="field">
              <label>Foto de capa (opcional)</label>
              <select id="p-cover"><option value="">— Sem capa —</option></select>
            </div>
          </div>

          <div class="md-toolbar">
            <button class="silver-btn" type="button" data-md="## Subtítulo\n\n">H2</button>
            <button class="silver-btn" type="button" data-md="**negrito**">NEGRITO</button>
            <button class="silver-btn" type="button" data-md="```python\n# código aqui\n```\n">CÓDIGO</button>
            <button class="silver-btn" type="button" data-md="- Item 1\n- Item 2\n">LISTA</button>
            <button class="silver-btn" type="button" id="btn-insert-photo">INSERIR FOTO DA GALERIA</button>
            <button class="silver-btn" type="button" data-md="[ACESSAR CÓDIGO NO GITHUB](https://github.com/mathasilv/)">LINK GITHUB</button>
          </div>

          <div class="editor-split">
            <div class="field" style="margin:0;">
              <label>Conteúdo (<span id="editor-mode-label">Markdown</span>)</label>
              <textarea id="p-content" placeholder="Escreva em Markdown aqui..."></textarea>
            </div>
            <div class="field" style="margin:0;">
              <label>Preview ao Vivo</label>
              <div class="preview-pane" id="post-root"></div>
            </div>
          </div>

          <div style="display:flex;justify-content:space-between;align-items:center;margin-top:14px;flex-wrap:wrap;gap:10px;">
            <div style="display:flex;gap:8px;align-items:center;">
              <button class="aqua-btn" id="btn-save-post" type="button">SALVAR POST</button>
              <a class="silver-btn hidden" id="btn-view-post" href="#" target="_blank">ABRIR NO SITE ↗</a>
            </div>
            <button class="danger-btn hidden" id="btn-delete-post" type="button">EXCLUIR POST</button>
          </div>
        </div>
      </main>
    </section>

    <!-- TAB 2: PHOTOS -->
    <section id="tab-photos" class="hidden" style="display:flex;flex-direction:column;gap:16px;">
      <section class="chrome-panel">
        <div class="panel-header panel-header--accent">
          <h2 class="panel-title">ADICIONAR NOVA FOTO À GALERIA</h2>
          <span class="panel-meta">JPG · PNG · WEBP · GIF</span>
        </div>
        <div class="panel-body">
          <div class="drop-zone" id="drop-zone">
            <strong style="font-family:var(--font-display);font-size:13px;">ARRASTE UMA IMAGEM AQUI OU CLIQUE PARA ESCOLHER</strong>
            <div id="picked-file-name" style="margin-top:6px;font-family:var(--font-mono);color:#8fb2d6;">Nenhum arquivo selecionado</div>
            <input id="photo-file-input" type="file" accept="image/*" class="hidden" />
          </div>

          <div class="field-grid">
            <div class="field">
              <label>Legenda (Caption)</label>
              <input id="ph-caption" type="text" placeholder="Ex: Antena helicoidal 433MHz" />
            </div>
            <div class="field">
              <label>Categoria / Tag</label>
              <input id="ph-tag" type="text" placeholder="Hardware, GUI, Schematic, Space..." value="Hardware" />
            </div>
          </div>

          <button class="aqua-btn" id="btn-upload-photo" type="button">ENVIAR FOTO PARA GALERIA</button>
        </div>
      </section>

      <section class="chrome-panel">
        <div class="panel-header">
          <h2 class="panel-title">FOTOS NA GALERIA</h2>
          <span class="panel-meta" id="photo-total-badge">0 FOTOS</span>
        </div>
        <div class="panel-body">
          <div class="photo-admin-grid" id="studio-photo-grid"></div>
        </div>
      </section>
    </section>

    <!-- TAB 3: PUBLISH -->
    <section id="tab-publish" class="chrome-panel hidden">
      <div class="panel-header panel-header--accent">
        <h2 class="panel-title">SINCRONIZAR &amp; PUBLICAR NO GITHUB / VERCEL</h2>
        <span class="panel-meta">BRANCH: MAIN</span>
      </div>
      <div class="panel-body">
        <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px;">
          <button class="silver-btn" id="btn-sync" type="button">SINCRONIZAR PASTAS (SYNC)</button>
          <button class="silver-btn" id="btn-refresh-git" type="button">ATUALIZAR GIT STATUS</button>
          <a class="silver-btn" href="/index.html" target="_blank">PREVIEW DO SITE ↗</a>
        </div>

        <div class="field">
          <label>Alterações pendentes (git status)</label>
          <pre id="git-status-box" class="lcd-screen" style="margin:0;min-height:80px;font-family:var(--font-mono);font-size:12px;">Carregando...</pre>
        </div>

        <div class="field">
          <label>Mensagem do Commit</label>
          <input id="git-msg" type="text" placeholder="content: novo post / fotos no lab" />
        </div>

        <button class="aqua-btn" id="btn-publish" type="button">COMMIT &amp; PUSH PARA O SITE NO AR ▸</button>

        <pre id="git-log-box" class="lcd-screen hidden" style="margin-top:12px;font-family:var(--font-mono);font-size:11.5px;white-space:pre-wrap;"></pre>
      </div>
    </section>
  </div>

  <div class="toast" id="toast"></div>

  <script src="/assets/site.js"></script>
  <script src="/assets/markdown.js"></script>
  <script>
    (function () {
      var state = { posts: [], photos: [], currentSlug: null, currentFormat: "md", slugTouched: false, pickedFile: null };

      function toast(msg) {
        var t = document.getElementById("toast");
        t.textContent = msg;
        t.style.display = "block";
        clearTimeout(t._timer);
        t._timer = setTimeout(function () { t.style.display = "none"; }, 3200);
      }

      async function api(url, opts) {
        var r = await fetch(url, opts);
        var data = await r.json();
        if (!r.ok) throw new Error(data.error || "Erro na requisição");
        return data;
      }

      function slugify(s) {
        return s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
          .replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 48);
      }

      // Tabs
      document.querySelectorAll("[data-tab]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          var tab = btn.getAttribute("data-tab");
          document.querySelectorAll("[data-tab]").forEach(function (b) { b.classList.toggle("is-active", b === btn); });
          ["posts", "photos", "publish"].forEach(function (id) {
            document.getElementById("tab-" + id).classList.toggle("hidden", id !== tab);
          });
          if (tab === "publish") refreshGit();
        });
      });

      function updatePreview() {
        var txt = document.getElementById("p-content").value;
        var root = document.getElementById("post-root");
        if (state.currentFormat === "html") root.innerHTML = txt;
        else root.innerHTML = Site.renderMarkdown(txt);
      }

      function resetPostForm() {
        state.currentSlug = null;
        state.currentFormat = "md";
        state.slugTouched = false;
        document.getElementById("post-form-heading").textContent = "NOVO POST (MARKDOWN)";
        document.getElementById("post-fmt-badge").textContent = "MD";
        document.getElementById("editor-mode-label").textContent = "Markdown";
        document.getElementById("p-title").value = "";
        document.getElementById("p-slug").value = "";
        document.getElementById("p-slug").readOnly = false;
        document.getElementById("p-date").value = new Date().toISOString().slice(0, 10);
        document.getElementById("p-tags").value = "";
        document.getElementById("p-excerpt").value = "";
        document.getElementById("p-cover").value = "";
        document.getElementById("p-content").value = "## Sobre o Projeto\n\nEscreva aqui...\n\n### Hardware / Stack\n\n- Item 1\n- Item 2\n";
        document.getElementById("btn-delete-post").classList.add("hidden");
        document.getElementById("btn-view-post").classList.add("hidden");
        renderPostList();
        updatePreview();
      }

      async function loadPostForEdit(slug) {
        try {
          var data = await api("/__api__/post?id=" + encodeURIComponent(slug));
          state.currentSlug = slug;
          state.currentFormat = data.format || "md";
          state.slugTouched = true;
          document.getElementById("post-form-heading").textContent = "EDITANDO: " + (data.meta.title || slug);
          document.getElementById("post-fmt-badge").textContent = state.currentFormat.toUpperCase();
          document.getElementById("editor-mode-label").textContent = state.currentFormat === "html" ? "HTML (legado)" : "Markdown";
          document.getElementById("p-title").value = data.meta.title || "";
          document.getElementById("p-slug").value = slug;
          document.getElementById("p-slug").readOnly = true;
          document.getElementById("p-date").value = data.meta.date || "";
          document.getElementById("p-tags").value = (data.meta.tags || []).join(", ");
          document.getElementById("p-excerpt").value = data.meta.excerpt || "";
          document.getElementById("p-cover").value = data.meta.cover || "";
          document.getElementById("p-content").value = data.content || "";
          document.getElementById("btn-delete-post").classList.remove("hidden");
          var viewLink = document.getElementById("btn-view-post");
          viewLink.href = "/post.html?id=" + encodeURIComponent(slug);
          viewLink.classList.remove("hidden");
          renderPostList();
          updatePreview();
        } catch (e) {
          toast("Erro: " + e.message);
        }
      }

      function renderPostList() {
        var box = document.getElementById("studio-post-list");
        box.innerHTML = "";
        state.posts.forEach(function (p) {
          var b = document.createElement("button");
          b.type = "button";
          b.className = "list-row" + (state.currentSlug === p.id ? " is-active" : "");
          b.innerHTML = '<span style="overflow:hidden;text-overflow:ellipsis;">' + Site.esc(p.title) + '</span><span style="font-family:var(--font-mono);font-size:10px;opacity:0.7;white-space:nowrap;flex-shrink:0;">' + Site.esc(p.date || "") + '</span>';
          b.addEventListener("click", function () { loadPostForEdit(p.id); });
          box.appendChild(b);
        });
      }

      function renderCoverOptions() {
        var sel = document.getElementById("p-cover");
        var cur = sel.value;
        sel.innerHTML = '<option value="">— Sem capa —</option>';
        state.photos.forEach(function (ph) {
          var opt = document.createElement("option");
          opt.value = ph.file;
          opt.textContent = ph.caption + " (" + ph.file + ")";
          sel.appendChild(opt);
        });
        sel.value = cur;
      }

      function renderPhotoGrid() {
        var grid = document.getElementById("studio-photo-grid");
        document.getElementById("photo-total-badge").textContent = state.photos.length + " FOTOS";
        grid.innerHTML = "";
        state.photos.forEach(function (ph, idx) {
          var card = document.createElement("div");
          card.className = "photo-admin-card";
          card.innerHTML =
            '<img src="/photos/' + encodeURI(ph.file) + '" alt="' + Site.esc(ph.caption) + '" />' +
            '<div style="font-family:var(--font-mono);font-size:10.5px;color:#5d7491;">' + Site.esc(ph.file) + '</div>' +
            '<input type="text" value="' + Site.esc(ph.caption) + '" data-field="caption" placeholder="Legenda" style="padding:5px 7px;border:1px solid #9ab0c9;border-radius:5px;" />' +
            '<input type="text" value="' + Site.esc(ph.tag || "") + '" data-field="tag" placeholder="Categoria" style="padding:5px 7px;border:1px solid #9ab0c9;border-radius:5px;" />' +
            '<div style="display:flex;justify-content:space-between;gap:6px;">' +
            '  <button class="silver-btn" type="button" data-act="save">SALVAR</button>' +
            '  <button class="danger-btn" type="button" data-act="del">REMOVER</button>' +
            '</div>';
          card.querySelector('[data-act="save"]').addEventListener("click", async function () {
            ph.caption = card.querySelector('[data-field="caption"]').value;
            ph.tag = card.querySelector('[data-field="tag"]').value;
            await api("/__api__/photos/save", {
              method: "POST", headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ photos: state.photos })
            });
            toast("Legenda salva!");
            renderCoverOptions();
          });
          card.querySelector('[data-act="del"]').addEventListener("click", async function () {
            if (!confirm("Remover " + ph.file + " da galeria?")) return;
            state.photos.splice(idx, 1);
            await api("/__api__/photos/save", {
              method: "POST", headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ photos: state.photos })
            });
            renderPhotoGrid();
            renderCoverOptions();
            toast("Foto removida da galeria.");
          });
          grid.appendChild(card);
        });
      }

      async function reloadData() {
        var data = await api("/__api__/state");
        state.posts = data.posts || [];
        state.photos = data.photos || [];
        renderPostList();
        renderCoverOptions();
        renderPhotoGrid();
      }

      // Form events
      document.getElementById("p-title").addEventListener("input", function (e) {
        if (!state.slugTouched && !state.currentSlug) {
          document.getElementById("p-slug").value = slugify(e.target.value);
        }
      });
      document.getElementById("p-slug").addEventListener("input", function () { state.slugTouched = true; });
      document.getElementById("p-content").addEventListener("input", updatePreview);
      document.getElementById("btn-new-post").addEventListener("click", resetPostForm);

      document.querySelectorAll("[data-md]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          var ta = document.getElementById("p-content");
          var ins = btn.getAttribute("data-md").replace(/\\n/g, "\n");
          var start = ta.selectionStart || 0;
          ta.value = ta.value.slice(0, start) + ins + ta.value.slice(ta.selectionEnd || start);
          ta.focus();
          updatePreview();
        });
      });

      document.getElementById("btn-insert-photo").addEventListener("click", function () {
        var cover = document.getElementById("p-cover").value || (state.photos[0] && state.photos[0].file);
        if (!cover) { toast("Adicione uma foto na aba FOTOS primeiro."); return; }
        var ta = document.getElementById("p-content");
        var ins = "\n![" + cover + "](photos/" + cover + ")\n";
        var start = ta.selectionStart || ta.value.length;
        ta.value = ta.value.slice(0, start) + ins + ta.value.slice(ta.selectionEnd || start);
        updatePreview();
      });

      document.getElementById("btn-save-post").addEventListener("click", async function () {
        try {
          var payload = {
            slug: document.getElementById("p-slug").value.trim(),
            title: document.getElementById("p-title").value.trim(),
            date: document.getElementById("p-date").value.trim(),
            tags: document.getElementById("p-tags").value.split(",").map(function (t) { return t.trim(); }).filter(Boolean),
            excerpt: document.getElementById("p-excerpt").value.trim(),
            cover: document.getElementById("p-cover").value,
            format: state.currentFormat,
            content: document.getElementById("p-content").value
          };
          var res = await api("/__api__/post", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          });
          await reloadData();
          await loadPostForEdit(res.entry.id);
          toast("Post salvo: posts/" + res.entry.id + "." + res.entry.format);
        } catch (e) {
          toast("Erro: " + e.message);
        }
      });

      document.getElementById("btn-delete-post").addEventListener("click", async function () {
        if (!state.currentSlug || !confirm("Excluir o post " + state.currentSlug + "?")) return;
        await api("/__api__/post?id=" + encodeURIComponent(state.currentSlug), { method: "DELETE" });
        await reloadData();
        resetPostForm();
        toast("Post excluído.");
      });

      // Photo drag & drop
      var dropZone = document.getElementById("drop-zone");
      var fileInput = document.getElementById("photo-file-input");
      function handleFile(file) {
        if (!file) return;
        state.pickedFile = file;
        document.getElementById("picked-file-name").textContent = "Selecionado: " + file.name + " (" + Math.round(file.size / 1024) + " KB)";
        if (!document.getElementById("ph-caption").value.trim()) {
          document.getElementById("ph-caption").value = file.name.replace(/\.[^.]+$/, "").replace(/[-_]+/g, " ");
        }
      }
      dropZone.addEventListener("click", function () { fileInput.click(); });
      fileInput.addEventListener("change", function () { handleFile(fileInput.files[0]); });
      dropZone.addEventListener("dragover", function (e) { e.preventDefault(); dropZone.classList.add("is-drag"); });
      dropZone.addEventListener("dragleave", function () { dropZone.classList.remove("is-drag"); });
      dropZone.addEventListener("drop", function (e) {
        e.preventDefault();
        dropZone.classList.remove("is-drag");
        handleFile(e.dataTransfer.files[0]);
      });

      document.getElementById("btn-upload-photo").addEventListener("click", function () {
        if (!state.pickedFile) { toast("Escolha ou arraste uma imagem primeiro."); return; }
        var reader = new FileReader();
        reader.onload = async function () {
          try {
            var b64 = String(reader.result).split(",")[1];
            await api("/__api__/photo", {
              method: "POST", headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                filename: state.pickedFile.name,
                data: b64,
                caption: document.getElementById("ph-caption").value,
                tag: document.getElementById("ph-tag").value
              })
            });
            state.pickedFile = null;
            fileInput.value = "";
            document.getElementById("picked-file-name").textContent = "Nenhum arquivo selecionado";
            document.getElementById("ph-caption").value = "";
            await reloadData();
            toast("Foto adicionada à galeria!");
          } catch (e) {
            toast("Erro: " + e.message);
          }
        };
        reader.readAsDataURL(state.pickedFile);
      });

      // Git & Sync
      async function refreshGit() {
        var res = await api("/__api__/git/status");
        document.getElementById("git-status-box").textContent = res.status || "Tudo sincronizado — nenhuma alteração pendente.";
      }

      document.getElementById("btn-refresh-git").addEventListener("click", refreshGit);
      document.getElementById("btn-sync").addEventListener("click", async function () {
        var r = await api("/__api__/sync", { method: "POST" });
        await reloadData();
        await refreshGit();
        toast("Sync OK! +" + r.added_posts.length + " posts, +" + r.added_photos.length + " fotos.");
      });

      document.getElementById("btn-publish").addEventListener("click", async function () {
        var btn = document.getElementById("btn-publish");
        btn.disabled = true;
        btn.textContent = "PUBLICANDO...";
        try {
          var res = await api("/__api__/git/publish", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: document.getElementById("git-msg").value })
          });
          var box = document.getElementById("git-log-box");
          box.textContent = res.log;
          box.classList.remove("hidden");
          await refreshGit();
          toast(res.ok ? "Publicado no GitHub / Vercel!" : "Erro no git push (veja o log).");
        } catch (e) {
          toast("Erro: " + e.message);
        } finally {
          btn.disabled = false;
          btn.textContent = "COMMIT & PUSH PARA O SITE NO AR ▸";
        }
      });

      reloadData().then(resetPostForm);
    })();
  </script>
</body>
</html>
"""


class StudioHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _send_json(self, code: int, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length > 25 * 1024 * 1024:
            raise ValueError("Payload muito grande (máx 25 MB).")
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in ("/__studio__", "/__studio__/"):
            body = STUDIO_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/__api__/state":
            self._send_json(200, {"posts": load_posts(), "photos": load_photos()})
            return

        if parsed.path == "/__api__/post":
            qs = urllib.parse.parse_qs(parsed.query)
            slug = (qs.get("id") or [""])[0]
            try:
                slug = validate_slug(slug)
            except ValueError as e:
                self._send_json(400, {"error": str(e)})
                return
            meta = next((p for p in load_posts() if p.get("id") == slug), {"id": slug})
            md_path = POSTS_DIR / f"{slug}.md"
            html_path = POSTS_DIR / f"{slug}.html"
            if md_path.is_file():
                fmt, content = "md", md_path.read_text(encoding="utf-8")
            elif html_path.is_file():
                fmt, content = "html", html_path.read_text(encoding="utf-8")
            else:
                self._send_json(404, {"error": "Post não encontrado"})
                return
            self._send_json(200, {"meta": meta, "format": fmt, "content": content})
            return

        if parsed.path == "/__api__/git/status":
            self._send_json(200, git_status_summary())
            return

        super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        try:
            if parsed.path == "/__api__/post":
                data = self._read_json()
                slug = data.get("slug") or slugify(data.get("title", ""))
                entry = create_or_update_post(
                    slug=slug,
                    title=data.get("title", ""),
                    date=data.get("date", today_str()),
                    excerpt=data.get("excerpt", ""),
                    tags=data.get("tags", []),
                    cover=data.get("cover", ""),
                    content=data.get("content", ""),
                    fmt=data.get("format", "md"),
                )
                self._send_json(200, {"ok": True, "entry": entry})
                return

            if parsed.path == "/__api__/photo":
                data = self._read_json()
                raw = base64.b64decode(data.get("data", ""))
                entry = add_photo_bytes(
                    filename=data.get("filename", "foto.jpg"),
                    raw_bytes=raw,
                    caption=data.get("caption", ""),
                    tag=data.get("tag", ""),
                    date=data.get("date", today_str()),
                )
                self._send_json(200, {"ok": True, "entry": entry})
                return

            if parsed.path == "/__api__/photos/save":
                data = self._read_json()
                save_photos(data.get("photos", []))
                self._send_json(200, {"ok": True})
                return

            if parsed.path == "/__api__/sync":
                self._send_json(200, sync_all())
                return

            if parsed.path == "/__api__/git/publish":
                data = self._read_json()
                self._send_json(200, git_publish(data.get("message", "")))
                return

            self._send_json(404, {"error": "Endpoint não encontrado"})
        except Exception as e:
            self._send_json(400, {"error": str(e)})

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/__api__/post":
            qs = urllib.parse.parse_qs(parsed.query)
            slug = (qs.get("id") or [""])[0]
            try:
                delete_post(slug)
                self._send_json(200, {"ok": True})
            except Exception as e:
                self._send_json(400, {"error": str(e)})
            return
        self._send_json(404, {"error": "Endpoint não encontrado"})

    def log_message(self, format, *args):
        # Mantém o console limpo
        pass


def cmd_studio(args):
    server = ThreadingHTTPServer(("127.0.0.1", args.port), StudioHandler)
    url = f"http://127.0.0.1:{args.port}/__studio__"
    site_url = f"http://127.0.0.1:{args.port}/index.html"
    print(f"MATHASILV LAB STUDIO rodando em: {url}")
    print(f"Preview do site ao vivo em:      {site_url}")
    print("Pressione Ctrl+C para encerrar.")
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nEncerrando studio...")
    finally:
        server.server_close()


def cmd_post(args):
    slug = validate_slug(args.slug or slugify(args.title))
    tags = [t.strip() for t in (args.tags or "").split(",") if t.strip()]
    tpl_path = POSTS_DIR / "_template.md"
    if tpl_path.is_file():
        body = tpl_path.read_text(encoding="utf-8").replace("TÍTULO DO POST", args.title)
    else:
        body = f"# {args.title}\n\nEscreva o conteúdo do post aqui.\n"
    entry = create_or_update_post(
        slug=slug,
        title=args.title,
        date=args.date or today_str(),
        excerpt=args.excerpt or "Breve descrição do post.",
        tags=tags,
        cover=args.cover or "",
        content=body,
        fmt="md",
    )
    print(f"Post criado: posts/{entry['id']}.md")
    print(f"Registrado em: posts/posts.json")


def cmd_photo(args):
    src = Path(args.file)
    if not src.is_file():
        print(f"Erro: arquivo não encontrado: {src}", file=sys.stderr)
        sys.exit(1)
    entry = add_photo_bytes(
        filename=src.name,
        raw_bytes=src.read_bytes(),
        caption=args.caption or src.stem.replace("-", " ").title(),
        tag=args.tag or "Lab",
        date=args.date or today_str(),
    )
    print(f"Foto copiada: photos/{entry['file']}")
    print(f"Registrada em: photos/photos.json")


def cmd_sync(_args):
    res = sync_all()
    print(f"Sync concluído: {res['total_posts']} posts, {res['total_photos']} fotos.")
    if res["added_posts"]:
        print("  + Posts adicionados:", ", ".join(res["added_posts"]))
    if res["removed_posts"]:
        print("  - Posts órfãos removidos:", ", ".join(res["removed_posts"]))
    if res["added_photos"]:
        print("  + Fotos adicionadas:", ", ".join(res["added_photos"]))
    if res["removed_photos"]:
        print("  - Fotos ausentes removidas:", ", ".join(res["removed_photos"]))


def cmd_publish(args):
    res = git_publish(args.message or "")
    print(res["log"])
    if not res["ok"]:
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="MATHASILV's LAB — Studio & Publisher CLI")
    sub = parser.add_subparsers(dest="cmd")

    p_studio = sub.add_parser("studio", help="Abre o editor visual local (Posts + Fotos + Git Push)")
    p_studio.add_argument("--port", type=int, default=8787)
    p_studio.add_argument("--no-open", action="store_true")
    p_studio.set_defaults(func=cmd_studio)

    p_post = sub.add_parser("post", help="Cria um novo post em Markdown")
    p_post.add_argument("title", help="Título do post")
    p_post.add_argument("--slug", help="Slug opcional (gerado do título se omitido)")
    p_post.add_argument("--date", help="Data YYYY-MM-DD")
    p_post.add_argument("--tags", help="Tags separadas por vírgula (ex: ESP32,Python)")
    p_post.add_argument("--cover", help="Nome do arquivo em photos/ para capa")
    p_post.add_argument("--excerpt", help="Resumo curto")
    p_post.set_defaults(func=cmd_post)

    p_photo = sub.add_parser("photo", help="Adiciona uma foto na galeria")
    p_photo.add_argument("file", help="Caminho da imagem no computador")
    p_photo.add_argument("caption", nargs="?", help="Legenda da foto")
    p_photo.add_argument("--tag", default="Lab", help="Categoria/Tag da foto")
    p_photo.add_argument("--date", help="Data YYYY-MM-DD")
    p_photo.set_defaults(func=cmd_photo)

    p_sync = sub.add_parser("sync", help="Sincroniza pastas posts/ e photos/ com os JSONs")
    p_sync.set_defaults(func=cmd_sync)

    p_pub = sub.add_parser("publish", help="Sincroniza, commita e faz push para a Vercel")
    p_pub.add_argument("message", nargs="?", help="Mensagem do commit")
    p_pub.set_defaults(func=cmd_publish)

    args = parser.parse_args()
    if not args.cmd:
        args.port = 8787
        args.no_open = False
        cmd_studio(args)
    else:
        args.func(args)


if __name__ == "__main__":
    main()
