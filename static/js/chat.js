(() => {
  const box = document.querySelector('.chat'), $ = s => box.querySelector(s);
  const log = $('.chat-log'), input = $('.chat-input'), result = $('.chat-result');
  const type = document.querySelector('[name=project_type]');
  let messages = [], busy = false, lang = null;

  function bubble(role, text) {
    const el = document.createElement('div');
    el.className = 'bubble ' + role;
    el.textContent = text;
    log.append(el);
    log.scrollTop = log.scrollHeight;
    return el;
  }
  async function ask(finish = false) {
    busy = true;
    const wait = bubble('assistant', 'Thinking…');
    try {
      const res = await fetch(box.dataset.url, {method: 'POST', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({messages, finish, lang, project_type: type.value})});
      if (!res.ok) throw new Error();
      const data = await res.json();
      wait.textContent = data.reply;
      messages.push({role: 'assistant', content: data.reply});
      if (data.prompt) { result.hidden = false; result.querySelector('textarea').value = data.prompt; }
    } catch {
      wait.textContent = 'No reply. Check that the server is running, then press Make prompt now.';
    }
    busy = false;
    log.scrollTop = log.scrollHeight;
  }
  function send() {
    const text = input.value.trim();
    if (!text || busy || !lang) return;
    input.value = '';
    messages.push({role: 'user', content: text});
    bubble('user', text);
    ask();
  }
  function reset() {
    if (busy) return;
    messages = []; log.textContent = ''; result.hidden = true;
    if (lang) ask(); else bubble('assistant', 'Choose your language above to start.');
  }
  box.querySelectorAll('.lang').forEach(b => b.onclick = () => {
    if (busy) return;
    lang = b.dataset.lang;
    box.querySelectorAll('.lang').forEach(x => { x.classList.toggle('active', x === b); x.setAttribute('aria-pressed', x === b); });
    reset();
  });
  $('.chat-send').onclick = send;
  input.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); send(); } };
  $('.chat-finish').onclick = () => { if (!busy && messages.length) ask(true); };
  $('.chat-reset').onclick = reset;
  $('.chat-use').onclick = () => {
    const desc = document.querySelector('[name=description]');
    desc.value = result.querySelector('textarea').value;
    const title = document.querySelector('[name=title]');
    if (!title.value) title.value = messages.find(m => m.role === 'user').content.slice(0, 60);
    desc.focus();
    desc.scrollIntoView({block: 'center'});
  };
  reset();
})();
