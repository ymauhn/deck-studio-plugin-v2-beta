# Como contribuir

Obrigado pelo interesse. Leia estas linhas antes de abrir um pull request.

## Antes de começar

- **Licença:** a da raiz ainda não foi escolhida ([docs/LICENCA-A-DECIDIR.md](docs/LICENCA-A-DECIDIR.md)). Até ela existir, abra uma issue para conversar antes de mandar código: sem licença, não dá para dizer em que termos a sua contribuição entra.
- **Regras do código:** estão em [CLAUDE.md](CLAUDE.md), e a especificação, em [docs/SPEC.md](docs/SPEC.md) e [docs/PYTHON.md](docs/PYTHON.md). Onde as duas divergem, vale a PYTHON.md.
- **Idioma:** os textos da tela e as páginas para quem usa o app (README, esta página) são em português do Brasil. Código, comentários, nomes de teste e os documentos técnicos de `docs/` são em inglês.

## Preparar o ambiente

```
uv sync --locked
uv run playwright install chromium
uv run pytest -q tests/unit tests/e2e
```

No Linux, use `playwright install --with-deps chromium`. Sem a variável `STUDIO_KIT` (a pasta de um kit no formato NEXUS-GO), os testes que copiam o kit são pulados; o CI roda assim, no Windows e no Ubuntu.

## O que um pull request precisa

- **Um teste que falha antes e passa depois,** escrito numa das costuras listadas no `CLAUDE.md` ("Testing"), pela interface pública. Valores esperados vêm da especificação ou de literais conhecidos.
- **A suíte verde,** com as contagens no corpo do PR (quantos passaram, quantos foram pulados e por quê).
- **Dependência nova só com conversa antes.** O `pyproject.toml` trava as versões.
- **`plugin/` não se edita à mão** no que o `scripts/montar_plugin.py` gera. Mudou `deck_studio/`? Rode `uv run --no-project python scripts/montar_plugin.py` e inclua o resultado; o CI confere com `--check`.
- **Nada pessoal:** nenhum caminho da sua máquina, nenhum e-mail, nenhum segredo, nenhum deck ou PDF seu.

## Segurança e credenciais

Estas regras não têm exceção ([SECURITY.md](SECURITY.md)):

- o app não ganha tela de login nem campo para senha, token ou chave;
- nenhum código lê, guarda, registra ou repassa credenciais do Claude;
- o servidor escuta só em `127.0.0.1` e exige o token de cada abertura;
- os testes nunca chamam o Claude, nunca publicam e nunca escrevem num deck de verdade, só em cópias.

Achou uma falha de segurança? Não abra uma issue com os detalhes; siga o SECURITY.md.

## Marca

O produto se chama Deck Studio. Pode dizer que ele "roda com o Claude Code"; não use "Claude" nem "Claude Code" no nome de nada do projeto e não imite a aparência dos produtos da Anthropic.
