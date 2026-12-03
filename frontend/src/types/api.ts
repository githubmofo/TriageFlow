export type RiskTier = "HIGH" | "MEDIUM" | "LOW";
export type ViewMode = "business" | "technical";
export type ActionCode =
  | "PRIORITY_PACKED"
  | "COURIER_UPGRADED"
  | "CUSTOMER_NOTIFIED"
  | "NO_INTERVENTION_NEEDED";

export interface HealthResponse {
  status: string;
}

export interface ReasonItem {
  feature: string;
  label: string;
  shap_impact: number;
  feature_value: number;
}

export interface OrderScoreRequest {
  order_id: string;
  order_purchase_timestamp: string;
  order_estimated_delivery_date: string;
  item_count?: number;
  total_price: number;
  total_freight: number;
  total_weight_g?: number | null;
  total_volume_cm3?: number | null;
  seller_id: string;
  primary_category?: string | null;
  customer_state: string;
  seller_state: string;
  cust_lat?: number | null;
  cust_lng?: number | null;
  seller_lat?: number | null;
  seller_lng?: number | null;
  distance_km?: number | null;
  [extra: string]: unknown;
}

export interface OrderScoreResponse {
  order_id: string;
  risk_score: number;
  risk_pct: string;
  risk_tier: RiskTier | string;
  action_code: string;
  action_label: string;
  expected_loss_inr: number;
  expected_net_savings_inr: number;
  reasons: ReasonItem[];
  persisted: boolean;
}

export interface BatchAuditResponse {
  total_orders: number;
  high_risk_count: number;
  medium_risk_count: number;
  low_risk_count: number;
  total_expected_savings_inr: number;
  orders: OrderScoreResponse[];
}

export interface TriageQueueItem {
  order_id: string;
  scored_at: string;
  seller_id: string;
  seller_state: string;
  customer_state: string;
  primary_category: string | null;
  distance_km: number | null;
  promised_sla_days: number | null;
  order_value_inr: number;
  risk_score: number;
  risk_tier: RiskTier | string;
  action_code: string;
  action_label: string;
  expected_loss_inr: number;
  expected_net_savings_inr: number;
  reasons: ReasonItem[];
  status: string;
  last_action_taken?: ActionCode | string | null;
  last_action_by?: string | null;
  last_action_notes?: string | null;
  last_action_at?: string | null;
}

export interface TriageQueueResponse {
  total_items: number;
  items: TriageQueueItem[];
}

export interface LogActionRequest {
  order_id: string;
  action_taken: ActionCode | string;
  operator_name: string;
  notes?: string | null;
}

export interface DemoResetSeedResponse {
  status: string;
  seeded_count: number;
  high_risk_count: number;
  medium_risk_count: number;
}

export interface LogActionResponse {
  action_id: number;
  order_id: string;
  action_taken: string;
  operator_name: string;
  notes: string | null;
  order_status: string;
  created_at: string;
}

export interface ModelMetricBlock {
  pr_auc?: number;
  roc_auc?: number;
  brier_score?: number;
  base_late_rate?: number;
  recall_at_k?: number;
  precision_at_k?: number;
  lift_at_k?: number;
  inr_impact_cost_optimal?: {
    high_risk_orders?: number;
    medium_risk_orders?: number;
    gross_loss_prevented_inr?: number;
    total_intervention_cost_inr?: number;
    net_savings_inr?: number;
    roi_multiple?: number;
  };
}

export interface ModelCard {
  model_name?: string;
  trained_at_utc?: string;
  n_features?: number;
  thresholds?: {
    high_risk_threshold?: number;
    medium_risk_threshold?: number;
    cost_optimal_threshold?: number;
  };
  business_inr?: {
    avg_return_cancellation_loss?: number;
    express_courier_upgrade_cost?: number;
    proactive_nudge_cost?: number;
    default_daily_review_capacity_pct?: number;
  };
  calibration?: {
    method?: string;
    val_brier_raw?: number;
    val_brier_calibrated?: number;
  };
  validation_metrics?: {
    logistic_baseline?: ModelMetricBlock;
    calibrated_lightgbm?: ModelMetricBlock;
  };
  test_metrics?: {
    logistic_baseline?: ModelMetricBlock;
    calibrated_lightgbm?: ModelMetricBlock;
  };
  regime_drift_note?: string;
}

export interface DashboardSummaryResponse {
  total_scored_orders: number;
  high_risk_count: number;
  medium_risk_count: number;
  low_risk_count: number;
  pending_review_count: number;
  actioned_count: number;
  action_completion_rate: number;
  total_expected_loss_inr: number;
  total_expected_net_savings_inr: number;
  model_card: ModelCard;
}

export interface SellerScorecardRow {
  seller_id: string;
  seller_state?: string;
  orders: number;
  late_orders: number;
  late_rate: number;
  estimated_loss_inr: number;
}

export interface CorridorScorecardRow {
  corridor: string;
  orders: number;
  late_orders: number;
  late_rate: number;
  estimated_loss_inr: number;
}

export interface ScorecardsResponse {
  global_late_rate: number;
  top_risky_sellers: SellerScorecardRow[];
  top_risky_corridors: CorridorScorecardRow[];
}

export interface PolicySimulationRequest {
  distance_cutoff_km: number;
  weight_cutoff_g: number;
  express_upgrade_cost_inr: number;
  avg_late_loss_inr: number;
}

export interface PolicySimulationResponse {
  holdout_orders: number;
  holdout_late_orders: number;
  baseline_holdout_loss_inr: number;
  orders_impacted: number;
  true_late_captured: number;
  late_deliveries_prevented: number;
  added_freight_spend_inr: number;
  gross_loss_prevented_inr: number;
  net_inr_savings: number;
}

export type TelemetryEventName =
  | "page_view"
  | "demo_seeded"
  | "order_scored"
  | "manifest_audited"
  | "action_logged"
  | "simulation_run"
  | "not_found_hit";

export interface TelemetryEventRequest {
  event_name: TelemetryEventName;
  page_path: string;
  session_id: string;
  metadata?: Record<string, string | number | boolean>;
}

export interface TelemetryFunnelResponse {
  total_events: number;
  unique_sessions: number;
  counts_by_event: Record<string, number>;
  top_pages: Array<{ path: string; views: number }>;
  conversion_rate_pct: number;
}
