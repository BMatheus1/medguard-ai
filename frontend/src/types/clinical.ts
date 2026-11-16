export type Page<T> = { items: T[]; total: number; offset: number; limit: number };
export type Status = "open" | "in_review" | "resolved";
export type Severity = "info" | "warning" | "critical";
export type Patient = {
  id: string; name: string; birth_date: string; sex: "female" | "male" | "other" | null;
  record_code: string; monitoring: boolean; created_at: string;
};
export type ClinicalEvent = {
  id: string; patient_id: string; analysis_id: string | null; modality: string; event_type: string;
  timestamp: string; severity: Severity; evidence: Record<string, unknown>;
  source: string; algorithm_version: string | null;
};
export type Vital = {
  id: string; timestamp: string; heart_rate: number; systolic: number; diastolic: number; spo2: number;
};
export type VitalPoint = Omit<Vital, "id" | "timestamp"> & { date: string };
export type Prescription = {
  id: string; medication: string; dose: string; frequency: string; start_date: string;
  end_date: string | null; suspended: boolean; changes: Record<string, unknown>[];
};
export type MediaFile = { id: string; patient_id: string; filename: string; mime: string; size: number; created_at: string };
export type Analysis = {
  id: string; patient_id: string; file_id: string | null; modality: "audio" | "video" | "vitals" | "prescription" | "movement";
  status: string; created_at: string; completed_at: string | null; error: string | null;
  exercise: string | null; progress: number; attempts: number;
  active_side?: "left" | "right" | null;
};
export type Alert = {
  id: string; patient_id: string; severity: Severity; status: Status; description: string;
  created_at: string; resolved_at: string | null; event: ClinicalEvent;
  notes: { text: string; timestamp: string }[];
};
export type PatientDetail = {
  patient: Patient; files: MediaFile[]; analyses: Analysis[]; events: ClinicalEvent[];
  vitals: Vital[]; prescriptions: Prescription[]; alerts: Alert[];
};
export type Summary = {
  total_patients: number; monitored_patients: number; active_alerts: number;
  completed_analyses: number; total_uploads: number; alert_distribution: Record<string, number>;
  vitals: VitalPoint[]; recent_events: ClinicalEvent[]; monitored: Patient[];
};
export type Integrations = {
  environment: string; azure_speech: string; azure_language: string; inference: string;
  max_upload_bytes: number;
};
