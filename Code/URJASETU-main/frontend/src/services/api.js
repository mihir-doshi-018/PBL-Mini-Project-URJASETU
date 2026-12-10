/**
 * API Service for UrjaSetu Load Shedding Optimization Backend
 */

const BASE_URL = '/api';

async function handleResponse(response) {
  if (!response.ok) {
    let errorDetail = 'API Request failed';
    try {
      const errorData = await response.json();
      errorDetail = errorData.detail || errorData.message || JSON.stringify(errorData);
    } catch {
      errorDetail = `HTTP ${response.status}: ${response.statusText}`;
    }
    throw new Error(errorDetail);
  }
  return response.json();
}

export const api = {
  // Feeders & Villages
  async getTalukas() {
    const res = await fetch(`${BASE_URL}/talukas`);
    return handleResponse(res);
  },

  async getFeeders(taluka = null) {
    const q = taluka && taluka !== 'ALL' ? `?taluka=${encodeURIComponent(taluka)}` : '';
    const res = await fetch(`${BASE_URL}/feeders${q}`);
    return handleResponse(res);
  },

  async getVillages(taluka = null) {
    const q = taluka && taluka !== 'ALL' ? `?taluka=${encodeURIComponent(taluka)}` : '';
    const res = await fetch(`${BASE_URL}/villages${q}`);
    return handleResponse(res);
  },

  async updateFeederStatus(feederId, status) {
    const res = await fetch(`${BASE_URL}/feeders/${feederId}/status?status=${status}`, {
      method: 'PATCH',
    });
    return handleResponse(res);
  },

  // Supply & Readings
  async getSupplySummary(taluka = null) {
    const q = taluka && taluka !== 'ALL' ? `?taluka=${encodeURIComponent(taluka)}` : '';
    const res = await fetch(`${BASE_URL}/supply/summary${q}`);
    return handleResponse(res);
  },

  async setScenario(scenarioType) {
    const res = await fetch(`${BASE_URL}/simulator/scenario`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ scenario_type: scenarioType }),
    });
    return handleResponse(res);
  },

  async recordSupplyReading(data) {
    const res = await fetch(`${BASE_URL}/readings`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return handleResponse(res);
  },

  // Optimization
  async runOptimization(payload) {
    const res = await fetch(`${BASE_URL}/optimization/run`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse(res);
  },

  async compareOptimization(payload) {
    const res = await fetch(`${BASE_URL}/optimization/compare`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    return handleResponse(res);
  },

  async getOptimizationResult(resultId) {
    const res = await fetch(`${BASE_URL}/optimization/${resultId}`);
    return handleResponse(res);
  },

  async approveAllocation(resultId, data) {
    const res = await fetch(`${BASE_URL}/allocations/${resultId}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return handleResponse(res);
  },

  async overrideAllocation(resultId, data) {
    const res = await fetch(`${BASE_URL}/allocations/${resultId}/override`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });
    return handleResponse(res);
  },

  // History & Audit
  async getOutages(limit = 100, feederId = null) {
    let url = `${BASE_URL}/history/outages?limit=${limit}`;
    if (feederId) url += `&feeder_id=${feederId}`;
    const res = await fetch(url);
    return handleResponse(res);
  },

  async getAllocationsHistory(limit = 20) {
    const res = await fetch(`${BASE_URL}/history/allocations?limit=${limit}`);
    return handleResponse(res);
  },

  async getAuditTrail(limit = 50) {
    const res = await fetch(`${BASE_URL}/history/audit?limit=${limit}`);
    return handleResponse(res);
  },
};
