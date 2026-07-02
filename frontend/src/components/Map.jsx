import { useState, useEffect } from 'react';
import ReactMapGL, { Marker, Popup, NavigationControl } from 'react-map-gl';
import 'mapbox-gl/dist/mapbox-gl.css';
import { MAPBOX_TOKEN } from '../core/constants';

// Calculate bounds for fitting
function getBounds(zones) {
  if (!zones || zones.length === 0) return null;
  const lats = zones.map(z => z.lat).filter(Boolean);
  const lngs = zones.map(z => z.lng).filter(Boolean);
  if (lats.length === 0) return null;
  
  return [
    [Math.min(...lngs) - 0.01, Math.min(...lats) - 0.01],
    [Math.max(...lngs) + 0.01, Math.max(...lats) + 0.01]
  ];
}

export default function MapComponent({ zones = [] }) {
  const [viewState, setViewState] = useState({
    longitude: 121.0,
    latitude: 14.5,
    zoom: 11
  });
  const [popupInfo, setPopupInfo] = useState(null);

  // Initialize map bounds when zones load
  useEffect(() => {
    if (zones.length > 0) {
      const validZones = zones.filter(z => z.lat && z.lng);
      if (validZones.length > 0) {
        setViewState({
          longitude: validZones[0].lng,
          latitude: validZones[0].lat,
          zoom: 13
        });
      }
    }
  }, [zones]);

  if (!MAPBOX_TOKEN) {
    return (
      <div className="w-full h-full flex items-center justify-center bg-[#1A1A28] text-slate-500 p-8 text-center">
        Mapbox token not configured.<br/>Set MAPBOX_ACCESS_TOKEN in backend .env
      </div>
    );
  }

  return (
    <div className="w-full h-full relative group">
      <ReactMapGL
        {...viewState}
        onMove={evt => setViewState(evt.viewState)}
        mapStyle="mapbox://styles/mapbox/dark-v11"
        mapboxAccessToken={MAPBOX_TOKEN}
        attributionControl={false}
      >
        <NavigationControl position="bottom-right" style={{ marginBottom: '40px' }} />

        {zones.map((zone, i) => {
          if (!zone.lat || !zone.lng) return null;
          const isTop = i === 0;
          return (
            <Marker
              key={zone.name}
              longitude={zone.lng}
              latitude={zone.lat}
              anchor="bottom"
              onClick={e => {
                e.originalEvent.stopPropagation();
                setPopupInfo(zone);
              }}
            >
              <div className="relative cursor-pointer transition-transform hover:scale-110 flex flex-col items-center">
                <div className={`px-2 py-1 rounded-md text-[10px] font-bold whitespace-nowrap mb-1 shadow-lg border ${
                  isTop ? 'bg-pink-500 text-white border-pink-400' : 'bg-slate-800 text-slate-200 border-slate-600'
                }`}>
                  {isTop ? '★ ' : ''}{zone.name.substring(0, 15)}...
                </div>
                <div className={`w-4 h-4 rounded-full border-2 border-white shadow-lg ${
                  isTop ? 'bg-pink-500 animate-pulse' : 'bg-gold'
                }`} />
              </div>
            </Marker>
          );
        })}

        {popupInfo && (
          <Popup
            anchor="top"
            longitude={popupInfo.lng}
            latitude={popupInfo.lat}
            onClose={() => setPopupInfo(null)}
            className="bscout-popup"
            maxWidth="300px"
          >
            <div className="p-1 text-slate-800 font-sans">
              <h4 className="font-bold text-sm mb-1">{popupInfo.name}</h4>
              <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs mb-2">
                <div><span className="text-slate-500">Traffic:</span> <strong>{popupInfo.traffic_score?.toFixed(1)}/10</strong></div>
                <div><span className="text-slate-500">Comp:</span> <strong>{popupInfo.competitor_count}</strong></div>
                <div><span className="text-slate-500">Opp:</span> <strong className="text-pink-600">{popupInfo.opportunity_score?.toFixed(1)}</strong></div>
                <div><span className="text-slate-500">Rank:</span> <strong>#{popupInfo.rank}</strong></div>
              </div>
              {popupInfo.description && (
                <p className="text-[10px] text-slate-600 leading-tight border-t pt-2 border-slate-200">
                  {popupInfo.description.substring(0, 100)}...
                </p>
              )}
            </div>
          </Popup>
        )}
      </ReactMapGL>

      {/* Global CSS overrides for Mapbox Popup to fit dark theme wrapper but light popup body */}
      <style dangerouslySetInnerHTML={{__html: `
        .bscout-popup .mapboxgl-popup-content {
          background: white;
          border-radius: 8px;
          padding: 12px;
          box-shadow: 0 10px 25px -5px rgba(0,0,0,0.5);
        }
        .bscout-popup .mapboxgl-popup-tip {
          border-bottom-color: white;
          border-top-color: white;
        }
      `}} />
    </div>
  );
}
