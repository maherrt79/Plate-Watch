import React, { useEffect, useMemo } from 'react';
import { MapContainer, TileLayer, Marker, Popup, useMap, Polyline } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import L from 'leaflet';
import 'leaflet.heat';
import type { Sighting } from '../../types/sighting';
import { createCustomIcon, EntranceIcon, JABLEH_CENTER, ENTRANCES } from './constants';

interface CityMapProps {
    sightings: Sighting[];
    selectedSighting?: Sighting | null;
    showHeatmap?: boolean;
    showTrajectory?: boolean;
}

// Helper component to control map view
const MapController: React.FC<{ selectedSighting?: Sighting | null }> = ({ selectedSighting }) => {
    const map = useMap();

    useEffect(() => {
        if (selectedSighting) {
            const location = ENTRANCES[selectedSighting.location_id];
            if (location) {
                map.flyTo([location.lat, location.lng], 15, {
                    duration: 1.5
                });
            }
        }
    }, [selectedSighting, map]);

    return null;
};

// Heatmap Layer Component
const HeatmapLayer: React.FC<{ points: [number, number, number][] }> = ({ points }) => {
    const map = useMap();

    useEffect(() => {
        if (!points.length) return;

        const heat = L.heatLayer(points, {
            radius: 25,
            blur: 15,
            maxZoom: 17,
            gradient: { 0.4: 'blue', 0.65: 'lime', 1: 'red' }
        }).addTo(map);

        return () => {
            map.removeLayer(heat);
        };
    }, [points, map]);

    return null;
};

interface LocationMarkerGroup {
    locationId: string;
    representative: Sighting;
    totalCount: number;
    hotCount: number;
}

const CityMap: React.FC<CityMapProps> = ({ sightings, selectedSighting, showHeatmap = false, showTrajectory = true }) => {

    const heatmapPoints = useMemo<[number, number, number][]>(() => {
        return sightings
            .map(s => {
                const loc = ENTRANCES[s.location_id];
                return loc ? [loc.lat, loc.lng, 1] : null;
            })
            .filter((p): p is [number, number, number] => p !== null);
    }, [sightings]);

    const { trajectorySightings, trajectoryPositions, sightingOrderMap } = useMemo(() => {
        if (!selectedSighting || !showTrajectory) {
            return {
                trajectorySightings: [] as Sighting[],
                trajectoryPositions: [] as [number, number][],
                sightingOrderMap: {} as Record<string, number>,
            };
        }

        const vehicleSightings = sightings
            .filter(s => s.plate_number === selectedSighting.plate_number)
            .sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime());

        const positions = vehicleSightings
            .map(s => {
                const loc = ENTRANCES[s.location_id];
                return loc ? [loc.lat, loc.lng] : null;
            })
            .filter((p): p is [number, number] => p !== null);

        const orderMap: Record<string, number> = {};
        vehicleSightings.forEach((s, index) => {
            orderMap[s.id] = index + 1;
        });

        return {
            trajectorySightings: vehicleSightings,
            trajectoryPositions: positions,
            sightingOrderMap: orderMap,
        };
    }, [sightings, selectedSighting, showTrajectory]);

    const locationGroups = useMemo<LocationMarkerGroup[]>(() => {
        const grouped = new Map<string, Sighting[]>();
        for (const s of sightings) {
            if (!ENTRANCES[s.location_id]) continue;
            if (selectedSighting && showTrajectory && sightingOrderMap[s.id]) continue;
            const bucket = grouped.get(s.location_id) || [];
            bucket.push(s);
            grouped.set(s.location_id, bucket);
        }

        const result: LocationMarkerGroup[] = [];
        grouped.forEach((items, locationId) => {
            const sorted = [...items].sort((a, b) => {
                if (Boolean(a.is_hot) !== Boolean(b.is_hot)) {
                    return a.is_hot ? -1 : 1;
                }
                return new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime();
            });
            result.push({
                locationId,
                representative: sorted[0],
                totalCount: items.length,
                hotCount: items.filter(i => i.is_hot).length,
            });
        });
        return result;
    }, [sightings, selectedSighting, showTrajectory, sightingOrderMap]);

    return (
        <div style={{ height: '600px', width: '100%', borderRadius: '16px', overflow: 'hidden', border: '1px solid rgba(0, 229, 255, 0.2)', boxShadow: '0 0 20px rgba(0, 229, 255, 0.1)' }}>
            <MapContainer center={JABLEH_CENTER} zoom={13} style={{ height: '100%', width: '100%', background: '#050b14' }}>
                <MapController selectedSighting={selectedSighting} />
                <TileLayer
                    attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>'
                    url="https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
                />

                {/* Heatmap Layer */}
                {showHeatmap && <HeatmapLayer points={heatmapPoints} />}

                {/* Trajectory Line */}
                {trajectoryPositions.length > 1 && (
                    <Polyline
                        positions={trajectoryPositions}
                        pathOptions={{ color: '#00e5ff', weight: 4, opacity: 0.7, dashArray: '10, 10' }}
                    />
                )}

                {/* Static Entrance Markers */}
                {Object.entries(ENTRANCES).map(([id, { lat, lng, label }]) => (
                    <Marker key={id} position={[lat, lng]} icon={EntranceIcon} opacity={0.8}>
                        <Popup className="custom-popup">
                            <strong>{label}</strong><br />
                            Location ID: {id}
                        </Popup>
                    </Marker>
                ))}

                {/* Grouped Location Sighting Markers */}
                {locationGroups.map(({ locationId, representative, totalCount, hotCount }) => {
                    const location = ENTRANCES[locationId];
                    if (!location) return null;

                    const isSelected = selectedSighting?.id === representative.id;
                    const icon = createCustomIcon(hotCount > 0 || !!representative.is_hot, isSelected);

                    return (
                        <Marker
                            key={`loc-${locationId}`}
                            position={[location.lat, location.lng]}
                            icon={icon}
                            zIndexOffset={hotCount > 0 || isSelected ? 1000 : 0}
                        >
                            <Popup className="custom-popup">
                                <strong>{representative.plate_number}</strong><br />
                                {location.label}<br />
                                {new Date(representative.timestamp).toLocaleString()}<br />
                                {representative.is_hot && <span style={{ color: '#ff1744', fontWeight: 'bold' }}>HOTLIST ALERT!<br /></span>}
                                {representative.vehicle_make && (
                                    <>{representative.vehicle_make} {representative.vehicle_model} ({representative.vehicle_color})<br /></>
                                )}
                                {totalCount > 1 && (
                                    <span>Total sightings here: {totalCount} ({hotCount} alerts)</span>
                                )}
                            </Popup>
                        </Marker>
                    );
                })}

                {/* Selected Vehicle Trajectory Sequence Markers */}
                {trajectorySightings.map((sighting) => {
                    const location = ENTRANCES[sighting.location_id];
                    if (!location) return null;

                    const isSelected = selectedSighting?.id === sighting.id;
                    const orderLabel = sightingOrderMap[sighting.id];
                    const icon = createCustomIcon(!!sighting.is_hot, isSelected, orderLabel);

                    return (
                        <Marker
                            key={sighting.id}
                            position={[location.lat, location.lng]}
                            icon={icon}
                            zIndexOffset={isSelected ? 1200 : 1100}
                        >
                            <Popup className="custom-popup">
                                <strong>{sighting.plate_number}</strong><br />
                                {new Date(sighting.timestamp).toLocaleString()}<br />
                                {sighting.is_hot && <span style={{ color: '#ff1744', fontWeight: 'bold' }}>HOTLIST ALERT!</span>}
                                {sighting.vehicle_make && <br />}
                                {sighting.vehicle_make} {sighting.vehicle_model} ({sighting.vehicle_color})
                                {orderLabel && <><br /><strong>Sequence: #{orderLabel}</strong></>}
                            </Popup>
                        </Marker>
                    );
                })}
            </MapContainer>
        </div>
    );
};

export default CityMap;
