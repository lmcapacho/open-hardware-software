(() => {
  const form = document.querySelector('#filters');
  const grid = document.querySelector('#tool-grid');
  const cards = Array.from(grid.querySelectorAll('.tool-card'));
  const search = document.querySelector('#search');
  const category = document.querySelector('#category');
  const platform = document.querySelector('#platform');
  const sort = document.querySelector('#sort');
  const params = new URLSearchParams(location.search);
  const addOptions = (select, values) => [...new Set(values)].filter(Boolean).sort((a, b) => a.localeCompare(b)).forEach(value => select.add(new Option(value, value)));
  addOptions(category, cards.map(card => card.dataset.category));
  addOptions(platform, cards.flatMap(card => card.dataset.platforms.split('|')));
  search.value = params.get('q') || '';
  category.value = params.get('category') || '';
  platform.value = params.get('platform') || '';
  sort.value = params.get('sort') || 'name-asc';
  if (!sort.value) sort.value = 'name-asc';
  const update = () => {
    const q = search.value.trim().toLocaleLowerCase();
    let count = 0;
    cards.sort((a, b) => {
      if (sort.value.startsWith('release')) {
        return sort.value === 'release-desc' ? b.dataset.date.localeCompare(a.dataset.date) : a.dataset.date.localeCompare(b.dataset.date);
      }
      return sort.value === 'name-desc' ? b.dataset.name.localeCompare(a.dataset.name) : a.dataset.name.localeCompare(b.dataset.name);
    });
    for (const card of cards) {
      const matches = card.dataset.search.toLocaleLowerCase().includes(q) && (!category.value || card.dataset.category === category.value) && (!platform.value || card.dataset.platforms.split('|').includes(platform.value));
      card.hidden = !matches;
      if (matches) count++;
      grid.append(card);
    }
    document.querySelector('#result-count').textContent = `${count} ${count === 1 ? 'tool' : 'tools'} found`;
    document.querySelector('#empty-state').hidden = count !== 0;
    const url = new URL(location.href);
    for (const [key, value] of [['q', search.value.trim()], ['category', category.value], ['platform', platform.value], ['sort', sort.value === 'name-asc' ? '' : sort.value]]) {
      if (value) url.searchParams.set(key, value); else url.searchParams.delete(key);
    }
    history.replaceState(null, '', url);
  };
  form.addEventListener('input', update);
  form.addEventListener('change', update);
  form.addEventListener('submit', event => event.preventDefault());
  form.addEventListener('reset', () => setTimeout(update, 0));
  form.hidden = false;
  update();
})();
