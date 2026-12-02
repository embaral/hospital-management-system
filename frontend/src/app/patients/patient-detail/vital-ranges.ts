// Normal ranges for adults at rest. Children have other normal values,
// so the vitals card shows a status only for patients 18 and older.
export interface NormalRange {
  min: number;
  max: number;
}

export const NORMAL_RANGES = {
  heart_rate: { min: 60, max: 100 },
  bp_systolic: { min: 90, max: 140 },
  temperature_c: { min: 36.1, max: 37.9 },
};

export type VitalStatus = 'in-range' | 'near-low' | 'near-high' | 'low' | 'high';

export const STATUS_LABELS: Record<VitalStatus, string> = {
  'in-range': 'In range',
  'near-low': 'Near lower limit',
  'near-high': 'Near upper limit',
  low: 'Below normal',
  high: 'Above normal',
};

// "near" = in range, but within 10% of the range from one of the limits
export function vitalStatus(value: number, range: NormalRange): VitalStatus {
  const margin = (range.max - range.min) * 0.1;
  if (value < range.min) {
    return 'low';
  }
  if (value > range.max) {
    return 'high';
  }
  if (value < range.min + margin) {
    return 'near-low';
  }
  if (value > range.max - margin) {
    return 'near-high';
  }
  return 'in-range';
}
