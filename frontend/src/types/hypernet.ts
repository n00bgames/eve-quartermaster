export type ApiClient = <T>(path: string, options?: RequestInit) => Promise<T>;

export type HyperNetNodeMap = { columns: 2 | 4 | 8 | 16; seeded_positions: number[]; winning_position: number | null };
export type HyperNetNodePositionSummary = {
  tracked_offers: number;
  excluded: Record<string, number>;
  groups: Array<{
    total_nodes: number; columns: number; draws: number; complete_seed_maps: number;
    seeded_wins: number; expected_seeded_wins: number; incomplete_seed_maps: number; outcome_conflicts: number;
    positions: Array<{ position: number; wins: number; seeded: number; seeded_wins: number }>;
  }>;
};

export type HyperNetStatus = "draft" | "active" | "awaiting_reconciliation" | "completed" | "expired" | "cancelled" | "invalid";

export type HyperNetFinancials = {
  node_price: number;
  gross_offer_value: number;
  completion_fee: number;
  payout_after_fee: number;
  hypercore_cost: number;
  net_proceeds: number;
  profit: number;
  return_on_cost_percent: number | null;
  break_even_offer_price: number;
  break_even_node_price: number;
  minimum_offer_for_target_profit: number;
  minimum_node_price_for_target_profit: number;
  maximum_hypercore_unit_cost: number | null;
  premium_over_jita_percent: number | null;
  premium_over_local_percent: number | null;
};

export type HyperNetScenario = {
  seller_win_probability_percent: number;
  external_win_probability_percent: number;
  seller_node_spend: number;
  cash_result_if_external_wins: number;
  cash_result_if_seller_wins: number;
  seller_wins_item_retained: boolean;
  seller_win_mark_to_cost_result: number;
  seller_win_mark_to_jita_result: number | null;
  expected_monetary_result: number;
  maximum_possible_loss: number;
  capital_tied_up: number;
  genuinely_profitable: boolean;
};

export type HyperNetSnapshot = {
  id: number;
  captured_at: string;
  nodes_sold: number;
  seller_owned_nodes: number;
  organic_nodes_sold: number;
  unique_participants: number;
  jita_buy?: number | null;
  jita_sell?: number | null;
  local_buy?: number | null;
  local_sell?: number | null;
  hypercore_buy?: number | null;
  hypercore_sell?: number | null;
  note?: string | null;
  source: string;
};

export type HyperNetOffer = {
  grid_reference?: { version: string; width: number; height: number; bytes: number } | null;
  market_sale?: HyperNetMarketSale | null;
  node_map?: HyperNetNodeMap | null;
  id: number;
  status: HyperNetStatus;
  visibility: string;
  seller: { id: number; character_id?: number | null; name: string };
  item: { type_id: number; name: string; group?: string | null; category?: string | null };
  quantity: number;
  location: { id?: number | null; name: string; eve_location_id?: number | null };
  created_offer_at: string;
  expires_at: string;
  completed_at?: string | null;
  reconciled_at?: string | null;
  remaining_seconds: number;
  total_offer_price: number;
  total_nodes: number;
  nodes_sold: number;
  nodes_remaining: number;
  seller_owned_nodes: number;
  organic_nodes_sold: number;
  filled_percent: number;
  unique_participants: number;
  hypercores_required: number;
  hypercore_unit_cost: number;
  acquisition_cost: number;
  desired_profit: number;
  completion_fee?: number | null;
  payout?: number | null;
  actual_hypercore_cost?: number | null;
  final_market_value?: number | null;
  final_profit?: number | null;
  winner?: string | null;
  item_outcome: string;
  notes?: string | null;
  source: string;
  source_reference?: string | null;
  calculations: {
    financials: HyperNetFinancials;
    seeded_scenario: HyperNetScenario;
    progress: {
      first_organic_node_at?: string | null;
      hours_to_first_organic_node?: number | null;
      organic_nodes_per_hour?: number | null;
      estimated_hours_to_completion?: number | null;
    };
  };
  snapshots?: HyperNetSnapshot[];
  participants?: Array<{ id: number; character_id?: number | null; participant_name: string; nodes_owned: number; is_seller: boolean; first_seen_at: string; last_seen_at: string }>;
  updated_at: string;
};

export type HyperNetOfferPrefill = {
  item: Pick<HyperNetOffer["item"], "type_id" | "name">;
  location: HyperNetOffer["location"];
  acquisitionCost: number;
  sourceLabel: string;
  quantity?: number;
};

export type HyperNetSummary = {
  seller_outcomes: {
    retained_items: number;
    lost_items: number;
    retained_offers: number;
    lost_offers: number;
    unknown_offers: number;
  };
  market_sold_items?: number;
  node_positions?: HyperNetNodePositionSummary;
  active_offers: number;
  nearing_expiration: number;
  nodes_sold: number;
  total_nodes: number;
  gross_offer_value: number;
  expected_payout: number;
  hypercore_cost: number;
  estimated_net_proceeds: number;
  estimated_profit: number;
  active_seller_node_spend: number;
  active_external_winner_result: number;
  completed_offers: number;
  expired_offers: number;
  lifetime_profit: number;
  average_profit_per_completed_offer: number | null;
  completion_rate_percent: number | null;
  average_hours_to_first_node: number | null;
  average_hours_to_completion: number | null;
  capital_tied_up: number;
  next_expiring_offer?: HyperNetOffer | null;
  participation: HyperNetParticipationSummary;
  combined_lifetime_result: number;
};

export type HyperNetMarketSale = {
  sold_at: string; gross_proceeds: number; sales_tax: number; broker_fee: number; other_fees: number;
  note?: string | null; net_proceeds: number; acquisition_cost: number; hypercore_cost: number; lifecycle_profit: number;
  hypernet_payout: number; seeded_node_spend: number;
};

export type HyperNetParticipationOutcome = "pending" | "won" | "lost" | "expired" | "cancelled";

export type HyperNetParticipation = {
  id: number;
  character: { id: number; name: string };
  item: { type_id: number; name: string; group?: string | null };
  seller_name: string;
  location: { id?: number | null; name: string };
  external_offer_reference?: string | null;
  total_nodes: number;
  nodes_purchased: number;
  win_probability_percent: number;
  node_price: number;
  total_spent: number;
  outcome: HyperNetParticipationOutcome;
  won?: boolean | null;
  item_value_at_completion?: number | null;
  profit_loss?: number | null;
  created_at: string;
  completed_at?: string | null;
  notes?: string | null;
};

export type HyperNetParticipationSummary = {
  active_bids: number;
  active_nodes: number;
  active_spend: number;
  resolved_bids: number;
  won_bids: number;
  lost_bids: number;
  win_rate_percent: number | null;
  expected_wins: number;
  luck_delta_wins: number;
  total_spent: number;
  item_value_won: number;
  realized_profit_loss: number;
  return_on_spend_percent: number | null;
};

export type HyperNetItemBidHistory = {
  type_id: number;
  character_id: number | null;
  offset: number;
  limit: number;
  history: HyperNetParticipation[];
  summary: {
    total_bids: number; won_bids: number; lost_bids: number; pending_bids: number;
    expired_bids: number; cancelled_bids: number; resolved_spend: number; lost_spend: number;
    won_profit: number; item_value_won: number; net_result: number; pending_spend: number;
    refunded_spend: number; win_rate_percent: number | null; roi_percent: number | null;
  };
};

export type HyperNetMeta = {
  pause?: HyperNetPause;
  filter_characters?: Array<{ id: number; name: string }>;
  statuses: HyperNetStatus[];
  data_sources: Array<{ key: string; label: string; available: boolean }>;
  seller_characters: Array<{ id: number; character_id: number; name: string; portrait_url?: string | null }>;
  fee_rate: number;
  manual_only: boolean;
};

export type HyperNetPause = {
  account_paused: boolean;
  characters: Array<{ id: number; name: string; paused: boolean; effective_paused: boolean }>;
};

export type HyperNetTypeCandidate = { type_id: number; name: string; group?: string | null; category?: string | null };
export type HyperNetLocationCandidate = { id?: number | null; eve_location_id?: number | null; name: string; source: string };
