# Segurança

O Deck Studio é um app local: um servidor em `127.0.0.1` e uma página no seu navegador.

## Como o chat fala com o Claude, hoje

O chat usa o [Claude Agent SDK](https://github.com/anthropics/claude-agent-sdk-python) para Python. O SDK roda o Claude Code que vem dentro dele, e esse Claude Code usa o login com assinatura que você fez nesta máquina (`claude auth login`). O app configura essas sessões: acrescenta instruções próprias ao prompt de sistema, liga um servidor MCP próprio com as ferramentas do deck, põe ganchos de aprovação antes e depois das ferramentas e desliga os seus ganchos e servidores MCP pessoais. Hoje o chat só aceita login com assinatura e recusa chave de API.

> **Este modo de login vai mudar antes de qualquer versão para distribuição.** Um agente feito com o Agent SDK sobre o login de assinatura de cada pessoa não é o mesmo que usar o Claude Code instalado por ela, sem modificação. A troca está em andamento numa frente própria; até ela entrar, use o app só no seu próprio computador, com a sua própria conta.

## O que o código do app nunca faz com credenciais

- **Não tem tela de login.** Ele nunca pede a sua senha, o seu token ou a sua chave do Claude, nem no navegador nem no terminal. O login é feito fora do app, com `claude auth login`.
- **Não lê o arquivo de credenciais** do Claude Code (`~/.claude/.credentials.json`) nem nenhum outro arquivo de credencial do Claude. Quem lê esse arquivo para autenticar cada pedido é o Claude Code que o SDK roda, não o código do app.
- **Não guarda, não registra e não repassa** token, chave ou cookie de sessão do Claude.
- **Não tem servidor fora do seu computador** e não envia dados de uso a ninguém. Cada pessoa usa a própria conta, nos limites do próprio plano.

Se você achar no código algo que contradiga esta lista, trate como vulnerabilidade e avise (seção "Como avisar").

## O que mais o app faz para se proteger

- **Só `127.0.0.1`.** O servidor nunca escuta em outra interface. Toda rota exige o token sorteado a cada abertura, que vem no endereço que o app mostra, e confere o `Host`. Os pedidos do navegador que mudam algo (tudo o que não é `GET`, `HEAD` ou `OPTIONS`) também precisam vir com a `Origin` do próprio app.
- **Scripts nos slides não rodam.** O deck aparece no app com uma política de conteúdo (CSP) que só deixa rodar o código da casca do deck e o do próprio app. O que o agente escrever num slide não consegue aprovar pedidos nem publicar.
- **O agente escreve só no deck.** Fora da pasta do deck, as ferramentas de escrita dele são barradas (a pasta de skills do seu usuário pede aprovação). Um comando de terminal poderia mexer em outros arquivos; por isso os comandos, a web e o código que o app executa pedem a sua aprovação, salvo o que o nível de autonomia que você escolheu libera ([README](README.md), "Chat").
- **A configuração do Claude Code no deck é protegida.** As sessões do chat leem as configurações do projeto (`.claude/settings.json` e `.claude/settings.local.json`). Nelas o app desliga os ganchos e ignora o `.mcp.json`, mas o resto vale, e ali cabem variáveis de ambiente, como um `ANTHROPIC_BASE_URL` que mandaria o seu login a outro servidor, e um `apiKeyHelper`, que é um comando rodado ao abrir o chat. O `.mcp.json` vale quando você abre o Claude Code na pasta do deck. Por isso, num projeto criado pelo app, o agente não grava esses três arquivos em nenhum nível de autonomia; no kit NEXUS-GO, gravar neles pede a sua aprovação.
- **Abra só decks de confiança.** Abrir um kit ou projeto roda o build dele (`deck/build.py` ou `deck/build.mjs`), e os trabalhos (exportar PDF, publicar) rodam as ferramentas dele. Isso é código do deck, rodado com as suas permissões. Um deck baixado de alguém merece a mesma desconfiança de um programa baixado.

## O que sai do seu computador

- **A conversa com o Claude:** as mensagens, a seleção e os arquivos que o agente lê vão para a Anthropic pelo Claude Code que o SDK roda, como em qualquer sessão dele.
- **Publicar** (só quando você cadastra um site e clica em **Publicar**): o deck vai para o Netlify. A ferramenta usa o login da Netlify CLI desta máquina (`NETLIFY_AUTH_TOKEN` ou o arquivo de configuração da CLI), manda esse token só para a API do Netlify e nunca o imprime.
- **Fontes:** um kit no formato NEXUS-GO carrega as fontes do Google Fonts ao abrir o deck. Os projetos criados pelo app trazem as fontes embutidas.

Os chats e o histórico de mudanças ficam em disco, sem criptografia, na pasta de dados do app (`%LOCALAPPDATA%\deck-studio`, ou `~/.local/share/deck-studio`).

## Como avisar de uma vulnerabilidade

Use o aviso privado do GitHub: na página do repositório, **Security**, depois **Report a vulnerability**. Se essa opção não aparecer, abra uma issue pedindo um canal privado, sem os detalhes do problema. Não ponha segredos, tokens nem dados pessoais numa issue.
