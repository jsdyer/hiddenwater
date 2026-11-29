const input = document.getElementById('fishway-query');
const status = document.getElementById('fishway-status');
const results = document.getElementById('fishway-results');

export function matches(record, query) {
  const value = query.trim().toLocaleLowerCase('en-CA');
  return [record.name, record.province, record.province_code, record.municipality, record.watershed, record.river, record.type].some(field => String(field || '').toLocaleLowerCase('en-CA').includes(value));
}

async function initialise() {
  try {
    const response = await fetch(new URL('./data/fishways.json', import.meta.url));
    if (!response.ok) throw new Error('Data unavailable');
    const data = await response.json();
    function render() {
      const hits = data.records.filter(record => matches(record, input.value));
      status.textContent = `${hits.length} matching fishways. Showing up to 40.`;
      results.replaceChildren();
      for (const record of hits.slice(0, 40)) {
        const item = document.createElement('li');
        const link = document.createElement('a');
        link.href = `./${encodeURIComponent(record.id)}/`;
        link.textContent = record.name;
        const description = document.createElement('span');
        description.textContent = ` — ${[record.watershed, record.province].filter(Boolean).join(', ')}`;
        item.append(link, description);
        results.append(item);
      }
    }
    input.addEventListener('input', render);
    render();
  } catch {
    status.textContent = 'The fishway data could not be loaded. Reload to try again.';
  }
}
if (input && status && results) initialise();
