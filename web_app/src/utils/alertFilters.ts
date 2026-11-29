import type { Sighting } from '../types/sighting.ts';

export function filterRecentAlerts(
    sightings: Sighting[],
    plateFilter: string,
    categoryFilter: string,
    limit: number = 10
): Sighting[] {
    const normalizedFilter = plateFilter.trim().toLowerCase();
    return sightings
        .filter((s) => Boolean(s.is_hot))
        .filter((s) => !normalizedFilter || s.plate_number.toLowerCase().includes(normalizedFilter))
        .filter(
            (s) =>
                categoryFilter === 'All' ||
                categoryFilter === 'All Alerts' ||
                s.hotlist_category === categoryFilter
        )
        .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
        .slice(0, limit);
}

export function toUtcDateRange(
    startDate: string,
    endDate: string
): { startDate?: string; endDate?: string } {
    return {
        startDate: startDate ? new Date(`${startDate}T00:00:00`).toISOString() : undefined,
        endDate: endDate ? new Date(`${endDate}T23:59:59.999`).toISOString() : undefined,
    };
}
