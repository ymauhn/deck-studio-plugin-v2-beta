// Conexão: a top-bar button and a dialog that says which Claude Code the chats run on (found or not, its version,
// whether it answers, whether it is signed in) and lets the author choose between that sign-in and an API key of their
// own from the environment. The dialog opens by itself the first time, when the page loads with something missing, and
// when a message cannot go out because there is no Claude Code to run. Nobody signs in here: the dialog only names the
// command to run in a terminal, and the key's value never reaches this page.
const make = (tag, props = {}, ...children) => {
  const el = Object.assign(document.createElement(tag), props);
  el.append(...children);
  return el;
};
const code = (text) => make('code', { textContent: text });
const METHOD = {
  'claude.ai': 'assinatura', oauth_token: 'assinatura', api_key: 'conta do Console, cobrada pela API',
  api_key_helper: 'chave de API configurada no Claude Code', third_party: 'provedor de nuvem',
};

// [label, text, 'ok' | 'attention' | '']
function facts(c) {
  if (c.test) return [['Agente', 'Agente de teste, sem o Claude Code', '']];
  const rows = [['Claude Code', c.found ? `Encontrado em ${c.path}` : 'Não encontrado neste computador', c.found ? 'ok' : 'attention']];
  if (!c.found) return rows;
  if (c.batch) return [...rows, ['Executável', 'Atalho do npm (.cmd), que o Deck Studio não consegue rodar', 'attention']];
  rows.push(['Resposta', c.responds ? 'Responde' : 'Não respondeu', c.responds ? 'ok' : 'attention']);
  if (!c.responds) return rows;
  rows.push(['Versão', c.version ?? 'Não deu para ler a versão', c.version ? '' : 'attention']);
  if (c.login === null) rows.push(['Login', 'Não deu para conferir. Atualize o Claude Code e confira de novo.', 'attention']);
  else if (!c.login) rows.push(['Login', 'Sem login', c.auth === 'api-key' ? '' : 'attention']);
  else rows.push(['Login', `Com login: ${METHOD[c.method] ?? c.method ?? 'conta'}${c.plan ? ` (${c.plan})` : ''}`, 'ok']);
  rows.push(['Chave de API', c.apiKey ? 'ANTHROPIC_API_KEY definida no ambiente' : 'Nenhuma no ambiente', '']);
  return rows;
}

// what the author does next, when something is missing
function next(c) {
  const link = make('a', { href: c.installUrl, target: '_blank', rel: 'noopener noreferrer', textContent: c.installUrl.replace('https://', '') });
  if (c.test) return [];
  if (!c.found) return ['Instale o Claude Code pela página oficial da Anthropic: ', link, '. Depois, clique em Conferir de novo.'];
  if (c.batch) {
    return ['O Deck Studio roda só o ', code('claude.exe'), '. Instale o Claude Code nativo pela página oficial: ', link,
      ', ou abra o Deck Studio com ', code('--claude'), ' apontando para o claude.exe.'];
  }
  if (!c.responds) {
    return ['O Claude Code foi encontrado, mas não respondeu. Num terminal, rode ', code('claude --version'),
      ' para ver o erro. Se for preciso, instale de novo pela página oficial: ', link, '.'];
  }
  if (c.login === false && c.auth === 'claude') {
    return ['Num terminal, rode ', code('claude auth login'), ' e entre com a sua conta. O login acontece no próprio Claude Code, '
      + 'no navegador, e o Deck Studio não participa dele. Depois, clique em Conferir de novo.',
    c.apiKey ? ' Ou escolha a sua chave de API, abaixo.' : ''];
  }
  return [];
}

export default function (studio) {
  const button = make('button', { type: 'button', className: 'btn conn-button', textContent: 'Conexão' });
  document.querySelector('header.top').append(button);
  let dialog = null;
  let last = null;

  const load = async (body) => {
    const { status, data } = await studio.api('/api/connection', body);
    if (status !== 200) {
      studio.ui.toast(data?.message ?? `O studio não respondeu sobre a conexão (erro ${status}).`, 'error');
      return last;
    }
    last = data;
    button.dataset.state = data.ok ? 'ok' : 'attention';
    button.title = data.ok ? 'Conexão: tudo certo' : 'Conexão: falta alguma coisa';
    return data;
  };

  function draw(c) {
    const list = make('dl', { className: 'conn-facts' });
    for (const [label, text, state] of facts(c)) {
      const value = make('dd', { textContent: text });
      if (state) value.dataset.state = state;
      list.append(make('dt', { textContent: label }), value);
    }
    const todo = make('p', { className: 'conn-next' }, ...next(c));
    if (todo.childNodes.length) todo.setAttribute('role', 'status');

    const choice = make('fieldset', { className: 'conn-auth' }, make('legend', { textContent: 'Os chats usam' }));
    const option = (value, text, disabled = false) => {
      const radio = make('input', { type: 'radio', name: 'conn-auth', value, checked: c.auth === value, disabled });
      radio.addEventListener('change', async () => draw(await load({ auth: value })));
      return make('label', {}, radio, text);
    };
    choice.append(option('claude', 'O login do seu Claude Code'),
      option('api-key', 'A sua chave de API (ANTHROPIC_API_KEY), cobrada pela API', !c.apiKey),
      make('small', { textContent: c.apiKey
        ? 'A chave fica só na memória do Deck Studio enquanto ele está aberto: não vai para arquivo, tela nem registro.'
        : 'Para usar uma chave de API, feche o Deck Studio, defina ANTHROPIC_API_KEY no terminal e abra de novo.' }));

    const again = make('button', { type: 'button', className: 'btn', textContent: 'Conferir de novo' });
    again.addEventListener('click', async () => {
      again.disabled = true;
      draw(await load());
    });
    const close = make('button', { type: 'button', className: 'btn primary', textContent: 'Fechar' });
    close.addEventListener('click', () => dialog.close());

    dialog.replaceChildren(
      make('h2', { id: 'connection-h', textContent: 'Conexão' }),
      make('p', { textContent: 'O Deck Studio roda com o Claude Code que você instalou e no qual você entrou. Ele não tem '
        + 'tela de login e não pede, lê nem guarda senha ou token.' }),
      list, todo, ...(c.test ? [] : [choice]),
      make('p', { className: 'conn-note', textContent: 'Deck Studio é um projeto independente, sem vínculo com a Anthropic.' }),
      make('div', { className: 'conn-actions' }, again, close));
  }

  function open(c) {
    if (dialog || !c) return;
    dialog = make('dialog', { className: 'connection' });
    dialog.setAttribute('aria-labelledby', 'connection-h');
    dialog.addEventListener('close', () => {
      dialog.remove();
      dialog = null;
    });
    draw(c);
    document.body.append(dialog);
    dialog.showModal();
    if (!c.seen) load({ seen: true }); // shown once: from now on it opens by itself only when something is missing
  }

  button.addEventListener('click', async () => open(await load()));
  // the screen comes by itself the first time, when the page loads with something missing, and when a message could not
  // go out for want of a Claude Code (app.js)
  load().then((c) => { if (c && (!c.ok || !c.seen)) open(c); });
  studio.on('no-claude', async () => open(await load()));
}
