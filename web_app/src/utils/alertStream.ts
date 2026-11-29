export interface AlertEventPayload {
    type: 'connected' | 'alert' | 'alert_ack';
    sighting_id?: string;
    plate_number?: string;
    location_id?: string;
    category?: string | null;
    severity?: 'critical' | 'warning' | 'info';
    timestamp?: string;
    acknowledged_at?: string | null;
    acknowledged_by?: string | null;
}

export interface FeedAlertItem {
    id: string;
    plate: string;
    timestamp: string;
    severity: 'critical' | 'warning' | 'safe';
    camera: string;
    message: string;
    acknowledgedAt?: string | null;
    acknowledgedBy?: string | null;
}

export function buildAlertWsUrl(
    apiBaseUrl: string,
    token: string | null,
    apiKey: string | null
): string {
    const parsed = new URL(apiBaseUrl);
    const wsProtocol = parsed.protocol === 'https:' ? 'wss:' : 'ws:';
    const base = `${wsProtocol}//${parsed.host}/ws/alerts`;
    const params = new URLSearchParams();
    if (token) {
        params.set('token', token);
    } else if (apiKey) {
        params.set('api_key', apiKey);
    }
    const qs = params.toString();
    return qs ? `${base}?${qs}` : base;
}

export function mapAlertEventToFeedItem(
    event: AlertEventPayload,
    formatTime: (iso: string) => string = (iso) =>
        new Date(iso).toLocaleTimeString('en-US', { hour12: false })
): FeedAlertItem | null {
    if (!event.sighting_id || !event.plate_number || !event.location_id || !event.timestamp) {
        return null;
    }

    let severity: FeedAlertItem['severity'] = 'safe';
    if (event.severity === 'critical') {
        severity = 'critical';
    } else if (event.severity === 'warning') {
        severity = 'warning';
    }

    return {
        id: event.sighting_id,
        plate: event.plate_number,
        timestamp: formatTime(event.timestamp),
        severity,
        camera: event.location_id,
        message: event.category ? event.category.toUpperCase() : 'ALERT',
        acknowledgedAt: event.acknowledged_at ?? null,
        acknowledgedBy: event.acknowledged_by ?? null,
    };
}

export function mergeLiveAlerts(
    existing: FeedAlertItem[],
    incoming: AlertEventPayload,
    maxItems = 25,
    formatTime?: (iso: string) => string
): FeedAlertItem[] {
    if (incoming.type === 'alert_ack' && incoming.sighting_id) {
        return existing.map((item) =>
            item.id === incoming.sighting_id
                ? {
                      ...item,
                      acknowledgedAt: incoming.acknowledged_at ?? item.acknowledgedAt ?? null,
                      acknowledgedBy: incoming.acknowledged_by ?? item.acknowledgedBy ?? null,
                  }
                : item
        );
    }

    if (incoming.type !== 'alert') {
        return existing;
    }

    const mapped = mapAlertEventToFeedItem(incoming, formatTime);
    if (!mapped) {
        return existing;
    }

    const deduped = existing.filter((item) => item.id !== mapped.id);
    return [mapped, ...deduped].slice(0, maxItems);
}
