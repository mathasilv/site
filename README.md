# MATHASILV's LAB

Site pessoal e laboratório de projetos em estética **Y2K / Chromecore** (HTML/CSS/JS puro, publicado na Vercel via push na `main`).

## Como postar novos artigos e fotos (jeito fácil!)

### Opção 1 — Studio Visual no Navegador (Recomendado)
Dê um **duplo clique em `lab.bat`** (ou rode no terminal):

```powershell
python lab.py
```

Ele abre o **LAB STUDIO** local em `http://127.0.0.1:8787/__studio__`:
1. **Aba POSTS:** escreva posts em **Markdown** com preview ao vivo, escolha tags e foto de capa, ou edite posts antigos.
2. **Aba FOTOS:** **arraste e solte** imagens direto para a galeria, defina legenda e categoria.
3. **Aba PUBLICAR:** veja o preview do site em tempo real e clique em **Commit & Push** para atualizar https://mathasilv.vercel.app.

### Opção 2 — Linha de comando (CLI)

```powershell
# Criar novo post em Markdown
python lab.py post "Estação LoRa v6" --tags "ESP32,LoRa,Satélite" --cover "gui.jpeg"

# Adicionar foto à galeria
python lab.py photo "C:\caminho\foto.jpg" "Minha placa ESP32" --tag Hardware

# Jogou arquivos direto em posts/ ou photos/? Sincronize automaticamente:
python lab.py sync

# Publicar tudo no GitHub / Vercel
python lab.py publish "content: novo projeto"
```

## Estrutura

```text
├── index.html          # Home (destaque, rádio Synthwave LCD, feed recente, galeria)
├── projects.html       # Arquivo de posts com busca e filtro por tag
├── gallery.html        # Galeria de fotos com categorias e lightbox (← / →)
├── post.html           # Leitor universal de posts (.md Markdown e .html)
├── winamp.html         # Player Webamp standalone
├── lab.py / lab.bat    # Studio visual local + CLI de publicação (Posts, Fotos, Sync, Git Push)
├── assets/
│   ├── style.css       # Design system Y2K Chromecore
│   ├── nav.js          # Cabeçalho e rodapé compartilhados
│   ├── site.js         # Lightbox com navegação Prev/Next
│   ├── markdown.js     # Renderizador Markdown nativo (zero dependências)
│   └── radio.js        # Analisador de espectro FFT/osciloscópio da Synthwave Radio
├── posts/
│   ├── posts.json      # Manifesto de posts (título, data, tags, capa, formato)
│   ├── _template.md    # Template Markdown para novos posts
│   └── <slug>.md/.html # Conteúdo de cada post
└── photos/
    ├── photos.json     # Manifesto da galeria (arquivo, legenda, categoria, data)
    └── *               # Imagens da galeria
```
