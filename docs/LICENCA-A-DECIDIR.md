# Licença da raiz: a decidir pelo dono

Data: 10/12/2026. Esta página não escolhe nada. Ela reúne o que pesa na escolha, e o arquivo `LICENSE` da raiz só entra depois da decisão.

## Como está hoje

- **Raiz (o app, os testes, os scripts, os docs):** sem licença. Um repositório público sem licença é "todos os direitos reservados": qualquer pessoa pode ler, mas ninguém pode usar, copiar ou modificar com segurança jurídica.
- **`plugin/`:** AGPL-3.0-or-later (`plugin/LICENSE`, `plugin.json` e `plugin/plugins/deck-studio/server/pyproject.toml`).
- **Dependências que pesam:**
  - PyMuPDF (`pymupdf`, a leitura dos PDFs): AGPL-3.0, ou licença comercial da Artifex;
  - Moveable (`deck_studio/ui/vendor/moveable.min.js`, copiada no repositório): MIT, com o aviso de copyright no topo do arquivo;
  - claude-agent-sdk, FastAPI: MIT; uvicorn: BSD-3-Clause; Playwright, python-multipart: Apache-2.0;
  - as fontes do modelo de projeto: SIL Open Font License 1.1.

## As duas opções

| Opção | Efeito, em uma linha |
|---|---|
| **1. AGPL-3.0-or-later na raiz,** igual ao plugin | O repositório inteiro fica sob uma licença só, compatível com o PyMuPDF sem ressalva; quem distribuir o app ou oferecer uma versão modificada como serviço precisa abrir o código dela sob a mesma licença. |
| **2. Outra licença** (por exemplo MIT ou Apache-2.0 para o código próprio do app) | O código próprio fica livre para reuso, inclusive em produto fechado; mas, enquanto o app importar o PyMuPDF, o app distribuído inteiro continua sujeito à AGPL, e o repositório passa a ter duas licenças (raiz e `plugin/`). |

## O que cada opção pede depois

- **Opção 1:** gravar o texto oficial da AGPL-3.0 em `LICENSE`, declarar `license = "AGPL-3.0-or-later"` no `pyproject.toml` da raiz e trocar o aviso de "preparo" no README.
- **Opção 2:** gravar o texto da licença escolhida em `LICENSE`, declarar o mesmo no `pyproject.toml`, e escrever no README a ressalva do PyMuPDF. Para o app ficar permissivo de fato, seria preciso trocar o PyMuPDF por uma biblioteca permissiva ou comprar a licença comercial, e decidir se `plugin/` muda junto (ele copia módulos de `deck_studio/`, então hoje o mesmo código sairia sob duas licenças).

## O que esta página não resolve

- Isto não é parecer jurídico. O efeito da AGPL sobre um programa que importa o PyMuPDF, como descrito acima, é uma leitura de quem preparou esta página; o pacote se declara "Dual Licensed - GNU AFFERO GPL 3.0 or Artifex Commercial License". Confirme com a Artifex ou com um advogado antes de distribuir.
- **Contribuições de terceiros:** sem licença não dá para aceitar código de fora (ver [CONTRIBUTING.md](../CONTRIBUTING.md)). Se a ideia for poder trocar de licença no futuro, isso pede um acordo de contribuição, que também é decisão do dono.
- **O binário do Claude Code** que o claude-agent-sdk traz segue os termos da Anthropic, não a licença deste repositório.
- **O deck de exemplo** (`plugin/plugins/deck-studio/templates/exemplo-nexus-go`) tem termos próprios: o código do NEXUS-GO é MIT e os resultados, CC BY 4.0 (`plugin/THIRD_PARTY.md`).
