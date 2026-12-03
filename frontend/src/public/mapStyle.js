// The real map (OpenStreetMap data from OpenFreeMap) recoloured in the
// logo's gold and teal, with labels in the chosen language, plus a hidden
// satellite layer that fades in when the camera arrives over a town.

export const STYLE_URL = 'https://tiles.openfreemap.org/styles/positron'
// Esri World Imagery. For the live site set VITE_SATELLITE_TILES to the keyed
// ArcGIS address (free developer account, 2 million tiles a month)
export const SATELLITE_TILES = import.meta.env.VITE_SATELLITE_TILES
  || 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'

// Bulgaria and its neighbours: the view the map opens with
export const HOME_BOUNDS = [[19.3, 39.9], [29.6, 45.9]]
export const SOFIA = [23.3219, 42.6977]

const COLOURS = {
  land: '#f3eadb',
  landSoft: '#efe4cf',
  green: '#e6dcc3',
  water: '#2f6878',
  border: '#0e4f5c',
  road: '#e2c79c',
  label: '#4f6468',
  halo: '#f3eadb',
}

export function recolour(map, lang) {
  const name = ['coalesce', ['get', `name:${lang}`], ['get', 'name:latin'], ['get', 'name']]
  for (const layer of map.getStyle().layers) {
    const { id, type } = layer
    try {
      if (type === 'background') map.setPaintProperty(id, 'background-color', COLOURS.land)
      else if (type === 'fill' && /water|ocean|lake/.test(id)) map.setPaintProperty(id, 'fill-color', COLOURS.water)
      else if (type === 'fill' && /park|wood|landcover|grass|forest/.test(id)) map.setPaintProperty(id, 'fill-color', COLOURS.green)
      else if (type === 'fill') map.setPaintProperty(id, 'fill-color', COLOURS.landSoft)
      else if (type === 'line' && /water|river/.test(id)) map.setPaintProperty(id, 'line-color', COLOURS.water)
      else if (type === 'line' && /boundary|admin/.test(id)) {
        map.setPaintProperty(id, 'line-color', COLOURS.border)
        map.setPaintProperty(id, 'line-opacity', 0.35)
      } else if (type === 'line') map.setPaintProperty(id, 'line-color', COLOURS.road)
      else if (type === 'symbol') {
        // No region names (e.g. Greek regions): towns and countries are enough
        // ...and no road numbers or street names: they clutter the photos
        if (/label_state|shield|highway|road|transportation_name|poi/.test(id)) {
          map.setLayoutProperty(id, 'visibility', 'none')
          continue
        }
        map.setPaintProperty(id, 'text-color', COLOURS.label)
        map.setPaintProperty(id, 'text-halo-color', COLOURS.halo)
        if (layer.layout?.['text-field']) map.setLayoutProperty(id, 'text-field', name)
      }
    } catch {
      // A layer without that property: leave it as it is
    }
  }

  // Satellite photos under the labels, invisible until the camera arrives
  const firstLabel = map.getStyle().layers.find((layer) => layer.type === 'symbol')?.id
  map.addSource('satellite', {
    type: 'raster',
    tiles: [SATELLITE_TILES],
    tileSize: 256,
    maxzoom: 19,
    attribution: 'Satellite © Esri, Maxar, Earthstar Geographics',
  })
  map.addLayer({
    id: 'satellite',
    type: 'raster',
    source: 'satellite',
    paint: { 'raster-opacity': 0, 'raster-opacity-transition': { duration: 1400 } },
    layout: { visibility: 'none' },
  }, firstLabel)
}

export function showSatellite(map, on) {
  if (!map.getLayer('satellite')) return
  if (on) map.setLayoutProperty('satellite', 'visibility', 'visible')
  map.setPaintProperty('satellite', 'raster-opacity', on ? 1 : 0)
  if (!on) setTimeout(() => map.getLayer('satellite') && map.getPaintProperty('satellite', 'raster-opacity') === 0
    && map.setLayoutProperty('satellite', 'visibility', 'none'), 1500)
}
