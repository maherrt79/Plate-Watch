import test from 'node:test';
import assert from 'node:assert/strict';
import { formatApiError } from '../src/utils/errorFormat.ts';
import { filterRecentAlerts, toUtcDateRange } from '../src/utils/alertFilters.ts';
import { getCategoryStyle } from '../src/utils/hotlistColors.ts';
import type { Sighting } from '../src/types/sighting.ts';

test('formatApiError handles string, 422 array, object, Error, and unknown', () => {
    assert.equal(formatApiError({ response: { data: { detail: 'Plate already exists' } } }), 'Plate already exists');
    assert.equal(
        formatApiError({
            response: {
                data: {
                    detail: [{ msg: 'Field required' }, { msg: 'Invalid timestamp' }],
                },
            },
        }),
        'Field required; Invalid timestamp'
    );
    assert.equal(
        formatApiError({ response: { data: { detail: { code: 'ERR_AUTH' } } } }),
        '{"code":"ERR_AUTH"}'
    );
    assert.equal(formatApiError(new Error('Network down')), 'Network down');
    assert.equal(formatApiError(null), 'An unexpected error occurred');
});

test('filterRecentAlerts handles All, All Alerts, category, plate filter, sort, and limit', () => {
    const sightings: Sighting[] = [
        {
            id: '1',
            plate_number: 'ABC-123',
            timestamp: '2026-01-01T10:00:00Z',
            location_id: 'JABLEH_NORTH',
            is_hot: true,
            hotlist_category: 'danger',
            created_at: '2026-01-01T10:00:00Z',
        },
        {
            id: '2',
            plate_number: 'XYZ-789',
            timestamp: '2026-01-01T12:00:00Z',
            location_id: 'JABLEH_SOUTH',
            is_hot: true,
            hotlist_category: 'banned',
            created_at: '2026-01-01T12:00:00Z',
        },
        {
            id: '3',
            plate_number: 'SAFE-01',
            timestamp: '2026-01-01T13:00:00Z',
            location_id: 'JABLEH_CENTER',
            is_hot: false,
            created_at: '2026-01-01T13:00:00Z',
        },
    ];

    const allAlerts = filterRecentAlerts(sightings, '', 'All Alerts');
    assert.deepEqual(
        allAlerts.map((s) => s.id),
        ['2', '1']
    );

    const allWithFilter = filterRecentAlerts(sightings, 'abc', 'All');
    assert.deepEqual(
        allWithFilter.map((s) => s.id),
        ['1']
    );

    const bannedOnly = filterRecentAlerts(sightings, '', 'banned');
    assert.deepEqual(
        bannedOnly.map((s) => s.id),
        ['2']
    );

    const limited = filterRecentAlerts(sightings, '', 'All', 1);
    assert.deepEqual(
        limited.map((s) => s.id),
        ['2']
    );
});

test('toUtcDateRange converts YYYY-MM-DD dates into full-day UTC ISO boundaries', () => {
    assert.deepEqual(toUtcDateRange('', ''), { startDate: undefined, endDate: undefined });

    const full = toUtcDateRange('2026-05-10', '2026-05-10');
    assert.ok(full.startDate);
    assert.ok(full.endDate);
    const diffMs = new Date(full.endDate).getTime() - new Date(full.startDate).getTime();
    assert.equal(diffMs, 86_399_999);

    const startOnly = toUtcDateRange('2026-05-10', '');
    assert.ok(startOnly.startDate);
    assert.equal(startOnly.endDate, undefined);
});

test('getCategoryStyle maps known categories case-insensitively and falls back to default', () => {
    assert.equal(getCategoryStyle('danger').color, 'error');
    assert.equal(getCategoryStyle('BANNED').color, 'warning');
    assert.equal(getCategoryStyle('info').color, 'info');
    assert.equal(getCategoryStyle('other').label, 'Unknown');
    assert.equal(getCategoryStyle(undefined).label, 'Unknown');
});
