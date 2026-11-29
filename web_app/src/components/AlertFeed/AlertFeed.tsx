import React, { useCallback, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { acknowledgeSightingAlert, getSightings } from '../../services/api';
import { useAuth } from '../../contexts/AuthContextDefinition';
import { useToast } from '../../contexts/ToastContextDefinition';
import { useAlertStream, type WsConnectionStatus } from '../../hooks/useAlertStream';
import type { Sighting } from '../../types/sighting';
import { playCriticalChime } from '../../utils/alertChime';
import type { AlertEventPayload, FeedAlertItem } from '../../utils/alertStream';
import { ENTRANCES } from '../Map/constants';
import { toUtcDateRange } from '../../utils/alertFilters';

const getCategoryColor = (category: string): string => {
    const cat = category.toLowerCase();
    if (cat === 'danger' || cat === 'critical') return '#FF003C';
    if (cat === 'banned' || cat === 'warning') return '#FF9100';
    if (cat === 'info' || cat === 'safe') return '#00F0FF';
    return '#C5C6C7';
};

function mapSightingToFeedItem(sighting: Sighting): FeedAlertItem {
    let severity: FeedAlertItem['severity'] = 'safe';
    let message = 'LOGGED';

    if (sighting.hotlist_category) {
        const category = sighting.hotlist_category.toLowerCase();
        if (category === 'danger') {
            severity = 'critical';
        } else if (category === 'banned') {
            severity = 'warning';
        } else if (category === 'info') {
            severity = 'safe';
        }
        message = sighting.hotlist_category.toUpperCase();
    }

    return {
        id: sighting.id,
        plate: sighting.plate_number,
        timestamp: new Date(sighting.timestamp).toLocaleTimeString('en-US', { hour12: false }),
        severity,
        camera: sighting.location_id,
        message,
        acknowledgedAt: sighting.acknowledged_at ?? null,
        acknowledgedBy: sighting.acknowledged_by ?? null,
    };
}

function statusPillProps(status: WsConnectionStatus): { label: string; dotClass: string; textClass: string } {
    if (status === 'connected') {
        return { label: 'WS LIVE', dotClass: 'bg-emerald-400 animate-pulse', textClass: 'text-emerald-300' };
    }
    if (status === 'connecting' || status === 'reconnecting') {
        return { label: 'RECONNECTING', dotClass: 'bg-amber-400 animate-pulse', textClass: 'text-amber-300' };
    }
    return { label: 'OFFLINE', dotClass: 'bg-alert-critical', textClass: 'text-red-300' };
}

const SOUND_STORAGE_KEY = 'pw_alert_sound';

const AlertFeed: React.FC = () => {
    const queryClient = useQueryClient();
    const { showToast } = useToast();
    const { user } = useAuth();
    const canAck = user?.role === 'admin' || user?.role === 'operator';

    const [startDate, setStartDate] = useState('');
    const [endDate, setEndDate] = useState('');
    const [locationId, setLocationId] = useState('');
    const [soundEnabled, setSoundEnabled] = useState<boolean>(() => {
        if (typeof localStorage === 'undefined') return true;
        return localStorage.getItem(SOUND_STORAGE_KEY) !== 'false';
    });
    const [notifyEnabled, setNotifyEnabled] = useState<boolean>(
        typeof Notification !== 'undefined' && Notification.permission === 'granted'
    );

    const toggleSound = () => {
        setSoundEnabled((prev) => {
            const next = !prev;
            if (typeof localStorage !== 'undefined') {
                localStorage.setItem(SOUND_STORAGE_KEY, String(next));
            }
            return next;
        });
    };

    const toggleNotifications = async () => {
        if (typeof Notification === 'undefined') {
            showToast('Browser notifications are unavailable in this environment', 'warning');
            return;
        }
        if (notifyEnabled) {
            setNotifyEnabled(false);
            return;
        }
        if (Notification.permission === 'granted') {
            setNotifyEnabled(true);
            return;
        }
        const permission = await Notification.requestPermission();
        if (permission === 'granted') {
            setNotifyEnabled(true);
            showToast('Desktop alert notifications enabled', 'success');
        } else {
            showToast('Browser notification permission was denied', 'warning');
        }
    };

    const handleWsEvent = useCallback(
        (event: AlertEventPayload) => {
            if (event.type !== 'alert' && event.type !== 'alert_ack') {
                return;
            }
            if (locationId && event.location_id && event.location_id !== locationId) {
                return;
            }

            queryClient.setQueriesData<Sighting[]>(
                { queryKey: ['sightings', 'feed'] },
                (prev = []) => {
                    if (event.type === 'alert_ack' && event.sighting_id) {
                        return prev.map((s) =>
                            s.id === event.sighting_id
                                ? {
                                      ...s,
                                      acknowledged_at: event.acknowledged_at ?? s.acknowledged_at ?? null,
                                      acknowledged_by: event.acknowledged_by ?? s.acknowledged_by ?? null,
                                  }
                                : s
                        );
                    }
                    if (
                        event.type === 'alert' &&
                        event.sighting_id &&
                        event.plate_number &&
                        event.location_id &&
                        event.timestamp
                    ) {
                        const incomingSighting: Sighting = {
                            id: event.sighting_id,
                            plate_number: event.plate_number,
                            location_id: event.location_id,
                            timestamp: event.timestamp,
                            created_at: event.timestamp,
                            is_hot: true,
                            hotlist_category: event.category ?? 'info',
                            acknowledged_at: event.acknowledged_at ?? null,
                            acknowledged_by: event.acknowledged_by ?? null,
                        };
                        return [incomingSighting, ...prev.filter((s) => s.id !== event.sighting_id)].slice(0, 25);
                    }
                    return prev;
                }
            );

            if (event.type === 'alert') {
                queryClient.invalidateQueries({ queryKey: ['sightingStats'] });
                if (soundEnabled && event.severity === 'critical') {
                    playCriticalChime();
                }
                if (
                    notifyEnabled &&
                    typeof Notification !== 'undefined' &&
                    Notification.permission === 'granted' &&
                    event.plate_number
                ) {
                    new Notification(`Plate-Watch Alert: ${event.plate_number}`, {
                        body: `${(event.category || 'ALERT').toUpperCase()} at ${event.location_id || 'Unknown'}`,
                    });
                }
            }
        },
        [locationId, notifyEnabled, queryClient, soundEnabled]
    );

    const { status: wsStatus } = useAlertStream({
        enabled: true,
        onEvent: handleWsEvent,
    });

    const { data: sightings } = useQuery({
        queryKey: ['sightings', 'feed', startDate, endDate, locationId],
        queryFn: () => {
            const range = toUtcDateRange(startDate, endDate);
            return getSightings({
                ...range,
                locationId: locationId || undefined,
                limit: 25,
            });
        },
        refetchInterval: wsStatus === 'connected' ? false : 60000,
    });

    const alerts = useMemo(
        () => (sightings ?? []).slice(0, 25).map(mapSightingToFeedItem),
        [sightings]
    );

    const ackMutation = useMutation({
        mutationFn: acknowledgeSightingAlert,
        onSuccess: (updated) => {
            queryClient.setQueriesData<Sighting[]>(
                { queryKey: ['sightings', 'feed'] },
                (prev = []) => prev.map((s) => (s.id === updated.id ? updated : s))
            );
            showToast(`Alert acknowledged for ${updated.plate_number}`, 'success');
        },
    });

    const statusMeta = statusPillProps(wsStatus);

    return (
        <div className="w-full h-full bg-surface/90 backdrop-blur-md border border-structure rounded-lg overflow-hidden flex flex-col font-sans">
            {/* Header */}
            <div className="bg-void/50 p-3 border-b border-structure flex justify-between items-center gap-2 flex-wrap">
                <h3 className="text-neon-cyan font-bold tracking-widest uppercase text-sm">
                    <span className="mr-2">///</span>Alert Log
                </h3>
                <div className="flex items-center gap-3">
                    <button
                        type="button"
                        onClick={toggleSound}
                        className="text-xs px-2 py-0.5 rounded border border-structure text-cool-grey hover:border-neon-cyan"
                    >
                        {soundEnabled ? 'Sound: ON' : 'Sound: MUTE'}
                    </button>
                    <button
                        type="button"
                        onClick={toggleNotifications}
                        className="text-xs px-2 py-0.5 rounded border border-structure text-cool-grey hover:border-neon-cyan"
                    >
                        {notifyEnabled ? 'Push: ON' : 'Push: OFF'}
                    </button>
                    <div className="flex items-center gap-1.5">
                        <span className={`w-2 h-2 rounded-full ${statusMeta.dotClass}`}></span>
                        <span className={`text-xs font-mono ${statusMeta.textClass}`}>{statusMeta.label}</span>
                    </div>
                </div>
            </div>

            {/* Filters */}
            <div className="bg-void/30 p-2 border-b border-structure flex gap-2 flex-wrap">
                <select
                    value={locationId}
                    onChange={(e) => setLocationId(e.target.value)}
                    className="bg-void border border-structure text-cool-grey text-xs rounded p-1 outline-none focus:border-neon-cyan flex-1 min-w-[120px]"
                >
                    <option value="">All Locations</option>
                    {Object.entries(ENTRANCES).map(([key, { label }]) => (
                        <option key={key} value={key}>{label}</option>
                    ))}
                </select>
                <input
                    type="date"
                    value={startDate}
                    onChange={(e) => setStartDate(e.target.value)}
                    className="bg-void border border-structure text-cool-grey text-xs rounded p-1 outline-none focus:border-neon-cyan"
                    placeholder="Start Date"
                />
                <input
                    type="date"
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                    className="bg-void border border-structure text-cool-grey text-xs rounded p-1 outline-none focus:border-neon-cyan"
                    placeholder="End Date"
                />
            </div>

            {/* Feed List */}
            <div className="flex-1 overflow-y-auto p-2 space-y-2 scrollbar-hide">
                {alerts.map((alert) => {
                    const alertColor = getCategoryColor(alert.message);
                    const isHot = alert.message !== 'LOGGED';
                    return (
                        <div
                            key={alert.id}
                            style={{ '--pulse-color': alertColor } as React.CSSProperties}
                            className={`
                                relative flex items-center p-2 rounded bg-void/40 transition-all duration-300
                                ${(alert.severity === 'critical' || alert.severity === 'warning') && !alert.acknowledgedAt ? 'animate-[pulse-dynamic_2s_infinite]' : ''}
                                hover:bg-surface hover:shadow-glow hover:translate-x-1
                            `}
                        >
                            {/* Colored Border Strip */}
                            <div
                                className="absolute left-0 top-0 bottom-0 w-1 rounded-l"
                                style={{ backgroundColor: alertColor }}
                            />

                            {/* Severity Indicator Icon */}
                            <div className="mr-3 ml-2">
                                {alert.severity === 'critical' && <span className="text-lg" style={{ color: alertColor }}>⚠</span>}
                                {alert.severity === 'warning' && <span className="text-lg" style={{ color: alertColor }}>!</span>}
                                {alert.severity === 'safe' && <span className="text-lg" style={{ color: alertColor }}>✓</span>}
                            </div>

                            {/* Content */}
                            <div className="flex-1 grid grid-cols-12 gap-2 items-center">
                                {/* Plate */}
                                <div className="col-span-3">
                                    <div className="bg-black text-white font-mono font-bold px-2 py-0.5 rounded text-center text-sm border border-gray-700">
                                        {alert.plate}
                                    </div>
                                </div>

                                {/* Message + Ack */}
                                <div className="col-span-5 flex items-center gap-2 flex-wrap">
                                    <span
                                        className="text-sm font-bold tracking-wide"
                                        style={{ color: alertColor }}
                                    >
                                        {alert.message}
                                    </span>
                                    {alert.acknowledgedAt ? (
                                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-emerald-950/60 border border-emerald-600/50 text-emerald-300">
                                            ACK: {alert.acknowledgedBy || 'operator'}
                                        </span>
                                    ) : (
                                        canAck &&
                                        isHot && (
                                            <button
                                                type="button"
                                                disabled={ackMutation.isPending}
                                                onClick={() => ackMutation.mutate(alert.id)}
                                                className="text-[10px] font-mono px-1.5 py-0.5 rounded border border-neon-cyan/60 text-neon-cyan hover:bg-neon-cyan/10"
                                            >
                                                Acknowledge
                                            </button>
                                        )
                                    )}
                                </div>

                                {/* Meta */}
                                <div className="col-span-4 text-right flex flex-col">
                                    <span className="text-xs text-neon-cyan font-mono">{alert.camera}</span>
                                    <span className="text-[10px] text-cool-grey font-mono opacity-70">{alert.timestamp}</span>
                                </div>
                            </div>
                        </div>
                    );
                })}
                {alerts.length === 0 && (
                    <div className="text-center text-cool-grey text-xs py-6 opacity-70">
                        Waiting for incoming sightings and hotlist alerts...
                    </div>
                )}
            </div>
        </div>
    );
};

export default AlertFeed;
