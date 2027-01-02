export type Language = "hi" | "en";
export type CropType = "wheat" | "paddy" | "potato";
export type ConfidenceLevel = "high" | "medium" | "low";

export interface FarmerProfile {
  id: string;
  name: string;
  phone: string;
  language: Language;
  speech_speed: number;
  text_scale: number;
  is_demo: boolean;
  created_at?: string;
}

export interface AuthSessionResponse {
  farmer: FarmerProfile;
  csrf_token: string;
}

export interface Plot {
  id: string;
  farmer_id: string;
  name: string;
  district: string;
  state?: string;
  location_label?: string | null;
  lat: string | number;
  lon: string | number;
  location_accuracy?: "approximate" | "gps";
  crop: CropType;
  variety?: string | null;
  sowing_date?: string | null;
  area_ha: string | number | null;
  local_area_unit: "bigha" | "acre" | "hectare";
  local_area_value?: string | number | null;
  bigha_to_ha?: string | number | null;
  quantity_q?: string | number | null;
  irrigation_type?: string | null;
  storage_access?: string | null;
  min_acceptable_price_q?: string | number | null;
  price_later_low_q?: string | number | null;
  price_later_expected_q?: string | number | null;
  price_later_high_q?: string | number | null;
  cash_needed?: string | number | null;
  cash_by?: string | null;
  is_harvested: boolean;
  is_selected: boolean;
}

export interface MarketPrice {
  id: number;
  state: string;
  district: string;
  market_name: string;
  commodity: string;
  variety: string;
  min_price: string | number;
  modal_price: string | number;
  max_price: string | number;
  price_date: string;
  source: string;
  source_url?: string | null;
  is_demo: boolean;
  is_stale: boolean;
  fetched_at: string;
}

export interface ScenarioBreakdown {
  label: "low" | "expected" | "high";
  price_later_q: string;
  effective_qty_q: string;
  gross_revenue: string;
  commission: string;
  loading_weighing: string;
  transport: string;
  storage_rent: string;
  subsidy: string;
  net_take_home: string;
  net_per_q: string;
}

export interface CalculatorResult {
  crop: CropType;
  quantity_q: string;
  sell_now_gross: string;
  sell_now_commission: string;
  sell_now_loading_weighing: string;
  sell_now_transport: string;
  sell_now_net: string;
  sell_now_net_per_q: string;
  store_label: string;
  subsidy_applied: string;
  scenarios: ScenarioBreakdown[];
  procurement?: {
    msp_price_q: string;
    gross_revenue: string;
    loading_weighing: string;
    transport_to_centre: string;
    other_costs: string;
    net_take_home: string;
    net_per_q: string;
  } | null;
  cash_split?: {
    cash_needed: string;
    cash_by?: string | null;
    sell_now_qty_q: string;
    remaining_qty_q: string;
    net_from_forced_sale: string;
    shortfall: string;
    covers_full_need: boolean;
  } | null;
  suggested_action: string;
  reason_lines: string[];
  labels: Record<string, string>;
}

export interface DecisionCard {
  id: string;
  farmer_id: string;
  plot_id: string;
  plot_name?: string;
  crop?: CropType;
  parent_id?: string | null;
  card_type: string;
  action: string;
  title_hi: string;
  title_en: string;
  window_start?: string | null;
  window_end?: string | null;
  reasons: string[];
  sources: Array<{ name: string; date?: string; url?: string; is_demo?: boolean }>;
  trade_off?: string | null;
  what_changes_advice?: string | null;
  confidence: ConfidenceLevel;
  confidence_why: string;
  inputs_snapshot: Record<string, unknown>;
  created_at: string;
  last_choice?: string | null;
  last_reason_text?: string | null;
}

export interface PendingAction {
  id: string;
  action_type: string;
  summary_hi: string;
  summary_en: string;
  payload_json: Record<string, unknown>;
  status: string;
  expires_at: string;
}

export interface ExternalAction {
  type: "google_maps";
  label: string;
  url: string;
}

export interface UPDistrict {
  name: string;
  lat: number;
  lon: number;
}

export interface LocationSuggestion {
  label: string;
  district: string;
  state: string;
  lat: number;
  lon: number;
}

export interface ReverseLocationResult {
  lat: number;
  lon: number;
  district?: string | null;
  state?: string | null;
  location_label?: string | null;
}

export interface ChatMessage {
  id?: string;
  role: "user" | "assistant";
  content: string;
  safety_flag?: string | null;
  card?: DecisionCard | null;
  pending_actions?: PendingAction[];
  quick_replies?: string[];
  external_action?: ExternalAction | null;
  sources?: Array<{ name: string; date?: string; url?: string }>;
  used_fallback?: boolean;
}

export interface WeatherResponse {
  location_accuracy?: "approximate" | "gps";
  snapshot: {
    district: string;
    rain_24h_mm: string | number;
    rain_prob_24h: number;
    rain_prob_6h: number;
    wind_max_6h_kmh: string | number;
    temp_min_c?: string | number | null;
    temp_max_c?: string | number | null;
    source: string;
    is_demo: boolean;
    fetched_at: string;
    forecast?: {
      daily?: Array<{
        date: string;
        temp_max_c: number | null;
        temp_min_c: number | null;
        rain_mm: number;
        rain_prob: number;
      }>;
    };
  } | null;
  rules: {
    weather_available: boolean;
    is_stale: boolean;
    irrigation_action: string;
    irrigation_reason_hi: string;
    irrigation_reason_en: string;
    spray_action: string;
    spray_reason_hi: string;
    spray_reason_en: string;
  };
}

export interface FollowUpAlert {
  recommendation_id: string;
  plot_id: string;
  plot_name: string;
  crop: string;
  old_modal_price: number;
  current_modal_price: number;
  change_pct: number;
  message_hi: string;
  message_en: string;
}

export interface ConstraintItem {
  id: string;
  plot_id?: string | null;
  type: string;
  detail: Record<string, unknown>;
  status: string;
  expires_on: string;
  active: boolean;
}

export interface OutcomeItem {
  id: string;
  plot_id: string;
  plot_name?: string;
  crop?: string;
  channel: string;
  sold_qty_q: string | number;
  actual_price_q: string | number;
  total_costs: string | number;
  net_take_home: string | number;
  predicted_net_at_advice?: string | number | null;
  sale_date: string;
  notes?: string | null;
}

export interface SchemeMatch {
  id: number;
  code: string;
  title_hi: string;
  title_en: string;
  summary_hi: string;
  summary_en: string;
  portal_url: string;
  verified_date: string;
  match_status: string;
  disclaimer_hi: string;
  disclaimer_en: string;
  is_demo: boolean;
}
