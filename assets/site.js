(() => {
  const root = document.documentElement;
  const theme = document.querySelector('#theme');
  let chosen = 'system';
  try { chosen = localStorage.getItem('vpbodi-theme') || 'system'; } catch {}
  const apply = () => {
    if (chosen === 'system') root.removeAttribute('data-theme'); else root.dataset.theme = chosen;
    const label = chosen === 'system' ? 'Theme: Auto' : 'Theme: ' + (chosen === 'dark' ? 'Dark' : 'Light');
    theme.title = label; theme.setAttribute('aria-label', label + '. Switch color theme');
  };
  apply();
  theme.addEventListener('click', () => {
    chosen = ({system:'dark',dark:'light',light:'system'})[chosen] || 'system';
    try { localStorage.setItem('vpbodi-theme', chosen); } catch {}
    apply();
  });
  const menu = document.querySelector('#menu');
  if (menu) menu.addEventListener('click', () => {
    const open = document.querySelector('.sidebar').classList.toggle('open');
    menu.setAttribute('aria-expanded', String(open));
  });
  const search = document.querySelector('#search');
  const results = document.querySelector('#results');
  let index;
  if (search) search.addEventListener('input', async () => {
    const query = search.value.trim().toLowerCase();
    results.replaceChildren();
    results.hidden = !query;
    if (!query) return;
    try {
      if (!index) index = await (await fetch(document.body.dataset.root + 'search.json')).json();
      if (search.value.trim().toLowerCase() !== query) return;
      const matches = index.filter(x => (x.title + ' ' + x.text).toLowerCase().includes(query)).slice(0,8);
      for (const match of matches) {
        const a = document.createElement('a'); a.href = document.body.dataset.root + match.url; a.textContent = match.title; results.append(a);
      }
      if (!matches.length) { const p = document.createElement('p'); p.textContent = 'No matching documents.'; results.append(p); }
    } catch { const p = document.createElement('p'); p.textContent = 'Search is available when served over HTTP.'; results.append(p); }
  });
})();
