import { MapContainer, TileLayer, Marker, Popup, Polyline } from 'react-leaflet';
import { icon } from 'leaflet';
import { MapPin } from 'lucide-react';
import 'leaflet/dist/leaflet.css';

// Custom marker icons for different days
const createDayIcon = (dayNumber) => {
  const colors = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899', '#06b6d4'];
  const color = colors[dayNumber % colors.length];
  
  const svgString = `
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="${color}" width="40" height="40">
      <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm0 18c-4.41 0-8-3.59-8-8s3.59-8 8-8 8 3.59 8 8-3.59 8-8 8z"/>
    </svg>
  `;
  
  return icon({
    iconUrl: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svgString)}`,
    iconSize: [40, 40],
    iconAnchor: [20, 40],
    popupAnchor: [0, -40],
    shadowSize: [0, 0],
  });
};

export default function ItineraryMap({ itinerary }) {
  if (!itinerary || !itinerary.itinerary) {
    return <div className="text-center py-8 text-neutral-400">No itinerary data to display</div>;
  }

  // Calculate center coordinates by averaging all POI coordinates
  let totalLat = 0, totalLon = 0, count = 0;
  const allPolylines = [];
  
  Object.entries(itinerary.itinerary).forEach(([day, places]) => {
    places.forEach(place => {
      if (place.lat && place.lon) {
        totalLat += place.lat;
        totalLon += place.lon;
        count++;
      }
    });
  });

  const centerLat = count > 0 ? totalLat / count : 40;
  const centerLon = count > 0 ? totalLon / count : 0;

  // Build polylines for each day (connecting POIs in order)
  Object.entries(itinerary.itinerary).forEach(([day, places]) => {
    const coords = places
      .filter(place => place.lat && place.lon)
      .map(place => [place.lat, place.lon]);
    
    if (coords.length > 1) {
      allPolylines.push({
        day,
        coords,
        color: ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899', '#06b6d4'][
          Object.keys(itinerary.itinerary).indexOf(day) % 7
        ]
      });
    }
  });

  return (
    <div className="w-full h-full bg-gradient-to-br from-neutral-800/50 to-neutral-900/50 border border-neutral-700/50 rounded-xl overflow-hidden">
      <MapContainer 
        center={[centerLat, centerLon]} 
        zoom={12} 
        style={{ height: '600px', width: '100%' }}
      >
        <TileLayer
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          style={{ filter: 'invert(0.6) hue-rotate(200deg) saturate(0.5)' }}
        />

        {/* Draw polylines connecting POIs for each day */}
        {allPolylines.map((polyline, idx) => (
          <Polyline
            key={idx}
            positions={polyline.coords}
            color={polyline.color}
            weight={3}
            opacity={0.7}
            dashArray="5, 5"
          />
        ))}

        {/* Draw markers for each POI */}
        {Object.entries(itinerary.itinerary).map(([day, places], dayIdx) => (
          places.map((place, placeIdx) => {
            if (!place.lat || !place.lon) return null;
            
            return (
              <Marker
                key={`${dayIdx}-${placeIdx}`}
                position={[place.lat, place.lon]}
                icon={createDayIcon(dayIdx)}
              >
                <Popup className="leaflet-popup">
                  <div className="bg-neutral-900 border border-neutral-700 rounded-lg p-3 min-w-xs text-neutral-100 shadow-lg">
                    <h4 className="font-semibold text-blue-300 mb-2">{place.name}</h4>
                    <div className="text-xs space-y-1 text-neutral-300">
                      <p><span className="text-neutral-500">Day:</span> {day}</p>
                      {place.arrival_time && (
                        <p><span className="text-neutral-500">Time:</span> {place.arrival_time}</p>
                      )}
                      {place.time_spent && (
                        <p><span className="text-neutral-500">Duration:</span> {place.time_spent}</p>
                      )}
                      {place.estimated_cost && (
                        <p><span className="text-neutral-500">Cost:</span> {place.estimated_cost}</p>
                      )}
                      {place.description && (
                        <p className="mt-2 text-neutral-400 border-t border-neutral-700 pt-1">
                          {place.description}
                        </p>
                      )}
                    </div>
                  </div>
                </Popup>
              </Marker>
            );
          })
        ))}
      </MapContainer>

      {/* Legend */}
      <div className="bg-neutral-800/80 border-t border-neutral-700/50 p-4">
        <h3 className="text-sm font-semibold text-neutral-200 mb-3 flex items-center gap-2">
          <MapPin size={16} className="text-blue-400" />
          Map Legend
        </h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
          {Object.keys(itinerary.itinerary).map((day, idx) => {
            const color = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899', '#06b6d4'][idx % 7];
            const placeCount = itinerary.itinerary[day].length;
            return (
              <div key={idx} className="flex items-center gap-2">
                <div
                  className="w-3 h-3 rounded-full flex-shrink-0"
                  style={{ backgroundColor: color }}
                ></div>
                <span className="text-neutral-300">{day} ({placeCount})</span>
              </div>
            );
          })}
        </div>
        <p className="text-xs text-neutral-500 mt-3">
          📍 Click markers for details • 🔗 Dashed lines show route order
        </p>
      </div>
    </div>
  );
}
