import axios, { type AxiosRequestConfig } from 'axios';
import type { Sighting } from '../types/sighting';
import { formatApiError } from '../utils/errorFormat';

export { formatApiError };

export const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1';
export const FALLBACK_API_KEY = import.meta.env.VITE_API_KEY || 'dev-api-key-123';

const ACCESS_TOKEN_KEY = 'pw_access_token';
const REFRESH_TOKEN_KEY = 'pw_refresh_token';

export const getStoredAccessToken = (): string | null =>
    typeof localStorage !== 'undefined' ? localStorage.getItem(ACCESS_TOKEN_KEY) : null;

export const getStoredRefreshToken = (): string | null =>
    typeof localStorage !== 'undefined' ? localStorage.getItem(REFRESH_TOKEN_KEY) : null;

export const setAuthTokens = (accessToken: string, refreshToken: string): void => {
    if (typeof localStorage === 'undefined') return;
    localStorage.setItem(ACCESS_TOKEN_KEY, accessToken);
    localStorage.setItem(REFRESH_TOKEN_KEY, refreshToken);
};

export const clearAuthTokens = (): void => {
    if (typeof localStorage === 'undefined') return;
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
};

let authExpiredHandler: (() => void) | null = null;
export const setAuthExpiredHandler = (handler: (() => void) | null): void => {
    authExpiredHandler = handler;
};

export const api = axios.create({
    baseURL: API_URL,
});

api.interceptors.request.use((config) => {
    const token = getStoredAccessToken();
    config.headers = config.headers ?? {};
    if (token) {
        config.headers.Authorization = `Bearer ${token}`;
        delete config.headers['x-api-key'];
    } else if (FALLBACK_API_KEY) {
        config.headers['x-api-key'] = FALLBACK_API_KEY;
    }
    return config;
});

let refreshPromise: Promise<string | null> | null = null;

async function attemptTokenRefresh(): Promise<string | null> {
    const refreshToken = getStoredRefreshToken();
    if (!refreshToken) return null;
    if (!refreshPromise) {
        refreshPromise = axios
            .post<TokenResponse>(`${API_URL}/auth/refresh`, { refresh_token: refreshToken })
            .then((res) => {
                setAuthTokens(res.data.access_token, res.data.refresh_token);
                return res.data.access_token;
            })
            .catch(() => {
                clearAuthTokens();
                return null;
            })
            .finally(() => {
                refreshPromise = null;
            });
    }
    return refreshPromise;
}

export const setupInterceptors = (
    showToast: (msg: string, type: 'error' | 'success' | 'info' | 'warning') => void
): (() => void) => {
    const interceptorId = api.interceptors.response.use(
        (response) => response,
        async (error) => {
            const originalConfig = (error?.config ?? {}) as AxiosRequestConfig & { _retry?: boolean };
            const status = error?.response?.status;
            const reqUrl = String(originalConfig?.url || '');

            if (
                status === 401 &&
                !originalConfig._retry &&
                !reqUrl.includes('/auth/login') &&
                !reqUrl.includes('/auth/refresh') &&
                getStoredRefreshToken()
            ) {
                originalConfig._retry = true;
                const nextAccess = await attemptTokenRefresh();
                if (nextAccess) {
                    originalConfig.headers = {
                        ...(originalConfig.headers ?? {}),
                        Authorization: `Bearer ${nextAccess}`,
                    };
                    return api.request(originalConfig);
                }
                authExpiredHandler?.();
            } else if (status === 401 && !reqUrl.includes('/auth/login')) {
                clearAuthTokens();
                authExpiredHandler?.();
            }

            if (status !== 401 || reqUrl.includes('/auth/login')) {
                showToast(formatApiError(error), 'error');
            }
            return Promise.reject(error);
        }
    );

    return () => {
        api.interceptors.response.eject(interceptorId);
    };
};

export type RoleType = 'admin' | 'operator' | 'viewer';

export interface AuthUser {
    id: string;
    username: string;
    email?: string | null;
    role: RoleType;
    is_active: boolean;
    created_at: string;
}

export interface TokenResponse {
    access_token: string;
    refresh_token: string;
    token_type: string;
    user: AuthUser;
}

export const loginUser = async (username: string, password: string): Promise<TokenResponse> => {
    const response = await api.post<TokenResponse>('/auth/login', { username, password });
    setAuthTokens(response.data.access_token, response.data.refresh_token);
    return response.data;
};

export const getCurrentUser = async (): Promise<AuthUser> => {
    const response = await api.get<AuthUser>('/auth/me');
    return response.data;
};

export const getUsers = async (): Promise<AuthUser[]> => {
    const response = await api.get<AuthUser[]>('/auth/users');
    return response.data;
};

export const createUser = async (payload: {
    username: string;
    password: string;
    role: RoleType;
    email?: string;
}): Promise<AuthUser> => {
    const response = await api.post<AuthUser>('/auth/users', payload);
    return response.data;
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

export const acknowledgeSightingAlert = async (sightingId: string): Promise<Sighting> => {
    const response = await api.post<Sighting>(`/sightings/${sightingId}/ack`);
    return response.data;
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
