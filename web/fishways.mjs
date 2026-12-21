import { csv, download } from './common.mjs';

const form = document.querySelector('.fishway-filters');
const table = document.getElementById('fishway-results');
const status = document.getElementById('fishway-status');
const exportButton = document.getElementById('fishway-export');
const normalize = value => value.normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase('en-CA');

const records = Array.from(table.tBodies[0].rows, row => {
  const [name, province, watershed, design] = Array.from(row.cells, cell => cell.textContent);
  const { id, region, river, municipality } = row.dataset;
  const species = JSON.parse(row.dataset.species);
  const search = normalize([name, province, region, river, municipality, watershed, design, ...species].join(' '));
  return { row, id, name: row.dataset.name || name, province, watershed, design, species, river, municipality, search };
});
const keys = ['q', 'watershed', 'design', 'species'];
let matching = [];

function filter() {
  const params = new URLSearchParams(new FormData(form));
  const words = normalize(params.get('q')).trim().split(/\s+/);
  matching = records.filter(record => {
    const visible = words.every(word => record.search.includes(word))
      && (!params.get('watershed') || record.watershed === params.get('watershed'))
      && (!params.get('design') || record.design === params.get('design'))
      && (!params.get('species') || record.species.includes(params.get('species')));
    record.row.hidden = !visible;
    return visible;
  });
  status.textContent = matching.length
    ? `Showing ${matching.length} of ${records.length} fishway records.`
    : 'No matching records. Clear a filter to broaden your search.';
  exportButton.disabled = !matching.length;
  return params;
}

function update() {
  const params = filter();
  for (const key of keys) if (!params.get(key)) params.delete(key);
  const url = new URL(location.href);
  url.hash = params.toString();
  history.replaceState(null, '', url);
}

function restore() {
  const params = new URLSearchParams(location.hash.slice(1));
  for (const key of keys) {
    const input = form.elements.namedItem(key);
    input.value = params.get(key) || '';
    if (input.tagName === 'SELECT' && input.selectedIndex < 0) input.selectedIndex = 0;
  }
  filter();
}

exportButton.addEventListener('click', () => {
  const headers = ['CABD ID', 'Structure', 'Province or territory', 'Municipality', 'River', 'Watershed', 'Design', 'Species recorded using fishway', 'Source record', 'Attribution'];
  const rows = matching.map(r => [r.id, r.name, r.province, r.municipality, r.river, r.watershed, r.design, r.species.join(' | '),
    `https://cabd-web.azurewebsites.net/cabd-api/features/fishways/${r.id}`,
    'Canadian Wildlife Federation and contributors, Canadian Aquatic Barriers Database (CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/)']);
  download('canadian-fishways.csv', csv([headers, ...rows]), 'text/csv;charset=utf-8');
});
form.addEventListener('input', update);
document.getElementById('fishway-clear').addEventListener('click', () => {
  form.reset();
  update();
});
form.addEventListener('submit', event => event.preventDefault());
window.addEventListener('hashchange', restore);
restore();
form.hidden = false;
