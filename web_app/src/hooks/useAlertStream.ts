import { useEffect, useRef, useState } from 'react';
import { API_URL, FALLBACK_API_KEY, getStoredAccessToken } from '../services/api';
import { buildAlertWsUrl, type AlertEventPayload } from '../utils/alertStream';

export type WsConnectionStatus = 'connecting' | 'connected' | 'reconnecting' | 'offline';

interface UseAlertStreamOptions {
    enabled?: boolean;
    onEvent?: (event: AlertEventPayload) => void;
}

export function useAlertStream({ enabled = true, onEvent }: UseAlertStreamOptions) {
    const [status, setStatus] = useState<WsConnectionStatus>(enabled ? 'connecting' : 'offline');
    const onEventRef = useRef(onEvent);

    useEffect(() => {
        onEventRef.current = onEvent;
    }, [onEvent]);

    useEffect(() => {
        if (!enabled || typeof WebSocket === 'undefined') {
            return;
        }

        let disposed = false;
        let socket: WebSocket | null = null;
        let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
        let keepaliveTimer: ReturnType<typeof setInterval> | null = null;
        let attempt = 0;

        const connect = () => {
            if (disposed) return;
            setStatus(attempt === 0 ? 'connecting' : 'reconnecting');

            const token = getStoredAccessToken();
            const wsUrl = buildAlertWsUrl(API_URL, token, FALLBACK_API_KEY);
            socket = new WebSocket(wsUrl);

            socket.onopen = () => {
                if (disposed) return;
                attempt = 0;
                setStatus('connected');
                keepaliveTimer = setInterval(() => {
                    if (socket && socket.readyState === WebSocket.OPEN) {
                        socket.send('ping');
                    }
                }, 25000);
            };

            socket.onmessage = (msg) => {
                if (disposed) return;
                try {
                    const parsed = JSON.parse(String(msg.data)) as AlertEventPayload;
                    onEventRef.current?.(parsed);
                } catch {
                    // Ignore malformed payloads
                }
            };

            socket.onerror = () => {
                socket?.close();
            };

            socket.onclose = () => {
                if (keepaliveTimer) {
                    clearInterval(keepaliveTimer);
                    keepaliveTimer = null;
                }
                if (disposed) return;
                attempt += 1;
                const delayMs = Math.min(1000 * 2 ** Math.min(attempt - 1, 5), 30000);
                setStatus('reconnecting');
                reconnectTimer = setTimeout(connect, delayMs);
            };
        };

        connect();

        return () => {
            disposed = true;
            if (reconnectTimer) clearTimeout(reconnectTimer);
            if (keepaliveTimer) clearInterval(keepaliveTimer);
            socket?.close();
            setStatus('offline');
        };
    }, [enabled]);

    return { status };
}
