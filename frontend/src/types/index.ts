export interface User {
  id: number
  email: string
  full_name: string
  role: string
  department: string
  created_at: string
  last_login_at?: string | null
}

export interface Transformer {
  id: number
  transformer_id: string
  district: string
  location: string
  zone_type: 'Urban' | 'Rural' | 'Semi-Urban'
  feeder_code: string
  capacity_kva: number
  install_year: number
  peak_loading_pct: number
  avg_loading_pct: number
  temperature_c: number | null
  oil_level_pct: number | null
  historical_breakdown_count: number
  preventive_maintenance_count: number
  corrective_maintenance_count: number
  last_maintenance_date: string | null
  last_fault_type: string | null
  work_notes: string | null
  risk_score: number
  risk_category: 'High' | 'Medium' | 'Low'
  score_source: string
  is_synthetic: boolean
  created_at: string
  updated_at: string
}

export interface LoadingRecord {
  id: number
  record_date: string
  month_label: string
  peak_loading_pct: number
  avg_loading_pct: number
  temperature_c: number | null
  is_synthetic: boolean
}

export interface BreakdownRecord {
  id: number
  breakdown_date: string
  fault_type: string
  severity: string
  downtime_hours: number
  cause_notes: string | null
  is_synthetic: boolean
}

export interface ContributingFactor {
  feature: string
  label: string
  value: string | number | null
  contribution: number
  direction: 'increases_risk' | 'decreases_risk' | 'neutral'
  explanation: string
}

export interface Prediction {
  id: number | null
  transformer_pk: number
  transformer_id: string
  district: string
  location: string
  capacity_kva: number
  peak_loading_pct: number
  historical_breakdown_count: number
  last_maintenance_date: string | null
  model_name: string
  model_source: string
  is_simulated: boolean
  failure_probability: number | null
  risk_score: number
  risk_category: 'High' | 'Medium' | 'Low'
  rank_position: number | null
  inspection_priority: string
  recommended_action: string
  contributing_factors: ContributingFactor[]
  predicted_at: string | null
}

export interface AlertItem {
  id: number
  alert_code: string
  transformer_pk: number
  transformer_id: string
  district: string
  location: string
  category: string
  severity: 'Critical' | 'High' | 'Medium' | 'Low'
  description: string
  recommended_action: string
  source: string
  status: 'New' | 'Acknowledged' | 'Resolved'
  generated_at: string
  acknowledged_at: string | null
  acknowledged_by: string | null
  resolved_at: string | null
  resolved_by: string | null
  is_synthetic: boolean
}

export interface Technician {
  id: number
  employee_code: string
  name: string
  district: string
  specialization: string
  phone: string
}

export interface MaintenanceItem {
  id: number
  maintenance_code: string
  transformer_pk: number
  transformer_id: string
  district: string
  location: string
  technician_id: number | null
  technician_name: string | null
  maintenance_type: string
  description: string
  priority: 'Critical' | 'High' | 'Medium' | 'Low'
  scheduled_date: string
  completed_date: string | null
  status: 'Scheduled' | 'In Progress' | 'Completed' | 'Delayed'
  inspection_results: string | null
  notes: string | null
  is_synthetic: boolean
  created_at: string
  updated_at: string
}

export interface DatasetColumnInfo {
  name: string
  dtype: string
  kind: 'numeric' | 'categorical' | 'datetime'
  missing_count: number
  missing_pct: number
  unique_count: number
  summary?: {
    min: number | null
    max: number | null
    mean: number | null
    std: number | null
    median: number | null
  }
  top_values?: Record<string, number>
}

export interface DatasetStatus {
  configured: boolean
  connected: boolean
  status: string
  message: string
  last_connected_at: string | null
  last_error: string | null
  total_parquet_files: number
  partitions: {
    '/train/': {
      file_count: number
      loaded: boolean
      loaded_at: string | null
      row_count: number
      column_count: number
    }
    '/test/': {
      file_count: number
      loaded: boolean
      loaded_at: string | null
      row_count: number
      column_count: number
    }
  }
  uploaded_datasets?: {
    id: number
    filename: string
    source_type: string
    partition: string
    row_count: number
    column_count: number
    uploaded_by: string | null
    uploaded_at: string
  }[]
}

export interface ModelEvaluation {
  id: number
  model_name: string
  algorithm: string
  model_source: string
  is_simulated: boolean
  status: string
  dataset_description: string
  split_strategy: string
  target_column: string | null
  feature_columns: string[]
  dataset_size: number
  train_size: number
  validation_size: number
  training_duration_sec: number
  precision: number | null
  recall: number | null
  f1_score: number | null
  roc_auc: number | null
  confusion_matrix: { tn: number; fp: number; fn: number; tp: number }
  ranking_metrics: Record<
    string,
    { k: number; hits: number; precision_at_k: number | null; recall_at_k: number | null }
  >
  baseline_metrics: {
    name?: string
    precision: number | null
    recall: number | null
    f1_score: number | null
    roc_auc: number | null
    ranking_metrics?: Record<
      string,
      { k: number; hits: number; precision_at_k: number | null; recall_at_k: number | null }
    >
  }
  feature_importance: { feature: string; importance: number }[]
  comparison_models: {
    model: string
    selected: boolean
    precision: number | null
    recall: number | null
    f1_score: number | null
    roc_auc: number | null
  }[]
  notes: string | null
  trained_at: string | null
}
