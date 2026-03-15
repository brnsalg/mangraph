# mangraph

Recomendador de mangás em linguagem natural com:

- UI em **Chainlit**
- Orquestração em **LangGraph**
- LLM local via **Ollama**
- Catálogo via **AniList GraphQL**
- Resposta final em **pt-BR**

## Como funciona

Pipeline do grafo:

1. `parse_query`
   Interpreta a frase do usuário e cria uma consulta estruturada.
2. `search_anilist`
   Busca na AniList com fallback em múltiplos termos, retry e busca web de apoio.
3. `normalize_results`
   Limpa e padroniza os dados recebidos.
4. `rerank`
   Reordena candidatos com LLM local.
5. `final_response`
   Gera recomendação final em português.

## Requisitos

- Python `3.11+`
- Ollama instalado e em execução local
- Pelo menos 1 modelo baixado (ex.: `llama3.1:8b`)

## Instalação

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

## Preparar Ollama

Ver modelos instalados:

```bash
ollama list
```

Baixar modelo sugerido:

```bash
ollama pull llama3.1:8b
```

## Rodando localmente

```bash
source .venv/bin/activate
env -u DEBUG chainlit run app.py --host 127.0.0.1 --port 8000
```

Abra `http://localhost:8000`.

## Variáveis de ambiente

Arquivo `.env`:

```env
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.1:8b
ANILIST_ENDPOINT=https://graphql.anilist.co
ANILIST_PAGE_SIZE=20
FAST_MODE=true
MAX_SEARCH_TERMS=4
ENABLE_WEB_FALLBACK=false
```

Notas de performance:

- `FAST_MODE=true`: reduz custo de parse para consultas curtas.
- `MAX_SEARCH_TERMS`: limita quantos termos alternativos serão testados na AniList.
- `ENABLE_WEB_FALLBACK=false`: evita busca web extra (mais lenta); ative só se quiser recall máximo.

## Exemplo de uso

Prompts que funcionam bem:

- `Eu gosto de Monster do Naoki Urasawa`
- `Quero algo na vibe de Fullmetal Alchemist`
- `Me recomenda mangás de mistério psicológico sem conteúdo adulto`

## Estrutura do projeto

```text
src/
  clients/
    anilist.py
  graph/
    nodes.py
    state.py
    workflow.py
  services/
    normalize.py
    web_search.py
  config.py
  prompts.py
  types.py
app.py
requirements.txt
.env.example
.gitignore
README.md
```

## Troubleshooting

- `Invalid value for '--debug': 'release'`
  Rode com `env -u DEBUG` (alguns ambientes exportam `DEBUG=release`).
- `500` ou indisponibilidade da AniList
  O app já tenta retry/fallback; se persistir, aguarde e tente novamente.
- Sem resposta do modelo
  Verifique se o Ollama está ativo (`ollama list`, `ollama ps`) e se o modelo do `.env` existe.

## Notas

- A AniList é usada sem token para consulta pública básica.
- A qualidade final depende do modelo Ollama escolhido.
- O app possui fallback quando o LLM não devolve JSON perfeito.
