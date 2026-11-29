import axios from 'axios';
import type { Sighting } from '../types/sighting';
import { formatApiError } from '../utils/errorFormat';

export { formatApiError };

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';
const API_KEY = import.meta.env.VITE_API_KEY || 'dev-api-key-123';

export const api = axios.create({
    baseURL: API_URL,
    headers: {
        'x-api-key': API_KEY
    }
});

export const setupInterceptors = (
    showToast: (msg: string, type: 'error' | 'success' | 'info' | 'warning') => void
): (() => void) => {
    const interceptorId = api.interceptors.response.use(
        (response) => response,
        (error) => {
            showToast(formatApiError(error), 'error');
            return Promise.reject(error);
        }
    );

    return () => {
        api.interceptors.response.eject(interceptorId);
    };
};

export interface SightingsQueryParams {
    plateNumber?: string;
    locationId?: string;
    startDate?: string;
    endDate?: string;
    hotlistCategory?: string;
    skip?: number;
    limit?: number;
}

export interface SightingsPage {
    items: Sighting[];
    total: number;
}

export const getSightings = async (params?: SightingsQueryParams): Promise<Sighting[]> => {
    const response = await api.get<Sighting[]>('/sightings/', {
        params,
    });
    return response.data;
};

export const getSightingsPage = async (params?: SightingsQueryParams): Promise<SightingsPage> => {
    const response = await api.get<Sighting[]>('/sightings/', {
        params,
    });
    const rawTotal = response.headers['x-total-count'];
    const parsedTotal = rawTotal !== undefined ? Number.parseInt(String(rawTotal), 10) : NaN;
    return {
        items: response.data,
        total: Number.isFinite(parsedTotal) ? parsedTotal : response.data.length,
    };
};

export interface SightingStats {
    total_sightings: number;
    total_alerts: number;
    alerts_by_category: Record<string, number>;
}

export const getSightingStats = async (): Promise<SightingStats> => {
    const response = await api.get<SightingStats>('/sightings/stats');
    return response.data;
};

export interface Hotlist {
    id: string;
    plate_number: string;
    description: string;
    category: string;
    created_at: string;
}

export const getHotlists = async (): Promise<Hotlist[]> => {
    const response = await api.get<Hotlist[]>('/hotlists/');
    return response.data;
};

export const createHotlist = async (data: { plate_number: string; description: string; category: string }): Promise<Hotlist> => {
    const response = await api.post<Hotlist>('/hotlists/', data);
    return response.data;
};

export const deleteHotlist = async (id: string): Promise<void> => {
    await api.delete(`/hotlists/${id}`);
};

export interface Device {
    id: string;
    location_id: string;
    is_active: boolean;
    api_key_id: string;
    last_seen: string | null;
    created_at: string;
}

export interface DeviceCreateResponse extends Device {
    api_key: string;
}

export const getDevices = async (): Promise<Device[]> => {
    const response = await api.get<Device[]>('/devices/');
    return response.data;
};

export const createDevice = async (data: { location_id: string; is_active?: boolean }): Promise<DeviceCreateResponse> => {
    const response = await api.post<DeviceCreateResponse>('/devices/', data);
    return response.data;
};

export const updateDevice = async (id: string, data: { is_active: boolean }): Promise<Device> => {
    const response = await api.patch<Device>(`/devices/${id}`, data);
    return response.data;
};

export const deleteDevice = async (id: string): Promise<void> => {
    await api.delete(`/devices/${id}`);
};

export interface ConvoyGroup {
    leader_sighting: Sighting;
    followers: Sighting[];
}

export const getConvoyAnalysis = async (plateNumber: string, timeWindowSeconds: number = 5): Promise<ConvoyGroup[]> => {
    const response = await api.get<ConvoyGroup[]>('/analytics/convoy', {
        params: { plate_number: plateNumber, time_window_seconds: timeWindowSeconds }
    });
    return response.data;
};

export interface ODMatrixEntry {
    origin: string;
    destination: string;
    count: number;
}

export const getODMatrix = async (startDate?: string, endDate?: string): Promise<ODMatrixEntry[]> => {
    const response = await api.get<ODMatrixEntry[]>('/analytics/od-matrix', {
        params: { start_date: startDate, end_date: endDate }
    });
    return response.data;
};
