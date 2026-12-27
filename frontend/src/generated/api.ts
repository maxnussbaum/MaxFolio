import {
  useMutation,
  useQuery
} from '@tanstack/react-query';
import type {
  DataTag,
  DefinedInitialDataOptions,
  DefinedUseQueryResult,
  MutationFunction,
  QueryClient,
  QueryFunction,
  QueryKey,
  UndefinedInitialDataOptions,
  UseMutationOptions,
  UseMutationResult,
  UseQueryOptions,
  UseQueryResult
} from '@tanstack/react-query';

export type AppendPositionEventRequestEnvironment = typeof AppendPositionEventRequestEnvironment[keyof typeof AppendPositionEventRequestEnvironment];


export const AppendPositionEventRequestEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type AppendPositionEventRequestPayload = { [key: string]: unknown };

export type ReplayPolicyDTODefaultLotMethod = typeof ReplayPolicyDTODefaultLotMethod[keyof typeof ReplayPolicyDTODefaultLotMethod];


export const ReplayPolicyDTODefaultLotMethod = {
  fifo: 'fifo',
  lifo: 'lifo',
  hifo: 'hifo',
  specific_id: 'specific_id',
} as const;

export type ReplayPolicyDTORoundingMode = typeof ReplayPolicyDTORoundingMode[keyof typeof ReplayPolicyDTORoundingMode];


export const ReplayPolicyDTORoundingMode = {
  half_even: 'half_even',
  half_up: 'half_up',
  toward_zero: 'toward_zero',
  floor: 'floor',
  ceil: 'ceil',
} as const;

export interface ReplayPolicyDTO {
  default_lot_method?: ReplayPolicyDTODefaultLotMethod;
  /**
     * @minimum 0
     * @maximum 12
     */
  money_scale?: number;
  /**
     * @minLength 1
     * @maxLength 64
     */
  policy_version?: string;
  /**
     * @minimum 0
     * @maximum 12
     */
  quantity_scale?: number;
  rounding_mode?: ReplayPolicyDTORoundingMode;
}

export interface AppendPositionEventRequest {
  /**
     * @minLength 1
     * @maxLength 128
     */
  account_id: string;
  /**
     * @minLength 3
     * @maxLength 3
     */
  currency: string;
  effective_at: string;
  environment: AppendPositionEventRequestEnvironment;
  /**
     * @minLength 1
     * @maxLength 128
     */
  event_id: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  idempotency_key: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  instrument_id: string;
  linked_journal_entry_id?: string | null;
  payload: AppendPositionEventRequestPayload;
  policy?: ReplayPolicyDTO;
  recorded_at: string;
  /** @minimum 0 */
  sequence_no: number;
  settlement_at?: string | null;
}

export type AppendVirtualOwnershipEventRequestEnvironment = typeof AppendVirtualOwnershipEventRequestEnvironment[keyof typeof AppendVirtualOwnershipEventRequestEnvironment];


export const AppendVirtualOwnershipEventRequestEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type AppendVirtualOwnershipEventRequestPayload = { [key: string]: unknown };

export type VirtualAllocationPolicyDTODefaultLotMethod = typeof VirtualAllocationPolicyDTODefaultLotMethod[keyof typeof VirtualAllocationPolicyDTODefaultLotMethod];


export const VirtualAllocationPolicyDTODefaultLotMethod = {
  fifo: 'fifo',
  lifo: 'lifo',
  hifo: 'hifo',
  specific_id: 'specific_id',
} as const;

export type VirtualAllocationPolicyDTOResidualMode = typeof VirtualAllocationPolicyDTOResidualMode[keyof typeof VirtualAllocationPolicyDTOResidualMode];


export const VirtualAllocationPolicyDTOResidualMode = {
  largest_remainder: 'largest_remainder',
  last_sleeve: 'last_sleeve',
  residual_bucket: 'residual_bucket',
} as const;

export type VirtualAllocationPolicyDTORoundingMode = typeof VirtualAllocationPolicyDTORoundingMode[keyof typeof VirtualAllocationPolicyDTORoundingMode];


export const VirtualAllocationPolicyDTORoundingMode = {
  half_even: 'half_even',
  half_up: 'half_up',
  toward_zero: 'toward_zero',
  floor: 'floor',
  ceil: 'ceil',
} as const;

export interface VirtualAllocationPolicyDTO {
  default_lot_method?: VirtualAllocationPolicyDTODefaultLotMethod;
  /**
     * @minimum 0
     * @maximum 12
     */
  money_scale?: number;
  /**
     * @minLength 1
     * @maxLength 64
     */
  policy_version?: string;
  /**
     * @minimum 0
     * @maximum 12
     */
  quantity_scale?: number;
  residual_mode?: VirtualAllocationPolicyDTOResidualMode;
  rounding_mode?: VirtualAllocationPolicyDTORoundingMode;
}

export interface AppendVirtualOwnershipEventRequest {
  /**
     * @minLength 1
     * @maxLength 128
     */
  account_id: string;
  /**
     * @minLength 3
     * @maxLength 3
     */
  currency: string;
  effective_at: string;
  environment: AppendVirtualOwnershipEventRequestEnvironment;
  /**
     * @minLength 1
     * @maxLength 128
     */
  event_id: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  idempotency_key: string;
  linked_journal_entry_id?: string | null;
  payload: AppendVirtualOwnershipEventRequestPayload;
  policy?: VirtualAllocationPolicyDTO;
  recorded_at: string;
  /** @minimum 0 */
  sequence_no: number;
}

export interface CanonicalPortfolioResponse {
  canonical_json: string;
  content_hash: string;
}

export type CapabilityCheckRequestExecutionMode = typeof CapabilityCheckRequestExecutionMode[keyof typeof CapabilityCheckRequestExecutionMode];


export const CapabilityCheckRequestExecutionMode = {
  disabled: 'disabled',
  backtest: 'backtest',
  replay: 'replay',
  research: 'research',
  local_simulation: 'local_simulation',
  broker_paper: 'broker_paper',
  live_shadow: 'live_shadow',
  recommendation_only: 'recommendation_only',
  approval_live: 'approval_live',
  automated_live: 'automated_live',
} as const;

export type CapabilityCheckRequestGranted = { [key: string]: unknown };

export type CapabilityCheckRequestRequired = { [key: string]: unknown };

export interface CapabilityCheckRequest {
  execution_mode: CapabilityCheckRequestExecutionMode;
  granted: CapabilityCheckRequestGranted;
  required: CapabilityCheckRequestRequired;
}

export type CapabilityCheckResponseExecutionMode = typeof CapabilityCheckResponseExecutionMode[keyof typeof CapabilityCheckResponseExecutionMode];


export const CapabilityCheckResponseExecutionMode = {
  disabled: 'disabled',
  backtest: 'backtest',
  replay: 'replay',
  research: 'research',
  local_simulation: 'local_simulation',
  broker_paper: 'broker_paper',
  live_shadow: 'live_shadow',
  recommendation_only: 'recommendation_only',
  approval_live: 'approval_live',
  automated_live: 'automated_live',
} as const;

export interface CapabilityCheckResponse {
  execution_mode: CapabilityCheckResponseExecutionMode;
  valid: boolean;
}

export type CashBalanceResponseEnvironment = typeof CashBalanceResponseEnvironment[keyof typeof CashBalanceResponseEnvironment];


export const CashBalanceResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface CashBalanceResponse {
  credit_total: string;
  currency: string;
  debit_total: string;
  environment: CashBalanceResponseEnvironment;
  last_entry_id: string;
  ledger_account_id: string;
  net_balance: string;
  scale: number;
}

export interface Check {
  created_at: string;
  id: string;
}

export type CompiledStrategyIrResponseIr = { [key: string]: unknown };

export interface CompiledStrategyIrResponse {
  content_hash: string;
  ir: CompiledStrategyIrResponseIr;
  strategy_id: string;
  version: string;
}

export type DecisionEnvelopeResponseEnvelope = { [key: string]: unknown };

export type DecisionEnvelopeResponseExecutionMode = typeof DecisionEnvelopeResponseExecutionMode[keyof typeof DecisionEnvelopeResponseExecutionMode];


export const DecisionEnvelopeResponseExecutionMode = {
  disabled: 'disabled',
  backtest: 'backtest',
  replay: 'replay',
  research: 'research',
  local_simulation: 'local_simulation',
  broker_paper: 'broker_paper',
  live_shadow: 'live_shadow',
  recommendation_only: 'recommendation_only',
  approval_live: 'approval_live',
  automated_live: 'automated_live',
} as const;

export interface DecisionEnvelopeResponse {
  content_hash: string;
  decision_id: string;
  decision_kind: string;
  envelope: DecisionEnvelopeResponseEnvelope;
  execution_mode: DecisionEnvelopeResponseExecutionMode;
  input_snapshot_hash: string;
  input_snapshot_id: string;
  instance_id: string;
  portfolio_id: string;
  sleeve_id: string;
  strategy_dsl_hash: string;
  strategy_id: string;
}

export type DecisionSubmitRequestEnvelope = { [key: string]: unknown };

export interface DecisionSubmitRequest {
  envelope: DecisionSubmitRequestEnvelope;
}

export type FxQuoteRequestRoundingMode = typeof FxQuoteRequestRoundingMode[keyof typeof FxQuoteRequestRoundingMode];


export const FxQuoteRequestRoundingMode = {
  half_even: 'half_even',
  half_up: 'half_up',
  toward_zero: 'toward_zero',
  floor: 'floor',
  ceil: 'ceil',
} as const;

export interface FxQuoteRequest {
  amount: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  policy_version?: string;
  /**
     * @minLength 3
     * @maxLength 3
     */
  quote_currency: string;
  rate: string;
  /**
     * @minimum 0
     * @maximum 12
     */
  rate_scale: number;
  rounding_mode: FxQuoteRequestRoundingMode;
  /**
     * @minLength 3
     * @maxLength 3
     */
  source_currency: string;
  /**
     * @minimum 0
     * @maximum 12
     */
  source_scale: number;
  /**
     * @minimum 0
     * @maximum 12
     */
  target_scale: number;
}

export interface FxQuoteResponse {
  policy_version: string;
  rate: string;
  residual_quote: string;
  residual_scale: number;
  rounding_mode: string;
  source_amount: string;
  source_currency: string;
  target_amount: string;
  target_currency: string;
  target_scale: number;
}

export type ValidationErrorCtx = { [key: string]: unknown };

export interface ValidationError {
  ctx?: ValidationErrorCtx;
  input?: unknown;
  loc: (string | number)[];
  msg: string;
  type: string;
}

export interface HTTPValidationError {
  detail?: ValidationError[];
}

export type JournalEntryResponseEnvironment = typeof JournalEntryResponseEnvironment[keyof typeof JournalEntryResponseEnvironment];


export const JournalEntryResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface JournalEntryResponse {
  canonical_json: string;
  content_hash: string;
  deduplicated: boolean;
  description: string;
  effective_at: string;
  entry_id: string;
  environment: JournalEntryResponseEnvironment;
  external_event_id: string | null;
  idempotency_key: string;
  recorded_at: string;
  reverses_entry_id: string | null;
}

export type JournalLineDTOAccountType = typeof JournalLineDTOAccountType[keyof typeof JournalLineDTOAccountType];


export const JournalLineDTOAccountType = {
  asset: 'asset',
  liability: 'liability',
  equity: 'equity',
  income: 'income',
  expense: 'expense',
  clearing: 'clearing',
} as const;

export type JournalLineDTOSide = typeof JournalLineDTOSide[keyof typeof JournalLineDTOSide];


export const JournalLineDTOSide = {
  debit: 'debit',
  credit: 'credit',
} as const;

export interface JournalLineDTO {
  /**
     * @minLength 1
     * @maxLength 128
     */
  account_id: string;
  account_type: JournalLineDTOAccountType;
  amount: string;
  /**
     * @minLength 3
     * @maxLength 3
     */
  currency: string;
  memo?: string | null;
  /**
     * @minimum 0
     * @maximum 12
     */
  scale: number;
  side: JournalLineDTOSide;
}

export type LedgerAccountDTOAccountType = typeof LedgerAccountDTOAccountType[keyof typeof LedgerAccountDTOAccountType];


export const LedgerAccountDTOAccountType = {
  asset: 'asset',
  liability: 'liability',
  equity: 'equity',
  income: 'income',
  expense: 'expense',
  clearing: 'clearing',
} as const;

export type LedgerAccountDTOEnvironment = typeof LedgerAccountDTOEnvironment[keyof typeof LedgerAccountDTOEnvironment];


export const LedgerAccountDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface LedgerAccountDTO {
  account_type: LedgerAccountDTOAccountType;
  /**
     * @minLength 1
     * @maxLength 64
     */
  code: string;
  /**
     * @minLength 3
     * @maxLength 3
     */
  currency: string;
  environment: LedgerAccountDTOEnvironment;
  /**
     * @minLength 1
     * @maxLength 128
     */
  ledger_account_id: string;
}

export interface PassiveDefaultRequest {
  base_currency?: string;
  dsl_hash?: string;
  instance_id?: string;
  owner_id?: string;
  portfolio_id?: string;
  sleeve_id?: string;
  strategy_id?: string;
}

export type PortfolioValidateRequestConfig = { [key: string]: unknown };

export interface PortfolioValidateRequest {
  config: PortfolioValidateRequestConfig;
}

export type PositionEventResponseEnvironment = typeof PositionEventResponseEnvironment[keyof typeof PositionEventResponseEnvironment];


export const PositionEventResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface PositionEventResponse {
  account_id: string;
  content_hash: string;
  currency: string;
  effective_at: string;
  environment: PositionEventResponseEnvironment;
  event_id: string;
  event_kind: string;
  idempotency_key: string;
  instrument_id: string;
  linked_journal_entry_id: string | null;
  recorded_at: string;
  replay_hash: string;
  sequence_no: number;
  settlement_at: string | null;
}

export type PositionProjectionResponseEnvironment = typeof PositionProjectionResponseEnvironment[keyof typeof PositionProjectionResponseEnvironment];


export const PositionProjectionResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface PositionProjectionResponse {
  account_id: string;
  closed_lot_count: number;
  currency: string;
  environment: PositionProjectionResponseEnvironment;
  has_discrepancy_hold: boolean;
  has_unknown_basis: boolean;
  instrument_id: string;
  money_scale: number;
  open_lot_count: number;
  policy_version: string;
  quantity: string;
  quantity_scale: number;
  replay_hash: string;
  total_cost_basis: string;
}

export type PostJournalRequestEnvironment = typeof PostJournalRequestEnvironment[keyof typeof PostJournalRequestEnvironment];


export const PostJournalRequestEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface QuantityMovementDTO {
  /**
     * @minLength 1
     * @maxLength 128
     */
  account_id: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  instrument_id: string;
  quantity: string;
  /**
     * @minimum 0
     * @maximum 12
     */
  scale: number;
}

export interface PostJournalRequest {
  /**
     * @minLength 1
     * @maxLength 512
     */
  description: string;
  effective_at: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  entry_id: string;
  environment: PostJournalRequestEnvironment;
  external_event_id?: string | null;
  /**
     * @minLength 1
     * @maxLength 128
     */
  idempotency_key: string;
  lines: JournalLineDTO[];
  quantities?: QuantityMovementDTO[];
  recorded_at: string;
}

export interface RebuildProjectionsRequest {
  policy?: ReplayPolicyDTO;
}

export type RebuildProjectionsResponseEnvironment = typeof RebuildProjectionsResponseEnvironment[keyof typeof RebuildProjectionsResponseEnvironment];


export const RebuildProjectionsResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface RebuildProjectionsResponse {
  conservation_verified: boolean;
  environment: RebuildProjectionsResponseEnvironment;
  event_count: number;
  lot_count: number;
  policy_version: string;
  position_count: number;
  replay_hash: string;
  residual_cash_count: number;
}

export interface RebuildVirtualOwnershipRequest {
  policy?: VirtualAllocationPolicyDTO;
}

export type RebuildVirtualOwnershipResponseEnvironment = typeof RebuildVirtualOwnershipResponseEnvironment[keyof typeof RebuildVirtualOwnershipResponseEnvironment];


export const RebuildVirtualOwnershipResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type RebuildVirtualOwnershipResponseResidualMode = typeof RebuildVirtualOwnershipResponseResidualMode[keyof typeof RebuildVirtualOwnershipResponseResidualMode];


export const RebuildVirtualOwnershipResponseResidualMode = {
  largest_remainder: 'largest_remainder',
  last_sleeve: 'last_sleeve',
  residual_bucket: 'residual_bucket',
} as const;

export interface RebuildVirtualOwnershipResponse {
  environment: RebuildVirtualOwnershipResponseEnvironment;
  event_count: number;
  policy_version: string;
  replay_hash: string;
  reservation_count: number;
  residual_mode: RebuildVirtualOwnershipResponseResidualMode;
  rounding_residual_count: number;
  sleeve_cash_count: number;
  sleeve_position_count: number;
}

export type ReconcileVirtualOwnershipResponseEnvironment = typeof ReconcileVirtualOwnershipResponseEnvironment[keyof typeof ReconcileVirtualOwnershipResponseEnvironment];


export const ReconcileVirtualOwnershipResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface ReconcileVirtualOwnershipResponse {
  checked_cash_accounts: number;
  checked_positions: number;
  environment: ReconcileVirtualOwnershipResponseEnvironment;
  reconciled: boolean;
  replay_hash: string;
}

export type ResidualCashResponseEnvironment = typeof ResidualCashResponseEnvironment[keyof typeof ResidualCashResponseEnvironment];


export const ResidualCashResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface ResidualCashResponse {
  account_id: string;
  balance: string;
  currency: string;
  environment: ResidualCashResponseEnvironment;
  money_scale: number;
  policy_version: string;
  replay_hash: string;
}

export interface ReverseJournalRequest {
  /**
     * @minLength 1
     * @maxLength 512
     */
  description: string;
  effective_at: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  idempotency_key: string;
  recorded_at: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  reversal_id: string;
}

export type RulePackSubmitRequestFormat = typeof RulePackSubmitRequestFormat[keyof typeof RulePackSubmitRequestFormat];


export const RulePackSubmitRequestFormat = {
  toml: 'toml',
  json: 'json',
} as const;

export interface RulePackSubmitRequest {
  format?: RulePackSubmitRequestFormat;
  raw: string;
}

export interface Status {
  execution: 'disabled';
  version: string;
}

export type StrategyDslCompileRequestExecutionMode = typeof StrategyDslCompileRequestExecutionMode[keyof typeof StrategyDslCompileRequestExecutionMode] | null;


export const StrategyDslCompileRequestExecutionMode = {
  disabled: 'disabled',
  backtest: 'backtest',
  replay: 'replay',
  research: 'research',
  local_simulation: 'local_simulation',
  broker_paper: 'broker_paper',
  live_shadow: 'live_shadow',
  recommendation_only: 'recommendation_only',
  approval_live: 'approval_live',
  automated_live: 'automated_live',
} as const;

export type StrategyDslCompileRequestFormat = typeof StrategyDslCompileRequestFormat[keyof typeof StrategyDslCompileRequestFormat];


export const StrategyDslCompileRequestFormat = {
  toml: 'toml',
  json: 'json',
} as const;

export type StrategyDslCompileRequestGrantedCapabilities = { [key: string]: unknown } | null;

export interface StrategyDslCompileRequest {
  execution_mode?: StrategyDslCompileRequestExecutionMode;
  format?: StrategyDslCompileRequestFormat;
  granted_capabilities?: StrategyDslCompileRequestGrantedCapabilities;
  raw: string;
}

export type TaxLotResponseEnvironment = typeof TaxLotResponseEnvironment[keyof typeof TaxLotResponseEnvironment];


export const TaxLotResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type TaxLotResponseHoldFlag = typeof TaxLotResponseHoldFlag[keyof typeof TaxLotResponseHoldFlag];


export const TaxLotResponseHoldFlag = {
  none: 'none',
  unknown_basis: 'unknown_basis',
  discrepancy_hold: 'discrepancy_hold',
} as const;

export type TaxLotResponseStatus = typeof TaxLotResponseStatus[keyof typeof TaxLotResponseStatus];


export const TaxLotResponseStatus = {
  open: 'open',
  closed: 'closed',
} as const;

export interface TaxLotResponse {
  account_id: string;
  acquired_at: string;
  adjustment_chain: string[];
  cost_basis_closed: string;
  cost_basis_remaining: string;
  currency: string;
  environment: TaxLotResponseEnvironment;
  hold_flag: TaxLotResponseHoldFlag;
  instrument_id: string;
  lot_id: string;
  money_scale: number;
  quantity_closed: string;
  quantity_open: string;
  quantity_scale: number;
  replay_hash: string;
  source_event_id: string;
  status: TaxLotResponseStatus;
  transferred_from_lot_id: string | null;
}

export type ValidatedRulePackResponsePack = { [key: string]: unknown };

export interface ValidatedRulePackResponse {
  content_hash: string;
  effective_from: string;
  effective_until: string | null;
  is_synthetic_template: boolean;
  kind: string;
  pack: ValidatedRulePackResponsePack;
  pack_id: string;
  provenance_source: string;
}

export type VirtualOwnershipEventResponseEnvironment = typeof VirtualOwnershipEventResponseEnvironment[keyof typeof VirtualOwnershipEventResponseEnvironment];


export const VirtualOwnershipEventResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface VirtualOwnershipEventResponse {
  account_id: string;
  content_hash: string;
  currency: string;
  effective_at: string;
  environment: VirtualOwnershipEventResponseEnvironment;
  event_id: string;
  event_kind: string;
  idempotency_key: string;
  linked_journal_entry_id: string | null;
  recorded_at: string;
  replay_hash: string;
  sequence_no: number;
}

export type VirtualReservationResponseEnvironment = typeof VirtualReservationResponseEnvironment[keyof typeof VirtualReservationResponseEnvironment];


export const VirtualReservationResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface VirtualReservationResponse {
  account_id: string;
  amount: string;
  currency: string;
  environment: VirtualReservationResponseEnvironment;
  is_active: boolean;
  money_scale: number;
  replay_hash: string;
  reservation_id: string;
  sleeve_id: string;
}

export type VirtualRoundingResidualResponseEnvironment = typeof VirtualRoundingResidualResponseEnvironment[keyof typeof VirtualRoundingResidualResponseEnvironment];


export const VirtualRoundingResidualResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface VirtualRoundingResidualResponse {
  account_id: string;
  amount: string;
  currency: string;
  environment: VirtualRoundingResidualResponseEnvironment;
  money_scale: number;
  policy_version: string;
  replay_hash: string;
}

export type VirtualSleeveCashResponseEnvironment = typeof VirtualSleeveCashResponseEnvironment[keyof typeof VirtualSleeveCashResponseEnvironment];


export const VirtualSleeveCashResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type VirtualSleeveCashResponseResidualMode = typeof VirtualSleeveCashResponseResidualMode[keyof typeof VirtualSleeveCashResponseResidualMode];


export const VirtualSleeveCashResponseResidualMode = {
  largest_remainder: 'largest_remainder',
  last_sleeve: 'last_sleeve',
  residual_bucket: 'residual_bucket',
} as const;

export interface VirtualSleeveCashResponse {
  account_id: string;
  balance: string;
  borrowed: string;
  currency: string;
  environment: VirtualSleeveCashResponseEnvironment;
  money_scale: number;
  policy_version: string;
  replay_hash: string;
  reserved: string;
  residual_mode: VirtualSleeveCashResponseResidualMode;
  sleeve_id: string;
}

export type VirtualSleevePositionResponseEnvironment = typeof VirtualSleevePositionResponseEnvironment[keyof typeof VirtualSleevePositionResponseEnvironment];


export const VirtualSleevePositionResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface VirtualSleevePositionResponse {
  account_id: string;
  cost_basis: string;
  currency: string;
  environment: VirtualSleevePositionResponseEnvironment;
  instrument_id: string;
  money_scale: number;
  policy_version: string;
  quantity: string;
  quantity_scale: number;
  replay_hash: string;
  sleeve_id: string;
}

export type ListCashBalancesParams = {
  ledger_account_id?: string | null;
};

export type ListTaxLotsParams = {
  ledger_account_id?: string | null;
  instrument_id?: string | null;
  status?: ListTaxLotsStatus;
};

export type ListTaxLotsStatus = typeof ListTaxLotsStatus[keyof typeof ListTaxLotsStatus] | null;


export const ListTaxLotsStatus = {
  open: 'open',
  closed: 'closed',
} as const;

export type ListPositionsParams = {
  ledger_account_id?: string | null;
  instrument_id?: string | null;
};

export type ListResidualCashParams = {
  ledger_account_id?: string | null;
};

export type ListVirtualSleeveCashParams = {
  ledger_account_id?: string | null;
  sleeve_id?: string | null;
};

export type ListVirtualSleevePositionsParams = {
  ledger_account_id?: string | null;
  sleeve_id?: string | null;
  instrument_id?: string | null;
};

export type ListVirtualReservationsParams = {
  ledger_account_id?: string | null;
  sleeve_id?: string | null;
};

export type ListVirtualRoundingResidualsParams = {
  ledger_account_id?: string | null;
};

export type ReconcileVirtualOwnershipParams = {
  ledger_account_id?: string | null;
  /**
   * @minLength 1
   * @maxLength 64
   */
  policy_version?: string;
  residual_mode?: ReconcileVirtualOwnershipResidualMode;
  /**
   * @minimum 0
   * @maximum 12
   */
  money_scale?: number;
  /**
   * @minimum 0
   * @maximum 12
   */
  quantity_scale?: number;
};

export type ReconcileVirtualOwnershipResidualMode = typeof ReconcileVirtualOwnershipResidualMode[keyof typeof ReconcileVirtualOwnershipResidualMode];


export const ReconcileVirtualOwnershipResidualMode = {
  largest_remainder: 'largest_remainder',
  last_sleeve: 'last_sleeve',
  residual_bucket: 'residual_bucket',
} as const;

const getHeaders = (...sources: (RequestInit['headers'] | Record<string, string | number | boolean | bigint | readonly string[] | undefined>)[]) => {
  const seen = new Set<string>();
  const layers: [string, string | readonly string[]][][] = [];
  for (const source of sources.reverse()) {
    if (!source) continue;
    const entries = source instanceof Headers
      ? source.entries()
      : Symbol.iterator in source
        ? Array.from(source as Iterable<Iterable<string>>, (entry) => Array.from(entry) as [string, string])
        : Object.entries<string | number | boolean | bigint | readonly string[] | undefined>(source);
    const layer: [string, string | readonly string[]][] = [];
    for (const [name, value] of entries) {
      if (value !== undefined && !seen.has(name.toLowerCase())) layer.push([name, typeof value === 'object' ? value : String(value)]);
    }
    for (const [name] of layer) seen.add(name.toLowerCase());
    layers.push(layer);
  }
  return Object.fromEntries(layers.reverse().flat()) as Extract<RequestInit['headers'], Record<string, unknown>>;
};


const withQueryKey = <T extends object, K>(query: T, queryKey: K): T & { queryKey: K } => {
  const result = { queryKey } as T & { queryKey: K };
  for (const key of Object.keys(query)) {
    // The explicit queryKey always wins, matching the previous
    // `{ ...query, queryKey }` spread where it was set last.
    if (key === 'queryKey') continue;
    Object.defineProperty(result, key, {
      enumerable: true,
      configurable: true,
      get: () => (query as Record<string, unknown>)[key],
    });
  }
  return result;
};

export type checkCapabilitiesResponse200 = {
  data: CapabilityCheckResponse
  status: 200
}

export type checkCapabilitiesResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type checkCapabilitiesResponseSuccess = (checkCapabilitiesResponse200) & {
  headers: Headers;
};
export type checkCapabilitiesResponseError = (checkCapabilitiesResponse422) & {
  headers: Headers;
};

export type checkCapabilitiesResponse = (checkCapabilitiesResponseSuccess | checkCapabilitiesResponseError)

export const getCheckCapabilitiesUrl = () => {




  return `/api/v1/capabilities/check`
}

/**
 * @summary Check Capabilities
 */
export const checkCapabilities = async (capabilityCheckRequest: CapabilityCheckRequest, options?: RequestInit): Promise<checkCapabilitiesResponse> => {

  const res = await fetch(getCheckCapabilitiesUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(capabilityCheckRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: checkCapabilitiesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as checkCapabilitiesResponse
}





export const getCheckCapabilitiesMutationKey = () => ['checkCapabilities'] as const;

export const getCheckCapabilitiesMutationOptions = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof checkCapabilities>>, TError,CheckCapabilitiesMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof checkCapabilities>>, TError,CheckCapabilitiesMutationVariables, TContext> => {

const mutationKey = getCheckCapabilitiesMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof checkCapabilities>>, CheckCapabilitiesMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  checkCapabilities(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CheckCapabilitiesMutationResult = NonNullable<Awaited<ReturnType<typeof checkCapabilities>>>
    export type CheckCapabilitiesMutationBody = CapabilityCheckRequest
    export type CheckCapabilitiesMutationError = HTTPValidationError
    export type CheckCapabilitiesMutationVariables = {data: CapabilityCheckRequest}

    /** @summary Check Capabilities */
export const useCheckCapabilities = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof checkCapabilities>>, TError,CheckCapabilitiesMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof checkCapabilities>>,
        TError,
        CheckCapabilitiesMutationVariables,
        TContext
      > => {
      return useMutation(getCheckCapabilitiesMutationOptions(options), queryClient);
    }

export type getVerificationResponse200 = {
  data: Check
  status: 200
}

export type getVerificationResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getVerificationResponseSuccess = (getVerificationResponse200) & {
  headers: Headers;
};
export type getVerificationResponseError = (getVerificationResponse422) & {
  headers: Headers;
};

export type getVerificationResponse = (getVerificationResponseSuccess | getVerificationResponseError)

export const getGetVerificationUrl = (key: string,) => {




  return `/api/v1/checks/${key}`
}

/**
 * @summary Verification
 */
export const getVerification = async (key: string, options?: RequestInit): Promise<getVerificationResponse> => {

  const res = await fetch(getGetVerificationUrl(key),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getVerificationResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getVerificationResponse
}





export const getGetVerificationQueryKey = (key: string,) => {
    const queryKey = [
    `/api/v1/checks/${key}`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getVerification>>, HTTPValidationError>;
    }


export const getGetVerificationQueryOptions = <TData = Awaited<ReturnType<typeof getVerification>>, TError = HTTPValidationError>(key: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getVerification>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetVerificationQueryKey(key);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getVerification>>> = ({ signal }) => getVerification(key, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: key !== null && key !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getVerification>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getVerification>>, TError> }
}

export type GetVerificationQueryResult = NonNullable<Awaited<ReturnType<typeof getVerification>>>
export type GetVerificationQueryError = HTTPValidationError


/** @summary Verification */
export function useGetVerification<TData = Awaited<ReturnType<typeof getVerification>>, TError = HTTPValidationError>(
 key: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getVerification>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getVerification>>,
          TError,
          Awaited<ReturnType<typeof getVerification>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getVerification>>, TError> }
/** @summary Verification */
export function useGetVerification<TData = Awaited<ReturnType<typeof getVerification>>, TError = HTTPValidationError>(
 key: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getVerification>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getVerification>>,
          TError,
          Awaited<ReturnType<typeof getVerification>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getVerification>>, TError> }
/** @summary Verification */
export function useGetVerification<TData = Awaited<ReturnType<typeof getVerification>>, TError = HTTPValidationError>(
 key: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getVerification>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getVerification>>, TError> }
/** @summary Verification */
export function useGetVerification<TData = Awaited<ReturnType<typeof getVerification>>, TError = HTTPValidationError>(
 key: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getVerification>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getVerification>>, TError> } {

  const queryOptions = getGetVerificationQueryOptions(key,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getVerification>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type recordDecisionEnvelopeResponse200 = {
  data: DecisionEnvelopeResponse
  status: 200
}

export type recordDecisionEnvelopeResponse409 = {
  data: void
  status: 409
}

export type recordDecisionEnvelopeResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type recordDecisionEnvelopeResponseSuccess = (recordDecisionEnvelopeResponse200) & {
  headers: Headers;
};
export type recordDecisionEnvelopeResponseError = (recordDecisionEnvelopeResponse409 | recordDecisionEnvelopeResponse422) & {
  headers: Headers;
};

export type recordDecisionEnvelopeResponse = (recordDecisionEnvelopeResponseSuccess | recordDecisionEnvelopeResponseError)

export const getRecordDecisionEnvelopeUrl = () => {




  return `/api/v1/decisions`
}

/**
 * @summary Record Decision Envelope
 */
export const recordDecisionEnvelope = async (decisionSubmitRequest: DecisionSubmitRequest, options?: RequestInit): Promise<recordDecisionEnvelopeResponse> => {

  const res = await fetch(getRecordDecisionEnvelopeUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(decisionSubmitRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: recordDecisionEnvelopeResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as recordDecisionEnvelopeResponse
}





export const getRecordDecisionEnvelopeMutationKey = () => ['recordDecisionEnvelope'] as const;

export const getRecordDecisionEnvelopeMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof recordDecisionEnvelope>>, TError,RecordDecisionEnvelopeMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof recordDecisionEnvelope>>, TError,RecordDecisionEnvelopeMutationVariables, TContext> => {

const mutationKey = getRecordDecisionEnvelopeMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof recordDecisionEnvelope>>, RecordDecisionEnvelopeMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  recordDecisionEnvelope(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RecordDecisionEnvelopeMutationResult = NonNullable<Awaited<ReturnType<typeof recordDecisionEnvelope>>>
    export type RecordDecisionEnvelopeMutationBody = DecisionSubmitRequest
    export type RecordDecisionEnvelopeMutationError = void | HTTPValidationError
    export type RecordDecisionEnvelopeMutationVariables = {data: DecisionSubmitRequest}

    /** @summary Record Decision Envelope */
export const useRecordDecisionEnvelope = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof recordDecisionEnvelope>>, TError,RecordDecisionEnvelopeMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof recordDecisionEnvelope>>,
        TError,
        RecordDecisionEnvelopeMutationVariables,
        TContext
      > => {
      return useMutation(getRecordDecisionEnvelopeMutationOptions(options), queryClient);
    }

export type getDecisionEnvelopeResponse200 = {
  data: DecisionEnvelopeResponse
  status: 200
}

export type getDecisionEnvelopeResponse404 = {
  data: void
  status: 404
}

export type getDecisionEnvelopeResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getDecisionEnvelopeResponseSuccess = (getDecisionEnvelopeResponse200) & {
  headers: Headers;
};
export type getDecisionEnvelopeResponseError = (getDecisionEnvelopeResponse404 | getDecisionEnvelopeResponse422) & {
  headers: Headers;
};

export type getDecisionEnvelopeResponse = (getDecisionEnvelopeResponseSuccess | getDecisionEnvelopeResponseError)

export const getGetDecisionEnvelopeUrl = (decisionId: string,) => {




  return `/api/v1/decisions/${decisionId}`
}

/**
 * @summary Fetch Decision Envelope
 */
export const getDecisionEnvelope = async (decisionId: string, options?: RequestInit): Promise<getDecisionEnvelopeResponse> => {

  const res = await fetch(getGetDecisionEnvelopeUrl(decisionId),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getDecisionEnvelopeResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getDecisionEnvelopeResponse
}





export const getGetDecisionEnvelopeQueryKey = (decisionId: string,) => {
    const queryKey = [
    `/api/v1/decisions/${decisionId}`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getDecisionEnvelope>>, void | HTTPValidationError>;
    }


export const getGetDecisionEnvelopeQueryOptions = <TData = Awaited<ReturnType<typeof getDecisionEnvelope>>, TError = void | HTTPValidationError>(decisionId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getDecisionEnvelope>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetDecisionEnvelopeQueryKey(decisionId);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getDecisionEnvelope>>> = ({ signal }) => getDecisionEnvelope(decisionId, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: decisionId !== null && decisionId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getDecisionEnvelope>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getDecisionEnvelope>>, TError> }
}

export type GetDecisionEnvelopeQueryResult = NonNullable<Awaited<ReturnType<typeof getDecisionEnvelope>>>
export type GetDecisionEnvelopeQueryError = void | HTTPValidationError


/** @summary Fetch Decision Envelope */
export function useGetDecisionEnvelope<TData = Awaited<ReturnType<typeof getDecisionEnvelope>>, TError = void | HTTPValidationError>(
 decisionId: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getDecisionEnvelope>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getDecisionEnvelope>>,
          TError,
          Awaited<ReturnType<typeof getDecisionEnvelope>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getDecisionEnvelope>>, TError> }
/** @summary Fetch Decision Envelope */
export function useGetDecisionEnvelope<TData = Awaited<ReturnType<typeof getDecisionEnvelope>>, TError = void | HTTPValidationError>(
 decisionId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getDecisionEnvelope>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getDecisionEnvelope>>,
          TError,
          Awaited<ReturnType<typeof getDecisionEnvelope>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getDecisionEnvelope>>, TError> }
/** @summary Fetch Decision Envelope */
export function useGetDecisionEnvelope<TData = Awaited<ReturnType<typeof getDecisionEnvelope>>, TError = void | HTTPValidationError>(
 decisionId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getDecisionEnvelope>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getDecisionEnvelope>>, TError> }
/** @summary Fetch Decision Envelope */
export function useGetDecisionEnvelope<TData = Awaited<ReturnType<typeof getDecisionEnvelope>>, TError = void | HTTPValidationError>(
 decisionId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getDecisionEnvelope>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getDecisionEnvelope>>, TError> } {

  const queryOptions = getGetDecisionEnvelopeQueryOptions(decisionId,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getDecisionEnvelope>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type createLedgerAccountResponse200 = {
  data: LedgerAccountDTO
  status: 200
}

export type createLedgerAccountResponse409 = {
  data: void
  status: 409
}

export type createLedgerAccountResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type createLedgerAccountResponseSuccess = (createLedgerAccountResponse200) & {
  headers: Headers;
};
export type createLedgerAccountResponseError = (createLedgerAccountResponse409 | createLedgerAccountResponse422) & {
  headers: Headers;
};

export type createLedgerAccountResponse = (createLedgerAccountResponseSuccess | createLedgerAccountResponseError)

export const getCreateLedgerAccountUrl = () => {




  return `/api/v1/ledger/accounts`
}

/**
 * @summary Register Ledger Account
 */
export const createLedgerAccount = async (ledgerAccountDTO: LedgerAccountDTO, options?: RequestInit): Promise<createLedgerAccountResponse> => {

  const res = await fetch(getCreateLedgerAccountUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(ledgerAccountDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: createLedgerAccountResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as createLedgerAccountResponse
}





export const getCreateLedgerAccountMutationKey = () => ['createLedgerAccount'] as const;

export const getCreateLedgerAccountMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createLedgerAccount>>, TError,CreateLedgerAccountMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof createLedgerAccount>>, TError,CreateLedgerAccountMutationVariables, TContext> => {

const mutationKey = getCreateLedgerAccountMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof createLedgerAccount>>, CreateLedgerAccountMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  createLedgerAccount(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CreateLedgerAccountMutationResult = NonNullable<Awaited<ReturnType<typeof createLedgerAccount>>>
    export type CreateLedgerAccountMutationBody = LedgerAccountDTO
    export type CreateLedgerAccountMutationError = void | HTTPValidationError
    export type CreateLedgerAccountMutationVariables = {data: LedgerAccountDTO}

    /** @summary Register Ledger Account */
export const useCreateLedgerAccount = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createLedgerAccount>>, TError,CreateLedgerAccountMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof createLedgerAccount>>,
        TError,
        CreateLedgerAccountMutationVariables,
        TContext
      > => {
      return useMutation(getCreateLedgerAccountMutationOptions(options), queryClient);
    }

export type listCashBalancesResponse200 = {
  data: CashBalanceResponse[]
  status: 200
}

export type listCashBalancesResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listCashBalancesResponseSuccess = (listCashBalancesResponse200) & {
  headers: Headers;
};
export type listCashBalancesResponseError = (listCashBalancesResponse422) & {
  headers: Headers;
};

export type listCashBalancesResponse = (listCashBalancesResponseSuccess | listCashBalancesResponseError)

export const getListCashBalancesUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListCashBalancesParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/ledger/balances/${environment}?${stringifiedParams}` : `/api/v1/ledger/balances/${environment}`
}

/**
 * @summary Fetch Cash Balances
 */
export const listCashBalances = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListCashBalancesParams, options?: RequestInit): Promise<listCashBalancesResponse> => {

  const res = await fetch(getListCashBalancesUrl(environment,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listCashBalancesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listCashBalancesResponse
}





export const getListCashBalancesQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListCashBalancesParams,) => {
    const queryKey = [
    `/api/v1/ledger/balances/${environment}`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listCashBalances>>, HTTPValidationError>;
    }


export const getListCashBalancesQueryOptions = <TData = Awaited<ReturnType<typeof listCashBalances>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListCashBalancesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listCashBalances>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListCashBalancesQueryKey(environment,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listCashBalances>>> = ({ signal }) => listCashBalances(environment,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listCashBalances>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listCashBalances>>, TError> }
}

export type ListCashBalancesQueryResult = NonNullable<Awaited<ReturnType<typeof listCashBalances>>>
export type ListCashBalancesQueryError = HTTPValidationError


/** @summary Fetch Cash Balances */
export function useListCashBalances<TData = Awaited<ReturnType<typeof listCashBalances>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: undefined |  ListCashBalancesParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listCashBalances>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listCashBalances>>,
          TError,
          Awaited<ReturnType<typeof listCashBalances>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listCashBalances>>, TError> }
/** @summary Fetch Cash Balances */
export function useListCashBalances<TData = Awaited<ReturnType<typeof listCashBalances>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListCashBalancesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listCashBalances>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listCashBalances>>,
          TError,
          Awaited<ReturnType<typeof listCashBalances>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listCashBalances>>, TError> }
/** @summary Fetch Cash Balances */
export function useListCashBalances<TData = Awaited<ReturnType<typeof listCashBalances>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListCashBalancesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listCashBalances>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listCashBalances>>, TError> }
/** @summary Fetch Cash Balances */
export function useListCashBalances<TData = Awaited<ReturnType<typeof listCashBalances>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListCashBalancesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listCashBalances>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listCashBalances>>, TError> } {

  const queryOptions = getListCashBalancesQueryOptions(environment,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listCashBalances>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type rebuildCashBalancesResponse200 = {
  data: CashBalanceResponse[]
  status: 200
}

export type rebuildCashBalancesResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type rebuildCashBalancesResponseSuccess = (rebuildCashBalancesResponse200) & {
  headers: Headers;
};
export type rebuildCashBalancesResponseError = (rebuildCashBalancesResponse422) & {
  headers: Headers;
};

export type rebuildCashBalancesResponse = (rebuildCashBalancesResponseSuccess | rebuildCashBalancesResponseError)

export const getRebuildCashBalancesUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {




  return `/api/v1/ledger/balances/${environment}/rebuild`
}

/**
 * @summary Rebuild Environment Cash Balances
 */
export const rebuildCashBalances = async (environment: 'research' | 'simulated' | 'shadow' | 'live', options?: RequestInit): Promise<rebuildCashBalancesResponse> => {

  const res = await fetch(getRebuildCashBalancesUrl(environment),
  {
    ...options,
    method: 'POST'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: rebuildCashBalancesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as rebuildCashBalancesResponse
}





export const getRebuildCashBalancesMutationKey = () => ['rebuildCashBalances'] as const;

export const getRebuildCashBalancesMutationOptions = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof rebuildCashBalances>>, TError,RebuildCashBalancesMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof rebuildCashBalances>>, TError,RebuildCashBalancesMutationVariables, TContext> => {

const mutationKey = getRebuildCashBalancesMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof rebuildCashBalances>>, RebuildCashBalancesMutationVariables> = (props) => {
          const {environment} = props ?? {};

          return  rebuildCashBalances(environment,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RebuildCashBalancesMutationResult = NonNullable<Awaited<ReturnType<typeof rebuildCashBalances>>>

    export type RebuildCashBalancesMutationError = HTTPValidationError
    export type RebuildCashBalancesMutationVariables = {environment: 'research' | 'simulated' | 'shadow' | 'live'}

    /** @summary Rebuild Environment Cash Balances */
export const useRebuildCashBalances = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof rebuildCashBalances>>, TError,RebuildCashBalancesMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof rebuildCashBalances>>,
        TError,
        RebuildCashBalancesMutationVariables,
        TContext
      > => {
      return useMutation(getRebuildCashBalancesMutationOptions(options), queryClient);
    }

export type appendPositionEventResponse200 = {
  data: PositionEventResponse
  status: 200
}

export type appendPositionEventResponse404 = {
  data: void
  status: 404
}

export type appendPositionEventResponse409 = {
  data: void
  status: 409
}

export type appendPositionEventResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type appendPositionEventResponseSuccess = (appendPositionEventResponse200) & {
  headers: Headers;
};
export type appendPositionEventResponseError = (appendPositionEventResponse404 | appendPositionEventResponse409 | appendPositionEventResponse422) & {
  headers: Headers;
};

export type appendPositionEventResponse = (appendPositionEventResponseSuccess | appendPositionEventResponseError)

export const getAppendPositionEventUrl = () => {




  return `/api/v1/ledger/events`
}

/**
 * @summary Submit Position Event
 */
export const appendPositionEvent = async (appendPositionEventRequest: AppendPositionEventRequest, options?: RequestInit): Promise<appendPositionEventResponse> => {

  const res = await fetch(getAppendPositionEventUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(appendPositionEventRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: appendPositionEventResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as appendPositionEventResponse
}





export const getAppendPositionEventMutationKey = () => ['appendPositionEvent'] as const;

export const getAppendPositionEventMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof appendPositionEvent>>, TError,AppendPositionEventMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof appendPositionEvent>>, TError,AppendPositionEventMutationVariables, TContext> => {

const mutationKey = getAppendPositionEventMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof appendPositionEvent>>, AppendPositionEventMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  appendPositionEvent(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type AppendPositionEventMutationResult = NonNullable<Awaited<ReturnType<typeof appendPositionEvent>>>
    export type AppendPositionEventMutationBody = AppendPositionEventRequest
    export type AppendPositionEventMutationError = void | HTTPValidationError
    export type AppendPositionEventMutationVariables = {data: AppendPositionEventRequest}

    /** @summary Submit Position Event */
export const useAppendPositionEvent = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof appendPositionEvent>>, TError,AppendPositionEventMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof appendPositionEvent>>,
        TError,
        AppendPositionEventMutationVariables,
        TContext
      > => {
      return useMutation(getAppendPositionEventMutationOptions(options), queryClient);
    }

export type quoteFxConversionResponse200 = {
  data: FxQuoteResponse
  status: 200
}

export type quoteFxConversionResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type quoteFxConversionResponseSuccess = (quoteFxConversionResponse200) & {
  headers: Headers;
};
export type quoteFxConversionResponseError = (quoteFxConversionResponse422) & {
  headers: Headers;
};

export type quoteFxConversionResponse = (quoteFxConversionResponseSuccess | quoteFxConversionResponseError)

export const getQuoteFxConversionUrl = () => {




  return `/api/v1/ledger/fx/quote`
}

/**
 * @summary Compute Fx Quote
 */
export const quoteFxConversion = async (fxQuoteRequest: FxQuoteRequest, options?: RequestInit): Promise<quoteFxConversionResponse> => {

  const res = await fetch(getQuoteFxConversionUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(fxQuoteRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: quoteFxConversionResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as quoteFxConversionResponse
}





export const getQuoteFxConversionMutationKey = () => ['quoteFxConversion'] as const;

export const getQuoteFxConversionMutationOptions = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof quoteFxConversion>>, TError,QuoteFxConversionMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof quoteFxConversion>>, TError,QuoteFxConversionMutationVariables, TContext> => {

const mutationKey = getQuoteFxConversionMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof quoteFxConversion>>, QuoteFxConversionMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  quoteFxConversion(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type QuoteFxConversionMutationResult = NonNullable<Awaited<ReturnType<typeof quoteFxConversion>>>
    export type QuoteFxConversionMutationBody = FxQuoteRequest
    export type QuoteFxConversionMutationError = HTTPValidationError
    export type QuoteFxConversionMutationVariables = {data: FxQuoteRequest}

    /** @summary Compute Fx Quote */
export const useQuoteFxConversion = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof quoteFxConversion>>, TError,QuoteFxConversionMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof quoteFxConversion>>,
        TError,
        QuoteFxConversionMutationVariables,
        TContext
      > => {
      return useMutation(getQuoteFxConversionMutationOptions(options), queryClient);
    }

export type postJournalEntryResponse200 = {
  data: JournalEntryResponse
  status: 200
}

export type postJournalEntryResponse404 = {
  data: void
  status: 404
}

export type postJournalEntryResponse409 = {
  data: void
  status: 409
}

export type postJournalEntryResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type postJournalEntryResponseSuccess = (postJournalEntryResponse200) & {
  headers: Headers;
};
export type postJournalEntryResponseError = (postJournalEntryResponse404 | postJournalEntryResponse409 | postJournalEntryResponse422) & {
  headers: Headers;
};

export type postJournalEntryResponse = (postJournalEntryResponseSuccess | postJournalEntryResponseError)

export const getPostJournalEntryUrl = () => {




  return `/api/v1/ledger/journals`
}

/**
 * @summary Submit Journal Entry
 */
export const postJournalEntry = async (postJournalRequest: PostJournalRequest, options?: RequestInit): Promise<postJournalEntryResponse> => {

  const res = await fetch(getPostJournalEntryUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(postJournalRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: postJournalEntryResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as postJournalEntryResponse
}





export const getPostJournalEntryMutationKey = () => ['postJournalEntry'] as const;

export const getPostJournalEntryMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof postJournalEntry>>, TError,PostJournalEntryMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof postJournalEntry>>, TError,PostJournalEntryMutationVariables, TContext> => {

const mutationKey = getPostJournalEntryMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof postJournalEntry>>, PostJournalEntryMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  postJournalEntry(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type PostJournalEntryMutationResult = NonNullable<Awaited<ReturnType<typeof postJournalEntry>>>
    export type PostJournalEntryMutationBody = PostJournalRequest
    export type PostJournalEntryMutationError = void | HTTPValidationError
    export type PostJournalEntryMutationVariables = {data: PostJournalRequest}

    /** @summary Submit Journal Entry */
export const usePostJournalEntry = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof postJournalEntry>>, TError,PostJournalEntryMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof postJournalEntry>>,
        TError,
        PostJournalEntryMutationVariables,
        TContext
      > => {
      return useMutation(getPostJournalEntryMutationOptions(options), queryClient);
    }

export type getJournalEntryResponse200 = {
  data: JournalEntryResponse
  status: 200
}

export type getJournalEntryResponse404 = {
  data: void
  status: 404
}

export type getJournalEntryResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getJournalEntryResponseSuccess = (getJournalEntryResponse200) & {
  headers: Headers;
};
export type getJournalEntryResponseError = (getJournalEntryResponse404 | getJournalEntryResponse422) & {
  headers: Headers;
};

export type getJournalEntryResponse = (getJournalEntryResponseSuccess | getJournalEntryResponseError)

export const getGetJournalEntryUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    entryId: string,) => {




  return `/api/v1/ledger/journals/${environment}/${entryId}`
}

/**
 * @summary Fetch Journal Entry
 */
export const getJournalEntry = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    entryId: string, options?: RequestInit): Promise<getJournalEntryResponse> => {

  const res = await fetch(getGetJournalEntryUrl(environment,entryId),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getJournalEntryResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getJournalEntryResponse
}





export const getGetJournalEntryQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    entryId: string,) => {
    const queryKey = [
    `/api/v1/ledger/journals/${environment}/${entryId}`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getJournalEntry>>, void | HTTPValidationError>;
    }


export const getGetJournalEntryQueryOptions = <TData = Awaited<ReturnType<typeof getJournalEntry>>, TError = void | HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live',
    entryId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getJournalEntry>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetJournalEntryQueryKey(environment,entryId);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getJournalEntry>>> = ({ signal }) => getJournalEntry(environment,entryId, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined && entryId !== null && entryId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getJournalEntry>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getJournalEntry>>, TError> }
}

export type GetJournalEntryQueryResult = NonNullable<Awaited<ReturnType<typeof getJournalEntry>>>
export type GetJournalEntryQueryError = void | HTTPValidationError


/** @summary Fetch Journal Entry */
export function useGetJournalEntry<TData = Awaited<ReturnType<typeof getJournalEntry>>, TError = void | HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    entryId: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getJournalEntry>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getJournalEntry>>,
          TError,
          Awaited<ReturnType<typeof getJournalEntry>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getJournalEntry>>, TError> }
/** @summary Fetch Journal Entry */
export function useGetJournalEntry<TData = Awaited<ReturnType<typeof getJournalEntry>>, TError = void | HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    entryId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getJournalEntry>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getJournalEntry>>,
          TError,
          Awaited<ReturnType<typeof getJournalEntry>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getJournalEntry>>, TError> }
/** @summary Fetch Journal Entry */
export function useGetJournalEntry<TData = Awaited<ReturnType<typeof getJournalEntry>>, TError = void | HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    entryId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getJournalEntry>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getJournalEntry>>, TError> }
/** @summary Fetch Journal Entry */
export function useGetJournalEntry<TData = Awaited<ReturnType<typeof getJournalEntry>>, TError = void | HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    entryId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getJournalEntry>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getJournalEntry>>, TError> } {

  const queryOptions = getGetJournalEntryQueryOptions(environment,entryId,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getJournalEntry>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type reverseJournalEntryResponse200 = {
  data: JournalEntryResponse
  status: 200
}

export type reverseJournalEntryResponse404 = {
  data: void
  status: 404
}

export type reverseJournalEntryResponse409 = {
  data: void
  status: 409
}

export type reverseJournalEntryResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type reverseJournalEntryResponseSuccess = (reverseJournalEntryResponse200) & {
  headers: Headers;
};
export type reverseJournalEntryResponseError = (reverseJournalEntryResponse404 | reverseJournalEntryResponse409 | reverseJournalEntryResponse422) & {
  headers: Headers;
};

export type reverseJournalEntryResponse = (reverseJournalEntryResponseSuccess | reverseJournalEntryResponseError)

export const getReverseJournalEntryUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    entryId: string,) => {




  return `/api/v1/ledger/journals/${environment}/${entryId}/reverse`
}

/**
 * @summary Submit Journal Reversal
 */
export const reverseJournalEntry = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    entryId: string,
    reverseJournalRequest: ReverseJournalRequest, options?: RequestInit): Promise<reverseJournalEntryResponse> => {

  const res = await fetch(getReverseJournalEntryUrl(environment,entryId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(reverseJournalRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: reverseJournalEntryResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as reverseJournalEntryResponse
}





export const getReverseJournalEntryMutationKey = () => ['reverseJournalEntry'] as const;

export const getReverseJournalEntryMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof reverseJournalEntry>>, TError,ReverseJournalEntryMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof reverseJournalEntry>>, TError,ReverseJournalEntryMutationVariables, TContext> => {

const mutationKey = getReverseJournalEntryMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof reverseJournalEntry>>, ReverseJournalEntryMutationVariables> = (props) => {
          const {environment,entryId,data} = props ?? {};

          return  reverseJournalEntry(environment,entryId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ReverseJournalEntryMutationResult = NonNullable<Awaited<ReturnType<typeof reverseJournalEntry>>>
    export type ReverseJournalEntryMutationBody = ReverseJournalRequest
    export type ReverseJournalEntryMutationError = void | HTTPValidationError
    export type ReverseJournalEntryMutationVariables = {environment: 'research' | 'simulated' | 'shadow' | 'live';entryId: string;data: ReverseJournalRequest}

    /** @summary Submit Journal Reversal */
export const useReverseJournalEntry = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof reverseJournalEntry>>, TError,ReverseJournalEntryMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof reverseJournalEntry>>,
        TError,
        ReverseJournalEntryMutationVariables,
        TContext
      > => {
      return useMutation(getReverseJournalEntryMutationOptions(options), queryClient);
    }

export type listTaxLotsResponse200 = {
  data: TaxLotResponse[]
  status: 200
}

export type listTaxLotsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listTaxLotsResponseSuccess = (listTaxLotsResponse200) & {
  headers: Headers;
};
export type listTaxLotsResponseError = (listTaxLotsResponse422) & {
  headers: Headers;
};

export type listTaxLotsResponse = (listTaxLotsResponseSuccess | listTaxLotsResponseError)

export const getListTaxLotsUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListTaxLotsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/ledger/lots/${environment}?${stringifiedParams}` : `/api/v1/ledger/lots/${environment}`
}

/**
 * @summary Fetch Tax Lots
 */
export const listTaxLots = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListTaxLotsParams, options?: RequestInit): Promise<listTaxLotsResponse> => {

  const res = await fetch(getListTaxLotsUrl(environment,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listTaxLotsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listTaxLotsResponse
}





export const getListTaxLotsQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListTaxLotsParams,) => {
    const queryKey = [
    `/api/v1/ledger/lots/${environment}`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listTaxLots>>, HTTPValidationError>;
    }


export const getListTaxLotsQueryOptions = <TData = Awaited<ReturnType<typeof listTaxLots>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListTaxLotsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listTaxLots>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListTaxLotsQueryKey(environment,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listTaxLots>>> = ({ signal }) => listTaxLots(environment,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listTaxLots>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listTaxLots>>, TError> }
}

export type ListTaxLotsQueryResult = NonNullable<Awaited<ReturnType<typeof listTaxLots>>>
export type ListTaxLotsQueryError = HTTPValidationError


/** @summary Fetch Tax Lots */
export function useListTaxLots<TData = Awaited<ReturnType<typeof listTaxLots>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: undefined |  ListTaxLotsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listTaxLots>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listTaxLots>>,
          TError,
          Awaited<ReturnType<typeof listTaxLots>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listTaxLots>>, TError> }
/** @summary Fetch Tax Lots */
export function useListTaxLots<TData = Awaited<ReturnType<typeof listTaxLots>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListTaxLotsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listTaxLots>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listTaxLots>>,
          TError,
          Awaited<ReturnType<typeof listTaxLots>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listTaxLots>>, TError> }
/** @summary Fetch Tax Lots */
export function useListTaxLots<TData = Awaited<ReturnType<typeof listTaxLots>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListTaxLotsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listTaxLots>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listTaxLots>>, TError> }
/** @summary Fetch Tax Lots */
export function useListTaxLots<TData = Awaited<ReturnType<typeof listTaxLots>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListTaxLotsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listTaxLots>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listTaxLots>>, TError> } {

  const queryOptions = getListTaxLotsQueryOptions(environment,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listTaxLots>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listPositionsResponse200 = {
  data: PositionProjectionResponse[]
  status: 200
}

export type listPositionsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listPositionsResponseSuccess = (listPositionsResponse200) & {
  headers: Headers;
};
export type listPositionsResponseError = (listPositionsResponse422) & {
  headers: Headers;
};

export type listPositionsResponse = (listPositionsResponseSuccess | listPositionsResponseError)

export const getListPositionsUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListPositionsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/ledger/positions/${environment}?${stringifiedParams}` : `/api/v1/ledger/positions/${environment}`
}

/**
 * @summary Fetch Positions
 */
export const listPositions = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListPositionsParams, options?: RequestInit): Promise<listPositionsResponse> => {

  const res = await fetch(getListPositionsUrl(environment,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listPositionsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listPositionsResponse
}





export const getListPositionsQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListPositionsParams,) => {
    const queryKey = [
    `/api/v1/ledger/positions/${environment}`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listPositions>>, HTTPValidationError>;
    }


export const getListPositionsQueryOptions = <TData = Awaited<ReturnType<typeof listPositions>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListPositionsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPositions>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListPositionsQueryKey(environment,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listPositions>>> = ({ signal }) => listPositions(environment,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listPositions>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPositions>>, TError> }
}

export type ListPositionsQueryResult = NonNullable<Awaited<ReturnType<typeof listPositions>>>
export type ListPositionsQueryError = HTTPValidationError


/** @summary Fetch Positions */
export function useListPositions<TData = Awaited<ReturnType<typeof listPositions>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: undefined |  ListPositionsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPositions>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPositions>>,
          TError,
          Awaited<ReturnType<typeof listPositions>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPositions>>, TError> }
/** @summary Fetch Positions */
export function useListPositions<TData = Awaited<ReturnType<typeof listPositions>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListPositionsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPositions>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPositions>>,
          TError,
          Awaited<ReturnType<typeof listPositions>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPositions>>, TError> }
/** @summary Fetch Positions */
export function useListPositions<TData = Awaited<ReturnType<typeof listPositions>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListPositionsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPositions>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPositions>>, TError> }
/** @summary Fetch Positions */
export function useListPositions<TData = Awaited<ReturnType<typeof listPositions>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListPositionsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPositions>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPositions>>, TError> } {

  const queryOptions = getListPositionsQueryOptions(environment,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPositions>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type rebuildPositionProjectionsResponse200 = {
  data: RebuildProjectionsResponse
  status: 200
}

export type rebuildPositionProjectionsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type rebuildPositionProjectionsResponseSuccess = (rebuildPositionProjectionsResponse200) & {
  headers: Headers;
};
export type rebuildPositionProjectionsResponseError = (rebuildPositionProjectionsResponse422) & {
  headers: Headers;
};

export type rebuildPositionProjectionsResponse = (rebuildPositionProjectionsResponseSuccess | rebuildPositionProjectionsResponseError)

export const getRebuildPositionProjectionsUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {




  return `/api/v1/ledger/projections/${environment}/rebuild`
}

/**
 * @summary Rebuild Environment Position Projections
 */
export const rebuildPositionProjections = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    rebuildProjectionsRequestNull?: RebuildProjectionsRequest | null, options?: RequestInit): Promise<rebuildPositionProjectionsResponse> => {

  const res = await fetch(getRebuildPositionProjectionsUrl(environment),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(rebuildProjectionsRequestNull)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: rebuildPositionProjectionsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as rebuildPositionProjectionsResponse
}





export const getRebuildPositionProjectionsMutationKey = () => ['rebuildPositionProjections'] as const;

export const getRebuildPositionProjectionsMutationOptions = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof rebuildPositionProjections>>, TError,RebuildPositionProjectionsMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof rebuildPositionProjections>>, TError,RebuildPositionProjectionsMutationVariables, TContext> => {

const mutationKey = getRebuildPositionProjectionsMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof rebuildPositionProjections>>, RebuildPositionProjectionsMutationVariables> = (props) => {
          const {environment,data} = props ?? {};

          return  rebuildPositionProjections(environment,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RebuildPositionProjectionsMutationResult = NonNullable<Awaited<ReturnType<typeof rebuildPositionProjections>>>
    export type RebuildPositionProjectionsMutationBody = RebuildProjectionsRequest | null | undefined
    export type RebuildPositionProjectionsMutationError = HTTPValidationError
    export type RebuildPositionProjectionsMutationVariables = {environment: 'research' | 'simulated' | 'shadow' | 'live';data?: RebuildProjectionsRequest | null}

    /** @summary Rebuild Environment Position Projections */
export const useRebuildPositionProjections = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof rebuildPositionProjections>>, TError,RebuildPositionProjectionsMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof rebuildPositionProjections>>,
        TError,
        RebuildPositionProjectionsMutationVariables,
        TContext
      > => {
      return useMutation(getRebuildPositionProjectionsMutationOptions(options), queryClient);
    }

export type listResidualCashResponse200 = {
  data: ResidualCashResponse[]
  status: 200
}

export type listResidualCashResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listResidualCashResponseSuccess = (listResidualCashResponse200) & {
  headers: Headers;
};
export type listResidualCashResponseError = (listResidualCashResponse422) & {
  headers: Headers;
};

export type listResidualCashResponse = (listResidualCashResponseSuccess | listResidualCashResponseError)

export const getListResidualCashUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListResidualCashParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/ledger/residual-cash/${environment}?${stringifiedParams}` : `/api/v1/ledger/residual-cash/${environment}`
}

/**
 * @summary Fetch Residual Cash
 */
export const listResidualCash = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListResidualCashParams, options?: RequestInit): Promise<listResidualCashResponse> => {

  const res = await fetch(getListResidualCashUrl(environment,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listResidualCashResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listResidualCashResponse
}





export const getListResidualCashQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListResidualCashParams,) => {
    const queryKey = [
    `/api/v1/ledger/residual-cash/${environment}`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listResidualCash>>, HTTPValidationError>;
    }


export const getListResidualCashQueryOptions = <TData = Awaited<ReturnType<typeof listResidualCash>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListResidualCashParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listResidualCash>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListResidualCashQueryKey(environment,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listResidualCash>>> = ({ signal }) => listResidualCash(environment,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listResidualCash>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listResidualCash>>, TError> }
}

export type ListResidualCashQueryResult = NonNullable<Awaited<ReturnType<typeof listResidualCash>>>
export type ListResidualCashQueryError = HTTPValidationError


/** @summary Fetch Residual Cash */
export function useListResidualCash<TData = Awaited<ReturnType<typeof listResidualCash>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: undefined |  ListResidualCashParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listResidualCash>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listResidualCash>>,
          TError,
          Awaited<ReturnType<typeof listResidualCash>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listResidualCash>>, TError> }
/** @summary Fetch Residual Cash */
export function useListResidualCash<TData = Awaited<ReturnType<typeof listResidualCash>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListResidualCashParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listResidualCash>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listResidualCash>>,
          TError,
          Awaited<ReturnType<typeof listResidualCash>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listResidualCash>>, TError> }
/** @summary Fetch Residual Cash */
export function useListResidualCash<TData = Awaited<ReturnType<typeof listResidualCash>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListResidualCashParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listResidualCash>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listResidualCash>>, TError> }
/** @summary Fetch Residual Cash */
export function useListResidualCash<TData = Awaited<ReturnType<typeof listResidualCash>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListResidualCashParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listResidualCash>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listResidualCash>>, TError> } {

  const queryOptions = getListResidualCashQueryOptions(environment,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listResidualCash>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listVirtualSleeveCashResponse200 = {
  data: VirtualSleeveCashResponse[]
  status: 200
}

export type listVirtualSleeveCashResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listVirtualSleeveCashResponseSuccess = (listVirtualSleeveCashResponse200) & {
  headers: Headers;
};
export type listVirtualSleeveCashResponseError = (listVirtualSleeveCashResponse422) & {
  headers: Headers;
};

export type listVirtualSleeveCashResponse = (listVirtualSleeveCashResponseSuccess | listVirtualSleeveCashResponseError)

export const getListVirtualSleeveCashUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleeveCashParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/ledger/virtual/cash/${environment}?${stringifiedParams}` : `/api/v1/ledger/virtual/cash/${environment}`
}

/**
 * @summary Fetch Virtual Sleeve Cash
 */
export const listVirtualSleeveCash = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleeveCashParams, options?: RequestInit): Promise<listVirtualSleeveCashResponse> => {

  const res = await fetch(getListVirtualSleeveCashUrl(environment,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listVirtualSleeveCashResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listVirtualSleeveCashResponse
}





export const getListVirtualSleeveCashQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleeveCashParams,) => {
    const queryKey = [
    `/api/v1/ledger/virtual/cash/${environment}`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listVirtualSleeveCash>>, HTTPValidationError>;
    }


export const getListVirtualSleeveCashQueryOptions = <TData = Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleeveCashParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListVirtualSleeveCashQueryKey(environment,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listVirtualSleeveCash>>> = ({ signal }) => listVirtualSleeveCash(environment,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError> }
}

export type ListVirtualSleeveCashQueryResult = NonNullable<Awaited<ReturnType<typeof listVirtualSleeveCash>>>
export type ListVirtualSleeveCashQueryError = HTTPValidationError


/** @summary Fetch Virtual Sleeve Cash */
export function useListVirtualSleeveCash<TData = Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: undefined |  ListVirtualSleeveCashParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listVirtualSleeveCash>>,
          TError,
          Awaited<ReturnType<typeof listVirtualSleeveCash>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError> }
/** @summary Fetch Virtual Sleeve Cash */
export function useListVirtualSleeveCash<TData = Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleeveCashParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listVirtualSleeveCash>>,
          TError,
          Awaited<ReturnType<typeof listVirtualSleeveCash>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError> }
/** @summary Fetch Virtual Sleeve Cash */
export function useListVirtualSleeveCash<TData = Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleeveCashParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError> }
/** @summary Fetch Virtual Sleeve Cash */
export function useListVirtualSleeveCash<TData = Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleeveCashParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError> } {

  const queryOptions = getListVirtualSleeveCashQueryOptions(environment,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualSleeveCash>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type appendVirtualOwnershipEventResponse200 = {
  data: VirtualOwnershipEventResponse
  status: 200
}

export type appendVirtualOwnershipEventResponse404 = {
  data: void
  status: 404
}

export type appendVirtualOwnershipEventResponse409 = {
  data: void
  status: 409
}

export type appendVirtualOwnershipEventResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type appendVirtualOwnershipEventResponseSuccess = (appendVirtualOwnershipEventResponse200) & {
  headers: Headers;
};
export type appendVirtualOwnershipEventResponseError = (appendVirtualOwnershipEventResponse404 | appendVirtualOwnershipEventResponse409 | appendVirtualOwnershipEventResponse422) & {
  headers: Headers;
};

export type appendVirtualOwnershipEventResponse = (appendVirtualOwnershipEventResponseSuccess | appendVirtualOwnershipEventResponseError)

export const getAppendVirtualOwnershipEventUrl = () => {




  return `/api/v1/ledger/virtual/events`
}

/**
 * @summary Submit Virtual Ownership Event
 */
export const appendVirtualOwnershipEvent = async (appendVirtualOwnershipEventRequest: AppendVirtualOwnershipEventRequest, options?: RequestInit): Promise<appendVirtualOwnershipEventResponse> => {

  const res = await fetch(getAppendVirtualOwnershipEventUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(appendVirtualOwnershipEventRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: appendVirtualOwnershipEventResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as appendVirtualOwnershipEventResponse
}





export const getAppendVirtualOwnershipEventMutationKey = () => ['appendVirtualOwnershipEvent'] as const;

export const getAppendVirtualOwnershipEventMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof appendVirtualOwnershipEvent>>, TError,AppendVirtualOwnershipEventMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof appendVirtualOwnershipEvent>>, TError,AppendVirtualOwnershipEventMutationVariables, TContext> => {

const mutationKey = getAppendVirtualOwnershipEventMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof appendVirtualOwnershipEvent>>, AppendVirtualOwnershipEventMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  appendVirtualOwnershipEvent(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type AppendVirtualOwnershipEventMutationResult = NonNullable<Awaited<ReturnType<typeof appendVirtualOwnershipEvent>>>
    export type AppendVirtualOwnershipEventMutationBody = AppendVirtualOwnershipEventRequest
    export type AppendVirtualOwnershipEventMutationError = void | HTTPValidationError
    export type AppendVirtualOwnershipEventMutationVariables = {data: AppendVirtualOwnershipEventRequest}

    /** @summary Submit Virtual Ownership Event */
export const useAppendVirtualOwnershipEvent = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof appendVirtualOwnershipEvent>>, TError,AppendVirtualOwnershipEventMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof appendVirtualOwnershipEvent>>,
        TError,
        AppendVirtualOwnershipEventMutationVariables,
        TContext
      > => {
      return useMutation(getAppendVirtualOwnershipEventMutationOptions(options), queryClient);
    }

export type listVirtualSleevePositionsResponse200 = {
  data: VirtualSleevePositionResponse[]
  status: 200
}

export type listVirtualSleevePositionsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listVirtualSleevePositionsResponseSuccess = (listVirtualSleevePositionsResponse200) & {
  headers: Headers;
};
export type listVirtualSleevePositionsResponseError = (listVirtualSleevePositionsResponse422) & {
  headers: Headers;
};

export type listVirtualSleevePositionsResponse = (listVirtualSleevePositionsResponseSuccess | listVirtualSleevePositionsResponseError)

export const getListVirtualSleevePositionsUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleevePositionsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/ledger/virtual/positions/${environment}?${stringifiedParams}` : `/api/v1/ledger/virtual/positions/${environment}`
}

/**
 * @summary Fetch Virtual Sleeve Positions
 */
export const listVirtualSleevePositions = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleevePositionsParams, options?: RequestInit): Promise<listVirtualSleevePositionsResponse> => {

  const res = await fetch(getListVirtualSleevePositionsUrl(environment,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listVirtualSleevePositionsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listVirtualSleevePositionsResponse
}





export const getListVirtualSleevePositionsQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleevePositionsParams,) => {
    const queryKey = [
    `/api/v1/ledger/virtual/positions/${environment}`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listVirtualSleevePositions>>, HTTPValidationError>;
    }


export const getListVirtualSleevePositionsQueryOptions = <TData = Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleevePositionsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListVirtualSleevePositionsQueryKey(environment,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listVirtualSleevePositions>>> = ({ signal }) => listVirtualSleevePositions(environment,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError> }
}

export type ListVirtualSleevePositionsQueryResult = NonNullable<Awaited<ReturnType<typeof listVirtualSleevePositions>>>
export type ListVirtualSleevePositionsQueryError = HTTPValidationError


/** @summary Fetch Virtual Sleeve Positions */
export function useListVirtualSleevePositions<TData = Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: undefined |  ListVirtualSleevePositionsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listVirtualSleevePositions>>,
          TError,
          Awaited<ReturnType<typeof listVirtualSleevePositions>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError> }
/** @summary Fetch Virtual Sleeve Positions */
export function useListVirtualSleevePositions<TData = Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleevePositionsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listVirtualSleevePositions>>,
          TError,
          Awaited<ReturnType<typeof listVirtualSleevePositions>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError> }
/** @summary Fetch Virtual Sleeve Positions */
export function useListVirtualSleevePositions<TData = Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleevePositionsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError> }
/** @summary Fetch Virtual Sleeve Positions */
export function useListVirtualSleevePositions<TData = Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualSleevePositionsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError> } {

  const queryOptions = getListVirtualSleevePositionsQueryOptions(environment,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualSleevePositions>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listVirtualReservationsResponse200 = {
  data: VirtualReservationResponse[]
  status: 200
}

export type listVirtualReservationsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listVirtualReservationsResponseSuccess = (listVirtualReservationsResponse200) & {
  headers: Headers;
};
export type listVirtualReservationsResponseError = (listVirtualReservationsResponse422) & {
  headers: Headers;
};

export type listVirtualReservationsResponse = (listVirtualReservationsResponseSuccess | listVirtualReservationsResponseError)

export const getListVirtualReservationsUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualReservationsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/ledger/virtual/reservations/${environment}?${stringifiedParams}` : `/api/v1/ledger/virtual/reservations/${environment}`
}

/**
 * @summary Fetch Virtual Reservations
 */
export const listVirtualReservations = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualReservationsParams, options?: RequestInit): Promise<listVirtualReservationsResponse> => {

  const res = await fetch(getListVirtualReservationsUrl(environment,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listVirtualReservationsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listVirtualReservationsResponse
}





export const getListVirtualReservationsQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualReservationsParams,) => {
    const queryKey = [
    `/api/v1/ledger/virtual/reservations/${environment}`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listVirtualReservations>>, HTTPValidationError>;
    }


export const getListVirtualReservationsQueryOptions = <TData = Awaited<ReturnType<typeof listVirtualReservations>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualReservationsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualReservations>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListVirtualReservationsQueryKey(environment,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listVirtualReservations>>> = ({ signal }) => listVirtualReservations(environment,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listVirtualReservations>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualReservations>>, TError> }
}

export type ListVirtualReservationsQueryResult = NonNullable<Awaited<ReturnType<typeof listVirtualReservations>>>
export type ListVirtualReservationsQueryError = HTTPValidationError


/** @summary Fetch Virtual Reservations */
export function useListVirtualReservations<TData = Awaited<ReturnType<typeof listVirtualReservations>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: undefined |  ListVirtualReservationsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualReservations>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listVirtualReservations>>,
          TError,
          Awaited<ReturnType<typeof listVirtualReservations>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualReservations>>, TError> }
/** @summary Fetch Virtual Reservations */
export function useListVirtualReservations<TData = Awaited<ReturnType<typeof listVirtualReservations>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualReservationsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualReservations>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listVirtualReservations>>,
          TError,
          Awaited<ReturnType<typeof listVirtualReservations>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualReservations>>, TError> }
/** @summary Fetch Virtual Reservations */
export function useListVirtualReservations<TData = Awaited<ReturnType<typeof listVirtualReservations>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualReservationsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualReservations>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualReservations>>, TError> }
/** @summary Fetch Virtual Reservations */
export function useListVirtualReservations<TData = Awaited<ReturnType<typeof listVirtualReservations>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualReservationsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualReservations>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualReservations>>, TError> } {

  const queryOptions = getListVirtualReservationsQueryOptions(environment,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualReservations>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listVirtualRoundingResidualsResponse200 = {
  data: VirtualRoundingResidualResponse[]
  status: 200
}

export type listVirtualRoundingResidualsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listVirtualRoundingResidualsResponseSuccess = (listVirtualRoundingResidualsResponse200) & {
  headers: Headers;
};
export type listVirtualRoundingResidualsResponseError = (listVirtualRoundingResidualsResponse422) & {
  headers: Headers;
};

export type listVirtualRoundingResidualsResponse = (listVirtualRoundingResidualsResponseSuccess | listVirtualRoundingResidualsResponseError)

export const getListVirtualRoundingResidualsUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualRoundingResidualsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/ledger/virtual/residuals/${environment}?${stringifiedParams}` : `/api/v1/ledger/virtual/residuals/${environment}`
}

/**
 * @summary Fetch Virtual Rounding Residuals
 */
export const listVirtualRoundingResiduals = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualRoundingResidualsParams, options?: RequestInit): Promise<listVirtualRoundingResidualsResponse> => {

  const res = await fetch(getListVirtualRoundingResidualsUrl(environment,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listVirtualRoundingResidualsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listVirtualRoundingResidualsResponse
}





export const getListVirtualRoundingResidualsQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualRoundingResidualsParams,) => {
    const queryKey = [
    `/api/v1/ledger/virtual/residuals/${environment}`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, HTTPValidationError>;
    }


export const getListVirtualRoundingResidualsQueryOptions = <TData = Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualRoundingResidualsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListVirtualRoundingResidualsQueryKey(environment,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listVirtualRoundingResiduals>>> = ({ signal }) => listVirtualRoundingResiduals(environment,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError> }
}

export type ListVirtualRoundingResidualsQueryResult = NonNullable<Awaited<ReturnType<typeof listVirtualRoundingResiduals>>>
export type ListVirtualRoundingResidualsQueryError = HTTPValidationError


/** @summary Fetch Virtual Rounding Residuals */
export function useListVirtualRoundingResiduals<TData = Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: undefined |  ListVirtualRoundingResidualsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listVirtualRoundingResiduals>>,
          TError,
          Awaited<ReturnType<typeof listVirtualRoundingResiduals>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError> }
/** @summary Fetch Virtual Rounding Residuals */
export function useListVirtualRoundingResiduals<TData = Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualRoundingResidualsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listVirtualRoundingResiduals>>,
          TError,
          Awaited<ReturnType<typeof listVirtualRoundingResiduals>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError> }
/** @summary Fetch Virtual Rounding Residuals */
export function useListVirtualRoundingResiduals<TData = Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualRoundingResidualsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError> }
/** @summary Fetch Virtual Rounding Residuals */
export function useListVirtualRoundingResiduals<TData = Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListVirtualRoundingResidualsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError> } {

  const queryOptions = getListVirtualRoundingResidualsQueryOptions(environment,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVirtualRoundingResiduals>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type rebuildVirtualOwnershipProjectionsResponse200 = {
  data: RebuildVirtualOwnershipResponse
  status: 200
}

export type rebuildVirtualOwnershipProjectionsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type rebuildVirtualOwnershipProjectionsResponseSuccess = (rebuildVirtualOwnershipProjectionsResponse200) & {
  headers: Headers;
};
export type rebuildVirtualOwnershipProjectionsResponseError = (rebuildVirtualOwnershipProjectionsResponse422) & {
  headers: Headers;
};

export type rebuildVirtualOwnershipProjectionsResponse = (rebuildVirtualOwnershipProjectionsResponseSuccess | rebuildVirtualOwnershipProjectionsResponseError)

export const getRebuildVirtualOwnershipProjectionsUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {




  return `/api/v1/ledger/virtual/${environment}/rebuild`
}

/**
 * @summary Rebuild Environment Virtual Ownership
 */
export const rebuildVirtualOwnershipProjections = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    rebuildVirtualOwnershipRequestNull?: RebuildVirtualOwnershipRequest | null, options?: RequestInit): Promise<rebuildVirtualOwnershipProjectionsResponse> => {

  const res = await fetch(getRebuildVirtualOwnershipProjectionsUrl(environment),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(rebuildVirtualOwnershipRequestNull)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: rebuildVirtualOwnershipProjectionsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as rebuildVirtualOwnershipProjectionsResponse
}





export const getRebuildVirtualOwnershipProjectionsMutationKey = () => ['rebuildVirtualOwnershipProjections'] as const;

export const getRebuildVirtualOwnershipProjectionsMutationOptions = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof rebuildVirtualOwnershipProjections>>, TError,RebuildVirtualOwnershipProjectionsMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof rebuildVirtualOwnershipProjections>>, TError,RebuildVirtualOwnershipProjectionsMutationVariables, TContext> => {

const mutationKey = getRebuildVirtualOwnershipProjectionsMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof rebuildVirtualOwnershipProjections>>, RebuildVirtualOwnershipProjectionsMutationVariables> = (props) => {
          const {environment,data} = props ?? {};

          return  rebuildVirtualOwnershipProjections(environment,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RebuildVirtualOwnershipProjectionsMutationResult = NonNullable<Awaited<ReturnType<typeof rebuildVirtualOwnershipProjections>>>
    export type RebuildVirtualOwnershipProjectionsMutationBody = RebuildVirtualOwnershipRequest | null | undefined
    export type RebuildVirtualOwnershipProjectionsMutationError = HTTPValidationError
    export type RebuildVirtualOwnershipProjectionsMutationVariables = {environment: 'research' | 'simulated' | 'shadow' | 'live';data?: RebuildVirtualOwnershipRequest | null}

    /** @summary Rebuild Environment Virtual Ownership */
export const useRebuildVirtualOwnershipProjections = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof rebuildVirtualOwnershipProjections>>, TError,RebuildVirtualOwnershipProjectionsMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof rebuildVirtualOwnershipProjections>>,
        TError,
        RebuildVirtualOwnershipProjectionsMutationVariables,
        TContext
      > => {
      return useMutation(getRebuildVirtualOwnershipProjectionsMutationOptions(options), queryClient);
    }

export type reconcileVirtualOwnershipResponse200 = {
  data: ReconcileVirtualOwnershipResponse
  status: 200
}

export type reconcileVirtualOwnershipResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type reconcileVirtualOwnershipResponseSuccess = (reconcileVirtualOwnershipResponse200) & {
  headers: Headers;
};
export type reconcileVirtualOwnershipResponseError = (reconcileVirtualOwnershipResponse422) & {
  headers: Headers;
};

export type reconcileVirtualOwnershipResponse = (reconcileVirtualOwnershipResponseSuccess | reconcileVirtualOwnershipResponseError)

export const getReconcileVirtualOwnershipUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ReconcileVirtualOwnershipParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/ledger/virtual/${environment}/reconcile?${stringifiedParams}` : `/api/v1/ledger/virtual/${environment}/reconcile`
}

/**
 * @summary Reconcile Environment Virtual Ownership
 */
export const reconcileVirtualOwnership = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ReconcileVirtualOwnershipParams, options?: RequestInit): Promise<reconcileVirtualOwnershipResponse> => {

  const res = await fetch(getReconcileVirtualOwnershipUrl(environment,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: reconcileVirtualOwnershipResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as reconcileVirtualOwnershipResponse
}





export const getReconcileVirtualOwnershipQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ReconcileVirtualOwnershipParams,) => {
    const queryKey = [
    `/api/v1/ledger/virtual/${environment}/reconcile`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof reconcileVirtualOwnership>>, HTTPValidationError>;
    }


export const getReconcileVirtualOwnershipQueryOptions = <TData = Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ReconcileVirtualOwnershipParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getReconcileVirtualOwnershipQueryKey(environment,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof reconcileVirtualOwnership>>> = ({ signal }) => reconcileVirtualOwnership(environment,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError> }
}

export type ReconcileVirtualOwnershipQueryResult = NonNullable<Awaited<ReturnType<typeof reconcileVirtualOwnership>>>
export type ReconcileVirtualOwnershipQueryError = HTTPValidationError


/** @summary Reconcile Environment Virtual Ownership */
export function useReconcileVirtualOwnership<TData = Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: undefined |  ReconcileVirtualOwnershipParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof reconcileVirtualOwnership>>,
          TError,
          Awaited<ReturnType<typeof reconcileVirtualOwnership>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError> }
/** @summary Reconcile Environment Virtual Ownership */
export function useReconcileVirtualOwnership<TData = Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ReconcileVirtualOwnershipParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof reconcileVirtualOwnership>>,
          TError,
          Awaited<ReturnType<typeof reconcileVirtualOwnership>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError> }
/** @summary Reconcile Environment Virtual Ownership */
export function useReconcileVirtualOwnership<TData = Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ReconcileVirtualOwnershipParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError> }
/** @summary Reconcile Environment Virtual Ownership */
export function useReconcileVirtualOwnership<TData = Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ReconcileVirtualOwnershipParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError> } {

  const queryOptions = getReconcileVirtualOwnershipQueryOptions(environment,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof reconcileVirtualOwnership>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type registerRulePackResponse200 = {
  data: ValidatedRulePackResponse
  status: 200
}

export type registerRulePackResponse409 = {
  data: void
  status: 409
}

export type registerRulePackResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type registerRulePackResponseSuccess = (registerRulePackResponse200) & {
  headers: Headers;
};
export type registerRulePackResponseError = (registerRulePackResponse409 | registerRulePackResponse422) & {
  headers: Headers;
};

export type registerRulePackResponse = (registerRulePackResponseSuccess | registerRulePackResponseError)

export const getRegisterRulePackUrl = () => {




  return `/api/v1/rule-packs`
}

/**
 * @summary Register Rule Pack
 */
export const registerRulePack = async (rulePackSubmitRequest: RulePackSubmitRequest, options?: RequestInit): Promise<registerRulePackResponse> => {

  const res = await fetch(getRegisterRulePackUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(rulePackSubmitRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: registerRulePackResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as registerRulePackResponse
}





export const getRegisterRulePackMutationKey = () => ['registerRulePack'] as const;

export const getRegisterRulePackMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof registerRulePack>>, TError,RegisterRulePackMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof registerRulePack>>, TError,RegisterRulePackMutationVariables, TContext> => {

const mutationKey = getRegisterRulePackMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof registerRulePack>>, RegisterRulePackMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  registerRulePack(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RegisterRulePackMutationResult = NonNullable<Awaited<ReturnType<typeof registerRulePack>>>
    export type RegisterRulePackMutationBody = RulePackSubmitRequest
    export type RegisterRulePackMutationError = void | HTTPValidationError
    export type RegisterRulePackMutationVariables = {data: RulePackSubmitRequest}

    /** @summary Register Rule Pack */
export const useRegisterRulePack = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof registerRulePack>>, TError,RegisterRulePackMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof registerRulePack>>,
        TError,
        RegisterRulePackMutationVariables,
        TContext
      > => {
      return useMutation(getRegisterRulePackMutationOptions(options), queryClient);
    }

export type getRulePackResponse200 = {
  data: ValidatedRulePackResponse
  status: 200
}

export type getRulePackResponse404 = {
  data: void
  status: 404
}

export type getRulePackResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getRulePackResponseSuccess = (getRulePackResponse200) & {
  headers: Headers;
};
export type getRulePackResponseError = (getRulePackResponse404 | getRulePackResponse422) & {
  headers: Headers;
};

export type getRulePackResponse = (getRulePackResponseSuccess | getRulePackResponseError)

export const getGetRulePackUrl = (packId: string,
    contentHash: string,) => {




  return `/api/v1/rule-packs/${packId}/${contentHash}`
}

/**
 * @summary Fetch Rule Pack
 */
export const getRulePack = async (packId: string,
    contentHash: string, options?: RequestInit): Promise<getRulePackResponse> => {

  const res = await fetch(getGetRulePackUrl(packId,contentHash),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getRulePackResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getRulePackResponse
}





export const getGetRulePackQueryKey = (packId: string,
    contentHash: string,) => {
    const queryKey = [
    `/api/v1/rule-packs/${packId}/${contentHash}`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getRulePack>>, void | HTTPValidationError>;
    }


export const getGetRulePackQueryOptions = <TData = Awaited<ReturnType<typeof getRulePack>>, TError = void | HTTPValidationError>(packId: string,
    contentHash: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getRulePack>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetRulePackQueryKey(packId,contentHash);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getRulePack>>> = ({ signal }) => getRulePack(packId,contentHash, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: packId !== null && packId !== undefined && contentHash !== null && contentHash !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getRulePack>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getRulePack>>, TError> }
}

export type GetRulePackQueryResult = NonNullable<Awaited<ReturnType<typeof getRulePack>>>
export type GetRulePackQueryError = void | HTTPValidationError


/** @summary Fetch Rule Pack */
export function useGetRulePack<TData = Awaited<ReturnType<typeof getRulePack>>, TError = void | HTTPValidationError>(
 packId: string,
    contentHash: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getRulePack>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getRulePack>>,
          TError,
          Awaited<ReturnType<typeof getRulePack>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getRulePack>>, TError> }
/** @summary Fetch Rule Pack */
export function useGetRulePack<TData = Awaited<ReturnType<typeof getRulePack>>, TError = void | HTTPValidationError>(
 packId: string,
    contentHash: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getRulePack>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getRulePack>>,
          TError,
          Awaited<ReturnType<typeof getRulePack>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getRulePack>>, TError> }
/** @summary Fetch Rule Pack */
export function useGetRulePack<TData = Awaited<ReturnType<typeof getRulePack>>, TError = void | HTTPValidationError>(
 packId: string,
    contentHash: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getRulePack>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getRulePack>>, TError> }
/** @summary Fetch Rule Pack */
export function useGetRulePack<TData = Awaited<ReturnType<typeof getRulePack>>, TError = void | HTTPValidationError>(
 packId: string,
    contentHash: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getRulePack>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getRulePack>>, TError> } {

  const queryOptions = getGetRulePackQueryOptions(packId,contentHash,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getRulePack>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type createPortfolioConfigResponse200 = {
  data: CanonicalPortfolioResponse
  status: 200
}

export type createPortfolioConfigResponse409 = {
  data: void
  status: 409
}

export type createPortfolioConfigResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type createPortfolioConfigResponseSuccess = (createPortfolioConfigResponse200) & {
  headers: Headers;
};
export type createPortfolioConfigResponseError = (createPortfolioConfigResponse409 | createPortfolioConfigResponse422) & {
  headers: Headers;
};

export type createPortfolioConfigResponse = (createPortfolioConfigResponseSuccess | createPortfolioConfigResponseError)

export const getCreatePortfolioConfigUrl = () => {




  return `/api/v1/sleeves`
}

/**
 * @summary Create Sleeve Config
 */
export const createPortfolioConfig = async (portfolioValidateRequest: PortfolioValidateRequest, options?: RequestInit): Promise<createPortfolioConfigResponse> => {

  const res = await fetch(getCreatePortfolioConfigUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(portfolioValidateRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: createPortfolioConfigResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as createPortfolioConfigResponse
}





export const getCreatePortfolioConfigMutationKey = () => ['createPortfolioConfig'] as const;

export const getCreatePortfolioConfigMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createPortfolioConfig>>, TError,CreatePortfolioConfigMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof createPortfolioConfig>>, TError,CreatePortfolioConfigMutationVariables, TContext> => {

const mutationKey = getCreatePortfolioConfigMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof createPortfolioConfig>>, CreatePortfolioConfigMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  createPortfolioConfig(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CreatePortfolioConfigMutationResult = NonNullable<Awaited<ReturnType<typeof createPortfolioConfig>>>
    export type CreatePortfolioConfigMutationBody = PortfolioValidateRequest
    export type CreatePortfolioConfigMutationError = void | HTTPValidationError
    export type CreatePortfolioConfigMutationVariables = {data: PortfolioValidateRequest}

    /** @summary Create Sleeve Config */
export const useCreatePortfolioConfig = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createPortfolioConfig>>, TError,CreatePortfolioConfigMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof createPortfolioConfig>>,
        TError,
        CreatePortfolioConfigMutationVariables,
        TContext
      > => {
      return useMutation(getCreatePortfolioConfigMutationOptions(options), queryClient);
    }

export type getPassiveDefaultSleeveTemplateResponse200 = {
  data: CanonicalPortfolioResponse
  status: 200
}

export type getPassiveDefaultSleeveTemplateResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getPassiveDefaultSleeveTemplateResponseSuccess = (getPassiveDefaultSleeveTemplateResponse200) & {
  headers: Headers;
};
export type getPassiveDefaultSleeveTemplateResponseError = (getPassiveDefaultSleeveTemplateResponse422) & {
  headers: Headers;
};

export type getPassiveDefaultSleeveTemplateResponse = (getPassiveDefaultSleeveTemplateResponseSuccess | getPassiveDefaultSleeveTemplateResponseError)

export const getGetPassiveDefaultSleeveTemplateUrl = () => {




  return `/api/v1/sleeves/default-template`
}

/**
 * @summary Passive Default Template
 */
export const getPassiveDefaultSleeveTemplate = async (passiveDefaultRequest: PassiveDefaultRequest, options?: RequestInit): Promise<getPassiveDefaultSleeveTemplateResponse> => {

  const res = await fetch(getGetPassiveDefaultSleeveTemplateUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(passiveDefaultRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getPassiveDefaultSleeveTemplateResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getPassiveDefaultSleeveTemplateResponse
}





export const getGetPassiveDefaultSleeveTemplateMutationKey = () => ['getPassiveDefaultSleeveTemplate'] as const;

export const getGetPassiveDefaultSleeveTemplateMutationOptions = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof getPassiveDefaultSleeveTemplate>>, TError,GetPassiveDefaultSleeveTemplateMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof getPassiveDefaultSleeveTemplate>>, TError,GetPassiveDefaultSleeveTemplateMutationVariables, TContext> => {

const mutationKey = getGetPassiveDefaultSleeveTemplateMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof getPassiveDefaultSleeveTemplate>>, GetPassiveDefaultSleeveTemplateMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  getPassiveDefaultSleeveTemplate(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type GetPassiveDefaultSleeveTemplateMutationResult = NonNullable<Awaited<ReturnType<typeof getPassiveDefaultSleeveTemplate>>>
    export type GetPassiveDefaultSleeveTemplateMutationBody = PassiveDefaultRequest
    export type GetPassiveDefaultSleeveTemplateMutationError = HTTPValidationError
    export type GetPassiveDefaultSleeveTemplateMutationVariables = {data: PassiveDefaultRequest}

    /** @summary Passive Default Template */
export const useGetPassiveDefaultSleeveTemplate = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof getPassiveDefaultSleeveTemplate>>, TError,GetPassiveDefaultSleeveTemplateMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof getPassiveDefaultSleeveTemplate>>,
        TError,
        GetPassiveDefaultSleeveTemplateMutationVariables,
        TContext
      > => {
      return useMutation(getGetPassiveDefaultSleeveTemplateMutationOptions(options), queryClient);
    }

export type validatePortfolioConfigResponse200 = {
  data: CanonicalPortfolioResponse
  status: 200
}

export type validatePortfolioConfigResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type validatePortfolioConfigResponseSuccess = (validatePortfolioConfigResponse200) & {
  headers: Headers;
};
export type validatePortfolioConfigResponseError = (validatePortfolioConfigResponse422) & {
  headers: Headers;
};

export type validatePortfolioConfigResponse = (validatePortfolioConfigResponseSuccess | validatePortfolioConfigResponseError)

export const getValidatePortfolioConfigUrl = () => {




  return `/api/v1/sleeves/validate`
}

/**
 * @summary Validate Sleeve Config
 */
export const validatePortfolioConfig = async (portfolioValidateRequest: PortfolioValidateRequest, options?: RequestInit): Promise<validatePortfolioConfigResponse> => {

  const res = await fetch(getValidatePortfolioConfigUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(portfolioValidateRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: validatePortfolioConfigResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as validatePortfolioConfigResponse
}





export const getValidatePortfolioConfigMutationKey = () => ['validatePortfolioConfig'] as const;

export const getValidatePortfolioConfigMutationOptions = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof validatePortfolioConfig>>, TError,ValidatePortfolioConfigMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof validatePortfolioConfig>>, TError,ValidatePortfolioConfigMutationVariables, TContext> => {

const mutationKey = getValidatePortfolioConfigMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof validatePortfolioConfig>>, ValidatePortfolioConfigMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  validatePortfolioConfig(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ValidatePortfolioConfigMutationResult = NonNullable<Awaited<ReturnType<typeof validatePortfolioConfig>>>
    export type ValidatePortfolioConfigMutationBody = PortfolioValidateRequest
    export type ValidatePortfolioConfigMutationError = HTTPValidationError
    export type ValidatePortfolioConfigMutationVariables = {data: PortfolioValidateRequest}

    /** @summary Validate Sleeve Config */
export const useValidatePortfolioConfig = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof validatePortfolioConfig>>, TError,ValidatePortfolioConfigMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof validatePortfolioConfig>>,
        TError,
        ValidatePortfolioConfigMutationVariables,
        TContext
      > => {
      return useMutation(getValidatePortfolioConfigMutationOptions(options), queryClient);
    }

export type getPortfolioConfigResponse200 = {
  data: CanonicalPortfolioResponse
  status: 200
}

export type getPortfolioConfigResponse404 = {
  data: void
  status: 404
}

export type getPortfolioConfigResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getPortfolioConfigResponseSuccess = (getPortfolioConfigResponse200) & {
  headers: Headers;
};
export type getPortfolioConfigResponseError = (getPortfolioConfigResponse404 | getPortfolioConfigResponse422) & {
  headers: Headers;
};

export type getPortfolioConfigResponse = (getPortfolioConfigResponseSuccess | getPortfolioConfigResponseError)

export const getGetPortfolioConfigUrl = (portfolioId: string,
    contentHash: string,) => {




  return `/api/v1/sleeves/${portfolioId}/${contentHash}`
}

/**
 * @summary Fetch Sleeve Config
 */
export const getPortfolioConfig = async (portfolioId: string,
    contentHash: string, options?: RequestInit): Promise<getPortfolioConfigResponse> => {

  const res = await fetch(getGetPortfolioConfigUrl(portfolioId,contentHash),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getPortfolioConfigResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getPortfolioConfigResponse
}





export const getGetPortfolioConfigQueryKey = (portfolioId: string,
    contentHash: string,) => {
    const queryKey = [
    `/api/v1/sleeves/${portfolioId}/${contentHash}`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getPortfolioConfig>>, void | HTTPValidationError>;
    }


export const getGetPortfolioConfigQueryOptions = <TData = Awaited<ReturnType<typeof getPortfolioConfig>>, TError = void | HTTPValidationError>(portfolioId: string,
    contentHash: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPortfolioConfig>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetPortfolioConfigQueryKey(portfolioId,contentHash);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getPortfolioConfig>>> = ({ signal }) => getPortfolioConfig(portfolioId,contentHash, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: portfolioId !== null && portfolioId !== undefined && contentHash !== null && contentHash !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getPortfolioConfig>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPortfolioConfig>>, TError> }
}

export type GetPortfolioConfigQueryResult = NonNullable<Awaited<ReturnType<typeof getPortfolioConfig>>>
export type GetPortfolioConfigQueryError = void | HTTPValidationError


/** @summary Fetch Sleeve Config */
export function useGetPortfolioConfig<TData = Awaited<ReturnType<typeof getPortfolioConfig>>, TError = void | HTTPValidationError>(
 portfolioId: string,
    contentHash: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPortfolioConfig>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getPortfolioConfig>>,
          TError,
          Awaited<ReturnType<typeof getPortfolioConfig>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPortfolioConfig>>, TError> }
/** @summary Fetch Sleeve Config */
export function useGetPortfolioConfig<TData = Awaited<ReturnType<typeof getPortfolioConfig>>, TError = void | HTTPValidationError>(
 portfolioId: string,
    contentHash: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPortfolioConfig>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getPortfolioConfig>>,
          TError,
          Awaited<ReturnType<typeof getPortfolioConfig>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPortfolioConfig>>, TError> }
/** @summary Fetch Sleeve Config */
export function useGetPortfolioConfig<TData = Awaited<ReturnType<typeof getPortfolioConfig>>, TError = void | HTTPValidationError>(
 portfolioId: string,
    contentHash: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPortfolioConfig>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPortfolioConfig>>, TError> }
/** @summary Fetch Sleeve Config */
export function useGetPortfolioConfig<TData = Awaited<ReturnType<typeof getPortfolioConfig>>, TError = void | HTTPValidationError>(
 portfolioId: string,
    contentHash: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPortfolioConfig>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPortfolioConfig>>, TError> } {

  const queryOptions = getGetPortfolioConfigQueryOptions(portfolioId,contentHash,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPortfolioConfig>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type getStatusResponse200 = {
  data: Status
  status: 200
}

export type getStatusResponseSuccess = (getStatusResponse200) & {
  headers: Headers;
};
;

export type getStatusResponse = (getStatusResponseSuccess)

export const getGetStatusUrl = () => {




  return `/api/v1/status`
}

/**
 * @summary Status
 */
export const getStatus = async ( options?: RequestInit): Promise<getStatusResponse> => {

  const res = await fetch(getGetStatusUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getStatusResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getStatusResponse
}





export const getGetStatusQueryKey = () => {
    const queryKey = [
    `/api/v1/status`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getStatus>>, unknown>;
    }


export const getGetStatusQueryOptions = <TData = Awaited<ReturnType<typeof getStatus>>, TError = unknown>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getStatus>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetStatusQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getStatus>>> = ({ signal }) => getStatus({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getStatus>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getStatus>>, TError> }
}

export type GetStatusQueryResult = NonNullable<Awaited<ReturnType<typeof getStatus>>>
export type GetStatusQueryError = unknown


/** @summary Status */
export function useGetStatus<TData = Awaited<ReturnType<typeof getStatus>>, TError = unknown>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getStatus>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getStatus>>,
          TError,
          Awaited<ReturnType<typeof getStatus>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getStatus>>, TError> }
/** @summary Status */
export function useGetStatus<TData = Awaited<ReturnType<typeof getStatus>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getStatus>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getStatus>>,
          TError,
          Awaited<ReturnType<typeof getStatus>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getStatus>>, TError> }
/** @summary Status */
export function useGetStatus<TData = Awaited<ReturnType<typeof getStatus>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getStatus>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getStatus>>, TError> }
/** @summary Status */
export function useGetStatus<TData = Awaited<ReturnType<typeof getStatus>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getStatus>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getStatus>>, TError> } {

  const queryOptions = getGetStatusQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getStatus>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type compileStrategyDslResponse200 = {
  data: CompiledStrategyIrResponse
  status: 200
}

export type compileStrategyDslResponse409 = {
  data: void
  status: 409
}

export type compileStrategyDslResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type compileStrategyDslResponseSuccess = (compileStrategyDslResponse200) & {
  headers: Headers;
};
export type compileStrategyDslResponseError = (compileStrategyDslResponse409 | compileStrategyDslResponse422) & {
  headers: Headers;
};

export type compileStrategyDslResponse = (compileStrategyDslResponseSuccess | compileStrategyDslResponseError)

export const getCompileStrategyDslUrl = () => {




  return `/api/v1/strategy-dsl/compile`
}

/**
 * @summary Compile Strategy Dsl Route
 */
export const compileStrategyDsl = async (strategyDslCompileRequest: StrategyDslCompileRequest, options?: RequestInit): Promise<compileStrategyDslResponse> => {

  const res = await fetch(getCompileStrategyDslUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(strategyDslCompileRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: compileStrategyDslResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as compileStrategyDslResponse
}





export const getCompileStrategyDslMutationKey = () => ['compileStrategyDsl'] as const;

export const getCompileStrategyDslMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof compileStrategyDsl>>, TError,CompileStrategyDslMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof compileStrategyDsl>>, TError,CompileStrategyDslMutationVariables, TContext> => {

const mutationKey = getCompileStrategyDslMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof compileStrategyDsl>>, CompileStrategyDslMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  compileStrategyDsl(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CompileStrategyDslMutationResult = NonNullable<Awaited<ReturnType<typeof compileStrategyDsl>>>
    export type CompileStrategyDslMutationBody = StrategyDslCompileRequest
    export type CompileStrategyDslMutationError = void | HTTPValidationError
    export type CompileStrategyDslMutationVariables = {data: StrategyDslCompileRequest}

    /** @summary Compile Strategy Dsl Route */
export const useCompileStrategyDsl = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof compileStrategyDsl>>, TError,CompileStrategyDslMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof compileStrategyDsl>>,
        TError,
        CompileStrategyDslMutationVariables,
        TContext
      > => {
      return useMutation(getCompileStrategyDslMutationOptions(options), queryClient);
    }
