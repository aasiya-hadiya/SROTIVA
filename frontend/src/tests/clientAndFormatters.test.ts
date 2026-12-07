import { describe, expect, it, vi } from 'vitest';
import {
  API_BASE_URL,
  ApiError,
  fetchDashboardOverview,
  proposeTransfer,
} from '../api/client';
import { NAV_ITEMS, parseRouteFromHash } from '../components/layout/navigation';
import { formatDate, formatInr, formatNumber } from '../utils/formatters';

describe('SROTIVA navigation & formatters', () => {
  it('parses all 8 sidebar hash routes and defaults to overview', () => {
    expect(NAV_ITEMS).toHaveLength(8);
    for (const item of NAV_ITEMS) {
      expect(parseRouteFromHash(`#/${item.id}`)).toBe(item.id);
    }
    expect(parseRouteFromHash('')).toBe('overview');
    expect(parseRouteFromHash('#/unknown-route')).toBe('overview');
  });

  it('formats INR currency, counts, and dates cleanly', () => {
    expect(formatInr(1250.5)).toContain('1,250.50');
    expect(formatInr('68.00')).toContain('68.00');
    expect(formatInr(null)).toBe('₹0.00');
    expect(formatNumber(1500)).toBe('1,500');
    expect(formatNumber(null)).toBe('—');
    expect(formatDate(null)).toBe('—');
  });
});

describe('SROTIVA API client', () => {
  it('targets centralized /api/v1 base URL and surfaces backend ApiError details', async () => {
    expect(API_BASE_URL).toBe('/api/v1');

    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 409,
      json: async () => ({ detail: 'Insufficient unreserved stock on source batch.' }),
    });
    vi.stubGlobal('fetch', mockFetch);

    await expect(
      proposeTransfer({
        source_facility_id: 1,
        destination_facility_id: 2,
        medicine_id: 1,
        source_batch_id: 1,
        proposed_qty: 100,
        created_by: 'Tester',
      }),
    ).rejects.toThrowError(new ApiError('Insufficient unreserved stock on source batch.', 409));

    expect(mockFetch).toHaveBeenCalledWith(
      '/api/v1/transfers/propose',
      expect.objectContaining({ method: 'POST' }),
    );
    vi.unstubAllGlobals();
  });

  it('parses Pydantic 422 validation arrays cleanly', async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 422,
      json: async () => ({
        detail: [{ loc: ['body', 'quantity'], msg: 'Input should be greater than 0' }],
      }),
    });
    vi.stubGlobal('fetch', mockFetch);

    await expect(fetchDashboardOverview()).rejects.toThrowError(
      'quantity: Input should be greater than 0',
    );
    vi.unstubAllGlobals();
  });
});
