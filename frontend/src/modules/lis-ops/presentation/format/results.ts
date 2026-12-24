import type { LisObservation } from '@/modules/lis-ops/domain/entities/LisMessageDetail'

export type AlertLevel = 'critical' | 'high' | 'low' | 'normal' | 'unknown'

export const alertPriority: Record<AlertLevel, number> = {
  critical: 0,
  high: 1,
  low: 2,
  normal: 3,
  unknown: 4,
}

export function resolveAlertLevel(observation: LisObservation): AlertLevel {
  const flags = observation.flags
  if (flags.some((flag) => flag === 'HH' || flag === 'LL' || flag === 'AA')) return 'critical'
  if (flags.includes('H')) return 'high'
  if (flags.includes('L')) return 'low'
  if (flags.includes('A')) return 'high'
  if (flags.includes('N')) return 'normal'
  if (observation.out_of_range) return observation.out_of_range
  // Analyzers flag only what is abnormal: a number inside a numeric range is normal.
  const comparable =
    /^\s*-?\d+(\.\d+)?\s*-\s*-?\d+(\.\d+)?\s*$/.test(observation.reference_range) &&
    observation.value.trim() !== '' &&
    Number.isFinite(Number(observation.value))
  return comparable ? 'normal' : 'unknown'
}

export function isAbnormalObservation(observation: LisObservation): boolean {
  return observation.out_of_range !== null || observation.flags.some((flag) => flag !== 'N')
}

export function resolveAlertLabel(level: AlertLevel): string {
  if (level === 'critical') return 'Crítico'
  if (level === 'high') return 'Alto'
  if (level === 'low') return 'Bajo'
  if (level === 'normal') return 'Normal'
  return 'Sin dato'
}
