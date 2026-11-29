(async () => {
  const status=document.querySelector('#map-status');
  if (typeof L === 'undefined') { status.textContent='The map could not load. Download the historical data below.'; return; }
  const map=L.map('historic-map').setView([43.655,-79.38],12);
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'}).addTo(map);
  const failures=[];
  for (const [year,color] of [[1802,'#075c91'],[1834,'#b24813']]) {
    try {
      const response=await fetch(`./${year}.geojson`);
      if(!response.ok) throw Error('Layer unavailable');
      const layer=L.geoJSON(await response.json(),{style:{color,weight:3,opacity:.85,fillOpacity:.2}}).addTo(map);
      document.querySelector(`#year${year}`).addEventListener('change',event=>event.target.checked?layer.addTo(map):map.removeLayer(layer));
    } catch { failures.push(year); }
  }
  status.textContent=failures.length ? `Could not load historical layer(s): ${failures.join(', ')}. Please try again.` : 'Historical layers loaded. Use the checkboxes to compare the two dates.';
})();
