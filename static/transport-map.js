(() => {
  const mapNode = document.getElementById('bhavnagar-transit-map');
  const dataNode = document.getElementById('transport-map-markers');
  if (!mapNode || !dataNode) return;

  const showFallback = () => {
    mapNode.innerHTML = '<p class="map-loading">The interactive map could not load. Use the colored location cards below to open a place and BMC route source.</p>';
  };
  if (!window.L) {
    showFallback();
    return;
  }

  let points;
  try {
    points = JSON.parse(dataNode.textContent || '[]');
  } catch (_error) {
    showFallback();
    return;
  }
  if (!points.length) {
    showFallback();
    return;
  }

  mapNode.replaceChildren();
  const map = L.map(mapNode, { scrollWheelZoom: false }).setView([21.75, 72.14], 12);
  L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
  }).addTo(map);

  const markers = new Map();
  const makePopup = (point) => {
    const box = document.createElement('div');
    box.className = 'transit-popup';
    const heading = document.createElement('strong');
    heading.textContent = point.name;
    const route = document.createElement('p');
    route.textContent = `${point.route} · Stop: ${point.stop}`;
    const note = document.createElement('p');
    note.textContent = point.note;
    const links = document.createElement('div');
    links.className = 'transit-popup-links';
    [[point.map_url, 'Open location map'], [point.location_source, 'Location pin source'], [point.route_source, 'Official BMC route map'], [point.stop_location_source, 'Nearby stop point source']].filter(([href]) => href).forEach(([href, label]) => {
      const link = document.createElement('a');
      link.href = href;
      link.target = '_blank';
      link.rel = 'noopener';
      link.textContent = label;
      links.append(link);
    });
    box.append(heading, route, note, links);
    return box;
  };

  points.forEach((point, index) => {
    const categories = point.categories || [];
    const pinClass = categories.length > 1 ? 'combined' : (categories[0] || 'college');
    const marker = L.marker([point.lat, point.lon], {
      icon: L.divIcon({
        className: 'transit-marker-shell',
        html: `<span class="transit-map-pin ${pinClass}" aria-label="${categories.join(' and ')}"></span>`,
        iconSize: [24, 24],
        iconAnchor: [12, 12]
      }),
      title: point.name,
      riseOnHover: true
    }).addTo(map).bindPopup(makePopup(point));
    markers.set(point.id || String(index), marker);
    (point.place_ids || []).forEach((id) => markers.set(id, marker));
  });

  const highlight = (card) => {
    const marker = markers.get(card.dataset.placeId);
    if (!marker) return;
    document.querySelectorAll('.route-place-card.is-active').forEach((item) => item.classList.remove('is-active'));
    card.classList.add('is-active');
    map.flyTo(marker.getLatLng(), 16, { duration: 0.55 });
    marker.openPopup();
  };
  document.querySelectorAll('.route-place-card[data-place-id]').forEach((card) => {
    card.addEventListener('click', () => highlight(card));
    card.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        highlight(card);
      }
    });
  });

  const bounds = L.latLngBounds(points.map((point) => [point.lat, point.lon]));
  map.fitBounds(bounds.pad(0.12), { maxZoom: 12 });
  window.setTimeout(() => map.invalidateSize(), 0);
})();
