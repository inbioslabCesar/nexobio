const EQUIPMENT_NAMES: Record<string, string> = {
  'hemax53-ha5000': 'Hemax 53',
  hemax53: 'Hemax 53',
  'genrui-kt40': 'Genrui KT-40',
}

const TEST_NAMES: Record<string, string> = {
  WBC: 'Glóbulos blancos',
  'NEU%': 'Neutrófilos %',
  'LYM%': 'Linfocitos %',
  'MON%': 'Monocitos %',
  'EOS%': 'Eosinófilos %',
  'BASO%': 'Basófilos %',
  'NEU#': 'Neutrófilos (absoluto)',
  'LYM#': 'Linfocitos (absoluto)',
  'MON#': 'Monocitos (absoluto)',
  'EOS#': 'Eosinófilos (absoluto)',
  'BASO#': 'Basófilos (absoluto)',
  RBC: 'Glóbulos rojos',
  HGB: 'Hemoglobina',
  HCT: 'Hematocrito',
  MCV: 'Volumen corpuscular medio',
  MCH: 'Hemoglobina corpuscular media',
  MCHC: 'Concentración de hemoglobina corpuscular media',
  RDW_CV: 'Ancho de distribución eritrocitaria (CV)',
  RDW_SD: 'Ancho de distribución eritrocitaria (SD)',
  PLT: 'Plaquetas',
  MPV: 'Volumen plaquetario medio',
  PDW: 'Ancho de distribución plaquetaria',
  PCT: 'Plaquetocrito',
  P_LCR: 'Plaquetas grandes %',
  P_LCC: 'Plaquetas grandes (absoluto)',
  'ALY%': 'Linfocitos atípicos %',
  'ALY#': 'Linfocitos atípicos (absoluto)',
  'IG%': 'Granulocitos inmaduros %',
  'IG#': 'Granulocitos inmaduros (absoluto)',
  'MID%': 'Células intermedias %',
  'MID#': 'Células intermedias (absoluto)',
  'GRAN%': 'Granulocitos %',
  'GRAN#': 'Granulocitos (absoluto)',
  PDW_CV: 'Ancho de distribución plaquetaria (CV)',
  PDW_SD: 'Ancho de distribución plaquetaria (SD)',
}

export function equipmentName(profileId: string): string {
  return EQUIPMENT_NAMES[profileId] ?? profileId
}

export function testName(code: string, fallback: string): string {
  const name = TEST_NAMES[code]
  return name ? `${name} (${code})` : fallback || code
}

export function formatDateTime(value: string): string {
  const date = new Date(value)
  const time = date.toLocaleTimeString('es', { hour: '2-digit', minute: '2-digit' })
  return date.toDateString() === new Date().toDateString()
    ? time
    : `${date.toLocaleDateString('es', { day: '2-digit', month: '2-digit' })} ${time}`
}

export function timeAgo(value: string): string {
  const minutes = Math.max(0, Math.round((Date.now() - new Date(value).getTime()) / 60000))
  if (minutes < 1) return 'hace un momento'
  if (minutes < 60) return `hace ${minutes} min`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `hace ${hours} h`
  return `hace ${Math.round(hours / 24)} días`
}

export const DELIVERY_LABELS = {
  sent: '✔ Enviado',
  waiting: '⏳ En espera',
  failed: '✖ No se pudo enviar',
  none: '—',
} as const
