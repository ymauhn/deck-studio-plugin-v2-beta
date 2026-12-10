# Distribuição: o app usa o Claude Code da própria pessoa

Data: 10/12/2026. Status: **preparado, não distribuído.** Antes de distribuir, o dono manda à Anthropic a pergunta do fim deste documento e espera a resposta. Este documento descreve uma das três portas do Deck Studio: o app com chat. As outras duas são o plugin (`plugin/`) e a versão artefato.

O código desta porta está em `deck_studio/features/connection.py` e na tela **Conexão** (`deck_studio/ui/features/connection.js`).

## O que a Anthropic diz

Trechos da página [Legal and compliance](https://code.claude.com/docs/en/legal-and-compliance) do Claude Code, lida em 10/12/2026. As regras mudaram várias vezes em 2026: leia a página de novo antes de distribuir.

- Sobre login em app de terceiro: "Anthropic does not permit third-party developers to offer Claude.ai login into their own applications, or to route requests through Free, Pro, Max, or Ultra plan credentials on behalf of their users. Moreover, developers may not collect, store, or intermediate Claude.ai credentials or session tokens — sign-in to a Claude account must complete through Anthropic's own flow."
- Sobre quem desenvolve com o Agent SDK: "Developers building products or services that interact with Claude's capabilities, including those using the Agent SDK, should use API key authentication through Claude Console or a supported cloud provider."
- Sobre a pessoa usar a própria assinatura: "Nor does it prevent an end user from signing in to the unmodified Claude Code binary with their own Claude subscription".
- Sobre o binário, na seção "Can customers offer Claude Code in their products?": "The Claude Code binary must not be modified. Claude Code must be installed and run as published by Anthropic, and customers may not remove, disable, or restrict any authentication method built into it (including methods that permit signing in with a Claude account or the user's own API key)." E: "Customers may not pay for, resell, or intermediate Claude usage on their end users' behalf."
- Sobre a marca: "You can accurately say, in plain text, that your product has Claude Code preinstalled or that it runs Claude Code. But you can't use the Claude Code or Anthropic names or logos as part of your own product, feature, or company name".
- Em caso de dúvida: "For questions about permitted authentication methods for your use case, please contact sales".

**A nossa leitura, que não é frase da documentação:** um app local que só abre o Claude Code que a pessoa instalou e no qual ela mesma entrou, sem tocar em credencial, parece caber na terceira frase. A segunda frase pesa contra, porque o app fala com esse Claude Code pelo Agent SDK. Só a Anthropic resolve essa dúvida, e por isso existe a pergunta no fim.

## Como a autenticação funciona

1. **A pessoa instala o Claude Code,** pelo instalador da Anthropic ([code.claude.com/docs/en/setup](https://code.claude.com/docs/en/setup)). O Deck Studio não instala, não atualiza e não altera o Claude Code.
2. **A pessoa entra na conta dela no próprio Claude Code,** num terminal, com `claude auth login`. O login acontece no fluxo da Anthropic, no navegador. O Deck Studio não participa dele.
3. **O Deck Studio procura esse executável.** Primeiro no PATH. Depois nos lugares em que os instaladores o põem: `~/.local/bin/claude` (no Windows, `%USERPROFILE%\.local\bin\claude.exe`), `/usr/local/bin`, `/opt/homebrew/bin`, `~/.npm-global/bin`, `~/node_modules/.bin`, `~/.yarn/bin` e `~/.claude/local`. Se ele estiver em outro lugar, a pessoa abre o app com `--claude <caminho>`.
4. **O Deck Studio faz duas perguntas ao executável,** as duas só de leitura, sem abrir sessão e sem chamar modelo:
   - `claude --version`: a versão e se ele responde;
   - `claude auth status`: se há login, de que tipo (`authMethod`) e de que plano (`subscriptionType`). O e-mail, a organização e os outros campos dessa resposta são descartados.
5. **A tela Conexão mostra o resultado.** Ela abre sozinha na primeira vez, quando a página abre e falta alguma coisa, e quando uma mensagem não sai porque não há um Claude Code para rodar. Fica a um clique na barra de cima.
   - Sem o Claude Code: o link da página oficial de instalação.
   - Com o Claude Code e sem login: o comando `claude auth login`, para a pessoa rodar no terminal dela.
6. **O chat roda esse executável, sem modificação.** O app passa o caminho dele ao Agent SDK (`cli_path` em `ClaudeAgentOptions`). A cópia do Claude Code que vem dentro do pacote do SDK nunca roda: sem um Claude Code instalado, o chat não abre e manda a pessoa à tela Conexão.
7. **Os pedidos saem do Claude Code da pessoa direto para a Anthropic,** na conta em que ela entrou. O Deck Studio não tem servidor, não paga, não revende e não fica no meio do uso.

### A chave de API, como alternativa

- A pessoa define `ANTHROPIC_API_KEY` no terminal antes de abrir o Deck Studio.
- A chave só é usada depois que a pessoa a escolhe na tela Conexão. Uma chave no ambiente, sozinha, nunca muda o chat para cobrança pela API.
- O app tira a chave do próprio ambiente ao abrir e a guarda só na memória. Ela vai sempre para o studio de cada projeto aberto, e para o processo do Claude Code de um chat só com a escolha. Vai sempre pelo ambiente do processo, nunca pela linha de comando.
- Junto com a chave, o chat recebe `CLAUDE_CODE_SUBPROCESS_ENV_SCRUB=1`: o Claude Code guarda a chave para as próprias chamadas e a tira dos processos que ele abre (Bash, PowerShell, hooks). Um `echo $ANTHROPIC_API_KEY` que o agente rode, por engano ou por uma instrução escondida num PDF, não mostra nada.
- A escolha vale para todas as janelas: cada chat confere a escolha no começo de cada mensagem e reconecta quando ela mudou.
- A tela sabe se existe uma chave, e nunca qual.
- O arquivo `connection.json`, na pasta de dados do app, guarda só a escolha (`claude` ou `api-key`) e se a tela já foi vista.

### O portão de cada chat

No começo de cada pedido o Claude Code diz com que credencial vai rodar. O Deck Studio compara isso com o que a tela Conexão mostrou:

- a pessoa escolheu a chave de API, ou o Claude Code dela está com login de Console, de chave ou de provedor de nuvem: o chat segue, e a cobrança é dela, por escolha dela;
- em qualquer outro caso, só o login de assinatura responde. Se o Claude Code avisar que usaria uma chave, o chat é recusado com a explicação. Assim ninguém é cobrado pela API de surpresa.

## O que o app faz

- Procura o Claude Code instalado e mostra onde o achou, a versão, se ele responde e se há login.
- Mostra o link oficial de instalação e o comando de login.
- Roda o Claude Code da pessoa, como a Anthropic o publica, na máquina dela.
- Aceita a chave de API da pessoa, quando ela escolhe.
- Diz "roda com o Claude Code" em texto simples e avisa, na tela Conexão, que não tem vínculo com a Anthropic.

## O que o app nunca faz

- Não tem tela de login, nem do claude.ai nem de outra conta, e não abre o login da Anthropic dentro de si.
- Não pede, não lê, não guarda e não repassa senha, token de OAuth ou token de sessão.
- Não lê `~/.claude/.credentials.json` nem o chaveiro do sistema.
- Não grava a chave de API em arquivo, não a mostra na tela e não a escreve em log. O teste `tests/e2e/test_connection.py` falha se ela aparecer em qualquer um desses lugares.
- Não modifica, não empacota e não substitui o Claude Code.
- Não manda os pedidos por um servidor nosso, não paga o uso de ninguém e não revende.
- Não usa "Claude Code" nem "Anthropic" no nome do produto nem no nome de um recurso. O nome do produto é Deck Studio, e a tela se chama Conexão.

## Pontos em aberto

Cada um pode mudar com a resposta da Anthropic.

1. **O app usa o Agent SDK como meio de falar com o Claude Code da pessoa.** É a dúvida principal (ver "A nossa leitura"). Se a resposta for não, restam a chave de API nesta porta e o plugin, que roda dentro do Claude Code da pessoa e não usa o SDK.
2. **O pacote do Agent SDK traz uma cópia do Claude Code.** O `uv sync` baixa essa cópia junto com o SDK. O app nunca a executa, mas ela fica no disco de quem instala.
3. **Nem todo método de autenticação do Claude Code chega ao chat.** Ao abrir, o app apaga do próprio ambiente as variáveis `ANTHROPIC_*` e `CLAUDE*`, para que nenhuma chave vá a um processo sem a pessoa escolher. Por isso passam o login guardado pelo Claude Code e a `ANTHROPIC_API_KEY`. Não passam, por exemplo, Bedrock, Vertex e Foundry configurados por variável de ambiente, nem `ANTHROPIC_AUTH_TOKEN`. A regra diz que não se pode restringir um método de autenticação do Claude Code: se a Anthropic entender isso como restrição, o app precisa deixar essas variáveis passarem.
4. **No Windows, só o `claude.exe` do instalador nativo.** O Agent SDK recusa o `claude.cmd` que o `npm install -g` cria.
5. **O repositório ainda não tem licença na raiz.** A pergunta abaixo chama o app de código aberto: decida a licença antes de mandar.

## O que foi testado

- A detecção, as duas perguntas, a escolha entre o login e a chave e o vazamento de credencial: `tests/unit/test_connection.py` e `tests/e2e/test_connection.py`, com um executável de mentira no lugar do Claude Code. Não dependem do kit do autor, então rodam também no CI (Windows e Linux).
- Com o Claude Code real (2.1.340, Windows, 10/12/2026): o app achou o executável instalado, e o Agent SDK conectou por ele e não pela cópia embutida. Foi só a conexão, sem mandar mensagem.
- Não foi testado: um pedido completo com o Claude Code real nesta porta (`tests/live`, que gasta a assinatura), uma chave de API real, o macOS, e uma máquina sem login.

## Pergunta à Anthropic

Para o dono mandar pelo formulário que a página legal indica, [anthropic.com/contact-sales](https://www.anthropic.com/contact-sales). Está em inglês porque é o idioma do time. Ninguém mandou este texto ainda.

> **Subject:** Open-source local app that runs the user's own, unmodified Claude Code: is this authentication design allowed?
>
> Hello,
>
> I maintain Deck Studio, a free, open-source editor for slide decks that runs on the user's own computer. Before I distribute it, I would like to confirm that its authentication design is allowed under "Authentication and credential use" in the Claude Code legal and compliance page.
>
> The design:
>
> 1. The user installs Claude Code from Anthropic's installer and signs in on their own, in their terminal (`claude auth login`). My app has no login screen. It never reads the credentials file, and it never asks for, stores or forwards a password, an OAuth token or a session token.
> 2. The app is a local server bound to 127.0.0.1. It finds the `claude` executable the user installed and starts it, unmodified, as a subprocess through the Claude Agent SDK for Python, with `cli_path` set to that executable. The copy of Claude Code bundled in the SDK package is never run.
> 3. Requests go from that Claude Code process straight to Anthropic, on the account the user signed in to. As an alternative, the user can choose their own `ANTHROPIC_API_KEY` from their environment; the app keeps it in memory only. I run no server, pay for no usage and resell nothing.
> 4. The app says "runs with Claude Code" in plain text and uses no Anthropic name or logo in its own name.
>
> My questions:
>
> a. May an end user use their own Claude subscription this way, that is, their own unmodified Claude Code started on their own machine by a third-party open-source app through the Agent SDK? Or must a distributed app that uses the Agent SDK accept API keys only?
> b. The app clears `ANTHROPIC_*` and `CLAUDE*` variables from its own process, so only the sign-in stored by Claude Code and `ANTHROPIC_API_KEY` reach Claude Code. Does that count as restricting an authentication method?
> c. The Agent SDK package bundles a Claude Code binary, which my app's installation downloads and never runs. Is that a problem?
>
> Thank you.
