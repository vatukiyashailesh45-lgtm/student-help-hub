(() => {
  const container = document.getElementById('area-map');
  const data = document.getElementById('area-map-data');
  if (!container || !data) return;
  if (!window.L) {
    container.textContent = document.documentElement.lang === 'gu'
      ? 'નકશો લોડ થઈ શક્યો નથી. સ્થળની દિશાઓની લિંક વાપરો.'
      : 'The map could not load. Use the directions links on the listings.';
    return;
  }
  const points = JSON.parse(data.textContent);
  const map = L.map(container, { scrollWheelZoom: false }).setView([21.75, 72.14], 12);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
  }).addTo(map);
  const colors = { area: '#7950a3', college: '#2463ae', hostel: '#218252', transport: '#bc6125', service: '#a23c63' };
  const bounds = [];
  points.forEach(point => {
    const popup = document.createElement('div');
    const title = document.createElement('strong');
    title.textContent = point.name;
    popup.append(title);
    if (point.note) {
      const note = document.createElement('p');
      note.textContent = point.note;
      popup.append(note);
    }
    const marker = L.circleMarker([point.lat, point.lon], {
      radius: 9, color: colors[point.kind] || '#333', fillOpacity: 0.85, weight: 2
    }).bindPopup(popup).addTo(map);
    bounds.push(marker.getLatLng());
  });
  if (bounds.length === 1) map.setView(bounds[0], 14);
  else if (bounds.length) map.fitBounds(L.latLngBounds(bounds).pad(0.15), { maxZoom: 15 });
})();
