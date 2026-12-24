export type LisObservation = {
  code: string
  name: string
  value: string
  units: string
  reference_range: string
  flags: string[]
  out_of_range: 'high' | 'low' | null
  status: string
  is_image: boolean
  image: string
}

export type LisInstrumentResult = {
  kind: 'patient' | 'qc' | 'query'
  sample_id: string
  service: string
  observed_at: string
  patient_id: string
  patient_name: string
  patient_birth_date: string
  patient_sex: string
  observations: LisObservation[]
}

export type LisMessageDetail = {
  record_id: string
  profile_id: string
  source_peer: string
  control_id: string
  message_type: string
  trigger_event: string
  received_at: string
  payload_size: number
  payload_preview: string
  payload_truncated: boolean
  result: LisInstrumentResult | null
}
