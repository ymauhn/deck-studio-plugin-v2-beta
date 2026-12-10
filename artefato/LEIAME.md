# Deck Studio como artefato

Uma versão do Deck Studio numa página só, para publicar como artefato no claude.ai. Ela abre um deck no formato do kit, mostra os slides, edita o texto no lugar, move as caixas no grid de 12 colunas, tem um chat com o Claude e exporta o deck.

Não substitui o app nem o plugin. É a porta de entrada: quem gostar encontra o Deck Studio completo no repositório.

## Os arquivos

- `index.html`: a página que se publica. É gerada; não edite.
- `pagina.html`: a página escrita à mão, com dois marcadores no lugar dos arquivos do deck.
- `../scripts/montar_artefato.py`: põe na página a casca, o CSS, o motor e os componentes do modelo de projeto (`deck_studio/templates/project/deck/src`) e grava o `index.html`. Com `--check`, só confere.

Depois de mudar `pagina.html` ou o modelo de projeto:

```
uv run --no-project python scripts/montar_artefato.py
```

## O que a página faz

- **Abre um deck.** Começa com um deck de exemplo de cinco slides. O botão **Abrir**, ou arrastar para a página, aceita os arquivos de `deck/src/slides/*.html` de um projeto, ou um `deck.html` pronto. As imagens de `deck/src/img` entram junto, se forem abertas com os slides.
- **Mostra e navega.** Setas do teclado, os botões e o deslizar do dedo passam os slides.
- **Seleciona e edita.** Um clique seleciona a caixa. Dois cliques num texto, ou o botão **Editar texto**, editam ali mesmo: Enter salva, Esc cancela.
- **Move no grid.** Com uma caixa selecionada, as setas e os botões **Estreitar** e **Alargar** mudam as colunas dela. A página grava como o app grava: a classe do deck quando existe uma (`col-main`, `col-a`...), ou um `grid-column` na caixa.
- **Cria e apaga slides.**
- **Conversa com o Claude.** O pedido vai com o slide atual e a caixa selecionada. O Claude muda o deck por cinco ferramentas da página: ler um slide, trocar um texto, mover uma caixa, criar e apagar um slide.
- **Desfaz.** Cada mudança, sua ou do Claude, tem um **Desfazer**. Ctrl+Z também desfaz.
- **Exporta.** O **deck pronto** é um HTML único, igual ao `deck/dist/deck.html` que o `deck/build.py` monta, e abre em qualquer navegador. Os **slides do kit** são um arquivo para a pasta `deck/src/slides` de um projeto do Deck Studio, no lugar dos que estiverem lá. Os dois reabrem aqui.
- **Guarda um rascunho** no navegador de quem está usando. O botão **Exemplo** traz o deck de exemplo de volta.

## O que ela não faz

- Beamer, build com Node (o kit NEXUS-GO), PDF e projetos a partir de um artigo.
- QA, capturas, o juiz e a publicação no Netlify.
- Os passos de um slide aparecem todos juntos, para editar. O deck exportado revela um por clique.
- Arrastar a caixa com o mouse. Aqui o movimento é por botões, que também servem no celular.
- Tabelas, figuras e gráficos novos. Os que já estão no deck aparecem e saem inteiros na exportação.
- As fontes do deck exportado vêm do Google Fonts. Sem rede, ele usa as do sistema. O `deck/build.py` embute as fontes; a página não, para não carregar 235 KB a mais.
- Comentários HTML dos slides não passam pela limpeza e ficam de fora.

## Segurança

Tudo o que vem de um arquivo aberto, do Claude ou de quem digita entra na página como texto. Um arquivo aberto é lido num documento inerte e refeito nó por nó, só com os elementos e atributos de uma lista fechada: `<script>`, `<style>`, `<iframe>`, formulários, `on...=`, `javascript:` e URLs externas ficam de fora, e a página avisa quantos itens ficaram. As ferramentas do Claude recebem texto puro, nunca HTML. O rascunho do navegador passa pela mesma limpeza ao voltar.

Os atributos `data-*` (a parte do slide, as opções de um gráfico) passam como vieram, como texto de atributo. Por isso o motor do deck exportado, o mesmo do modelo de projeto, também os trata como texto: a parte acima do título e o título na vista do apresentador nunca viram HTML, e a cor de um componente só vale se for `c1` a `c3`, um `#hex` ou o nome de uma cor (outra coisa, como um `url(...)`, vira a cor padrão). Um atributo de SVG com barra invertida sai inteiro, porque o CSS lê `u\72 l(` como `url(`. Os testes abrem o deck exportado de um arquivo hostil e de um pedido do Claude e conferem que nada roda.

## Publicar

Quem publica é o dono. Nada aqui publica sozinho.

1. Publique `index.html` como artefato, com o título "Deck Studio".
2. Declare as capacidades da página: `{"sample": {}, "downloads": true}`. A `sample` é o chat; a `downloads`, o botão **Baixar**.
3. O artefato nasce privado. Quem muda a visibilidade é o dono, no claude.ai.

A página não usa as capacidades `desktop` nem `artifact`. A primeira instalaria o artefato como app de computador. A segunda regravaria a página a cada edição, para todos os que a abrem, o que não serve a um editor em que cada pessoa tem o seu deck.

## As regras da Anthropic que a página segue

- Não tem tela de login e não vê, não guarda e não repassa credencial ou token.
- O chat usa a capacidade `sample` do próprio claude.ai: roda na conta de quem está vendo a página, que autoriza no primeiro pedido. Se a pessoa recusa, o chat sai e o editor manual continua.
- O nome do produto é Deck Studio. "Claude" aparece só para dizer com o que o chat funciona ("Chat com o Claude", "Powered by Claude"), e o rodapé diz que o projeto é independente. A aparência é a do próprio deck, não a do Claude.

O dono escreve à Anthropic antes de distribuir. Esta pasta só prepara.

## Testes

```
uv run pytest -q -p no:cacheprovider tests/e2e/test_artefato.py
```

Os testes servem a página por um servidor local e a usam num Chromium de verdade, em 1280 e em 400 pontos de largura, sem erro no console:

- abrir, navegar, editar um texto, desfazer, mover uma caixa e exportar os dois formatos;
- os slides exportados montam num projeto de verdade, pelo `deck/build.py` do modelo; o deck pronto apresenta sozinho, com o motor do kit; os dois reabrem na página;
- um arquivo hostil sai limpo, sem rodar nada e sem pedir nada à rede;
- o chat, contra um substituto de `claude.use("sample")` que chama as cinco ferramentas, e a exportação, contra um substituto de `claude.use("downloads")`;
- a recusa da pessoa (`not_granted`) e a página sem download, que cai no **Copiar**.

## O que só dá para conferir depois de publicado

As capacidades do artefato não existem fora do claude.ai. Os substitutos dos testes seguem o contrato documentado, mas não são o Claude. Falta ver, com o artefato no ar:

1. **O chat de verdade:** o pedido de permissão, se o Claude usa bem as cinco ferramentas e as referências (`t1`, `b2`), o tempo de resposta em **Rápido** e em **Cuidadoso**, o botão **Parar** e as mensagens de erro.
2. **O download:** a confirmação do claude.ai e se o `.html` chega inteiro. Nos apps de celular, se o **Baixar** funciona ou cai no **Copiar**.
3. **O que a página carrega:** as fontes do Google Fonts sob a política do claude.ai, e nenhum bloqueio no console.
4. **O tema:** claro e escuro seguindo o do claude.ai, na página e nos slides.
5. **Dentro do quadro do artefato:** o botão **Abrir**, arrastar um arquivo, a edição com dois cliques, o toque duplo no celular e as setas do teclado, que só chegam à página quando o quadro tem o foco.
6. **O rascunho** no navegador, que pode não existir no quadro do artefato. Sem ele a página funciona, mas recarregar perde o deck.
7. **A revisão para abrir fora da organização**, que roda depois de publicar e decide se o link público funciona.
8. **O rodapé.** O link aponta para o nome atual do repositório, `github.com/ymauhn/deck-studio-plugin-v2-beta`: troque-o se o nome mudar. O rodapé diz "público", e não "de código aberto", porque a raiz do repositório não tem licença (só `plugin/` tem, a AGPL-3.0). O convite leva ao app, que hoje usa só a assinatura do Claude e não aceita chave de API: o dono resolve isso, ou suaviza o convite, antes de distribuir.
