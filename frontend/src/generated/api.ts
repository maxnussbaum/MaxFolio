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

export type AccountCreateRequestEnvironment = typeof AccountCreateRequestEnvironment[keyof typeof AccountCreateRequestEnvironment];


export const AccountCreateRequestEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type AccountCreateRequestHistoryCompleteness = typeof AccountCreateRequestHistoryCompleteness[keyof typeof AccountCreateRequestHistoryCompleteness];


export const AccountCreateRequestHistoryCompleteness = {
  complete: 'complete',
  partial: 'partial',
  missing_gap: 'missing_gap',
  unverified: 'unverified',
} as const;

export type AccountCreateRequestPermissionLevel = typeof AccountCreateRequestPermissionLevel[keyof typeof AccountCreateRequestPermissionLevel];


export const AccountCreateRequestPermissionLevel = {
  read_only: 'read_only',
  observation_only: 'observation_only',
  paper_simulation: 'paper_simulation',
} as const;

export interface AccountCreateRequest {
  /**
     * @minLength 1
     * @maxLength 128
     */
  account_id: string;
  /**
     * @minLength 3
     * @maxLength 8
     */
  base_currency?: string;
  environment?: AccountCreateRequestEnvironment;
  group_id?: string | null;
  history_completeness?: AccountCreateRequestHistoryCompleteness;
  /**
     * @minLength 1
     * @maxLength 128
     */
  label: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  owner_id: string;
  permission_level?: AccountCreateRequestPermissionLevel;
  provider_id?: string;
  tax_type_id?: string;
}

export type AccountDTOEnvironment = typeof AccountDTOEnvironment[keyof typeof AccountDTOEnvironment];


export const AccountDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type AccountDTOHistoryCompleteness = typeof AccountDTOHistoryCompleteness[keyof typeof AccountDTOHistoryCompleteness];


export const AccountDTOHistoryCompleteness = {
  complete: 'complete',
  partial: 'partial',
  missing_gap: 'missing_gap',
  unverified: 'unverified',
} as const;

export type AccountDTOPermissionLevel = typeof AccountDTOPermissionLevel[keyof typeof AccountDTOPermissionLevel];


export const AccountDTOPermissionLevel = {
  read_only: 'read_only',
  observation_only: 'observation_only',
  paper_simulation: 'paper_simulation',
} as const;

export interface AccountDTO {
  account_id: string;
  base_currency: string;
  created_at: string;
  environment: AccountDTOEnvironment;
  group_id: string | null;
  history_completeness: AccountDTOHistoryCompleteness;
  label: string;
  last_synced_at: string | null;
  owner_id: string;
  permission_level: AccountDTOPermissionLevel;
  provider_id: string;
  read_only: boolean;
  tax_type_id: string;
}

export type AccountEligibilityCheckRequestOrderType = typeof AccountEligibilityCheckRequestOrderType[keyof typeof AccountEligibilityCheckRequestOrderType];


export const AccountEligibilityCheckRequestOrderType = {
  market: 'market',
  limit: 'limit',
} as const;

export interface AccountEligibilityCheckRequest {
  execution_mode?: string;
  expected_price?: string;
  limit_price?: string | null;
  order_type?: AccountEligibilityCheckRequestOrderType;
  provider_id?: string | null;
  quantity?: string;
  symbol?: string;
}

export interface AccountEligibilityCheckResponse {
  account_id: string;
  eligible: boolean;
  manual_fallback_guidance?: string | null;
  provider_id: string;
  reasons: string[];
  template_version: string;
}

export type AccountGroupCreateRequestDefaultEnvironment = typeof AccountGroupCreateRequestDefaultEnvironment[keyof typeof AccountGroupCreateRequestDefaultEnvironment];


export const AccountGroupCreateRequestDefaultEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface AccountGroupCreateRequest {
  default_environment?: AccountGroupCreateRequestDefaultEnvironment;
  /** @maxLength 512 */
  description?: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  group_id: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  name: string;
  read_only_constraint?: boolean;
}

export type AccountGroupDTODefaultEnvironment = typeof AccountGroupDTODefaultEnvironment[keyof typeof AccountGroupDTODefaultEnvironment];


export const AccountGroupDTODefaultEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface AccountGroupDTO {
  created_at: string;
  default_environment: AccountGroupDTODefaultEnvironment;
  description: string;
  group_id: string;
  name: string;
  read_only_constraint: boolean;
}

export interface AdapterPinDTO {
  account_id: string;
  fixture_replay_hash: string;
  pin_id: string;
  pinned_at: string;
  pinned_by: string;
  pinned_version: string;
  provider_id: string;
  template_pack_hash: string;
}

export interface AdapterPinRequest {
  /**
     * @minLength 1
     * @maxLength 128
     */
  pinned_by?: string;
  provider_id?: string | null;
}

export interface CashBalanceItem {
  account_id: string;
  amount: string;
  currency?: string;
}

export interface AggregateAccountsRequest {
  account_ids?: string[];
  base_currency?: string;
  cash_balances?: CashBalanceItem[];
  group_id?: string | null;
}

export interface AggregatedSymbolDTO {
  account_ids: string[];
  symbol: string;
  total_market_value: string;
  total_quantity: string;
}

export type AggregateAccountsResponseBySymbol = {[key: string]: AggregatedSymbolDTO};

export interface AggregateAccountsResponse {
  base_currency: string;
  by_symbol: AggregateAccountsResponseBySymbol;
  completeness_warnings: string[];
  eligible_for_orders: string[];
  excluded_from_orders: string[];
  included_account_ids: string[];
  proposed_orders_count: number;
  total_cash_value: string;
  total_positions_value: string;
  total_value: string;
}

export type AlertPolicyDTOEnvironment = typeof AlertPolicyDTOEnvironment[keyof typeof AlertPolicyDTOEnvironment];


export const AlertPolicyDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface AlertPolicyDTO {
  allow_critical_during_quiet_hours?: boolean;
  content_hash: string;
  /**
     * @minimum 0
     * @maximum 86400
     */
  dedupe_window_seconds?: number;
  email_enabled?: boolean;
  environment: AlertPolicyDTOEnvironment;
  /**
     * @minimum 1
     * @maximum 1000
     */
  escalation_threshold_count?: number;
  /**
     * @minimum 10
     * @maximum 86400
     */
  heartbeat_timeout_seconds?: number;
  /**
     * @minLength 1
     * @maxLength 64
     */
  policy_version?: string;
  posthog_enabled?: boolean;
  /**
     * @minimum 0
     * @maximum 23
     */
  quiet_hours_end_utc?: number;
  /**
     * @minimum 0
     * @maximum 23
     */
  quiet_hours_start_utc?: number;
  updated_at: string;
}

export type AlertPolicyInputDTOEnvironment = typeof AlertPolicyInputDTOEnvironment[keyof typeof AlertPolicyInputDTOEnvironment];


export const AlertPolicyInputDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface AlertPolicyInputDTO {
  allow_critical_during_quiet_hours?: boolean;
  /**
     * @minimum 0
     * @maximum 86400
     */
  dedupe_window_seconds?: number;
  email_enabled?: boolean;
  environment: AlertPolicyInputDTOEnvironment;
  /**
     * @minimum 1
     * @maximum 1000
     */
  escalation_threshold_count?: number;
  /**
     * @minimum 10
     * @maximum 86400
     */
  heartbeat_timeout_seconds?: number;
  /**
     * @minLength 1
     * @maxLength 64
     */
  policy_version?: string;
  posthog_enabled?: boolean;
  /**
     * @minimum 0
     * @maximum 23
     */
  quiet_hours_end_utc?: number;
  /**
     * @minimum 0
     * @maximum 23
     */
  quiet_hours_start_utc?: number;
}

export type AllocationTemplateRecordResponseFormat = typeof AllocationTemplateRecordResponseFormat[keyof typeof AllocationTemplateRecordResponseFormat];


export const AllocationTemplateRecordResponseFormat = {
  toml: 'toml',
  json: 'json',
  yaml: 'yaml',
} as const;

export interface WeightInput {
  scale: number;
  value: string;
}

export type TargetExposureResponseKind = typeof TargetExposureResponseKind[keyof typeof TargetExposureResponseKind];


export const TargetExposureResponseKind = {
  instrument: 'instrument',
  cash_reserve: 'cash_reserve',
  role: 'role',
} as const;

export interface TargetExposureResponse {
  instrument_class?: string | null;
  key: string;
  kind: TargetExposureResponseKind;
  role?: string | null;
  source_node_ids: string[];
  weight: WeightInput;
}

export type CompiledAllocationTreeResponseRoundingPolicy = { [key: string]: unknown };

export interface CompiledAllocationTreeResponse {
  cash_buffer_weight?: WeightInput | null;
  cloned_from_hash?: string | null;
  cloned_from_template_id?: string | null;
  cloned_from_version?: string | null;
  content_hash: string;
  effective_scale: number;
  exposures: TargetExposureResponse[];
  is_synthetic_template: boolean;
  look_through_exposures?: TargetExposureResponse[] | null;
  max_depth: number;
  rounding_policy: CompiledAllocationTreeResponseRoundingPolicy;
  sleeve_default: boolean;
  template_id: string;
  unbound_roles: string[];
  version: string;
}

export interface AllocationTemplateRecordResponse {
  cloned_from_hash?: string | null;
  cloned_from_template_id?: string | null;
  cloned_from_version?: string | null;
  compiled: CompiledAllocationTreeResponse;
  content_hash: string;
  created_at: string;
  format: AllocationTemplateRecordResponseFormat;
  id: string;
  is_synthetic_template: boolean;
  name: string;
  provenance_source: string;
  template_id: string;
  version: string;
}

export type AllocationTreeCloneRequestOverrideChildren = { [key: string]: unknown }[] | null;

export type AllocationTreeCloneRequestSourceFormat = typeof AllocationTreeCloneRequestSourceFormat[keyof typeof AllocationTreeCloneRequestSourceFormat];


export const AllocationTreeCloneRequestSourceFormat = {
  toml: 'toml',
  json: 'json',
  yaml: 'yaml',
} as const;

export interface AllocationTreeCloneRequest {
  new_name?: string | null;
  new_template_id: string;
  new_version: string;
  override_children?: AllocationTreeCloneRequestOverrideChildren;
  persist?: boolean;
  source_format?: AllocationTreeCloneRequestSourceFormat;
  source_raw?: string | null;
  source_template_id?: string | null;
  source_version?: string | null;
}

export type AllocationTreeCompileRequestFormat = typeof AllocationTreeCompileRequestFormat[keyof typeof AllocationTreeCompileRequestFormat];


export const AllocationTreeCompileRequestFormat = {
  toml: 'toml',
  json: 'json',
  yaml: 'yaml',
} as const;

export type AllocationTreeCompileRequestLookThrough = {[key: string]: [string, WeightInput][]} | null;

export interface RoleBindingInput {
  instrument_class: string;
  symbol: string;
}

export type AllocationTreeCompileRequestRoleBindings = {[key: string]: RoleBindingInput} | null;

export type TreeRoundingPolicyInputKind = typeof TreeRoundingPolicyInputKind[keyof typeof TreeRoundingPolicyInputKind];


export const TreeRoundingPolicyInputKind = {
  exact: 'exact',
  largest_remainder: 'largest_remainder',
} as const;

export interface TreeRoundingPolicyInput {
  kind?: TreeRoundingPolicyInputKind;
  target_scale?: number | null;
}

export interface AllocationTreeCompileRequest {
  format?: AllocationTreeCompileRequestFormat;
  look_through?: AllocationTreeCompileRequestLookThrough;
  /**
     * @minimum 1
     * @maximum 65535
     */
  max_depth?: number;
  persist?: boolean;
  raw: string;
  role_bindings?: AllocationTreeCompileRequestRoleBindings;
  rounding?: TreeRoundingPolicyInput | null;
}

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

export interface ApproveDeploymentGateRequestDTO {
  confirmation_phrase: string;
}

export interface AuthSessionDTO {
  client_label: string;
  created_at: string;
  expires_at: string;
  is_remote: boolean;
  reauthenticated_at: string;
  revoked_at?: string | null;
  session_id: string;
}

export type BackfillInputDTOGranularity = typeof BackfillInputDTOGranularity[keyof typeof BackfillInputDTOGranularity];


export const BackfillInputDTOGranularity = {
  daily: 'daily',
  minute_1: 'minute_1',
  minute_5: 'minute_5',
  hour_1: 'hour_1',
} as const;

export interface BackfillInputDTO {
  chunk_days?: number;
  end_date: string;
  granularity?: BackfillInputDTOGranularity;
  idempotency_key: string;
  instrument_ids: string[];
  intraday_justification?: string | null;
  manifest_hash: string;
  processed_at: string;
  provider_id: string;
  run_id: string;
  start_date: string;
}

export type BackfillRunDTOCheckpointsItem = { [key: string]: unknown };

export interface BackfillRunDTO {
  bars_ingested: number;
  checkpoints: BackfillRunDTOCheckpointsItem[];
  chunks_completed: number;
  chunks_total: number;
  conflicts_detected: number;
  end_date: string;
  granularity: string;
  idempotency_key: string;
  provider_id: string;
  quarantined_count: number;
  run_id: string;
  start_date: string;
  status: string;
}

export type BackupPolicyDTOCipherSuite = typeof BackupPolicyDTOCipherSuite[keyof typeof BackupPolicyDTOCipherSuite];


export const BackupPolicyDTOCipherSuite = {
  'aes-256-gcm': 'aes-256-gcm',
  'chacha20-poly1305': 'chacha20-poly1305',
} as const;

export type BackupPolicyDTODestinationsItem = { [key: string]: unknown };

export type BackupPolicyDTOEnvironment = typeof BackupPolicyDTOEnvironment[keyof typeof BackupPolicyDTOEnvironment];


export const BackupPolicyDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type BackupPolicyDTORpoTier = typeof BackupPolicyDTORpoTier[keyof typeof BackupPolicyDTORpoTier];


export const BackupPolicyDTORpoTier = {
  standard: 'standard',
  enhanced: 'enhanced',
  pitr: 'pitr',
} as const;

export interface BackupPolicyDTO {
  chunk_size_bytes: number;
  cipher_suite: BackupPolicyDTOCipherSuite;
  destinations: BackupPolicyDTODestinationsItem[];
  environment: BackupPolicyDTOEnvironment;
  file_mounts: string[];
  retention_days: number;
  rpo_tier: BackupPolicyDTORpoTier;
  updated_at: string;
  wal_enabled: boolean;
}

export type BackupPolicyInputCipherSuite = typeof BackupPolicyInputCipherSuite[keyof typeof BackupPolicyInputCipherSuite];


export const BackupPolicyInputCipherSuite = {
  'aes-256-gcm': 'aes-256-gcm',
  'chacha20-poly1305': 'chacha20-poly1305',
} as const;

export type BackupPolicyInputDestinationsItem = { [key: string]: unknown };

export type BackupPolicyInputEnvironment = typeof BackupPolicyInputEnvironment[keyof typeof BackupPolicyInputEnvironment];


export const BackupPolicyInputEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type BackupPolicyInputRpoTier = typeof BackupPolicyInputRpoTier[keyof typeof BackupPolicyInputRpoTier];


export const BackupPolicyInputRpoTier = {
  standard: 'standard',
  enhanced: 'enhanced',
  pitr: 'pitr',
} as const;

export interface BackupPolicyInput {
  /**
     * @minimum 1024
     * @maximum 16777216
     */
  chunk_size_bytes?: number;
  cipher_suite?: BackupPolicyInputCipherSuite;
  destinations?: BackupPolicyInputDestinationsItem[];
  environment: BackupPolicyInputEnvironment;
  file_mounts?: string[];
  /**
     * @minimum 1
     * @maximum 3650
     */
  retention_days?: number;
  rpo_tier?: BackupPolicyInputRpoTier;
  wal_enabled?: boolean;
}

export type BackupRecordDTOCipherSuite = typeof BackupRecordDTOCipherSuite[keyof typeof BackupRecordDTOCipherSuite];


export const BackupRecordDTOCipherSuite = {
  'aes-256-gcm': 'aes-256-gcm',
  'chacha20-poly1305': 'chacha20-poly1305',
} as const;

export type BackupRecordDTODestinationStatusesItem = { [key: string]: unknown };

export type BackupRecordDTOEnvironment = typeof BackupRecordDTOEnvironment[keyof typeof BackupRecordDTOEnvironment];


export const BackupRecordDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type BackupRecordDTORpoTier = typeof BackupRecordDTORpoTier[keyof typeof BackupRecordDTORpoTier];


export const BackupRecordDTORpoTier = {
  standard: 'standard',
  enhanced: 'enhanced',
  pitr: 'pitr',
} as const;

export type BackupRecordDTOStatus = typeof BackupRecordDTOStatus[keyof typeof BackupRecordDTOStatus];


export const BackupRecordDTOStatus = {
  created: 'created',
  verified: 'verified',
  failed: 'failed',
  rotated: 'rotated',
} as const;

export interface BackupRecordDTO {
  backup_id: string;
  bundle_path: string | null;
  chunk_count: number;
  chunk_size_bytes: number;
  cipher_suite: BackupRecordDTOCipherSuite;
  ciphertext_sha256: string;
  components: string[];
  content_sha256: string;
  created_at: string;
  destination_statuses: BackupRecordDTODestinationStatusesItem[];
  environment: BackupRecordDTOEnvironment;
  kek_id: string;
  manifest_hmac: string;
  rpo_tier: BackupRecordDTORpoTier;
  schema_revision: string;
  source_host: string;
  status: BackupRecordDTOStatus;
  verified_at: string | null;
  wal_lsn: string | null;
  wal_segment: string | null;
}

export interface BalanceBucketsInput {
  base_currency?: string;
  cash_reserve?: string;
  fx_as_of?: string | null;
  fx_rate_to_base?: string | null;
  margin_debt?: string;
  native_amount?: string | null;
  native_currency?: string;
  open_order_reserved?: string;
  settled_cash: string;
}

export interface BootstrapOwnerRequestDTO {
  /**
     * @minLength 12
     * @maxLength 256
     */
  password: string;
  require_auth?: boolean;
}

export interface OwnerAccountStatusDTO {
  auth_required: boolean;
  bootstrap_completed_at?: string | null;
  bootstrapped: boolean;
  locked_until?: string | null;
  reauth_window_seconds: number;
}

export interface BootstrapOwnerResultDTO {
  account: OwnerAccountStatusDTO;
  recovery_codes: string[];
}

export interface CalendarBindingDTO {
  bank_calendar_id: string;
  binding_id: string;
  content_hash: string;
  default_settlement_cutoff_local?: string | null;
  effective_from: string;
  effective_until?: string | null;
  instrument_id: string;
  known_at: string;
  settlement_calendar_id: string;
  /**
     * @minimum 0
     * @maximum 10
     */
  settlement_cycle_days: number;
  timezone: string;
  trading_calendar_id: string;
}

export interface CalendarBindingInputDTO {
  bank_calendar_id: string;
  binding_id: string;
  default_settlement_cutoff_local?: string | null;
  effective_from: string;
  effective_until?: string | null;
  known_at: string;
  settlement_calendar_id: string;
  /**
     * @minimum 0
     * @maximum 10
     */
  settlement_cycle_days: number;
  timezone: string;
  trading_calendar_id: string;
}

export type CalendarDayEntryDTOStatus = typeof CalendarDayEntryDTOStatus[keyof typeof CalendarDayEntryDTOStatus];


export const CalendarDayEntryDTOStatus = {
  open: 'open',
  early_close: 'early_close',
  holiday: 'holiday',
  weekend: 'weekend',
  exceptional_closure: 'exceptional_closure',
} as const;

export type SessionWindowDTOKind = typeof SessionWindowDTOKind[keyof typeof SessionWindowDTOKind];


export const SessionWindowDTOKind = {
  pre_market: 'pre_market',
  regular: 'regular',
  after_hours: 'after_hours',
  auction: 'auction',
  extended: 'extended',
} as const;

export interface SessionWindowDTO {
  close_utc: string;
  kind: SessionWindowDTOKind;
  open_utc: string;
}

export interface CalendarDayEntryDTO {
  reason?: string | null;
  sessions?: SessionWindowDTO[];
  settlement_cutoff_utc?: string | null;
  status: CalendarDayEntryDTOStatus;
}

export type CalendarEventDTOEventKind = typeof CalendarEventDTOEventKind[keyof typeof CalendarEventDTOEventKind];


export const CalendarEventDTOEventKind = {
  macro_release: 'macro_release',
  dividend_ex_date: 'dividend_ex_date',
  dividend_pay_date: 'dividend_pay_date',
  corporate_action: 'corporate_action',
  rebalance_window: 'rebalance_window',
  trading_halt: 'trading_halt',
  exchange_early_close: 'exchange_early_close',
  settlement_holiday: 'settlement_holiday',
  bank_holiday: 'bank_holiday',
  custom: 'custom',
} as const;

export type CalendarEventDTOMetadata = { [key: string]: unknown };

export interface CalendarEventDTO {
  calendar_id?: string | null;
  effective_at: string;
  event_id: string;
  event_kind: CalendarEventDTOEventKind;
  instrument_id?: string | null;
  known_at: string;
  local_date: string;
  metadata: CalendarEventDTOMetadata;
  provenance_hash: string;
  published_at?: string | null;
  source_provider_id: string;
  title: string;
}

export type CalendarEventInputDTOEventKind = typeof CalendarEventInputDTOEventKind[keyof typeof CalendarEventInputDTOEventKind];


export const CalendarEventInputDTOEventKind = {
  macro_release: 'macro_release',
  dividend_ex_date: 'dividend_ex_date',
  dividend_pay_date: 'dividend_pay_date',
  corporate_action: 'corporate_action',
  rebalance_window: 'rebalance_window',
  trading_halt: 'trading_halt',
  exchange_early_close: 'exchange_early_close',
  settlement_holiday: 'settlement_holiday',
  bank_holiday: 'bank_holiday',
  custom: 'custom',
} as const;

export type CalendarEventInputDTOMetadata = { [key: string]: unknown };

export interface CalendarEventInputDTO {
  calendar_id?: string | null;
  effective_at: string;
  event_id: string;
  event_kind: CalendarEventInputDTOEventKind;
  instrument_id?: string | null;
  known_at: string;
  local_date: string;
  metadata?: CalendarEventInputDTOMetadata;
  published_at?: string | null;
  source_provider_id: string;
  title: string;
}

export type CalendarLayerInputDTOCalendarKind = typeof CalendarLayerInputDTOCalendarKind[keyof typeof CalendarLayerInputDTOCalendarKind];


export const CalendarLayerInputDTOCalendarKind = {
  trading: 'trading',
  settlement: 'settlement',
  bank: 'bank',
  exceptional_override: 'exceptional_override',
} as const;

export type CalendarLayerInputDTODays = {[key: string]: CalendarDayEntryDTO};

export type CalendarLayerInputDTOTier = typeof CalendarLayerInputDTOTier[keyof typeof CalendarLayerInputDTOTier];


export const CalendarLayerInputDTOTier = {
  exceptional_override: 'exceptional_override',
  declarative_pack: 'declarative_pack',
  python_adapter: 'python_adapter',
} as const;

export interface CalendarLayerInputDTO {
  calendar_id: string;
  calendar_kind: CalendarLayerInputDTOCalendarKind;
  days: CalendarLayerInputDTODays;
  declared_content_hash?: string | null;
  effective_from: string;
  effective_until: string;
  provenance_source: string;
  schema_version?: string;
  tier: CalendarLayerInputDTOTier;
  tier_id: string;
  timezone: string;
}

export type CalendarSnapshotRecordDTOCalendarKind = typeof CalendarSnapshotRecordDTOCalendarKind[keyof typeof CalendarSnapshotRecordDTOCalendarKind];


export const CalendarSnapshotRecordDTOCalendarKind = {
  trading: 'trading',
  settlement: 'settlement',
  bank: 'bank',
  exceptional_override: 'exceptional_override',
} as const;

export type CalendarSnapshotRecordDTOTier = typeof CalendarSnapshotRecordDTOTier[keyof typeof CalendarSnapshotRecordDTOTier];


export const CalendarSnapshotRecordDTOTier = {
  exceptional_override: 'exceptional_override',
  declarative_pack: 'declarative_pack',
  python_adapter: 'python_adapter',
} as const;

export interface CalendarSnapshotRecordDTO {
  calendar_id: string;
  calendar_kind: CalendarSnapshotRecordDTOCalendarKind;
  content_hash: string;
  effective_from: string;
  effective_until: string;
  provenance_source: string;
  snapshot_id: string;
  tier: CalendarSnapshotRecordDTOTier;
  tier_id: string;
  timezone: string;
}

export interface CanonicalPortfolioResponse {
  canonical_json: string;
  content_hash: string;
}

export type CapabilityCheckRequestAccountPermissions = { [key: string]: unknown };

export type CapabilityCheckRequestBroker = { [key: string]: unknown };

export type CapabilityCheckRequestComplianceAttestation = { [key: string]: unknown } | null;

export type CapabilityCheckRequestCompliancePolicy = { [key: string]: unknown } | null;

export type CapabilityCheckRequestEnvironmentAllowedModesItem = typeof CapabilityCheckRequestEnvironmentAllowedModesItem[keyof typeof CapabilityCheckRequestEnvironmentAllowedModesItem];


export const CapabilityCheckRequestEnvironmentAllowedModesItem = {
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

export type CapabilityCheckRequestEtfWrappersItem = { [key: string]: unknown };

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

export type CapabilityCheckRequestRequired = { [key: string]: unknown };

export type CapabilityCheckRequestUserConfig = { [key: string]: unknown };

export interface CapabilityCheckRequest {
  account_permissions: CapabilityCheckRequestAccountPermissions;
  account_read_only?: boolean;
  broker: CapabilityCheckRequestBroker;
  broker_template_version?: string | null;
  compliance_attestation?: CapabilityCheckRequestComplianceAttestation;
  compliance_policy?: CapabilityCheckRequestCompliancePolicy;
  decision_id?: string | null;
  environment_allowed_modes?: CapabilityCheckRequestEnvironmentAllowedModesItem[];
  etf_wrappers?: CapabilityCheckRequestEtfWrappersItem[];
  execution_mode: CapabilityCheckRequestExecutionMode;
  is_mutating?: boolean;
  manifest_version?: string;
  market_data?: string[];
  required: CapabilityCheckRequestRequired;
  revoked_execution_features?: string[];
  revoked_instruments?: string[];
  risk_models?: string[];
  target_symbols?: string[];
  user_allows_derivatives?: boolean;
  user_allows_leverage_or_shorting?: boolean;
  user_config: CapabilityCheckRequestUserConfig;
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

export interface CapabilityGateRefusalResponse {
  code: string;
  dimension: string;
  message: string;
  requirement_id: string;
}

export interface CapabilityCheckResponse {
  allowed: boolean;
  compliance_policy_hash?: string | null;
  compliance_policy_version?: string | null;
  decision_id?: string | null;
  evaluation_id?: string | null;
  execution_mode: CapabilityCheckResponseExecutionMode;
  manifest_version: string;
  reasons: CapabilityGateRefusalResponse[];
  refusal_codes: string[];
}

export type CapabilityHealthDTOState = typeof CapabilityHealthDTOState[keyof typeof CapabilityHealthDTOState];


export const CapabilityHealthDTOState = {
  healthy: 'healthy',
  degraded: 'degraded',
  unavailable: 'unavailable',
  paused: 'paused',
} as const;

export interface CapabilityHealthDTO {
  blocks_execution: boolean;
  capability_key: string;
  last_checked_at: string;
  optional: boolean;
  reason_code: string | null;
  state: CapabilityHealthDTOState;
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

export type CheckpointDTOEnvironment = typeof CheckpointDTOEnvironment[keyof typeof CheckpointDTOEnvironment];


export const CheckpointDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type CheckpointDTOStatus = typeof CheckpointDTOStatus[keyof typeof CheckpointDTOStatus];


export const CheckpointDTOStatus = {
  running: 'running',
  drained: 'drained',
  paused: 'paused',
  completed: 'completed',
  failed: 'failed',
} as const;

export interface CheckpointDTO {
  completed_steps: string[];
  cursor_key: string;
  drain_requested: boolean;
  environment: CheckpointDTOEnvironment;
  fencing_token: number;
  status: CheckpointDTOStatus;
  step_index: number;
  updated_at: string;
  workflow_id: string;
}

export type ClassifiedImportRowDTOClassification = typeof ClassifiedImportRowDTOClassification[keyof typeof ClassifiedImportRowDTOClassification];


export const ClassifiedImportRowDTOClassification = {
  new: 'new',
  duplicate_in_batch: 'duplicate_in_batch',
  duplicate_existing: 'duplicate_existing',
  invalid: 'invalid',
} as const;

export interface ImportCandidateDTO {
  account_id: string;
  amount: string;
  currency: string;
  external_tx_id?: string | null;
  price?: string | null;
  quantity: string;
  raw_error?: string | null;
  row_index: number;
  symbol?: string | null;
  trade_date: string;
  tx_kind: string;
}

export interface ClassifiedImportRowDTO {
  candidate: ImportCandidateDTO;
  classification: ClassifiedImportRowDTOClassification;
  fingerprint: string;
  reason?: string | null;
  row_index: number;
}

export interface ClearLockdownRequestDTO {
  /**
     * @minLength 1
     * @maxLength 64
     */
  confirmation_phrase: string;
  /**
     * @minLength 1
     * @maxLength 256
     */
  reason: string;
}

export type CompiledStrategyIrResponseIr = { [key: string]: unknown };

export interface CompiledStrategyIrResponse {
  content_hash: string;
  ir: CompiledStrategyIrResponseIr;
  strategy_id: string;
  version: string;
}

export interface ConfigFieldOption {
  description?: string | null;
  /** @minLength 1 */
  label: string;
  /** @minLength 1 */
  value: string;
}

export type ConfigFieldSchemaFieldType = typeof ConfigFieldSchemaFieldType[keyof typeof ConfigFieldSchemaFieldType];


export const ConfigFieldSchemaFieldType = {
  number: 'number',
  integer: 'integer',
  percent_bps: 'percent_bps',
  boolean: 'boolean',
  select: 'select',
  text: 'text',
  symbol_list: 'symbol_list',
} as const;

export interface ConfigFieldSchema {
  /** @minLength 1 */
  default_rationale: string;
  default_value: string | number | boolean | string[];
  field_type: ConfigFieldSchemaFieldType;
  formula_id?: string | null;
  glossary_ids?: string[];
  /** @minLength 1 */
  key: string;
  /** @minLength 1 */
  label: string;
  max_length?: number | null;
  max_value?: number | null;
  min_length?: number | null;
  min_value?: number | null;
  options?: ConfigFieldOption[];
  pattern?: string | null;
  /** @minLength 1 */
  plain_help: string;
  required?: boolean;
  /** @minLength 1 */
  section_id: string;
  step?: number | null;
  technical_note?: string | null;
  uncertainty_note?: string | null;
}

export interface FormulaVariable {
  /** @minLength 1 */
  meaning: string;
  /** @minLength 1 */
  symbol: string;
}

export interface FormulaSpec {
  /** @minLength 1 */
  expression: string;
  /** @minLength 1 */
  id: string;
  /** @minLength 1 */
  label: string;
  /** @minLength 1 */
  plain_summary: string;
  /** @minLength 1 */
  uncertainty_note: string;
  variables?: FormulaVariable[];
}

export interface GlossaryEntry {
  /** @minLength 1 */
  id: string;
  /** @minLength 1 */
  plain_definition: string;
  technical_note?: string | null;
  /** @minLength 1 */
  term: string;
}

export interface RiskExampleSpec {
  /** @minLength 1 */
  baseline_output_label: string;
  /**
     * @minimum -60
     * @maximum 0
     */
  default_shock_pct: number;
  /** @minLength 1 */
  description: string;
  /** @minLength 1 */
  disclaimer: string;
  /** @minLength 1 */
  formula_id: string;
  /** @minLength 1 */
  id: string;
  /** @minLength 1 */
  label: string;
  /** @exclusiveMinimum 0 */
  reference_portfolio_value: number;
}

export interface ConfigSectionSchema {
  /** @minLength 1 */
  id: string;
  /** @minimum 0 */
  order: number;
  /** @minLength 1 */
  plain_summary: string;
  /** @minLength 1 */
  title: string;
}

export interface ConfigSchemaDescriptor {
  /** @pattern ^[0-9a-f]{64}$ */
  content_hash: string;
  /** @minLength 1 */
  description: string;
  /** @minLength 1 */
  effective_date: string;
  fields: ConfigFieldSchema[];
  formulas?: FormulaSpec[];
  glossary?: GlossaryEntry[];
  risk_examples?: RiskExampleSpec[];
  /** @minLength 1 */
  schema_id: string;
  sections: ConfigSectionSchema[];
  /** @minLength 1 */
  title: string;
  /** @minLength 1 */
  version: string;
}

export interface ConfigSchemaListResponse {
  schemas: ConfigSchemaDescriptor[];
}

export type ConfigTemplateDescriptorValues = {[key: string]: string | number | boolean | string[]};

export interface ConfigTemplateDescriptor {
  /** @minLength 1 */
  changelog_note: string;
  /** @pattern ^[0-9a-f]{64}$ */
  content_hash: string;
  /** @minLength 1 */
  effective_date: string;
  /** @minLength 1 */
  schema_id: string;
  /** @minLength 1 */
  schema_version: string;
  /** @minLength 1 */
  summary: string;
  /** @minLength 1 */
  template_id: string;
  /** @minLength 1 */
  title: string;
  values: ConfigTemplateDescriptorValues;
  /** @minLength 1 */
  version: string;
}

export interface ConfigTemplateListResponse {
  templates: ConfigTemplateDescriptor[];
}

export interface ContractFixtureOutcome {
  actual_allowed: boolean;
  actual_refusal_codes: string[];
  actual_stale_analytics: boolean;
  expected_allowed: boolean;
  expected_refusal_codes: string[];
  expected_stale_analytics: boolean;
  manual_fallback_guidance: string | null;
  passed: boolean;
  provider_id: string;
  scenario_id: string;
}

export interface ContractReplayReport {
  all_passed: boolean;
  failed: number;
  fixture_hash: string;
  fixture_pack_id: string;
  outcomes: ContractFixtureOutcome[];
  passed: number;
  schema_version: string;
  total: number;
}

export type CorporateActionInputDTOActionKind = typeof CorporateActionInputDTOActionKind[keyof typeof CorporateActionInputDTOActionKind];


export const CorporateActionInputDTOActionKind = {
  split: 'split',
  reverse_split: 'reverse_split',
  cash_dividend: 'cash_dividend',
} as const;

export interface CorporateActionInputDTO {
  action_id: string;
  action_kind: CorporateActionInputDTOActionKind;
  cash_amount_str?: string | null;
  currency?: string | null;
  effective_at: string;
  ex_date: string;
  instrument_id: string;
  known_at: string;
  manifest_hash: string;
  provider_id: string;
  published_at?: string | null;
  ratio_den_str?: string | null;
  ratio_num_str?: string | null;
}

export type CoverageReportDTODownstreamImpact = { [key: string]: unknown };

export type CoverageReportDTOGapsItem = {[key: string]: string};

export interface CoverageReportDTO {
  as_of_known_at: string | null;
  completeness_ratio: number;
  downstream_impact: CoverageReportDTODownstreamImpact;
  end_date: string;
  expected_open_sessions: number;
  gaps: CoverageReportDTOGapsItem[];
  instrument_id: string;
  observed_sessions: number;
  proxy_session_count: number;
  quarantined_record_count: number;
  start_date: string;
  synthetic_bar_count: number;
  unresolved_conflict_count: number;
}

export type CreateBackupRequestDTOEnvironment = typeof CreateBackupRequestDTOEnvironment[keyof typeof CreateBackupRequestDTOEnvironment];


export const CreateBackupRequestDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type CreateBackupRequestDTOWorkflowStatesItem = { [key: string]: unknown };

export interface CreateBackupRequestDTO {
  environment?: CreateBackupRequestDTOEnvironment;
  schema_revision?: string;
  source_host?: string;
  wal_lsn?: string | null;
  wal_segment?: string | null;
  workflow_states?: CreateBackupRequestDTOWorkflowStatesItem[];
}

export type CreateDeploymentGateRequestDTOEnvironment = typeof CreateDeploymentGateRequestDTOEnvironment[keyof typeof CreateDeploymentGateRequestDTOEnvironment];


export const CreateDeploymentGateRequestDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export interface CreateDeploymentGateRequestDTO {
  architectures: string[];
  environment: CreateDeploymentGateRequestDTOEnvironment;
  image_version: string;
  rollback_backup_id?: string | null;
  rollback_version?: string | null;
  schema_revision?: string;
}

export type CreateMachineIdentityRequestDTOEnvironment = typeof CreateMachineIdentityRequestDTOEnvironment[keyof typeof CreateMachineIdentityRequestDTOEnvironment];


export const CreateMachineIdentityRequestDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export interface CreateMachineIdentityRequestDTO {
  environment: CreateMachineIdentityRequestDTOEnvironment;
  /**
     * @minLength 1
     * @maxLength 128
     */
  name: string;
  /**
     * @minItems 1
     * @maxItems 32
     */
  scopes: string[];
}

export type MachineIdentityDTOEnvironment = typeof MachineIdentityDTOEnvironment[keyof typeof MachineIdentityDTOEnvironment];


export const MachineIdentityDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export interface MachineIdentityDTO {
  created_at: string;
  environment: MachineIdentityDTOEnvironment;
  expires_at: string;
  identity_id: string;
  last_used_at?: string | null;
  name: string;
  revoked_at?: string | null;
  scopes: string[];
}

export interface CreateMachineIdentityResponseDTO {
  identity: MachineIdentityDTO;
  token: string;
}

export type CredentialAccessCheckRequestDTOCallerEnvironment = typeof CredentialAccessCheckRequestDTOCallerEnvironment[keyof typeof CredentialAccessCheckRequestDTOCallerEnvironment];


export const CredentialAccessCheckRequestDTOCallerEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type CredentialAccessCheckRequestDTOSecretEnvironment = typeof CredentialAccessCheckRequestDTOSecretEnvironment[keyof typeof CredentialAccessCheckRequestDTOSecretEnvironment];


export const CredentialAccessCheckRequestDTOSecretEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export interface CredentialAccessCheckRequestDTO {
  caller_environment: CredentialAccessCheckRequestDTOCallerEnvironment;
  /**
     * @minLength 1
     * @maxLength 64
     */
  caller_role: string;
  secret_environment: CredentialAccessCheckRequestDTOSecretEnvironment;
  /**
     * @minLength 1
     * @maxLength 64
     */
  secret_purpose: string;
}

export interface CredentialAccessCheckResponseDTO {
  allowed: boolean;
  reason: string;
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
  capability_manifest_version?: string | null;
  compliance_policy_hash?: string | null;
  compliance_policy_version?: string | null;
  content_hash: string;
  decision_id: string;
  decision_kind: string;
  envelope: DecisionEnvelopeResponseEnvelope;
  execution_mode: DecisionEnvelopeResponseExecutionMode;
  gate_refusal_codes?: string[] | null;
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
  capability_manifest_version?: string | null;
  compliance_policy_hash?: string | null;
  compliance_policy_version?: string | null;
  envelope: DecisionSubmitRequestEnvelope;
  gate_refusal_codes?: string[] | null;
}

export type DeploymentGateDTOEnvironment = typeof DeploymentGateDTOEnvironment[keyof typeof DeploymentGateDTOEnvironment];


export const DeploymentGateDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type DeploymentGateDTOStatus = typeof DeploymentGateDTOStatus[keyof typeof DeploymentGateDTOStatus];


export const DeploymentGateDTOStatus = {
  pending: 'pending',
  drained: 'drained',
  approved: 'approved',
  rejected: 'rejected',
} as const;

export interface DeploymentGateDTO {
  approval_phrase: string | null;
  approved_at: string | null;
  approved_by: string | null;
  architectures: string[];
  created_at: string;
  drain_completed: boolean;
  environment: DeploymentGateDTOEnvironment;
  gate_id: string;
  image_version: string;
  rollback_backup_id: string | null;
  rollback_version: string | null;
  schema_revision: string;
  status: DeploymentGateDTOStatus;
}

export type DiscrepancyResponseEnvironment = typeof DiscrepancyResponseEnvironment[keyof typeof DiscrepancyResponseEnvironment];


export const DiscrepancyResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type DiscrepancyResponseImpactScope = typeof DiscrepancyResponseImpactScope[keyof typeof DiscrepancyResponseImpactScope];


export const DiscrepancyResponseImpactScope = {
  position: 'position',
  cash: 'cash',
  lot: 'lot',
  sleeve: 'sleeve',
  account: 'account',
  environment: 'environment',
} as const;

export type DiscrepancyResponseSeverity = typeof DiscrepancyResponseSeverity[keyof typeof DiscrepancyResponseSeverity];


export const DiscrepancyResponseSeverity = {
  info: 'info',
  warning: 'warning',
  high: 'high',
  critical: 'critical',
} as const;

export type DiscrepancyResponseStatus = typeof DiscrepancyResponseStatus[keyof typeof DiscrepancyResponseStatus];


export const DiscrepancyResponseStatus = {
  open: 'open',
  evidence_recorded: 'evidence_recorded',
  acknowledged: 'acknowledged',
  verified_resolved: 'verified_resolved',
} as const;

export interface DiscrepancyResponse {
  actual_value: string;
  blocks_operations: boolean;
  content_hash: string;
  currency: string | null;
  delta_value: string;
  detected_at: string;
  detected_run_id: string;
  discrepancy_id: string;
  environment: DiscrepancyResponseEnvironment;
  expected_value: string;
  impact_scope: DiscrepancyResponseImpactScope;
  instrument_id: string | null;
  kind: string;
  ledger_account_id: string | null;
  lot_id: string | null;
  scope_key: string;
  severity: DiscrepancyResponseSeverity;
  sleeve_id: string | null;
  status: DiscrepancyResponseStatus;
  verified_run_id: string | null;
}

export type EmergencyStopDTOScope = typeof EmergencyStopDTOScope[keyof typeof EmergencyStopDTOScope];


export const EmergencyStopDTOScope = {
  global: 'global',
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface EmergencyStopDTO {
  active: boolean;
  reason: string | null;
  resume_reason: string | null;
  resumed_at: string | null;
  resumed_by: string | null;
  scope: EmergencyStopDTOScope;
  triggered_at: string | null;
  triggered_by: string | null;
  version: number;
}

export type EmergencyStopEventDTOAction = typeof EmergencyStopEventDTOAction[keyof typeof EmergencyStopEventDTOAction];


export const EmergencyStopEventDTOAction = {
  triggered: 'triggered',
  resumed: 'resumed',
  resume_denied: 'resume_denied',
} as const;

export type EmergencyStopEventDTOScope = typeof EmergencyStopEventDTOScope[keyof typeof EmergencyStopEventDTOScope];


export const EmergencyStopEventDTOScope = {
  global: 'global',
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface EmergencyStopEventDTO {
  action: EmergencyStopEventDTOAction;
  actor: string;
  correlation_id: string | null;
  created_at: string;
  event_id: string;
  reason: string;
  scope: EmergencyStopEventDTOScope;
}

export interface EmergencyStopsResponseDTO {
  events: EmergencyStopEventDTO[];
  stops: EmergencyStopDTO[];
}

export interface ExportHoldingsParquetRequestDTO {
  parent_instrument_id?: string | null;
}

export interface ExportMacroParquetRequestDTO {
  series_id?: string | null;
}

export interface ExportParquetResponseDTO {
  dataset_id: string;
  written_paths: string[];
}

export type ExternalBrokerSnapshotDTOCompletenessFlag = typeof ExternalBrokerSnapshotDTOCompletenessFlag[keyof typeof ExternalBrokerSnapshotDTOCompletenessFlag];


export const ExternalBrokerSnapshotDTOCompletenessFlag = {
  complete: 'complete',
  partial: 'partial',
  missing_gap: 'missing_gap',
  unverified: 'unverified',
} as const;

export type ExternalBrokerSnapshotDTOEnvironment = typeof ExternalBrokerSnapshotDTOEnvironment[keyof typeof ExternalBrokerSnapshotDTOEnvironment];


export const ExternalBrokerSnapshotDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface ExternalCashDTO {
  /**
     * @minLength 1
     * @maxLength 64
     */
  balance: string;
  /**
     * @minLength 3
     * @maxLength 3
     */
  currency: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  ledger_account_id: string;
}

export interface ExternalLotDTO {
  has_unknown_basis?: boolean;
  /**
     * @minLength 1
     * @maxLength 128
     */
  instrument_id: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  ledger_account_id: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  lot_id: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  quantity: string;
}

export interface ExternalPositionDTO {
  /**
     * @minLength 1
     * @maxLength 128
     */
  instrument_id: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  ledger_account_id: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  quantity: string;
}

export interface ExternalTradeDTO {
  executed_at: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  external_trade_id: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  instrument_id: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  ledger_account_id: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  quantity_delta: string;
}

export interface ExternalBrokerSnapshotDTO {
  as_of_at: string;
  cash?: ExternalCashDTO[];
  completeness_flag?: ExternalBrokerSnapshotDTOCompletenessFlag;
  covered_scopes?: string[];
  environment: ExternalBrokerSnapshotDTOEnvironment;
  lots?: ExternalLotDTO[];
  positions?: ExternalPositionDTO[];
  /**
     * @minLength 1
     * @maxLength 128
     */
  source_id: string;
  trades?: ExternalTradeDTO[];
}

export type ExternalIntegrationStatusDTOStatus = typeof ExternalIntegrationStatusDTOStatus[keyof typeof ExternalIntegrationStatusDTOStatus];


export const ExternalIntegrationStatusDTOStatus = {
  disabled: 'disabled',
  simulated_offline: 'simulated_offline',
} as const;

export interface ExternalIntegrationStatusDTO {
  name: string;
  note: string;
  optional: boolean;
  status: ExternalIntegrationStatusDTOStatus;
}

export type FreshnessPolicyResponseDecisionType = typeof FreshnessPolicyResponseDecisionType[keyof typeof FreshnessPolicyResponseDecisionType];


export const FreshnessPolicyResponseDecisionType = {
  order_execution: 'order_execution',
  rebalance: 'rebalance',
  risk_report: 'risk_report',
  analytics: 'analytics',
  research: 'research',
} as const;

export type FreshnessPolicyResponseEnvironment = typeof FreshnessPolicyResponseEnvironment[keyof typeof FreshnessPolicyResponseEnvironment];


export const FreshnessPolicyResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface FreshnessPolicyResponse {
  decision_type: FreshnessPolicyResponseDecisionType;
  environment: FreshnessPolicyResponseEnvironment;
  max_age_seconds: number;
  policy_version: string;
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

export type HealthDigestDTOEnvironment = typeof HealthDigestDTOEnvironment[keyof typeof HealthDigestDTOEnvironment];


export const HealthDigestDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface HealthDigestDTO {
  core_readiness: boolean;
  emergency_stop_active: boolean;
  environment: HealthDigestDTOEnvironment;
  generated_at: string;
  next_scheduled_hint: string;
  open_incident_count: number;
  overdue_heartbeat_count: number;
  template_name: string;
  unresolved_summaries: string[];
}

export type HeartbeatInputDTOEnvironment = typeof HeartbeatInputDTOEnvironment[keyof typeof HeartbeatInputDTOEnvironment];


export const HeartbeatInputDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface HeartbeatInputDTO {
  correlation_id?: string | null;
  environment: HeartbeatInputDTOEnvironment;
  /**
     * @minimum 5
     * @maximum 86400
     */
  expected_interval_seconds?: number;
  /**
     * @minLength 1
     * @maxLength 64
     */
  service_name: string;
}

export type HeartbeatStatusDTOEnvironment = typeof HeartbeatStatusDTOEnvironment[keyof typeof HeartbeatStatusDTOEnvironment];


export const HeartbeatStatusDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface HeartbeatStatusDTO {
  age_seconds: number;
  environment: HeartbeatStatusDTOEnvironment;
  expected_interval_seconds: number;
  last_seen_at: string;
  missed_alert_sent: boolean;
  overdue: boolean;
  service_name: string;
}

export interface HoldingEntryInput {
  asset_class?: string | null;
  child_instrument_id: string;
  child_is_registered?: boolean;
  region?: string | null;
  sector?: string | null;
  weight_str: string;
}

export interface InstrumentHoldingsCoverageView {
  disclosed_weight_str: string;
  has_disclosure: boolean;
  instrument_id: string;
  latest_as_of_date?: string | null;
  latest_known_at?: string | null;
  snapshot_id?: string | null;
  unknown_weight_str: string;
}

export interface HoldingsCoverageResponse {
  as_of_known_at: string;
  coverage_ratio_str: string;
  disclosed_count: number;
  instruments: InstrumentHoldingsCoverageView[];
  missing_count: number;
  requested_count: number;
}

export interface HoldingsSnapshotCreate {
  as_of_date: string;
  disclosure_source: string;
  effective_at: string;
  entries: HoldingEntryInput[];
  is_synthetic?: boolean;
  known_at: string;
  manifest_hash?: string | null;
  parent_instrument_id: string;
  provider_id: string;
  published_at: string;
  reported_total_weight_str?: string | null;
  snapshot_id?: string | null;
}

export interface HoldingsSnapshotView {
  as_of_date: string;
  content_hash: string;
  disclosed_weight_str: string;
  disclosure_source: string;
  effective_at: string;
  entries: HoldingEntryInput[];
  entry_count: number;
  is_synthetic: boolean;
  known_at: string;
  parent_instrument_id: string;
  provider_id: string;
  published_at: string;
  reported_total_weight_str: string;
  snapshot_id: string;
  unknown_weight_str: string;
}

export type HostOwnershipAcquireRequestDTOEnvironment = typeof HostOwnershipAcquireRequestDTOEnvironment[keyof typeof HostOwnershipAcquireRequestDTOEnvironment];


export const HostOwnershipAcquireRequestDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export interface HostOwnershipAcquireRequestDTO {
  environment: HostOwnershipAcquireRequestDTOEnvironment;
  owner_host_id: string;
  /**
     * @minimum 30
     * @maximum 86400
     */
  ttl_seconds?: number;
}

export type HostOwnershipHandoverRequestDTOEnvironment = typeof HostOwnershipHandoverRequestDTOEnvironment[keyof typeof HostOwnershipHandoverRequestDTOEnvironment];


export const HostOwnershipHandoverRequestDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export interface HostOwnershipHandoverRequestDTO {
  current_host_id: string;
  environment: HostOwnershipHandoverRequestDTOEnvironment;
  /** @minimum 1 */
  expected_fencing_token: number;
  new_host_id: string;
  /**
     * @minimum 30
     * @maximum 86400
     */
  ttl_seconds?: number;
}

export type HostOwnershipLeaseDTOEnvironment = typeof HostOwnershipLeaseDTOEnvironment[keyof typeof HostOwnershipLeaseDTOEnvironment];


export const HostOwnershipLeaseDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type HostOwnershipLeaseDTOLeaseStatus = typeof HostOwnershipLeaseDTOLeaseStatus[keyof typeof HostOwnershipLeaseDTOLeaseStatus];


export const HostOwnershipLeaseDTOLeaseStatus = {
  active: 'active',
  handed_over: 'handed_over',
  released: 'released',
} as const;

export interface HostOwnershipLeaseDTO {
  acquired_at: string;
  environment: HostOwnershipLeaseDTOEnvironment;
  expires_at: string;
  fencing_token: number;
  handover_approved_by: string | null;
  lease_status: HostOwnershipLeaseDTOLeaseStatus;
  owner_host_id: string;
}

export type HouseholdOwnerCreateRequestVisibility = typeof HouseholdOwnerCreateRequestVisibility[keyof typeof HouseholdOwnerCreateRequestVisibility];


export const HouseholdOwnerCreateRequestVisibility = {
  visible: 'visible',
  masked: 'masked',
  hidden: 'hidden',
} as const;

export interface HouseholdOwnerCreateRequest {
  /**
     * @minLength 1
     * @maxLength 128
     */
  display_label: string;
  is_primary?: boolean;
  /**
     * @minLength 1
     * @maxLength 128
     */
  owner_id: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  relationship?: string;
  visibility?: HouseholdOwnerCreateRequestVisibility;
}

export type HouseholdOwnerDTOVisibility = typeof HouseholdOwnerDTOVisibility[keyof typeof HouseholdOwnerDTOVisibility];


export const HouseholdOwnerDTOVisibility = {
  visible: 'visible',
  masked: 'masked',
  hidden: 'hidden',
} as const;

export interface HouseholdOwnerDTO {
  created_at: string;
  display_label: string;
  is_primary: boolean;
  owner_id: string;
  relationship: string;
  visibility: HouseholdOwnerDTOVisibility;
}

export type HouseholdVisibilityPolicyDTOVisibility = typeof HouseholdVisibilityPolicyDTOVisibility[keyof typeof HouseholdVisibilityPolicyDTOVisibility];


export const HouseholdVisibilityPolicyDTOVisibility = {
  owner_only: 'owner_only',
  household_readonly_planned: 'household_readonly_planned',
} as const;

/**
 * Minimal Q408 visibility contract while keeping single-owner model (Q407).
 */
export interface HouseholdVisibilityPolicyDTO {
  multi_owner_enabled?: false;
  /**
     * @minLength 1
     * @maxLength 64
     */
  owner_id: string;
  visibility?: HouseholdVisibilityPolicyDTOVisibility;
}

export type ImportCommitResponseStatus = typeof ImportCommitResponseStatus[keyof typeof ImportCommitResponseStatus];


export const ImportCommitResponseStatus = {
  previewed: 'previewed',
  committed: 'committed',
  discarded: 'discarded',
} as const;

export interface ImportCommitResponse {
  account_id: string;
  committed_at: string;
  committed_rows: number;
  import_id: string;
  invalid_rows: number;
  skipped_duplicate_rows: number;
  status: ImportCommitResponseStatus;
}

export type ImportPreviewRequestCompletenessFlag = typeof ImportPreviewRequestCompletenessFlag[keyof typeof ImportPreviewRequestCompletenessFlag];


export const ImportPreviewRequestCompletenessFlag = {
  complete: 'complete',
  partial: 'partial',
  missing_gap: 'missing_gap',
  unverified: 'unverified',
} as const;

export type ImportPreviewRequestContentEncoding = typeof ImportPreviewRequestContentEncoding[keyof typeof ImportPreviewRequestContentEncoding];


export const ImportPreviewRequestContentEncoding = {
  utf8: 'utf8',
  base64: 'base64',
} as const;

export type ImportPreviewRequestFormat = typeof ImportPreviewRequestFormat[keyof typeof ImportPreviewRequestFormat];


export const ImportPreviewRequestFormat = {
  csv: 'csv',
  xlsx: 'xlsx',
  json: 'json',
  ofx: 'ofx',
} as const;

export interface ImportPreviewRequest {
  completeness_flag?: ImportPreviewRequestCompletenessFlag;
  /** @minLength 1 */
  content: string;
  content_encoding?: ImportPreviewRequestContentEncoding;
  /**
     * @minLength 1
     * @maxLength 256
     */
  filename: string;
  format: ImportPreviewRequestFormat;
}

export type ImportPreviewResponseFormat = typeof ImportPreviewResponseFormat[keyof typeof ImportPreviewResponseFormat];


export const ImportPreviewResponseFormat = {
  csv: 'csv',
  xlsx: 'xlsx',
  json: 'json',
  ofx: 'ofx',
} as const;

export type ImportPreviewResponseStatus = typeof ImportPreviewResponseStatus[keyof typeof ImportPreviewResponseStatus];


export const ImportPreviewResponseStatus = {
  previewed: 'previewed',
  committed: 'committed',
  discarded: 'discarded',
} as const;

export interface ImportPreviewResponse {
  account_id: string;
  committed_at?: string | null;
  created_at: string;
  duplicate_existing_rows: number;
  duplicate_in_batch_rows: number;
  file_sha256: string;
  filename: string;
  format: ImportPreviewResponseFormat;
  import_id: string;
  invalid_rows: number;
  new_rows: number;
  rows: ClassifiedImportRowDTO[];
  status: ImportPreviewResponseStatus;
  total_rows: number;
}

export type IncidentDTOEnvironment = typeof IncidentDTOEnvironment[keyof typeof IncidentDTOEnvironment];


export const IncidentDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type IncidentDTORemediationAction = typeof IncidentDTORemediationAction[keyof typeof IncidentDTORemediationAction];


export const IncidentDTORemediationAction = {
  none: 'none',
  pause_research_queue: 'pause_research_queue',
  mark_capability_degraded: 'mark_capability_degraded',
  request_worker_drain: 'request_worker_drain',
  trigger_environment_stop: 'trigger_environment_stop',
} as const;

export type IncidentDTOSeverity = typeof IncidentDTOSeverity[keyof typeof IncidentDTOSeverity];


export const IncidentDTOSeverity = {
  info: 'info',
  warning: 'warning',
  error: 'error',
  critical: 'critical',
} as const;

export type IncidentDTOStatus = typeof IncidentDTOStatus[keyof typeof IncidentDTOStatus];


export const IncidentDTOStatus = {
  open: 'open',
  acknowledged: 'acknowledged',
  resolved: 'resolved',
} as const;

export interface IncidentDTO {
  actionable_hint: string;
  alert_suppressed: boolean;
  category: string;
  component: string;
  correlation_id: string | null;
  deep_link: string;
  environment: IncidentDTOEnvironment;
  error_code: string;
  escalation_level: number;
  fingerprint: string;
  first_seen_at: string;
  impact: string;
  incident_id: string;
  last_seen_at: string;
  occurrence_count: number;
  remediation_action: IncidentDTORemediationAction;
  resolution_reason: string | null;
  resolved_at: string | null;
  sanitized_message: string;
  severity: IncidentDTOSeverity;
  status: IncidentDTOStatus;
  suppression_reason: string | null;
}

export type IncidentReportInputDTOEnvironment = typeof IncidentReportInputDTOEnvironment[keyof typeof IncidentReportInputDTOEnvironment];


export const IncidentReportInputDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type IncidentReportInputDTORemediationAction = typeof IncidentReportInputDTORemediationAction[keyof typeof IncidentReportInputDTORemediationAction];


export const IncidentReportInputDTORemediationAction = {
  none: 'none',
  pause_research_queue: 'pause_research_queue',
  mark_capability_degraded: 'mark_capability_degraded',
  request_worker_drain: 'request_worker_drain',
  trigger_environment_stop: 'trigger_environment_stop',
} as const;

export type IncidentReportInputDTOSeverity = typeof IncidentReportInputDTOSeverity[keyof typeof IncidentReportInputDTOSeverity];


export const IncidentReportInputDTOSeverity = {
  info: 'info',
  warning: 'warning',
  error: 'error',
  critical: 'critical',
} as const;

export interface IncidentReportInputDTO {
  /**
     * @minLength 1
     * @maxLength 256
     */
  actionable_hint: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  category: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  component: string;
  correlation_id?: string | null;
  environment: IncidentReportInputDTOEnvironment;
  /**
     * @minLength 1
     * @maxLength 64
     */
  error_code: string;
  /**
     * @minLength 1
     * @maxLength 256
     */
  impact: string;
  /**
     * @minLength 1
     * @maxLength 256
     */
  message: string;
  remediation_action?: IncidentReportInputDTORemediationAction;
  severity: IncidentReportInputDTOSeverity;
}

export type InstrumentDTOInstrumentClass = typeof InstrumentDTOInstrumentClass[keyof typeof InstrumentDTOInstrumentClass];


export const InstrumentDTOInstrumentClass = {
  etf: 'etf',
  equity: 'equity',
  cash_equivalent: 'cash_equivalent',
  fixed_income: 'fixed_income',
  mutual_fund: 'mutual_fund',
  option: 'option',
  future: 'future',
  other_approved: 'other_approved',
} as const;

export interface InstrumentDTO {
  content_hash: string;
  currency: string;
  description: string;
  effective_at: string;
  instrument_class: InstrumentDTOInstrumentClass;
  instrument_id: string;
  is_research_only?: boolean;
  known_at: string;
  manifest_hash: string;
  primary_venue_mic: string;
  provenance_provider_id: string;
  published_at?: string | null;
}

export type ResolvedDayDTOCalendarKind = typeof ResolvedDayDTOCalendarKind[keyof typeof ResolvedDayDTOCalendarKind];


export const ResolvedDayDTOCalendarKind = {
  trading: 'trading',
  settlement: 'settlement',
  bank: 'bank',
  exceptional_override: 'exceptional_override',
} as const;

export type ResolvedDayDTOStatus = typeof ResolvedDayDTOStatus[keyof typeof ResolvedDayDTOStatus];


export const ResolvedDayDTOStatus = {
  open: 'open',
  early_close: 'early_close',
  holiday: 'holiday',
  weekend: 'weekend',
  exceptional_closure: 'exceptional_closure',
} as const;

export type ResolvedDayDTOWinningTier = typeof ResolvedDayDTOWinningTier[keyof typeof ResolvedDayDTOWinningTier];


export const ResolvedDayDTOWinningTier = {
  exceptional_override: 'exceptional_override',
  declarative_pack: 'declarative_pack',
  python_adapter: 'python_adapter',
} as const;

export interface ResolvedDayDTO {
  calendar_id: string;
  calendar_kind: ResolvedDayDTOCalendarKind;
  date: string;
  is_bank_day: boolean;
  is_early_close: boolean;
  is_settlement_day: boolean;
  is_trading_day: boolean;
  reason?: string | null;
  regular_close_utc?: string | null;
  regular_open_utc?: string | null;
  sessions: SessionWindowDTO[];
  settlement_cutoff_utc?: string | null;
  status: ResolvedDayDTOStatus;
  winning_source_hash: string;
  winning_tier: ResolvedDayDTOWinningTier;
  winning_tier_id: string;
}

export interface InstrumentDayContextDTO {
  bank: ResolvedDayDTO;
  date: string;
  default_settlement_cutoff_local?: string | null;
  instrument_id: string;
  settlement: ResolvedDayDTO;
  settlement_cycle_days: number;
  timezone: string;
  trading: ResolvedDayDTO;
}

export type InstrumentInputDTOInstrumentClass = typeof InstrumentInputDTOInstrumentClass[keyof typeof InstrumentInputDTOInstrumentClass];


export const InstrumentInputDTOInstrumentClass = {
  etf: 'etf',
  equity: 'equity',
  cash_equivalent: 'cash_equivalent',
  fixed_income: 'fixed_income',
  mutual_fund: 'mutual_fund',
  option: 'option',
  future: 'future',
  other_approved: 'other_approved',
} as const;

export interface InstrumentInputDTO {
  currency: string;
  description: string;
  effective_at: string;
  instrument_class: InstrumentInputDTOInstrumentClass;
  instrument_id: string;
  is_research_only?: boolean;
  known_at: string;
  manifest_hash: string;
  primary_venue_mic: string;
  provenance_provider_id: string;
  published_at?: string | null;
}

export type InvariantCheckResponseScope = typeof InvariantCheckResponseScope[keyof typeof InvariantCheckResponseScope];


export const InvariantCheckResponseScope = {
  position: 'position',
  cash: 'cash',
  lot: 'lot',
  sleeve: 'sleeve',
  account: 'account',
  environment: 'environment',
} as const;

export interface InvariantCheckResponse {
  detail: string;
  invariant_name: string;
  key: string;
  passed: boolean;
  scope: InvariantCheckResponseScope;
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

export type LayeredHealthResponseDTOEnvironment = typeof LayeredHealthResponseDTOEnvironment[keyof typeof LayeredHealthResponseDTOEnvironment];


export const LayeredHealthResponseDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type LayeredHealthResponseDTOExecutionMode = typeof LayeredHealthResponseDTOExecutionMode[keyof typeof LayeredHealthResponseDTOExecutionMode];


export const LayeredHealthResponseDTOExecutionMode = {
  disabled: 'disabled',
  enabled: 'enabled',
} as const;

export interface LayeredHealthResponseDTO {
  capabilities: CapabilityHealthDTO[];
  checked_at: string;
  core_readiness: boolean;
  degraded_capabilities: string[];
  environment: LayeredHealthResponseDTOEnvironment;
  execution_mode: LayeredHealthResponseDTOExecutionMode;
  execution_readiness: boolean;
  liveness: boolean;
  reason_codes: string[];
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

export type LocalDiagnosticsDTOEnvironment = typeof LocalDiagnosticsDTOEnvironment[keyof typeof LocalDiagnosticsDTOEnvironment];


export const LocalDiagnosticsDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type LocalDiagnosticsDTOSchemaVersions = {[key: string]: string};

export interface PrivacySelfCheckDTO {
  allowlisted_key_count: number;
  financial_fields_blocked: boolean;
  replay_enabled: boolean;
  telemetry_mode: 'offline_simulated';
}

export type OperationalEventDTOEnvironment = typeof OperationalEventDTOEnvironment[keyof typeof OperationalEventDTOEnvironment];


export const OperationalEventDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type OperationalEventDTOSeverity = typeof OperationalEventDTOSeverity[keyof typeof OperationalEventDTOSeverity];


export const OperationalEventDTOSeverity = {
  info: 'info',
  warning: 'warning',
  error: 'error',
  critical: 'critical',
} as const;

export type OperationalEventDTOMetadata = { [key: string]: unknown };

export interface OperationalEventDTO {
  component: string;
  correlation_id: string | null;
  created_at: string;
  environment: OperationalEventDTOEnvironment;
  event_id: string;
  event_type: string;
  metadata: OperationalEventDTOMetadata;
  severity: OperationalEventDTOSeverity;
  summary: string;
}

export interface LocalDiagnosticsDTO {
  checked_at: string;
  emergency_stop_active: boolean;
  emergency_stops: EmergencyStopDTO[];
  environment: LocalDiagnosticsDTOEnvironment;
  heartbeats: HeartbeatStatusDTO[];
  layered_health: LayeredHealthResponseDTO;
  open_incident_count: number;
  optional_integrations: ExternalIntegrationStatusDTO[];
  privacy_check: PrivacySelfCheckDTO;
  recent_history: OperationalEventDTO[];
  schema_versions: LocalDiagnosticsDTOSchemaVersions;
}

export interface LockdownStatusDTO {
  active: boolean;
  cleared_at?: string | null;
  cleared_by?: string | null;
  reason: string;
  triggered_at?: string | null;
  triggered_by: string;
}

export interface LoginOwnerRequestDTO {
  /** @maxLength 128 */
  client_label?: string;
  /**
     * @minLength 1
     * @maxLength 256
     */
  password: string;
}

export interface LoginOwnerResponseDTO {
  session: AuthSessionDTO;
}

export interface ResolvedLeafView {
  asset_class?: string | null;
  instrument_id: string;
  region?: string | null;
  sector?: string | null;
  source_paths: string[][];
  weight_str: string;
}

export interface UndisclosedNodeView {
  instrument_id: string;
  path: string[];
  reason: string;
  weight_str: string;
}

export interface LookThroughResponse {
  as_of_known_at: string;
  disclosed_weight_str: string;
  leaf_exposures: ResolvedLeafView[];
  max_depth: number;
  max_depth_reached: number;
  root_instrument_id: string;
  total_weight_str: string;
  undisclosed_nodes: UndisclosedNodeView[];
  unknown_exposure_str: string;
  used_snapshot_ids: string[];
}

export interface MacroObservationCreate {
  effective_at: string;
  is_synthetic?: boolean;
  known_at: string;
  manifest_hash?: string | null;
  observation_id?: string | null;
  observation_period: string;
  provider_id: string;
  published_at: string;
  /** @minimum 1 */
  revision_number: number;
  series_id: string;
  value_str: string;
}

export type MacroSeriesCreateFrequency = typeof MacroSeriesCreateFrequency[keyof typeof MacroSeriesCreateFrequency];


export const MacroSeriesCreateFrequency = {
  daily: 'daily',
  weekly: 'weekly',
  monthly: 'monthly',
  quarterly: 'quarterly',
  annual: 'annual',
  event_driven: 'event_driven',
} as const;

export type MacroSeriesCreateSeriesKind = typeof MacroSeriesCreateSeriesKind[keyof typeof MacroSeriesCreateSeriesKind];


export const MacroSeriesCreateSeriesKind = {
  economic_indicator: 'economic_indicator',
  yield_curve_point: 'yield_curve_point',
  credit_spread: 'credit_spread',
  financing_rate: 'financing_rate',
} as const;

export interface MacroSeriesCreate {
  currency?: string | null;
  frequency: MacroSeriesCreateFrequency;
  is_synthetic?: boolean;
  known_at: string;
  manifest_hash?: string | null;
  name: string;
  provider_id: string;
  reference_series_id?: string | null;
  series_id: string;
  series_kind: MacroSeriesCreateSeriesKind;
  tenor_months?: number | null;
  unit: string;
}

export type MacroSeriesViewFrequency = typeof MacroSeriesViewFrequency[keyof typeof MacroSeriesViewFrequency];


export const MacroSeriesViewFrequency = {
  daily: 'daily',
  weekly: 'weekly',
  monthly: 'monthly',
  quarterly: 'quarterly',
  annual: 'annual',
  event_driven: 'event_driven',
} as const;

export type MacroSeriesViewSeriesKind = typeof MacroSeriesViewSeriesKind[keyof typeof MacroSeriesViewSeriesKind];


export const MacroSeriesViewSeriesKind = {
  economic_indicator: 'economic_indicator',
  yield_curve_point: 'yield_curve_point',
  credit_spread: 'credit_spread',
  financing_rate: 'financing_rate',
} as const;

export interface MacroSeriesView {
  content_hash: string;
  currency?: string | null;
  frequency: MacroSeriesViewFrequency;
  is_synthetic: boolean;
  known_at: string;
  name: string;
  provider_id: string;
  reference_series_id?: string | null;
  series_id: string;
  series_kind: MacroSeriesViewSeriesKind;
  tenor_months?: number | null;
  unit: string;
}

export type MacroVintageViewReleaseKind = typeof MacroVintageViewReleaseKind[keyof typeof MacroVintageViewReleaseKind];


export const MacroVintageViewReleaseKind = {
  first_release: 'first_release',
  revised: 'revised',
} as const;

export interface MacroVintageView {
  delta_from_first_release_str: string;
  effective_at: string;
  first_release_value_str: string;
  is_revised: boolean;
  is_synthetic: boolean;
  known_at: string;
  observation_id: string;
  observation_period: string;
  provider_id: string;
  published_at: string;
  release_kind: MacroVintageViewReleaseKind;
  revision_number: number;
  series_id: string;
  value_str: string;
}

export type MarketDataProviderDTOEnrichmentStage = typeof MarketDataProviderDTOEnrichmentStage[keyof typeof MarketDataProviderDTOEnrichmentStage];


export const MarketDataProviderDTOEnrichmentStage = {
  discovery: 'discovery',
  core_reference: 'core_reference',
  enrichment: 'enrichment',
  research_only: 'research_only',
} as const;

export type MarketDataProviderDTOSupportedClassesItem = typeof MarketDataProviderDTOSupportedClassesItem[keyof typeof MarketDataProviderDTOSupportedClassesItem];


export const MarketDataProviderDTOSupportedClassesItem = {
  etf: 'etf',
  equity: 'equity',
  cash_equivalent: 'cash_equivalent',
  fixed_income: 'fixed_income',
  mutual_fund: 'mutual_fund',
  option: 'option',
  future: 'future',
  other_approved: 'other_approved',
} as const;

export type MarketDataProviderDTOTier = typeof MarketDataProviderDTOTier[keyof typeof MarketDataProviderDTOTier];


export const MarketDataProviderDTOTier = {
  free_baseline: 'free_baseline',
  costed_upgrade: 'costed_upgrade',
} as const;

export interface MarketDataProviderDTO {
  created_at: string;
  display_name: string;
  enabled?: boolean;
  enrichment_stage: MarketDataProviderDTOEnrichmentStage;
  licensing_note: string;
  manifest_hash: string;
  /** @minimum 0 */
  priority: number;
  provider_id: string;
  retention_limit_days?: number | null;
  supported_classes: MarketDataProviderDTOSupportedClassesItem[];
  tier: MarketDataProviderDTOTier;
}

export type MarketDataProviderInputDTOEnrichmentStage = typeof MarketDataProviderInputDTOEnrichmentStage[keyof typeof MarketDataProviderInputDTOEnrichmentStage];


export const MarketDataProviderInputDTOEnrichmentStage = {
  discovery: 'discovery',
  core_reference: 'core_reference',
  enrichment: 'enrichment',
  research_only: 'research_only',
} as const;

export type MarketDataProviderInputDTOSupportedClassesItem = typeof MarketDataProviderInputDTOSupportedClassesItem[keyof typeof MarketDataProviderInputDTOSupportedClassesItem];


export const MarketDataProviderInputDTOSupportedClassesItem = {
  etf: 'etf',
  equity: 'equity',
  cash_equivalent: 'cash_equivalent',
  fixed_income: 'fixed_income',
  mutual_fund: 'mutual_fund',
  option: 'option',
  future: 'future',
  other_approved: 'other_approved',
} as const;

export type MarketDataProviderInputDTOTier = typeof MarketDataProviderInputDTOTier[keyof typeof MarketDataProviderInputDTOTier];


export const MarketDataProviderInputDTOTier = {
  free_baseline: 'free_baseline',
  costed_upgrade: 'costed_upgrade',
} as const;

export interface MarketDataProviderInputDTO {
  display_name: string;
  enabled?: boolean;
  enrichment_stage: MarketDataProviderInputDTOEnrichmentStage;
  licensing_note: string;
  manifest_hash: string;
  /** @minimum 0 */
  priority: number;
  provider_id: string;
  retention_limit_days?: number | null;
  supported_classes: MarketDataProviderInputDTOSupportedClassesItem[];
  tier: MarketDataProviderInputDTOTier;
}

export type ModeAuditEventDTOEnvironment = typeof ModeAuditEventDTOEnvironment[keyof typeof ModeAuditEventDTOEnvironment];


export const ModeAuditEventDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type ModeAuditEventDTOEventType = typeof ModeAuditEventDTOEventType[keyof typeof ModeAuditEventDTOEventType];


export const ModeAuditEventDTOEventType = {
  mode_configured: 'mode_configured',
  mode_transitioned: 'mode_transitioned',
  transition_denied: 'transition_denied',
  port_access_denied: 'port_access_denied',
  admission_accepted: 'admission_accepted',
  admission_deferred: 'admission_deferred',
  cache_hit: 'cache_hit',
  cache_miss: 'cache_miss',
} as const;

export type ModeAuditEventDTOFromMode = typeof ModeAuditEventDTOFromMode[keyof typeof ModeAuditEventDTOFromMode] | null;


export const ModeAuditEventDTOFromMode = {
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

export type ModeAuditEventDTOToMode = typeof ModeAuditEventDTOToMode[keyof typeof ModeAuditEventDTOToMode] | null;


export const ModeAuditEventDTOToMode = {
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

export interface ModeAuditEventDTO {
  config_snapshot_id?: string | null;
  environment: ModeAuditEventDTOEnvironment;
  event_id: string;
  event_type: ModeAuditEventDTOEventType;
  from_mode?: ModeAuditEventDTOFromMode;
  instance_id: string;
  occurred_at?: string | null;
  reason: string;
  strategy_id: string;
  to_mode?: ModeAuditEventDTOToMode;
}

export type ModePolicyDTOEnvironment = typeof ModePolicyDTOEnvironment[keyof typeof ModePolicyDTOEnvironment] | null;


export const ModePolicyDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type ModePolicyDTOExecutionPort = typeof ModePolicyDTOExecutionPort[keyof typeof ModePolicyDTOExecutionPort];


export const ModePolicyDTOExecutionPort = {
  none: 'none',
  simulated_broker: 'simulated_broker',
  paper_broker: 'paper_broker',
  recommendation_only: 'recommendation_only',
  approval_live: 'approval_live',
  automated_live: 'automated_live',
} as const;

export type ModePolicyDTOMode = typeof ModePolicyDTOMode[keyof typeof ModePolicyDTOMode];


export const ModePolicyDTOMode = {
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

export interface ModePolicyDTO {
  allows_experiment_cache: boolean;
  allows_intraday_schedule: boolean;
  allows_live_credentials: boolean;
  allows_live_reservations: boolean;
  allows_live_state_mutation: boolean;
  environment: ModePolicyDTOEnvironment;
  execution_port: ModePolicyDTOExecutionPort;
  mode: ModePolicyDTOMode;
  priority: number;
  requires_immutable_partition_ref: boolean;
  task_queue: string | null;
}

export type OnboardingDraftCreateRequestDraftValues = { [key: string]: unknown };

export interface OnboardingDraftCreateRequest {
  completed_step_ids?: string[];
  current_step_id?: string;
  draft_values?: OnboardingDraftCreateRequestDraftValues;
  schema_id?: string;
}

export type OnboardingDraftDTODraftValues = { [key: string]: unknown };

export type OnboardingDraftDTOStatus = typeof OnboardingDraftDTOStatus[keyof typeof OnboardingDraftDTOStatus];


export const OnboardingDraftDTOStatus = {
  in_progress: 'in_progress',
  completed: 'completed',
  discarded: 'discarded',
} as const;

export interface OnboardingDraftDTO {
  completed_step_ids: string[];
  created_at: string;
  current_step_id: string;
  draft_id: string;
  draft_values: OnboardingDraftDTODraftValues;
  schema_content_hash: string;
  schema_id: string;
  schema_version: string;
  status: OnboardingDraftDTOStatus;
  updated_at: string;
}

export type OnboardingDraftUpdateRequestDraftValues = { [key: string]: unknown };

export interface OnboardingDraftUpdateRequest {
  completed_step_ids?: string[];
  /**
     * @minLength 1
     * @maxLength 64
     */
  current_step_id: string;
  draft_values?: OnboardingDraftUpdateRequestDraftValues;
  /**
     * @minLength 64
     * @maxLength 64
     */
  schema_content_hash: string;
}

export type OperationBlockResponseEnvironment = typeof OperationBlockResponseEnvironment[keyof typeof OperationBlockResponseEnvironment];


export const OperationBlockResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type OperationBlockResponseImpactScope = typeof OperationBlockResponseImpactScope[keyof typeof OperationBlockResponseImpactScope];


export const OperationBlockResponseImpactScope = {
  position: 'position',
  cash: 'cash',
  lot: 'lot',
  sleeve: 'sleeve',
  account: 'account',
  environment: 'environment',
} as const;

export type OperationBlockResponseSeverity = typeof OperationBlockResponseSeverity[keyof typeof OperationBlockResponseSeverity];


export const OperationBlockResponseSeverity = {
  info: 'info',
  warning: 'warning',
  high: 'high',
  critical: 'critical',
} as const;

export interface OperationBlockResponse {
  blocked_since_at: string;
  discrepancy_id: string;
  environment: OperationBlockResponseEnvironment;
  impact_scope: OperationBlockResponseImpactScope;
  reason: string;
  scope_key: string;
  severity: OperationBlockResponseSeverity;
}

export type OperationGateRequestDecisionType = typeof OperationGateRequestDecisionType[keyof typeof OperationGateRequestDecisionType];


export const OperationGateRequestDecisionType = {
  order_execution: 'order_execution',
  rebalance: 'rebalance',
  risk_report: 'risk_report',
  analytics: 'analytics',
  research: 'research',
} as const;

export interface OperationGateRequest {
  decision_type: OperationGateRequestDecisionType;
  now: string;
  /**
     * @minLength 1
     * @maxLength 256
     */
  scope_key: string;
  snapshot_as_of: string;
}

export interface OperationGateResponse {
  age_seconds: number;
  allowed: boolean;
  blocked_by_discrepancies: string[];
  freshness_ok: boolean;
  max_age_seconds: number;
  reason: string;
}

export interface ParquetExportResultDTO {
  file_count: number;
  files_written: string[];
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

export interface PendingPlanRefDTO {
  created_at: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  decision_id: string;
  instrument_ids?: string[];
  /**
     * @minLength 1
     * @maxLength 128
     */
  ledger_account_id: string;
}

export type PlanInvalidationResponseEnvironment = typeof PlanInvalidationResponseEnvironment[keyof typeof PlanInvalidationResponseEnvironment];


export const PlanInvalidationResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface PlanInvalidationResponse {
  content_hash: string;
  decision_id: string;
  environment: PlanInvalidationResponseEnvironment;
  external_trade_id: string | null;
  invalidated_at: string;
  invalidation_id: string;
  reason: string;
  triggering_discrepancy_id: string;
}

export interface PolicyRefusalReasonDTO {
  code: string;
  message: string;
  requirement_id: string;
}

export type PortfolioValidateRequestConfig = { [key: string]: unknown };

export interface PortfolioValidateRequest {
  config: PortfolioValidateRequestConfig;
}

export interface PositionDTO {
  account_id: string;
  as_of_date: string;
  cost_basis: string | null;
  currency: string;
  freshness_status: string;
  market_value: string | null;
  position_id: string;
  quantity: string;
  source_import_id: string | null;
  symbol: string;
  updated_at: string;
}

export type PositionDesignationResponseDesignationKind = typeof PositionDesignationResponseDesignationKind[keyof typeof PositionDesignationResponseDesignationKind];


export const PositionDesignationResponseDesignationKind = {
  managed: 'managed',
  protected: 'protected',
  unmanaged: 'unmanaged',
} as const;

export type PositionDesignationResponseEnvironment = typeof PositionDesignationResponseEnvironment[keyof typeof PositionDesignationResponseEnvironment];


export const PositionDesignationResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface PositionDesignationResponse {
  content_hash: string;
  designation_id: string;
  designation_kind: PositionDesignationResponseDesignationKind;
  effective_at: string;
  environment: PositionDesignationResponseEnvironment;
  instrument_id: string;
  ledger_account_id: string;
  lot_id: string | null;
  protected_quantity: string | null;
  reason: string;
  set_by: string;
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

export interface PositionUpsertRequest {
  /**
     * @minLength 1
     * @maxLength 32
     */
  as_of_date: string;
  cost_basis?: string | null;
  /**
     * @minLength 3
     * @maxLength 8
     */
  currency?: string;
  freshness_status?: string;
  market_value?: string | null;
  quantity: string;
  /**
     * @minLength 1
     * @maxLength 32
     */
  symbol: string;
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

export interface PriceBarViewDTO {
  adjusted_close_str?: string | null;
  applied_override_id?: string | null;
  bar_id: string;
  close_str: string;
  content_hash: string;
  currency: string;
  dataset_id: string;
  effective_at: string;
  granularity: string;
  high_str: string;
  instrument_id: string;
  is_proxy?: boolean;
  is_synthetic: boolean;
  known_at: string;
  low_str: string;
  open_str: string;
  provider_id: string;
  proxy_source_instrument_id?: string | null;
  session_date: string;
  total_return_close_str?: string | null;
  venue_mic: string;
  volume_str: string;
}

export type PriceConflictDTODiffJsonItem = {[key: string]: string};

export interface PriceConflictDTO {
  candidate_bar_id: string;
  conflict_id: string;
  detected_at: string;
  diff_json: PriceConflictDTODiffJsonItem[];
  existing_bar_id: string;
  granularity: string;
  instrument_id: string;
  resolution_status: string;
  session_date: string;
  venue_mic: string;
}

export type PriceOverrideInputDTOOverrideKind = typeof PriceOverrideInputDTOOverrideKind[keyof typeof PriceOverrideInputDTOOverrideKind];


export const PriceOverrideInputDTOOverrideKind = {
  replace_bar: 'replace_bar',
  suppress_bar: 'suppress_bar',
  accept_conflict: 'accept_conflict',
  manual_adjustment: 'manual_adjustment',
} as const;

export type PriceOverrideInputDTOReplacementPayloadJson = { [key: string]: unknown } | null;

export interface PriceOverrideInputDTO {
  author: string;
  effective_at: string;
  instrument_id: string;
  known_at: string;
  override_id: string;
  override_kind: PriceOverrideInputDTOOverrideKind;
  reason: string;
  replacement_payload_json?: PriceOverrideInputDTOReplacementPayloadJson;
  target_bar_id?: string | null;
  target_conflict_id?: string | null;
}

export interface PriceQuarantineDTO {
  detail: string;
  provider_id: string;
  quarantine_id: string;
  quarantined_at: string;
  reason_code: string;
  schema_version: string;
}

export type ProviderDescriptorAdapterKind = typeof ProviderDescriptorAdapterKind[keyof typeof ProviderDescriptorAdapterKind];


export const ProviderDescriptorAdapterKind = {
  manual_direct: 'manual_direct',
  synthetic_paper: 'synthetic_paper',
  synthetic_shadow: 'synthetic_shadow',
} as const;

export interface ProviderDescriptor {
  adapter_kind: ProviderDescriptorAdapterKind;
  allowed_environments: string[];
  display_name: string;
  provider_id: string;
  read_only: boolean;
  summary: string;
  supported_import_formats: string[];
  supports_live_credentials: boolean;
  template_version: string;
}

export interface ProviderHealthDTO {
  account_id: string;
  last_lots_as_of: string | null;
  outage_active: boolean;
  outage_reason: string | null;
  provider_id: string;
  rate_limit_critical_reserve: number;
  rate_limit_max: number;
  rate_limit_used: number;
  revoked_operations: string[];
  stale_analytics: boolean;
  updated_at: string;
}

export type ProviderHealthUpdateRequestRevokedOperationsItem = typeof ProviderHealthUpdateRequestRevokedOperationsItem[keyof typeof ProviderHealthUpdateRequestRevokedOperationsItem];


export const ProviderHealthUpdateRequestRevokedOperationsItem = {
  read_positions: 'read_positions',
  read_lots: 'read_lots',
  read_balances: 'read_balances',
  submit_order: 'submit_order',
  cancel_order: 'cancel_order',
  liquidate: 'liquidate',
  bank_transfer: 'bank_transfer',
  deposit: 'deposit',
  withdraw: 'withdraw',
  margin_borrow: 'margin_borrow',
} as const;

export interface ProviderHealthUpdateRequest {
  last_lots_as_of?: string | null;
  outage_active?: boolean;
  outage_reason?: string | null;
  /** @minimum 0 */
  rate_limit_used?: number;
  revoked_operations?: ProviderHealthUpdateRequestRevokedOperationsItem[];
}

export type ProviderPolicyEvaluateRequestDecisionType = typeof ProviderPolicyEvaluateRequestDecisionType[keyof typeof ProviderPolicyEvaluateRequestDecisionType];


export const ProviderPolicyEvaluateRequestDecisionType = {
  rebalance: 'rebalance',
  tax_lot_selection: 'tax_lot_selection',
  reporting: 'reporting',
  risk_check: 'risk_check',
} as const;

export type ProviderPolicyEvaluateRequestOperation = typeof ProviderPolicyEvaluateRequestOperation[keyof typeof ProviderPolicyEvaluateRequestOperation];


export const ProviderPolicyEvaluateRequestOperation = {
  read_positions: 'read_positions',
  read_lots: 'read_lots',
  read_balances: 'read_balances',
  submit_order: 'submit_order',
  cancel_order: 'cancel_order',
  liquidate: 'liquidate',
  bank_transfer: 'bank_transfer',
  deposit: 'deposit',
  withdraw: 'withdraw',
  margin_borrow: 'margin_borrow',
} as const;

export type ProviderPolicyEvaluateRequestPriority = typeof ProviderPolicyEvaluateRequestPriority[keyof typeof ProviderPolicyEvaluateRequestPriority];


export const ProviderPolicyEvaluateRequestPriority = {
  critical: 'critical',
  high: 'high',
  normal: 'normal',
  low: 'low',
} as const;

export type ProviderPolicyEvaluateRequestRawSourceRecord = { [key: string]: unknown } | null;

export interface ProviderPolicyEvaluateRequest {
  balance_buckets?: BalanceBucketsInput | null;
  decision_type?: ProviderPolicyEvaluateRequestDecisionType;
  lots_age_s?: number | null;
  operation: ProviderPolicyEvaluateRequestOperation;
  priority?: ProviderPolicyEvaluateRequestPriority;
  raw_source_record?: ProviderPolicyEvaluateRequestRawSourceRecord;
  requested_environment?: string | null;
}

export interface ProviderPolicyEvaluationDTO {
  account_id: string;
  allowed: boolean;
  decision_type: string;
  evaluated_at: string;
  evaluation_id: string;
  manual_fallback_guidance: string | null;
  operation: string;
  pinned_version: string | null;
  provider_id: string;
  reasons: PolicyRefusalReasonDTO[];
  refusal_codes: string[];
  sanitized_payload_hash: string | null;
  spendable_cash?: string | null;
  stale_analytics: boolean;
  template_version: string;
}

export type ProviderTemplateEntryGrantedOperationsItem = typeof ProviderTemplateEntryGrantedOperationsItem[keyof typeof ProviderTemplateEntryGrantedOperationsItem];


export const ProviderTemplateEntryGrantedOperationsItem = {
  read_positions: 'read_positions',
  read_lots: 'read_lots',
  read_balances: 'read_balances',
  submit_order: 'submit_order',
  cancel_order: 'cancel_order',
  liquidate: 'liquidate',
  bank_transfer: 'bank_transfer',
  deposit: 'deposit',
  withdraw: 'withdraw',
  margin_borrow: 'margin_borrow',
} as const;

export interface ProviderTemplateEntry {
  adapter_version: string;
  allowed_environments: string[];
  /** @minimum 0 */
  burst_limit: number;
  /** @minimum 0 */
  critical_reserve: number;
  display_name: string;
  granted_operations: ProviderTemplateEntryGrantedOperationsItem[];
  /** @minimum 0 */
  max_age_rebalance_s: number;
  /** @minimum 0 */
  max_age_reporting_s: number;
  /** @minimum 0 */
  max_age_risk_check_s: number;
  /** @minimum 0 */
  max_age_tax_lot_selection_s: number;
  provider_id: string;
  read_only: boolean;
  /** @minimum 0 */
  requests_per_minute: number;
  required_balance_buckets: string[];
  summary: string;
  supports_historical_fx: boolean;
  sync_modes: string[];
}

export interface ProviderTemplatePackResponse {
  content_hash: string;
  description: string;
  effective_date: string;
  is_synthetic: boolean;
  pack_id: string;
  provenance_source: string;
  providers: ProviderTemplateEntry[];
  schema_version: string;
  version: string;
}

export interface ProxyLinkInputDTO {
  effective_from: string;
  effective_until: string;
  instrument_id: string;
  known_at: string;
  manifest_hash: string;
  proxy_instrument_id: string;
  proxy_link_id: string;
  reason: string;
  scale_factor_str: string;
}

export interface ReauthOwnerRequestDTO {
  /**
     * @minLength 1
     * @maxLength 256
     */
  password: string;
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

export type ReconcileGateRequestDTOEnvironment = typeof ReconcileGateRequestDTOEnvironment[keyof typeof ReconcileGateRequestDTOEnvironment];


export const ReconcileGateRequestDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export interface ReconcileGateRequestDTO {
  confirmation_phrase: string;
  drill_id: string;
  environment: ReconcileGateRequestDTOEnvironment;
  reason: string;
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

export interface ReconciliationPolicyDTO {
  /**
     * @minLength 1
     * @maxLength 32
     */
  cash_tolerance?: string;
  freshness_limits?: Partial<Record<'order_execution' | 'rebalance' | 'risk_report' | 'analytics' | 'research', number>> | null;
  /**
     * @minLength 1
     * @maxLength 64
     */
  policy_version?: string;
  /**
     * @minLength 1
     * @maxLength 32
     */
  quantity_tolerance?: string;
}

export type ReconciliationRunResponseCompletenessFlag = typeof ReconciliationRunResponseCompletenessFlag[keyof typeof ReconciliationRunResponseCompletenessFlag];


export const ReconciliationRunResponseCompletenessFlag = {
  complete: 'complete',
  partial: 'partial',
  missing_gap: 'missing_gap',
  unverified: 'unverified',
} as const;

export type ReconciliationRunResponseEnvironment = typeof ReconciliationRunResponseEnvironment[keyof typeof ReconciliationRunResponseEnvironment];


export const ReconciliationRunResponseEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type ReconciliationRunResponseMode = typeof ReconciliationRunResponseMode[keyof typeof ReconciliationRunResponseMode];


export const ReconciliationRunResponseMode = {
  incremental: 'incremental',
  daily: 'daily',
  startup: 'startup',
  pretrade: 'pretrade',
} as const;

export interface ReconciliationRunResponse {
  analytics_stale: boolean;
  blocks_all_execution: boolean;
  completeness_flag: ReconciliationRunResponseCompletenessFlag;
  discrepancy_count: number;
  environment: ReconciliationRunResponseEnvironment;
  invariant_failures: number;
  mode: ReconciliationRunResponseMode;
  new_discrepancies: DiscrepancyResponse[];
  plan_invalidation_ids: string[];
  resolved_count: number;
  resolved_discrepancy_ids: string[];
  run_hash: string;
  run_id: string;
  snapshot_hash: string;
  source_id: string;
  still_open_discrepancy_ids: string[];
}

export interface RecordEvidenceRequest {
  acknowledge?: boolean;
  /**
     * @minLength 1
     * @maxLength 128
     */
  actor_id: string;
  evidence_hash?: string | null;
  /**
     * @minLength 1
     * @maxLength 512
     */
  note: string;
  recorded_at: string;
}

export interface RecoverOwnerRequestDTO {
  /**
     * @minLength 12
     * @maxLength 256
     */
  new_password: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  recovery_code: string;
}

export type RecoveryAuditEventDTOEnvironment = typeof RecoveryAuditEventDTOEnvironment[keyof typeof RecoveryAuditEventDTOEnvironment];


export const RecoveryAuditEventDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type RecoveryAuditEventDTOOutcome = typeof RecoveryAuditEventDTOOutcome[keyof typeof RecoveryAuditEventDTOOutcome];


export const RecoveryAuditEventDTOOutcome = {
  allowed: 'allowed',
  denied: 'denied',
  recorded: 'recorded',
} as const;

export type RecoveryAuditEventDTORedactedMetadata = { [key: string]: unknown };

export interface RecoveryAuditEventDTO {
  actor_id: string;
  created_at: string;
  environment: RecoveryAuditEventDTOEnvironment;
  event_id: string;
  event_type: string;
  outcome: RecoveryAuditEventDTOOutcome;
  reason_code: string;
  redacted_metadata: RecoveryAuditEventDTORedactedMetadata;
}

export type RecoveryGateDTOEnvironment = typeof RecoveryGateDTOEnvironment[keyof typeof RecoveryGateDTOEnvironment];


export const RecoveryGateDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type RecoveryGateDTOStatus = typeof RecoveryGateDTOStatus[keyof typeof RecoveryGateDTOStatus];


export const RecoveryGateDTOStatus = {
  open: 'open',
  reconciliation_required: 'reconciliation_required',
  draining: 'draining',
  migrating: 'migrating',
} as const;

export interface RecoveryGateDTO {
  backup_id: string | null;
  drill_id: string | null;
  environment: RecoveryGateDTOEnvironment;
  reason: string;
  status: RecoveryGateDTOStatus;
  updated_at: string;
  updated_by: string;
}

export type RecoveryStatusDTOEnvironment = typeof RecoveryStatusDTOEnvironment[keyof typeof RecoveryStatusDTOEnvironment];


export const RecoveryStatusDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type RestoreDrillDTOSourceEnvironment = typeof RestoreDrillDTOSourceEnvironment[keyof typeof RestoreDrillDTOSourceEnvironment];


export const RestoreDrillDTOSourceEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type RestoreDrillDTOStatus = typeof RestoreDrillDTOStatus[keyof typeof RestoreDrillDTOStatus];


export const RestoreDrillDTOStatus = {
  completed: 'completed',
  failed: 'failed',
  reconciled: 'reconciled',
} as const;

export type RestoreDrillDTOTargetEnvironment = typeof RestoreDrillDTOTargetEnvironment[keyof typeof RestoreDrillDTOTargetEnvironment];


export const RestoreDrillDTOTargetEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export interface RestoreDrillDTO {
  analytics_deferred_until_verified: boolean;
  backup_id: string;
  completed_at: string | null;
  drill_id: string;
  failure_reason: string | null;
  integrity_passed: boolean;
  isolated_target: boolean;
  manifest_verified: boolean;
  reconciled_at: string | null;
  reconciliation_required: boolean;
  safe_workflows_resumed: string[];
  source_environment: RestoreDrillDTOSourceEnvironment;
  started_at: string;
  status: RestoreDrillDTOStatus;
  target_environment: RestoreDrillDTOTargetEnvironment;
  unsafe_workflows_held: string[];
}

export type StartupValidationDTOEnvironment = typeof StartupValidationDTOEnvironment[keyof typeof StartupValidationDTOEnvironment];


export const StartupValidationDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type StartupValidationDTOGateStatus = typeof StartupValidationDTOGateStatus[keyof typeof StartupValidationDTOGateStatus];


export const StartupValidationDTOGateStatus = {
  open: 'open',
  reconciliation_required: 'reconciliation_required',
  draining: 'draining',
  migrating: 'migrating',
} as const;

export interface StartupValidationDTO {
  backup_key_configured: boolean;
  backup_key_distinct_from_vault: boolean;
  blockers: string[];
  checked_at: string;
  environment: StartupValidationDTOEnvironment;
  gate_status: StartupValidationDTOGateStatus;
  ready_for_side_effects: boolean;
  schema_matches: boolean;
}

export interface RecoveryStatusDTO {
  environment: RecoveryStatusDTOEnvironment;
  gate: RecoveryGateDTO;
  latest_backup: BackupRecordDTO | null;
  latest_drill: RestoreDrillDTO | null;
  policy: BackupPolicyDTO;
  startup_validation: StartupValidationDTO;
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

export interface ResolveIncidentRequest {
  reason: string;
}

export type ResumeEmergencyStopRequestScope = typeof ResumeEmergencyStopRequestScope[keyof typeof ResumeEmergencyStopRequestScope];


export const ResumeEmergencyStopRequestScope = {
  global: 'global',
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface ResumeEmergencyStopRequest {
  /**
     * @minLength 1
     * @maxLength 128
     */
  actor?: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  confirmation_phrase: string;
  correlation_id?: string | null;
  /**
     * @minLength 1
     * @maxLength 256
     */
  reason: string;
  scope: ResumeEmergencyStopRequestScope;
}

export interface RetentionPolicyDTO {
  created_at: string;
  effective_from: string;
  effective_until?: string | null;
  export_allowed: boolean;
  known_at: string;
  manifest_hash: string;
  policy_id: string;
  provider_id: string;
  reason: string;
  redistribution_allowed: boolean;
  retention_limit_days?: number | null;
}

export interface RetentionPolicyInputDTO {
  effective_from: string;
  effective_until?: string | null;
  export_allowed: boolean;
  known_at: string;
  manifest_hash: string;
  policy_id: string;
  provider_id: string;
  reason: string;
  redistribution_allowed: boolean;
  retention_limit_days?: number | null;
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

export interface ReverseOverrideRequestDTO {
  author: string;
  known_at: string;
  reason: string;
  reversal_id: string;
}

export interface RotateSecretRequestDTO {
  /**
     * @minLength 1
     * @maxLength 4096
     */
  new_plaintext: string;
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

export type RunReconciliationRequestMode = typeof RunReconciliationRequestMode[keyof typeof RunReconciliationRequestMode];


export const RunReconciliationRequestMode = {
  incremental: 'incremental',
  daily: 'daily',
  startup: 'startup',
  pretrade: 'pretrade',
} as const;

export interface RunReconciliationRequest {
  /**
     * @minLength 1
     * @maxLength 128
     */
  idempotency_key: string;
  known_external_trade_ids?: string[];
  ledger_balanced?: boolean;
  mode: RunReconciliationRequestMode;
  now: string;
  pending_plans?: PendingPlanRefDTO[];
  policy?: ReconciliationPolicyDTO;
  /**
     * @minLength 1
     * @maxLength 128
     */
  run_id: string;
  snapshot: ExternalBrokerSnapshotDTO;
}

export type RunRestoreDrillRequestDTOTargetEnvironment = typeof RunRestoreDrillRequestDTOTargetEnvironment[keyof typeof RunRestoreDrillRequestDTOTargetEnvironment];


export const RunRestoreDrillRequestDTOTargetEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export interface RunRestoreDrillRequestDTO {
  backup_id: string;
  isolated_target?: boolean;
  target_environment?: RunRestoreDrillRequestDTOTargetEnvironment;
}

export type SecurityAuditEventDTOEnvironment = typeof SecurityAuditEventDTOEnvironment[keyof typeof SecurityAuditEventDTOEnvironment];


export const SecurityAuditEventDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type SecurityAuditEventDTOOutcome = typeof SecurityAuditEventDTOOutcome[keyof typeof SecurityAuditEventDTOOutcome];


export const SecurityAuditEventDTOOutcome = {
  allowed: 'allowed',
  denied: 'denied',
  recorded: 'recorded',
} as const;

export type SecurityAuditEventDTORedactedMetadata = {[key: string]: string | number | boolean};

export interface SecurityAuditEventDTO {
  actor_id: string;
  actor_kind: string;
  correlation_id?: string | null;
  created_at: string;
  environment: SecurityAuditEventDTOEnvironment;
  event_id: string;
  event_type: string;
  outcome: SecurityAuditEventDTOOutcome;
  reason_code: string;
  redacted_metadata: SecurityAuditEventDTORedactedMetadata;
}

export type SecurityStatusDTOAuthMode = typeof SecurityStatusDTOAuthMode[keyof typeof SecurityStatusDTOAuthMode];


export const SecurityStatusDTOAuthMode = {
  local_optional: 'local_optional',
  required: 'required',
} as const;

export interface SecurityStatusDTO {
  active_machine_identity_count: number;
  active_secret_count: number;
  active_session_count: number;
  auth_mode: SecurityStatusDTOAuthMode;
  auth_required: boolean;
  bootstrapped: boolean;
  household_visibility: HouseholdVisibilityPolicyDTO;
  lockdown: LockdownStatusDTO;
  remote_access_requires_auth: boolean;
  research_credential_isolation?: 'fail_closed';
}

export type SetPositionDesignationRequestDesignationKind = typeof SetPositionDesignationRequestDesignationKind[keyof typeof SetPositionDesignationRequestDesignationKind];


export const SetPositionDesignationRequestDesignationKind = {
  managed: 'managed',
  protected: 'protected',
  unmanaged: 'unmanaged',
} as const;

export interface SetPositionDesignationRequest {
  /**
     * @minLength 1
     * @maxLength 128
     */
  designation_id: string;
  designation_kind: SetPositionDesignationRequestDesignationKind;
  effective_at: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  instrument_id: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  ledger_account_id: string;
  lot_id?: string | null;
  protected_quantity?: string | null;
  /**
     * @minLength 1
     * @maxLength 256
     */
  reason: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  set_by: string;
}

export interface SettlementDateResultDTO {
  settlement_calendar_id: string;
  settlement_cycle_days: number;
  settlement_date: string;
  skipped_settlement_holidays: string[];
  skipped_weekends: string[];
  snapshot_hash: string;
  trade_date: string;
  winning_tier_ids: string[];
}

export interface SimAccountCreateDTO {
  /**
     * @minLength 1
     * @maxLength 128
     */
  account_id: string;
  /**
     * @minLength 3
     * @maxLength 3
     */
  currency?: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  initial_cash?: string;
  reset?: boolean;
  /** @minimum 0 */
  seed?: number;
}

export type SimAccountDTOPositions = {[key: string]: string};

export interface SimAccountDTO {
  account_id: string;
  cash_balance: string;
  currency: string;
  environment: 'simulated';
  positions: SimAccountDTOPositions;
  seed: number;
  sequence_no: number;
  updated_at: string;
}

export interface SimCancelDTO {
  cancel_id: string;
  canceled_remainder_qty: string;
  confirmed_filled_qty: string;
  order_id: string;
  resolved_at: string;
  status: string;
}

export interface SimCancelInputDTO {
  cancel_id?: string | null;
  canceled_at?: string | null;
}

export type SimDstReportDTOBaselineFilledQty = {[key: string]: string};

export type SimDstReportDTOBaselinePositions = {[key: string]: string};

export type SimDstReportDTOFaultyFilledQty = {[key: string]: string};

export type SimDstReportDTOFaultyPositions = {[key: string]: string};

export interface SimDstStepDTO {
  at: string;
  detail: string;
  kind: string;
  order_id: string | null;
  step: number;
}

export interface SimDstReportDTO {
  approval_rejections: number;
  baseline_cash: string;
  baseline_filled_qty: SimDstReportDTOBaselineFilledQty;
  baseline_positions: SimDstReportDTOBaselinePositions;
  baseline_trade_count: number;
  blind_retries_blocked: number;
  cancel_responses_dropped: number;
  delayed_flushed: number;
  failure_reason: string | null;
  fault_event_count: number;
  faulty_cash: string;
  faulty_filled_qty: SimDstReportDTOFaultyFilledQty;
  faulty_positions: SimDstReportDTOFaultyPositions;
  faulty_trade_count: number;
  fills_applied: number;
  fills_attempted: number;
  fills_deduplicated: number;
  orders_submitted: number;
  passed: boolean;
  restarts_performed: number;
  seed: number;
  steps: SimDstStepDTO[];
  submit_responses_dropped: number;
}

export interface SimDstRunRequestDTO {
  /**
     * @minimum 0
     * @maximum 10000
     */
  crash_restart_bps?: number;
  /**
     * @minimum 0
     * @maximum 10000
     */
  delay_fill_bps?: number;
  /**
     * @minimum 0
     * @maximum 10000
     */
  drop_cancel_bps?: number;
  /**
     * @minimum 0
     * @maximum 10000
     */
  drop_submit_bps?: number;
  /**
     * @minimum 0
     * @maximum 10000
     */
  duplicate_fill_bps?: number;
  include_approval_checks?: boolean;
  /**
     * @minLength 1
     * @maxLength 64
     */
  initial_cash?: string;
  /**
     * @minimum 1
     * @maximum 10
     */
  max_fills_per_order?: number;
  /**
     * @minimum 1
     * @maximum 50
     */
  order_count?: number;
  reorder_fills?: boolean;
  /**
     * @minimum 0
     * @maximum 9007199254740991
     */
  seed?: number;
}

export type SimEventDTODetail = { [key: string]: unknown };

export interface SimEventDTO {
  account_id: string;
  detail: SimEventDTODetail;
  environment: 'simulated';
  event_id: string;
  event_type: string;
  order_id: string | null;
  recorded_at: string;
  sequence_no: number;
}

export interface SimFillDTO {
  applied: boolean;
  currency: string;
  executed_at: string;
  fee: string;
  fill_id: string;
  idempotency_key: string;
  order_id: string;
  price: string;
  quantity: string;
  sequence_no: number;
}

export interface SimFillInputDTO {
  executed_at?: string | null;
  /**
     * @minLength 1
     * @maxLength 64
     */
  fee?: string;
  fill_id?: string | null;
  /**
     * @minLength 1
     * @maxLength 64
     */
  price: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  quantity: string;
}

export type SimOrderDTOOrderType = typeof SimOrderDTOOrderType[keyof typeof SimOrderDTOOrderType];


export const SimOrderDTOOrderType = {
  market: 'market',
  limit: 'limit',
} as const;

export type SimOrderDTOPredictedCost = { [key: string]: unknown };

export type SimOrderDTORealizedCost = { [key: string]: unknown } | null;

export type SimOrderDTOSide = typeof SimOrderDTOSide[keyof typeof SimOrderDTOSide];


export const SimOrderDTOSide = {
  buy: 'buy',
  sell: 'sell',
} as const;

export type SimOrderDTOTimeInForce = typeof SimOrderDTOTimeInForce[keyof typeof SimOrderDTOTimeInForce];


export const SimOrderDTOTimeInForce = {
  day: 'day',
  gtc: 'gtc',
} as const;

export interface SimOrderDTO {
  account_id: string;
  client_order_id: string;
  decision_id: string;
  depends_on: string[];
  environment: 'simulated';
  filled_qty: string;
  instrument_id: string;
  limit_price: string | null;
  order_id: string;
  order_type: SimOrderDTOOrderType;
  ordered_qty: string;
  predicted_cost: SimOrderDTOPredictedCost;
  provider_template_id: string;
  realized_cost: SimOrderDTORealizedCost;
  remaining_qty: string;
  side: SimOrderDTOSide;
  sleeve_id: string;
  status: string;
  submission_unknown: boolean;
  symbol: string;
  time_in_force: SimOrderDTOTimeInForce;
  updated_at: string;
}

export type SimOrderSubmitDTOFaultMode = typeof SimOrderSubmitDTOFaultMode[keyof typeof SimOrderSubmitDTOFaultMode];


export const SimOrderSubmitDTOFaultMode = {
  none: 'none',
  drop_submit_response: 'drop_submit_response',
  crash_after_accept: 'crash_after_accept',
  delay_fill: 'delay_fill',
  duplicate_fill: 'duplicate_fill',
  drop_cancel_response: 'drop_cancel_response',
} as const;

export type SimOrderSubmitDTOOrderType = typeof SimOrderSubmitDTOOrderType[keyof typeof SimOrderSubmitDTOOrderType];


export const SimOrderSubmitDTOOrderType = {
  market: 'market',
  limit: 'limit',
} as const;

export type SimOrderSubmitDTOSide = typeof SimOrderSubmitDTOSide[keyof typeof SimOrderSubmitDTOSide];


export const SimOrderSubmitDTOSide = {
  buy: 'buy',
  sell: 'sell',
} as const;

export type SimOrderSubmitDTOTimeInForce = typeof SimOrderSubmitDTOTimeInForce[keyof typeof SimOrderSubmitDTOTimeInForce];


export const SimOrderSubmitDTOTimeInForce = {
  day: 'day',
  gtc: 'gtc',
} as const;

export interface SimOrderSubmitDTO {
  /**
     * @minLength 1
     * @maxLength 128
     */
  account_id: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  adv_quantity?: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  client_order_id: string;
  /**
     * @minLength 3
     * @maxLength 3
     */
  currency?: string;
  /**
     * @minLength 1
     * @maxLength 128
     */
  decision_id?: string;
  depends_on?: string[];
  environment?: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  expected_price: string;
  fault_mode?: SimOrderSubmitDTOFaultMode;
  /**
     * @minLength 1
     * @maxLength 128
     */
  instrument_id: string;
  limit_price?: string | null;
  /**
     * @minimum 0
     * @maximum 10000
     */
  max_slippage_bps?: number;
  order_type: SimOrderSubmitDTOOrderType;
  /**
     * @minLength 1
     * @maxLength 64
     */
  provider_template_id?: string;
  /**
     * @minLength 1
     * @maxLength 64
     */
  quantity: string;
  quote_price?: string | null;
  side: SimOrderSubmitDTOSide;
  /**
     * @minLength 1
     * @maxLength 128
     */
  sleeve_id?: string;
  submitted_at?: string | null;
  /**
     * @minLength 1
     * @maxLength 32
     */
  symbol: string;
  time_in_force?: SimOrderSubmitDTOTimeInForce;
}

export interface SimReconcileInputDTO {
  /**
     * @minLength 1
     * @maxLength 128
     */
  account_id: string;
  as_of?: string | null;
}

export type SimReconcileResultDTOPositions = {[key: string]: string};

export interface SimReconcileResultDTO {
  account_id: string;
  as_of: string;
  cash_balance: string;
  environment: 'simulated';
  positions: SimReconcileResultDTOPositions;
  reconciled_order_ids: string[];
  trade_count: number;
}

export type SimulateTelemetryRequestEnvironment = typeof SimulateTelemetryRequestEnvironment[keyof typeof SimulateTelemetryRequestEnvironment];


export const SimulateTelemetryRequestEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type SimulateTelemetryRequestMetadata = { [key: string]: unknown };

export interface SimulateTelemetryRequest {
  /**
     * @minLength 1
     * @maxLength 64
     */
  component?: string;
  environment?: SimulateTelemetryRequestEnvironment;
  /**
     * @minLength 1
     * @maxLength 64
     */
  event_name: string;
  metadata?: SimulateTelemetryRequestMetadata;
  posthog_online?: boolean;
}

export type SimulateTelemetryResponseSanitizedMetadata = {[key: string]: string | number | boolean};

export interface SimulateTelemetryResponse {
  accepted: boolean;
  posthog_delivered: number;
  posthog_offline_failures: number;
  queue_dropped: number;
  replay_enabled: boolean;
  sanitized_metadata: SimulateTelemetryResponseSanitizedMetadata;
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
  yaml: 'yaml',
} as const;

export type StrategyDslCompileRequestGrantedCapabilities = { [key: string]: unknown } | null;

export interface StrategyDslCompileRequest {
  execution_mode?: StrategyDslCompileRequestExecutionMode;
  format?: StrategyDslCompileRequestFormat;
  granted_capabilities?: StrategyDslCompileRequestGrantedCapabilities;
  raw: string;
}

export type StrategyExecutionConfigDTOEnvironment = typeof StrategyExecutionConfigDTOEnvironment[keyof typeof StrategyExecutionConfigDTOEnvironment];


export const StrategyExecutionConfigDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type StrategyExecutionConfigDTOExecutionMode = typeof StrategyExecutionConfigDTOExecutionMode[keyof typeof StrategyExecutionConfigDTOExecutionMode];


export const StrategyExecutionConfigDTOExecutionMode = {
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

export interface StrategyExecutionConfigDTO {
  authorization_ref?: string | null;
  config_hash: string;
  config_snapshot_id: string;
  environment: StrategyExecutionConfigDTOEnvironment;
  execution_mode: StrategyExecutionConfigDTOExecutionMode;
  instance_id: string;
  intraday_enabled?: boolean;
  intraday_min_interval_seconds?: number;
  max_concurrency?: number;
  memory_budget_mb?: number;
  partition_ref?: string | null;
  promotion_evidence_hash?: string | null;
  strategy_id: string;
  updated_at?: string | null;
}

export interface SymbolMappingDTO {
  content_hash: string;
  effective_from: string;
  effective_until?: string | null;
  instrument_id: string;
  known_at: string;
  mapping_id: string;
  published_at?: string | null;
  /** @minimum 1 */
  revision?: number;
  source_provider_id: string;
  symbol: string;
  venue_mic: string;
}

export interface SymbolMappingInputDTO {
  effective_from: string;
  effective_until?: string | null;
  known_at: string;
  mapping_id: string;
  published_at?: string | null;
  /** @minimum 1 */
  revision?: number;
  source_provider_id: string;
  symbol: string;
  venue_mic: string;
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

export interface TaxTypeDescriptor {
  allows_paper_simulation: boolean;
  allows_tax_lots: boolean;
  default_read_only: boolean;
  description: string;
  label: string;
  tax_advantaged: boolean;
  tax_type_id: string;
}

export interface TaxTypePackResponse {
  content_hash: string;
  effective_date: string;
  is_synthetic: boolean;
  pack_id: string;
  provenance_source: string;
  tax_types: TaxTypeDescriptor[];
  version: string;
}

export type TransactionDTOCompletenessFlag = typeof TransactionDTOCompletenessFlag[keyof typeof TransactionDTOCompletenessFlag];


export const TransactionDTOCompletenessFlag = {
  complete: 'complete',
  partial: 'partial',
  missing_gap: 'missing_gap',
  unverified: 'unverified',
} as const;

export interface TransactionDTO {
  account_id: string;
  amount: string;
  completeness_flag: TransactionDTOCompletenessFlag;
  currency: string;
  external_tx_id: string | null;
  fingerprint: string;
  price: string | null;
  quantity: string;
  recorded_at: string;
  source_import_id: string | null;
  symbol: string | null;
  trade_date: string;
  transaction_id: string;
  tx_kind: string;
}

export type TriggerEmergencyStopRequestScope = typeof TriggerEmergencyStopRequestScope[keyof typeof TriggerEmergencyStopRequestScope];


export const TriggerEmergencyStopRequestScope = {
  global: 'global',
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface TriggerEmergencyStopRequest {
  /**
     * @minLength 1
     * @maxLength 128
     */
  actor?: string;
  correlation_id?: string | null;
  /**
     * @minLength 1
     * @maxLength 256
     */
  reason: string;
  scope: TriggerEmergencyStopRequestScope;
}

export interface TriggerLockdownRequestDTO {
  /**
     * @minLength 1
     * @maxLength 256
     */
  reason: string;
}

export type UnresolvedFailureDTOClassification = typeof UnresolvedFailureDTOClassification[keyof typeof UnresolvedFailureDTOClassification];


export const UnresolvedFailureDTOClassification = {
  transient_exhausted: 'transient_exhausted',
  persistence_loss: 'persistence_loss',
  resource_pressure: 'resource_pressure',
  clock_drift: 'clock_drift',
  unknown_effect: 'unknown_effect',
  external_dependency: 'external_dependency',
  policy_blocked: 'policy_blocked',
  manual_intervention: 'manual_intervention',
} as const;

export type UnresolvedFailureDTOEnvironment = typeof UnresolvedFailureDTOEnvironment[keyof typeof UnresolvedFailureDTOEnvironment];


export const UnresolvedFailureDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type UnresolvedFailureDTOOperationKind = typeof UnresolvedFailureDTOOperationKind[keyof typeof UnresolvedFailureDTOOperationKind];


export const UnresolvedFailureDTOOperationKind = {
  read_only: 'read_only',
  idempotent_write: 'idempotent_write',
  checkpoint: 'checkpoint',
  side_effect: 'side_effect',
  reconciliation: 'reconciliation',
  research: 'research',
} as const;

export interface UnresolvedFailureDTO {
  classification: UnresolvedFailureDTOClassification;
  environment: UnresolvedFailureDTOEnvironment;
  failure_id: string;
  occurred_at: string;
  operation_kind: UnresolvedFailureDTOOperationKind;
  resolution_note: string | null;
  resolved: boolean;
  resolved_at: string | null;
  retry_attempts: number;
  sanitized_reason: string;
  workflow_id: string;
}

export type UpsertFreshnessPolicyRequestDecisionType = typeof UpsertFreshnessPolicyRequestDecisionType[keyof typeof UpsertFreshnessPolicyRequestDecisionType];


export const UpsertFreshnessPolicyRequestDecisionType = {
  order_execution: 'order_execution',
  rebalance: 'rebalance',
  risk_report: 'risk_report',
  analytics: 'analytics',
  research: 'research',
} as const;

export interface UpsertFreshnessPolicyRequest {
  decision_type: UpsertFreshnessPolicyRequestDecisionType;
  /**
     * @maximum 31536000
     * @exclusiveMinimum 0
     */
  max_age_seconds: number;
  /**
     * @minLength 1
     * @maxLength 64
     */
  policy_version?: string;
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

export type VaultSecretMetadataDTOEnvironment = typeof VaultSecretMetadataDTOEnvironment[keyof typeof VaultSecretMetadataDTOEnvironment];


export const VaultSecretMetadataDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type VaultSecretMetadataDTOStatus = typeof VaultSecretMetadataDTOStatus[keyof typeof VaultSecretMetadataDTOStatus];


export const VaultSecretMetadataDTOStatus = {
  active: 'active',
  rotated: 'rotated',
  revoked: 'revoked',
} as const;

export interface VaultSecretMetadataDTO {
  created_at: string;
  environment: VaultSecretMetadataDTOEnvironment;
  key_version: number;
  name: string;
  purpose: string;
  revoked_at?: string | null;
  rotated_from_id?: string | null;
  secret_id: string;
  status: VaultSecretMetadataDTOStatus;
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

export type WorkerPoolBudgetDTOEnvironment = typeof WorkerPoolBudgetDTOEnvironment[keyof typeof WorkerPoolBudgetDTOEnvironment];


export const WorkerPoolBudgetDTOEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export interface WorkerPoolBudgetDTO {
  cpu_shares: number;
  environment: WorkerPoolBudgetDTOEnvironment;
  max_concurrent_activities: number;
  max_concurrent_workflow_tasks: number;
  memory_budget_mb: number;
  pauses_on_memory_pressure: boolean;
  priority: number;
  task_queue: string;
}

export type YieldCurvePointOutReleaseKind = typeof YieldCurvePointOutReleaseKind[keyof typeof YieldCurvePointOutReleaseKind];


export const YieldCurvePointOutReleaseKind = {
  first_release: 'first_release',
  revised: 'revised',
} as const;

export interface YieldCurvePointOut {
  is_revised: boolean;
  known_at: string;
  name: string;
  published_at: string;
  release_kind: YieldCurvePointOutReleaseKind;
  revision_number: number;
  series_id: string;
  tenor_months: number;
  unit: string;
  value_str: string;
}

export interface YieldCurveResponse {
  as_of_known_at: string;
  curve_date: string;
  points: YieldCurvePointOut[];
}

export type ListCalendarEventsParams = {
  start_date?: string | null;
  end_date?: string | null;
  event_kind?: ListCalendarEventsEventKind;
  instrument_id?: string | null;
  calendar_id?: string | null;
};

export type ListCalendarEventsEventKind = typeof ListCalendarEventsEventKind[keyof typeof ListCalendarEventsEventKind] | null;


export const ListCalendarEventsEventKind = {
  macro_release: 'macro_release',
  dividend_ex_date: 'dividend_ex_date',
  dividend_pay_date: 'dividend_pay_date',
  corporate_action: 'corporate_action',
  rebalance_window: 'rebalance_window',
  trading_halt: 'trading_halt',
  exchange_early_close: 'exchange_early_close',
  settlement_holiday: 'settlement_holiday',
  bank_holiday: 'bank_holiday',
  custom: 'custom',
} as const;

export type ResolveCalendarDayParams = {
  /**
   * @minLength 1
   * @maxLength 64
   */
  calendar_id: string;
  calendar_kind: ResolveCalendarDayCalendarKind;
  /**
   * @minLength 10
   * @maxLength 10
   */
  target_date: string;
};

export type ResolveCalendarDayCalendarKind = typeof ResolveCalendarDayCalendarKind[keyof typeof ResolveCalendarDayCalendarKind];


export const ResolveCalendarDayCalendarKind = {
  trading: 'trading',
  settlement: 'settlement',
  bank: 'bank',
  exceptional_override: 'exceptional_override',
} as const;

export type ComputeSettlementDateParams = {
  /**
   * @minLength 10
   * @maxLength 10
   */
  trade_date: string;
  /**
   * @minimum 0
   * @maximum 10
   */
  cycle_days: number;
  /**
   * @minLength 1
   * @maxLength 64
   */
  settlement_calendar_id: string;
};

export type ListConfigTemplatesParams = {
  schema_id?: string | null;
};

export type ListExecutionModeAuditEventsParams = {
  environment?: ListExecutionModeAuditEventsEnvironment;
  strategy_id?: string | null;
  /**
   * @minimum 1
   * @maximum 500
   */
  limit?: number;
};

export type ListExecutionModeAuditEventsEnvironment = typeof ListExecutionModeAuditEventsEnvironment[keyof typeof ListExecutionModeAuditEventsEnvironment];


export const ListExecutionModeAuditEventsEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type ListStrategyExecutionConfigsParams = {
  environment?: ListStrategyExecutionConfigsEnvironment;
};

export type ListStrategyExecutionConfigsEnvironment = typeof ListStrategyExecutionConfigsEnvironment[keyof typeof ListStrategyExecutionConfigsEnvironment];


export const ListStrategyExecutionConfigsEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type GetCapabilityHealthParams = {
  environment?: GetCapabilityHealthEnvironment;
};

export type GetCapabilityHealthEnvironment = typeof GetCapabilityHealthEnvironment[keyof typeof GetCapabilityHealthEnvironment];


export const GetCapabilityHealthEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type GetWorkflowCheckpointParams = {
  environment?: GetWorkflowCheckpointEnvironment;
};

export type GetWorkflowCheckpointEnvironment = typeof GetWorkflowCheckpointEnvironment[keyof typeof GetWorkflowCheckpointEnvironment];


export const GetWorkflowCheckpointEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type ListUnresolvedFailuresParams = {
  environment?: ListUnresolvedFailuresEnvironment;
  include_resolved?: boolean;
};

export type ListUnresolvedFailuresEnvironment = typeof ListUnresolvedFailuresEnvironment[keyof typeof ListUnresolvedFailuresEnvironment];


export const ListUnresolvedFailuresEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type GetHoldingsCoverageParams = {
  instrument_ids?: string[] | null;
  as_of_known_at?: string | null;
};

export type ListHoldingsSnapshotsParams = {
  parent_instrument_id?: string | null;
  as_of_known_at?: string | null;
};

export type ResolveHoldingsLookThroughParams = {
  as_of_known_at?: string | null;
  /**
   * @minimum 1
   * @maximum 64
   */
  max_depth?: number;
};

export type ListInstrumentsParams = {
  is_research_only?: boolean | null;
  instrument_class?: ListInstrumentsInstrumentClass;
};

export type ListInstrumentsInstrumentClass = typeof ListInstrumentsInstrumentClass[keyof typeof ListInstrumentsInstrumentClass] | null;


export const ListInstrumentsInstrumentClass = {
  etf: 'etf',
  equity: 'equity',
  cash_equivalent: 'cash_equivalent',
  fixed_income: 'fixed_income',
  mutual_fund: 'mutual_fund',
  option: 'option',
  future: 'future',
  other_approved: 'other_approved',
} as const;

export type ResolveSymbolParams = {
  /**
   * @minLength 1
   * @maxLength 32
   */
  symbol: string;
  /**
   * @minLength 4
   * @maxLength 4
   */
  venue_mic: string;
  /** @minLength 1 */
  effective_at: string;
  /** @minLength 1 */
  as_of_known_at: string;
};

export type ResolveInstrumentDayParams = {
  /**
   * @minLength 10
   * @maxLength 10
   */
  target_date: string;
  as_of_known_at?: string | null;
};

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

export type ListMacroSeriesParams = {
  series_kind?: ListMacroSeriesSeriesKind;
};

export type ListMacroSeriesSeriesKind = typeof ListMacroSeriesSeriesKind[keyof typeof ListMacroSeriesSeriesKind] | null;


export const ListMacroSeriesSeriesKind = {
  economic_indicator: 'economic_indicator',
  yield_curve_point: 'yield_curve_point',
  credit_spread: 'credit_spread',
  financing_rate: 'financing_rate',
} as const;

export type GetMacroVintagesParams = {
  as_of_known_at?: string | null;
  mode?: GetMacroVintagesMode;
};

export type GetMacroVintagesMode = typeof GetMacroVintagesMode[keyof typeof GetMacroVintagesMode];


export const GetMacroVintagesMode = {
  first_release: 'first_release',
  latest_as_of: 'latest_as_of',
  full_history: 'full_history',
} as const;

export type GetYieldCurveParams = {
  as_of_known_at?: string | null;
};

export type ListMarketDataProvidersParams = {
  tier?: ListMarketDataProvidersTier;
  enabled_only?: boolean;
};

export type ListMarketDataProvidersTier = typeof ListMarketDataProvidersTier[keyof typeof ListMarketDataProvidersTier] | null;


export const ListMarketDataProvidersTier = {
  free_baseline: 'free_baseline',
  costed_upgrade: 'costed_upgrade',
} as const;

export type GetAlertPolicyParams = {
  environment?: GetAlertPolicyEnvironment;
};

export type GetAlertPolicyEnvironment = typeof GetAlertPolicyEnvironment[keyof typeof GetAlertPolicyEnvironment];


export const GetAlertPolicyEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type GetLocalDiagnosticsParams = {
  environment?: GetLocalDiagnosticsEnvironment;
};

export type GetLocalDiagnosticsEnvironment = typeof GetLocalDiagnosticsEnvironment[keyof typeof GetLocalDiagnosticsEnvironment];


export const GetLocalDiagnosticsEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type GetHealthDigestParams = {
  environment?: GetHealthDigestEnvironment;
  /**
   * @minLength 1
   * @maxLength 64
   */
  template_name?: string;
};

export type GetHealthDigestEnvironment = typeof GetHealthDigestEnvironment[keyof typeof GetHealthDigestEnvironment];


export const GetHealthDigestEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type ListHeartbeatsParams = {
  environment?: ListHeartbeatsEnvironment;
};

export type ListHeartbeatsEnvironment = typeof ListHeartbeatsEnvironment[keyof typeof ListHeartbeatsEnvironment];


export const ListHeartbeatsEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type ListOperationalHistoryParams = {
  environment?: ListOperationalHistoryEnvironment;
  /**
   * @minimum 1
   * @maximum 500
   */
  limit?: number;
};

export type ListOperationalHistoryEnvironment = typeof ListOperationalHistoryEnvironment[keyof typeof ListOperationalHistoryEnvironment];


export const ListOperationalHistoryEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type ListIncidentsParams = {
  environment?: ListIncidentsEnvironment;
  status?: ListIncidentsStatus;
};

export type ListIncidentsEnvironment = typeof ListIncidentsEnvironment[keyof typeof ListIncidentsEnvironment] | null;


export const ListIncidentsEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
} as const;

export type ListIncidentsStatus = typeof ListIncidentsStatus[keyof typeof ListIncidentsStatus] | null;


export const ListIncidentsStatus = {
  open: 'open',
  acknowledged: 'acknowledged',
  resolved: 'resolved',
} as const;

export type ListPriceBarsParams = {
  instrument_id: string;
  start_date?: string | null;
  end_date?: string | null;
  as_of_known_at?: string | null;
  as_of_date?: string | null;
  require_as_of?: boolean;
  granularity?: ListPriceBarsGranularity;
  include_adjusted?: boolean;
  adjustment_version?: string | null;
  include_proxy?: boolean;
  backend?: ListPriceBarsBackend;
};

export type ListPriceBarsGranularity = typeof ListPriceBarsGranularity[keyof typeof ListPriceBarsGranularity];


export const ListPriceBarsGranularity = {
  daily: 'daily',
  minute_1: 'minute_1',
  minute_5: 'minute_5',
  hour_1: 'hour_1',
} as const;

export type ListPriceBarsBackend = typeof ListPriceBarsBackend[keyof typeof ListPriceBarsBackend];


export const ListPriceBarsBackend = {
  postgres: 'postgres',
  duckdb: 'duckdb',
} as const;

export type ListPriceConflictsParams = {
  instrument_id?: string | null;
};

export type CreatePriceCorporateAction200 = { [key: string]: unknown };

export type GetPriceCoverageParams = {
  start_date?: string;
  end_date?: string;
  as_of_known_at?: string | null;
};

export type ExportPriceDatasetParquetParams = {
  /**
   * @minLength 10
   * @maxLength 10
   */
  as_of_date: string;
  as_of_known_at?: string | null;
};

export type CreatePriceOverride200 = { [key: string]: unknown };

export type ReversePriceOverride200 = { [key: string]: unknown };

export type CreatePriceProxyLink200 = { [key: string]: unknown };

export type ListPriceRetentionPoliciesParams = {
  provider_id?: string | null;
};

export type ListDiscrepanciesParams = {
  status?: ListDiscrepanciesStatus;
  scope_key?: string | null;
};

export type ListDiscrepanciesStatus = typeof ListDiscrepanciesStatus[keyof typeof ListDiscrepanciesStatus] | null;


export const ListDiscrepanciesStatus = {
  open: 'open',
  evidence_recorded: 'evidence_recorded',
  acknowledged: 'acknowledged',
  verified_resolved: 'verified_resolved',
} as const;

export type CheckFinancialInvariantsParams = {
  /**
   * @minLength 1
   * @maxLength 64
   */
  now: string;
  ledger_balanced?: boolean;
};

export type ListRecoveryAuditEventsParams = {
  environment?: ListRecoveryAuditEventsEnvironment;
  /**
   * @minimum 1
   * @maximum 500
   */
  limit?: number;
};

export type ListRecoveryAuditEventsEnvironment = typeof ListRecoveryAuditEventsEnvironment[keyof typeof ListRecoveryAuditEventsEnvironment] | null;


export const ListRecoveryAuditEventsEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type ListBackupsParams = {
  environment?: ListBackupsEnvironment;
  /**
   * @minimum 1
   * @maximum 200
   */
  limit?: number;
};

export type ListBackupsEnvironment = typeof ListBackupsEnvironment[keyof typeof ListBackupsEnvironment] | null;


export const ListBackupsEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type ListDeploymentGatesParams = {
  environment?: ListDeploymentGatesEnvironment;
  /**
   * @minimum 1
   * @maximum 200
   */
  limit?: number;
};

export type ListDeploymentGatesEnvironment = typeof ListDeploymentGatesEnvironment[keyof typeof ListDeploymentGatesEnvironment] | null;


export const ListDeploymentGatesEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type ListRestoreDrillsParams = {
  environment?: ListRestoreDrillsEnvironment;
  /**
   * @minimum 1
   * @maximum 200
   */
  limit?: number;
};

export type ListRestoreDrillsEnvironment = typeof ListRestoreDrillsEnvironment[keyof typeof ListRestoreDrillsEnvironment] | null;


export const ListRestoreDrillsEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type GetBackupPolicyParams = {
  environment?: GetBackupPolicyEnvironment;
};

export type GetBackupPolicyEnvironment = typeof GetBackupPolicyEnvironment[keyof typeof GetBackupPolicyEnvironment];


export const GetBackupPolicyEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type GetRecoveryStatusParams = {
  environment?: GetRecoveryStatusEnvironment;
};

export type GetRecoveryStatusEnvironment = typeof GetRecoveryStatusEnvironment[keyof typeof GetRecoveryStatusEnvironment];


export const GetRecoveryStatusEnvironment = {
  research: 'research',
  simulated: 'simulated',
  shadow: 'shadow',
  live: 'live',
  system: 'system',
} as const;

export type ListSecurityAuditEventsParams = {
  /**
   * @minimum 1
   * @maximum 500
   */
  limit?: number;
};

export type LogoutOwner200 = {[key: string]: string};

export type ListSimulatorEventsParams = {
  account_id?: string | null;
  /**
   * @minimum 1
   * @maximum 500
   */
  limit?: number;
};

export type ListSimulatorOrdersParams = {
  account_id?: string | null;
};

export type ListSimulatorTemplates200Item = { [key: string]: unknown };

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

export type listAccountsResponse200 = {
  data: AccountDTO[]
  status: 200
}

export type listAccountsResponse503 = {
  data: void
  status: 503
}

export type listAccountsResponseSuccess = (listAccountsResponse200) & {
  headers: Headers;
};
export type listAccountsResponseError = (listAccountsResponse503) & {
  headers: Headers;
};

export type listAccountsResponse = (listAccountsResponseSuccess | listAccountsResponseError)

export const getListAccountsUrl = () => {




  return `/api/v1/accounts`
}

/**
 * @summary List Accounts Route
 */
export const listAccounts = async ( options?: RequestInit): Promise<listAccountsResponse> => {

  const res = await fetch(getListAccountsUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listAccountsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listAccountsResponse
}





export const getListAccountsQueryKey = () => {
    const queryKey = [
    `/api/v1/accounts`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listAccounts>>, void>;
    }


export const getListAccountsQueryOptions = <TData = Awaited<ReturnType<typeof listAccounts>>, TError = void>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccounts>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListAccountsQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listAccounts>>> = ({ signal }) => listAccounts({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listAccounts>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccounts>>, TError> }
}

export type ListAccountsQueryResult = NonNullable<Awaited<ReturnType<typeof listAccounts>>>
export type ListAccountsQueryError = void


/** @summary List Accounts Route */
export function useListAccounts<TData = Awaited<ReturnType<typeof listAccounts>>, TError = void>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccounts>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAccounts>>,
          TError,
          Awaited<ReturnType<typeof listAccounts>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccounts>>, TError> }
/** @summary List Accounts Route */
export function useListAccounts<TData = Awaited<ReturnType<typeof listAccounts>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccounts>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAccounts>>,
          TError,
          Awaited<ReturnType<typeof listAccounts>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccounts>>, TError> }
/** @summary List Accounts Route */
export function useListAccounts<TData = Awaited<ReturnType<typeof listAccounts>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccounts>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccounts>>, TError> }
/** @summary List Accounts Route */
export function useListAccounts<TData = Awaited<ReturnType<typeof listAccounts>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccounts>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccounts>>, TError> } {

  const queryOptions = getListAccountsQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccounts>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type createAccountResponse201 = {
  data: AccountDTO
  status: 201
}

export type createAccountResponse404 = {
  data: void
  status: 404
}

export type createAccountResponse422 = {
  data: void
  status: 422
}

export type createAccountResponse503 = {
  data: void
  status: 503
}

export type createAccountResponseSuccess = (createAccountResponse201) & {
  headers: Headers;
};
export type createAccountResponseError = (createAccountResponse404 | createAccountResponse422 | createAccountResponse503) & {
  headers: Headers;
};

export type createAccountResponse = (createAccountResponseSuccess | createAccountResponseError)

export const getCreateAccountUrl = () => {




  return `/api/v1/accounts`
}

/**
 * @summary Create Account Route
 */
export const createAccount = async (accountCreateRequest: AccountCreateRequest, options?: RequestInit): Promise<createAccountResponse> => {

  const res = await fetch(getCreateAccountUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(accountCreateRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: createAccountResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as createAccountResponse
}





export const getCreateAccountMutationKey = () => ['createAccount'] as const;

export const getCreateAccountMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createAccount>>, TError,CreateAccountMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof createAccount>>, TError,CreateAccountMutationVariables, TContext> => {

const mutationKey = getCreateAccountMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof createAccount>>, CreateAccountMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  createAccount(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CreateAccountMutationResult = NonNullable<Awaited<ReturnType<typeof createAccount>>>
    export type CreateAccountMutationBody = AccountCreateRequest
    export type CreateAccountMutationError = void
    export type CreateAccountMutationVariables = {data: AccountCreateRequest}

    /** @summary Create Account Route */
export const useCreateAccount = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createAccount>>, TError,CreateAccountMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof createAccount>>,
        TError,
        CreateAccountMutationVariables,
        TContext
      > => {
      return useMutation(getCreateAccountMutationOptions(options), queryClient);
    }

export type aggregateAccountsResponse200 = {
  data: AggregateAccountsResponse
  status: 200
}

export type aggregateAccountsResponse422 = {
  data: void
  status: 422
}

export type aggregateAccountsResponse503 = {
  data: void
  status: 503
}

export type aggregateAccountsResponseSuccess = (aggregateAccountsResponse200) & {
  headers: Headers;
};
export type aggregateAccountsResponseError = (aggregateAccountsResponse422 | aggregateAccountsResponse503) & {
  headers: Headers;
};

export type aggregateAccountsResponse = (aggregateAccountsResponseSuccess | aggregateAccountsResponseError)

export const getAggregateAccountsUrl = () => {




  return `/api/v1/accounts/aggregate`
}

/**
 * @summary Aggregate Accounts Route
 */
export const aggregateAccounts = async (aggregateAccountsRequest: AggregateAccountsRequest, options?: RequestInit): Promise<aggregateAccountsResponse> => {

  const res = await fetch(getAggregateAccountsUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(aggregateAccountsRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: aggregateAccountsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as aggregateAccountsResponse
}





export const getAggregateAccountsMutationKey = () => ['aggregateAccounts'] as const;

export const getAggregateAccountsMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof aggregateAccounts>>, TError,AggregateAccountsMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof aggregateAccounts>>, TError,AggregateAccountsMutationVariables, TContext> => {

const mutationKey = getAggregateAccountsMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof aggregateAccounts>>, AggregateAccountsMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  aggregateAccounts(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type AggregateAccountsMutationResult = NonNullable<Awaited<ReturnType<typeof aggregateAccounts>>>
    export type AggregateAccountsMutationBody = AggregateAccountsRequest
    export type AggregateAccountsMutationError = void
    export type AggregateAccountsMutationVariables = {data: AggregateAccountsRequest}

    /** @summary Aggregate Accounts Route */
export const useAggregateAccounts = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof aggregateAccounts>>, TError,AggregateAccountsMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof aggregateAccounts>>,
        TError,
        AggregateAccountsMutationVariables,
        TContext
      > => {
      return useMutation(getAggregateAccountsMutationOptions(options), queryClient);
    }

export type listAccountGroupsResponse200 = {
  data: AccountGroupDTO[]
  status: 200
}

export type listAccountGroupsResponse503 = {
  data: void
  status: 503
}

export type listAccountGroupsResponseSuccess = (listAccountGroupsResponse200) & {
  headers: Headers;
};
export type listAccountGroupsResponseError = (listAccountGroupsResponse503) & {
  headers: Headers;
};

export type listAccountGroupsResponse = (listAccountGroupsResponseSuccess | listAccountGroupsResponseError)

export const getListAccountGroupsUrl = () => {




  return `/api/v1/accounts/groups`
}

/**
 * @summary List Account Groups Route
 */
export const listAccountGroups = async ( options?: RequestInit): Promise<listAccountGroupsResponse> => {

  const res = await fetch(getListAccountGroupsUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listAccountGroupsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listAccountGroupsResponse
}





export const getListAccountGroupsQueryKey = () => {
    const queryKey = [
    `/api/v1/accounts/groups`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listAccountGroups>>, void>;
    }


export const getListAccountGroupsQueryOptions = <TData = Awaited<ReturnType<typeof listAccountGroups>>, TError = void>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountGroups>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListAccountGroupsQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listAccountGroups>>> = ({ signal }) => listAccountGroups({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listAccountGroups>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountGroups>>, TError> }
}

export type ListAccountGroupsQueryResult = NonNullable<Awaited<ReturnType<typeof listAccountGroups>>>
export type ListAccountGroupsQueryError = void


/** @summary List Account Groups Route */
export function useListAccountGroups<TData = Awaited<ReturnType<typeof listAccountGroups>>, TError = void>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountGroups>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAccountGroups>>,
          TError,
          Awaited<ReturnType<typeof listAccountGroups>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountGroups>>, TError> }
/** @summary List Account Groups Route */
export function useListAccountGroups<TData = Awaited<ReturnType<typeof listAccountGroups>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountGroups>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAccountGroups>>,
          TError,
          Awaited<ReturnType<typeof listAccountGroups>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountGroups>>, TError> }
/** @summary List Account Groups Route */
export function useListAccountGroups<TData = Awaited<ReturnType<typeof listAccountGroups>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountGroups>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountGroups>>, TError> }
/** @summary List Account Groups Route */
export function useListAccountGroups<TData = Awaited<ReturnType<typeof listAccountGroups>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountGroups>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountGroups>>, TError> } {

  const queryOptions = getListAccountGroupsQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountGroups>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type createAccountGroupResponse201 = {
  data: AccountGroupDTO
  status: 201
}

export type createAccountGroupResponse422 = {
  data: void
  status: 422
}

export type createAccountGroupResponse503 = {
  data: void
  status: 503
}

export type createAccountGroupResponseSuccess = (createAccountGroupResponse201) & {
  headers: Headers;
};
export type createAccountGroupResponseError = (createAccountGroupResponse422 | createAccountGroupResponse503) & {
  headers: Headers;
};

export type createAccountGroupResponse = (createAccountGroupResponseSuccess | createAccountGroupResponseError)

export const getCreateAccountGroupUrl = () => {




  return `/api/v1/accounts/groups`
}

/**
 * @summary Create Account Group Route
 */
export const createAccountGroup = async (accountGroupCreateRequest: AccountGroupCreateRequest, options?: RequestInit): Promise<createAccountGroupResponse> => {

  const res = await fetch(getCreateAccountGroupUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(accountGroupCreateRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: createAccountGroupResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as createAccountGroupResponse
}





export const getCreateAccountGroupMutationKey = () => ['createAccountGroup'] as const;

export const getCreateAccountGroupMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createAccountGroup>>, TError,CreateAccountGroupMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof createAccountGroup>>, TError,CreateAccountGroupMutationVariables, TContext> => {

const mutationKey = getCreateAccountGroupMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof createAccountGroup>>, CreateAccountGroupMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  createAccountGroup(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CreateAccountGroupMutationResult = NonNullable<Awaited<ReturnType<typeof createAccountGroup>>>
    export type CreateAccountGroupMutationBody = AccountGroupCreateRequest
    export type CreateAccountGroupMutationError = void
    export type CreateAccountGroupMutationVariables = {data: AccountGroupCreateRequest}

    /** @summary Create Account Group Route */
export const useCreateAccountGroup = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createAccountGroup>>, TError,CreateAccountGroupMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof createAccountGroup>>,
        TError,
        CreateAccountGroupMutationVariables,
        TContext
      > => {
      return useMutation(getCreateAccountGroupMutationOptions(options), queryClient);
    }

export type listOnboardingDraftsResponse200 = {
  data: OnboardingDraftDTO[]
  status: 200
}

export type listOnboardingDraftsResponse503 = {
  data: void
  status: 503
}

export type listOnboardingDraftsResponseSuccess = (listOnboardingDraftsResponse200) & {
  headers: Headers;
};
export type listOnboardingDraftsResponseError = (listOnboardingDraftsResponse503) & {
  headers: Headers;
};

export type listOnboardingDraftsResponse = (listOnboardingDraftsResponseSuccess | listOnboardingDraftsResponseError)

export const getListOnboardingDraftsUrl = () => {




  return `/api/v1/accounts/onboarding/drafts`
}

/**
 * @summary List Onboarding Drafts Route
 */
export const listOnboardingDrafts = async ( options?: RequestInit): Promise<listOnboardingDraftsResponse> => {

  const res = await fetch(getListOnboardingDraftsUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listOnboardingDraftsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listOnboardingDraftsResponse
}





export const getListOnboardingDraftsQueryKey = () => {
    const queryKey = [
    `/api/v1/accounts/onboarding/drafts`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listOnboardingDrafts>>, void>;
    }


export const getListOnboardingDraftsQueryOptions = <TData = Awaited<ReturnType<typeof listOnboardingDrafts>>, TError = void>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOnboardingDrafts>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListOnboardingDraftsQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listOnboardingDrafts>>> = ({ signal }) => listOnboardingDrafts({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listOnboardingDrafts>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOnboardingDrafts>>, TError> }
}

export type ListOnboardingDraftsQueryResult = NonNullable<Awaited<ReturnType<typeof listOnboardingDrafts>>>
export type ListOnboardingDraftsQueryError = void


/** @summary List Onboarding Drafts Route */
export function useListOnboardingDrafts<TData = Awaited<ReturnType<typeof listOnboardingDrafts>>, TError = void>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOnboardingDrafts>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listOnboardingDrafts>>,
          TError,
          Awaited<ReturnType<typeof listOnboardingDrafts>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOnboardingDrafts>>, TError> }
/** @summary List Onboarding Drafts Route */
export function useListOnboardingDrafts<TData = Awaited<ReturnType<typeof listOnboardingDrafts>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOnboardingDrafts>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listOnboardingDrafts>>,
          TError,
          Awaited<ReturnType<typeof listOnboardingDrafts>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOnboardingDrafts>>, TError> }
/** @summary List Onboarding Drafts Route */
export function useListOnboardingDrafts<TData = Awaited<ReturnType<typeof listOnboardingDrafts>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOnboardingDrafts>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOnboardingDrafts>>, TError> }
/** @summary List Onboarding Drafts Route */
export function useListOnboardingDrafts<TData = Awaited<ReturnType<typeof listOnboardingDrafts>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOnboardingDrafts>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOnboardingDrafts>>, TError> } {

  const queryOptions = getListOnboardingDraftsQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOnboardingDrafts>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type createOnboardingDraftResponse201 = {
  data: OnboardingDraftDTO
  status: 201
}

export type createOnboardingDraftResponse422 = {
  data: void
  status: 422
}

export type createOnboardingDraftResponse503 = {
  data: void
  status: 503
}

export type createOnboardingDraftResponseSuccess = (createOnboardingDraftResponse201) & {
  headers: Headers;
};
export type createOnboardingDraftResponseError = (createOnboardingDraftResponse422 | createOnboardingDraftResponse503) & {
  headers: Headers;
};

export type createOnboardingDraftResponse = (createOnboardingDraftResponseSuccess | createOnboardingDraftResponseError)

export const getCreateOnboardingDraftUrl = () => {




  return `/api/v1/accounts/onboarding/drafts`
}

/**
 * @summary Create Onboarding Draft Route
 */
export const createOnboardingDraft = async (onboardingDraftCreateRequest: OnboardingDraftCreateRequest, options?: RequestInit): Promise<createOnboardingDraftResponse> => {

  const res = await fetch(getCreateOnboardingDraftUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(onboardingDraftCreateRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: createOnboardingDraftResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as createOnboardingDraftResponse
}





export const getCreateOnboardingDraftMutationKey = () => ['createOnboardingDraft'] as const;

export const getCreateOnboardingDraftMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createOnboardingDraft>>, TError,CreateOnboardingDraftMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof createOnboardingDraft>>, TError,CreateOnboardingDraftMutationVariables, TContext> => {

const mutationKey = getCreateOnboardingDraftMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof createOnboardingDraft>>, CreateOnboardingDraftMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  createOnboardingDraft(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CreateOnboardingDraftMutationResult = NonNullable<Awaited<ReturnType<typeof createOnboardingDraft>>>
    export type CreateOnboardingDraftMutationBody = OnboardingDraftCreateRequest
    export type CreateOnboardingDraftMutationError = void
    export type CreateOnboardingDraftMutationVariables = {data: OnboardingDraftCreateRequest}

    /** @summary Create Onboarding Draft Route */
export const useCreateOnboardingDraft = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createOnboardingDraft>>, TError,CreateOnboardingDraftMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof createOnboardingDraft>>,
        TError,
        CreateOnboardingDraftMutationVariables,
        TContext
      > => {
      return useMutation(getCreateOnboardingDraftMutationOptions(options), queryClient);
    }

export type updateOnboardingDraftResponse200 = {
  data: OnboardingDraftDTO
  status: 200
}

export type updateOnboardingDraftResponse404 = {
  data: void
  status: 404
}

export type updateOnboardingDraftResponse422 = {
  data: void
  status: 422
}

export type updateOnboardingDraftResponse503 = {
  data: void
  status: 503
}

export type updateOnboardingDraftResponseSuccess = (updateOnboardingDraftResponse200) & {
  headers: Headers;
};
export type updateOnboardingDraftResponseError = (updateOnboardingDraftResponse404 | updateOnboardingDraftResponse422 | updateOnboardingDraftResponse503) & {
  headers: Headers;
};

export type updateOnboardingDraftResponse = (updateOnboardingDraftResponseSuccess | updateOnboardingDraftResponseError)

export const getUpdateOnboardingDraftUrl = (draftId: string,) => {




  return `/api/v1/accounts/onboarding/drafts/${draftId}`
}

/**
 * @summary Update Onboarding Draft Route
 */
export const updateOnboardingDraft = async (draftId: string,
    onboardingDraftUpdateRequest: OnboardingDraftUpdateRequest, options?: RequestInit): Promise<updateOnboardingDraftResponse> => {

  const res = await fetch(getUpdateOnboardingDraftUrl(draftId),
  {
    ...options,
    method: 'PUT',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(onboardingDraftUpdateRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: updateOnboardingDraftResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as updateOnboardingDraftResponse
}





export const getUpdateOnboardingDraftMutationKey = () => ['updateOnboardingDraft'] as const;

export const getUpdateOnboardingDraftMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof updateOnboardingDraft>>, TError,UpdateOnboardingDraftMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof updateOnboardingDraft>>, TError,UpdateOnboardingDraftMutationVariables, TContext> => {

const mutationKey = getUpdateOnboardingDraftMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof updateOnboardingDraft>>, UpdateOnboardingDraftMutationVariables> = (props) => {
          const {draftId,data} = props ?? {};

          return  updateOnboardingDraft(draftId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type UpdateOnboardingDraftMutationResult = NonNullable<Awaited<ReturnType<typeof updateOnboardingDraft>>>
    export type UpdateOnboardingDraftMutationBody = OnboardingDraftUpdateRequest
    export type UpdateOnboardingDraftMutationError = void
    export type UpdateOnboardingDraftMutationVariables = {draftId: string;data: OnboardingDraftUpdateRequest}

    /** @summary Update Onboarding Draft Route */
export const useUpdateOnboardingDraft = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof updateOnboardingDraft>>, TError,UpdateOnboardingDraftMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof updateOnboardingDraft>>,
        TError,
        UpdateOnboardingDraftMutationVariables,
        TContext
      > => {
      return useMutation(getUpdateOnboardingDraftMutationOptions(options), queryClient);
    }

export type completeOnboardingDraftResponse200 = {
  data: OnboardingDraftDTO
  status: 200
}

export type completeOnboardingDraftResponse404 = {
  data: void
  status: 404
}

export type completeOnboardingDraftResponse422 = {
  data: void
  status: 422
}

export type completeOnboardingDraftResponse503 = {
  data: void
  status: 503
}

export type completeOnboardingDraftResponseSuccess = (completeOnboardingDraftResponse200) & {
  headers: Headers;
};
export type completeOnboardingDraftResponseError = (completeOnboardingDraftResponse404 | completeOnboardingDraftResponse422 | completeOnboardingDraftResponse503) & {
  headers: Headers;
};

export type completeOnboardingDraftResponse = (completeOnboardingDraftResponseSuccess | completeOnboardingDraftResponseError)

export const getCompleteOnboardingDraftUrl = (draftId: string,) => {




  return `/api/v1/accounts/onboarding/drafts/${draftId}/complete`
}

/**
 * @summary Complete Onboarding Draft Route
 */
export const completeOnboardingDraft = async (draftId: string, options?: RequestInit): Promise<completeOnboardingDraftResponse> => {

  const res = await fetch(getCompleteOnboardingDraftUrl(draftId),
  {
    ...options,
    method: 'POST'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: completeOnboardingDraftResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as completeOnboardingDraftResponse
}





export const getCompleteOnboardingDraftMutationKey = () => ['completeOnboardingDraft'] as const;

export const getCompleteOnboardingDraftMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof completeOnboardingDraft>>, TError,CompleteOnboardingDraftMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof completeOnboardingDraft>>, TError,CompleteOnboardingDraftMutationVariables, TContext> => {

const mutationKey = getCompleteOnboardingDraftMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof completeOnboardingDraft>>, CompleteOnboardingDraftMutationVariables> = (props) => {
          const {draftId} = props ?? {};

          return  completeOnboardingDraft(draftId,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CompleteOnboardingDraftMutationResult = NonNullable<Awaited<ReturnType<typeof completeOnboardingDraft>>>

    export type CompleteOnboardingDraftMutationError = void
    export type CompleteOnboardingDraftMutationVariables = {draftId: string}

    /** @summary Complete Onboarding Draft Route */
export const useCompleteOnboardingDraft = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof completeOnboardingDraft>>, TError,CompleteOnboardingDraftMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof completeOnboardingDraft>>,
        TError,
        CompleteOnboardingDraftMutationVariables,
        TContext
      > => {
      return useMutation(getCompleteOnboardingDraftMutationOptions(options), queryClient);
    }

export type listHouseholdOwnersResponse200 = {
  data: HouseholdOwnerDTO[]
  status: 200
}

export type listHouseholdOwnersResponse503 = {
  data: void
  status: 503
}

export type listHouseholdOwnersResponseSuccess = (listHouseholdOwnersResponse200) & {
  headers: Headers;
};
export type listHouseholdOwnersResponseError = (listHouseholdOwnersResponse503) & {
  headers: Headers;
};

export type listHouseholdOwnersResponse = (listHouseholdOwnersResponseSuccess | listHouseholdOwnersResponseError)

export const getListHouseholdOwnersUrl = () => {




  return `/api/v1/accounts/owners`
}

/**
 * @summary List Household Owners Route
 */
export const listHouseholdOwners = async ( options?: RequestInit): Promise<listHouseholdOwnersResponse> => {

  const res = await fetch(getListHouseholdOwnersUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listHouseholdOwnersResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listHouseholdOwnersResponse
}





export const getListHouseholdOwnersQueryKey = () => {
    const queryKey = [
    `/api/v1/accounts/owners`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listHouseholdOwners>>, void>;
    }


export const getListHouseholdOwnersQueryOptions = <TData = Awaited<ReturnType<typeof listHouseholdOwners>>, TError = void>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHouseholdOwners>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListHouseholdOwnersQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listHouseholdOwners>>> = ({ signal }) => listHouseholdOwners({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listHouseholdOwners>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHouseholdOwners>>, TError> }
}

export type ListHouseholdOwnersQueryResult = NonNullable<Awaited<ReturnType<typeof listHouseholdOwners>>>
export type ListHouseholdOwnersQueryError = void


/** @summary List Household Owners Route */
export function useListHouseholdOwners<TData = Awaited<ReturnType<typeof listHouseholdOwners>>, TError = void>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHouseholdOwners>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listHouseholdOwners>>,
          TError,
          Awaited<ReturnType<typeof listHouseholdOwners>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHouseholdOwners>>, TError> }
/** @summary List Household Owners Route */
export function useListHouseholdOwners<TData = Awaited<ReturnType<typeof listHouseholdOwners>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHouseholdOwners>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listHouseholdOwners>>,
          TError,
          Awaited<ReturnType<typeof listHouseholdOwners>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHouseholdOwners>>, TError> }
/** @summary List Household Owners Route */
export function useListHouseholdOwners<TData = Awaited<ReturnType<typeof listHouseholdOwners>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHouseholdOwners>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHouseholdOwners>>, TError> }
/** @summary List Household Owners Route */
export function useListHouseholdOwners<TData = Awaited<ReturnType<typeof listHouseholdOwners>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHouseholdOwners>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHouseholdOwners>>, TError> } {

  const queryOptions = getListHouseholdOwnersQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHouseholdOwners>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type createHouseholdOwnerResponse201 = {
  data: HouseholdOwnerDTO
  status: 201
}

export type createHouseholdOwnerResponse422 = {
  data: void
  status: 422
}

export type createHouseholdOwnerResponse503 = {
  data: void
  status: 503
}

export type createHouseholdOwnerResponseSuccess = (createHouseholdOwnerResponse201) & {
  headers: Headers;
};
export type createHouseholdOwnerResponseError = (createHouseholdOwnerResponse422 | createHouseholdOwnerResponse503) & {
  headers: Headers;
};

export type createHouseholdOwnerResponse = (createHouseholdOwnerResponseSuccess | createHouseholdOwnerResponseError)

export const getCreateHouseholdOwnerUrl = () => {




  return `/api/v1/accounts/owners`
}

/**
 * @summary Create Household Owner Route
 */
export const createHouseholdOwner = async (householdOwnerCreateRequest: HouseholdOwnerCreateRequest, options?: RequestInit): Promise<createHouseholdOwnerResponse> => {

  const res = await fetch(getCreateHouseholdOwnerUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(householdOwnerCreateRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: createHouseholdOwnerResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as createHouseholdOwnerResponse
}





export const getCreateHouseholdOwnerMutationKey = () => ['createHouseholdOwner'] as const;

export const getCreateHouseholdOwnerMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createHouseholdOwner>>, TError,CreateHouseholdOwnerMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof createHouseholdOwner>>, TError,CreateHouseholdOwnerMutationVariables, TContext> => {

const mutationKey = getCreateHouseholdOwnerMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof createHouseholdOwner>>, CreateHouseholdOwnerMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  createHouseholdOwner(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CreateHouseholdOwnerMutationResult = NonNullable<Awaited<ReturnType<typeof createHouseholdOwner>>>
    export type CreateHouseholdOwnerMutationBody = HouseholdOwnerCreateRequest
    export type CreateHouseholdOwnerMutationError = void
    export type CreateHouseholdOwnerMutationVariables = {data: HouseholdOwnerCreateRequest}

    /** @summary Create Household Owner Route */
export const useCreateHouseholdOwner = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createHouseholdOwner>>, TError,CreateHouseholdOwnerMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof createHouseholdOwner>>,
        TError,
        CreateHouseholdOwnerMutationVariables,
        TContext
      > => {
      return useMutation(getCreateHouseholdOwnerMutationOptions(options), queryClient);
    }

export type listProviderTemplatePackResponse200 = {
  data: ProviderTemplatePackResponse
  status: 200
}

export type listProviderTemplatePackResponse500 = {
  data: void
  status: 500
}

export type listProviderTemplatePackResponseSuccess = (listProviderTemplatePackResponse200) & {
  headers: Headers;
};
export type listProviderTemplatePackResponseError = (listProviderTemplatePackResponse500) & {
  headers: Headers;
};

export type listProviderTemplatePackResponse = (listProviderTemplatePackResponseSuccess | listProviderTemplatePackResponseError)

export const getListProviderTemplatePackUrl = () => {




  return `/api/v1/accounts/provider-templates`
}

/**
 * @summary List Provider Template Pack Route
 */
export const listProviderTemplatePack = async ( options?: RequestInit): Promise<listProviderTemplatePackResponse> => {

  const res = await fetch(getListProviderTemplatePackUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listProviderTemplatePackResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listProviderTemplatePackResponse
}





export const getListProviderTemplatePackQueryKey = () => {
    const queryKey = [
    `/api/v1/accounts/provider-templates`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listProviderTemplatePack>>, void>;
    }


export const getListProviderTemplatePackQueryOptions = <TData = Awaited<ReturnType<typeof listProviderTemplatePack>>, TError = void>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listProviderTemplatePack>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListProviderTemplatePackQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listProviderTemplatePack>>> = ({ signal }) => listProviderTemplatePack({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listProviderTemplatePack>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listProviderTemplatePack>>, TError> }
}

export type ListProviderTemplatePackQueryResult = NonNullable<Awaited<ReturnType<typeof listProviderTemplatePack>>>
export type ListProviderTemplatePackQueryError = void


/** @summary List Provider Template Pack Route */
export function useListProviderTemplatePack<TData = Awaited<ReturnType<typeof listProviderTemplatePack>>, TError = void>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listProviderTemplatePack>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listProviderTemplatePack>>,
          TError,
          Awaited<ReturnType<typeof listProviderTemplatePack>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listProviderTemplatePack>>, TError> }
/** @summary List Provider Template Pack Route */
export function useListProviderTemplatePack<TData = Awaited<ReturnType<typeof listProviderTemplatePack>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listProviderTemplatePack>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listProviderTemplatePack>>,
          TError,
          Awaited<ReturnType<typeof listProviderTemplatePack>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listProviderTemplatePack>>, TError> }
/** @summary List Provider Template Pack Route */
export function useListProviderTemplatePack<TData = Awaited<ReturnType<typeof listProviderTemplatePack>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listProviderTemplatePack>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listProviderTemplatePack>>, TError> }
/** @summary List Provider Template Pack Route */
export function useListProviderTemplatePack<TData = Awaited<ReturnType<typeof listProviderTemplatePack>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listProviderTemplatePack>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listProviderTemplatePack>>, TError> } {

  const queryOptions = getListProviderTemplatePackQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listProviderTemplatePack>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listAccountProvidersResponse200 = {
  data: ProviderDescriptor[]
  status: 200
}

export type listAccountProvidersResponseSuccess = (listAccountProvidersResponse200) & {
  headers: Headers;
};
;

export type listAccountProvidersResponse = (listAccountProvidersResponseSuccess)

export const getListAccountProvidersUrl = () => {




  return `/api/v1/accounts/providers`
}

/**
 * @summary List Account Providers Route
 */
export const listAccountProviders = async ( options?: RequestInit): Promise<listAccountProvidersResponse> => {

  const res = await fetch(getListAccountProvidersUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listAccountProvidersResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listAccountProvidersResponse
}





export const getListAccountProvidersQueryKey = () => {
    const queryKey = [
    `/api/v1/accounts/providers`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listAccountProviders>>, unknown>;
    }


export const getListAccountProvidersQueryOptions = <TData = Awaited<ReturnType<typeof listAccountProviders>>, TError = unknown>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountProviders>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListAccountProvidersQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listAccountProviders>>> = ({ signal }) => listAccountProviders({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listAccountProviders>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountProviders>>, TError> }
}

export type ListAccountProvidersQueryResult = NonNullable<Awaited<ReturnType<typeof listAccountProviders>>>
export type ListAccountProvidersQueryError = unknown


/** @summary List Account Providers Route */
export function useListAccountProviders<TData = Awaited<ReturnType<typeof listAccountProviders>>, TError = unknown>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountProviders>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAccountProviders>>,
          TError,
          Awaited<ReturnType<typeof listAccountProviders>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountProviders>>, TError> }
/** @summary List Account Providers Route */
export function useListAccountProviders<TData = Awaited<ReturnType<typeof listAccountProviders>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountProviders>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAccountProviders>>,
          TError,
          Awaited<ReturnType<typeof listAccountProviders>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountProviders>>, TError> }
/** @summary List Account Providers Route */
export function useListAccountProviders<TData = Awaited<ReturnType<typeof listAccountProviders>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountProviders>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountProviders>>, TError> }
/** @summary List Account Providers Route */
export function useListAccountProviders<TData = Awaited<ReturnType<typeof listAccountProviders>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountProviders>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountProviders>>, TError> } {

  const queryOptions = getListAccountProvidersQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountProviders>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type runProviderContractReplayResponse200 = {
  data: ContractReplayReport
  status: 200
}

export type runProviderContractReplayResponse422 = {
  data: void
  status: 422
}

export type runProviderContractReplayResponseSuccess = (runProviderContractReplayResponse200) & {
  headers: Headers;
};
export type runProviderContractReplayResponseError = (runProviderContractReplayResponse422) & {
  headers: Headers;
};

export type runProviderContractReplayResponse = (runProviderContractReplayResponseSuccess | runProviderContractReplayResponseError)

export const getRunProviderContractReplayUrl = () => {




  return `/api/v1/accounts/providers/contract-replay`
}

/**
 * @summary Run Provider Contract Replay Route
 */
export const runProviderContractReplay = async ( options?: RequestInit): Promise<runProviderContractReplayResponse> => {

  const res = await fetch(getRunProviderContractReplayUrl(),
  {
    ...options,
    method: 'POST'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: runProviderContractReplayResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as runProviderContractReplayResponse
}





export const getRunProviderContractReplayMutationKey = () => ['runProviderContractReplay'] as const;

export const getRunProviderContractReplayMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof runProviderContractReplay>>, TError,void, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof runProviderContractReplay>>, TError,void, TContext> => {

const mutationKey = getRunProviderContractReplayMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof runProviderContractReplay>>, void> = () => {


          return  runProviderContractReplay(fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RunProviderContractReplayMutationResult = NonNullable<Awaited<ReturnType<typeof runProviderContractReplay>>>

    export type RunProviderContractReplayMutationError = void


    /** @summary Run Provider Contract Replay Route */
export const useRunProviderContractReplay = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof runProviderContractReplay>>, TError,void, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof runProviderContractReplay>>,
        TError,
        void,
        TContext
      > => {
      return useMutation(getRunProviderContractReplayMutationOptions(options), queryClient);
    }

export type getAccountTaxTypesResponse200 = {
  data: TaxTypePackResponse
  status: 200
}

export type getAccountTaxTypesResponseSuccess = (getAccountTaxTypesResponse200) & {
  headers: Headers;
};
;

export type getAccountTaxTypesResponse = (getAccountTaxTypesResponseSuccess)

export const getGetAccountTaxTypesUrl = () => {




  return `/api/v1/accounts/tax-types`
}

/**
 * @summary Get Account Tax Types Route
 */
export const getAccountTaxTypes = async ( options?: RequestInit): Promise<getAccountTaxTypesResponse> => {

  const res = await fetch(getGetAccountTaxTypesUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getAccountTaxTypesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getAccountTaxTypesResponse
}





export const getGetAccountTaxTypesQueryKey = () => {
    const queryKey = [
    `/api/v1/accounts/tax-types`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getAccountTaxTypes>>, unknown>;
    }


export const getGetAccountTaxTypesQueryOptions = <TData = Awaited<ReturnType<typeof getAccountTaxTypes>>, TError = unknown>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAccountTaxTypes>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetAccountTaxTypesQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getAccountTaxTypes>>> = ({ signal }) => getAccountTaxTypes({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getAccountTaxTypes>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAccountTaxTypes>>, TError> }
}

export type GetAccountTaxTypesQueryResult = NonNullable<Awaited<ReturnType<typeof getAccountTaxTypes>>>
export type GetAccountTaxTypesQueryError = unknown


/** @summary Get Account Tax Types Route */
export function useGetAccountTaxTypes<TData = Awaited<ReturnType<typeof getAccountTaxTypes>>, TError = unknown>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAccountTaxTypes>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getAccountTaxTypes>>,
          TError,
          Awaited<ReturnType<typeof getAccountTaxTypes>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAccountTaxTypes>>, TError> }
/** @summary Get Account Tax Types Route */
export function useGetAccountTaxTypes<TData = Awaited<ReturnType<typeof getAccountTaxTypes>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAccountTaxTypes>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getAccountTaxTypes>>,
          TError,
          Awaited<ReturnType<typeof getAccountTaxTypes>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAccountTaxTypes>>, TError> }
/** @summary Get Account Tax Types Route */
export function useGetAccountTaxTypes<TData = Awaited<ReturnType<typeof getAccountTaxTypes>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAccountTaxTypes>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAccountTaxTypes>>, TError> }
/** @summary Get Account Tax Types Route */
export function useGetAccountTaxTypes<TData = Awaited<ReturnType<typeof getAccountTaxTypes>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAccountTaxTypes>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAccountTaxTypes>>, TError> } {

  const queryOptions = getGetAccountTaxTypesQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAccountTaxTypes>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type getAccountResponse200 = {
  data: AccountDTO
  status: 200
}

export type getAccountResponse404 = {
  data: void
  status: 404
}

export type getAccountResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getAccountResponse503 = {
  data: void
  status: 503
}

export type getAccountResponseSuccess = (getAccountResponse200) & {
  headers: Headers;
};
export type getAccountResponseError = (getAccountResponse404 | getAccountResponse422 | getAccountResponse503) & {
  headers: Headers;
};

export type getAccountResponse = (getAccountResponseSuccess | getAccountResponseError)

export const getGetAccountUrl = (accountId: string,) => {




  return `/api/v1/accounts/${accountId}`
}

/**
 * @summary Get Account Route
 */
export const getAccount = async (accountId: string, options?: RequestInit): Promise<getAccountResponse> => {

  const res = await fetch(getGetAccountUrl(accountId),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getAccountResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getAccountResponse
}





export const getGetAccountQueryKey = (accountId: string,) => {
    const queryKey = [
    `/api/v1/accounts/${accountId}`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getAccount>>, void | HTTPValidationError>;
    }


export const getGetAccountQueryOptions = <TData = Awaited<ReturnType<typeof getAccount>>, TError = void | HTTPValidationError>(accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAccount>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetAccountQueryKey(accountId);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getAccount>>> = ({ signal }) => getAccount(accountId, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: accountId !== null && accountId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getAccount>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAccount>>, TError> }
}

export type GetAccountQueryResult = NonNullable<Awaited<ReturnType<typeof getAccount>>>
export type GetAccountQueryError = void | HTTPValidationError


/** @summary Get Account Route */
export function useGetAccount<TData = Awaited<ReturnType<typeof getAccount>>, TError = void | HTTPValidationError>(
 accountId: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAccount>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getAccount>>,
          TError,
          Awaited<ReturnType<typeof getAccount>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAccount>>, TError> }
/** @summary Get Account Route */
export function useGetAccount<TData = Awaited<ReturnType<typeof getAccount>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAccount>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getAccount>>,
          TError,
          Awaited<ReturnType<typeof getAccount>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAccount>>, TError> }
/** @summary Get Account Route */
export function useGetAccount<TData = Awaited<ReturnType<typeof getAccount>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAccount>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAccount>>, TError> }
/** @summary Get Account Route */
export function useGetAccount<TData = Awaited<ReturnType<typeof getAccount>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAccount>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAccount>>, TError> } {

  const queryOptions = getGetAccountQueryOptions(accountId,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAccount>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type checkAccountOrderEligibilityResponse200 = {
  data: AccountEligibilityCheckResponse
  status: 200
}

export type checkAccountOrderEligibilityResponse404 = {
  data: void
  status: 404
}

export type checkAccountOrderEligibilityResponse422 = {
  data: void
  status: 422
}

export type checkAccountOrderEligibilityResponse503 = {
  data: void
  status: 503
}

export type checkAccountOrderEligibilityResponseSuccess = (checkAccountOrderEligibilityResponse200) & {
  headers: Headers;
};
export type checkAccountOrderEligibilityResponseError = (checkAccountOrderEligibilityResponse404 | checkAccountOrderEligibilityResponse422 | checkAccountOrderEligibilityResponse503) & {
  headers: Headers;
};

export type checkAccountOrderEligibilityResponse = (checkAccountOrderEligibilityResponseSuccess | checkAccountOrderEligibilityResponseError)

export const getCheckAccountOrderEligibilityUrl = (accountId: string,) => {




  return `/api/v1/accounts/${accountId}/eligibility-check`
}

/**
 * @summary Check Account Order Eligibility Route
 */
export const checkAccountOrderEligibility = async (accountId: string,
    accountEligibilityCheckRequest: AccountEligibilityCheckRequest, options?: RequestInit): Promise<checkAccountOrderEligibilityResponse> => {

  const res = await fetch(getCheckAccountOrderEligibilityUrl(accountId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(accountEligibilityCheckRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: checkAccountOrderEligibilityResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as checkAccountOrderEligibilityResponse
}





export const getCheckAccountOrderEligibilityMutationKey = () => ['checkAccountOrderEligibility'] as const;

export const getCheckAccountOrderEligibilityMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof checkAccountOrderEligibility>>, TError,CheckAccountOrderEligibilityMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof checkAccountOrderEligibility>>, TError,CheckAccountOrderEligibilityMutationVariables, TContext> => {

const mutationKey = getCheckAccountOrderEligibilityMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof checkAccountOrderEligibility>>, CheckAccountOrderEligibilityMutationVariables> = (props) => {
          const {accountId,data} = props ?? {};

          return  checkAccountOrderEligibility(accountId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CheckAccountOrderEligibilityMutationResult = NonNullable<Awaited<ReturnType<typeof checkAccountOrderEligibility>>>
    export type CheckAccountOrderEligibilityMutationBody = AccountEligibilityCheckRequest
    export type CheckAccountOrderEligibilityMutationError = void
    export type CheckAccountOrderEligibilityMutationVariables = {accountId: string;data: AccountEligibilityCheckRequest}

    /** @summary Check Account Order Eligibility Route */
export const useCheckAccountOrderEligibility = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof checkAccountOrderEligibility>>, TError,CheckAccountOrderEligibilityMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof checkAccountOrderEligibility>>,
        TError,
        CheckAccountOrderEligibilityMutationVariables,
        TContext
      > => {
      return useMutation(getCheckAccountOrderEligibilityMutationOptions(options), queryClient);
    }

export type listAccountImportsResponse200 = {
  data: ImportPreviewResponse[]
  status: 200
}

export type listAccountImportsResponse404 = {
  data: void
  status: 404
}

export type listAccountImportsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listAccountImportsResponse503 = {
  data: void
  status: 503
}

export type listAccountImportsResponseSuccess = (listAccountImportsResponse200) & {
  headers: Headers;
};
export type listAccountImportsResponseError = (listAccountImportsResponse404 | listAccountImportsResponse422 | listAccountImportsResponse503) & {
  headers: Headers;
};

export type listAccountImportsResponse = (listAccountImportsResponseSuccess | listAccountImportsResponseError)

export const getListAccountImportsUrl = (accountId: string,) => {




  return `/api/v1/accounts/${accountId}/imports`
}

/**
 * @summary List Account Imports Route
 */
export const listAccountImports = async (accountId: string, options?: RequestInit): Promise<listAccountImportsResponse> => {

  const res = await fetch(getListAccountImportsUrl(accountId),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listAccountImportsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listAccountImportsResponse
}





export const getListAccountImportsQueryKey = (accountId: string,) => {
    const queryKey = [
    `/api/v1/accounts/${accountId}/imports`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listAccountImports>>, void | HTTPValidationError>;
    }


export const getListAccountImportsQueryOptions = <TData = Awaited<ReturnType<typeof listAccountImports>>, TError = void | HTTPValidationError>(accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountImports>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListAccountImportsQueryKey(accountId);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listAccountImports>>> = ({ signal }) => listAccountImports(accountId, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: accountId !== null && accountId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listAccountImports>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountImports>>, TError> }
}

export type ListAccountImportsQueryResult = NonNullable<Awaited<ReturnType<typeof listAccountImports>>>
export type ListAccountImportsQueryError = void | HTTPValidationError


/** @summary List Account Imports Route */
export function useListAccountImports<TData = Awaited<ReturnType<typeof listAccountImports>>, TError = void | HTTPValidationError>(
 accountId: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountImports>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAccountImports>>,
          TError,
          Awaited<ReturnType<typeof listAccountImports>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountImports>>, TError> }
/** @summary List Account Imports Route */
export function useListAccountImports<TData = Awaited<ReturnType<typeof listAccountImports>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountImports>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAccountImports>>,
          TError,
          Awaited<ReturnType<typeof listAccountImports>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountImports>>, TError> }
/** @summary List Account Imports Route */
export function useListAccountImports<TData = Awaited<ReturnType<typeof listAccountImports>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountImports>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountImports>>, TError> }
/** @summary List Account Imports Route */
export function useListAccountImports<TData = Awaited<ReturnType<typeof listAccountImports>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountImports>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountImports>>, TError> } {

  const queryOptions = getListAccountImportsQueryOptions(accountId,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountImports>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type previewAccountImportResponse200 = {
  data: ImportPreviewResponse
  status: 200
}

export type previewAccountImportResponse404 = {
  data: void
  status: 404
}

export type previewAccountImportResponse422 = {
  data: void
  status: 422
}

export type previewAccountImportResponse503 = {
  data: void
  status: 503
}

export type previewAccountImportResponseSuccess = (previewAccountImportResponse200) & {
  headers: Headers;
};
export type previewAccountImportResponseError = (previewAccountImportResponse404 | previewAccountImportResponse422 | previewAccountImportResponse503) & {
  headers: Headers;
};

export type previewAccountImportResponse = (previewAccountImportResponseSuccess | previewAccountImportResponseError)

export const getPreviewAccountImportUrl = (accountId: string,) => {




  return `/api/v1/accounts/${accountId}/imports/preview`
}

/**
 * @summary Preview Account Import Route
 */
export const previewAccountImport = async (accountId: string,
    importPreviewRequest: ImportPreviewRequest, options?: RequestInit): Promise<previewAccountImportResponse> => {

  const res = await fetch(getPreviewAccountImportUrl(accountId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(importPreviewRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: previewAccountImportResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as previewAccountImportResponse
}





export const getPreviewAccountImportMutationKey = () => ['previewAccountImport'] as const;

export const getPreviewAccountImportMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof previewAccountImport>>, TError,PreviewAccountImportMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof previewAccountImport>>, TError,PreviewAccountImportMutationVariables, TContext> => {

const mutationKey = getPreviewAccountImportMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof previewAccountImport>>, PreviewAccountImportMutationVariables> = (props) => {
          const {accountId,data} = props ?? {};

          return  previewAccountImport(accountId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type PreviewAccountImportMutationResult = NonNullable<Awaited<ReturnType<typeof previewAccountImport>>>
    export type PreviewAccountImportMutationBody = ImportPreviewRequest
    export type PreviewAccountImportMutationError = void
    export type PreviewAccountImportMutationVariables = {accountId: string;data: ImportPreviewRequest}

    /** @summary Preview Account Import Route */
export const usePreviewAccountImport = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof previewAccountImport>>, TError,PreviewAccountImportMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof previewAccountImport>>,
        TError,
        PreviewAccountImportMutationVariables,
        TContext
      > => {
      return useMutation(getPreviewAccountImportMutationOptions(options), queryClient);
    }

export type commitAccountImportResponse200 = {
  data: ImportCommitResponse
  status: 200
}

export type commitAccountImportResponse404 = {
  data: void
  status: 404
}

export type commitAccountImportResponse422 = {
  data: void
  status: 422
}

export type commitAccountImportResponse503 = {
  data: void
  status: 503
}

export type commitAccountImportResponseSuccess = (commitAccountImportResponse200) & {
  headers: Headers;
};
export type commitAccountImportResponseError = (commitAccountImportResponse404 | commitAccountImportResponse422 | commitAccountImportResponse503) & {
  headers: Headers;
};

export type commitAccountImportResponse = (commitAccountImportResponseSuccess | commitAccountImportResponseError)

export const getCommitAccountImportUrl = (accountId: string,
    importId: string,) => {




  return `/api/v1/accounts/${accountId}/imports/${importId}/commit`
}

/**
 * @summary Commit Account Import Route
 */
export const commitAccountImport = async (accountId: string,
    importId: string, options?: RequestInit): Promise<commitAccountImportResponse> => {

  const res = await fetch(getCommitAccountImportUrl(accountId,importId),
  {
    ...options,
    method: 'POST'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: commitAccountImportResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as commitAccountImportResponse
}





export const getCommitAccountImportMutationKey = () => ['commitAccountImport'] as const;

export const getCommitAccountImportMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof commitAccountImport>>, TError,CommitAccountImportMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof commitAccountImport>>, TError,CommitAccountImportMutationVariables, TContext> => {

const mutationKey = getCommitAccountImportMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof commitAccountImport>>, CommitAccountImportMutationVariables> = (props) => {
          const {accountId,importId} = props ?? {};

          return  commitAccountImport(accountId,importId,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CommitAccountImportMutationResult = NonNullable<Awaited<ReturnType<typeof commitAccountImport>>>

    export type CommitAccountImportMutationError = void
    export type CommitAccountImportMutationVariables = {accountId: string;importId: string}

    /** @summary Commit Account Import Route */
export const useCommitAccountImport = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof commitAccountImport>>, TError,CommitAccountImportMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof commitAccountImport>>,
        TError,
        CommitAccountImportMutationVariables,
        TContext
      > => {
      return useMutation(getCommitAccountImportMutationOptions(options), queryClient);
    }

export type listAccountPositionsResponse200 = {
  data: PositionDTO[]
  status: 200
}

export type listAccountPositionsResponse404 = {
  data: void
  status: 404
}

export type listAccountPositionsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listAccountPositionsResponse503 = {
  data: void
  status: 503
}

export type listAccountPositionsResponseSuccess = (listAccountPositionsResponse200) & {
  headers: Headers;
};
export type listAccountPositionsResponseError = (listAccountPositionsResponse404 | listAccountPositionsResponse422 | listAccountPositionsResponse503) & {
  headers: Headers;
};

export type listAccountPositionsResponse = (listAccountPositionsResponseSuccess | listAccountPositionsResponseError)

export const getListAccountPositionsUrl = (accountId: string,) => {




  return `/api/v1/accounts/${accountId}/positions`
}

/**
 * @summary List Account Positions Route
 */
export const listAccountPositions = async (accountId: string, options?: RequestInit): Promise<listAccountPositionsResponse> => {

  const res = await fetch(getListAccountPositionsUrl(accountId),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listAccountPositionsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listAccountPositionsResponse
}





export const getListAccountPositionsQueryKey = (accountId: string,) => {
    const queryKey = [
    `/api/v1/accounts/${accountId}/positions`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listAccountPositions>>, void | HTTPValidationError>;
    }


export const getListAccountPositionsQueryOptions = <TData = Awaited<ReturnType<typeof listAccountPositions>>, TError = void | HTTPValidationError>(accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountPositions>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListAccountPositionsQueryKey(accountId);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listAccountPositions>>> = ({ signal }) => listAccountPositions(accountId, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: accountId !== null && accountId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listAccountPositions>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountPositions>>, TError> }
}

export type ListAccountPositionsQueryResult = NonNullable<Awaited<ReturnType<typeof listAccountPositions>>>
export type ListAccountPositionsQueryError = void | HTTPValidationError


/** @summary List Account Positions Route */
export function useListAccountPositions<TData = Awaited<ReturnType<typeof listAccountPositions>>, TError = void | HTTPValidationError>(
 accountId: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountPositions>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAccountPositions>>,
          TError,
          Awaited<ReturnType<typeof listAccountPositions>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountPositions>>, TError> }
/** @summary List Account Positions Route */
export function useListAccountPositions<TData = Awaited<ReturnType<typeof listAccountPositions>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountPositions>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAccountPositions>>,
          TError,
          Awaited<ReturnType<typeof listAccountPositions>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountPositions>>, TError> }
/** @summary List Account Positions Route */
export function useListAccountPositions<TData = Awaited<ReturnType<typeof listAccountPositions>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountPositions>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountPositions>>, TError> }
/** @summary List Account Positions Route */
export function useListAccountPositions<TData = Awaited<ReturnType<typeof listAccountPositions>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountPositions>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountPositions>>, TError> } {

  const queryOptions = getListAccountPositionsQueryOptions(accountId,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountPositions>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type upsertAccountPositionResponse200 = {
  data: PositionDTO
  status: 200
}

export type upsertAccountPositionResponse404 = {
  data: void
  status: 404
}

export type upsertAccountPositionResponse422 = {
  data: void
  status: 422
}

export type upsertAccountPositionResponse503 = {
  data: void
  status: 503
}

export type upsertAccountPositionResponseSuccess = (upsertAccountPositionResponse200) & {
  headers: Headers;
};
export type upsertAccountPositionResponseError = (upsertAccountPositionResponse404 | upsertAccountPositionResponse422 | upsertAccountPositionResponse503) & {
  headers: Headers;
};

export type upsertAccountPositionResponse = (upsertAccountPositionResponseSuccess | upsertAccountPositionResponseError)

export const getUpsertAccountPositionUrl = (accountId: string,) => {




  return `/api/v1/accounts/${accountId}/positions`
}

/**
 * @summary Upsert Account Position Route
 */
export const upsertAccountPosition = async (accountId: string,
    positionUpsertRequest: PositionUpsertRequest, options?: RequestInit): Promise<upsertAccountPositionResponse> => {

  const res = await fetch(getUpsertAccountPositionUrl(accountId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(positionUpsertRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: upsertAccountPositionResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as upsertAccountPositionResponse
}





export const getUpsertAccountPositionMutationKey = () => ['upsertAccountPosition'] as const;

export const getUpsertAccountPositionMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof upsertAccountPosition>>, TError,UpsertAccountPositionMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof upsertAccountPosition>>, TError,UpsertAccountPositionMutationVariables, TContext> => {

const mutationKey = getUpsertAccountPositionMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof upsertAccountPosition>>, UpsertAccountPositionMutationVariables> = (props) => {
          const {accountId,data} = props ?? {};

          return  upsertAccountPosition(accountId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type UpsertAccountPositionMutationResult = NonNullable<Awaited<ReturnType<typeof upsertAccountPosition>>>
    export type UpsertAccountPositionMutationBody = PositionUpsertRequest
    export type UpsertAccountPositionMutationError = void
    export type UpsertAccountPositionMutationVariables = {accountId: string;data: PositionUpsertRequest}

    /** @summary Upsert Account Position Route */
export const useUpsertAccountPosition = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof upsertAccountPosition>>, TError,UpsertAccountPositionMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof upsertAccountPosition>>,
        TError,
        UpsertAccountPositionMutationVariables,
        TContext
      > => {
      return useMutation(getUpsertAccountPositionMutationOptions(options), queryClient);
    }

export type evaluateProviderPolicyResponse200 = {
  data: ProviderPolicyEvaluationDTO
  status: 200
}

export type evaluateProviderPolicyResponse404 = {
  data: void
  status: 404
}

export type evaluateProviderPolicyResponse422 = {
  data: void
  status: 422
}

export type evaluateProviderPolicyResponse503 = {
  data: void
  status: 503
}

export type evaluateProviderPolicyResponseSuccess = (evaluateProviderPolicyResponse200) & {
  headers: Headers;
};
export type evaluateProviderPolicyResponseError = (evaluateProviderPolicyResponse404 | evaluateProviderPolicyResponse422 | evaluateProviderPolicyResponse503) & {
  headers: Headers;
};

export type evaluateProviderPolicyResponse = (evaluateProviderPolicyResponseSuccess | evaluateProviderPolicyResponseError)

export const getEvaluateProviderPolicyUrl = (accountId: string,) => {




  return `/api/v1/accounts/${accountId}/provider-policy/evaluate`
}

/**
 * @summary Evaluate Provider Policy Route
 */
export const evaluateProviderPolicy = async (accountId: string,
    providerPolicyEvaluateRequest: ProviderPolicyEvaluateRequest, options?: RequestInit): Promise<evaluateProviderPolicyResponse> => {

  const res = await fetch(getEvaluateProviderPolicyUrl(accountId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(providerPolicyEvaluateRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: evaluateProviderPolicyResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as evaluateProviderPolicyResponse
}





export const getEvaluateProviderPolicyMutationKey = () => ['evaluateProviderPolicy'] as const;

export const getEvaluateProviderPolicyMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof evaluateProviderPolicy>>, TError,EvaluateProviderPolicyMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof evaluateProviderPolicy>>, TError,EvaluateProviderPolicyMutationVariables, TContext> => {

const mutationKey = getEvaluateProviderPolicyMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof evaluateProviderPolicy>>, EvaluateProviderPolicyMutationVariables> = (props) => {
          const {accountId,data} = props ?? {};

          return  evaluateProviderPolicy(accountId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type EvaluateProviderPolicyMutationResult = NonNullable<Awaited<ReturnType<typeof evaluateProviderPolicy>>>
    export type EvaluateProviderPolicyMutationBody = ProviderPolicyEvaluateRequest
    export type EvaluateProviderPolicyMutationError = void
    export type EvaluateProviderPolicyMutationVariables = {accountId: string;data: ProviderPolicyEvaluateRequest}

    /** @summary Evaluate Provider Policy Route */
export const useEvaluateProviderPolicy = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof evaluateProviderPolicy>>, TError,EvaluateProviderPolicyMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof evaluateProviderPolicy>>,
        TError,
        EvaluateProviderPolicyMutationVariables,
        TContext
      > => {
      return useMutation(getEvaluateProviderPolicyMutationOptions(options), queryClient);
    }

export type listProviderPolicyEvaluationsResponse200 = {
  data: ProviderPolicyEvaluationDTO[]
  status: 200
}

export type listProviderPolicyEvaluationsResponse404 = {
  data: void
  status: 404
}

export type listProviderPolicyEvaluationsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listProviderPolicyEvaluationsResponse503 = {
  data: void
  status: 503
}

export type listProviderPolicyEvaluationsResponseSuccess = (listProviderPolicyEvaluationsResponse200) & {
  headers: Headers;
};
export type listProviderPolicyEvaluationsResponseError = (listProviderPolicyEvaluationsResponse404 | listProviderPolicyEvaluationsResponse422 | listProviderPolicyEvaluationsResponse503) & {
  headers: Headers;
};

export type listProviderPolicyEvaluationsResponse = (listProviderPolicyEvaluationsResponseSuccess | listProviderPolicyEvaluationsResponseError)

export const getListProviderPolicyEvaluationsUrl = (accountId: string,) => {




  return `/api/v1/accounts/${accountId}/provider-policy/evaluations`
}

/**
 * @summary List Provider Policy Evaluations Route
 */
export const listProviderPolicyEvaluations = async (accountId: string, options?: RequestInit): Promise<listProviderPolicyEvaluationsResponse> => {

  const res = await fetch(getListProviderPolicyEvaluationsUrl(accountId),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listProviderPolicyEvaluationsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listProviderPolicyEvaluationsResponse
}





export const getListProviderPolicyEvaluationsQueryKey = (accountId: string,) => {
    const queryKey = [
    `/api/v1/accounts/${accountId}/provider-policy/evaluations`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, void | HTTPValidationError>;
    }


export const getListProviderPolicyEvaluationsQueryOptions = <TData = Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError = void | HTTPValidationError>(accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListProviderPolicyEvaluationsQueryKey(accountId);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listProviderPolicyEvaluations>>> = ({ signal }) => listProviderPolicyEvaluations(accountId, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: accountId !== null && accountId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError> }
}

export type ListProviderPolicyEvaluationsQueryResult = NonNullable<Awaited<ReturnType<typeof listProviderPolicyEvaluations>>>
export type ListProviderPolicyEvaluationsQueryError = void | HTTPValidationError


/** @summary List Provider Policy Evaluations Route */
export function useListProviderPolicyEvaluations<TData = Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError = void | HTTPValidationError>(
 accountId: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listProviderPolicyEvaluations>>,
          TError,
          Awaited<ReturnType<typeof listProviderPolicyEvaluations>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError> }
/** @summary List Provider Policy Evaluations Route */
export function useListProviderPolicyEvaluations<TData = Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listProviderPolicyEvaluations>>,
          TError,
          Awaited<ReturnType<typeof listProviderPolicyEvaluations>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError> }
/** @summary List Provider Policy Evaluations Route */
export function useListProviderPolicyEvaluations<TData = Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError> }
/** @summary List Provider Policy Evaluations Route */
export function useListProviderPolicyEvaluations<TData = Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError> } {

  const queryOptions = getListProviderPolicyEvaluationsQueryOptions(accountId,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listProviderPolicyEvaluations>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type getProviderAccountHealthResponse200 = {
  data: ProviderHealthDTO
  status: 200
}

export type getProviderAccountHealthResponse404 = {
  data: void
  status: 404
}

export type getProviderAccountHealthResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getProviderAccountHealthResponse503 = {
  data: void
  status: 503
}

export type getProviderAccountHealthResponseSuccess = (getProviderAccountHealthResponse200) & {
  headers: Headers;
};
export type getProviderAccountHealthResponseError = (getProviderAccountHealthResponse404 | getProviderAccountHealthResponse422 | getProviderAccountHealthResponse503) & {
  headers: Headers;
};

export type getProviderAccountHealthResponse = (getProviderAccountHealthResponseSuccess | getProviderAccountHealthResponseError)

export const getGetProviderAccountHealthUrl = (accountId: string,) => {




  return `/api/v1/accounts/${accountId}/provider-policy/health`
}

/**
 * @summary Get Provider Account Health Route
 */
export const getProviderAccountHealth = async (accountId: string, options?: RequestInit): Promise<getProviderAccountHealthResponse> => {

  const res = await fetch(getGetProviderAccountHealthUrl(accountId),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getProviderAccountHealthResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getProviderAccountHealthResponse
}





export const getGetProviderAccountHealthQueryKey = (accountId: string,) => {
    const queryKey = [
    `/api/v1/accounts/${accountId}/provider-policy/health`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getProviderAccountHealth>>, void | HTTPValidationError>;
    }


export const getGetProviderAccountHealthQueryOptions = <TData = Awaited<ReturnType<typeof getProviderAccountHealth>>, TError = void | HTTPValidationError>(accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getProviderAccountHealth>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetProviderAccountHealthQueryKey(accountId);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getProviderAccountHealth>>> = ({ signal }) => getProviderAccountHealth(accountId, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: accountId !== null && accountId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getProviderAccountHealth>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getProviderAccountHealth>>, TError> }
}

export type GetProviderAccountHealthQueryResult = NonNullable<Awaited<ReturnType<typeof getProviderAccountHealth>>>
export type GetProviderAccountHealthQueryError = void | HTTPValidationError


/** @summary Get Provider Account Health Route */
export function useGetProviderAccountHealth<TData = Awaited<ReturnType<typeof getProviderAccountHealth>>, TError = void | HTTPValidationError>(
 accountId: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getProviderAccountHealth>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getProviderAccountHealth>>,
          TError,
          Awaited<ReturnType<typeof getProviderAccountHealth>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getProviderAccountHealth>>, TError> }
/** @summary Get Provider Account Health Route */
export function useGetProviderAccountHealth<TData = Awaited<ReturnType<typeof getProviderAccountHealth>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getProviderAccountHealth>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getProviderAccountHealth>>,
          TError,
          Awaited<ReturnType<typeof getProviderAccountHealth>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getProviderAccountHealth>>, TError> }
/** @summary Get Provider Account Health Route */
export function useGetProviderAccountHealth<TData = Awaited<ReturnType<typeof getProviderAccountHealth>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getProviderAccountHealth>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getProviderAccountHealth>>, TError> }
/** @summary Get Provider Account Health Route */
export function useGetProviderAccountHealth<TData = Awaited<ReturnType<typeof getProviderAccountHealth>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getProviderAccountHealth>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getProviderAccountHealth>>, TError> } {

  const queryOptions = getGetProviderAccountHealthQueryOptions(accountId,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getProviderAccountHealth>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type updateProviderAccountHealthResponse200 = {
  data: ProviderHealthDTO
  status: 200
}

export type updateProviderAccountHealthResponse404 = {
  data: void
  status: 404
}

export type updateProviderAccountHealthResponse422 = {
  data: void
  status: 422
}

export type updateProviderAccountHealthResponse503 = {
  data: void
  status: 503
}

export type updateProviderAccountHealthResponseSuccess = (updateProviderAccountHealthResponse200) & {
  headers: Headers;
};
export type updateProviderAccountHealthResponseError = (updateProviderAccountHealthResponse404 | updateProviderAccountHealthResponse422 | updateProviderAccountHealthResponse503) & {
  headers: Headers;
};

export type updateProviderAccountHealthResponse = (updateProviderAccountHealthResponseSuccess | updateProviderAccountHealthResponseError)

export const getUpdateProviderAccountHealthUrl = (accountId: string,) => {




  return `/api/v1/accounts/${accountId}/provider-policy/health`
}

/**
 * @summary Update Provider Account Health Route
 */
export const updateProviderAccountHealth = async (accountId: string,
    providerHealthUpdateRequest: ProviderHealthUpdateRequest, options?: RequestInit): Promise<updateProviderAccountHealthResponse> => {

  const res = await fetch(getUpdateProviderAccountHealthUrl(accountId),
  {
    ...options,
    method: 'PUT',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(providerHealthUpdateRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: updateProviderAccountHealthResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as updateProviderAccountHealthResponse
}





export const getUpdateProviderAccountHealthMutationKey = () => ['updateProviderAccountHealth'] as const;

export const getUpdateProviderAccountHealthMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof updateProviderAccountHealth>>, TError,UpdateProviderAccountHealthMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof updateProviderAccountHealth>>, TError,UpdateProviderAccountHealthMutationVariables, TContext> => {

const mutationKey = getUpdateProviderAccountHealthMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof updateProviderAccountHealth>>, UpdateProviderAccountHealthMutationVariables> = (props) => {
          const {accountId,data} = props ?? {};

          return  updateProviderAccountHealth(accountId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type UpdateProviderAccountHealthMutationResult = NonNullable<Awaited<ReturnType<typeof updateProviderAccountHealth>>>
    export type UpdateProviderAccountHealthMutationBody = ProviderHealthUpdateRequest
    export type UpdateProviderAccountHealthMutationError = void
    export type UpdateProviderAccountHealthMutationVariables = {accountId: string;data: ProviderHealthUpdateRequest}

    /** @summary Update Provider Account Health Route */
export const useUpdateProviderAccountHealth = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof updateProviderAccountHealth>>, TError,UpdateProviderAccountHealthMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof updateProviderAccountHealth>>,
        TError,
        UpdateProviderAccountHealthMutationVariables,
        TContext
      > => {
      return useMutation(getUpdateProviderAccountHealthMutationOptions(options), queryClient);
    }

export type getProviderAdapterPinResponse200 = {
  data: AdapterPinDTO | null
  status: 200
}

export type getProviderAdapterPinResponse404 = {
  data: void
  status: 404
}

export type getProviderAdapterPinResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getProviderAdapterPinResponse503 = {
  data: void
  status: 503
}

export type getProviderAdapterPinResponseSuccess = (getProviderAdapterPinResponse200) & {
  headers: Headers;
};
export type getProviderAdapterPinResponseError = (getProviderAdapterPinResponse404 | getProviderAdapterPinResponse422 | getProviderAdapterPinResponse503) & {
  headers: Headers;
};

export type getProviderAdapterPinResponse = (getProviderAdapterPinResponseSuccess | getProviderAdapterPinResponseError)

export const getGetProviderAdapterPinUrl = (accountId: string,) => {




  return `/api/v1/accounts/${accountId}/provider-policy/pin`
}

/**
 * @summary Get Provider Adapter Pin Route
 */
export const getProviderAdapterPin = async (accountId: string, options?: RequestInit): Promise<getProviderAdapterPinResponse> => {

  const res = await fetch(getGetProviderAdapterPinUrl(accountId),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getProviderAdapterPinResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getProviderAdapterPinResponse
}





export const getGetProviderAdapterPinQueryKey = (accountId: string,) => {
    const queryKey = [
    `/api/v1/accounts/${accountId}/provider-policy/pin`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getProviderAdapterPin>>, void | HTTPValidationError>;
    }


export const getGetProviderAdapterPinQueryOptions = <TData = Awaited<ReturnType<typeof getProviderAdapterPin>>, TError = void | HTTPValidationError>(accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getProviderAdapterPin>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetProviderAdapterPinQueryKey(accountId);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getProviderAdapterPin>>> = ({ signal }) => getProviderAdapterPin(accountId, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: accountId !== null && accountId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getProviderAdapterPin>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getProviderAdapterPin>>, TError> }
}

export type GetProviderAdapterPinQueryResult = NonNullable<Awaited<ReturnType<typeof getProviderAdapterPin>>>
export type GetProviderAdapterPinQueryError = void | HTTPValidationError


/** @summary Get Provider Adapter Pin Route */
export function useGetProviderAdapterPin<TData = Awaited<ReturnType<typeof getProviderAdapterPin>>, TError = void | HTTPValidationError>(
 accountId: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getProviderAdapterPin>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getProviderAdapterPin>>,
          TError,
          Awaited<ReturnType<typeof getProviderAdapterPin>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getProviderAdapterPin>>, TError> }
/** @summary Get Provider Adapter Pin Route */
export function useGetProviderAdapterPin<TData = Awaited<ReturnType<typeof getProviderAdapterPin>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getProviderAdapterPin>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getProviderAdapterPin>>,
          TError,
          Awaited<ReturnType<typeof getProviderAdapterPin>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getProviderAdapterPin>>, TError> }
/** @summary Get Provider Adapter Pin Route */
export function useGetProviderAdapterPin<TData = Awaited<ReturnType<typeof getProviderAdapterPin>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getProviderAdapterPin>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getProviderAdapterPin>>, TError> }
/** @summary Get Provider Adapter Pin Route */
export function useGetProviderAdapterPin<TData = Awaited<ReturnType<typeof getProviderAdapterPin>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getProviderAdapterPin>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getProviderAdapterPin>>, TError> } {

  const queryOptions = getGetProviderAdapterPinQueryOptions(accountId,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getProviderAdapterPin>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type setProviderAdapterPinResponse200 = {
  data: AdapterPinDTO
  status: 200
}

export type setProviderAdapterPinResponse404 = {
  data: void
  status: 404
}

export type setProviderAdapterPinResponse422 = {
  data: void
  status: 422
}

export type setProviderAdapterPinResponse503 = {
  data: void
  status: 503
}

export type setProviderAdapterPinResponseSuccess = (setProviderAdapterPinResponse200) & {
  headers: Headers;
};
export type setProviderAdapterPinResponseError = (setProviderAdapterPinResponse404 | setProviderAdapterPinResponse422 | setProviderAdapterPinResponse503) & {
  headers: Headers;
};

export type setProviderAdapterPinResponse = (setProviderAdapterPinResponseSuccess | setProviderAdapterPinResponseError)

export const getSetProviderAdapterPinUrl = (accountId: string,) => {




  return `/api/v1/accounts/${accountId}/provider-policy/pin`
}

/**
 * @summary Set Provider Adapter Pin Route
 */
export const setProviderAdapterPin = async (accountId: string,
    adapterPinRequest: AdapterPinRequest, options?: RequestInit): Promise<setProviderAdapterPinResponse> => {

  const res = await fetch(getSetProviderAdapterPinUrl(accountId),
  {
    ...options,
    method: 'PUT',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(adapterPinRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: setProviderAdapterPinResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as setProviderAdapterPinResponse
}





export const getSetProviderAdapterPinMutationKey = () => ['setProviderAdapterPin'] as const;

export const getSetProviderAdapterPinMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof setProviderAdapterPin>>, TError,SetProviderAdapterPinMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof setProviderAdapterPin>>, TError,SetProviderAdapterPinMutationVariables, TContext> => {

const mutationKey = getSetProviderAdapterPinMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof setProviderAdapterPin>>, SetProviderAdapterPinMutationVariables> = (props) => {
          const {accountId,data} = props ?? {};

          return  setProviderAdapterPin(accountId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type SetProviderAdapterPinMutationResult = NonNullable<Awaited<ReturnType<typeof setProviderAdapterPin>>>
    export type SetProviderAdapterPinMutationBody = AdapterPinRequest
    export type SetProviderAdapterPinMutationError = void
    export type SetProviderAdapterPinMutationVariables = {accountId: string;data: AdapterPinRequest}

    /** @summary Set Provider Adapter Pin Route */
export const useSetProviderAdapterPin = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof setProviderAdapterPin>>, TError,SetProviderAdapterPinMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof setProviderAdapterPin>>,
        TError,
        SetProviderAdapterPinMutationVariables,
        TContext
      > => {
      return useMutation(getSetProviderAdapterPinMutationOptions(options), queryClient);
    }

export type listAccountTransactionsResponse200 = {
  data: TransactionDTO[]
  status: 200
}

export type listAccountTransactionsResponse404 = {
  data: void
  status: 404
}

export type listAccountTransactionsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listAccountTransactionsResponse503 = {
  data: void
  status: 503
}

export type listAccountTransactionsResponseSuccess = (listAccountTransactionsResponse200) & {
  headers: Headers;
};
export type listAccountTransactionsResponseError = (listAccountTransactionsResponse404 | listAccountTransactionsResponse422 | listAccountTransactionsResponse503) & {
  headers: Headers;
};

export type listAccountTransactionsResponse = (listAccountTransactionsResponseSuccess | listAccountTransactionsResponseError)

export const getListAccountTransactionsUrl = (accountId: string,) => {




  return `/api/v1/accounts/${accountId}/transactions`
}

/**
 * @summary List Account Transactions Route
 */
export const listAccountTransactions = async (accountId: string, options?: RequestInit): Promise<listAccountTransactionsResponse> => {

  const res = await fetch(getListAccountTransactionsUrl(accountId),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listAccountTransactionsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listAccountTransactionsResponse
}





export const getListAccountTransactionsQueryKey = (accountId: string,) => {
    const queryKey = [
    `/api/v1/accounts/${accountId}/transactions`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listAccountTransactions>>, void | HTTPValidationError>;
    }


export const getListAccountTransactionsQueryOptions = <TData = Awaited<ReturnType<typeof listAccountTransactions>>, TError = void | HTTPValidationError>(accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountTransactions>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListAccountTransactionsQueryKey(accountId);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listAccountTransactions>>> = ({ signal }) => listAccountTransactions(accountId, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: accountId !== null && accountId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listAccountTransactions>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountTransactions>>, TError> }
}

export type ListAccountTransactionsQueryResult = NonNullable<Awaited<ReturnType<typeof listAccountTransactions>>>
export type ListAccountTransactionsQueryError = void | HTTPValidationError


/** @summary List Account Transactions Route */
export function useListAccountTransactions<TData = Awaited<ReturnType<typeof listAccountTransactions>>, TError = void | HTTPValidationError>(
 accountId: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountTransactions>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAccountTransactions>>,
          TError,
          Awaited<ReturnType<typeof listAccountTransactions>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountTransactions>>, TError> }
/** @summary List Account Transactions Route */
export function useListAccountTransactions<TData = Awaited<ReturnType<typeof listAccountTransactions>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountTransactions>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAccountTransactions>>,
          TError,
          Awaited<ReturnType<typeof listAccountTransactions>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountTransactions>>, TError> }
/** @summary List Account Transactions Route */
export function useListAccountTransactions<TData = Awaited<ReturnType<typeof listAccountTransactions>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountTransactions>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountTransactions>>, TError> }
/** @summary List Account Transactions Route */
export function useListAccountTransactions<TData = Awaited<ReturnType<typeof listAccountTransactions>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAccountTransactions>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountTransactions>>, TError> } {

  const queryOptions = getListAccountTransactionsQueryOptions(accountId,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAccountTransactions>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listAllocationTemplatesResponse200 = {
  data: AllocationTemplateRecordResponse[]
  status: 200
}

export type listAllocationTemplatesResponse503 = {
  data: void
  status: 503
}

export type listAllocationTemplatesResponseSuccess = (listAllocationTemplatesResponse200) & {
  headers: Headers;
};
export type listAllocationTemplatesResponseError = (listAllocationTemplatesResponse503) & {
  headers: Headers;
};

export type listAllocationTemplatesResponse = (listAllocationTemplatesResponseSuccess | listAllocationTemplatesResponseError)

export const getListAllocationTemplatesUrl = () => {




  return `/api/v1/allocation-templates`
}

/**
 * @summary List Allocation Templates Route
 */
export const listAllocationTemplates = async ( options?: RequestInit): Promise<listAllocationTemplatesResponse> => {

  const res = await fetch(getListAllocationTemplatesUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listAllocationTemplatesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listAllocationTemplatesResponse
}





export const getListAllocationTemplatesQueryKey = () => {
    const queryKey = [
    `/api/v1/allocation-templates`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listAllocationTemplates>>, void>;
    }


export const getListAllocationTemplatesQueryOptions = <TData = Awaited<ReturnType<typeof listAllocationTemplates>>, TError = void>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAllocationTemplates>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListAllocationTemplatesQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listAllocationTemplates>>> = ({ signal }) => listAllocationTemplates({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listAllocationTemplates>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAllocationTemplates>>, TError> }
}

export type ListAllocationTemplatesQueryResult = NonNullable<Awaited<ReturnType<typeof listAllocationTemplates>>>
export type ListAllocationTemplatesQueryError = void


/** @summary List Allocation Templates Route */
export function useListAllocationTemplates<TData = Awaited<ReturnType<typeof listAllocationTemplates>>, TError = void>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAllocationTemplates>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAllocationTemplates>>,
          TError,
          Awaited<ReturnType<typeof listAllocationTemplates>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAllocationTemplates>>, TError> }
/** @summary List Allocation Templates Route */
export function useListAllocationTemplates<TData = Awaited<ReturnType<typeof listAllocationTemplates>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAllocationTemplates>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listAllocationTemplates>>,
          TError,
          Awaited<ReturnType<typeof listAllocationTemplates>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAllocationTemplates>>, TError> }
/** @summary List Allocation Templates Route */
export function useListAllocationTemplates<TData = Awaited<ReturnType<typeof listAllocationTemplates>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAllocationTemplates>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAllocationTemplates>>, TError> }
/** @summary List Allocation Templates Route */
export function useListAllocationTemplates<TData = Awaited<ReturnType<typeof listAllocationTemplates>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listAllocationTemplates>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAllocationTemplates>>, TError> } {

  const queryOptions = getListAllocationTemplatesQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listAllocationTemplates>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type cloneAllocationTemplateResponse200 = {
  data: AllocationTemplateRecordResponse
  status: 200
}

export type cloneAllocationTemplateResponse409 = {
  data: void
  status: 409
}

export type cloneAllocationTemplateResponse422 = {
  data: void
  status: 422
}

export type cloneAllocationTemplateResponse503 = {
  data: void
  status: 503
}

export type cloneAllocationTemplateResponseSuccess = (cloneAllocationTemplateResponse200) & {
  headers: Headers;
};
export type cloneAllocationTemplateResponseError = (cloneAllocationTemplateResponse409 | cloneAllocationTemplateResponse422 | cloneAllocationTemplateResponse503) & {
  headers: Headers;
};

export type cloneAllocationTemplateResponse = (cloneAllocationTemplateResponseSuccess | cloneAllocationTemplateResponseError)

export const getCloneAllocationTemplateUrl = () => {




  return `/api/v1/allocation-templates/clone`
}

/**
 * @summary Clone Allocation Template Route
 */
export const cloneAllocationTemplate = async (allocationTreeCloneRequest: AllocationTreeCloneRequest, options?: RequestInit): Promise<cloneAllocationTemplateResponse> => {

  const res = await fetch(getCloneAllocationTemplateUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(allocationTreeCloneRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: cloneAllocationTemplateResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as cloneAllocationTemplateResponse
}





export const getCloneAllocationTemplateMutationKey = () => ['cloneAllocationTemplate'] as const;

export const getCloneAllocationTemplateMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof cloneAllocationTemplate>>, TError,CloneAllocationTemplateMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof cloneAllocationTemplate>>, TError,CloneAllocationTemplateMutationVariables, TContext> => {

const mutationKey = getCloneAllocationTemplateMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof cloneAllocationTemplate>>, CloneAllocationTemplateMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  cloneAllocationTemplate(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CloneAllocationTemplateMutationResult = NonNullable<Awaited<ReturnType<typeof cloneAllocationTemplate>>>
    export type CloneAllocationTemplateMutationBody = AllocationTreeCloneRequest
    export type CloneAllocationTemplateMutationError = void
    export type CloneAllocationTemplateMutationVariables = {data: AllocationTreeCloneRequest}

    /** @summary Clone Allocation Template Route */
export const useCloneAllocationTemplate = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof cloneAllocationTemplate>>, TError,CloneAllocationTemplateMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof cloneAllocationTemplate>>,
        TError,
        CloneAllocationTemplateMutationVariables,
        TContext
      > => {
      return useMutation(getCloneAllocationTemplateMutationOptions(options), queryClient);
    }

export type compileAllocationTemplateResponse200 = {
  data: CompiledAllocationTreeResponse
  status: 200
}

export type compileAllocationTemplateResponse409 = {
  data: void
  status: 409
}

export type compileAllocationTemplateResponse422 = {
  data: void
  status: 422
}

export type compileAllocationTemplateResponse503 = {
  data: void
  status: 503
}

export type compileAllocationTemplateResponseSuccess = (compileAllocationTemplateResponse200) & {
  headers: Headers;
};
export type compileAllocationTemplateResponseError = (compileAllocationTemplateResponse409 | compileAllocationTemplateResponse422 | compileAllocationTemplateResponse503) & {
  headers: Headers;
};

export type compileAllocationTemplateResponse = (compileAllocationTemplateResponseSuccess | compileAllocationTemplateResponseError)

export const getCompileAllocationTemplateUrl = () => {




  return `/api/v1/allocation-templates/compile`
}

/**
 * @summary Compile Allocation Template Route
 */
export const compileAllocationTemplate = async (allocationTreeCompileRequest: AllocationTreeCompileRequest, options?: RequestInit): Promise<compileAllocationTemplateResponse> => {

  const res = await fetch(getCompileAllocationTemplateUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(allocationTreeCompileRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: compileAllocationTemplateResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as compileAllocationTemplateResponse
}





export const getCompileAllocationTemplateMutationKey = () => ['compileAllocationTemplate'] as const;

export const getCompileAllocationTemplateMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof compileAllocationTemplate>>, TError,CompileAllocationTemplateMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof compileAllocationTemplate>>, TError,CompileAllocationTemplateMutationVariables, TContext> => {

const mutationKey = getCompileAllocationTemplateMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof compileAllocationTemplate>>, CompileAllocationTemplateMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  compileAllocationTemplate(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CompileAllocationTemplateMutationResult = NonNullable<Awaited<ReturnType<typeof compileAllocationTemplate>>>
    export type CompileAllocationTemplateMutationBody = AllocationTreeCompileRequest
    export type CompileAllocationTemplateMutationError = void
    export type CompileAllocationTemplateMutationVariables = {data: AllocationTreeCompileRequest}

    /** @summary Compile Allocation Template Route */
export const useCompileAllocationTemplate = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof compileAllocationTemplate>>, TError,CompileAllocationTemplateMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof compileAllocationTemplate>>,
        TError,
        CompileAllocationTemplateMutationVariables,
        TContext
      > => {
      return useMutation(getCompileAllocationTemplateMutationOptions(options), queryClient);
    }

export type getAllocationTemplateResponse200 = {
  data: AllocationTemplateRecordResponse
  status: 200
}

export type getAllocationTemplateResponse404 = {
  data: void
  status: 404
}

export type getAllocationTemplateResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getAllocationTemplateResponse503 = {
  data: void
  status: 503
}

export type getAllocationTemplateResponseSuccess = (getAllocationTemplateResponse200) & {
  headers: Headers;
};
export type getAllocationTemplateResponseError = (getAllocationTemplateResponse404 | getAllocationTemplateResponse422 | getAllocationTemplateResponse503) & {
  headers: Headers;
};

export type getAllocationTemplateResponse = (getAllocationTemplateResponseSuccess | getAllocationTemplateResponseError)

export const getGetAllocationTemplateUrl = (templateId: string,
    version: string,) => {




  return `/api/v1/allocation-templates/${templateId}/${version}`
}

/**
 * @summary Get Allocation Template Route
 */
export const getAllocationTemplate = async (templateId: string,
    version: string, options?: RequestInit): Promise<getAllocationTemplateResponse> => {

  const res = await fetch(getGetAllocationTemplateUrl(templateId,version),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getAllocationTemplateResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getAllocationTemplateResponse
}





export const getGetAllocationTemplateQueryKey = (templateId: string,
    version: string,) => {
    const queryKey = [
    `/api/v1/allocation-templates/${templateId}/${version}`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getAllocationTemplate>>, void | HTTPValidationError>;
    }


export const getGetAllocationTemplateQueryOptions = <TData = Awaited<ReturnType<typeof getAllocationTemplate>>, TError = void | HTTPValidationError>(templateId: string,
    version: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAllocationTemplate>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetAllocationTemplateQueryKey(templateId,version);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getAllocationTemplate>>> = ({ signal }) => getAllocationTemplate(templateId,version, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: templateId !== null && templateId !== undefined && version !== null && version !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getAllocationTemplate>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAllocationTemplate>>, TError> }
}

export type GetAllocationTemplateQueryResult = NonNullable<Awaited<ReturnType<typeof getAllocationTemplate>>>
export type GetAllocationTemplateQueryError = void | HTTPValidationError


/** @summary Get Allocation Template Route */
export function useGetAllocationTemplate<TData = Awaited<ReturnType<typeof getAllocationTemplate>>, TError = void | HTTPValidationError>(
 templateId: string,
    version: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAllocationTemplate>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getAllocationTemplate>>,
          TError,
          Awaited<ReturnType<typeof getAllocationTemplate>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAllocationTemplate>>, TError> }
/** @summary Get Allocation Template Route */
export function useGetAllocationTemplate<TData = Awaited<ReturnType<typeof getAllocationTemplate>>, TError = void | HTTPValidationError>(
 templateId: string,
    version: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAllocationTemplate>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getAllocationTemplate>>,
          TError,
          Awaited<ReturnType<typeof getAllocationTemplate>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAllocationTemplate>>, TError> }
/** @summary Get Allocation Template Route */
export function useGetAllocationTemplate<TData = Awaited<ReturnType<typeof getAllocationTemplate>>, TError = void | HTTPValidationError>(
 templateId: string,
    version: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAllocationTemplate>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAllocationTemplate>>, TError> }
/** @summary Get Allocation Template Route */
export function useGetAllocationTemplate<TData = Awaited<ReturnType<typeof getAllocationTemplate>>, TError = void | HTTPValidationError>(
 templateId: string,
    version: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAllocationTemplate>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAllocationTemplate>>, TError> } {

  const queryOptions = getGetAllocationTemplateQueryOptions(templateId,version,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAllocationTemplate>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listCalendarEventsResponse200 = {
  data: CalendarEventDTO[]
  status: 200
}

export type listCalendarEventsResponse422 = {
  data: void
  status: 422
}

export type listCalendarEventsResponse503 = {
  data: void
  status: 503
}

export type listCalendarEventsResponseSuccess = (listCalendarEventsResponse200) & {
  headers: Headers;
};
export type listCalendarEventsResponseError = (listCalendarEventsResponse422 | listCalendarEventsResponse503) & {
  headers: Headers;
};

export type listCalendarEventsResponse = (listCalendarEventsResponseSuccess | listCalendarEventsResponseError)

export const getListCalendarEventsUrl = (params?: ListCalendarEventsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/calendars/events?${stringifiedParams}` : `/api/v1/calendars/events`
}

/**
 * @summary Get Calendar Events
 */
export const listCalendarEvents = async (params?: ListCalendarEventsParams, options?: RequestInit): Promise<listCalendarEventsResponse> => {

  const res = await fetch(getListCalendarEventsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listCalendarEventsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listCalendarEventsResponse
}





export const getListCalendarEventsQueryKey = (params?: ListCalendarEventsParams,) => {
    const queryKey = [
    `/api/v1/calendars/events`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listCalendarEvents>>, void>;
    }


export const getListCalendarEventsQueryOptions = <TData = Awaited<ReturnType<typeof listCalendarEvents>>, TError = void>(params?: ListCalendarEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listCalendarEvents>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListCalendarEventsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listCalendarEvents>>> = ({ signal }) => listCalendarEvents(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listCalendarEvents>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listCalendarEvents>>, TError> }
}

export type ListCalendarEventsQueryResult = NonNullable<Awaited<ReturnType<typeof listCalendarEvents>>>
export type ListCalendarEventsQueryError = void


/** @summary Get Calendar Events */
export function useListCalendarEvents<TData = Awaited<ReturnType<typeof listCalendarEvents>>, TError = void>(
 params: undefined |  ListCalendarEventsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listCalendarEvents>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listCalendarEvents>>,
          TError,
          Awaited<ReturnType<typeof listCalendarEvents>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listCalendarEvents>>, TError> }
/** @summary Get Calendar Events */
export function useListCalendarEvents<TData = Awaited<ReturnType<typeof listCalendarEvents>>, TError = void>(
 params?: ListCalendarEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listCalendarEvents>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listCalendarEvents>>,
          TError,
          Awaited<ReturnType<typeof listCalendarEvents>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listCalendarEvents>>, TError> }
/** @summary Get Calendar Events */
export function useListCalendarEvents<TData = Awaited<ReturnType<typeof listCalendarEvents>>, TError = void>(
 params?: ListCalendarEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listCalendarEvents>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listCalendarEvents>>, TError> }
/** @summary Get Calendar Events */
export function useListCalendarEvents<TData = Awaited<ReturnType<typeof listCalendarEvents>>, TError = void>(
 params?: ListCalendarEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listCalendarEvents>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listCalendarEvents>>, TError> } {

  const queryOptions = getListCalendarEventsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listCalendarEvents>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type recordCalendarEventResponse200 = {
  data: CalendarEventDTO
  status: 200
}

export type recordCalendarEventResponse409 = {
  data: void
  status: 409
}

export type recordCalendarEventResponse422 = {
  data: void
  status: 422
}

export type recordCalendarEventResponse503 = {
  data: void
  status: 503
}

export type recordCalendarEventResponseSuccess = (recordCalendarEventResponse200) & {
  headers: Headers;
};
export type recordCalendarEventResponseError = (recordCalendarEventResponse409 | recordCalendarEventResponse422 | recordCalendarEventResponse503) & {
  headers: Headers;
};

export type recordCalendarEventResponse = (recordCalendarEventResponseSuccess | recordCalendarEventResponseError)

export const getRecordCalendarEventUrl = () => {




  return `/api/v1/calendars/events`
}

/**
 * @summary Post Record Calendar Event
 */
export const recordCalendarEvent = async (calendarEventInputDTO: CalendarEventInputDTO, options?: RequestInit): Promise<recordCalendarEventResponse> => {

  const res = await fetch(getRecordCalendarEventUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(calendarEventInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: recordCalendarEventResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as recordCalendarEventResponse
}





export const getRecordCalendarEventMutationKey = () => ['recordCalendarEvent'] as const;

export const getRecordCalendarEventMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof recordCalendarEvent>>, TError,RecordCalendarEventMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof recordCalendarEvent>>, TError,RecordCalendarEventMutationVariables, TContext> => {

const mutationKey = getRecordCalendarEventMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof recordCalendarEvent>>, RecordCalendarEventMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  recordCalendarEvent(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RecordCalendarEventMutationResult = NonNullable<Awaited<ReturnType<typeof recordCalendarEvent>>>
    export type RecordCalendarEventMutationBody = CalendarEventInputDTO
    export type RecordCalendarEventMutationError = void
    export type RecordCalendarEventMutationVariables = {data: CalendarEventInputDTO}

    /** @summary Post Record Calendar Event */
export const useRecordCalendarEvent = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof recordCalendarEvent>>, TError,RecordCalendarEventMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof recordCalendarEvent>>,
        TError,
        RecordCalendarEventMutationVariables,
        TContext
      > => {
      return useMutation(getRecordCalendarEventMutationOptions(options), queryClient);
    }

export type resolveCalendarDayResponse200 = {
  data: ResolvedDayDTO
  status: 200
}

export type resolveCalendarDayResponse422 = {
  data: void
  status: 422
}

export type resolveCalendarDayResponse503 = {
  data: void
  status: 503
}

export type resolveCalendarDayResponseSuccess = (resolveCalendarDayResponse200) & {
  headers: Headers;
};
export type resolveCalendarDayResponseError = (resolveCalendarDayResponse422 | resolveCalendarDayResponse503) & {
  headers: Headers;
};

export type resolveCalendarDayResponse = (resolveCalendarDayResponseSuccess | resolveCalendarDayResponseError)

export const getResolveCalendarDayUrl = (params: ResolveCalendarDayParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/calendars/resolve?${stringifiedParams}` : `/api/v1/calendars/resolve`
}

/**
 * @summary Get Resolve Calendar Day
 */
export const resolveCalendarDay = async (params: ResolveCalendarDayParams, options?: RequestInit): Promise<resolveCalendarDayResponse> => {

  const res = await fetch(getResolveCalendarDayUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: resolveCalendarDayResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as resolveCalendarDayResponse
}





export const getResolveCalendarDayQueryKey = (params?: ResolveCalendarDayParams,) => {
    const queryKey = [
    `/api/v1/calendars/resolve`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof resolveCalendarDay>>, void>;
    }


export const getResolveCalendarDayQueryOptions = <TData = Awaited<ReturnType<typeof resolveCalendarDay>>, TError = void>(params: ResolveCalendarDayParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveCalendarDay>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getResolveCalendarDayQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof resolveCalendarDay>>> = ({ signal }) => resolveCalendarDay(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof resolveCalendarDay>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveCalendarDay>>, TError> }
}

export type ResolveCalendarDayQueryResult = NonNullable<Awaited<ReturnType<typeof resolveCalendarDay>>>
export type ResolveCalendarDayQueryError = void


/** @summary Get Resolve Calendar Day */
export function useResolveCalendarDay<TData = Awaited<ReturnType<typeof resolveCalendarDay>>, TError = void>(
 params: ResolveCalendarDayParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveCalendarDay>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof resolveCalendarDay>>,
          TError,
          Awaited<ReturnType<typeof resolveCalendarDay>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveCalendarDay>>, TError> }
/** @summary Get Resolve Calendar Day */
export function useResolveCalendarDay<TData = Awaited<ReturnType<typeof resolveCalendarDay>>, TError = void>(
 params: ResolveCalendarDayParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveCalendarDay>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof resolveCalendarDay>>,
          TError,
          Awaited<ReturnType<typeof resolveCalendarDay>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveCalendarDay>>, TError> }
/** @summary Get Resolve Calendar Day */
export function useResolveCalendarDay<TData = Awaited<ReturnType<typeof resolveCalendarDay>>, TError = void>(
 params: ResolveCalendarDayParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveCalendarDay>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveCalendarDay>>, TError> }
/** @summary Get Resolve Calendar Day */
export function useResolveCalendarDay<TData = Awaited<ReturnType<typeof resolveCalendarDay>>, TError = void>(
 params: ResolveCalendarDayParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveCalendarDay>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveCalendarDay>>, TError> } {

  const queryOptions = getResolveCalendarDayQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveCalendarDay>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type computeSettlementDateResponse200 = {
  data: SettlementDateResultDTO
  status: 200
}

export type computeSettlementDateResponse422 = {
  data: void
  status: 422
}

export type computeSettlementDateResponse503 = {
  data: void
  status: 503
}

export type computeSettlementDateResponseSuccess = (computeSettlementDateResponse200) & {
  headers: Headers;
};
export type computeSettlementDateResponseError = (computeSettlementDateResponse422 | computeSettlementDateResponse503) & {
  headers: Headers;
};

export type computeSettlementDateResponse = (computeSettlementDateResponseSuccess | computeSettlementDateResponseError)

export const getComputeSettlementDateUrl = (params: ComputeSettlementDateParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/calendars/settlement?${stringifiedParams}` : `/api/v1/calendars/settlement`
}

/**
 * @summary Get Compute Settlement Date
 */
export const computeSettlementDate = async (params: ComputeSettlementDateParams, options?: RequestInit): Promise<computeSettlementDateResponse> => {

  const res = await fetch(getComputeSettlementDateUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: computeSettlementDateResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as computeSettlementDateResponse
}





export const getComputeSettlementDateQueryKey = (params?: ComputeSettlementDateParams,) => {
    const queryKey = [
    `/api/v1/calendars/settlement`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof computeSettlementDate>>, void>;
    }


export const getComputeSettlementDateQueryOptions = <TData = Awaited<ReturnType<typeof computeSettlementDate>>, TError = void>(params: ComputeSettlementDateParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof computeSettlementDate>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getComputeSettlementDateQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof computeSettlementDate>>> = ({ signal }) => computeSettlementDate(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof computeSettlementDate>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof computeSettlementDate>>, TError> }
}

export type ComputeSettlementDateQueryResult = NonNullable<Awaited<ReturnType<typeof computeSettlementDate>>>
export type ComputeSettlementDateQueryError = void


/** @summary Get Compute Settlement Date */
export function useComputeSettlementDate<TData = Awaited<ReturnType<typeof computeSettlementDate>>, TError = void>(
 params: ComputeSettlementDateParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof computeSettlementDate>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof computeSettlementDate>>,
          TError,
          Awaited<ReturnType<typeof computeSettlementDate>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof computeSettlementDate>>, TError> }
/** @summary Get Compute Settlement Date */
export function useComputeSettlementDate<TData = Awaited<ReturnType<typeof computeSettlementDate>>, TError = void>(
 params: ComputeSettlementDateParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof computeSettlementDate>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof computeSettlementDate>>,
          TError,
          Awaited<ReturnType<typeof computeSettlementDate>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof computeSettlementDate>>, TError> }
/** @summary Get Compute Settlement Date */
export function useComputeSettlementDate<TData = Awaited<ReturnType<typeof computeSettlementDate>>, TError = void>(
 params: ComputeSettlementDateParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof computeSettlementDate>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof computeSettlementDate>>, TError> }
/** @summary Get Compute Settlement Date */
export function useComputeSettlementDate<TData = Awaited<ReturnType<typeof computeSettlementDate>>, TError = void>(
 params: ComputeSettlementDateParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof computeSettlementDate>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof computeSettlementDate>>, TError> } {

  const queryOptions = getComputeSettlementDateQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof computeSettlementDate>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type persistCalendarSnapshotResponse200 = {
  data: CalendarSnapshotRecordDTO
  status: 200
}

export type persistCalendarSnapshotResponse409 = {
  data: void
  status: 409
}

export type persistCalendarSnapshotResponse422 = {
  data: void
  status: 422
}

export type persistCalendarSnapshotResponse503 = {
  data: void
  status: 503
}

export type persistCalendarSnapshotResponseSuccess = (persistCalendarSnapshotResponse200) & {
  headers: Headers;
};
export type persistCalendarSnapshotResponseError = (persistCalendarSnapshotResponse409 | persistCalendarSnapshotResponse422 | persistCalendarSnapshotResponse503) & {
  headers: Headers;
};

export type persistCalendarSnapshotResponse = (persistCalendarSnapshotResponseSuccess | persistCalendarSnapshotResponseError)

export const getPersistCalendarSnapshotUrl = () => {




  return `/api/v1/calendars/snapshots`
}

/**
 * @summary Post Persist Calendar Snapshot
 */
export const persistCalendarSnapshot = async (calendarLayerInputDTO: CalendarLayerInputDTO, options?: RequestInit): Promise<persistCalendarSnapshotResponse> => {

  const res = await fetch(getPersistCalendarSnapshotUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(calendarLayerInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: persistCalendarSnapshotResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as persistCalendarSnapshotResponse
}





export const getPersistCalendarSnapshotMutationKey = () => ['persistCalendarSnapshot'] as const;

export const getPersistCalendarSnapshotMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof persistCalendarSnapshot>>, TError,PersistCalendarSnapshotMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof persistCalendarSnapshot>>, TError,PersistCalendarSnapshotMutationVariables, TContext> => {

const mutationKey = getPersistCalendarSnapshotMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof persistCalendarSnapshot>>, PersistCalendarSnapshotMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  persistCalendarSnapshot(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type PersistCalendarSnapshotMutationResult = NonNullable<Awaited<ReturnType<typeof persistCalendarSnapshot>>>
    export type PersistCalendarSnapshotMutationBody = CalendarLayerInputDTO
    export type PersistCalendarSnapshotMutationError = void
    export type PersistCalendarSnapshotMutationVariables = {data: CalendarLayerInputDTO}

    /** @summary Post Persist Calendar Snapshot */
export const usePersistCalendarSnapshot = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof persistCalendarSnapshot>>, TError,PersistCalendarSnapshotMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof persistCalendarSnapshot>>,
        TError,
        PersistCalendarSnapshotMutationVariables,
        TContext
      > => {
      return useMutation(getPersistCalendarSnapshotMutationOptions(options), queryClient);
    }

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
 * Evaluate the 7-dimension capability gate and persist an audit record fail-closed.
 *
 * Intentionally couples endpoint availability to audit persistence so compliance
 * verdicts are never returned without an auditable database record.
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

    /**
 * Evaluate the 7-dimension capability gate and persist an audit record fail-closed.
 *
 * Intentionally couples endpoint availability to audit persistence so compliance
 * verdicts are never returned without an auditable database record.
 * @summary Check Capabilities
 */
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







export type listConfigSchemasResponse200 = {
  data: ConfigSchemaListResponse
  status: 200
}

export type listConfigSchemasResponseSuccess = (listConfigSchemasResponse200) & {
  headers: Headers;
};
;

export type listConfigSchemasResponse = (listConfigSchemasResponseSuccess)

export const getListConfigSchemasUrl = () => {




  return `/api/v1/config-schemas`
}

/**
 * @summary Fetch Config Schemas
 */
export const listConfigSchemas = async ( options?: RequestInit): Promise<listConfigSchemasResponse> => {

  const res = await fetch(getListConfigSchemasUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listConfigSchemasResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listConfigSchemasResponse
}





export const getListConfigSchemasQueryKey = () => {
    const queryKey = [
    `/api/v1/config-schemas`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listConfigSchemas>>, unknown>;
    }


export const getListConfigSchemasQueryOptions = <TData = Awaited<ReturnType<typeof listConfigSchemas>>, TError = unknown>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listConfigSchemas>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListConfigSchemasQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listConfigSchemas>>> = ({ signal }) => listConfigSchemas({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listConfigSchemas>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listConfigSchemas>>, TError> }
}

export type ListConfigSchemasQueryResult = NonNullable<Awaited<ReturnType<typeof listConfigSchemas>>>
export type ListConfigSchemasQueryError = unknown


/** @summary Fetch Config Schemas */
export function useListConfigSchemas<TData = Awaited<ReturnType<typeof listConfigSchemas>>, TError = unknown>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listConfigSchemas>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listConfigSchemas>>,
          TError,
          Awaited<ReturnType<typeof listConfigSchemas>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listConfigSchemas>>, TError> }
/** @summary Fetch Config Schemas */
export function useListConfigSchemas<TData = Awaited<ReturnType<typeof listConfigSchemas>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listConfigSchemas>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listConfigSchemas>>,
          TError,
          Awaited<ReturnType<typeof listConfigSchemas>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listConfigSchemas>>, TError> }
/** @summary Fetch Config Schemas */
export function useListConfigSchemas<TData = Awaited<ReturnType<typeof listConfigSchemas>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listConfigSchemas>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listConfigSchemas>>, TError> }
/** @summary Fetch Config Schemas */
export function useListConfigSchemas<TData = Awaited<ReturnType<typeof listConfigSchemas>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listConfigSchemas>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listConfigSchemas>>, TError> } {

  const queryOptions = getListConfigSchemasQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listConfigSchemas>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type getConfigSchemaResponse200 = {
  data: ConfigSchemaDescriptor
  status: 200
}

export type getConfigSchemaResponse404 = {
  data: void
  status: 404
}

export type getConfigSchemaResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getConfigSchemaResponseSuccess = (getConfigSchemaResponse200) & {
  headers: Headers;
};
export type getConfigSchemaResponseError = (getConfigSchemaResponse404 | getConfigSchemaResponse422) & {
  headers: Headers;
};

export type getConfigSchemaResponse = (getConfigSchemaResponseSuccess | getConfigSchemaResponseError)

export const getGetConfigSchemaUrl = (schemaId: string,) => {




  return `/api/v1/config-schemas/${schemaId}`
}

/**
 * @summary Fetch Config Schema
 */
export const getConfigSchema = async (schemaId: string, options?: RequestInit): Promise<getConfigSchemaResponse> => {

  const res = await fetch(getGetConfigSchemaUrl(schemaId),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getConfigSchemaResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getConfigSchemaResponse
}





export const getGetConfigSchemaQueryKey = (schemaId: string,) => {
    const queryKey = [
    `/api/v1/config-schemas/${schemaId}`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getConfigSchema>>, void | HTTPValidationError>;
    }


export const getGetConfigSchemaQueryOptions = <TData = Awaited<ReturnType<typeof getConfigSchema>>, TError = void | HTTPValidationError>(schemaId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getConfigSchema>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetConfigSchemaQueryKey(schemaId);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getConfigSchema>>> = ({ signal }) => getConfigSchema(schemaId, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: schemaId !== null && schemaId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getConfigSchema>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getConfigSchema>>, TError> }
}

export type GetConfigSchemaQueryResult = NonNullable<Awaited<ReturnType<typeof getConfigSchema>>>
export type GetConfigSchemaQueryError = void | HTTPValidationError


/** @summary Fetch Config Schema */
export function useGetConfigSchema<TData = Awaited<ReturnType<typeof getConfigSchema>>, TError = void | HTTPValidationError>(
 schemaId: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getConfigSchema>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getConfigSchema>>,
          TError,
          Awaited<ReturnType<typeof getConfigSchema>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getConfigSchema>>, TError> }
/** @summary Fetch Config Schema */
export function useGetConfigSchema<TData = Awaited<ReturnType<typeof getConfigSchema>>, TError = void | HTTPValidationError>(
 schemaId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getConfigSchema>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getConfigSchema>>,
          TError,
          Awaited<ReturnType<typeof getConfigSchema>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getConfigSchema>>, TError> }
/** @summary Fetch Config Schema */
export function useGetConfigSchema<TData = Awaited<ReturnType<typeof getConfigSchema>>, TError = void | HTTPValidationError>(
 schemaId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getConfigSchema>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getConfigSchema>>, TError> }
/** @summary Fetch Config Schema */
export function useGetConfigSchema<TData = Awaited<ReturnType<typeof getConfigSchema>>, TError = void | HTTPValidationError>(
 schemaId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getConfigSchema>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getConfigSchema>>, TError> } {

  const queryOptions = getGetConfigSchemaQueryOptions(schemaId,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getConfigSchema>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listConfigTemplatesResponse200 = {
  data: ConfigTemplateListResponse
  status: 200
}

export type listConfigTemplatesResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listConfigTemplatesResponseSuccess = (listConfigTemplatesResponse200) & {
  headers: Headers;
};
export type listConfigTemplatesResponseError = (listConfigTemplatesResponse422) & {
  headers: Headers;
};

export type listConfigTemplatesResponse = (listConfigTemplatesResponseSuccess | listConfigTemplatesResponseError)

export const getListConfigTemplatesUrl = (params?: ListConfigTemplatesParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/config-templates?${stringifiedParams}` : `/api/v1/config-templates`
}

/**
 * @summary Fetch Config Templates
 */
export const listConfigTemplates = async (params?: ListConfigTemplatesParams, options?: RequestInit): Promise<listConfigTemplatesResponse> => {

  const res = await fetch(getListConfigTemplatesUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listConfigTemplatesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listConfigTemplatesResponse
}





export const getListConfigTemplatesQueryKey = (params?: ListConfigTemplatesParams,) => {
    const queryKey = [
    `/api/v1/config-templates`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listConfigTemplates>>, HTTPValidationError>;
    }


export const getListConfigTemplatesQueryOptions = <TData = Awaited<ReturnType<typeof listConfigTemplates>>, TError = HTTPValidationError>(params?: ListConfigTemplatesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listConfigTemplates>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListConfigTemplatesQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listConfigTemplates>>> = ({ signal }) => listConfigTemplates(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listConfigTemplates>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listConfigTemplates>>, TError> }
}

export type ListConfigTemplatesQueryResult = NonNullable<Awaited<ReturnType<typeof listConfigTemplates>>>
export type ListConfigTemplatesQueryError = HTTPValidationError


/** @summary Fetch Config Templates */
export function useListConfigTemplates<TData = Awaited<ReturnType<typeof listConfigTemplates>>, TError = HTTPValidationError>(
 params: undefined |  ListConfigTemplatesParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listConfigTemplates>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listConfigTemplates>>,
          TError,
          Awaited<ReturnType<typeof listConfigTemplates>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listConfigTemplates>>, TError> }
/** @summary Fetch Config Templates */
export function useListConfigTemplates<TData = Awaited<ReturnType<typeof listConfigTemplates>>, TError = HTTPValidationError>(
 params?: ListConfigTemplatesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listConfigTemplates>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listConfigTemplates>>,
          TError,
          Awaited<ReturnType<typeof listConfigTemplates>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listConfigTemplates>>, TError> }
/** @summary Fetch Config Templates */
export function useListConfigTemplates<TData = Awaited<ReturnType<typeof listConfigTemplates>>, TError = HTTPValidationError>(
 params?: ListConfigTemplatesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listConfigTemplates>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listConfigTemplates>>, TError> }
/** @summary Fetch Config Templates */
export function useListConfigTemplates<TData = Awaited<ReturnType<typeof listConfigTemplates>>, TError = HTTPValidationError>(
 params?: ListConfigTemplatesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listConfigTemplates>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listConfigTemplates>>, TError> } {

  const queryOptions = getListConfigTemplatesQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listConfigTemplates>>, TError> };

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







export type listExecutionModeAuditEventsResponse200 = {
  data: ModeAuditEventDTO[]
  status: 200
}

export type listExecutionModeAuditEventsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listExecutionModeAuditEventsResponse503 = {
  data: void
  status: 503
}

export type listExecutionModeAuditEventsResponseSuccess = (listExecutionModeAuditEventsResponse200) & {
  headers: Headers;
};
export type listExecutionModeAuditEventsResponseError = (listExecutionModeAuditEventsResponse422 | listExecutionModeAuditEventsResponse503) & {
  headers: Headers;
};

export type listExecutionModeAuditEventsResponse = (listExecutionModeAuditEventsResponseSuccess | listExecutionModeAuditEventsResponseError)

export const getListExecutionModeAuditEventsUrl = (params?: ListExecutionModeAuditEventsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/execution-modes/audit-events?${stringifiedParams}` : `/api/v1/execution-modes/audit-events`
}

/**
 * @summary Get Execution Mode Audit Events
 */
export const listExecutionModeAuditEvents = async (params?: ListExecutionModeAuditEventsParams, options?: RequestInit): Promise<listExecutionModeAuditEventsResponse> => {

  const res = await fetch(getListExecutionModeAuditEventsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listExecutionModeAuditEventsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listExecutionModeAuditEventsResponse
}





export const getListExecutionModeAuditEventsQueryKey = (params?: ListExecutionModeAuditEventsParams,) => {
    const queryKey = [
    `/api/v1/execution-modes/audit-events`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, HTTPValidationError | void>;
    }


export const getListExecutionModeAuditEventsQueryOptions = <TData = Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError = HTTPValidationError | void>(params?: ListExecutionModeAuditEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListExecutionModeAuditEventsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listExecutionModeAuditEvents>>> = ({ signal }) => listExecutionModeAuditEvents(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError> }
}

export type ListExecutionModeAuditEventsQueryResult = NonNullable<Awaited<ReturnType<typeof listExecutionModeAuditEvents>>>
export type ListExecutionModeAuditEventsQueryError = HTTPValidationError | void


/** @summary Get Execution Mode Audit Events */
export function useListExecutionModeAuditEvents<TData = Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError = HTTPValidationError | void>(
 params: undefined |  ListExecutionModeAuditEventsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listExecutionModeAuditEvents>>,
          TError,
          Awaited<ReturnType<typeof listExecutionModeAuditEvents>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError> }
/** @summary Get Execution Mode Audit Events */
export function useListExecutionModeAuditEvents<TData = Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError = HTTPValidationError | void>(
 params?: ListExecutionModeAuditEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listExecutionModeAuditEvents>>,
          TError,
          Awaited<ReturnType<typeof listExecutionModeAuditEvents>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError> }
/** @summary Get Execution Mode Audit Events */
export function useListExecutionModeAuditEvents<TData = Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError = HTTPValidationError | void>(
 params?: ListExecutionModeAuditEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError> }
/** @summary Get Execution Mode Audit Events */
export function useListExecutionModeAuditEvents<TData = Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError = HTTPValidationError | void>(
 params?: ListExecutionModeAuditEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError> } {

  const queryOptions = getListExecutionModeAuditEventsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listExecutionModeAuditEvents>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listStrategyExecutionConfigsResponse200 = {
  data: StrategyExecutionConfigDTO[]
  status: 200
}

export type listStrategyExecutionConfigsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listStrategyExecutionConfigsResponse503 = {
  data: void
  status: 503
}

export type listStrategyExecutionConfigsResponseSuccess = (listStrategyExecutionConfigsResponse200) & {
  headers: Headers;
};
export type listStrategyExecutionConfigsResponseError = (listStrategyExecutionConfigsResponse422 | listStrategyExecutionConfigsResponse503) & {
  headers: Headers;
};

export type listStrategyExecutionConfigsResponse = (listStrategyExecutionConfigsResponseSuccess | listStrategyExecutionConfigsResponseError)

export const getListStrategyExecutionConfigsUrl = (params?: ListStrategyExecutionConfigsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/execution-modes/configs?${stringifiedParams}` : `/api/v1/execution-modes/configs`
}

/**
 * @summary Get Strategy Execution Configs
 */
export const listStrategyExecutionConfigs = async (params?: ListStrategyExecutionConfigsParams, options?: RequestInit): Promise<listStrategyExecutionConfigsResponse> => {

  const res = await fetch(getListStrategyExecutionConfigsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listStrategyExecutionConfigsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listStrategyExecutionConfigsResponse
}





export const getListStrategyExecutionConfigsQueryKey = (params?: ListStrategyExecutionConfigsParams,) => {
    const queryKey = [
    `/api/v1/execution-modes/configs`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, HTTPValidationError | void>;
    }


export const getListStrategyExecutionConfigsQueryOptions = <TData = Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError = HTTPValidationError | void>(params?: ListStrategyExecutionConfigsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListStrategyExecutionConfigsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listStrategyExecutionConfigs>>> = ({ signal }) => listStrategyExecutionConfigs(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError> }
}

export type ListStrategyExecutionConfigsQueryResult = NonNullable<Awaited<ReturnType<typeof listStrategyExecutionConfigs>>>
export type ListStrategyExecutionConfigsQueryError = HTTPValidationError | void


/** @summary Get Strategy Execution Configs */
export function useListStrategyExecutionConfigs<TData = Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError = HTTPValidationError | void>(
 params: undefined |  ListStrategyExecutionConfigsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listStrategyExecutionConfigs>>,
          TError,
          Awaited<ReturnType<typeof listStrategyExecutionConfigs>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError> }
/** @summary Get Strategy Execution Configs */
export function useListStrategyExecutionConfigs<TData = Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError = HTTPValidationError | void>(
 params?: ListStrategyExecutionConfigsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listStrategyExecutionConfigs>>,
          TError,
          Awaited<ReturnType<typeof listStrategyExecutionConfigs>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError> }
/** @summary Get Strategy Execution Configs */
export function useListStrategyExecutionConfigs<TData = Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError = HTTPValidationError | void>(
 params?: ListStrategyExecutionConfigsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError> }
/** @summary Get Strategy Execution Configs */
export function useListStrategyExecutionConfigs<TData = Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError = HTTPValidationError | void>(
 params?: ListStrategyExecutionConfigsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError> } {

  const queryOptions = getListStrategyExecutionConfigsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listStrategyExecutionConfigs>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listExecutionModePoliciesResponse200 = {
  data: ModePolicyDTO[]
  status: 200
}

export type listExecutionModePoliciesResponseSuccess = (listExecutionModePoliciesResponse200) & {
  headers: Headers;
};
;

export type listExecutionModePoliciesResponse = (listExecutionModePoliciesResponseSuccess)

export const getListExecutionModePoliciesUrl = () => {




  return `/api/v1/execution-modes/policies`
}

/**
 * @summary Get Execution Mode Policies
 */
export const listExecutionModePolicies = async ( options?: RequestInit): Promise<listExecutionModePoliciesResponse> => {

  const res = await fetch(getListExecutionModePoliciesUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listExecutionModePoliciesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listExecutionModePoliciesResponse
}





export const getListExecutionModePoliciesQueryKey = () => {
    const queryKey = [
    `/api/v1/execution-modes/policies`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listExecutionModePolicies>>, unknown>;
    }


export const getListExecutionModePoliciesQueryOptions = <TData = Awaited<ReturnType<typeof listExecutionModePolicies>>, TError = unknown>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listExecutionModePolicies>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListExecutionModePoliciesQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listExecutionModePolicies>>> = ({ signal }) => listExecutionModePolicies({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listExecutionModePolicies>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listExecutionModePolicies>>, TError> }
}

export type ListExecutionModePoliciesQueryResult = NonNullable<Awaited<ReturnType<typeof listExecutionModePolicies>>>
export type ListExecutionModePoliciesQueryError = unknown


/** @summary Get Execution Mode Policies */
export function useListExecutionModePolicies<TData = Awaited<ReturnType<typeof listExecutionModePolicies>>, TError = unknown>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listExecutionModePolicies>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listExecutionModePolicies>>,
          TError,
          Awaited<ReturnType<typeof listExecutionModePolicies>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listExecutionModePolicies>>, TError> }
/** @summary Get Execution Mode Policies */
export function useListExecutionModePolicies<TData = Awaited<ReturnType<typeof listExecutionModePolicies>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listExecutionModePolicies>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listExecutionModePolicies>>,
          TError,
          Awaited<ReturnType<typeof listExecutionModePolicies>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listExecutionModePolicies>>, TError> }
/** @summary Get Execution Mode Policies */
export function useListExecutionModePolicies<TData = Awaited<ReturnType<typeof listExecutionModePolicies>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listExecutionModePolicies>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listExecutionModePolicies>>, TError> }
/** @summary Get Execution Mode Policies */
export function useListExecutionModePolicies<TData = Awaited<ReturnType<typeof listExecutionModePolicies>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listExecutionModePolicies>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listExecutionModePolicies>>, TError> } {

  const queryOptions = getListExecutionModePoliciesQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listExecutionModePolicies>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listWorkerQueueBudgetsResponse200 = {
  data: WorkerPoolBudgetDTO[]
  status: 200
}

export type listWorkerQueueBudgetsResponseSuccess = (listWorkerQueueBudgetsResponse200) & {
  headers: Headers;
};
;

export type listWorkerQueueBudgetsResponse = (listWorkerQueueBudgetsResponseSuccess)

export const getListWorkerQueueBudgetsUrl = () => {




  return `/api/v1/execution-modes/queues`
}

/**
 * @summary Get Worker Queue Budgets
 */
export const listWorkerQueueBudgets = async ( options?: RequestInit): Promise<listWorkerQueueBudgetsResponse> => {

  const res = await fetch(getListWorkerQueueBudgetsUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listWorkerQueueBudgetsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listWorkerQueueBudgetsResponse
}





export const getListWorkerQueueBudgetsQueryKey = () => {
    const queryKey = [
    `/api/v1/execution-modes/queues`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listWorkerQueueBudgets>>, unknown>;
    }


export const getListWorkerQueueBudgetsQueryOptions = <TData = Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError = unknown>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListWorkerQueueBudgetsQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listWorkerQueueBudgets>>> = ({ signal }) => listWorkerQueueBudgets({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError> }
}

export type ListWorkerQueueBudgetsQueryResult = NonNullable<Awaited<ReturnType<typeof listWorkerQueueBudgets>>>
export type ListWorkerQueueBudgetsQueryError = unknown


/** @summary Get Worker Queue Budgets */
export function useListWorkerQueueBudgets<TData = Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError = unknown>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listWorkerQueueBudgets>>,
          TError,
          Awaited<ReturnType<typeof listWorkerQueueBudgets>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError> }
/** @summary Get Worker Queue Budgets */
export function useListWorkerQueueBudgets<TData = Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listWorkerQueueBudgets>>,
          TError,
          Awaited<ReturnType<typeof listWorkerQueueBudgets>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError> }
/** @summary Get Worker Queue Budgets */
export function useListWorkerQueueBudgets<TData = Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError> }
/** @summary Get Worker Queue Budgets */
export function useListWorkerQueueBudgets<TData = Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError> } {

  const queryOptions = getListWorkerQueueBudgetsQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listWorkerQueueBudgets>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type getCapabilityHealthResponse200 = {
  data: LayeredHealthResponseDTO
  status: 200
}

export type getCapabilityHealthResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getCapabilityHealthResponseSuccess = (getCapabilityHealthResponse200) & {
  headers: Headers;
};
export type getCapabilityHealthResponseError = (getCapabilityHealthResponse422) & {
  headers: Headers;
};

export type getCapabilityHealthResponse = (getCapabilityHealthResponseSuccess | getCapabilityHealthResponseError)

export const getGetCapabilityHealthUrl = (params?: GetCapabilityHealthParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/health/capabilities?${stringifiedParams}` : `/api/v1/health/capabilities`
}

/**
 * @summary Get Capability Health
 */
export const getCapabilityHealth = async (params?: GetCapabilityHealthParams, options?: RequestInit): Promise<getCapabilityHealthResponse> => {

  const res = await fetch(getGetCapabilityHealthUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getCapabilityHealthResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getCapabilityHealthResponse
}





export const getGetCapabilityHealthQueryKey = (params?: GetCapabilityHealthParams,) => {
    const queryKey = [
    `/api/v1/health/capabilities`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getCapabilityHealth>>, HTTPValidationError>;
    }


export const getGetCapabilityHealthQueryOptions = <TData = Awaited<ReturnType<typeof getCapabilityHealth>>, TError = HTTPValidationError>(params?: GetCapabilityHealthParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getCapabilityHealth>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetCapabilityHealthQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getCapabilityHealth>>> = ({ signal }) => getCapabilityHealth(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getCapabilityHealth>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getCapabilityHealth>>, TError> }
}

export type GetCapabilityHealthQueryResult = NonNullable<Awaited<ReturnType<typeof getCapabilityHealth>>>
export type GetCapabilityHealthQueryError = HTTPValidationError


/** @summary Get Capability Health */
export function useGetCapabilityHealth<TData = Awaited<ReturnType<typeof getCapabilityHealth>>, TError = HTTPValidationError>(
 params: undefined |  GetCapabilityHealthParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getCapabilityHealth>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getCapabilityHealth>>,
          TError,
          Awaited<ReturnType<typeof getCapabilityHealth>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getCapabilityHealth>>, TError> }
/** @summary Get Capability Health */
export function useGetCapabilityHealth<TData = Awaited<ReturnType<typeof getCapabilityHealth>>, TError = HTTPValidationError>(
 params?: GetCapabilityHealthParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getCapabilityHealth>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getCapabilityHealth>>,
          TError,
          Awaited<ReturnType<typeof getCapabilityHealth>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getCapabilityHealth>>, TError> }
/** @summary Get Capability Health */
export function useGetCapabilityHealth<TData = Awaited<ReturnType<typeof getCapabilityHealth>>, TError = HTTPValidationError>(
 params?: GetCapabilityHealthParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getCapabilityHealth>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getCapabilityHealth>>, TError> }
/** @summary Get Capability Health */
export function useGetCapabilityHealth<TData = Awaited<ReturnType<typeof getCapabilityHealth>>, TError = HTTPValidationError>(
 params?: GetCapabilityHealthParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getCapabilityHealth>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getCapabilityHealth>>, TError> } {

  const queryOptions = getGetCapabilityHealthQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getCapabilityHealth>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type getWorkflowCheckpointResponse200 = {
  data: CheckpointDTO
  status: 200
}

export type getWorkflowCheckpointResponse404 = {
  data: void
  status: 404
}

export type getWorkflowCheckpointResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getWorkflowCheckpointResponse503 = {
  data: void
  status: 503
}

export type getWorkflowCheckpointResponseSuccess = (getWorkflowCheckpointResponse200) & {
  headers: Headers;
};
export type getWorkflowCheckpointResponseError = (getWorkflowCheckpointResponse404 | getWorkflowCheckpointResponse422 | getWorkflowCheckpointResponse503) & {
  headers: Headers;
};

export type getWorkflowCheckpointResponse = (getWorkflowCheckpointResponseSuccess | getWorkflowCheckpointResponseError)

export const getGetWorkflowCheckpointUrl = (workflowId: string,
    params?: GetWorkflowCheckpointParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/health/checkpoints/${workflowId}?${stringifiedParams}` : `/api/v1/health/checkpoints/${workflowId}`
}

/**
 * @summary Get Workflow Checkpoint
 */
export const getWorkflowCheckpoint = async (workflowId: string,
    params?: GetWorkflowCheckpointParams, options?: RequestInit): Promise<getWorkflowCheckpointResponse> => {

  const res = await fetch(getGetWorkflowCheckpointUrl(workflowId,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getWorkflowCheckpointResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getWorkflowCheckpointResponse
}





export const getGetWorkflowCheckpointQueryKey = (workflowId: string,
    params?: GetWorkflowCheckpointParams,) => {
    const queryKey = [
    `/api/v1/health/checkpoints/${workflowId}`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getWorkflowCheckpoint>>, void | HTTPValidationError>;
    }


export const getGetWorkflowCheckpointQueryOptions = <TData = Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError = void | HTTPValidationError>(workflowId: string,
    params?: GetWorkflowCheckpointParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetWorkflowCheckpointQueryKey(workflowId,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getWorkflowCheckpoint>>> = ({ signal }) => getWorkflowCheckpoint(workflowId,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: workflowId !== null && workflowId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError> }
}

export type GetWorkflowCheckpointQueryResult = NonNullable<Awaited<ReturnType<typeof getWorkflowCheckpoint>>>
export type GetWorkflowCheckpointQueryError = void | HTTPValidationError


/** @summary Get Workflow Checkpoint */
export function useGetWorkflowCheckpoint<TData = Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError = void | HTTPValidationError>(
 workflowId: string,
    params: undefined |  GetWorkflowCheckpointParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getWorkflowCheckpoint>>,
          TError,
          Awaited<ReturnType<typeof getWorkflowCheckpoint>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError> }
/** @summary Get Workflow Checkpoint */
export function useGetWorkflowCheckpoint<TData = Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError = void | HTTPValidationError>(
 workflowId: string,
    params?: GetWorkflowCheckpointParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getWorkflowCheckpoint>>,
          TError,
          Awaited<ReturnType<typeof getWorkflowCheckpoint>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError> }
/** @summary Get Workflow Checkpoint */
export function useGetWorkflowCheckpoint<TData = Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError = void | HTTPValidationError>(
 workflowId: string,
    params?: GetWorkflowCheckpointParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError> }
/** @summary Get Workflow Checkpoint */
export function useGetWorkflowCheckpoint<TData = Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError = void | HTTPValidationError>(
 workflowId: string,
    params?: GetWorkflowCheckpointParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError> } {

  const queryOptions = getGetWorkflowCheckpointQueryOptions(workflowId,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getWorkflowCheckpoint>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listUnresolvedFailuresResponse200 = {
  data: UnresolvedFailureDTO[]
  status: 200
}

export type listUnresolvedFailuresResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listUnresolvedFailuresResponse503 = {
  data: void
  status: 503
}

export type listUnresolvedFailuresResponseSuccess = (listUnresolvedFailuresResponse200) & {
  headers: Headers;
};
export type listUnresolvedFailuresResponseError = (listUnresolvedFailuresResponse422 | listUnresolvedFailuresResponse503) & {
  headers: Headers;
};

export type listUnresolvedFailuresResponse = (listUnresolvedFailuresResponseSuccess | listUnresolvedFailuresResponseError)

export const getListUnresolvedFailuresUrl = (params?: ListUnresolvedFailuresParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/health/failures?${stringifiedParams}` : `/api/v1/health/failures`
}

/**
 * @summary Get Unresolved Failures
 */
export const listUnresolvedFailures = async (params?: ListUnresolvedFailuresParams, options?: RequestInit): Promise<listUnresolvedFailuresResponse> => {

  const res = await fetch(getListUnresolvedFailuresUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listUnresolvedFailuresResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listUnresolvedFailuresResponse
}





export const getListUnresolvedFailuresQueryKey = (params?: ListUnresolvedFailuresParams,) => {
    const queryKey = [
    `/api/v1/health/failures`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listUnresolvedFailures>>, HTTPValidationError | void>;
    }


export const getListUnresolvedFailuresQueryOptions = <TData = Awaited<ReturnType<typeof listUnresolvedFailures>>, TError = HTTPValidationError | void>(params?: ListUnresolvedFailuresParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listUnresolvedFailures>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListUnresolvedFailuresQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listUnresolvedFailures>>> = ({ signal }) => listUnresolvedFailures(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listUnresolvedFailures>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listUnresolvedFailures>>, TError> }
}

export type ListUnresolvedFailuresQueryResult = NonNullable<Awaited<ReturnType<typeof listUnresolvedFailures>>>
export type ListUnresolvedFailuresQueryError = HTTPValidationError | void


/** @summary Get Unresolved Failures */
export function useListUnresolvedFailures<TData = Awaited<ReturnType<typeof listUnresolvedFailures>>, TError = HTTPValidationError | void>(
 params: undefined |  ListUnresolvedFailuresParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listUnresolvedFailures>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listUnresolvedFailures>>,
          TError,
          Awaited<ReturnType<typeof listUnresolvedFailures>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listUnresolvedFailures>>, TError> }
/** @summary Get Unresolved Failures */
export function useListUnresolvedFailures<TData = Awaited<ReturnType<typeof listUnresolvedFailures>>, TError = HTTPValidationError | void>(
 params?: ListUnresolvedFailuresParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listUnresolvedFailures>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listUnresolvedFailures>>,
          TError,
          Awaited<ReturnType<typeof listUnresolvedFailures>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listUnresolvedFailures>>, TError> }
/** @summary Get Unresolved Failures */
export function useListUnresolvedFailures<TData = Awaited<ReturnType<typeof listUnresolvedFailures>>, TError = HTTPValidationError | void>(
 params?: ListUnresolvedFailuresParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listUnresolvedFailures>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listUnresolvedFailures>>, TError> }
/** @summary Get Unresolved Failures */
export function useListUnresolvedFailures<TData = Awaited<ReturnType<typeof listUnresolvedFailures>>, TError = HTTPValidationError | void>(
 params?: ListUnresolvedFailuresParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listUnresolvedFailures>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listUnresolvedFailures>>, TError> } {

  const queryOptions = getListUnresolvedFailuresQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listUnresolvedFailures>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type getHoldingsCoverageResponse200 = {
  data: HoldingsCoverageResponse
  status: 200
}

export type getHoldingsCoverageResponse422 = {
  data: void
  status: 422
}

export type getHoldingsCoverageResponse503 = {
  data: void
  status: 503
}

export type getHoldingsCoverageResponseSuccess = (getHoldingsCoverageResponse200) & {
  headers: Headers;
};
export type getHoldingsCoverageResponseError = (getHoldingsCoverageResponse422 | getHoldingsCoverageResponse503) & {
  headers: Headers;
};

export type getHoldingsCoverageResponse = (getHoldingsCoverageResponseSuccess | getHoldingsCoverageResponseError)

export const getGetHoldingsCoverageUrl = (params?: GetHoldingsCoverageParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {
    const explodeParameters = ["instrument_ids"];

    if (Array.isArray(value) && explodeParameters.includes(key)) {
      value.forEach((v) => {
        normalizedParams.append(key, v === null ? 'null' : String(v));
      });
      return;
    }

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/holdings/coverage?${stringifiedParams}` : `/api/v1/holdings/coverage`
}

/**
 * @summary Get Holdings Coverage Route
 */
export const getHoldingsCoverage = async (params?: GetHoldingsCoverageParams, options?: RequestInit): Promise<getHoldingsCoverageResponse> => {

  const res = await fetch(getGetHoldingsCoverageUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getHoldingsCoverageResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getHoldingsCoverageResponse
}





export const getGetHoldingsCoverageQueryKey = (params?: GetHoldingsCoverageParams,) => {
    const queryKey = [
    `/api/v1/holdings/coverage`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getHoldingsCoverage>>, void>;
    }


export const getGetHoldingsCoverageQueryOptions = <TData = Awaited<ReturnType<typeof getHoldingsCoverage>>, TError = void>(params?: GetHoldingsCoverageParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getHoldingsCoverage>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetHoldingsCoverageQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getHoldingsCoverage>>> = ({ signal }) => getHoldingsCoverage(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getHoldingsCoverage>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getHoldingsCoverage>>, TError> }
}

export type GetHoldingsCoverageQueryResult = NonNullable<Awaited<ReturnType<typeof getHoldingsCoverage>>>
export type GetHoldingsCoverageQueryError = void


/** @summary Get Holdings Coverage Route */
export function useGetHoldingsCoverage<TData = Awaited<ReturnType<typeof getHoldingsCoverage>>, TError = void>(
 params: undefined |  GetHoldingsCoverageParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getHoldingsCoverage>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getHoldingsCoverage>>,
          TError,
          Awaited<ReturnType<typeof getHoldingsCoverage>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getHoldingsCoverage>>, TError> }
/** @summary Get Holdings Coverage Route */
export function useGetHoldingsCoverage<TData = Awaited<ReturnType<typeof getHoldingsCoverage>>, TError = void>(
 params?: GetHoldingsCoverageParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getHoldingsCoverage>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getHoldingsCoverage>>,
          TError,
          Awaited<ReturnType<typeof getHoldingsCoverage>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getHoldingsCoverage>>, TError> }
/** @summary Get Holdings Coverage Route */
export function useGetHoldingsCoverage<TData = Awaited<ReturnType<typeof getHoldingsCoverage>>, TError = void>(
 params?: GetHoldingsCoverageParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getHoldingsCoverage>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getHoldingsCoverage>>, TError> }
/** @summary Get Holdings Coverage Route */
export function useGetHoldingsCoverage<TData = Awaited<ReturnType<typeof getHoldingsCoverage>>, TError = void>(
 params?: GetHoldingsCoverageParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getHoldingsCoverage>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getHoldingsCoverage>>, TError> } {

  const queryOptions = getGetHoldingsCoverageQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getHoldingsCoverage>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type exportHoldingsParquetResponse200 = {
  data: ParquetExportResultDTO
  status: 200
}

export type exportHoldingsParquetResponse403 = {
  data: void
  status: 403
}

export type exportHoldingsParquetResponse422 = {
  data: void
  status: 422
}

export type exportHoldingsParquetResponse503 = {
  data: void
  status: 503
}

export type exportHoldingsParquetResponseSuccess = (exportHoldingsParquetResponse200) & {
  headers: Headers;
};
export type exportHoldingsParquetResponseError = (exportHoldingsParquetResponse403 | exportHoldingsParquetResponse422 | exportHoldingsParquetResponse503) & {
  headers: Headers;
};

export type exportHoldingsParquetResponse = (exportHoldingsParquetResponseSuccess | exportHoldingsParquetResponseError)

export const getExportHoldingsParquetUrl = () => {




  return `/api/v1/holdings/export-parquet`
}

/**
 * @summary Post Export Holdings Parquet
 */
export const exportHoldingsParquet = async (exportHoldingsParquetRequestDTO: ExportHoldingsParquetRequestDTO, options?: RequestInit): Promise<exportHoldingsParquetResponse> => {

  const res = await fetch(getExportHoldingsParquetUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(exportHoldingsParquetRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: exportHoldingsParquetResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as exportHoldingsParquetResponse
}





export const getExportHoldingsParquetMutationKey = () => ['exportHoldingsParquet'] as const;

export const getExportHoldingsParquetMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof exportHoldingsParquet>>, TError,ExportHoldingsParquetMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof exportHoldingsParquet>>, TError,ExportHoldingsParquetMutationVariables, TContext> => {

const mutationKey = getExportHoldingsParquetMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof exportHoldingsParquet>>, ExportHoldingsParquetMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  exportHoldingsParquet(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ExportHoldingsParquetMutationResult = NonNullable<Awaited<ReturnType<typeof exportHoldingsParquet>>>
    export type ExportHoldingsParquetMutationBody = ExportHoldingsParquetRequestDTO
    export type ExportHoldingsParquetMutationError = void
    export type ExportHoldingsParquetMutationVariables = {data: ExportHoldingsParquetRequestDTO}

    /** @summary Post Export Holdings Parquet */
export const useExportHoldingsParquet = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof exportHoldingsParquet>>, TError,ExportHoldingsParquetMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof exportHoldingsParquet>>,
        TError,
        ExportHoldingsParquetMutationVariables,
        TContext
      > => {
      return useMutation(getExportHoldingsParquetMutationOptions(options), queryClient);
    }

export type listHoldingsSnapshotsResponse200 = {
  data: HoldingsSnapshotView[]
  status: 200
}

export type listHoldingsSnapshotsResponse422 = {
  data: void
  status: 422
}

export type listHoldingsSnapshotsResponse503 = {
  data: void
  status: 503
}

export type listHoldingsSnapshotsResponseSuccess = (listHoldingsSnapshotsResponse200) & {
  headers: Headers;
};
export type listHoldingsSnapshotsResponseError = (listHoldingsSnapshotsResponse422 | listHoldingsSnapshotsResponse503) & {
  headers: Headers;
};

export type listHoldingsSnapshotsResponse = (listHoldingsSnapshotsResponseSuccess | listHoldingsSnapshotsResponseError)

export const getListHoldingsSnapshotsUrl = (params?: ListHoldingsSnapshotsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/holdings/snapshots?${stringifiedParams}` : `/api/v1/holdings/snapshots`
}

/**
 * @summary Get Holdings Snapshots
 */
export const listHoldingsSnapshots = async (params?: ListHoldingsSnapshotsParams, options?: RequestInit): Promise<listHoldingsSnapshotsResponse> => {

  const res = await fetch(getListHoldingsSnapshotsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listHoldingsSnapshotsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listHoldingsSnapshotsResponse
}





export const getListHoldingsSnapshotsQueryKey = (params?: ListHoldingsSnapshotsParams,) => {
    const queryKey = [
    `/api/v1/holdings/snapshots`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listHoldingsSnapshots>>, void>;
    }


export const getListHoldingsSnapshotsQueryOptions = <TData = Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError = void>(params?: ListHoldingsSnapshotsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListHoldingsSnapshotsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listHoldingsSnapshots>>> = ({ signal }) => listHoldingsSnapshots(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError> }
}

export type ListHoldingsSnapshotsQueryResult = NonNullable<Awaited<ReturnType<typeof listHoldingsSnapshots>>>
export type ListHoldingsSnapshotsQueryError = void


/** @summary Get Holdings Snapshots */
export function useListHoldingsSnapshots<TData = Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError = void>(
 params: undefined |  ListHoldingsSnapshotsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listHoldingsSnapshots>>,
          TError,
          Awaited<ReturnType<typeof listHoldingsSnapshots>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError> }
/** @summary Get Holdings Snapshots */
export function useListHoldingsSnapshots<TData = Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError = void>(
 params?: ListHoldingsSnapshotsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listHoldingsSnapshots>>,
          TError,
          Awaited<ReturnType<typeof listHoldingsSnapshots>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError> }
/** @summary Get Holdings Snapshots */
export function useListHoldingsSnapshots<TData = Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError = void>(
 params?: ListHoldingsSnapshotsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError> }
/** @summary Get Holdings Snapshots */
export function useListHoldingsSnapshots<TData = Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError = void>(
 params?: ListHoldingsSnapshotsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError> } {

  const queryOptions = getListHoldingsSnapshotsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHoldingsSnapshots>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type ingestHoldingsSnapshotResponse201 = {
  data: HoldingsSnapshotView
  status: 201
}

export type ingestHoldingsSnapshotResponse404 = {
  data: void
  status: 404
}

export type ingestHoldingsSnapshotResponse409 = {
  data: void
  status: 409
}

export type ingestHoldingsSnapshotResponse422 = {
  data: void
  status: 422
}

export type ingestHoldingsSnapshotResponse503 = {
  data: void
  status: 503
}

export type ingestHoldingsSnapshotResponseSuccess = (ingestHoldingsSnapshotResponse201) & {
  headers: Headers;
};
export type ingestHoldingsSnapshotResponseError = (ingestHoldingsSnapshotResponse404 | ingestHoldingsSnapshotResponse409 | ingestHoldingsSnapshotResponse422 | ingestHoldingsSnapshotResponse503) & {
  headers: Headers;
};

export type ingestHoldingsSnapshotResponse = (ingestHoldingsSnapshotResponseSuccess | ingestHoldingsSnapshotResponseError)

export const getIngestHoldingsSnapshotUrl = () => {




  return `/api/v1/holdings/snapshots`
}

/**
 * @summary Post Holdings Snapshot
 */
export const ingestHoldingsSnapshot = async (holdingsSnapshotCreate: HoldingsSnapshotCreate, options?: RequestInit): Promise<ingestHoldingsSnapshotResponse> => {

  const res = await fetch(getIngestHoldingsSnapshotUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(holdingsSnapshotCreate)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: ingestHoldingsSnapshotResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as ingestHoldingsSnapshotResponse
}





export const getIngestHoldingsSnapshotMutationKey = () => ['ingestHoldingsSnapshot'] as const;

export const getIngestHoldingsSnapshotMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof ingestHoldingsSnapshot>>, TError,IngestHoldingsSnapshotMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof ingestHoldingsSnapshot>>, TError,IngestHoldingsSnapshotMutationVariables, TContext> => {

const mutationKey = getIngestHoldingsSnapshotMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof ingestHoldingsSnapshot>>, IngestHoldingsSnapshotMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  ingestHoldingsSnapshot(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type IngestHoldingsSnapshotMutationResult = NonNullable<Awaited<ReturnType<typeof ingestHoldingsSnapshot>>>
    export type IngestHoldingsSnapshotMutationBody = HoldingsSnapshotCreate
    export type IngestHoldingsSnapshotMutationError = void
    export type IngestHoldingsSnapshotMutationVariables = {data: HoldingsSnapshotCreate}

    /** @summary Post Holdings Snapshot */
export const useIngestHoldingsSnapshot = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof ingestHoldingsSnapshot>>, TError,IngestHoldingsSnapshotMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof ingestHoldingsSnapshot>>,
        TError,
        IngestHoldingsSnapshotMutationVariables,
        TContext
      > => {
      return useMutation(getIngestHoldingsSnapshotMutationOptions(options), queryClient);
    }

export type resolveHoldingsLookThroughResponse200 = {
  data: LookThroughResponse
  status: 200
}

export type resolveHoldingsLookThroughResponse422 = {
  data: void
  status: 422
}

export type resolveHoldingsLookThroughResponse503 = {
  data: void
  status: 503
}

export type resolveHoldingsLookThroughResponseSuccess = (resolveHoldingsLookThroughResponse200) & {
  headers: Headers;
};
export type resolveHoldingsLookThroughResponseError = (resolveHoldingsLookThroughResponse422 | resolveHoldingsLookThroughResponse503) & {
  headers: Headers;
};

export type resolveHoldingsLookThroughResponse = (resolveHoldingsLookThroughResponseSuccess | resolveHoldingsLookThroughResponseError)

export const getResolveHoldingsLookThroughUrl = (instrumentId: string,
    params?: ResolveHoldingsLookThroughParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/holdings/${instrumentId}/look-through?${stringifiedParams}` : `/api/v1/holdings/${instrumentId}/look-through`
}

/**
 * @summary Get Holdings Look Through
 */
export const resolveHoldingsLookThrough = async (instrumentId: string,
    params?: ResolveHoldingsLookThroughParams, options?: RequestInit): Promise<resolveHoldingsLookThroughResponse> => {

  const res = await fetch(getResolveHoldingsLookThroughUrl(instrumentId,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: resolveHoldingsLookThroughResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as resolveHoldingsLookThroughResponse
}





export const getResolveHoldingsLookThroughQueryKey = (instrumentId: string,
    params?: ResolveHoldingsLookThroughParams,) => {
    const queryKey = [
    `/api/v1/holdings/${instrumentId}/look-through`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, void>;
    }


export const getResolveHoldingsLookThroughQueryOptions = <TData = Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError = void>(instrumentId: string,
    params?: ResolveHoldingsLookThroughParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getResolveHoldingsLookThroughQueryKey(instrumentId,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof resolveHoldingsLookThrough>>> = ({ signal }) => resolveHoldingsLookThrough(instrumentId,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: instrumentId !== null && instrumentId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError> }
}

export type ResolveHoldingsLookThroughQueryResult = NonNullable<Awaited<ReturnType<typeof resolveHoldingsLookThrough>>>
export type ResolveHoldingsLookThroughQueryError = void


/** @summary Get Holdings Look Through */
export function useResolveHoldingsLookThrough<TData = Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError = void>(
 instrumentId: string,
    params: undefined |  ResolveHoldingsLookThroughParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof resolveHoldingsLookThrough>>,
          TError,
          Awaited<ReturnType<typeof resolveHoldingsLookThrough>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError> }
/** @summary Get Holdings Look Through */
export function useResolveHoldingsLookThrough<TData = Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError = void>(
 instrumentId: string,
    params?: ResolveHoldingsLookThroughParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof resolveHoldingsLookThrough>>,
          TError,
          Awaited<ReturnType<typeof resolveHoldingsLookThrough>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError> }
/** @summary Get Holdings Look Through */
export function useResolveHoldingsLookThrough<TData = Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError = void>(
 instrumentId: string,
    params?: ResolveHoldingsLookThroughParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError> }
/** @summary Get Holdings Look Through */
export function useResolveHoldingsLookThrough<TData = Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError = void>(
 instrumentId: string,
    params?: ResolveHoldingsLookThroughParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError> } {

  const queryOptions = getResolveHoldingsLookThroughQueryOptions(instrumentId,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveHoldingsLookThrough>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listInstrumentsResponse200 = {
  data: InstrumentDTO[]
  status: 200
}

export type listInstrumentsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listInstrumentsResponse503 = {
  data: void
  status: 503
}

export type listInstrumentsResponseSuccess = (listInstrumentsResponse200) & {
  headers: Headers;
};
export type listInstrumentsResponseError = (listInstrumentsResponse422 | listInstrumentsResponse503) & {
  headers: Headers;
};

export type listInstrumentsResponse = (listInstrumentsResponseSuccess | listInstrumentsResponseError)

export const getListInstrumentsUrl = (params?: ListInstrumentsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/instruments?${stringifiedParams}` : `/api/v1/instruments`
}

/**
 * @summary Get Instruments
 */
export const listInstruments = async (params?: ListInstrumentsParams, options?: RequestInit): Promise<listInstrumentsResponse> => {

  const res = await fetch(getListInstrumentsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listInstrumentsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listInstrumentsResponse
}





export const getListInstrumentsQueryKey = (params?: ListInstrumentsParams,) => {
    const queryKey = [
    `/api/v1/instruments`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listInstruments>>, HTTPValidationError | void>;
    }


export const getListInstrumentsQueryOptions = <TData = Awaited<ReturnType<typeof listInstruments>>, TError = HTTPValidationError | void>(params?: ListInstrumentsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listInstruments>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListInstrumentsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listInstruments>>> = ({ signal }) => listInstruments(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listInstruments>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listInstruments>>, TError> }
}

export type ListInstrumentsQueryResult = NonNullable<Awaited<ReturnType<typeof listInstruments>>>
export type ListInstrumentsQueryError = HTTPValidationError | void


/** @summary Get Instruments */
export function useListInstruments<TData = Awaited<ReturnType<typeof listInstruments>>, TError = HTTPValidationError | void>(
 params: undefined |  ListInstrumentsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listInstruments>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listInstruments>>,
          TError,
          Awaited<ReturnType<typeof listInstruments>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listInstruments>>, TError> }
/** @summary Get Instruments */
export function useListInstruments<TData = Awaited<ReturnType<typeof listInstruments>>, TError = HTTPValidationError | void>(
 params?: ListInstrumentsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listInstruments>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listInstruments>>,
          TError,
          Awaited<ReturnType<typeof listInstruments>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listInstruments>>, TError> }
/** @summary Get Instruments */
export function useListInstruments<TData = Awaited<ReturnType<typeof listInstruments>>, TError = HTTPValidationError | void>(
 params?: ListInstrumentsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listInstruments>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listInstruments>>, TError> }
/** @summary Get Instruments */
export function useListInstruments<TData = Awaited<ReturnType<typeof listInstruments>>, TError = HTTPValidationError | void>(
 params?: ListInstrumentsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listInstruments>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listInstruments>>, TError> } {

  const queryOptions = getListInstrumentsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listInstruments>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type registerInstrumentResponse200 = {
  data: InstrumentDTO
  status: 200
}

export type registerInstrumentResponse409 = {
  data: void
  status: 409
}

export type registerInstrumentResponse422 = {
  data: void
  status: 422
}

export type registerInstrumentResponse503 = {
  data: void
  status: 503
}

export type registerInstrumentResponseSuccess = (registerInstrumentResponse200) & {
  headers: Headers;
};
export type registerInstrumentResponseError = (registerInstrumentResponse409 | registerInstrumentResponse422 | registerInstrumentResponse503) & {
  headers: Headers;
};

export type registerInstrumentResponse = (registerInstrumentResponseSuccess | registerInstrumentResponseError)

export const getRegisterInstrumentUrl = () => {




  return `/api/v1/instruments`
}

/**
 * @summary Post Register Instrument
 */
export const registerInstrument = async (instrumentInputDTO: InstrumentInputDTO, options?: RequestInit): Promise<registerInstrumentResponse> => {

  const res = await fetch(getRegisterInstrumentUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(instrumentInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: registerInstrumentResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as registerInstrumentResponse
}





export const getRegisterInstrumentMutationKey = () => ['registerInstrument'] as const;

export const getRegisterInstrumentMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof registerInstrument>>, TError,RegisterInstrumentMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof registerInstrument>>, TError,RegisterInstrumentMutationVariables, TContext> => {

const mutationKey = getRegisterInstrumentMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof registerInstrument>>, RegisterInstrumentMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  registerInstrument(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RegisterInstrumentMutationResult = NonNullable<Awaited<ReturnType<typeof registerInstrument>>>
    export type RegisterInstrumentMutationBody = InstrumentInputDTO
    export type RegisterInstrumentMutationError = void
    export type RegisterInstrumentMutationVariables = {data: InstrumentInputDTO}

    /** @summary Post Register Instrument */
export const useRegisterInstrument = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof registerInstrument>>, TError,RegisterInstrumentMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof registerInstrument>>,
        TError,
        RegisterInstrumentMutationVariables,
        TContext
      > => {
      return useMutation(getRegisterInstrumentMutationOptions(options), queryClient);
    }

export type resolveSymbolResponse200 = {
  data: SymbolMappingDTO
  status: 200
}

export type resolveSymbolResponse404 = {
  data: void
  status: 404
}

export type resolveSymbolResponse422 = {
  data: void
  status: 422
}

export type resolveSymbolResponse503 = {
  data: void
  status: 503
}

export type resolveSymbolResponseSuccess = (resolveSymbolResponse200) & {
  headers: Headers;
};
export type resolveSymbolResponseError = (resolveSymbolResponse404 | resolveSymbolResponse422 | resolveSymbolResponse503) & {
  headers: Headers;
};

export type resolveSymbolResponse = (resolveSymbolResponseSuccess | resolveSymbolResponseError)

export const getResolveSymbolUrl = (params: ResolveSymbolParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/instruments/resolve?${stringifiedParams}` : `/api/v1/instruments/resolve`
}

/**
 * @summary Get Resolve Symbol
 */
export const resolveSymbol = async (params: ResolveSymbolParams, options?: RequestInit): Promise<resolveSymbolResponse> => {

  const res = await fetch(getResolveSymbolUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: resolveSymbolResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as resolveSymbolResponse
}





export const getResolveSymbolQueryKey = (params?: ResolveSymbolParams,) => {
    const queryKey = [
    `/api/v1/instruments/resolve`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof resolveSymbol>>, void>;
    }


export const getResolveSymbolQueryOptions = <TData = Awaited<ReturnType<typeof resolveSymbol>>, TError = void>(params: ResolveSymbolParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveSymbol>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getResolveSymbolQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof resolveSymbol>>> = ({ signal }) => resolveSymbol(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof resolveSymbol>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveSymbol>>, TError> }
}

export type ResolveSymbolQueryResult = NonNullable<Awaited<ReturnType<typeof resolveSymbol>>>
export type ResolveSymbolQueryError = void


/** @summary Get Resolve Symbol */
export function useResolveSymbol<TData = Awaited<ReturnType<typeof resolveSymbol>>, TError = void>(
 params: ResolveSymbolParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveSymbol>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof resolveSymbol>>,
          TError,
          Awaited<ReturnType<typeof resolveSymbol>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveSymbol>>, TError> }
/** @summary Get Resolve Symbol */
export function useResolveSymbol<TData = Awaited<ReturnType<typeof resolveSymbol>>, TError = void>(
 params: ResolveSymbolParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveSymbol>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof resolveSymbol>>,
          TError,
          Awaited<ReturnType<typeof resolveSymbol>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveSymbol>>, TError> }
/** @summary Get Resolve Symbol */
export function useResolveSymbol<TData = Awaited<ReturnType<typeof resolveSymbol>>, TError = void>(
 params: ResolveSymbolParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveSymbol>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveSymbol>>, TError> }
/** @summary Get Resolve Symbol */
export function useResolveSymbol<TData = Awaited<ReturnType<typeof resolveSymbol>>, TError = void>(
 params: ResolveSymbolParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveSymbol>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveSymbol>>, TError> } {

  const queryOptions = getResolveSymbolQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveSymbol>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type getInstrumentResponse200 = {
  data: InstrumentDTO
  status: 200
}

export type getInstrumentResponse404 = {
  data: void
  status: 404
}

export type getInstrumentResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getInstrumentResponse503 = {
  data: void
  status: 503
}

export type getInstrumentResponseSuccess = (getInstrumentResponse200) & {
  headers: Headers;
};
export type getInstrumentResponseError = (getInstrumentResponse404 | getInstrumentResponse422 | getInstrumentResponse503) & {
  headers: Headers;
};

export type getInstrumentResponse = (getInstrumentResponseSuccess | getInstrumentResponseError)

export const getGetInstrumentUrl = (instrumentId: string,) => {




  return `/api/v1/instruments/${instrumentId}`
}

/**
 * @summary Get Instrument By Id
 */
export const getInstrument = async (instrumentId: string, options?: RequestInit): Promise<getInstrumentResponse> => {

  const res = await fetch(getGetInstrumentUrl(instrumentId),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getInstrumentResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getInstrumentResponse
}





export const getGetInstrumentQueryKey = (instrumentId: string,) => {
    const queryKey = [
    `/api/v1/instruments/${instrumentId}`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getInstrument>>, void | HTTPValidationError>;
    }


export const getGetInstrumentQueryOptions = <TData = Awaited<ReturnType<typeof getInstrument>>, TError = void | HTTPValidationError>(instrumentId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getInstrument>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetInstrumentQueryKey(instrumentId);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getInstrument>>> = ({ signal }) => getInstrument(instrumentId, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: instrumentId !== null && instrumentId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getInstrument>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getInstrument>>, TError> }
}

export type GetInstrumentQueryResult = NonNullable<Awaited<ReturnType<typeof getInstrument>>>
export type GetInstrumentQueryError = void | HTTPValidationError


/** @summary Get Instrument By Id */
export function useGetInstrument<TData = Awaited<ReturnType<typeof getInstrument>>, TError = void | HTTPValidationError>(
 instrumentId: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getInstrument>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getInstrument>>,
          TError,
          Awaited<ReturnType<typeof getInstrument>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getInstrument>>, TError> }
/** @summary Get Instrument By Id */
export function useGetInstrument<TData = Awaited<ReturnType<typeof getInstrument>>, TError = void | HTTPValidationError>(
 instrumentId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getInstrument>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getInstrument>>,
          TError,
          Awaited<ReturnType<typeof getInstrument>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getInstrument>>, TError> }
/** @summary Get Instrument By Id */
export function useGetInstrument<TData = Awaited<ReturnType<typeof getInstrument>>, TError = void | HTTPValidationError>(
 instrumentId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getInstrument>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getInstrument>>, TError> }
/** @summary Get Instrument By Id */
export function useGetInstrument<TData = Awaited<ReturnType<typeof getInstrument>>, TError = void | HTTPValidationError>(
 instrumentId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getInstrument>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getInstrument>>, TError> } {

  const queryOptions = getGetInstrumentQueryOptions(instrumentId,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getInstrument>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type resolveInstrumentDayResponse200 = {
  data: InstrumentDayContextDTO
  status: 200
}

export type resolveInstrumentDayResponse404 = {
  data: void
  status: 404
}

export type resolveInstrumentDayResponse422 = {
  data: void
  status: 422
}

export type resolveInstrumentDayResponse503 = {
  data: void
  status: 503
}

export type resolveInstrumentDayResponseSuccess = (resolveInstrumentDayResponse200) & {
  headers: Headers;
};
export type resolveInstrumentDayResponseError = (resolveInstrumentDayResponse404 | resolveInstrumentDayResponse422 | resolveInstrumentDayResponse503) & {
  headers: Headers;
};

export type resolveInstrumentDayResponse = (resolveInstrumentDayResponseSuccess | resolveInstrumentDayResponseError)

export const getResolveInstrumentDayUrl = (instrumentId: string,
    params: ResolveInstrumentDayParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/instruments/${instrumentId}/calendar-day?${stringifiedParams}` : `/api/v1/instruments/${instrumentId}/calendar-day`
}

/**
 * @summary Get Resolve Instrument Day
 */
export const resolveInstrumentDay = async (instrumentId: string,
    params: ResolveInstrumentDayParams, options?: RequestInit): Promise<resolveInstrumentDayResponse> => {

  const res = await fetch(getResolveInstrumentDayUrl(instrumentId,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: resolveInstrumentDayResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as resolveInstrumentDayResponse
}





export const getResolveInstrumentDayQueryKey = (instrumentId: string,
    params?: ResolveInstrumentDayParams,) => {
    const queryKey = [
    `/api/v1/instruments/${instrumentId}/calendar-day`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof resolveInstrumentDay>>, void>;
    }


export const getResolveInstrumentDayQueryOptions = <TData = Awaited<ReturnType<typeof resolveInstrumentDay>>, TError = void>(instrumentId: string,
    params: ResolveInstrumentDayParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveInstrumentDay>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getResolveInstrumentDayQueryKey(instrumentId,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof resolveInstrumentDay>>> = ({ signal }) => resolveInstrumentDay(instrumentId,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: instrumentId !== null && instrumentId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof resolveInstrumentDay>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveInstrumentDay>>, TError> }
}

export type ResolveInstrumentDayQueryResult = NonNullable<Awaited<ReturnType<typeof resolveInstrumentDay>>>
export type ResolveInstrumentDayQueryError = void


/** @summary Get Resolve Instrument Day */
export function useResolveInstrumentDay<TData = Awaited<ReturnType<typeof resolveInstrumentDay>>, TError = void>(
 instrumentId: string,
    params: ResolveInstrumentDayParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveInstrumentDay>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof resolveInstrumentDay>>,
          TError,
          Awaited<ReturnType<typeof resolveInstrumentDay>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveInstrumentDay>>, TError> }
/** @summary Get Resolve Instrument Day */
export function useResolveInstrumentDay<TData = Awaited<ReturnType<typeof resolveInstrumentDay>>, TError = void>(
 instrumentId: string,
    params: ResolveInstrumentDayParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveInstrumentDay>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof resolveInstrumentDay>>,
          TError,
          Awaited<ReturnType<typeof resolveInstrumentDay>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveInstrumentDay>>, TError> }
/** @summary Get Resolve Instrument Day */
export function useResolveInstrumentDay<TData = Awaited<ReturnType<typeof resolveInstrumentDay>>, TError = void>(
 instrumentId: string,
    params: ResolveInstrumentDayParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveInstrumentDay>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveInstrumentDay>>, TError> }
/** @summary Get Resolve Instrument Day */
export function useResolveInstrumentDay<TData = Awaited<ReturnType<typeof resolveInstrumentDay>>, TError = void>(
 instrumentId: string,
    params: ResolveInstrumentDayParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof resolveInstrumentDay>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveInstrumentDay>>, TError> } {

  const queryOptions = getResolveInstrumentDayQueryOptions(instrumentId,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof resolveInstrumentDay>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type bindInstrumentCalendarResponse200 = {
  data: CalendarBindingDTO
  status: 200
}

export type bindInstrumentCalendarResponse404 = {
  data: void
  status: 404
}

export type bindInstrumentCalendarResponse409 = {
  data: void
  status: 409
}

export type bindInstrumentCalendarResponse422 = {
  data: void
  status: 422
}

export type bindInstrumentCalendarResponse503 = {
  data: void
  status: 503
}

export type bindInstrumentCalendarResponseSuccess = (bindInstrumentCalendarResponse200) & {
  headers: Headers;
};
export type bindInstrumentCalendarResponseError = (bindInstrumentCalendarResponse404 | bindInstrumentCalendarResponse409 | bindInstrumentCalendarResponse422 | bindInstrumentCalendarResponse503) & {
  headers: Headers;
};

export type bindInstrumentCalendarResponse = (bindInstrumentCalendarResponseSuccess | bindInstrumentCalendarResponseError)

export const getBindInstrumentCalendarUrl = (instrumentId: string,) => {




  return `/api/v1/instruments/${instrumentId}/calendars`
}

/**
 * @summary Post Bind Instrument Calendar
 */
export const bindInstrumentCalendar = async (instrumentId: string,
    calendarBindingInputDTO: CalendarBindingInputDTO, options?: RequestInit): Promise<bindInstrumentCalendarResponse> => {

  const res = await fetch(getBindInstrumentCalendarUrl(instrumentId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(calendarBindingInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: bindInstrumentCalendarResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as bindInstrumentCalendarResponse
}





export const getBindInstrumentCalendarMutationKey = () => ['bindInstrumentCalendar'] as const;

export const getBindInstrumentCalendarMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof bindInstrumentCalendar>>, TError,BindInstrumentCalendarMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof bindInstrumentCalendar>>, TError,BindInstrumentCalendarMutationVariables, TContext> => {

const mutationKey = getBindInstrumentCalendarMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof bindInstrumentCalendar>>, BindInstrumentCalendarMutationVariables> = (props) => {
          const {instrumentId,data} = props ?? {};

          return  bindInstrumentCalendar(instrumentId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type BindInstrumentCalendarMutationResult = NonNullable<Awaited<ReturnType<typeof bindInstrumentCalendar>>>
    export type BindInstrumentCalendarMutationBody = CalendarBindingInputDTO
    export type BindInstrumentCalendarMutationError = void
    export type BindInstrumentCalendarMutationVariables = {instrumentId: string;data: CalendarBindingInputDTO}

    /** @summary Post Bind Instrument Calendar */
export const useBindInstrumentCalendar = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof bindInstrumentCalendar>>, TError,BindInstrumentCalendarMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof bindInstrumentCalendar>>,
        TError,
        BindInstrumentCalendarMutationVariables,
        TContext
      > => {
      return useMutation(getBindInstrumentCalendarMutationOptions(options), queryClient);
    }

export type registerSymbolMappingResponse200 = {
  data: SymbolMappingDTO
  status: 200
}

export type registerSymbolMappingResponse404 = {
  data: void
  status: 404
}

export type registerSymbolMappingResponse409 = {
  data: void
  status: 409
}

export type registerSymbolMappingResponse422 = {
  data: void
  status: 422
}

export type registerSymbolMappingResponse503 = {
  data: void
  status: 503
}

export type registerSymbolMappingResponseSuccess = (registerSymbolMappingResponse200) & {
  headers: Headers;
};
export type registerSymbolMappingResponseError = (registerSymbolMappingResponse404 | registerSymbolMappingResponse409 | registerSymbolMappingResponse422 | registerSymbolMappingResponse503) & {
  headers: Headers;
};

export type registerSymbolMappingResponse = (registerSymbolMappingResponseSuccess | registerSymbolMappingResponseError)

export const getRegisterSymbolMappingUrl = (instrumentId: string,) => {




  return `/api/v1/instruments/${instrumentId}/symbols`
}

/**
 * @summary Post Register Symbol Mapping
 */
export const registerSymbolMapping = async (instrumentId: string,
    symbolMappingInputDTO: SymbolMappingInputDTO, options?: RequestInit): Promise<registerSymbolMappingResponse> => {

  const res = await fetch(getRegisterSymbolMappingUrl(instrumentId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(symbolMappingInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: registerSymbolMappingResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as registerSymbolMappingResponse
}





export const getRegisterSymbolMappingMutationKey = () => ['registerSymbolMapping'] as const;

export const getRegisterSymbolMappingMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof registerSymbolMapping>>, TError,RegisterSymbolMappingMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof registerSymbolMapping>>, TError,RegisterSymbolMappingMutationVariables, TContext> => {

const mutationKey = getRegisterSymbolMappingMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof registerSymbolMapping>>, RegisterSymbolMappingMutationVariables> = (props) => {
          const {instrumentId,data} = props ?? {};

          return  registerSymbolMapping(instrumentId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RegisterSymbolMappingMutationResult = NonNullable<Awaited<ReturnType<typeof registerSymbolMapping>>>
    export type RegisterSymbolMappingMutationBody = SymbolMappingInputDTO
    export type RegisterSymbolMappingMutationError = void
    export type RegisterSymbolMappingMutationVariables = {instrumentId: string;data: SymbolMappingInputDTO}

    /** @summary Post Register Symbol Mapping */
export const useRegisterSymbolMapping = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof registerSymbolMapping>>, TError,RegisterSymbolMappingMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof registerSymbolMapping>>,
        TError,
        RegisterSymbolMappingMutationVariables,
        TContext
      > => {
      return useMutation(getRegisterSymbolMappingMutationOptions(options), queryClient);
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







export type exportMacroParquetResponse200 = {
  data: ParquetExportResultDTO
  status: 200
}

export type exportMacroParquetResponse403 = {
  data: void
  status: 403
}

export type exportMacroParquetResponse422 = {
  data: void
  status: 422
}

export type exportMacroParquetResponse503 = {
  data: void
  status: 503
}

export type exportMacroParquetResponseSuccess = (exportMacroParquetResponse200) & {
  headers: Headers;
};
export type exportMacroParquetResponseError = (exportMacroParquetResponse403 | exportMacroParquetResponse422 | exportMacroParquetResponse503) & {
  headers: Headers;
};

export type exportMacroParquetResponse = (exportMacroParquetResponseSuccess | exportMacroParquetResponseError)

export const getExportMacroParquetUrl = () => {




  return `/api/v1/macro/export-parquet`
}

/**
 * @summary Post Export Macro Parquet
 */
export const exportMacroParquet = async (exportMacroParquetRequestDTO: ExportMacroParquetRequestDTO, options?: RequestInit): Promise<exportMacroParquetResponse> => {

  const res = await fetch(getExportMacroParquetUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(exportMacroParquetRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: exportMacroParquetResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as exportMacroParquetResponse
}





export const getExportMacroParquetMutationKey = () => ['exportMacroParquet'] as const;

export const getExportMacroParquetMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof exportMacroParquet>>, TError,ExportMacroParquetMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof exportMacroParquet>>, TError,ExportMacroParquetMutationVariables, TContext> => {

const mutationKey = getExportMacroParquetMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof exportMacroParquet>>, ExportMacroParquetMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  exportMacroParquet(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ExportMacroParquetMutationResult = NonNullable<Awaited<ReturnType<typeof exportMacroParquet>>>
    export type ExportMacroParquetMutationBody = ExportMacroParquetRequestDTO
    export type ExportMacroParquetMutationError = void
    export type ExportMacroParquetMutationVariables = {data: ExportMacroParquetRequestDTO}

    /** @summary Post Export Macro Parquet */
export const useExportMacroParquet = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof exportMacroParquet>>, TError,ExportMacroParquetMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof exportMacroParquet>>,
        TError,
        ExportMacroParquetMutationVariables,
        TContext
      > => {
      return useMutation(getExportMacroParquetMutationOptions(options), queryClient);
    }

export type ingestMacroObservationResponse201 = {
  data: MacroVintageView
  status: 201
}

export type ingestMacroObservationResponse404 = {
  data: void
  status: 404
}

export type ingestMacroObservationResponse409 = {
  data: void
  status: 409
}

export type ingestMacroObservationResponse422 = {
  data: void
  status: 422
}

export type ingestMacroObservationResponse503 = {
  data: void
  status: 503
}

export type ingestMacroObservationResponseSuccess = (ingestMacroObservationResponse201) & {
  headers: Headers;
};
export type ingestMacroObservationResponseError = (ingestMacroObservationResponse404 | ingestMacroObservationResponse409 | ingestMacroObservationResponse422 | ingestMacroObservationResponse503) & {
  headers: Headers;
};

export type ingestMacroObservationResponse = (ingestMacroObservationResponseSuccess | ingestMacroObservationResponseError)

export const getIngestMacroObservationUrl = () => {




  return `/api/v1/macro/observations`
}

/**
 * @summary Post Macro Observation
 */
export const ingestMacroObservation = async (macroObservationCreate: MacroObservationCreate, options?: RequestInit): Promise<ingestMacroObservationResponse> => {

  const res = await fetch(getIngestMacroObservationUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(macroObservationCreate)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: ingestMacroObservationResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as ingestMacroObservationResponse
}





export const getIngestMacroObservationMutationKey = () => ['ingestMacroObservation'] as const;

export const getIngestMacroObservationMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof ingestMacroObservation>>, TError,IngestMacroObservationMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof ingestMacroObservation>>, TError,IngestMacroObservationMutationVariables, TContext> => {

const mutationKey = getIngestMacroObservationMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof ingestMacroObservation>>, IngestMacroObservationMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  ingestMacroObservation(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type IngestMacroObservationMutationResult = NonNullable<Awaited<ReturnType<typeof ingestMacroObservation>>>
    export type IngestMacroObservationMutationBody = MacroObservationCreate
    export type IngestMacroObservationMutationError = void
    export type IngestMacroObservationMutationVariables = {data: MacroObservationCreate}

    /** @summary Post Macro Observation */
export const useIngestMacroObservation = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof ingestMacroObservation>>, TError,IngestMacroObservationMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof ingestMacroObservation>>,
        TError,
        IngestMacroObservationMutationVariables,
        TContext
      > => {
      return useMutation(getIngestMacroObservationMutationOptions(options), queryClient);
    }

export type listMacroSeriesResponse200 = {
  data: MacroSeriesView[]
  status: 200
}

export type listMacroSeriesResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listMacroSeriesResponse503 = {
  data: void
  status: 503
}

export type listMacroSeriesResponseSuccess = (listMacroSeriesResponse200) & {
  headers: Headers;
};
export type listMacroSeriesResponseError = (listMacroSeriesResponse422 | listMacroSeriesResponse503) & {
  headers: Headers;
};

export type listMacroSeriesResponse = (listMacroSeriesResponseSuccess | listMacroSeriesResponseError)

export const getListMacroSeriesUrl = (params?: ListMacroSeriesParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/macro/series?${stringifiedParams}` : `/api/v1/macro/series`
}

/**
 * @summary Get Macro Series Route
 */
export const listMacroSeries = async (params?: ListMacroSeriesParams, options?: RequestInit): Promise<listMacroSeriesResponse> => {

  const res = await fetch(getListMacroSeriesUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listMacroSeriesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listMacroSeriesResponse
}





export const getListMacroSeriesQueryKey = (params?: ListMacroSeriesParams,) => {
    const queryKey = [
    `/api/v1/macro/series`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listMacroSeries>>, HTTPValidationError | void>;
    }


export const getListMacroSeriesQueryOptions = <TData = Awaited<ReturnType<typeof listMacroSeries>>, TError = HTTPValidationError | void>(params?: ListMacroSeriesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMacroSeries>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListMacroSeriesQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listMacroSeries>>> = ({ signal }) => listMacroSeries(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listMacroSeries>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMacroSeries>>, TError> }
}

export type ListMacroSeriesQueryResult = NonNullable<Awaited<ReturnType<typeof listMacroSeries>>>
export type ListMacroSeriesQueryError = HTTPValidationError | void


/** @summary Get Macro Series Route */
export function useListMacroSeries<TData = Awaited<ReturnType<typeof listMacroSeries>>, TError = HTTPValidationError | void>(
 params: undefined |  ListMacroSeriesParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMacroSeries>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listMacroSeries>>,
          TError,
          Awaited<ReturnType<typeof listMacroSeries>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMacroSeries>>, TError> }
/** @summary Get Macro Series Route */
export function useListMacroSeries<TData = Awaited<ReturnType<typeof listMacroSeries>>, TError = HTTPValidationError | void>(
 params?: ListMacroSeriesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMacroSeries>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listMacroSeries>>,
          TError,
          Awaited<ReturnType<typeof listMacroSeries>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMacroSeries>>, TError> }
/** @summary Get Macro Series Route */
export function useListMacroSeries<TData = Awaited<ReturnType<typeof listMacroSeries>>, TError = HTTPValidationError | void>(
 params?: ListMacroSeriesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMacroSeries>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMacroSeries>>, TError> }
/** @summary Get Macro Series Route */
export function useListMacroSeries<TData = Awaited<ReturnType<typeof listMacroSeries>>, TError = HTTPValidationError | void>(
 params?: ListMacroSeriesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMacroSeries>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMacroSeries>>, TError> } {

  const queryOptions = getListMacroSeriesQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMacroSeries>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type registerMacroSeriesResponse201 = {
  data: MacroSeriesView
  status: 201
}

export type registerMacroSeriesResponse404 = {
  data: void
  status: 404
}

export type registerMacroSeriesResponse409 = {
  data: void
  status: 409
}

export type registerMacroSeriesResponse422 = {
  data: void
  status: 422
}

export type registerMacroSeriesResponse503 = {
  data: void
  status: 503
}

export type registerMacroSeriesResponseSuccess = (registerMacroSeriesResponse201) & {
  headers: Headers;
};
export type registerMacroSeriesResponseError = (registerMacroSeriesResponse404 | registerMacroSeriesResponse409 | registerMacroSeriesResponse422 | registerMacroSeriesResponse503) & {
  headers: Headers;
};

export type registerMacroSeriesResponse = (registerMacroSeriesResponseSuccess | registerMacroSeriesResponseError)

export const getRegisterMacroSeriesUrl = () => {




  return `/api/v1/macro/series`
}

/**
 * @summary Post Macro Series
 */
export const registerMacroSeries = async (macroSeriesCreate: MacroSeriesCreate, options?: RequestInit): Promise<registerMacroSeriesResponse> => {

  const res = await fetch(getRegisterMacroSeriesUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(macroSeriesCreate)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: registerMacroSeriesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as registerMacroSeriesResponse
}





export const getRegisterMacroSeriesMutationKey = () => ['registerMacroSeries'] as const;

export const getRegisterMacroSeriesMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof registerMacroSeries>>, TError,RegisterMacroSeriesMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof registerMacroSeries>>, TError,RegisterMacroSeriesMutationVariables, TContext> => {

const mutationKey = getRegisterMacroSeriesMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof registerMacroSeries>>, RegisterMacroSeriesMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  registerMacroSeries(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RegisterMacroSeriesMutationResult = NonNullable<Awaited<ReturnType<typeof registerMacroSeries>>>
    export type RegisterMacroSeriesMutationBody = MacroSeriesCreate
    export type RegisterMacroSeriesMutationError = void
    export type RegisterMacroSeriesMutationVariables = {data: MacroSeriesCreate}

    /** @summary Post Macro Series */
export const useRegisterMacroSeries = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof registerMacroSeries>>, TError,RegisterMacroSeriesMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof registerMacroSeries>>,
        TError,
        RegisterMacroSeriesMutationVariables,
        TContext
      > => {
      return useMutation(getRegisterMacroSeriesMutationOptions(options), queryClient);
    }

export type getMacroVintagesResponse200 = {
  data: MacroVintageView[]
  status: 200
}

export type getMacroVintagesResponse404 = {
  data: void
  status: 404
}

export type getMacroVintagesResponse422 = {
  data: void
  status: 422
}

export type getMacroVintagesResponse503 = {
  data: void
  status: 503
}

export type getMacroVintagesResponseSuccess = (getMacroVintagesResponse200) & {
  headers: Headers;
};
export type getMacroVintagesResponseError = (getMacroVintagesResponse404 | getMacroVintagesResponse422 | getMacroVintagesResponse503) & {
  headers: Headers;
};

export type getMacroVintagesResponse = (getMacroVintagesResponseSuccess | getMacroVintagesResponseError)

export const getGetMacroVintagesUrl = (seriesId: string,
    params?: GetMacroVintagesParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/macro/series/${seriesId}/vintages?${stringifiedParams}` : `/api/v1/macro/series/${seriesId}/vintages`
}

/**
 * @summary Get Macro Vintages Route
 */
export const getMacroVintages = async (seriesId: string,
    params?: GetMacroVintagesParams, options?: RequestInit): Promise<getMacroVintagesResponse> => {

  const res = await fetch(getGetMacroVintagesUrl(seriesId,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getMacroVintagesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getMacroVintagesResponse
}





export const getGetMacroVintagesQueryKey = (seriesId: string,
    params?: GetMacroVintagesParams,) => {
    const queryKey = [
    `/api/v1/macro/series/${seriesId}/vintages`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getMacroVintages>>, void>;
    }


export const getGetMacroVintagesQueryOptions = <TData = Awaited<ReturnType<typeof getMacroVintages>>, TError = void>(seriesId: string,
    params?: GetMacroVintagesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getMacroVintages>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetMacroVintagesQueryKey(seriesId,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getMacroVintages>>> = ({ signal }) => getMacroVintages(seriesId,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: seriesId !== null && seriesId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getMacroVintages>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getMacroVintages>>, TError> }
}

export type GetMacroVintagesQueryResult = NonNullable<Awaited<ReturnType<typeof getMacroVintages>>>
export type GetMacroVintagesQueryError = void


/** @summary Get Macro Vintages Route */
export function useGetMacroVintages<TData = Awaited<ReturnType<typeof getMacroVintages>>, TError = void>(
 seriesId: string,
    params: undefined |  GetMacroVintagesParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getMacroVintages>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getMacroVintages>>,
          TError,
          Awaited<ReturnType<typeof getMacroVintages>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getMacroVintages>>, TError> }
/** @summary Get Macro Vintages Route */
export function useGetMacroVintages<TData = Awaited<ReturnType<typeof getMacroVintages>>, TError = void>(
 seriesId: string,
    params?: GetMacroVintagesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getMacroVintages>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getMacroVintages>>,
          TError,
          Awaited<ReturnType<typeof getMacroVintages>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getMacroVintages>>, TError> }
/** @summary Get Macro Vintages Route */
export function useGetMacroVintages<TData = Awaited<ReturnType<typeof getMacroVintages>>, TError = void>(
 seriesId: string,
    params?: GetMacroVintagesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getMacroVintages>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getMacroVintages>>, TError> }
/** @summary Get Macro Vintages Route */
export function useGetMacroVintages<TData = Awaited<ReturnType<typeof getMacroVintages>>, TError = void>(
 seriesId: string,
    params?: GetMacroVintagesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getMacroVintages>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getMacroVintages>>, TError> } {

  const queryOptions = getGetMacroVintagesQueryOptions(seriesId,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getMacroVintages>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type getYieldCurveResponse200 = {
  data: YieldCurveResponse
  status: 200
}

export type getYieldCurveResponse422 = {
  data: void
  status: 422
}

export type getYieldCurveResponse503 = {
  data: void
  status: 503
}

export type getYieldCurveResponseSuccess = (getYieldCurveResponse200) & {
  headers: Headers;
};
export type getYieldCurveResponseError = (getYieldCurveResponse422 | getYieldCurveResponse503) & {
  headers: Headers;
};

export type getYieldCurveResponse = (getYieldCurveResponseSuccess | getYieldCurveResponseError)

export const getGetYieldCurveUrl = (curveDate: string,
    params?: GetYieldCurveParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/macro/yield-curves/${curveDate}?${stringifiedParams}` : `/api/v1/macro/yield-curves/${curveDate}`
}

/**
 * @summary Get Yield Curve Route
 */
export const getYieldCurve = async (curveDate: string,
    params?: GetYieldCurveParams, options?: RequestInit): Promise<getYieldCurveResponse> => {

  const res = await fetch(getGetYieldCurveUrl(curveDate,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getYieldCurveResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getYieldCurveResponse
}





export const getGetYieldCurveQueryKey = (curveDate: string,
    params?: GetYieldCurveParams,) => {
    const queryKey = [
    `/api/v1/macro/yield-curves/${curveDate}`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getYieldCurve>>, void>;
    }


export const getGetYieldCurveQueryOptions = <TData = Awaited<ReturnType<typeof getYieldCurve>>, TError = void>(curveDate: string,
    params?: GetYieldCurveParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getYieldCurve>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetYieldCurveQueryKey(curveDate,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getYieldCurve>>> = ({ signal }) => getYieldCurve(curveDate,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: curveDate !== null && curveDate !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getYieldCurve>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getYieldCurve>>, TError> }
}

export type GetYieldCurveQueryResult = NonNullable<Awaited<ReturnType<typeof getYieldCurve>>>
export type GetYieldCurveQueryError = void


/** @summary Get Yield Curve Route */
export function useGetYieldCurve<TData = Awaited<ReturnType<typeof getYieldCurve>>, TError = void>(
 curveDate: string,
    params: undefined |  GetYieldCurveParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getYieldCurve>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getYieldCurve>>,
          TError,
          Awaited<ReturnType<typeof getYieldCurve>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getYieldCurve>>, TError> }
/** @summary Get Yield Curve Route */
export function useGetYieldCurve<TData = Awaited<ReturnType<typeof getYieldCurve>>, TError = void>(
 curveDate: string,
    params?: GetYieldCurveParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getYieldCurve>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getYieldCurve>>,
          TError,
          Awaited<ReturnType<typeof getYieldCurve>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getYieldCurve>>, TError> }
/** @summary Get Yield Curve Route */
export function useGetYieldCurve<TData = Awaited<ReturnType<typeof getYieldCurve>>, TError = void>(
 curveDate: string,
    params?: GetYieldCurveParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getYieldCurve>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getYieldCurve>>, TError> }
/** @summary Get Yield Curve Route */
export function useGetYieldCurve<TData = Awaited<ReturnType<typeof getYieldCurve>>, TError = void>(
 curveDate: string,
    params?: GetYieldCurveParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getYieldCurve>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getYieldCurve>>, TError> } {

  const queryOptions = getGetYieldCurveQueryOptions(curveDate,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getYieldCurve>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listMarketDataProvidersResponse200 = {
  data: MarketDataProviderDTO[]
  status: 200
}

export type listMarketDataProvidersResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listMarketDataProvidersResponse503 = {
  data: void
  status: 503
}

export type listMarketDataProvidersResponseSuccess = (listMarketDataProvidersResponse200) & {
  headers: Headers;
};
export type listMarketDataProvidersResponseError = (listMarketDataProvidersResponse422 | listMarketDataProvidersResponse503) & {
  headers: Headers;
};

export type listMarketDataProvidersResponse = (listMarketDataProvidersResponseSuccess | listMarketDataProvidersResponseError)

export const getListMarketDataProvidersUrl = (params?: ListMarketDataProvidersParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/market-data/providers?${stringifiedParams}` : `/api/v1/market-data/providers`
}

/**
 * @summary Get Market Data Providers
 */
export const listMarketDataProviders = async (params?: ListMarketDataProvidersParams, options?: RequestInit): Promise<listMarketDataProvidersResponse> => {

  const res = await fetch(getListMarketDataProvidersUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listMarketDataProvidersResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listMarketDataProvidersResponse
}





export const getListMarketDataProvidersQueryKey = (params?: ListMarketDataProvidersParams,) => {
    const queryKey = [
    `/api/v1/market-data/providers`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listMarketDataProviders>>, HTTPValidationError | void>;
    }


export const getListMarketDataProvidersQueryOptions = <TData = Awaited<ReturnType<typeof listMarketDataProviders>>, TError = HTTPValidationError | void>(params?: ListMarketDataProvidersParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMarketDataProviders>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListMarketDataProvidersQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listMarketDataProviders>>> = ({ signal }) => listMarketDataProviders(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listMarketDataProviders>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMarketDataProviders>>, TError> }
}

export type ListMarketDataProvidersQueryResult = NonNullable<Awaited<ReturnType<typeof listMarketDataProviders>>>
export type ListMarketDataProvidersQueryError = HTTPValidationError | void


/** @summary Get Market Data Providers */
export function useListMarketDataProviders<TData = Awaited<ReturnType<typeof listMarketDataProviders>>, TError = HTTPValidationError | void>(
 params: undefined |  ListMarketDataProvidersParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMarketDataProviders>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listMarketDataProviders>>,
          TError,
          Awaited<ReturnType<typeof listMarketDataProviders>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMarketDataProviders>>, TError> }
/** @summary Get Market Data Providers */
export function useListMarketDataProviders<TData = Awaited<ReturnType<typeof listMarketDataProviders>>, TError = HTTPValidationError | void>(
 params?: ListMarketDataProvidersParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMarketDataProviders>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listMarketDataProviders>>,
          TError,
          Awaited<ReturnType<typeof listMarketDataProviders>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMarketDataProviders>>, TError> }
/** @summary Get Market Data Providers */
export function useListMarketDataProviders<TData = Awaited<ReturnType<typeof listMarketDataProviders>>, TError = HTTPValidationError | void>(
 params?: ListMarketDataProvidersParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMarketDataProviders>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMarketDataProviders>>, TError> }
/** @summary Get Market Data Providers */
export function useListMarketDataProviders<TData = Awaited<ReturnType<typeof listMarketDataProviders>>, TError = HTTPValidationError | void>(
 params?: ListMarketDataProvidersParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMarketDataProviders>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMarketDataProviders>>, TError> } {

  const queryOptions = getListMarketDataProvidersQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMarketDataProviders>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type registerMarketDataProviderResponse200 = {
  data: MarketDataProviderDTO
  status: 200
}

export type registerMarketDataProviderResponse409 = {
  data: void
  status: 409
}

export type registerMarketDataProviderResponse422 = {
  data: void
  status: 422
}

export type registerMarketDataProviderResponse503 = {
  data: void
  status: 503
}

export type registerMarketDataProviderResponseSuccess = (registerMarketDataProviderResponse200) & {
  headers: Headers;
};
export type registerMarketDataProviderResponseError = (registerMarketDataProviderResponse409 | registerMarketDataProviderResponse422 | registerMarketDataProviderResponse503) & {
  headers: Headers;
};

export type registerMarketDataProviderResponse = (registerMarketDataProviderResponseSuccess | registerMarketDataProviderResponseError)

export const getRegisterMarketDataProviderUrl = () => {




  return `/api/v1/market-data/providers`
}

/**
 * @summary Post Register Market Data Provider
 */
export const registerMarketDataProvider = async (marketDataProviderInputDTO: MarketDataProviderInputDTO, options?: RequestInit): Promise<registerMarketDataProviderResponse> => {

  const res = await fetch(getRegisterMarketDataProviderUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(marketDataProviderInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: registerMarketDataProviderResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as registerMarketDataProviderResponse
}





export const getRegisterMarketDataProviderMutationKey = () => ['registerMarketDataProvider'] as const;

export const getRegisterMarketDataProviderMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof registerMarketDataProvider>>, TError,RegisterMarketDataProviderMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof registerMarketDataProvider>>, TError,RegisterMarketDataProviderMutationVariables, TContext> => {

const mutationKey = getRegisterMarketDataProviderMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof registerMarketDataProvider>>, RegisterMarketDataProviderMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  registerMarketDataProvider(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RegisterMarketDataProviderMutationResult = NonNullable<Awaited<ReturnType<typeof registerMarketDataProvider>>>
    export type RegisterMarketDataProviderMutationBody = MarketDataProviderInputDTO
    export type RegisterMarketDataProviderMutationError = void
    export type RegisterMarketDataProviderMutationVariables = {data: MarketDataProviderInputDTO}

    /** @summary Post Register Market Data Provider */
export const useRegisterMarketDataProvider = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof registerMarketDataProvider>>, TError,RegisterMarketDataProviderMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof registerMarketDataProvider>>,
        TError,
        RegisterMarketDataProviderMutationVariables,
        TContext
      > => {
      return useMutation(getRegisterMarketDataProviderMutationOptions(options), queryClient);
    }

export type getAlertPolicyResponse200 = {
  data: AlertPolicyDTO
  status: 200
}

export type getAlertPolicyResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getAlertPolicyResponse503 = {
  data: void
  status: 503
}

export type getAlertPolicyResponseSuccess = (getAlertPolicyResponse200) & {
  headers: Headers;
};
export type getAlertPolicyResponseError = (getAlertPolicyResponse422 | getAlertPolicyResponse503) & {
  headers: Headers;
};

export type getAlertPolicyResponse = (getAlertPolicyResponseSuccess | getAlertPolicyResponseError)

export const getGetAlertPolicyUrl = (params?: GetAlertPolicyParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/operations/alert-policy?${stringifiedParams}` : `/api/v1/operations/alert-policy`
}

/**
 * @summary Fetch Alert Policy
 */
export const getAlertPolicy = async (params?: GetAlertPolicyParams, options?: RequestInit): Promise<getAlertPolicyResponse> => {

  const res = await fetch(getGetAlertPolicyUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getAlertPolicyResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getAlertPolicyResponse
}





export const getGetAlertPolicyQueryKey = (params?: GetAlertPolicyParams,) => {
    const queryKey = [
    `/api/v1/operations/alert-policy`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getAlertPolicy>>, HTTPValidationError | void>;
    }


export const getGetAlertPolicyQueryOptions = <TData = Awaited<ReturnType<typeof getAlertPolicy>>, TError = HTTPValidationError | void>(params?: GetAlertPolicyParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAlertPolicy>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetAlertPolicyQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getAlertPolicy>>> = ({ signal }) => getAlertPolicy(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getAlertPolicy>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAlertPolicy>>, TError> }
}

export type GetAlertPolicyQueryResult = NonNullable<Awaited<ReturnType<typeof getAlertPolicy>>>
export type GetAlertPolicyQueryError = HTTPValidationError | void


/** @summary Fetch Alert Policy */
export function useGetAlertPolicy<TData = Awaited<ReturnType<typeof getAlertPolicy>>, TError = HTTPValidationError | void>(
 params: undefined |  GetAlertPolicyParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAlertPolicy>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getAlertPolicy>>,
          TError,
          Awaited<ReturnType<typeof getAlertPolicy>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAlertPolicy>>, TError> }
/** @summary Fetch Alert Policy */
export function useGetAlertPolicy<TData = Awaited<ReturnType<typeof getAlertPolicy>>, TError = HTTPValidationError | void>(
 params?: GetAlertPolicyParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAlertPolicy>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getAlertPolicy>>,
          TError,
          Awaited<ReturnType<typeof getAlertPolicy>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAlertPolicy>>, TError> }
/** @summary Fetch Alert Policy */
export function useGetAlertPolicy<TData = Awaited<ReturnType<typeof getAlertPolicy>>, TError = HTTPValidationError | void>(
 params?: GetAlertPolicyParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAlertPolicy>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAlertPolicy>>, TError> }
/** @summary Fetch Alert Policy */
export function useGetAlertPolicy<TData = Awaited<ReturnType<typeof getAlertPolicy>>, TError = HTTPValidationError | void>(
 params?: GetAlertPolicyParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getAlertPolicy>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAlertPolicy>>, TError> } {

  const queryOptions = getGetAlertPolicyQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getAlertPolicy>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type upsertAlertPolicyResponse200 = {
  data: AlertPolicyDTO
  status: 200
}

export type upsertAlertPolicyResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type upsertAlertPolicyResponse503 = {
  data: void
  status: 503
}

export type upsertAlertPolicyResponseSuccess = (upsertAlertPolicyResponse200) & {
  headers: Headers;
};
export type upsertAlertPolicyResponseError = (upsertAlertPolicyResponse422 | upsertAlertPolicyResponse503) & {
  headers: Headers;
};

export type upsertAlertPolicyResponse = (upsertAlertPolicyResponseSuccess | upsertAlertPolicyResponseError)

export const getUpsertAlertPolicyUrl = () => {




  return `/api/v1/operations/alert-policy`
}

/**
 * @summary Put Alert Policy
 */
export const upsertAlertPolicy = async (alertPolicyInputDTO: AlertPolicyInputDTO, options?: RequestInit): Promise<upsertAlertPolicyResponse> => {

  const res = await fetch(getUpsertAlertPolicyUrl(),
  {
    ...options,
    method: 'PUT',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(alertPolicyInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: upsertAlertPolicyResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as upsertAlertPolicyResponse
}





export const getUpsertAlertPolicyMutationKey = () => ['upsertAlertPolicy'] as const;

export const getUpsertAlertPolicyMutationOptions = <TError = HTTPValidationError | void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof upsertAlertPolicy>>, TError,UpsertAlertPolicyMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof upsertAlertPolicy>>, TError,UpsertAlertPolicyMutationVariables, TContext> => {

const mutationKey = getUpsertAlertPolicyMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof upsertAlertPolicy>>, UpsertAlertPolicyMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  upsertAlertPolicy(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type UpsertAlertPolicyMutationResult = NonNullable<Awaited<ReturnType<typeof upsertAlertPolicy>>>
    export type UpsertAlertPolicyMutationBody = AlertPolicyInputDTO
    export type UpsertAlertPolicyMutationError = HTTPValidationError | void
    export type UpsertAlertPolicyMutationVariables = {data: AlertPolicyInputDTO}

    /** @summary Put Alert Policy */
export const useUpsertAlertPolicy = <TError = HTTPValidationError | void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof upsertAlertPolicy>>, TError,UpsertAlertPolicyMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof upsertAlertPolicy>>,
        TError,
        UpsertAlertPolicyMutationVariables,
        TContext
      > => {
      return useMutation(getUpsertAlertPolicyMutationOptions(options), queryClient);
    }

export type getLocalDiagnosticsResponse200 = {
  data: LocalDiagnosticsDTO
  status: 200
}

export type getLocalDiagnosticsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getLocalDiagnosticsResponse503 = {
  data: void
  status: 503
}

export type getLocalDiagnosticsResponseSuccess = (getLocalDiagnosticsResponse200) & {
  headers: Headers;
};
export type getLocalDiagnosticsResponseError = (getLocalDiagnosticsResponse422 | getLocalDiagnosticsResponse503) & {
  headers: Headers;
};

export type getLocalDiagnosticsResponse = (getLocalDiagnosticsResponseSuccess | getLocalDiagnosticsResponseError)

export const getGetLocalDiagnosticsUrl = (params?: GetLocalDiagnosticsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/operations/diagnostics?${stringifiedParams}` : `/api/v1/operations/diagnostics`
}

/**
 * @summary Get Local Diagnostics
 */
export const getLocalDiagnostics = async (params?: GetLocalDiagnosticsParams, options?: RequestInit): Promise<getLocalDiagnosticsResponse> => {

  const res = await fetch(getGetLocalDiagnosticsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getLocalDiagnosticsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getLocalDiagnosticsResponse
}





export const getGetLocalDiagnosticsQueryKey = (params?: GetLocalDiagnosticsParams,) => {
    const queryKey = [
    `/api/v1/operations/diagnostics`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getLocalDiagnostics>>, HTTPValidationError | void>;
    }


export const getGetLocalDiagnosticsQueryOptions = <TData = Awaited<ReturnType<typeof getLocalDiagnostics>>, TError = HTTPValidationError | void>(params?: GetLocalDiagnosticsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getLocalDiagnostics>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetLocalDiagnosticsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getLocalDiagnostics>>> = ({ signal }) => getLocalDiagnostics(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getLocalDiagnostics>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getLocalDiagnostics>>, TError> }
}

export type GetLocalDiagnosticsQueryResult = NonNullable<Awaited<ReturnType<typeof getLocalDiagnostics>>>
export type GetLocalDiagnosticsQueryError = HTTPValidationError | void


/** @summary Get Local Diagnostics */
export function useGetLocalDiagnostics<TData = Awaited<ReturnType<typeof getLocalDiagnostics>>, TError = HTTPValidationError | void>(
 params: undefined |  GetLocalDiagnosticsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getLocalDiagnostics>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getLocalDiagnostics>>,
          TError,
          Awaited<ReturnType<typeof getLocalDiagnostics>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getLocalDiagnostics>>, TError> }
/** @summary Get Local Diagnostics */
export function useGetLocalDiagnostics<TData = Awaited<ReturnType<typeof getLocalDiagnostics>>, TError = HTTPValidationError | void>(
 params?: GetLocalDiagnosticsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getLocalDiagnostics>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getLocalDiagnostics>>,
          TError,
          Awaited<ReturnType<typeof getLocalDiagnostics>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getLocalDiagnostics>>, TError> }
/** @summary Get Local Diagnostics */
export function useGetLocalDiagnostics<TData = Awaited<ReturnType<typeof getLocalDiagnostics>>, TError = HTTPValidationError | void>(
 params?: GetLocalDiagnosticsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getLocalDiagnostics>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getLocalDiagnostics>>, TError> }
/** @summary Get Local Diagnostics */
export function useGetLocalDiagnostics<TData = Awaited<ReturnType<typeof getLocalDiagnostics>>, TError = HTTPValidationError | void>(
 params?: GetLocalDiagnosticsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getLocalDiagnostics>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getLocalDiagnostics>>, TError> } {

  const queryOptions = getGetLocalDiagnosticsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getLocalDiagnostics>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type getHealthDigestResponse200 = {
  data: HealthDigestDTO
  status: 200
}

export type getHealthDigestResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getHealthDigestResponse503 = {
  data: void
  status: 503
}

export type getHealthDigestResponseSuccess = (getHealthDigestResponse200) & {
  headers: Headers;
};
export type getHealthDigestResponseError = (getHealthDigestResponse422 | getHealthDigestResponse503) & {
  headers: Headers;
};

export type getHealthDigestResponse = (getHealthDigestResponseSuccess | getHealthDigestResponseError)

export const getGetHealthDigestUrl = (params?: GetHealthDigestParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/operations/digest?${stringifiedParams}` : `/api/v1/operations/digest`
}

/**
 * @summary Fetch Health Digest
 */
export const getHealthDigest = async (params?: GetHealthDigestParams, options?: RequestInit): Promise<getHealthDigestResponse> => {

  const res = await fetch(getGetHealthDigestUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getHealthDigestResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getHealthDigestResponse
}





export const getGetHealthDigestQueryKey = (params?: GetHealthDigestParams,) => {
    const queryKey = [
    `/api/v1/operations/digest`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getHealthDigest>>, HTTPValidationError | void>;
    }


export const getGetHealthDigestQueryOptions = <TData = Awaited<ReturnType<typeof getHealthDigest>>, TError = HTTPValidationError | void>(params?: GetHealthDigestParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getHealthDigest>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetHealthDigestQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getHealthDigest>>> = ({ signal }) => getHealthDigest(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getHealthDigest>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getHealthDigest>>, TError> }
}

export type GetHealthDigestQueryResult = NonNullable<Awaited<ReturnType<typeof getHealthDigest>>>
export type GetHealthDigestQueryError = HTTPValidationError | void


/** @summary Fetch Health Digest */
export function useGetHealthDigest<TData = Awaited<ReturnType<typeof getHealthDigest>>, TError = HTTPValidationError | void>(
 params: undefined |  GetHealthDigestParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getHealthDigest>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getHealthDigest>>,
          TError,
          Awaited<ReturnType<typeof getHealthDigest>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getHealthDigest>>, TError> }
/** @summary Fetch Health Digest */
export function useGetHealthDigest<TData = Awaited<ReturnType<typeof getHealthDigest>>, TError = HTTPValidationError | void>(
 params?: GetHealthDigestParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getHealthDigest>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getHealthDigest>>,
          TError,
          Awaited<ReturnType<typeof getHealthDigest>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getHealthDigest>>, TError> }
/** @summary Fetch Health Digest */
export function useGetHealthDigest<TData = Awaited<ReturnType<typeof getHealthDigest>>, TError = HTTPValidationError | void>(
 params?: GetHealthDigestParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getHealthDigest>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getHealthDigest>>, TError> }
/** @summary Fetch Health Digest */
export function useGetHealthDigest<TData = Awaited<ReturnType<typeof getHealthDigest>>, TError = HTTPValidationError | void>(
 params?: GetHealthDigestParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getHealthDigest>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getHealthDigest>>, TError> } {

  const queryOptions = getGetHealthDigestQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getHealthDigest>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listHeartbeatsResponse200 = {
  data: HeartbeatStatusDTO[]
  status: 200
}

export type listHeartbeatsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listHeartbeatsResponse503 = {
  data: void
  status: 503
}

export type listHeartbeatsResponseSuccess = (listHeartbeatsResponse200) & {
  headers: Headers;
};
export type listHeartbeatsResponseError = (listHeartbeatsResponse422 | listHeartbeatsResponse503) & {
  headers: Headers;
};

export type listHeartbeatsResponse = (listHeartbeatsResponseSuccess | listHeartbeatsResponseError)

export const getListHeartbeatsUrl = (params?: ListHeartbeatsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/operations/heartbeats?${stringifiedParams}` : `/api/v1/operations/heartbeats`
}

/**
 * @summary Get Heartbeats
 */
export const listHeartbeats = async (params?: ListHeartbeatsParams, options?: RequestInit): Promise<listHeartbeatsResponse> => {

  const res = await fetch(getListHeartbeatsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listHeartbeatsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listHeartbeatsResponse
}





export const getListHeartbeatsQueryKey = (params?: ListHeartbeatsParams,) => {
    const queryKey = [
    `/api/v1/operations/heartbeats`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listHeartbeats>>, HTTPValidationError | void>;
    }


export const getListHeartbeatsQueryOptions = <TData = Awaited<ReturnType<typeof listHeartbeats>>, TError = HTTPValidationError | void>(params?: ListHeartbeatsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHeartbeats>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListHeartbeatsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listHeartbeats>>> = ({ signal }) => listHeartbeats(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listHeartbeats>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHeartbeats>>, TError> }
}

export type ListHeartbeatsQueryResult = NonNullable<Awaited<ReturnType<typeof listHeartbeats>>>
export type ListHeartbeatsQueryError = HTTPValidationError | void


/** @summary Get Heartbeats */
export function useListHeartbeats<TData = Awaited<ReturnType<typeof listHeartbeats>>, TError = HTTPValidationError | void>(
 params: undefined |  ListHeartbeatsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHeartbeats>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listHeartbeats>>,
          TError,
          Awaited<ReturnType<typeof listHeartbeats>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHeartbeats>>, TError> }
/** @summary Get Heartbeats */
export function useListHeartbeats<TData = Awaited<ReturnType<typeof listHeartbeats>>, TError = HTTPValidationError | void>(
 params?: ListHeartbeatsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHeartbeats>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listHeartbeats>>,
          TError,
          Awaited<ReturnType<typeof listHeartbeats>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHeartbeats>>, TError> }
/** @summary Get Heartbeats */
export function useListHeartbeats<TData = Awaited<ReturnType<typeof listHeartbeats>>, TError = HTTPValidationError | void>(
 params?: ListHeartbeatsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHeartbeats>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHeartbeats>>, TError> }
/** @summary Get Heartbeats */
export function useListHeartbeats<TData = Awaited<ReturnType<typeof listHeartbeats>>, TError = HTTPValidationError | void>(
 params?: ListHeartbeatsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listHeartbeats>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHeartbeats>>, TError> } {

  const queryOptions = getListHeartbeatsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listHeartbeats>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type recordHeartbeatResponse200 = {
  data: HeartbeatStatusDTO
  status: 200
}

export type recordHeartbeatResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type recordHeartbeatResponse503 = {
  data: void
  status: 503
}

export type recordHeartbeatResponseSuccess = (recordHeartbeatResponse200) & {
  headers: Headers;
};
export type recordHeartbeatResponseError = (recordHeartbeatResponse422 | recordHeartbeatResponse503) & {
  headers: Headers;
};

export type recordHeartbeatResponse = (recordHeartbeatResponseSuccess | recordHeartbeatResponseError)

export const getRecordHeartbeatUrl = () => {




  return `/api/v1/operations/heartbeats`
}

/**
 * @summary Post Record Heartbeat
 */
export const recordHeartbeat = async (heartbeatInputDTO: HeartbeatInputDTO, options?: RequestInit): Promise<recordHeartbeatResponse> => {

  const res = await fetch(getRecordHeartbeatUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(heartbeatInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: recordHeartbeatResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as recordHeartbeatResponse
}





export const getRecordHeartbeatMutationKey = () => ['recordHeartbeat'] as const;

export const getRecordHeartbeatMutationOptions = <TError = HTTPValidationError | void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof recordHeartbeat>>, TError,RecordHeartbeatMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof recordHeartbeat>>, TError,RecordHeartbeatMutationVariables, TContext> => {

const mutationKey = getRecordHeartbeatMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof recordHeartbeat>>, RecordHeartbeatMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  recordHeartbeat(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RecordHeartbeatMutationResult = NonNullable<Awaited<ReturnType<typeof recordHeartbeat>>>
    export type RecordHeartbeatMutationBody = HeartbeatInputDTO
    export type RecordHeartbeatMutationError = HTTPValidationError | void
    export type RecordHeartbeatMutationVariables = {data: HeartbeatInputDTO}

    /** @summary Post Record Heartbeat */
export const useRecordHeartbeat = <TError = HTTPValidationError | void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof recordHeartbeat>>, TError,RecordHeartbeatMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof recordHeartbeat>>,
        TError,
        RecordHeartbeatMutationVariables,
        TContext
      > => {
      return useMutation(getRecordHeartbeatMutationOptions(options), queryClient);
    }

export type listOperationalHistoryResponse200 = {
  data: OperationalEventDTO[]
  status: 200
}

export type listOperationalHistoryResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listOperationalHistoryResponse503 = {
  data: void
  status: 503
}

export type listOperationalHistoryResponseSuccess = (listOperationalHistoryResponse200) & {
  headers: Headers;
};
export type listOperationalHistoryResponseError = (listOperationalHistoryResponse422 | listOperationalHistoryResponse503) & {
  headers: Headers;
};

export type listOperationalHistoryResponse = (listOperationalHistoryResponseSuccess | listOperationalHistoryResponseError)

export const getListOperationalHistoryUrl = (params?: ListOperationalHistoryParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/operations/history?${stringifiedParams}` : `/api/v1/operations/history`
}

/**
 * @summary Get Operational History
 */
export const listOperationalHistory = async (params?: ListOperationalHistoryParams, options?: RequestInit): Promise<listOperationalHistoryResponse> => {

  const res = await fetch(getListOperationalHistoryUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listOperationalHistoryResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listOperationalHistoryResponse
}





export const getListOperationalHistoryQueryKey = (params?: ListOperationalHistoryParams,) => {
    const queryKey = [
    `/api/v1/operations/history`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listOperationalHistory>>, HTTPValidationError | void>;
    }


export const getListOperationalHistoryQueryOptions = <TData = Awaited<ReturnType<typeof listOperationalHistory>>, TError = HTTPValidationError | void>(params?: ListOperationalHistoryParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOperationalHistory>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListOperationalHistoryQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listOperationalHistory>>> = ({ signal }) => listOperationalHistory(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listOperationalHistory>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOperationalHistory>>, TError> }
}

export type ListOperationalHistoryQueryResult = NonNullable<Awaited<ReturnType<typeof listOperationalHistory>>>
export type ListOperationalHistoryQueryError = HTTPValidationError | void


/** @summary Get Operational History */
export function useListOperationalHistory<TData = Awaited<ReturnType<typeof listOperationalHistory>>, TError = HTTPValidationError | void>(
 params: undefined |  ListOperationalHistoryParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOperationalHistory>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listOperationalHistory>>,
          TError,
          Awaited<ReturnType<typeof listOperationalHistory>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOperationalHistory>>, TError> }
/** @summary Get Operational History */
export function useListOperationalHistory<TData = Awaited<ReturnType<typeof listOperationalHistory>>, TError = HTTPValidationError | void>(
 params?: ListOperationalHistoryParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOperationalHistory>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listOperationalHistory>>,
          TError,
          Awaited<ReturnType<typeof listOperationalHistory>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOperationalHistory>>, TError> }
/** @summary Get Operational History */
export function useListOperationalHistory<TData = Awaited<ReturnType<typeof listOperationalHistory>>, TError = HTTPValidationError | void>(
 params?: ListOperationalHistoryParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOperationalHistory>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOperationalHistory>>, TError> }
/** @summary Get Operational History */
export function useListOperationalHistory<TData = Awaited<ReturnType<typeof listOperationalHistory>>, TError = HTTPValidationError | void>(
 params?: ListOperationalHistoryParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOperationalHistory>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOperationalHistory>>, TError> } {

  const queryOptions = getListOperationalHistoryQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOperationalHistory>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listIncidentsResponse200 = {
  data: IncidentDTO[]
  status: 200
}

export type listIncidentsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listIncidentsResponse503 = {
  data: void
  status: 503
}

export type listIncidentsResponseSuccess = (listIncidentsResponse200) & {
  headers: Headers;
};
export type listIncidentsResponseError = (listIncidentsResponse422 | listIncidentsResponse503) & {
  headers: Headers;
};

export type listIncidentsResponse = (listIncidentsResponseSuccess | listIncidentsResponseError)

export const getListIncidentsUrl = (params?: ListIncidentsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/operations/incidents?${stringifiedParams}` : `/api/v1/operations/incidents`
}

/**
 * @summary Get Incidents
 */
export const listIncidents = async (params?: ListIncidentsParams, options?: RequestInit): Promise<listIncidentsResponse> => {

  const res = await fetch(getListIncidentsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listIncidentsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listIncidentsResponse
}





export const getListIncidentsQueryKey = (params?: ListIncidentsParams,) => {
    const queryKey = [
    `/api/v1/operations/incidents`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listIncidents>>, HTTPValidationError | void>;
    }


export const getListIncidentsQueryOptions = <TData = Awaited<ReturnType<typeof listIncidents>>, TError = HTTPValidationError | void>(params?: ListIncidentsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listIncidents>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListIncidentsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listIncidents>>> = ({ signal }) => listIncidents(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listIncidents>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listIncidents>>, TError> }
}

export type ListIncidentsQueryResult = NonNullable<Awaited<ReturnType<typeof listIncidents>>>
export type ListIncidentsQueryError = HTTPValidationError | void


/** @summary Get Incidents */
export function useListIncidents<TData = Awaited<ReturnType<typeof listIncidents>>, TError = HTTPValidationError | void>(
 params: undefined |  ListIncidentsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listIncidents>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listIncidents>>,
          TError,
          Awaited<ReturnType<typeof listIncidents>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listIncidents>>, TError> }
/** @summary Get Incidents */
export function useListIncidents<TData = Awaited<ReturnType<typeof listIncidents>>, TError = HTTPValidationError | void>(
 params?: ListIncidentsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listIncidents>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listIncidents>>,
          TError,
          Awaited<ReturnType<typeof listIncidents>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listIncidents>>, TError> }
/** @summary Get Incidents */
export function useListIncidents<TData = Awaited<ReturnType<typeof listIncidents>>, TError = HTTPValidationError | void>(
 params?: ListIncidentsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listIncidents>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listIncidents>>, TError> }
/** @summary Get Incidents */
export function useListIncidents<TData = Awaited<ReturnType<typeof listIncidents>>, TError = HTTPValidationError | void>(
 params?: ListIncidentsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listIncidents>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listIncidents>>, TError> } {

  const queryOptions = getListIncidentsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listIncidents>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type reportIncidentResponse200 = {
  data: IncidentDTO
  status: 200
}

export type reportIncidentResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type reportIncidentResponse503 = {
  data: void
  status: 503
}

export type reportIncidentResponseSuccess = (reportIncidentResponse200) & {
  headers: Headers;
};
export type reportIncidentResponseError = (reportIncidentResponse422 | reportIncidentResponse503) & {
  headers: Headers;
};

export type reportIncidentResponse = (reportIncidentResponseSuccess | reportIncidentResponseError)

export const getReportIncidentUrl = () => {




  return `/api/v1/operations/incidents`
}

/**
 * @summary Post Report Incident
 */
export const reportIncident = async (incidentReportInputDTO: IncidentReportInputDTO, options?: RequestInit): Promise<reportIncidentResponse> => {

  const res = await fetch(getReportIncidentUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(incidentReportInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: reportIncidentResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as reportIncidentResponse
}





export const getReportIncidentMutationKey = () => ['reportIncident'] as const;

export const getReportIncidentMutationOptions = <TError = HTTPValidationError | void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof reportIncident>>, TError,ReportIncidentMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof reportIncident>>, TError,ReportIncidentMutationVariables, TContext> => {

const mutationKey = getReportIncidentMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof reportIncident>>, ReportIncidentMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  reportIncident(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ReportIncidentMutationResult = NonNullable<Awaited<ReturnType<typeof reportIncident>>>
    export type ReportIncidentMutationBody = IncidentReportInputDTO
    export type ReportIncidentMutationError = HTTPValidationError | void
    export type ReportIncidentMutationVariables = {data: IncidentReportInputDTO}

    /** @summary Post Report Incident */
export const useReportIncident = <TError = HTTPValidationError | void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof reportIncident>>, TError,ReportIncidentMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof reportIncident>>,
        TError,
        ReportIncidentMutationVariables,
        TContext
      > => {
      return useMutation(getReportIncidentMutationOptions(options), queryClient);
    }

export type resolveIncidentResponse200 = {
  data: IncidentDTO
  status: 200
}

export type resolveIncidentResponse404 = {
  data: void
  status: 404
}

export type resolveIncidentResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type resolveIncidentResponse503 = {
  data: void
  status: 503
}

export type resolveIncidentResponseSuccess = (resolveIncidentResponse200) & {
  headers: Headers;
};
export type resolveIncidentResponseError = (resolveIncidentResponse404 | resolveIncidentResponse422 | resolveIncidentResponse503) & {
  headers: Headers;
};

export type resolveIncidentResponse = (resolveIncidentResponseSuccess | resolveIncidentResponseError)

export const getResolveIncidentUrl = (incidentId: string,) => {




  return `/api/v1/operations/incidents/${incidentId}/resolve`
}

/**
 * @summary Post Resolve Incident
 */
export const resolveIncident = async (incidentId: string,
    resolveIncidentRequest: ResolveIncidentRequest, options?: RequestInit): Promise<resolveIncidentResponse> => {

  const res = await fetch(getResolveIncidentUrl(incidentId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(resolveIncidentRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: resolveIncidentResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as resolveIncidentResponse
}





export const getResolveIncidentMutationKey = () => ['resolveIncident'] as const;

export const getResolveIncidentMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof resolveIncident>>, TError,ResolveIncidentMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof resolveIncident>>, TError,ResolveIncidentMutationVariables, TContext> => {

const mutationKey = getResolveIncidentMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof resolveIncident>>, ResolveIncidentMutationVariables> = (props) => {
          const {incidentId,data} = props ?? {};

          return  resolveIncident(incidentId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ResolveIncidentMutationResult = NonNullable<Awaited<ReturnType<typeof resolveIncident>>>
    export type ResolveIncidentMutationBody = ResolveIncidentRequest
    export type ResolveIncidentMutationError = void | HTTPValidationError
    export type ResolveIncidentMutationVariables = {incidentId: string;data: ResolveIncidentRequest}

    /** @summary Post Resolve Incident */
export const useResolveIncident = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof resolveIncident>>, TError,ResolveIncidentMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof resolveIncident>>,
        TError,
        ResolveIncidentMutationVariables,
        TContext
      > => {
      return useMutation(getResolveIncidentMutationOptions(options), queryClient);
    }

export type listEmergencyStopsResponse200 = {
  data: EmergencyStopsResponseDTO
  status: 200
}

export type listEmergencyStopsResponse503 = {
  data: void
  status: 503
}

export type listEmergencyStopsResponseSuccess = (listEmergencyStopsResponse200) & {
  headers: Headers;
};
export type listEmergencyStopsResponseError = (listEmergencyStopsResponse503) & {
  headers: Headers;
};

export type listEmergencyStopsResponse = (listEmergencyStopsResponseSuccess | listEmergencyStopsResponseError)

export const getListEmergencyStopsUrl = () => {




  return `/api/v1/operations/stops`
}

/**
 * @summary Get Emergency Stops
 */
export const listEmergencyStops = async ( options?: RequestInit): Promise<listEmergencyStopsResponse> => {

  const res = await fetch(getListEmergencyStopsUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listEmergencyStopsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listEmergencyStopsResponse
}





export const getListEmergencyStopsQueryKey = () => {
    const queryKey = [
    `/api/v1/operations/stops`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listEmergencyStops>>, void>;
    }


export const getListEmergencyStopsQueryOptions = <TData = Awaited<ReturnType<typeof listEmergencyStops>>, TError = void>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listEmergencyStops>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListEmergencyStopsQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listEmergencyStops>>> = ({ signal }) => listEmergencyStops({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listEmergencyStops>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listEmergencyStops>>, TError> }
}

export type ListEmergencyStopsQueryResult = NonNullable<Awaited<ReturnType<typeof listEmergencyStops>>>
export type ListEmergencyStopsQueryError = void


/** @summary Get Emergency Stops */
export function useListEmergencyStops<TData = Awaited<ReturnType<typeof listEmergencyStops>>, TError = void>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listEmergencyStops>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listEmergencyStops>>,
          TError,
          Awaited<ReturnType<typeof listEmergencyStops>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listEmergencyStops>>, TError> }
/** @summary Get Emergency Stops */
export function useListEmergencyStops<TData = Awaited<ReturnType<typeof listEmergencyStops>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listEmergencyStops>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listEmergencyStops>>,
          TError,
          Awaited<ReturnType<typeof listEmergencyStops>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listEmergencyStops>>, TError> }
/** @summary Get Emergency Stops */
export function useListEmergencyStops<TData = Awaited<ReturnType<typeof listEmergencyStops>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listEmergencyStops>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listEmergencyStops>>, TError> }
/** @summary Get Emergency Stops */
export function useListEmergencyStops<TData = Awaited<ReturnType<typeof listEmergencyStops>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listEmergencyStops>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listEmergencyStops>>, TError> } {

  const queryOptions = getListEmergencyStopsQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listEmergencyStops>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type resumeEmergencyStopResponse200 = {
  data: EmergencyStopDTO
  status: 200
}

export type resumeEmergencyStopResponse409 = {
  data: void
  status: 409
}

export type resumeEmergencyStopResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type resumeEmergencyStopResponse503 = {
  data: void
  status: 503
}

export type resumeEmergencyStopResponseSuccess = (resumeEmergencyStopResponse200) & {
  headers: Headers;
};
export type resumeEmergencyStopResponseError = (resumeEmergencyStopResponse409 | resumeEmergencyStopResponse422 | resumeEmergencyStopResponse503) & {
  headers: Headers;
};

export type resumeEmergencyStopResponse = (resumeEmergencyStopResponseSuccess | resumeEmergencyStopResponseError)

export const getResumeEmergencyStopUrl = () => {




  return `/api/v1/operations/stops/resume`
}

/**
 * @summary Post Resume Emergency Stop
 */
export const resumeEmergencyStop = async (resumeEmergencyStopRequest: ResumeEmergencyStopRequest, options?: RequestInit): Promise<resumeEmergencyStopResponse> => {

  const res = await fetch(getResumeEmergencyStopUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(resumeEmergencyStopRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: resumeEmergencyStopResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as resumeEmergencyStopResponse
}





export const getResumeEmergencyStopMutationKey = () => ['resumeEmergencyStop'] as const;

export const getResumeEmergencyStopMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof resumeEmergencyStop>>, TError,ResumeEmergencyStopMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof resumeEmergencyStop>>, TError,ResumeEmergencyStopMutationVariables, TContext> => {

const mutationKey = getResumeEmergencyStopMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof resumeEmergencyStop>>, ResumeEmergencyStopMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  resumeEmergencyStop(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ResumeEmergencyStopMutationResult = NonNullable<Awaited<ReturnType<typeof resumeEmergencyStop>>>
    export type ResumeEmergencyStopMutationBody = ResumeEmergencyStopRequest
    export type ResumeEmergencyStopMutationError = void | HTTPValidationError
    export type ResumeEmergencyStopMutationVariables = {data: ResumeEmergencyStopRequest}

    /** @summary Post Resume Emergency Stop */
export const useResumeEmergencyStop = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof resumeEmergencyStop>>, TError,ResumeEmergencyStopMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof resumeEmergencyStop>>,
        TError,
        ResumeEmergencyStopMutationVariables,
        TContext
      > => {
      return useMutation(getResumeEmergencyStopMutationOptions(options), queryClient);
    }

export type triggerEmergencyStopResponse200 = {
  data: EmergencyStopDTO
  status: 200
}

export type triggerEmergencyStopResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type triggerEmergencyStopResponse503 = {
  data: void
  status: 503
}

export type triggerEmergencyStopResponseSuccess = (triggerEmergencyStopResponse200) & {
  headers: Headers;
};
export type triggerEmergencyStopResponseError = (triggerEmergencyStopResponse422 | triggerEmergencyStopResponse503) & {
  headers: Headers;
};

export type triggerEmergencyStopResponse = (triggerEmergencyStopResponseSuccess | triggerEmergencyStopResponseError)

export const getTriggerEmergencyStopUrl = () => {




  return `/api/v1/operations/stops/trigger`
}

/**
 * @summary Post Trigger Emergency Stop
 */
export const triggerEmergencyStop = async (triggerEmergencyStopRequest: TriggerEmergencyStopRequest, options?: RequestInit): Promise<triggerEmergencyStopResponse> => {

  const res = await fetch(getTriggerEmergencyStopUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(triggerEmergencyStopRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: triggerEmergencyStopResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as triggerEmergencyStopResponse
}





export const getTriggerEmergencyStopMutationKey = () => ['triggerEmergencyStop'] as const;

export const getTriggerEmergencyStopMutationOptions = <TError = HTTPValidationError | void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof triggerEmergencyStop>>, TError,TriggerEmergencyStopMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof triggerEmergencyStop>>, TError,TriggerEmergencyStopMutationVariables, TContext> => {

const mutationKey = getTriggerEmergencyStopMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof triggerEmergencyStop>>, TriggerEmergencyStopMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  triggerEmergencyStop(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type TriggerEmergencyStopMutationResult = NonNullable<Awaited<ReturnType<typeof triggerEmergencyStop>>>
    export type TriggerEmergencyStopMutationBody = TriggerEmergencyStopRequest
    export type TriggerEmergencyStopMutationError = HTTPValidationError | void
    export type TriggerEmergencyStopMutationVariables = {data: TriggerEmergencyStopRequest}

    /** @summary Post Trigger Emergency Stop */
export const useTriggerEmergencyStop = <TError = HTTPValidationError | void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof triggerEmergencyStop>>, TError,TriggerEmergencyStopMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof triggerEmergencyStop>>,
        TError,
        TriggerEmergencyStopMutationVariables,
        TContext
      > => {
      return useMutation(getTriggerEmergencyStopMutationOptions(options), queryClient);
    }

export type simulateTelemetryEventResponse200 = {
  data: SimulateTelemetryResponse
  status: 200
}

export type simulateTelemetryEventResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type simulateTelemetryEventResponseSuccess = (simulateTelemetryEventResponse200) & {
  headers: Headers;
};
export type simulateTelemetryEventResponseError = (simulateTelemetryEventResponse422) & {
  headers: Headers;
};

export type simulateTelemetryEventResponse = (simulateTelemetryEventResponseSuccess | simulateTelemetryEventResponseError)

export const getSimulateTelemetryEventUrl = () => {




  return `/api/v1/operations/telemetry/simulate`
}

/**
 * @summary Post Simulate Telemetry
 */
export const simulateTelemetryEvent = async (simulateTelemetryRequest: SimulateTelemetryRequest, options?: RequestInit): Promise<simulateTelemetryEventResponse> => {

  const res = await fetch(getSimulateTelemetryEventUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(simulateTelemetryRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: simulateTelemetryEventResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as simulateTelemetryEventResponse
}





export const getSimulateTelemetryEventMutationKey = () => ['simulateTelemetryEvent'] as const;

export const getSimulateTelemetryEventMutationOptions = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof simulateTelemetryEvent>>, TError,SimulateTelemetryEventMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof simulateTelemetryEvent>>, TError,SimulateTelemetryEventMutationVariables, TContext> => {

const mutationKey = getSimulateTelemetryEventMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof simulateTelemetryEvent>>, SimulateTelemetryEventMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  simulateTelemetryEvent(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type SimulateTelemetryEventMutationResult = NonNullable<Awaited<ReturnType<typeof simulateTelemetryEvent>>>
    export type SimulateTelemetryEventMutationBody = SimulateTelemetryRequest
    export type SimulateTelemetryEventMutationError = HTTPValidationError
    export type SimulateTelemetryEventMutationVariables = {data: SimulateTelemetryRequest}

    /** @summary Post Simulate Telemetry */
export const useSimulateTelemetryEvent = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof simulateTelemetryEvent>>, TError,SimulateTelemetryEventMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof simulateTelemetryEvent>>,
        TError,
        SimulateTelemetryEventMutationVariables,
        TContext
      > => {
      return useMutation(getSimulateTelemetryEventMutationOptions(options), queryClient);
    }

export type listPriceBarsResponse200 = {
  data: PriceBarViewDTO[]
  status: 200
}

export type listPriceBarsResponse422 = {
  data: void
  status: 422
}

export type listPriceBarsResponse503 = {
  data: void
  status: 503
}

export type listPriceBarsResponseSuccess = (listPriceBarsResponse200) & {
  headers: Headers;
};
export type listPriceBarsResponseError = (listPriceBarsResponse422 | listPriceBarsResponse503) & {
  headers: Headers;
};

export type listPriceBarsResponse = (listPriceBarsResponseSuccess | listPriceBarsResponseError)

export const getListPriceBarsUrl = (params: ListPriceBarsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/prices/bars?${stringifiedParams}` : `/api/v1/prices/bars`
}

/**
 * @summary Get Price Bars
 */
export const listPriceBars = async (params: ListPriceBarsParams, options?: RequestInit): Promise<listPriceBarsResponse> => {

  const res = await fetch(getListPriceBarsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listPriceBarsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listPriceBarsResponse
}





export const getListPriceBarsQueryKey = (params?: ListPriceBarsParams,) => {
    const queryKey = [
    `/api/v1/prices/bars`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listPriceBars>>, void>;
    }


export const getListPriceBarsQueryOptions = <TData = Awaited<ReturnType<typeof listPriceBars>>, TError = void>(params: ListPriceBarsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceBars>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListPriceBarsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listPriceBars>>> = ({ signal }) => listPriceBars(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listPriceBars>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceBars>>, TError> }
}

export type ListPriceBarsQueryResult = NonNullable<Awaited<ReturnType<typeof listPriceBars>>>
export type ListPriceBarsQueryError = void


/** @summary Get Price Bars */
export function useListPriceBars<TData = Awaited<ReturnType<typeof listPriceBars>>, TError = void>(
 params: ListPriceBarsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceBars>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPriceBars>>,
          TError,
          Awaited<ReturnType<typeof listPriceBars>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceBars>>, TError> }
/** @summary Get Price Bars */
export function useListPriceBars<TData = Awaited<ReturnType<typeof listPriceBars>>, TError = void>(
 params: ListPriceBarsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceBars>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPriceBars>>,
          TError,
          Awaited<ReturnType<typeof listPriceBars>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceBars>>, TError> }
/** @summary Get Price Bars */
export function useListPriceBars<TData = Awaited<ReturnType<typeof listPriceBars>>, TError = void>(
 params: ListPriceBarsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceBars>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceBars>>, TError> }
/** @summary Get Price Bars */
export function useListPriceBars<TData = Awaited<ReturnType<typeof listPriceBars>>, TError = void>(
 params: ListPriceBarsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceBars>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceBars>>, TError> } {

  const queryOptions = getListPriceBarsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceBars>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listPriceConflictsResponse200 = {
  data: PriceConflictDTO[]
  status: 200
}

export type listPriceConflictsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listPriceConflictsResponse503 = {
  data: void
  status: 503
}

export type listPriceConflictsResponseSuccess = (listPriceConflictsResponse200) & {
  headers: Headers;
};
export type listPriceConflictsResponseError = (listPriceConflictsResponse422 | listPriceConflictsResponse503) & {
  headers: Headers;
};

export type listPriceConflictsResponse = (listPriceConflictsResponseSuccess | listPriceConflictsResponseError)

export const getListPriceConflictsUrl = (params?: ListPriceConflictsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/prices/conflicts?${stringifiedParams}` : `/api/v1/prices/conflicts`
}

/**
 * @summary Get Price Conflicts
 */
export const listPriceConflicts = async (params?: ListPriceConflictsParams, options?: RequestInit): Promise<listPriceConflictsResponse> => {

  const res = await fetch(getListPriceConflictsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listPriceConflictsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listPriceConflictsResponse
}





export const getListPriceConflictsQueryKey = (params?: ListPriceConflictsParams,) => {
    const queryKey = [
    `/api/v1/prices/conflicts`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listPriceConflicts>>, HTTPValidationError | void>;
    }


export const getListPriceConflictsQueryOptions = <TData = Awaited<ReturnType<typeof listPriceConflicts>>, TError = HTTPValidationError | void>(params?: ListPriceConflictsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceConflicts>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListPriceConflictsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listPriceConflicts>>> = ({ signal }) => listPriceConflicts(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listPriceConflicts>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceConflicts>>, TError> }
}

export type ListPriceConflictsQueryResult = NonNullable<Awaited<ReturnType<typeof listPriceConflicts>>>
export type ListPriceConflictsQueryError = HTTPValidationError | void


/** @summary Get Price Conflicts */
export function useListPriceConflicts<TData = Awaited<ReturnType<typeof listPriceConflicts>>, TError = HTTPValidationError | void>(
 params: undefined |  ListPriceConflictsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceConflicts>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPriceConflicts>>,
          TError,
          Awaited<ReturnType<typeof listPriceConflicts>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceConflicts>>, TError> }
/** @summary Get Price Conflicts */
export function useListPriceConflicts<TData = Awaited<ReturnType<typeof listPriceConflicts>>, TError = HTTPValidationError | void>(
 params?: ListPriceConflictsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceConflicts>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPriceConflicts>>,
          TError,
          Awaited<ReturnType<typeof listPriceConflicts>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceConflicts>>, TError> }
/** @summary Get Price Conflicts */
export function useListPriceConflicts<TData = Awaited<ReturnType<typeof listPriceConflicts>>, TError = HTTPValidationError | void>(
 params?: ListPriceConflictsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceConflicts>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceConflicts>>, TError> }
/** @summary Get Price Conflicts */
export function useListPriceConflicts<TData = Awaited<ReturnType<typeof listPriceConflicts>>, TError = HTTPValidationError | void>(
 params?: ListPriceConflictsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceConflicts>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceConflicts>>, TError> } {

  const queryOptions = getListPriceConflictsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceConflicts>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type createPriceCorporateActionResponse200 = {
  data: CreatePriceCorporateAction200
  status: 200
}

export type createPriceCorporateActionResponse409 = {
  data: void
  status: 409
}

export type createPriceCorporateActionResponse422 = {
  data: void
  status: 422
}

export type createPriceCorporateActionResponse503 = {
  data: void
  status: 503
}

export type createPriceCorporateActionResponseSuccess = (createPriceCorporateActionResponse200) & {
  headers: Headers;
};
export type createPriceCorporateActionResponseError = (createPriceCorporateActionResponse409 | createPriceCorporateActionResponse422 | createPriceCorporateActionResponse503) & {
  headers: Headers;
};

export type createPriceCorporateActionResponse = (createPriceCorporateActionResponseSuccess | createPriceCorporateActionResponseError)

export const getCreatePriceCorporateActionUrl = () => {




  return `/api/v1/prices/corporate-actions`
}

/**
 * @summary Post Price Corporate Action
 */
export const createPriceCorporateAction = async (corporateActionInputDTO: CorporateActionInputDTO, options?: RequestInit): Promise<createPriceCorporateActionResponse> => {

  const res = await fetch(getCreatePriceCorporateActionUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(corporateActionInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: createPriceCorporateActionResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as createPriceCorporateActionResponse
}





export const getCreatePriceCorporateActionMutationKey = () => ['createPriceCorporateAction'] as const;

export const getCreatePriceCorporateActionMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createPriceCorporateAction>>, TError,CreatePriceCorporateActionMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof createPriceCorporateAction>>, TError,CreatePriceCorporateActionMutationVariables, TContext> => {

const mutationKey = getCreatePriceCorporateActionMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof createPriceCorporateAction>>, CreatePriceCorporateActionMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  createPriceCorporateAction(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CreatePriceCorporateActionMutationResult = NonNullable<Awaited<ReturnType<typeof createPriceCorporateAction>>>
    export type CreatePriceCorporateActionMutationBody = CorporateActionInputDTO
    export type CreatePriceCorporateActionMutationError = void
    export type CreatePriceCorporateActionMutationVariables = {data: CorporateActionInputDTO}

    /** @summary Post Price Corporate Action */
export const useCreatePriceCorporateAction = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createPriceCorporateAction>>, TError,CreatePriceCorporateActionMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof createPriceCorporateAction>>,
        TError,
        CreatePriceCorporateActionMutationVariables,
        TContext
      > => {
      return useMutation(getCreatePriceCorporateActionMutationOptions(options), queryClient);
    }

export type getPriceCoverageResponse200 = {
  data: CoverageReportDTO
  status: 200
}

export type getPriceCoverageResponse404 = {
  data: void
  status: 404
}

export type getPriceCoverageResponse422 = {
  data: void
  status: 422
}

export type getPriceCoverageResponse503 = {
  data: void
  status: 503
}

export type getPriceCoverageResponseSuccess = (getPriceCoverageResponse200) & {
  headers: Headers;
};
export type getPriceCoverageResponseError = (getPriceCoverageResponse404 | getPriceCoverageResponse422 | getPriceCoverageResponse503) & {
  headers: Headers;
};

export type getPriceCoverageResponse = (getPriceCoverageResponseSuccess | getPriceCoverageResponseError)

export const getGetPriceCoverageUrl = (instrumentId: string,
    params?: GetPriceCoverageParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/prices/coverage/${instrumentId}?${stringifiedParams}` : `/api/v1/prices/coverage/${instrumentId}`
}

/**
 * @summary Fetch Price Coverage
 */
export const getPriceCoverage = async (instrumentId: string,
    params?: GetPriceCoverageParams, options?: RequestInit): Promise<getPriceCoverageResponse> => {

  const res = await fetch(getGetPriceCoverageUrl(instrumentId,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getPriceCoverageResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getPriceCoverageResponse
}





export const getGetPriceCoverageQueryKey = (instrumentId: string,
    params?: GetPriceCoverageParams,) => {
    const queryKey = [
    `/api/v1/prices/coverage/${instrumentId}`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getPriceCoverage>>, void>;
    }


export const getGetPriceCoverageQueryOptions = <TData = Awaited<ReturnType<typeof getPriceCoverage>>, TError = void>(instrumentId: string,
    params?: GetPriceCoverageParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPriceCoverage>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetPriceCoverageQueryKey(instrumentId,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getPriceCoverage>>> = ({ signal }) => getPriceCoverage(instrumentId,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: instrumentId !== null && instrumentId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getPriceCoverage>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPriceCoverage>>, TError> }
}

export type GetPriceCoverageQueryResult = NonNullable<Awaited<ReturnType<typeof getPriceCoverage>>>
export type GetPriceCoverageQueryError = void


/** @summary Fetch Price Coverage */
export function useGetPriceCoverage<TData = Awaited<ReturnType<typeof getPriceCoverage>>, TError = void>(
 instrumentId: string,
    params: undefined |  GetPriceCoverageParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPriceCoverage>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getPriceCoverage>>,
          TError,
          Awaited<ReturnType<typeof getPriceCoverage>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPriceCoverage>>, TError> }
/** @summary Fetch Price Coverage */
export function useGetPriceCoverage<TData = Awaited<ReturnType<typeof getPriceCoverage>>, TError = void>(
 instrumentId: string,
    params?: GetPriceCoverageParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPriceCoverage>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getPriceCoverage>>,
          TError,
          Awaited<ReturnType<typeof getPriceCoverage>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPriceCoverage>>, TError> }
/** @summary Fetch Price Coverage */
export function useGetPriceCoverage<TData = Awaited<ReturnType<typeof getPriceCoverage>>, TError = void>(
 instrumentId: string,
    params?: GetPriceCoverageParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPriceCoverage>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPriceCoverage>>, TError> }
/** @summary Fetch Price Coverage */
export function useGetPriceCoverage<TData = Awaited<ReturnType<typeof getPriceCoverage>>, TError = void>(
 instrumentId: string,
    params?: GetPriceCoverageParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPriceCoverage>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPriceCoverage>>, TError> } {

  const queryOptions = getGetPriceCoverageQueryOptions(instrumentId,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPriceCoverage>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type exportPriceDatasetParquetResponse200 = {
  data: ExportParquetResponseDTO
  status: 200
}

export type exportPriceDatasetParquetResponse403 = {
  data: void
  status: 403
}

export type exportPriceDatasetParquetResponse404 = {
  data: void
  status: 404
}

export type exportPriceDatasetParquetResponse422 = {
  data: void
  status: 422
}

export type exportPriceDatasetParquetResponse503 = {
  data: void
  status: 503
}

export type exportPriceDatasetParquetResponseSuccess = (exportPriceDatasetParquetResponse200) & {
  headers: Headers;
};
export type exportPriceDatasetParquetResponseError = (exportPriceDatasetParquetResponse403 | exportPriceDatasetParquetResponse404 | exportPriceDatasetParquetResponse422 | exportPriceDatasetParquetResponse503) & {
  headers: Headers;
};

export type exportPriceDatasetParquetResponse = (exportPriceDatasetParquetResponseSuccess | exportPriceDatasetParquetResponseError)

export const getExportPriceDatasetParquetUrl = (datasetId: string,
    params: ExportPriceDatasetParquetParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/prices/datasets/${datasetId}/export-parquet?${stringifiedParams}` : `/api/v1/prices/datasets/${datasetId}/export-parquet`
}

/**
 * @summary Post Export Price Dataset Parquet
 */
export const exportPriceDatasetParquet = async (datasetId: string,
    params: ExportPriceDatasetParquetParams, options?: RequestInit): Promise<exportPriceDatasetParquetResponse> => {

  const res = await fetch(getExportPriceDatasetParquetUrl(datasetId,params),
  {
    ...options,
    method: 'POST'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: exportPriceDatasetParquetResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as exportPriceDatasetParquetResponse
}





export const getExportPriceDatasetParquetMutationKey = () => ['exportPriceDatasetParquet'] as const;

export const getExportPriceDatasetParquetMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof exportPriceDatasetParquet>>, TError,ExportPriceDatasetParquetMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof exportPriceDatasetParquet>>, TError,ExportPriceDatasetParquetMutationVariables, TContext> => {

const mutationKey = getExportPriceDatasetParquetMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof exportPriceDatasetParquet>>, ExportPriceDatasetParquetMutationVariables> = (props) => {
          const {datasetId,params} = props ?? {};

          return  exportPriceDatasetParquet(datasetId,params,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ExportPriceDatasetParquetMutationResult = NonNullable<Awaited<ReturnType<typeof exportPriceDatasetParquet>>>

    export type ExportPriceDatasetParquetMutationError = void
    export type ExportPriceDatasetParquetMutationVariables = {datasetId: string;params: ExportPriceDatasetParquetParams}

    /** @summary Post Export Price Dataset Parquet */
export const useExportPriceDatasetParquet = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof exportPriceDatasetParquet>>, TError,ExportPriceDatasetParquetMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof exportPriceDatasetParquet>>,
        TError,
        ExportPriceDatasetParquetMutationVariables,
        TContext
      > => {
      return useMutation(getExportPriceDatasetParquetMutationOptions(options), queryClient);
    }

export type runPriceBackfillResponse200 = {
  data: BackfillRunDTO
  status: 200
}

export type runPriceBackfillResponse409 = {
  data: void
  status: 409
}

export type runPriceBackfillResponse422 = {
  data: void
  status: 422
}

export type runPriceBackfillResponse503 = {
  data: void
  status: 503
}

export type runPriceBackfillResponseSuccess = (runPriceBackfillResponse200) & {
  headers: Headers;
};
export type runPriceBackfillResponseError = (runPriceBackfillResponse409 | runPriceBackfillResponse422 | runPriceBackfillResponse503) & {
  headers: Headers;
};

export type runPriceBackfillResponse = (runPriceBackfillResponseSuccess | runPriceBackfillResponseError)

export const getRunPriceBackfillUrl = () => {




  return `/api/v1/prices/ingest/backfill`
}

/**
 * @summary Post Price Backfill
 */
export const runPriceBackfill = async (backfillInputDTO: BackfillInputDTO, options?: RequestInit): Promise<runPriceBackfillResponse> => {

  const res = await fetch(getRunPriceBackfillUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(backfillInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: runPriceBackfillResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as runPriceBackfillResponse
}





export const getRunPriceBackfillMutationKey = () => ['runPriceBackfill'] as const;

export const getRunPriceBackfillMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof runPriceBackfill>>, TError,RunPriceBackfillMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof runPriceBackfill>>, TError,RunPriceBackfillMutationVariables, TContext> => {

const mutationKey = getRunPriceBackfillMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof runPriceBackfill>>, RunPriceBackfillMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  runPriceBackfill(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RunPriceBackfillMutationResult = NonNullable<Awaited<ReturnType<typeof runPriceBackfill>>>
    export type RunPriceBackfillMutationBody = BackfillInputDTO
    export type RunPriceBackfillMutationError = void
    export type RunPriceBackfillMutationVariables = {data: BackfillInputDTO}

    /** @summary Post Price Backfill */
export const useRunPriceBackfill = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof runPriceBackfill>>, TError,RunPriceBackfillMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof runPriceBackfill>>,
        TError,
        RunPriceBackfillMutationVariables,
        TContext
      > => {
      return useMutation(getRunPriceBackfillMutationOptions(options), queryClient);
    }

export type getPriceIngestionRunResponse200 = {
  data: BackfillRunDTO
  status: 200
}

export type getPriceIngestionRunResponse404 = {
  data: void
  status: 404
}

export type getPriceIngestionRunResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getPriceIngestionRunResponse503 = {
  data: void
  status: 503
}

export type getPriceIngestionRunResponseSuccess = (getPriceIngestionRunResponse200) & {
  headers: Headers;
};
export type getPriceIngestionRunResponseError = (getPriceIngestionRunResponse404 | getPriceIngestionRunResponse422 | getPriceIngestionRunResponse503) & {
  headers: Headers;
};

export type getPriceIngestionRunResponse = (getPriceIngestionRunResponseSuccess | getPriceIngestionRunResponseError)

export const getGetPriceIngestionRunUrl = (runId: string,) => {




  return `/api/v1/prices/ingestion-runs/${runId}`
}

/**
 * @summary Fetch Price Ingestion Run
 */
export const getPriceIngestionRun = async (runId: string, options?: RequestInit): Promise<getPriceIngestionRunResponse> => {

  const res = await fetch(getGetPriceIngestionRunUrl(runId),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getPriceIngestionRunResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getPriceIngestionRunResponse
}





export const getGetPriceIngestionRunQueryKey = (runId: string,) => {
    const queryKey = [
    `/api/v1/prices/ingestion-runs/${runId}`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getPriceIngestionRun>>, void | HTTPValidationError>;
    }


export const getGetPriceIngestionRunQueryOptions = <TData = Awaited<ReturnType<typeof getPriceIngestionRun>>, TError = void | HTTPValidationError>(runId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPriceIngestionRun>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetPriceIngestionRunQueryKey(runId);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getPriceIngestionRun>>> = ({ signal }) => getPriceIngestionRun(runId, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: runId !== null && runId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getPriceIngestionRun>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPriceIngestionRun>>, TError> }
}

export type GetPriceIngestionRunQueryResult = NonNullable<Awaited<ReturnType<typeof getPriceIngestionRun>>>
export type GetPriceIngestionRunQueryError = void | HTTPValidationError


/** @summary Fetch Price Ingestion Run */
export function useGetPriceIngestionRun<TData = Awaited<ReturnType<typeof getPriceIngestionRun>>, TError = void | HTTPValidationError>(
 runId: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPriceIngestionRun>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getPriceIngestionRun>>,
          TError,
          Awaited<ReturnType<typeof getPriceIngestionRun>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPriceIngestionRun>>, TError> }
/** @summary Fetch Price Ingestion Run */
export function useGetPriceIngestionRun<TData = Awaited<ReturnType<typeof getPriceIngestionRun>>, TError = void | HTTPValidationError>(
 runId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPriceIngestionRun>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getPriceIngestionRun>>,
          TError,
          Awaited<ReturnType<typeof getPriceIngestionRun>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPriceIngestionRun>>, TError> }
/** @summary Fetch Price Ingestion Run */
export function useGetPriceIngestionRun<TData = Awaited<ReturnType<typeof getPriceIngestionRun>>, TError = void | HTTPValidationError>(
 runId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPriceIngestionRun>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPriceIngestionRun>>, TError> }
/** @summary Fetch Price Ingestion Run */
export function useGetPriceIngestionRun<TData = Awaited<ReturnType<typeof getPriceIngestionRun>>, TError = void | HTTPValidationError>(
 runId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getPriceIngestionRun>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPriceIngestionRun>>, TError> } {

  const queryOptions = getGetPriceIngestionRunQueryOptions(runId,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getPriceIngestionRun>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type createPriceOverrideResponse200 = {
  data: CreatePriceOverride200
  status: 200
}

export type createPriceOverrideResponse409 = {
  data: void
  status: 409
}

export type createPriceOverrideResponse422 = {
  data: void
  status: 422
}

export type createPriceOverrideResponse503 = {
  data: void
  status: 503
}

export type createPriceOverrideResponseSuccess = (createPriceOverrideResponse200) & {
  headers: Headers;
};
export type createPriceOverrideResponseError = (createPriceOverrideResponse409 | createPriceOverrideResponse422 | createPriceOverrideResponse503) & {
  headers: Headers;
};

export type createPriceOverrideResponse = (createPriceOverrideResponseSuccess | createPriceOverrideResponseError)

export const getCreatePriceOverrideUrl = () => {




  return `/api/v1/prices/overrides`
}

/**
 * @summary Post Price Override
 */
export const createPriceOverride = async (priceOverrideInputDTO: PriceOverrideInputDTO, options?: RequestInit): Promise<createPriceOverrideResponse> => {

  const res = await fetch(getCreatePriceOverrideUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(priceOverrideInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: createPriceOverrideResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as createPriceOverrideResponse
}





export const getCreatePriceOverrideMutationKey = () => ['createPriceOverride'] as const;

export const getCreatePriceOverrideMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createPriceOverride>>, TError,CreatePriceOverrideMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof createPriceOverride>>, TError,CreatePriceOverrideMutationVariables, TContext> => {

const mutationKey = getCreatePriceOverrideMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof createPriceOverride>>, CreatePriceOverrideMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  createPriceOverride(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CreatePriceOverrideMutationResult = NonNullable<Awaited<ReturnType<typeof createPriceOverride>>>
    export type CreatePriceOverrideMutationBody = PriceOverrideInputDTO
    export type CreatePriceOverrideMutationError = void
    export type CreatePriceOverrideMutationVariables = {data: PriceOverrideInputDTO}

    /** @summary Post Price Override */
export const useCreatePriceOverride = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createPriceOverride>>, TError,CreatePriceOverrideMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof createPriceOverride>>,
        TError,
        CreatePriceOverrideMutationVariables,
        TContext
      > => {
      return useMutation(getCreatePriceOverrideMutationOptions(options), queryClient);
    }

export type reversePriceOverrideResponse200 = {
  data: ReversePriceOverride200
  status: 200
}

export type reversePriceOverrideResponse404 = {
  data: void
  status: 404
}

export type reversePriceOverrideResponse409 = {
  data: void
  status: 409
}

export type reversePriceOverrideResponse422 = {
  data: void
  status: 422
}

export type reversePriceOverrideResponse503 = {
  data: void
  status: 503
}

export type reversePriceOverrideResponseSuccess = (reversePriceOverrideResponse200) & {
  headers: Headers;
};
export type reversePriceOverrideResponseError = (reversePriceOverrideResponse404 | reversePriceOverrideResponse409 | reversePriceOverrideResponse422 | reversePriceOverrideResponse503) & {
  headers: Headers;
};

export type reversePriceOverrideResponse = (reversePriceOverrideResponseSuccess | reversePriceOverrideResponseError)

export const getReversePriceOverrideUrl = (overrideId: string,) => {




  return `/api/v1/prices/overrides/${overrideId}/reverse`
}

/**
 * @summary Post Reverse Price Override
 */
export const reversePriceOverride = async (overrideId: string,
    reverseOverrideRequestDTO: ReverseOverrideRequestDTO, options?: RequestInit): Promise<reversePriceOverrideResponse> => {

  const res = await fetch(getReversePriceOverrideUrl(overrideId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(reverseOverrideRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: reversePriceOverrideResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as reversePriceOverrideResponse
}





export const getReversePriceOverrideMutationKey = () => ['reversePriceOverride'] as const;

export const getReversePriceOverrideMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof reversePriceOverride>>, TError,ReversePriceOverrideMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof reversePriceOverride>>, TError,ReversePriceOverrideMutationVariables, TContext> => {

const mutationKey = getReversePriceOverrideMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof reversePriceOverride>>, ReversePriceOverrideMutationVariables> = (props) => {
          const {overrideId,data} = props ?? {};

          return  reversePriceOverride(overrideId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ReversePriceOverrideMutationResult = NonNullable<Awaited<ReturnType<typeof reversePriceOverride>>>
    export type ReversePriceOverrideMutationBody = ReverseOverrideRequestDTO
    export type ReversePriceOverrideMutationError = void
    export type ReversePriceOverrideMutationVariables = {overrideId: string;data: ReverseOverrideRequestDTO}

    /** @summary Post Reverse Price Override */
export const useReversePriceOverride = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof reversePriceOverride>>, TError,ReversePriceOverrideMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof reversePriceOverride>>,
        TError,
        ReversePriceOverrideMutationVariables,
        TContext
      > => {
      return useMutation(getReversePriceOverrideMutationOptions(options), queryClient);
    }

export type createPriceProxyLinkResponse200 = {
  data: CreatePriceProxyLink200
  status: 200
}

export type createPriceProxyLinkResponse409 = {
  data: void
  status: 409
}

export type createPriceProxyLinkResponse422 = {
  data: void
  status: 422
}

export type createPriceProxyLinkResponse503 = {
  data: void
  status: 503
}

export type createPriceProxyLinkResponseSuccess = (createPriceProxyLinkResponse200) & {
  headers: Headers;
};
export type createPriceProxyLinkResponseError = (createPriceProxyLinkResponse409 | createPriceProxyLinkResponse422 | createPriceProxyLinkResponse503) & {
  headers: Headers;
};

export type createPriceProxyLinkResponse = (createPriceProxyLinkResponseSuccess | createPriceProxyLinkResponseError)

export const getCreatePriceProxyLinkUrl = () => {




  return `/api/v1/prices/proxy-links`
}

/**
 * @summary Post Price Proxy Link
 */
export const createPriceProxyLink = async (proxyLinkInputDTO: ProxyLinkInputDTO, options?: RequestInit): Promise<createPriceProxyLinkResponse> => {

  const res = await fetch(getCreatePriceProxyLinkUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(proxyLinkInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: createPriceProxyLinkResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as createPriceProxyLinkResponse
}





export const getCreatePriceProxyLinkMutationKey = () => ['createPriceProxyLink'] as const;

export const getCreatePriceProxyLinkMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createPriceProxyLink>>, TError,CreatePriceProxyLinkMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof createPriceProxyLink>>, TError,CreatePriceProxyLinkMutationVariables, TContext> => {

const mutationKey = getCreatePriceProxyLinkMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof createPriceProxyLink>>, CreatePriceProxyLinkMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  createPriceProxyLink(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CreatePriceProxyLinkMutationResult = NonNullable<Awaited<ReturnType<typeof createPriceProxyLink>>>
    export type CreatePriceProxyLinkMutationBody = ProxyLinkInputDTO
    export type CreatePriceProxyLinkMutationError = void
    export type CreatePriceProxyLinkMutationVariables = {data: ProxyLinkInputDTO}

    /** @summary Post Price Proxy Link */
export const useCreatePriceProxyLink = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createPriceProxyLink>>, TError,CreatePriceProxyLinkMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof createPriceProxyLink>>,
        TError,
        CreatePriceProxyLinkMutationVariables,
        TContext
      > => {
      return useMutation(getCreatePriceProxyLinkMutationOptions(options), queryClient);
    }

export type listPriceQuarantineResponse200 = {
  data: PriceQuarantineDTO[]
  status: 200
}

export type listPriceQuarantineResponse503 = {
  data: void
  status: 503
}

export type listPriceQuarantineResponseSuccess = (listPriceQuarantineResponse200) & {
  headers: Headers;
};
export type listPriceQuarantineResponseError = (listPriceQuarantineResponse503) & {
  headers: Headers;
};

export type listPriceQuarantineResponse = (listPriceQuarantineResponseSuccess | listPriceQuarantineResponseError)

export const getListPriceQuarantineUrl = () => {




  return `/api/v1/prices/quarantine`
}

/**
 * @summary Get Price Quarantine
 */
export const listPriceQuarantine = async ( options?: RequestInit): Promise<listPriceQuarantineResponse> => {

  const res = await fetch(getListPriceQuarantineUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listPriceQuarantineResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listPriceQuarantineResponse
}





export const getListPriceQuarantineQueryKey = () => {
    const queryKey = [
    `/api/v1/prices/quarantine`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listPriceQuarantine>>, void>;
    }


export const getListPriceQuarantineQueryOptions = <TData = Awaited<ReturnType<typeof listPriceQuarantine>>, TError = void>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceQuarantine>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListPriceQuarantineQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listPriceQuarantine>>> = ({ signal }) => listPriceQuarantine({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listPriceQuarantine>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceQuarantine>>, TError> }
}

export type ListPriceQuarantineQueryResult = NonNullable<Awaited<ReturnType<typeof listPriceQuarantine>>>
export type ListPriceQuarantineQueryError = void


/** @summary Get Price Quarantine */
export function useListPriceQuarantine<TData = Awaited<ReturnType<typeof listPriceQuarantine>>, TError = void>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceQuarantine>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPriceQuarantine>>,
          TError,
          Awaited<ReturnType<typeof listPriceQuarantine>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceQuarantine>>, TError> }
/** @summary Get Price Quarantine */
export function useListPriceQuarantine<TData = Awaited<ReturnType<typeof listPriceQuarantine>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceQuarantine>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPriceQuarantine>>,
          TError,
          Awaited<ReturnType<typeof listPriceQuarantine>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceQuarantine>>, TError> }
/** @summary Get Price Quarantine */
export function useListPriceQuarantine<TData = Awaited<ReturnType<typeof listPriceQuarantine>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceQuarantine>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceQuarantine>>, TError> }
/** @summary Get Price Quarantine */
export function useListPriceQuarantine<TData = Awaited<ReturnType<typeof listPriceQuarantine>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceQuarantine>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceQuarantine>>, TError> } {

  const queryOptions = getListPriceQuarantineQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceQuarantine>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listPriceRetentionPoliciesResponse200 = {
  data: RetentionPolicyDTO[]
  status: 200
}

export type listPriceRetentionPoliciesResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listPriceRetentionPoliciesResponse503 = {
  data: void
  status: 503
}

export type listPriceRetentionPoliciesResponseSuccess = (listPriceRetentionPoliciesResponse200) & {
  headers: Headers;
};
export type listPriceRetentionPoliciesResponseError = (listPriceRetentionPoliciesResponse422 | listPriceRetentionPoliciesResponse503) & {
  headers: Headers;
};

export type listPriceRetentionPoliciesResponse = (listPriceRetentionPoliciesResponseSuccess | listPriceRetentionPoliciesResponseError)

export const getListPriceRetentionPoliciesUrl = (params?: ListPriceRetentionPoliciesParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/prices/retention-policies?${stringifiedParams}` : `/api/v1/prices/retention-policies`
}

/**
 * @summary Get Price Retention Policies
 */
export const listPriceRetentionPolicies = async (params?: ListPriceRetentionPoliciesParams, options?: RequestInit): Promise<listPriceRetentionPoliciesResponse> => {

  const res = await fetch(getListPriceRetentionPoliciesUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listPriceRetentionPoliciesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listPriceRetentionPoliciesResponse
}





export const getListPriceRetentionPoliciesQueryKey = (params?: ListPriceRetentionPoliciesParams,) => {
    const queryKey = [
    `/api/v1/prices/retention-policies`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listPriceRetentionPolicies>>, HTTPValidationError | void>;
    }


export const getListPriceRetentionPoliciesQueryOptions = <TData = Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError = HTTPValidationError | void>(params?: ListPriceRetentionPoliciesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListPriceRetentionPoliciesQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listPriceRetentionPolicies>>> = ({ signal }) => listPriceRetentionPolicies(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError> }
}

export type ListPriceRetentionPoliciesQueryResult = NonNullable<Awaited<ReturnType<typeof listPriceRetentionPolicies>>>
export type ListPriceRetentionPoliciesQueryError = HTTPValidationError | void


/** @summary Get Price Retention Policies */
export function useListPriceRetentionPolicies<TData = Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError = HTTPValidationError | void>(
 params: undefined |  ListPriceRetentionPoliciesParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPriceRetentionPolicies>>,
          TError,
          Awaited<ReturnType<typeof listPriceRetentionPolicies>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError> }
/** @summary Get Price Retention Policies */
export function useListPriceRetentionPolicies<TData = Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError = HTTPValidationError | void>(
 params?: ListPriceRetentionPoliciesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPriceRetentionPolicies>>,
          TError,
          Awaited<ReturnType<typeof listPriceRetentionPolicies>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError> }
/** @summary Get Price Retention Policies */
export function useListPriceRetentionPolicies<TData = Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError = HTTPValidationError | void>(
 params?: ListPriceRetentionPoliciesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError> }
/** @summary Get Price Retention Policies */
export function useListPriceRetentionPolicies<TData = Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError = HTTPValidationError | void>(
 params?: ListPriceRetentionPoliciesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError> } {

  const queryOptions = getListPriceRetentionPoliciesQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPriceRetentionPolicies>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type createPriceRetentionPolicyResponse200 = {
  data: RetentionPolicyDTO
  status: 200
}

export type createPriceRetentionPolicyResponse409 = {
  data: void
  status: 409
}

export type createPriceRetentionPolicyResponse422 = {
  data: void
  status: 422
}

export type createPriceRetentionPolicyResponse503 = {
  data: void
  status: 503
}

export type createPriceRetentionPolicyResponseSuccess = (createPriceRetentionPolicyResponse200) & {
  headers: Headers;
};
export type createPriceRetentionPolicyResponseError = (createPriceRetentionPolicyResponse409 | createPriceRetentionPolicyResponse422 | createPriceRetentionPolicyResponse503) & {
  headers: Headers;
};

export type createPriceRetentionPolicyResponse = (createPriceRetentionPolicyResponseSuccess | createPriceRetentionPolicyResponseError)

export const getCreatePriceRetentionPolicyUrl = () => {




  return `/api/v1/prices/retention-policies`
}

/**
 * @summary Post Price Retention Policy
 */
export const createPriceRetentionPolicy = async (retentionPolicyInputDTO: RetentionPolicyInputDTO, options?: RequestInit): Promise<createPriceRetentionPolicyResponse> => {

  const res = await fetch(getCreatePriceRetentionPolicyUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(retentionPolicyInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: createPriceRetentionPolicyResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as createPriceRetentionPolicyResponse
}





export const getCreatePriceRetentionPolicyMutationKey = () => ['createPriceRetentionPolicy'] as const;

export const getCreatePriceRetentionPolicyMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createPriceRetentionPolicy>>, TError,CreatePriceRetentionPolicyMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof createPriceRetentionPolicy>>, TError,CreatePriceRetentionPolicyMutationVariables, TContext> => {

const mutationKey = getCreatePriceRetentionPolicyMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof createPriceRetentionPolicy>>, CreatePriceRetentionPolicyMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  createPriceRetentionPolicy(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CreatePriceRetentionPolicyMutationResult = NonNullable<Awaited<ReturnType<typeof createPriceRetentionPolicy>>>
    export type CreatePriceRetentionPolicyMutationBody = RetentionPolicyInputDTO
    export type CreatePriceRetentionPolicyMutationError = void
    export type CreatePriceRetentionPolicyMutationVariables = {data: RetentionPolicyInputDTO}

    /** @summary Post Price Retention Policy */
export const useCreatePriceRetentionPolicy = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createPriceRetentionPolicy>>, TError,CreatePriceRetentionPolicyMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof createPriceRetentionPolicy>>,
        TError,
        CreatePriceRetentionPolicyMutationVariables,
        TContext
      > => {
      return useMutation(getCreatePriceRetentionPolicyMutationOptions(options), queryClient);
    }

export type listOperationBlocksResponse200 = {
  data: OperationBlockResponse[]
  status: 200
}

export type listOperationBlocksResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listOperationBlocksResponseSuccess = (listOperationBlocksResponse200) & {
  headers: Headers;
};
export type listOperationBlocksResponseError = (listOperationBlocksResponse422) & {
  headers: Headers;
};

export type listOperationBlocksResponse = (listOperationBlocksResponseSuccess | listOperationBlocksResponseError)

export const getListOperationBlocksUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {




  return `/api/v1/reconciliation/${environment}/blocks`
}

/**
 * @summary Fetch Operation Blocks
 */
export const listOperationBlocks = async (environment: 'research' | 'simulated' | 'shadow' | 'live', options?: RequestInit): Promise<listOperationBlocksResponse> => {

  const res = await fetch(getListOperationBlocksUrl(environment),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listOperationBlocksResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listOperationBlocksResponse
}





export const getListOperationBlocksQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {
    const queryKey = [
    `/api/v1/reconciliation/${environment}/blocks`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listOperationBlocks>>, HTTPValidationError>;
    }


export const getListOperationBlocksQueryOptions = <TData = Awaited<ReturnType<typeof listOperationBlocks>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOperationBlocks>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListOperationBlocksQueryKey(environment);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listOperationBlocks>>> = ({ signal }) => listOperationBlocks(environment, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listOperationBlocks>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOperationBlocks>>, TError> }
}

export type ListOperationBlocksQueryResult = NonNullable<Awaited<ReturnType<typeof listOperationBlocks>>>
export type ListOperationBlocksQueryError = HTTPValidationError


/** @summary Fetch Operation Blocks */
export function useListOperationBlocks<TData = Awaited<ReturnType<typeof listOperationBlocks>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOperationBlocks>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listOperationBlocks>>,
          TError,
          Awaited<ReturnType<typeof listOperationBlocks>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOperationBlocks>>, TError> }
/** @summary Fetch Operation Blocks */
export function useListOperationBlocks<TData = Awaited<ReturnType<typeof listOperationBlocks>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOperationBlocks>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listOperationBlocks>>,
          TError,
          Awaited<ReturnType<typeof listOperationBlocks>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOperationBlocks>>, TError> }
/** @summary Fetch Operation Blocks */
export function useListOperationBlocks<TData = Awaited<ReturnType<typeof listOperationBlocks>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOperationBlocks>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOperationBlocks>>, TError> }
/** @summary Fetch Operation Blocks */
export function useListOperationBlocks<TData = Awaited<ReturnType<typeof listOperationBlocks>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listOperationBlocks>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOperationBlocks>>, TError> } {

  const queryOptions = getListOperationBlocksQueryOptions(environment,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listOperationBlocks>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listPositionDesignationsResponse200 = {
  data: PositionDesignationResponse[]
  status: 200
}

export type listPositionDesignationsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listPositionDesignationsResponseSuccess = (listPositionDesignationsResponse200) & {
  headers: Headers;
};
export type listPositionDesignationsResponseError = (listPositionDesignationsResponse422) & {
  headers: Headers;
};

export type listPositionDesignationsResponse = (listPositionDesignationsResponseSuccess | listPositionDesignationsResponseError)

export const getListPositionDesignationsUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {




  return `/api/v1/reconciliation/${environment}/designations`
}

/**
 * @summary Fetch Position Designations
 */
export const listPositionDesignations = async (environment: 'research' | 'simulated' | 'shadow' | 'live', options?: RequestInit): Promise<listPositionDesignationsResponse> => {

  const res = await fetch(getListPositionDesignationsUrl(environment),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listPositionDesignationsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listPositionDesignationsResponse
}





export const getListPositionDesignationsQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {
    const queryKey = [
    `/api/v1/reconciliation/${environment}/designations`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listPositionDesignations>>, HTTPValidationError>;
    }


export const getListPositionDesignationsQueryOptions = <TData = Awaited<ReturnType<typeof listPositionDesignations>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPositionDesignations>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListPositionDesignationsQueryKey(environment);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listPositionDesignations>>> = ({ signal }) => listPositionDesignations(environment, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listPositionDesignations>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPositionDesignations>>, TError> }
}

export type ListPositionDesignationsQueryResult = NonNullable<Awaited<ReturnType<typeof listPositionDesignations>>>
export type ListPositionDesignationsQueryError = HTTPValidationError


/** @summary Fetch Position Designations */
export function useListPositionDesignations<TData = Awaited<ReturnType<typeof listPositionDesignations>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPositionDesignations>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPositionDesignations>>,
          TError,
          Awaited<ReturnType<typeof listPositionDesignations>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPositionDesignations>>, TError> }
/** @summary Fetch Position Designations */
export function useListPositionDesignations<TData = Awaited<ReturnType<typeof listPositionDesignations>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPositionDesignations>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPositionDesignations>>,
          TError,
          Awaited<ReturnType<typeof listPositionDesignations>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPositionDesignations>>, TError> }
/** @summary Fetch Position Designations */
export function useListPositionDesignations<TData = Awaited<ReturnType<typeof listPositionDesignations>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPositionDesignations>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPositionDesignations>>, TError> }
/** @summary Fetch Position Designations */
export function useListPositionDesignations<TData = Awaited<ReturnType<typeof listPositionDesignations>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPositionDesignations>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPositionDesignations>>, TError> } {

  const queryOptions = getListPositionDesignationsQueryOptions(environment,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPositionDesignations>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type setPositionDesignationResponse200 = {
  data: PositionDesignationResponse
  status: 200
}

export type setPositionDesignationResponse409 = {
  data: void
  status: 409
}

export type setPositionDesignationResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type setPositionDesignationResponseSuccess = (setPositionDesignationResponse200) & {
  headers: Headers;
};
export type setPositionDesignationResponseError = (setPositionDesignationResponse409 | setPositionDesignationResponse422) & {
  headers: Headers;
};

export type setPositionDesignationResponse = (setPositionDesignationResponseSuccess | setPositionDesignationResponseError)

export const getSetPositionDesignationUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {




  return `/api/v1/reconciliation/${environment}/designations`
}

/**
 * @summary Set Environment Position Designation
 */
export const setPositionDesignation = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    setPositionDesignationRequest: SetPositionDesignationRequest, options?: RequestInit): Promise<setPositionDesignationResponse> => {

  const res = await fetch(getSetPositionDesignationUrl(environment),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(setPositionDesignationRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: setPositionDesignationResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as setPositionDesignationResponse
}





export const getSetPositionDesignationMutationKey = () => ['setPositionDesignation'] as const;

export const getSetPositionDesignationMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof setPositionDesignation>>, TError,SetPositionDesignationMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof setPositionDesignation>>, TError,SetPositionDesignationMutationVariables, TContext> => {

const mutationKey = getSetPositionDesignationMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof setPositionDesignation>>, SetPositionDesignationMutationVariables> = (props) => {
          const {environment,data} = props ?? {};

          return  setPositionDesignation(environment,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type SetPositionDesignationMutationResult = NonNullable<Awaited<ReturnType<typeof setPositionDesignation>>>
    export type SetPositionDesignationMutationBody = SetPositionDesignationRequest
    export type SetPositionDesignationMutationError = void | HTTPValidationError
    export type SetPositionDesignationMutationVariables = {environment: 'research' | 'simulated' | 'shadow' | 'live';data: SetPositionDesignationRequest}

    /** @summary Set Environment Position Designation */
export const useSetPositionDesignation = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof setPositionDesignation>>, TError,SetPositionDesignationMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof setPositionDesignation>>,
        TError,
        SetPositionDesignationMutationVariables,
        TContext
      > => {
      return useMutation(getSetPositionDesignationMutationOptions(options), queryClient);
    }

export type listDiscrepanciesResponse200 = {
  data: DiscrepancyResponse[]
  status: 200
}

export type listDiscrepanciesResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listDiscrepanciesResponseSuccess = (listDiscrepanciesResponse200) & {
  headers: Headers;
};
export type listDiscrepanciesResponseError = (listDiscrepanciesResponse422) & {
  headers: Headers;
};

export type listDiscrepanciesResponse = (listDiscrepanciesResponseSuccess | listDiscrepanciesResponseError)

export const getListDiscrepanciesUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListDiscrepanciesParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/reconciliation/${environment}/discrepancies?${stringifiedParams}` : `/api/v1/reconciliation/${environment}/discrepancies`
}

/**
 * @summary Fetch Discrepancies
 */
export const listDiscrepancies = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListDiscrepanciesParams, options?: RequestInit): Promise<listDiscrepanciesResponse> => {

  const res = await fetch(getListDiscrepanciesUrl(environment,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listDiscrepanciesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listDiscrepanciesResponse
}





export const getListDiscrepanciesQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListDiscrepanciesParams,) => {
    const queryKey = [
    `/api/v1/reconciliation/${environment}/discrepancies`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listDiscrepancies>>, HTTPValidationError>;
    }


export const getListDiscrepanciesQueryOptions = <TData = Awaited<ReturnType<typeof listDiscrepancies>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListDiscrepanciesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listDiscrepancies>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListDiscrepanciesQueryKey(environment,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listDiscrepancies>>> = ({ signal }) => listDiscrepancies(environment,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listDiscrepancies>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listDiscrepancies>>, TError> }
}

export type ListDiscrepanciesQueryResult = NonNullable<Awaited<ReturnType<typeof listDiscrepancies>>>
export type ListDiscrepanciesQueryError = HTTPValidationError


/** @summary Fetch Discrepancies */
export function useListDiscrepancies<TData = Awaited<ReturnType<typeof listDiscrepancies>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: undefined |  ListDiscrepanciesParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listDiscrepancies>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listDiscrepancies>>,
          TError,
          Awaited<ReturnType<typeof listDiscrepancies>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listDiscrepancies>>, TError> }
/** @summary Fetch Discrepancies */
export function useListDiscrepancies<TData = Awaited<ReturnType<typeof listDiscrepancies>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListDiscrepanciesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listDiscrepancies>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listDiscrepancies>>,
          TError,
          Awaited<ReturnType<typeof listDiscrepancies>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listDiscrepancies>>, TError> }
/** @summary Fetch Discrepancies */
export function useListDiscrepancies<TData = Awaited<ReturnType<typeof listDiscrepancies>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListDiscrepanciesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listDiscrepancies>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listDiscrepancies>>, TError> }
/** @summary Fetch Discrepancies */
export function useListDiscrepancies<TData = Awaited<ReturnType<typeof listDiscrepancies>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: ListDiscrepanciesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listDiscrepancies>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listDiscrepancies>>, TError> } {

  const queryOptions = getListDiscrepanciesQueryOptions(environment,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listDiscrepancies>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type recordDiscrepancyEvidenceResponse200 = {
  data: DiscrepancyResponse
  status: 200
}

export type recordDiscrepancyEvidenceResponse404 = {
  data: void
  status: 404
}

export type recordDiscrepancyEvidenceResponse409 = {
  data: void
  status: 409
}

export type recordDiscrepancyEvidenceResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type recordDiscrepancyEvidenceResponseSuccess = (recordDiscrepancyEvidenceResponse200) & {
  headers: Headers;
};
export type recordDiscrepancyEvidenceResponseError = (recordDiscrepancyEvidenceResponse404 | recordDiscrepancyEvidenceResponse409 | recordDiscrepancyEvidenceResponse422) & {
  headers: Headers;
};

export type recordDiscrepancyEvidenceResponse = (recordDiscrepancyEvidenceResponseSuccess | recordDiscrepancyEvidenceResponseError)

export const getRecordDiscrepancyEvidenceUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    discrepancyId: string,) => {




  return `/api/v1/reconciliation/${environment}/discrepancies/${discrepancyId}/evidence`
}

/**
 * @summary Record Environment Discrepancy Evidence
 */
export const recordDiscrepancyEvidence = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    discrepancyId: string,
    recordEvidenceRequest: RecordEvidenceRequest, options?: RequestInit): Promise<recordDiscrepancyEvidenceResponse> => {

  const res = await fetch(getRecordDiscrepancyEvidenceUrl(environment,discrepancyId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(recordEvidenceRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: recordDiscrepancyEvidenceResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as recordDiscrepancyEvidenceResponse
}





export const getRecordDiscrepancyEvidenceMutationKey = () => ['recordDiscrepancyEvidence'] as const;

export const getRecordDiscrepancyEvidenceMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof recordDiscrepancyEvidence>>, TError,RecordDiscrepancyEvidenceMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof recordDiscrepancyEvidence>>, TError,RecordDiscrepancyEvidenceMutationVariables, TContext> => {

const mutationKey = getRecordDiscrepancyEvidenceMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof recordDiscrepancyEvidence>>, RecordDiscrepancyEvidenceMutationVariables> = (props) => {
          const {environment,discrepancyId,data} = props ?? {};

          return  recordDiscrepancyEvidence(environment,discrepancyId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RecordDiscrepancyEvidenceMutationResult = NonNullable<Awaited<ReturnType<typeof recordDiscrepancyEvidence>>>
    export type RecordDiscrepancyEvidenceMutationBody = RecordEvidenceRequest
    export type RecordDiscrepancyEvidenceMutationError = void | HTTPValidationError
    export type RecordDiscrepancyEvidenceMutationVariables = {environment: 'research' | 'simulated' | 'shadow' | 'live';discrepancyId: string;data: RecordEvidenceRequest}

    /** @summary Record Environment Discrepancy Evidence */
export const useRecordDiscrepancyEvidence = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof recordDiscrepancyEvidence>>, TError,RecordDiscrepancyEvidenceMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof recordDiscrepancyEvidence>>,
        TError,
        RecordDiscrepancyEvidenceMutationVariables,
        TContext
      > => {
      return useMutation(getRecordDiscrepancyEvidenceMutationOptions(options), queryClient);
    }

export type upsertFreshnessPolicyResponse200 = {
  data: FreshnessPolicyResponse
  status: 200
}

export type upsertFreshnessPolicyResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type upsertFreshnessPolicyResponseSuccess = (upsertFreshnessPolicyResponse200) & {
  headers: Headers;
};
export type upsertFreshnessPolicyResponseError = (upsertFreshnessPolicyResponse422) & {
  headers: Headers;
};

export type upsertFreshnessPolicyResponse = (upsertFreshnessPolicyResponseSuccess | upsertFreshnessPolicyResponseError)

export const getUpsertFreshnessPolicyUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {




  return `/api/v1/reconciliation/${environment}/freshness-policies`
}

/**
 * @summary Upsert Environment Freshness Policy
 */
export const upsertFreshnessPolicy = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    upsertFreshnessPolicyRequest: UpsertFreshnessPolicyRequest, options?: RequestInit): Promise<upsertFreshnessPolicyResponse> => {

  const res = await fetch(getUpsertFreshnessPolicyUrl(environment),
  {
    ...options,
    method: 'PUT',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(upsertFreshnessPolicyRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: upsertFreshnessPolicyResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as upsertFreshnessPolicyResponse
}





export const getUpsertFreshnessPolicyMutationKey = () => ['upsertFreshnessPolicy'] as const;

export const getUpsertFreshnessPolicyMutationOptions = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof upsertFreshnessPolicy>>, TError,UpsertFreshnessPolicyMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof upsertFreshnessPolicy>>, TError,UpsertFreshnessPolicyMutationVariables, TContext> => {

const mutationKey = getUpsertFreshnessPolicyMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof upsertFreshnessPolicy>>, UpsertFreshnessPolicyMutationVariables> = (props) => {
          const {environment,data} = props ?? {};

          return  upsertFreshnessPolicy(environment,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type UpsertFreshnessPolicyMutationResult = NonNullable<Awaited<ReturnType<typeof upsertFreshnessPolicy>>>
    export type UpsertFreshnessPolicyMutationBody = UpsertFreshnessPolicyRequest
    export type UpsertFreshnessPolicyMutationError = HTTPValidationError
    export type UpsertFreshnessPolicyMutationVariables = {environment: 'research' | 'simulated' | 'shadow' | 'live';data: UpsertFreshnessPolicyRequest}

    /** @summary Upsert Environment Freshness Policy */
export const useUpsertFreshnessPolicy = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof upsertFreshnessPolicy>>, TError,UpsertFreshnessPolicyMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof upsertFreshnessPolicy>>,
        TError,
        UpsertFreshnessPolicyMutationVariables,
        TContext
      > => {
      return useMutation(getUpsertFreshnessPolicyMutationOptions(options), queryClient);
    }

export type checkOperationGateResponse200 = {
  data: OperationGateResponse
  status: 200
}

export type checkOperationGateResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type checkOperationGateResponseSuccess = (checkOperationGateResponse200) & {
  headers: Headers;
};
export type checkOperationGateResponseError = (checkOperationGateResponse422) & {
  headers: Headers;
};

export type checkOperationGateResponse = (checkOperationGateResponseSuccess | checkOperationGateResponseError)

export const getCheckOperationGateUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {




  return `/api/v1/reconciliation/${environment}/gate`
}

/**
 * @summary Check Environment Operation Gate
 */
export const checkOperationGate = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    operationGateRequest: OperationGateRequest, options?: RequestInit): Promise<checkOperationGateResponse> => {

  const res = await fetch(getCheckOperationGateUrl(environment),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(operationGateRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: checkOperationGateResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as checkOperationGateResponse
}





export const getCheckOperationGateMutationKey = () => ['checkOperationGate'] as const;

export const getCheckOperationGateMutationOptions = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof checkOperationGate>>, TError,CheckOperationGateMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof checkOperationGate>>, TError,CheckOperationGateMutationVariables, TContext> => {

const mutationKey = getCheckOperationGateMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof checkOperationGate>>, CheckOperationGateMutationVariables> = (props) => {
          const {environment,data} = props ?? {};

          return  checkOperationGate(environment,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CheckOperationGateMutationResult = NonNullable<Awaited<ReturnType<typeof checkOperationGate>>>
    export type CheckOperationGateMutationBody = OperationGateRequest
    export type CheckOperationGateMutationError = HTTPValidationError
    export type CheckOperationGateMutationVariables = {environment: 'research' | 'simulated' | 'shadow' | 'live';data: OperationGateRequest}

    /** @summary Check Environment Operation Gate */
export const useCheckOperationGate = <TError = HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof checkOperationGate>>, TError,CheckOperationGateMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof checkOperationGate>>,
        TError,
        CheckOperationGateMutationVariables,
        TContext
      > => {
      return useMutation(getCheckOperationGateMutationOptions(options), queryClient);
    }

export type listPlanInvalidationsResponse200 = {
  data: PlanInvalidationResponse[]
  status: 200
}

export type listPlanInvalidationsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listPlanInvalidationsResponseSuccess = (listPlanInvalidationsResponse200) & {
  headers: Headers;
};
export type listPlanInvalidationsResponseError = (listPlanInvalidationsResponse422) & {
  headers: Headers;
};

export type listPlanInvalidationsResponse = (listPlanInvalidationsResponseSuccess | listPlanInvalidationsResponseError)

export const getListPlanInvalidationsUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {




  return `/api/v1/reconciliation/${environment}/invalidations`
}

/**
 * @summary Fetch Plan Invalidations
 */
export const listPlanInvalidations = async (environment: 'research' | 'simulated' | 'shadow' | 'live', options?: RequestInit): Promise<listPlanInvalidationsResponse> => {

  const res = await fetch(getListPlanInvalidationsUrl(environment),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listPlanInvalidationsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listPlanInvalidationsResponse
}





export const getListPlanInvalidationsQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {
    const queryKey = [
    `/api/v1/reconciliation/${environment}/invalidations`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listPlanInvalidations>>, HTTPValidationError>;
    }


export const getListPlanInvalidationsQueryOptions = <TData = Awaited<ReturnType<typeof listPlanInvalidations>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPlanInvalidations>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListPlanInvalidationsQueryKey(environment);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listPlanInvalidations>>> = ({ signal }) => listPlanInvalidations(environment, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listPlanInvalidations>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPlanInvalidations>>, TError> }
}

export type ListPlanInvalidationsQueryResult = NonNullable<Awaited<ReturnType<typeof listPlanInvalidations>>>
export type ListPlanInvalidationsQueryError = HTTPValidationError


/** @summary Fetch Plan Invalidations */
export function useListPlanInvalidations<TData = Awaited<ReturnType<typeof listPlanInvalidations>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPlanInvalidations>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPlanInvalidations>>,
          TError,
          Awaited<ReturnType<typeof listPlanInvalidations>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPlanInvalidations>>, TError> }
/** @summary Fetch Plan Invalidations */
export function useListPlanInvalidations<TData = Awaited<ReturnType<typeof listPlanInvalidations>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPlanInvalidations>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listPlanInvalidations>>,
          TError,
          Awaited<ReturnType<typeof listPlanInvalidations>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPlanInvalidations>>, TError> }
/** @summary Fetch Plan Invalidations */
export function useListPlanInvalidations<TData = Awaited<ReturnType<typeof listPlanInvalidations>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPlanInvalidations>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPlanInvalidations>>, TError> }
/** @summary Fetch Plan Invalidations */
export function useListPlanInvalidations<TData = Awaited<ReturnType<typeof listPlanInvalidations>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listPlanInvalidations>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPlanInvalidations>>, TError> } {

  const queryOptions = getListPlanInvalidationsQueryOptions(environment,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listPlanInvalidations>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type checkFinancialInvariantsResponse200 = {
  data: InvariantCheckResponse[]
  status: 200
}

export type checkFinancialInvariantsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type checkFinancialInvariantsResponseSuccess = (checkFinancialInvariantsResponse200) & {
  headers: Headers;
};
export type checkFinancialInvariantsResponseError = (checkFinancialInvariantsResponse422) & {
  headers: Headers;
};

export type checkFinancialInvariantsResponse = (checkFinancialInvariantsResponseSuccess | checkFinancialInvariantsResponseError)

export const getCheckFinancialInvariantsUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: CheckFinancialInvariantsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/reconciliation/${environment}/invariants?${stringifiedParams}` : `/api/v1/reconciliation/${environment}/invariants`
}

/**
 * @summary Check Environment Invariants
 */
export const checkFinancialInvariants = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: CheckFinancialInvariantsParams, options?: RequestInit): Promise<checkFinancialInvariantsResponse> => {

  const res = await fetch(getCheckFinancialInvariantsUrl(environment,params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: checkFinancialInvariantsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as checkFinancialInvariantsResponse
}





export const getCheckFinancialInvariantsQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',
    params?: CheckFinancialInvariantsParams,) => {
    const queryKey = [
    `/api/v1/reconciliation/${environment}/invariants`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof checkFinancialInvariants>>, HTTPValidationError>;
    }


export const getCheckFinancialInvariantsQueryOptions = <TData = Awaited<ReturnType<typeof checkFinancialInvariants>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: CheckFinancialInvariantsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof checkFinancialInvariants>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getCheckFinancialInvariantsQueryKey(environment,params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof checkFinancialInvariants>>> = ({ signal }) => checkFinancialInvariants(environment,params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof checkFinancialInvariants>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof checkFinancialInvariants>>, TError> }
}

export type CheckFinancialInvariantsQueryResult = NonNullable<Awaited<ReturnType<typeof checkFinancialInvariants>>>
export type CheckFinancialInvariantsQueryError = HTTPValidationError


/** @summary Check Environment Invariants */
export function useCheckFinancialInvariants<TData = Awaited<ReturnType<typeof checkFinancialInvariants>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: CheckFinancialInvariantsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof checkFinancialInvariants>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof checkFinancialInvariants>>,
          TError,
          Awaited<ReturnType<typeof checkFinancialInvariants>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof checkFinancialInvariants>>, TError> }
/** @summary Check Environment Invariants */
export function useCheckFinancialInvariants<TData = Awaited<ReturnType<typeof checkFinancialInvariants>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: CheckFinancialInvariantsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof checkFinancialInvariants>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof checkFinancialInvariants>>,
          TError,
          Awaited<ReturnType<typeof checkFinancialInvariants>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof checkFinancialInvariants>>, TError> }
/** @summary Check Environment Invariants */
export function useCheckFinancialInvariants<TData = Awaited<ReturnType<typeof checkFinancialInvariants>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: CheckFinancialInvariantsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof checkFinancialInvariants>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof checkFinancialInvariants>>, TError> }
/** @summary Check Environment Invariants */
export function useCheckFinancialInvariants<TData = Awaited<ReturnType<typeof checkFinancialInvariants>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live',
    params: CheckFinancialInvariantsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof checkFinancialInvariants>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof checkFinancialInvariants>>, TError> } {

  const queryOptions = getCheckFinancialInvariantsQueryOptions(environment,params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof checkFinancialInvariants>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type runReconciliationResponse200 = {
  data: ReconciliationRunResponse
  status: 200
}

export type runReconciliationResponse409 = {
  data: void
  status: 409
}

export type runReconciliationResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type runReconciliationResponseSuccess = (runReconciliationResponse200) & {
  headers: Headers;
};
export type runReconciliationResponseError = (runReconciliationResponse409 | runReconciliationResponse422) & {
  headers: Headers;
};

export type runReconciliationResponse = (runReconciliationResponseSuccess | runReconciliationResponseError)

export const getRunReconciliationUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {




  return `/api/v1/reconciliation/${environment}/run`
}

/**
 * @summary Run Environment Reconciliation
 */
export const runReconciliation = async (environment: 'research' | 'simulated' | 'shadow' | 'live',
    runReconciliationRequest: RunReconciliationRequest, options?: RequestInit): Promise<runReconciliationResponse> => {

  const res = await fetch(getRunReconciliationUrl(environment),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(runReconciliationRequest)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: runReconciliationResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as runReconciliationResponse
}





export const getRunReconciliationMutationKey = () => ['runReconciliation'] as const;

export const getRunReconciliationMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof runReconciliation>>, TError,RunReconciliationMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof runReconciliation>>, TError,RunReconciliationMutationVariables, TContext> => {

const mutationKey = getRunReconciliationMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof runReconciliation>>, RunReconciliationMutationVariables> = (props) => {
          const {environment,data} = props ?? {};

          return  runReconciliation(environment,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RunReconciliationMutationResult = NonNullable<Awaited<ReturnType<typeof runReconciliation>>>
    export type RunReconciliationMutationBody = RunReconciliationRequest
    export type RunReconciliationMutationError = void | HTTPValidationError
    export type RunReconciliationMutationVariables = {environment: 'research' | 'simulated' | 'shadow' | 'live';data: RunReconciliationRequest}

    /** @summary Run Environment Reconciliation */
export const useRunReconciliation = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof runReconciliation>>, TError,RunReconciliationMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof runReconciliation>>,
        TError,
        RunReconciliationMutationVariables,
        TContext
      > => {
      return useMutation(getRunReconciliationMutationOptions(options), queryClient);
    }

export type listReconciliationRunsResponse200 = {
  data: ReconciliationRunResponse[]
  status: 200
}

export type listReconciliationRunsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listReconciliationRunsResponseSuccess = (listReconciliationRunsResponse200) & {
  headers: Headers;
};
export type listReconciliationRunsResponseError = (listReconciliationRunsResponse422) & {
  headers: Headers;
};

export type listReconciliationRunsResponse = (listReconciliationRunsResponseSuccess | listReconciliationRunsResponseError)

export const getListReconciliationRunsUrl = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {




  return `/api/v1/reconciliation/${environment}/runs`
}

/**
 * @summary Fetch Reconciliation Runs
 */
export const listReconciliationRuns = async (environment: 'research' | 'simulated' | 'shadow' | 'live', options?: RequestInit): Promise<listReconciliationRunsResponse> => {

  const res = await fetch(getListReconciliationRunsUrl(environment),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listReconciliationRunsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listReconciliationRunsResponse
}





export const getListReconciliationRunsQueryKey = (environment: 'research' | 'simulated' | 'shadow' | 'live',) => {
    const queryKey = [
    `/api/v1/reconciliation/${environment}/runs`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listReconciliationRuns>>, HTTPValidationError>;
    }


export const getListReconciliationRunsQueryOptions = <TData = Awaited<ReturnType<typeof listReconciliationRuns>>, TError = HTTPValidationError>(environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listReconciliationRuns>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListReconciliationRunsQueryKey(environment);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listReconciliationRuns>>> = ({ signal }) => listReconciliationRuns(environment, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: environment !== null && environment !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listReconciliationRuns>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listReconciliationRuns>>, TError> }
}

export type ListReconciliationRunsQueryResult = NonNullable<Awaited<ReturnType<typeof listReconciliationRuns>>>
export type ListReconciliationRunsQueryError = HTTPValidationError


/** @summary Fetch Reconciliation Runs */
export function useListReconciliationRuns<TData = Awaited<ReturnType<typeof listReconciliationRuns>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listReconciliationRuns>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listReconciliationRuns>>,
          TError,
          Awaited<ReturnType<typeof listReconciliationRuns>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listReconciliationRuns>>, TError> }
/** @summary Fetch Reconciliation Runs */
export function useListReconciliationRuns<TData = Awaited<ReturnType<typeof listReconciliationRuns>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listReconciliationRuns>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listReconciliationRuns>>,
          TError,
          Awaited<ReturnType<typeof listReconciliationRuns>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listReconciliationRuns>>, TError> }
/** @summary Fetch Reconciliation Runs */
export function useListReconciliationRuns<TData = Awaited<ReturnType<typeof listReconciliationRuns>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listReconciliationRuns>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listReconciliationRuns>>, TError> }
/** @summary Fetch Reconciliation Runs */
export function useListReconciliationRuns<TData = Awaited<ReturnType<typeof listReconciliationRuns>>, TError = HTTPValidationError>(
 environment: 'research' | 'simulated' | 'shadow' | 'live', options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listReconciliationRuns>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listReconciliationRuns>>, TError> } {

  const queryOptions = getListReconciliationRunsQueryOptions(environment,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listReconciliationRuns>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listRecoveryAuditEventsResponse200 = {
  data: RecoveryAuditEventDTO[]
  status: 200
}

export type listRecoveryAuditEventsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listRecoveryAuditEventsResponse503 = {
  data: void
  status: 503
}

export type listRecoveryAuditEventsResponseSuccess = (listRecoveryAuditEventsResponse200) & {
  headers: Headers;
};
export type listRecoveryAuditEventsResponseError = (listRecoveryAuditEventsResponse422 | listRecoveryAuditEventsResponse503) & {
  headers: Headers;
};

export type listRecoveryAuditEventsResponse = (listRecoveryAuditEventsResponseSuccess | listRecoveryAuditEventsResponseError)

export const getListRecoveryAuditEventsUrl = (params?: ListRecoveryAuditEventsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/recovery/audit-events?${stringifiedParams}` : `/api/v1/recovery/audit-events`
}

/**
 * @summary Get Recovery Audit Events Route
 */
export const listRecoveryAuditEvents = async (params?: ListRecoveryAuditEventsParams, options?: RequestInit): Promise<listRecoveryAuditEventsResponse> => {

  const res = await fetch(getListRecoveryAuditEventsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listRecoveryAuditEventsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listRecoveryAuditEventsResponse
}





export const getListRecoveryAuditEventsQueryKey = (params?: ListRecoveryAuditEventsParams,) => {
    const queryKey = [
    `/api/v1/recovery/audit-events`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listRecoveryAuditEvents>>, HTTPValidationError | void>;
    }


export const getListRecoveryAuditEventsQueryOptions = <TData = Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError = HTTPValidationError | void>(params?: ListRecoveryAuditEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListRecoveryAuditEventsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listRecoveryAuditEvents>>> = ({ signal }) => listRecoveryAuditEvents(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError> }
}

export type ListRecoveryAuditEventsQueryResult = NonNullable<Awaited<ReturnType<typeof listRecoveryAuditEvents>>>
export type ListRecoveryAuditEventsQueryError = HTTPValidationError | void


/** @summary Get Recovery Audit Events Route */
export function useListRecoveryAuditEvents<TData = Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError = HTTPValidationError | void>(
 params: undefined |  ListRecoveryAuditEventsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listRecoveryAuditEvents>>,
          TError,
          Awaited<ReturnType<typeof listRecoveryAuditEvents>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError> }
/** @summary Get Recovery Audit Events Route */
export function useListRecoveryAuditEvents<TData = Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError = HTTPValidationError | void>(
 params?: ListRecoveryAuditEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listRecoveryAuditEvents>>,
          TError,
          Awaited<ReturnType<typeof listRecoveryAuditEvents>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError> }
/** @summary Get Recovery Audit Events Route */
export function useListRecoveryAuditEvents<TData = Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError = HTTPValidationError | void>(
 params?: ListRecoveryAuditEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError> }
/** @summary Get Recovery Audit Events Route */
export function useListRecoveryAuditEvents<TData = Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError = HTTPValidationError | void>(
 params?: ListRecoveryAuditEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError> } {

  const queryOptions = getListRecoveryAuditEventsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listRecoveryAuditEvents>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listBackupsResponse200 = {
  data: BackupRecordDTO[]
  status: 200
}

export type listBackupsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listBackupsResponse503 = {
  data: void
  status: 503
}

export type listBackupsResponseSuccess = (listBackupsResponse200) & {
  headers: Headers;
};
export type listBackupsResponseError = (listBackupsResponse422 | listBackupsResponse503) & {
  headers: Headers;
};

export type listBackupsResponse = (listBackupsResponseSuccess | listBackupsResponseError)

export const getListBackupsUrl = (params?: ListBackupsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/recovery/backups?${stringifiedParams}` : `/api/v1/recovery/backups`
}

/**
 * @summary Get Backups Route
 */
export const listBackups = async (params?: ListBackupsParams, options?: RequestInit): Promise<listBackupsResponse> => {

  const res = await fetch(getListBackupsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listBackupsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listBackupsResponse
}





export const getListBackupsQueryKey = (params?: ListBackupsParams,) => {
    const queryKey = [
    `/api/v1/recovery/backups`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listBackups>>, HTTPValidationError | void>;
    }


export const getListBackupsQueryOptions = <TData = Awaited<ReturnType<typeof listBackups>>, TError = HTTPValidationError | void>(params?: ListBackupsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listBackups>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListBackupsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listBackups>>> = ({ signal }) => listBackups(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listBackups>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listBackups>>, TError> }
}

export type ListBackupsQueryResult = NonNullable<Awaited<ReturnType<typeof listBackups>>>
export type ListBackupsQueryError = HTTPValidationError | void


/** @summary Get Backups Route */
export function useListBackups<TData = Awaited<ReturnType<typeof listBackups>>, TError = HTTPValidationError | void>(
 params: undefined |  ListBackupsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listBackups>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listBackups>>,
          TError,
          Awaited<ReturnType<typeof listBackups>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listBackups>>, TError> }
/** @summary Get Backups Route */
export function useListBackups<TData = Awaited<ReturnType<typeof listBackups>>, TError = HTTPValidationError | void>(
 params?: ListBackupsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listBackups>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listBackups>>,
          TError,
          Awaited<ReturnType<typeof listBackups>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listBackups>>, TError> }
/** @summary Get Backups Route */
export function useListBackups<TData = Awaited<ReturnType<typeof listBackups>>, TError = HTTPValidationError | void>(
 params?: ListBackupsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listBackups>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listBackups>>, TError> }
/** @summary Get Backups Route */
export function useListBackups<TData = Awaited<ReturnType<typeof listBackups>>, TError = HTTPValidationError | void>(
 params?: ListBackupsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listBackups>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listBackups>>, TError> } {

  const queryOptions = getListBackupsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listBackups>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type createEncryptedBackupResponse200 = {
  data: BackupRecordDTO
  status: 200
}

export type createEncryptedBackupResponse422 = {
  data: void
  status: 422
}

export type createEncryptedBackupResponse503 = {
  data: void
  status: 503
}

export type createEncryptedBackupResponseSuccess = (createEncryptedBackupResponse200) & {
  headers: Headers;
};
export type createEncryptedBackupResponseError = (createEncryptedBackupResponse422 | createEncryptedBackupResponse503) & {
  headers: Headers;
};

export type createEncryptedBackupResponse = (createEncryptedBackupResponseSuccess | createEncryptedBackupResponseError)

export const getCreateEncryptedBackupUrl = () => {




  return `/api/v1/recovery/backups`
}

/**
 * @summary Post Create Backup Route
 */
export const createEncryptedBackup = async (createBackupRequestDTO: CreateBackupRequestDTO, options?: RequestInit): Promise<createEncryptedBackupResponse> => {

  const res = await fetch(getCreateEncryptedBackupUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(createBackupRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: createEncryptedBackupResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as createEncryptedBackupResponse
}





export const getCreateEncryptedBackupMutationKey = () => ['createEncryptedBackup'] as const;

export const getCreateEncryptedBackupMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createEncryptedBackup>>, TError,CreateEncryptedBackupMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof createEncryptedBackup>>, TError,CreateEncryptedBackupMutationVariables, TContext> => {

const mutationKey = getCreateEncryptedBackupMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof createEncryptedBackup>>, CreateEncryptedBackupMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  createEncryptedBackup(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CreateEncryptedBackupMutationResult = NonNullable<Awaited<ReturnType<typeof createEncryptedBackup>>>
    export type CreateEncryptedBackupMutationBody = CreateBackupRequestDTO
    export type CreateEncryptedBackupMutationError = void
    export type CreateEncryptedBackupMutationVariables = {data: CreateBackupRequestDTO}

    /** @summary Post Create Backup Route */
export const useCreateEncryptedBackup = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createEncryptedBackup>>, TError,CreateEncryptedBackupMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof createEncryptedBackup>>,
        TError,
        CreateEncryptedBackupMutationVariables,
        TContext
      > => {
      return useMutation(getCreateEncryptedBackupMutationOptions(options), queryClient);
    }

export type verifyBackupManifestResponse200 = {
  data: BackupRecordDTO
  status: 200
}

export type verifyBackupManifestResponse404 = {
  data: void
  status: 404
}

export type verifyBackupManifestResponse422 = {
  data: void
  status: 422
}

export type verifyBackupManifestResponse503 = {
  data: void
  status: 503
}

export type verifyBackupManifestResponseSuccess = (verifyBackupManifestResponse200) & {
  headers: Headers;
};
export type verifyBackupManifestResponseError = (verifyBackupManifestResponse404 | verifyBackupManifestResponse422 | verifyBackupManifestResponse503) & {
  headers: Headers;
};

export type verifyBackupManifestResponse = (verifyBackupManifestResponseSuccess | verifyBackupManifestResponseError)

export const getVerifyBackupManifestUrl = (backupId: string,) => {




  return `/api/v1/recovery/backups/${backupId}/verify`
}

/**
 * @summary Post Verify Backup Route
 */
export const verifyBackupManifest = async (backupId: string, options?: RequestInit): Promise<verifyBackupManifestResponse> => {

  const res = await fetch(getVerifyBackupManifestUrl(backupId),
  {
    ...options,
    method: 'POST'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: verifyBackupManifestResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as verifyBackupManifestResponse
}





export const getVerifyBackupManifestMutationKey = () => ['verifyBackupManifest'] as const;

export const getVerifyBackupManifestMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof verifyBackupManifest>>, TError,VerifyBackupManifestMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof verifyBackupManifest>>, TError,VerifyBackupManifestMutationVariables, TContext> => {

const mutationKey = getVerifyBackupManifestMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof verifyBackupManifest>>, VerifyBackupManifestMutationVariables> = (props) => {
          const {backupId} = props ?? {};

          return  verifyBackupManifest(backupId,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type VerifyBackupManifestMutationResult = NonNullable<Awaited<ReturnType<typeof verifyBackupManifest>>>

    export type VerifyBackupManifestMutationError = void
    export type VerifyBackupManifestMutationVariables = {backupId: string}

    /** @summary Post Verify Backup Route */
export const useVerifyBackupManifest = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof verifyBackupManifest>>, TError,VerifyBackupManifestMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof verifyBackupManifest>>,
        TError,
        VerifyBackupManifestMutationVariables,
        TContext
      > => {
      return useMutation(getVerifyBackupManifestMutationOptions(options), queryClient);
    }

export type listDeploymentGatesResponse200 = {
  data: DeploymentGateDTO[]
  status: 200
}

export type listDeploymentGatesResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listDeploymentGatesResponse503 = {
  data: void
  status: 503
}

export type listDeploymentGatesResponseSuccess = (listDeploymentGatesResponse200) & {
  headers: Headers;
};
export type listDeploymentGatesResponseError = (listDeploymentGatesResponse422 | listDeploymentGatesResponse503) & {
  headers: Headers;
};

export type listDeploymentGatesResponse = (listDeploymentGatesResponseSuccess | listDeploymentGatesResponseError)

export const getListDeploymentGatesUrl = (params?: ListDeploymentGatesParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/recovery/deployment-gates?${stringifiedParams}` : `/api/v1/recovery/deployment-gates`
}

/**
 * @summary Get Deployment Gates Route
 */
export const listDeploymentGates = async (params?: ListDeploymentGatesParams, options?: RequestInit): Promise<listDeploymentGatesResponse> => {

  const res = await fetch(getListDeploymentGatesUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listDeploymentGatesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listDeploymentGatesResponse
}





export const getListDeploymentGatesQueryKey = (params?: ListDeploymentGatesParams,) => {
    const queryKey = [
    `/api/v1/recovery/deployment-gates`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listDeploymentGates>>, HTTPValidationError | void>;
    }


export const getListDeploymentGatesQueryOptions = <TData = Awaited<ReturnType<typeof listDeploymentGates>>, TError = HTTPValidationError | void>(params?: ListDeploymentGatesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listDeploymentGates>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListDeploymentGatesQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listDeploymentGates>>> = ({ signal }) => listDeploymentGates(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listDeploymentGates>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listDeploymentGates>>, TError> }
}

export type ListDeploymentGatesQueryResult = NonNullable<Awaited<ReturnType<typeof listDeploymentGates>>>
export type ListDeploymentGatesQueryError = HTTPValidationError | void


/** @summary Get Deployment Gates Route */
export function useListDeploymentGates<TData = Awaited<ReturnType<typeof listDeploymentGates>>, TError = HTTPValidationError | void>(
 params: undefined |  ListDeploymentGatesParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listDeploymentGates>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listDeploymentGates>>,
          TError,
          Awaited<ReturnType<typeof listDeploymentGates>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listDeploymentGates>>, TError> }
/** @summary Get Deployment Gates Route */
export function useListDeploymentGates<TData = Awaited<ReturnType<typeof listDeploymentGates>>, TError = HTTPValidationError | void>(
 params?: ListDeploymentGatesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listDeploymentGates>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listDeploymentGates>>,
          TError,
          Awaited<ReturnType<typeof listDeploymentGates>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listDeploymentGates>>, TError> }
/** @summary Get Deployment Gates Route */
export function useListDeploymentGates<TData = Awaited<ReturnType<typeof listDeploymentGates>>, TError = HTTPValidationError | void>(
 params?: ListDeploymentGatesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listDeploymentGates>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listDeploymentGates>>, TError> }
/** @summary Get Deployment Gates Route */
export function useListDeploymentGates<TData = Awaited<ReturnType<typeof listDeploymentGates>>, TError = HTTPValidationError | void>(
 params?: ListDeploymentGatesParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listDeploymentGates>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listDeploymentGates>>, TError> } {

  const queryOptions = getListDeploymentGatesQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listDeploymentGates>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type createDeploymentGateResponse200 = {
  data: DeploymentGateDTO
  status: 200
}

export type createDeploymentGateResponse422 = {
  data: void
  status: 422
}

export type createDeploymentGateResponse503 = {
  data: void
  status: 503
}

export type createDeploymentGateResponseSuccess = (createDeploymentGateResponse200) & {
  headers: Headers;
};
export type createDeploymentGateResponseError = (createDeploymentGateResponse422 | createDeploymentGateResponse503) & {
  headers: Headers;
};

export type createDeploymentGateResponse = (createDeploymentGateResponseSuccess | createDeploymentGateResponseError)

export const getCreateDeploymentGateUrl = () => {




  return `/api/v1/recovery/deployment-gates`
}

/**
 * @summary Post Create Deployment Gate Route
 */
export const createDeploymentGate = async (createDeploymentGateRequestDTO: CreateDeploymentGateRequestDTO, options?: RequestInit): Promise<createDeploymentGateResponse> => {

  const res = await fetch(getCreateDeploymentGateUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(createDeploymentGateRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: createDeploymentGateResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as createDeploymentGateResponse
}





export const getCreateDeploymentGateMutationKey = () => ['createDeploymentGate'] as const;

export const getCreateDeploymentGateMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createDeploymentGate>>, TError,CreateDeploymentGateMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof createDeploymentGate>>, TError,CreateDeploymentGateMutationVariables, TContext> => {

const mutationKey = getCreateDeploymentGateMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof createDeploymentGate>>, CreateDeploymentGateMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  createDeploymentGate(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CreateDeploymentGateMutationResult = NonNullable<Awaited<ReturnType<typeof createDeploymentGate>>>
    export type CreateDeploymentGateMutationBody = CreateDeploymentGateRequestDTO
    export type CreateDeploymentGateMutationError = void
    export type CreateDeploymentGateMutationVariables = {data: CreateDeploymentGateRequestDTO}

    /** @summary Post Create Deployment Gate Route */
export const useCreateDeploymentGate = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createDeploymentGate>>, TError,CreateDeploymentGateMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof createDeploymentGate>>,
        TError,
        CreateDeploymentGateMutationVariables,
        TContext
      > => {
      return useMutation(getCreateDeploymentGateMutationOptions(options), queryClient);
    }

export type approveDeploymentGateResponse200 = {
  data: DeploymentGateDTO
  status: 200
}

export type approveDeploymentGateResponse422 = {
  data: void
  status: 422
}

export type approveDeploymentGateResponse503 = {
  data: void
  status: 503
}

export type approveDeploymentGateResponseSuccess = (approveDeploymentGateResponse200) & {
  headers: Headers;
};
export type approveDeploymentGateResponseError = (approveDeploymentGateResponse422 | approveDeploymentGateResponse503) & {
  headers: Headers;
};

export type approveDeploymentGateResponse = (approveDeploymentGateResponseSuccess | approveDeploymentGateResponseError)

export const getApproveDeploymentGateUrl = (gateId: string,) => {




  return `/api/v1/recovery/deployment-gates/${gateId}/approve`
}

/**
 * @summary Post Approve Deployment Gate Route
 */
export const approveDeploymentGate = async (gateId: string,
    approveDeploymentGateRequestDTO: ApproveDeploymentGateRequestDTO, options?: RequestInit): Promise<approveDeploymentGateResponse> => {

  const res = await fetch(getApproveDeploymentGateUrl(gateId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(approveDeploymentGateRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: approveDeploymentGateResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as approveDeploymentGateResponse
}





export const getApproveDeploymentGateMutationKey = () => ['approveDeploymentGate'] as const;

export const getApproveDeploymentGateMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof approveDeploymentGate>>, TError,ApproveDeploymentGateMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof approveDeploymentGate>>, TError,ApproveDeploymentGateMutationVariables, TContext> => {

const mutationKey = getApproveDeploymentGateMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof approveDeploymentGate>>, ApproveDeploymentGateMutationVariables> = (props) => {
          const {gateId,data} = props ?? {};

          return  approveDeploymentGate(gateId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ApproveDeploymentGateMutationResult = NonNullable<Awaited<ReturnType<typeof approveDeploymentGate>>>
    export type ApproveDeploymentGateMutationBody = ApproveDeploymentGateRequestDTO
    export type ApproveDeploymentGateMutationError = void
    export type ApproveDeploymentGateMutationVariables = {gateId: string;data: ApproveDeploymentGateRequestDTO}

    /** @summary Post Approve Deployment Gate Route */
export const useApproveDeploymentGate = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof approveDeploymentGate>>, TError,ApproveDeploymentGateMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof approveDeploymentGate>>,
        TError,
        ApproveDeploymentGateMutationVariables,
        TContext
      > => {
      return useMutation(getApproveDeploymentGateMutationOptions(options), queryClient);
    }

export type markDeploymentDrainedResponse200 = {
  data: DeploymentGateDTO
  status: 200
}

export type markDeploymentDrainedResponse422 = {
  data: void
  status: 422
}

export type markDeploymentDrainedResponse503 = {
  data: void
  status: 503
}

export type markDeploymentDrainedResponseSuccess = (markDeploymentDrainedResponse200) & {
  headers: Headers;
};
export type markDeploymentDrainedResponseError = (markDeploymentDrainedResponse422 | markDeploymentDrainedResponse503) & {
  headers: Headers;
};

export type markDeploymentDrainedResponse = (markDeploymentDrainedResponseSuccess | markDeploymentDrainedResponseError)

export const getMarkDeploymentDrainedUrl = (gateId: string,) => {




  return `/api/v1/recovery/deployment-gates/${gateId}/drain`
}

/**
 * @summary Post Drain Deployment Gate Route
 */
export const markDeploymentDrained = async (gateId: string, options?: RequestInit): Promise<markDeploymentDrainedResponse> => {

  const res = await fetch(getMarkDeploymentDrainedUrl(gateId),
  {
    ...options,
    method: 'POST'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: markDeploymentDrainedResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as markDeploymentDrainedResponse
}





export const getMarkDeploymentDrainedMutationKey = () => ['markDeploymentDrained'] as const;

export const getMarkDeploymentDrainedMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof markDeploymentDrained>>, TError,MarkDeploymentDrainedMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof markDeploymentDrained>>, TError,MarkDeploymentDrainedMutationVariables, TContext> => {

const mutationKey = getMarkDeploymentDrainedMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof markDeploymentDrained>>, MarkDeploymentDrainedMutationVariables> = (props) => {
          const {gateId} = props ?? {};

          return  markDeploymentDrained(gateId,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type MarkDeploymentDrainedMutationResult = NonNullable<Awaited<ReturnType<typeof markDeploymentDrained>>>

    export type MarkDeploymentDrainedMutationError = void
    export type MarkDeploymentDrainedMutationVariables = {gateId: string}

    /** @summary Post Drain Deployment Gate Route */
export const useMarkDeploymentDrained = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof markDeploymentDrained>>, TError,MarkDeploymentDrainedMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof markDeploymentDrained>>,
        TError,
        MarkDeploymentDrainedMutationVariables,
        TContext
      > => {
      return useMutation(getMarkDeploymentDrainedMutationOptions(options), queryClient);
    }

export type listRestoreDrillsResponse200 = {
  data: RestoreDrillDTO[]
  status: 200
}

export type listRestoreDrillsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listRestoreDrillsResponse503 = {
  data: void
  status: 503
}

export type listRestoreDrillsResponseSuccess = (listRestoreDrillsResponse200) & {
  headers: Headers;
};
export type listRestoreDrillsResponseError = (listRestoreDrillsResponse422 | listRestoreDrillsResponse503) & {
  headers: Headers;
};

export type listRestoreDrillsResponse = (listRestoreDrillsResponseSuccess | listRestoreDrillsResponseError)

export const getListRestoreDrillsUrl = (params?: ListRestoreDrillsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/recovery/drills?${stringifiedParams}` : `/api/v1/recovery/drills`
}

/**
 * @summary Get Restore Drills Route
 */
export const listRestoreDrills = async (params?: ListRestoreDrillsParams, options?: RequestInit): Promise<listRestoreDrillsResponse> => {

  const res = await fetch(getListRestoreDrillsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listRestoreDrillsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listRestoreDrillsResponse
}





export const getListRestoreDrillsQueryKey = (params?: ListRestoreDrillsParams,) => {
    const queryKey = [
    `/api/v1/recovery/drills`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listRestoreDrills>>, HTTPValidationError | void>;
    }


export const getListRestoreDrillsQueryOptions = <TData = Awaited<ReturnType<typeof listRestoreDrills>>, TError = HTTPValidationError | void>(params?: ListRestoreDrillsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listRestoreDrills>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListRestoreDrillsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listRestoreDrills>>> = ({ signal }) => listRestoreDrills(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listRestoreDrills>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listRestoreDrills>>, TError> }
}

export type ListRestoreDrillsQueryResult = NonNullable<Awaited<ReturnType<typeof listRestoreDrills>>>
export type ListRestoreDrillsQueryError = HTTPValidationError | void


/** @summary Get Restore Drills Route */
export function useListRestoreDrills<TData = Awaited<ReturnType<typeof listRestoreDrills>>, TError = HTTPValidationError | void>(
 params: undefined |  ListRestoreDrillsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listRestoreDrills>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listRestoreDrills>>,
          TError,
          Awaited<ReturnType<typeof listRestoreDrills>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listRestoreDrills>>, TError> }
/** @summary Get Restore Drills Route */
export function useListRestoreDrills<TData = Awaited<ReturnType<typeof listRestoreDrills>>, TError = HTTPValidationError | void>(
 params?: ListRestoreDrillsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listRestoreDrills>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listRestoreDrills>>,
          TError,
          Awaited<ReturnType<typeof listRestoreDrills>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listRestoreDrills>>, TError> }
/** @summary Get Restore Drills Route */
export function useListRestoreDrills<TData = Awaited<ReturnType<typeof listRestoreDrills>>, TError = HTTPValidationError | void>(
 params?: ListRestoreDrillsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listRestoreDrills>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listRestoreDrills>>, TError> }
/** @summary Get Restore Drills Route */
export function useListRestoreDrills<TData = Awaited<ReturnType<typeof listRestoreDrills>>, TError = HTTPValidationError | void>(
 params?: ListRestoreDrillsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listRestoreDrills>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listRestoreDrills>>, TError> } {

  const queryOptions = getListRestoreDrillsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listRestoreDrills>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type runRestoreDrillResponse200 = {
  data: RestoreDrillDTO
  status: 200
}

export type runRestoreDrillResponse422 = {
  data: void
  status: 422
}

export type runRestoreDrillResponse503 = {
  data: void
  status: 503
}

export type runRestoreDrillResponseSuccess = (runRestoreDrillResponse200) & {
  headers: Headers;
};
export type runRestoreDrillResponseError = (runRestoreDrillResponse422 | runRestoreDrillResponse503) & {
  headers: Headers;
};

export type runRestoreDrillResponse = (runRestoreDrillResponseSuccess | runRestoreDrillResponseError)

export const getRunRestoreDrillUrl = () => {




  return `/api/v1/recovery/drills`
}

/**
 * @summary Post Run Restore Drill Route
 */
export const runRestoreDrill = async (runRestoreDrillRequestDTO: RunRestoreDrillRequestDTO, options?: RequestInit): Promise<runRestoreDrillResponse> => {

  const res = await fetch(getRunRestoreDrillUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(runRestoreDrillRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: runRestoreDrillResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as runRestoreDrillResponse
}





export const getRunRestoreDrillMutationKey = () => ['runRestoreDrill'] as const;

export const getRunRestoreDrillMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof runRestoreDrill>>, TError,RunRestoreDrillMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof runRestoreDrill>>, TError,RunRestoreDrillMutationVariables, TContext> => {

const mutationKey = getRunRestoreDrillMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof runRestoreDrill>>, RunRestoreDrillMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  runRestoreDrill(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RunRestoreDrillMutationResult = NonNullable<Awaited<ReturnType<typeof runRestoreDrill>>>
    export type RunRestoreDrillMutationBody = RunRestoreDrillRequestDTO
    export type RunRestoreDrillMutationError = void
    export type RunRestoreDrillMutationVariables = {data: RunRestoreDrillRequestDTO}

    /** @summary Post Run Restore Drill Route */
export const useRunRestoreDrill = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof runRestoreDrill>>, TError,RunRestoreDrillMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof runRestoreDrill>>,
        TError,
        RunRestoreDrillMutationVariables,
        TContext
      > => {
      return useMutation(getRunRestoreDrillMutationOptions(options), queryClient);
    }

export type acquireHostOwnershipResponse200 = {
  data: HostOwnershipLeaseDTO
  status: 200
}

export type acquireHostOwnershipResponse409 = {
  data: void
  status: 409
}

export type acquireHostOwnershipResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type acquireHostOwnershipResponse503 = {
  data: void
  status: 503
}

export type acquireHostOwnershipResponseSuccess = (acquireHostOwnershipResponse200) & {
  headers: Headers;
};
export type acquireHostOwnershipResponseError = (acquireHostOwnershipResponse409 | acquireHostOwnershipResponse422 | acquireHostOwnershipResponse503) & {
  headers: Headers;
};

export type acquireHostOwnershipResponse = (acquireHostOwnershipResponseSuccess | acquireHostOwnershipResponseError)

export const getAcquireHostOwnershipUrl = () => {




  return `/api/v1/recovery/host-ownership/acquire`
}

/**
 * @summary Post Acquire Host Ownership Route
 */
export const acquireHostOwnership = async (hostOwnershipAcquireRequestDTO: HostOwnershipAcquireRequestDTO, options?: RequestInit): Promise<acquireHostOwnershipResponse> => {

  const res = await fetch(getAcquireHostOwnershipUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(hostOwnershipAcquireRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: acquireHostOwnershipResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as acquireHostOwnershipResponse
}





export const getAcquireHostOwnershipMutationKey = () => ['acquireHostOwnership'] as const;

export const getAcquireHostOwnershipMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof acquireHostOwnership>>, TError,AcquireHostOwnershipMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof acquireHostOwnership>>, TError,AcquireHostOwnershipMutationVariables, TContext> => {

const mutationKey = getAcquireHostOwnershipMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof acquireHostOwnership>>, AcquireHostOwnershipMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  acquireHostOwnership(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type AcquireHostOwnershipMutationResult = NonNullable<Awaited<ReturnType<typeof acquireHostOwnership>>>
    export type AcquireHostOwnershipMutationBody = HostOwnershipAcquireRequestDTO
    export type AcquireHostOwnershipMutationError = void | HTTPValidationError
    export type AcquireHostOwnershipMutationVariables = {data: HostOwnershipAcquireRequestDTO}

    /** @summary Post Acquire Host Ownership Route */
export const useAcquireHostOwnership = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof acquireHostOwnership>>, TError,AcquireHostOwnershipMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof acquireHostOwnership>>,
        TError,
        AcquireHostOwnershipMutationVariables,
        TContext
      > => {
      return useMutation(getAcquireHostOwnershipMutationOptions(options), queryClient);
    }

export type handoverHostOwnershipResponse200 = {
  data: HostOwnershipLeaseDTO
  status: 200
}

export type handoverHostOwnershipResponse409 = {
  data: void
  status: 409
}

export type handoverHostOwnershipResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type handoverHostOwnershipResponse503 = {
  data: void
  status: 503
}

export type handoverHostOwnershipResponseSuccess = (handoverHostOwnershipResponse200) & {
  headers: Headers;
};
export type handoverHostOwnershipResponseError = (handoverHostOwnershipResponse409 | handoverHostOwnershipResponse422 | handoverHostOwnershipResponse503) & {
  headers: Headers;
};

export type handoverHostOwnershipResponse = (handoverHostOwnershipResponseSuccess | handoverHostOwnershipResponseError)

export const getHandoverHostOwnershipUrl = () => {




  return `/api/v1/recovery/host-ownership/handover`
}

/**
 * @summary Post Handover Host Ownership Route
 */
export const handoverHostOwnership = async (hostOwnershipHandoverRequestDTO: HostOwnershipHandoverRequestDTO, options?: RequestInit): Promise<handoverHostOwnershipResponse> => {

  const res = await fetch(getHandoverHostOwnershipUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(hostOwnershipHandoverRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: handoverHostOwnershipResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as handoverHostOwnershipResponse
}





export const getHandoverHostOwnershipMutationKey = () => ['handoverHostOwnership'] as const;

export const getHandoverHostOwnershipMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof handoverHostOwnership>>, TError,HandoverHostOwnershipMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof handoverHostOwnership>>, TError,HandoverHostOwnershipMutationVariables, TContext> => {

const mutationKey = getHandoverHostOwnershipMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof handoverHostOwnership>>, HandoverHostOwnershipMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  handoverHostOwnership(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type HandoverHostOwnershipMutationResult = NonNullable<Awaited<ReturnType<typeof handoverHostOwnership>>>
    export type HandoverHostOwnershipMutationBody = HostOwnershipHandoverRequestDTO
    export type HandoverHostOwnershipMutationError = void | HTTPValidationError
    export type HandoverHostOwnershipMutationVariables = {data: HostOwnershipHandoverRequestDTO}

    /** @summary Post Handover Host Ownership Route */
export const useHandoverHostOwnership = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof handoverHostOwnership>>, TError,HandoverHostOwnershipMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof handoverHostOwnership>>,
        TError,
        HandoverHostOwnershipMutationVariables,
        TContext
      > => {
      return useMutation(getHandoverHostOwnershipMutationOptions(options), queryClient);
    }

export type getBackupPolicyResponse200 = {
  data: BackupPolicyDTO
  status: 200
}

export type getBackupPolicyResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getBackupPolicyResponse503 = {
  data: void
  status: 503
}

export type getBackupPolicyResponseSuccess = (getBackupPolicyResponse200) & {
  headers: Headers;
};
export type getBackupPolicyResponseError = (getBackupPolicyResponse422 | getBackupPolicyResponse503) & {
  headers: Headers;
};

export type getBackupPolicyResponse = (getBackupPolicyResponseSuccess | getBackupPolicyResponseError)

export const getGetBackupPolicyUrl = (params?: GetBackupPolicyParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/recovery/policies?${stringifiedParams}` : `/api/v1/recovery/policies`
}

/**
 * @summary Get Backup Policy Route
 */
export const getBackupPolicy = async (params?: GetBackupPolicyParams, options?: RequestInit): Promise<getBackupPolicyResponse> => {

  const res = await fetch(getGetBackupPolicyUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getBackupPolicyResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getBackupPolicyResponse
}





export const getGetBackupPolicyQueryKey = (params?: GetBackupPolicyParams,) => {
    const queryKey = [
    `/api/v1/recovery/policies`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getBackupPolicy>>, HTTPValidationError | void>;
    }


export const getGetBackupPolicyQueryOptions = <TData = Awaited<ReturnType<typeof getBackupPolicy>>, TError = HTTPValidationError | void>(params?: GetBackupPolicyParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getBackupPolicy>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetBackupPolicyQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getBackupPolicy>>> = ({ signal }) => getBackupPolicy(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getBackupPolicy>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getBackupPolicy>>, TError> }
}

export type GetBackupPolicyQueryResult = NonNullable<Awaited<ReturnType<typeof getBackupPolicy>>>
export type GetBackupPolicyQueryError = HTTPValidationError | void


/** @summary Get Backup Policy Route */
export function useGetBackupPolicy<TData = Awaited<ReturnType<typeof getBackupPolicy>>, TError = HTTPValidationError | void>(
 params: undefined |  GetBackupPolicyParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getBackupPolicy>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getBackupPolicy>>,
          TError,
          Awaited<ReturnType<typeof getBackupPolicy>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getBackupPolicy>>, TError> }
/** @summary Get Backup Policy Route */
export function useGetBackupPolicy<TData = Awaited<ReturnType<typeof getBackupPolicy>>, TError = HTTPValidationError | void>(
 params?: GetBackupPolicyParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getBackupPolicy>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getBackupPolicy>>,
          TError,
          Awaited<ReturnType<typeof getBackupPolicy>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getBackupPolicy>>, TError> }
/** @summary Get Backup Policy Route */
export function useGetBackupPolicy<TData = Awaited<ReturnType<typeof getBackupPolicy>>, TError = HTTPValidationError | void>(
 params?: GetBackupPolicyParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getBackupPolicy>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getBackupPolicy>>, TError> }
/** @summary Get Backup Policy Route */
export function useGetBackupPolicy<TData = Awaited<ReturnType<typeof getBackupPolicy>>, TError = HTTPValidationError | void>(
 params?: GetBackupPolicyParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getBackupPolicy>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getBackupPolicy>>, TError> } {

  const queryOptions = getGetBackupPolicyQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getBackupPolicy>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type upsertBackupPolicyResponse200 = {
  data: BackupPolicyDTO
  status: 200
}

export type upsertBackupPolicyResponse422 = {
  data: void
  status: 422
}

export type upsertBackupPolicyResponse503 = {
  data: void
  status: 503
}

export type upsertBackupPolicyResponseSuccess = (upsertBackupPolicyResponse200) & {
  headers: Headers;
};
export type upsertBackupPolicyResponseError = (upsertBackupPolicyResponse422 | upsertBackupPolicyResponse503) & {
  headers: Headers;
};

export type upsertBackupPolicyResponse = (upsertBackupPolicyResponseSuccess | upsertBackupPolicyResponseError)

export const getUpsertBackupPolicyUrl = () => {




  return `/api/v1/recovery/policies`
}

/**
 * @summary Put Backup Policy Route
 */
export const upsertBackupPolicy = async (backupPolicyInput: BackupPolicyInput, options?: RequestInit): Promise<upsertBackupPolicyResponse> => {

  const res = await fetch(getUpsertBackupPolicyUrl(),
  {
    ...options,
    method: 'PUT',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(backupPolicyInput)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: upsertBackupPolicyResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as upsertBackupPolicyResponse
}





export const getUpsertBackupPolicyMutationKey = () => ['upsertBackupPolicy'] as const;

export const getUpsertBackupPolicyMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof upsertBackupPolicy>>, TError,UpsertBackupPolicyMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof upsertBackupPolicy>>, TError,UpsertBackupPolicyMutationVariables, TContext> => {

const mutationKey = getUpsertBackupPolicyMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof upsertBackupPolicy>>, UpsertBackupPolicyMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  upsertBackupPolicy(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type UpsertBackupPolicyMutationResult = NonNullable<Awaited<ReturnType<typeof upsertBackupPolicy>>>
    export type UpsertBackupPolicyMutationBody = BackupPolicyInput
    export type UpsertBackupPolicyMutationError = void
    export type UpsertBackupPolicyMutationVariables = {data: BackupPolicyInput}

    /** @summary Put Backup Policy Route */
export const useUpsertBackupPolicy = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof upsertBackupPolicy>>, TError,UpsertBackupPolicyMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof upsertBackupPolicy>>,
        TError,
        UpsertBackupPolicyMutationVariables,
        TContext
      > => {
      return useMutation(getUpsertBackupPolicyMutationOptions(options), queryClient);
    }

export type reconcileRecoveryGateResponse200 = {
  data: RecoveryGateDTO
  status: 200
}

export type reconcileRecoveryGateResponse422 = {
  data: void
  status: 422
}

export type reconcileRecoveryGateResponse503 = {
  data: void
  status: 503
}

export type reconcileRecoveryGateResponseSuccess = (reconcileRecoveryGateResponse200) & {
  headers: Headers;
};
export type reconcileRecoveryGateResponseError = (reconcileRecoveryGateResponse422 | reconcileRecoveryGateResponse503) & {
  headers: Headers;
};

export type reconcileRecoveryGateResponse = (reconcileRecoveryGateResponseSuccess | reconcileRecoveryGateResponseError)

export const getReconcileRecoveryGateUrl = () => {




  return `/api/v1/recovery/reconcile`
}

/**
 * @summary Post Reconcile Gate Route
 */
export const reconcileRecoveryGate = async (reconcileGateRequestDTO: ReconcileGateRequestDTO, options?: RequestInit): Promise<reconcileRecoveryGateResponse> => {

  const res = await fetch(getReconcileRecoveryGateUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(reconcileGateRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: reconcileRecoveryGateResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as reconcileRecoveryGateResponse
}





export const getReconcileRecoveryGateMutationKey = () => ['reconcileRecoveryGate'] as const;

export const getReconcileRecoveryGateMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof reconcileRecoveryGate>>, TError,ReconcileRecoveryGateMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof reconcileRecoveryGate>>, TError,ReconcileRecoveryGateMutationVariables, TContext> => {

const mutationKey = getReconcileRecoveryGateMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof reconcileRecoveryGate>>, ReconcileRecoveryGateMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  reconcileRecoveryGate(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ReconcileRecoveryGateMutationResult = NonNullable<Awaited<ReturnType<typeof reconcileRecoveryGate>>>
    export type ReconcileRecoveryGateMutationBody = ReconcileGateRequestDTO
    export type ReconcileRecoveryGateMutationError = void
    export type ReconcileRecoveryGateMutationVariables = {data: ReconcileGateRequestDTO}

    /** @summary Post Reconcile Gate Route */
export const useReconcileRecoveryGate = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof reconcileRecoveryGate>>, TError,ReconcileRecoveryGateMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof reconcileRecoveryGate>>,
        TError,
        ReconcileRecoveryGateMutationVariables,
        TContext
      > => {
      return useMutation(getReconcileRecoveryGateMutationOptions(options), queryClient);
    }

export type getRecoveryStatusResponse200 = {
  data: RecoveryStatusDTO
  status: 200
}

export type getRecoveryStatusResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getRecoveryStatusResponse503 = {
  data: void
  status: 503
}

export type getRecoveryStatusResponseSuccess = (getRecoveryStatusResponse200) & {
  headers: Headers;
};
export type getRecoveryStatusResponseError = (getRecoveryStatusResponse422 | getRecoveryStatusResponse503) & {
  headers: Headers;
};

export type getRecoveryStatusResponse = (getRecoveryStatusResponseSuccess | getRecoveryStatusResponseError)

export const getGetRecoveryStatusUrl = (params?: GetRecoveryStatusParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/recovery/status?${stringifiedParams}` : `/api/v1/recovery/status`
}

/**
 * @summary Get Recovery Status Route
 */
export const getRecoveryStatus = async (params?: GetRecoveryStatusParams, options?: RequestInit): Promise<getRecoveryStatusResponse> => {

  const res = await fetch(getGetRecoveryStatusUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getRecoveryStatusResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getRecoveryStatusResponse
}





export const getGetRecoveryStatusQueryKey = (params?: GetRecoveryStatusParams,) => {
    const queryKey = [
    `/api/v1/recovery/status`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getRecoveryStatus>>, HTTPValidationError | void>;
    }


export const getGetRecoveryStatusQueryOptions = <TData = Awaited<ReturnType<typeof getRecoveryStatus>>, TError = HTTPValidationError | void>(params?: GetRecoveryStatusParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getRecoveryStatus>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetRecoveryStatusQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getRecoveryStatus>>> = ({ signal }) => getRecoveryStatus(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getRecoveryStatus>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getRecoveryStatus>>, TError> }
}

export type GetRecoveryStatusQueryResult = NonNullable<Awaited<ReturnType<typeof getRecoveryStatus>>>
export type GetRecoveryStatusQueryError = HTTPValidationError | void


/** @summary Get Recovery Status Route */
export function useGetRecoveryStatus<TData = Awaited<ReturnType<typeof getRecoveryStatus>>, TError = HTTPValidationError | void>(
 params: undefined |  GetRecoveryStatusParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getRecoveryStatus>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getRecoveryStatus>>,
          TError,
          Awaited<ReturnType<typeof getRecoveryStatus>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getRecoveryStatus>>, TError> }
/** @summary Get Recovery Status Route */
export function useGetRecoveryStatus<TData = Awaited<ReturnType<typeof getRecoveryStatus>>, TError = HTTPValidationError | void>(
 params?: GetRecoveryStatusParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getRecoveryStatus>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getRecoveryStatus>>,
          TError,
          Awaited<ReturnType<typeof getRecoveryStatus>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getRecoveryStatus>>, TError> }
/** @summary Get Recovery Status Route */
export function useGetRecoveryStatus<TData = Awaited<ReturnType<typeof getRecoveryStatus>>, TError = HTTPValidationError | void>(
 params?: GetRecoveryStatusParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getRecoveryStatus>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getRecoveryStatus>>, TError> }
/** @summary Get Recovery Status Route */
export function useGetRecoveryStatus<TData = Awaited<ReturnType<typeof getRecoveryStatus>>, TError = HTTPValidationError | void>(
 params?: GetRecoveryStatusParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getRecoveryStatus>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getRecoveryStatus>>, TError> } {

  const queryOptions = getGetRecoveryStatusQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getRecoveryStatus>>, TError> };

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







export type listSecurityAuditEventsResponse200 = {
  data: SecurityAuditEventDTO[]
  status: 200
}

export type listSecurityAuditEventsResponse403 = {
  data: void
  status: 403
}

export type listSecurityAuditEventsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listSecurityAuditEventsResponse503 = {
  data: void
  status: 503
}

export type listSecurityAuditEventsResponseSuccess = (listSecurityAuditEventsResponse200) & {
  headers: Headers;
};
export type listSecurityAuditEventsResponseError = (listSecurityAuditEventsResponse403 | listSecurityAuditEventsResponse422 | listSecurityAuditEventsResponse503) & {
  headers: Headers;
};

export type listSecurityAuditEventsResponse = (listSecurityAuditEventsResponseSuccess | listSecurityAuditEventsResponseError)

export const getListSecurityAuditEventsUrl = (params?: ListSecurityAuditEventsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/security/audit-events?${stringifiedParams}` : `/api/v1/security/audit-events`
}

/**
 * @summary Get Security Audit Events Route
 */
export const listSecurityAuditEvents = async (params?: ListSecurityAuditEventsParams, options?: RequestInit): Promise<listSecurityAuditEventsResponse> => {

  const res = await fetch(getListSecurityAuditEventsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listSecurityAuditEventsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listSecurityAuditEventsResponse
}





export const getListSecurityAuditEventsQueryKey = (params?: ListSecurityAuditEventsParams,) => {
    const queryKey = [
    `/api/v1/security/audit-events`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listSecurityAuditEvents>>, void | HTTPValidationError>;
    }


export const getListSecurityAuditEventsQueryOptions = <TData = Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError = void | HTTPValidationError>(params?: ListSecurityAuditEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListSecurityAuditEventsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listSecurityAuditEvents>>> = ({ signal }) => listSecurityAuditEvents(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError> }
}

export type ListSecurityAuditEventsQueryResult = NonNullable<Awaited<ReturnType<typeof listSecurityAuditEvents>>>
export type ListSecurityAuditEventsQueryError = void | HTTPValidationError


/** @summary Get Security Audit Events Route */
export function useListSecurityAuditEvents<TData = Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError = void | HTTPValidationError>(
 params: undefined |  ListSecurityAuditEventsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listSecurityAuditEvents>>,
          TError,
          Awaited<ReturnType<typeof listSecurityAuditEvents>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError> }
/** @summary Get Security Audit Events Route */
export function useListSecurityAuditEvents<TData = Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError = void | HTTPValidationError>(
 params?: ListSecurityAuditEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listSecurityAuditEvents>>,
          TError,
          Awaited<ReturnType<typeof listSecurityAuditEvents>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError> }
/** @summary Get Security Audit Events Route */
export function useListSecurityAuditEvents<TData = Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError = void | HTTPValidationError>(
 params?: ListSecurityAuditEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError> }
/** @summary Get Security Audit Events Route */
export function useListSecurityAuditEvents<TData = Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError = void | HTTPValidationError>(
 params?: ListSecurityAuditEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError> } {

  const queryOptions = getListSecurityAuditEventsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSecurityAuditEvents>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type bootstrapOwnerResponse200 = {
  data: BootstrapOwnerResultDTO
  status: 200
}

export type bootstrapOwnerResponse403 = {
  data: void
  status: 403
}

export type bootstrapOwnerResponse409 = {
  data: void
  status: 409
}

export type bootstrapOwnerResponse422 = {
  data: void
  status: 422
}

export type bootstrapOwnerResponse503 = {
  data: void
  status: 503
}

export type bootstrapOwnerResponseSuccess = (bootstrapOwnerResponse200) & {
  headers: Headers;
};
export type bootstrapOwnerResponseError = (bootstrapOwnerResponse403 | bootstrapOwnerResponse409 | bootstrapOwnerResponse422 | bootstrapOwnerResponse503) & {
  headers: Headers;
};

export type bootstrapOwnerResponse = (bootstrapOwnerResponseSuccess | bootstrapOwnerResponseError)

export const getBootstrapOwnerUrl = () => {




  return `/api/v1/security/bootstrap`
}

/**
 * @summary Post Bootstrap Owner Route
 */
export const bootstrapOwner = async (bootstrapOwnerRequestDTO: BootstrapOwnerRequestDTO, options?: RequestInit): Promise<bootstrapOwnerResponse> => {

  const res = await fetch(getBootstrapOwnerUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(bootstrapOwnerRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: bootstrapOwnerResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as bootstrapOwnerResponse
}





export const getBootstrapOwnerMutationKey = () => ['bootstrapOwner'] as const;

export const getBootstrapOwnerMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof bootstrapOwner>>, TError,BootstrapOwnerMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof bootstrapOwner>>, TError,BootstrapOwnerMutationVariables, TContext> => {

const mutationKey = getBootstrapOwnerMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof bootstrapOwner>>, BootstrapOwnerMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  bootstrapOwner(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type BootstrapOwnerMutationResult = NonNullable<Awaited<ReturnType<typeof bootstrapOwner>>>
    export type BootstrapOwnerMutationBody = BootstrapOwnerRequestDTO
    export type BootstrapOwnerMutationError = void
    export type BootstrapOwnerMutationVariables = {data: BootstrapOwnerRequestDTO}

    /** @summary Post Bootstrap Owner Route */
export const useBootstrapOwner = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof bootstrapOwner>>, TError,BootstrapOwnerMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof bootstrapOwner>>,
        TError,
        BootstrapOwnerMutationVariables,
        TContext
      > => {
      return useMutation(getBootstrapOwnerMutationOptions(options), queryClient);
    }

export type checkCredentialAccessResponse200 = {
  data: CredentialAccessCheckResponseDTO
  status: 200
}

export type checkCredentialAccessResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type checkCredentialAccessResponse503 = {
  data: void
  status: 503
}

export type checkCredentialAccessResponseSuccess = (checkCredentialAccessResponse200) & {
  headers: Headers;
};
export type checkCredentialAccessResponseError = (checkCredentialAccessResponse422 | checkCredentialAccessResponse503) & {
  headers: Headers;
};

export type checkCredentialAccessResponse = (checkCredentialAccessResponseSuccess | checkCredentialAccessResponseError)

export const getCheckCredentialAccessUrl = () => {




  return `/api/v1/security/check-credential-access`
}

/**
 * @summary Post Check Credential Access Route
 */
export const checkCredentialAccess = async (credentialAccessCheckRequestDTO: CredentialAccessCheckRequestDTO, options?: RequestInit): Promise<checkCredentialAccessResponse> => {

  const res = await fetch(getCheckCredentialAccessUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(credentialAccessCheckRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: checkCredentialAccessResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as checkCredentialAccessResponse
}





export const getCheckCredentialAccessMutationKey = () => ['checkCredentialAccess'] as const;

export const getCheckCredentialAccessMutationOptions = <TError = HTTPValidationError | void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof checkCredentialAccess>>, TError,CheckCredentialAccessMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof checkCredentialAccess>>, TError,CheckCredentialAccessMutationVariables, TContext> => {

const mutationKey = getCheckCredentialAccessMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof checkCredentialAccess>>, CheckCredentialAccessMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  checkCredentialAccess(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CheckCredentialAccessMutationResult = NonNullable<Awaited<ReturnType<typeof checkCredentialAccess>>>
    export type CheckCredentialAccessMutationBody = CredentialAccessCheckRequestDTO
    export type CheckCredentialAccessMutationError = HTTPValidationError | void
    export type CheckCredentialAccessMutationVariables = {data: CredentialAccessCheckRequestDTO}

    /** @summary Post Check Credential Access Route */
export const useCheckCredentialAccess = <TError = HTTPValidationError | void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof checkCredentialAccess>>, TError,CheckCredentialAccessMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof checkCredentialAccess>>,
        TError,
        CheckCredentialAccessMutationVariables,
        TContext
      > => {
      return useMutation(getCheckCredentialAccessMutationOptions(options), queryClient);
    }

export type clearSecurityLockdownResponse200 = {
  data: LockdownStatusDTO
  status: 200
}

export type clearSecurityLockdownResponse403 = {
  data: void
  status: 403
}

export type clearSecurityLockdownResponse422 = {
  data: void
  status: 422
}

export type clearSecurityLockdownResponse503 = {
  data: void
  status: 503
}

export type clearSecurityLockdownResponseSuccess = (clearSecurityLockdownResponse200) & {
  headers: Headers;
};
export type clearSecurityLockdownResponseError = (clearSecurityLockdownResponse403 | clearSecurityLockdownResponse422 | clearSecurityLockdownResponse503) & {
  headers: Headers;
};

export type clearSecurityLockdownResponse = (clearSecurityLockdownResponseSuccess | clearSecurityLockdownResponseError)

export const getClearSecurityLockdownUrl = () => {




  return `/api/v1/security/lockdown/clear`
}

/**
 * @summary Post Clear Lockdown Route
 */
export const clearSecurityLockdown = async (clearLockdownRequestDTO: ClearLockdownRequestDTO, options?: RequestInit): Promise<clearSecurityLockdownResponse> => {

  const res = await fetch(getClearSecurityLockdownUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(clearLockdownRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: clearSecurityLockdownResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as clearSecurityLockdownResponse
}





export const getClearSecurityLockdownMutationKey = () => ['clearSecurityLockdown'] as const;

export const getClearSecurityLockdownMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof clearSecurityLockdown>>, TError,ClearSecurityLockdownMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof clearSecurityLockdown>>, TError,ClearSecurityLockdownMutationVariables, TContext> => {

const mutationKey = getClearSecurityLockdownMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof clearSecurityLockdown>>, ClearSecurityLockdownMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  clearSecurityLockdown(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ClearSecurityLockdownMutationResult = NonNullable<Awaited<ReturnType<typeof clearSecurityLockdown>>>
    export type ClearSecurityLockdownMutationBody = ClearLockdownRequestDTO
    export type ClearSecurityLockdownMutationError = void
    export type ClearSecurityLockdownMutationVariables = {data: ClearLockdownRequestDTO}

    /** @summary Post Clear Lockdown Route */
export const useClearSecurityLockdown = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof clearSecurityLockdown>>, TError,ClearSecurityLockdownMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof clearSecurityLockdown>>,
        TError,
        ClearSecurityLockdownMutationVariables,
        TContext
      > => {
      return useMutation(getClearSecurityLockdownMutationOptions(options), queryClient);
    }

export type triggerSecurityLockdownResponse200 = {
  data: LockdownStatusDTO
  status: 200
}

export type triggerSecurityLockdownResponse403 = {
  data: void
  status: 403
}

export type triggerSecurityLockdownResponse422 = {
  data: void
  status: 422
}

export type triggerSecurityLockdownResponse503 = {
  data: void
  status: 503
}

export type triggerSecurityLockdownResponseSuccess = (triggerSecurityLockdownResponse200) & {
  headers: Headers;
};
export type triggerSecurityLockdownResponseError = (triggerSecurityLockdownResponse403 | triggerSecurityLockdownResponse422 | triggerSecurityLockdownResponse503) & {
  headers: Headers;
};

export type triggerSecurityLockdownResponse = (triggerSecurityLockdownResponseSuccess | triggerSecurityLockdownResponseError)

export const getTriggerSecurityLockdownUrl = () => {




  return `/api/v1/security/lockdown/trigger`
}

/**
 * @summary Post Trigger Lockdown Route
 */
export const triggerSecurityLockdown = async (triggerLockdownRequestDTO: TriggerLockdownRequestDTO, options?: RequestInit): Promise<triggerSecurityLockdownResponse> => {

  const res = await fetch(getTriggerSecurityLockdownUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(triggerLockdownRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: triggerSecurityLockdownResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as triggerSecurityLockdownResponse
}





export const getTriggerSecurityLockdownMutationKey = () => ['triggerSecurityLockdown'] as const;

export const getTriggerSecurityLockdownMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof triggerSecurityLockdown>>, TError,TriggerSecurityLockdownMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof triggerSecurityLockdown>>, TError,TriggerSecurityLockdownMutationVariables, TContext> => {

const mutationKey = getTriggerSecurityLockdownMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof triggerSecurityLockdown>>, TriggerSecurityLockdownMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  triggerSecurityLockdown(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type TriggerSecurityLockdownMutationResult = NonNullable<Awaited<ReturnType<typeof triggerSecurityLockdown>>>
    export type TriggerSecurityLockdownMutationBody = TriggerLockdownRequestDTO
    export type TriggerSecurityLockdownMutationError = void
    export type TriggerSecurityLockdownMutationVariables = {data: TriggerLockdownRequestDTO}

    /** @summary Post Trigger Lockdown Route */
export const useTriggerSecurityLockdown = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof triggerSecurityLockdown>>, TError,TriggerSecurityLockdownMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof triggerSecurityLockdown>>,
        TError,
        TriggerSecurityLockdownMutationVariables,
        TContext
      > => {
      return useMutation(getTriggerSecurityLockdownMutationOptions(options), queryClient);
    }

export type loginOwnerResponse200 = {
  data: LoginOwnerResponseDTO
  status: 200
}

export type loginOwnerResponse401 = {
  data: void
  status: 401
}

export type loginOwnerResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type loginOwnerResponse503 = {
  data: void
  status: 503
}

export type loginOwnerResponseSuccess = (loginOwnerResponse200) & {
  headers: Headers;
};
export type loginOwnerResponseError = (loginOwnerResponse401 | loginOwnerResponse422 | loginOwnerResponse503) & {
  headers: Headers;
};

export type loginOwnerResponse = (loginOwnerResponseSuccess | loginOwnerResponseError)

export const getLoginOwnerUrl = () => {




  return `/api/v1/security/login`
}

/**
 * @summary Post Login Owner Route
 */
export const loginOwner = async (loginOwnerRequestDTO: LoginOwnerRequestDTO, options?: RequestInit): Promise<loginOwnerResponse> => {

  const res = await fetch(getLoginOwnerUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(loginOwnerRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: loginOwnerResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as loginOwnerResponse
}





export const getLoginOwnerMutationKey = () => ['loginOwner'] as const;

export const getLoginOwnerMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof loginOwner>>, TError,LoginOwnerMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof loginOwner>>, TError,LoginOwnerMutationVariables, TContext> => {

const mutationKey = getLoginOwnerMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof loginOwner>>, LoginOwnerMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  loginOwner(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type LoginOwnerMutationResult = NonNullable<Awaited<ReturnType<typeof loginOwner>>>
    export type LoginOwnerMutationBody = LoginOwnerRequestDTO
    export type LoginOwnerMutationError = void | HTTPValidationError
    export type LoginOwnerMutationVariables = {data: LoginOwnerRequestDTO}

    /** @summary Post Login Owner Route */
export const useLoginOwner = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof loginOwner>>, TError,LoginOwnerMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof loginOwner>>,
        TError,
        LoginOwnerMutationVariables,
        TContext
      > => {
      return useMutation(getLoginOwnerMutationOptions(options), queryClient);
    }

export type logoutOwnerResponse200 = {
  data: LogoutOwner200
  status: 200
}

export type logoutOwnerResponse503 = {
  data: void
  status: 503
}

export type logoutOwnerResponseSuccess = (logoutOwnerResponse200) & {
  headers: Headers;
};
export type logoutOwnerResponseError = (logoutOwnerResponse503) & {
  headers: Headers;
};

export type logoutOwnerResponse = (logoutOwnerResponseSuccess | logoutOwnerResponseError)

export const getLogoutOwnerUrl = () => {




  return `/api/v1/security/logout`
}

/**
 * @summary Post Logout Owner Route
 */
export const logoutOwner = async ( options?: RequestInit): Promise<logoutOwnerResponse> => {

  const res = await fetch(getLogoutOwnerUrl(),
  {
    ...options,
    method: 'POST'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: logoutOwnerResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as logoutOwnerResponse
}





export const getLogoutOwnerMutationKey = () => ['logoutOwner'] as const;

export const getLogoutOwnerMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof logoutOwner>>, TError,void, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof logoutOwner>>, TError,void, TContext> => {

const mutationKey = getLogoutOwnerMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof logoutOwner>>, void> = () => {


          return  logoutOwner(fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type LogoutOwnerMutationResult = NonNullable<Awaited<ReturnType<typeof logoutOwner>>>

    export type LogoutOwnerMutationError = void


    /** @summary Post Logout Owner Route */
export const useLogoutOwner = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof logoutOwner>>, TError,void, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof logoutOwner>>,
        TError,
        void,
        TContext
      > => {
      return useMutation(getLogoutOwnerMutationOptions(options), queryClient);
    }

export type listMachineIdentitiesResponse200 = {
  data: MachineIdentityDTO[]
  status: 200
}

export type listMachineIdentitiesResponse403 = {
  data: void
  status: 403
}

export type listMachineIdentitiesResponse503 = {
  data: void
  status: 503
}

export type listMachineIdentitiesResponseSuccess = (listMachineIdentitiesResponse200) & {
  headers: Headers;
};
export type listMachineIdentitiesResponseError = (listMachineIdentitiesResponse403 | listMachineIdentitiesResponse503) & {
  headers: Headers;
};

export type listMachineIdentitiesResponse = (listMachineIdentitiesResponseSuccess | listMachineIdentitiesResponseError)

export const getListMachineIdentitiesUrl = () => {




  return `/api/v1/security/machine-identities`
}

/**
 * @summary Get Machine Identities Route
 */
export const listMachineIdentities = async ( options?: RequestInit): Promise<listMachineIdentitiesResponse> => {

  const res = await fetch(getListMachineIdentitiesUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listMachineIdentitiesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listMachineIdentitiesResponse
}





export const getListMachineIdentitiesQueryKey = () => {
    const queryKey = [
    `/api/v1/security/machine-identities`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listMachineIdentities>>, void>;
    }


export const getListMachineIdentitiesQueryOptions = <TData = Awaited<ReturnType<typeof listMachineIdentities>>, TError = void>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMachineIdentities>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListMachineIdentitiesQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listMachineIdentities>>> = ({ signal }) => listMachineIdentities({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listMachineIdentities>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMachineIdentities>>, TError> }
}

export type ListMachineIdentitiesQueryResult = NonNullable<Awaited<ReturnType<typeof listMachineIdentities>>>
export type ListMachineIdentitiesQueryError = void


/** @summary Get Machine Identities Route */
export function useListMachineIdentities<TData = Awaited<ReturnType<typeof listMachineIdentities>>, TError = void>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMachineIdentities>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listMachineIdentities>>,
          TError,
          Awaited<ReturnType<typeof listMachineIdentities>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMachineIdentities>>, TError> }
/** @summary Get Machine Identities Route */
export function useListMachineIdentities<TData = Awaited<ReturnType<typeof listMachineIdentities>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMachineIdentities>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listMachineIdentities>>,
          TError,
          Awaited<ReturnType<typeof listMachineIdentities>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMachineIdentities>>, TError> }
/** @summary Get Machine Identities Route */
export function useListMachineIdentities<TData = Awaited<ReturnType<typeof listMachineIdentities>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMachineIdentities>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMachineIdentities>>, TError> }
/** @summary Get Machine Identities Route */
export function useListMachineIdentities<TData = Awaited<ReturnType<typeof listMachineIdentities>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listMachineIdentities>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMachineIdentities>>, TError> } {

  const queryOptions = getListMachineIdentitiesQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listMachineIdentities>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type createMachineIdentityResponse200 = {
  data: CreateMachineIdentityResponseDTO
  status: 200
}

export type createMachineIdentityResponse403 = {
  data: void
  status: 403
}

export type createMachineIdentityResponse422 = {
  data: void
  status: 422
}

export type createMachineIdentityResponse503 = {
  data: void
  status: 503
}

export type createMachineIdentityResponseSuccess = (createMachineIdentityResponse200) & {
  headers: Headers;
};
export type createMachineIdentityResponseError = (createMachineIdentityResponse403 | createMachineIdentityResponse422 | createMachineIdentityResponse503) & {
  headers: Headers;
};

export type createMachineIdentityResponse = (createMachineIdentityResponseSuccess | createMachineIdentityResponseError)

export const getCreateMachineIdentityUrl = () => {




  return `/api/v1/security/machine-identities`
}

/**
 * @summary Post Create Machine Identity Route
 */
export const createMachineIdentity = async (createMachineIdentityRequestDTO: CreateMachineIdentityRequestDTO, options?: RequestInit): Promise<createMachineIdentityResponse> => {

  const res = await fetch(getCreateMachineIdentityUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(createMachineIdentityRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: createMachineIdentityResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as createMachineIdentityResponse
}





export const getCreateMachineIdentityMutationKey = () => ['createMachineIdentity'] as const;

export const getCreateMachineIdentityMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createMachineIdentity>>, TError,CreateMachineIdentityMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof createMachineIdentity>>, TError,CreateMachineIdentityMutationVariables, TContext> => {

const mutationKey = getCreateMachineIdentityMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof createMachineIdentity>>, CreateMachineIdentityMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  createMachineIdentity(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CreateMachineIdentityMutationResult = NonNullable<Awaited<ReturnType<typeof createMachineIdentity>>>
    export type CreateMachineIdentityMutationBody = CreateMachineIdentityRequestDTO
    export type CreateMachineIdentityMutationError = void
    export type CreateMachineIdentityMutationVariables = {data: CreateMachineIdentityRequestDTO}

    /** @summary Post Create Machine Identity Route */
export const useCreateMachineIdentity = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof createMachineIdentity>>, TError,CreateMachineIdentityMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof createMachineIdentity>>,
        TError,
        CreateMachineIdentityMutationVariables,
        TContext
      > => {
      return useMutation(getCreateMachineIdentityMutationOptions(options), queryClient);
    }

export type revokeMachineIdentityResponse200 = {
  data: MachineIdentityDTO
  status: 200
}

export type revokeMachineIdentityResponse403 = {
  data: void
  status: 403
}

export type revokeMachineIdentityResponse404 = {
  data: void
  status: 404
}

export type revokeMachineIdentityResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type revokeMachineIdentityResponse503 = {
  data: void
  status: 503
}

export type revokeMachineIdentityResponseSuccess = (revokeMachineIdentityResponse200) & {
  headers: Headers;
};
export type revokeMachineIdentityResponseError = (revokeMachineIdentityResponse403 | revokeMachineIdentityResponse404 | revokeMachineIdentityResponse422 | revokeMachineIdentityResponse503) & {
  headers: Headers;
};

export type revokeMachineIdentityResponse = (revokeMachineIdentityResponseSuccess | revokeMachineIdentityResponseError)

export const getRevokeMachineIdentityUrl = (identityId: string,) => {




  return `/api/v1/security/machine-identities/${identityId}/revoke`
}

/**
 * @summary Post Revoke Machine Identity Route
 */
export const revokeMachineIdentity = async (identityId: string, options?: RequestInit): Promise<revokeMachineIdentityResponse> => {

  const res = await fetch(getRevokeMachineIdentityUrl(identityId),
  {
    ...options,
    method: 'POST'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: revokeMachineIdentityResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as revokeMachineIdentityResponse
}





export const getRevokeMachineIdentityMutationKey = () => ['revokeMachineIdentity'] as const;

export const getRevokeMachineIdentityMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof revokeMachineIdentity>>, TError,RevokeMachineIdentityMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof revokeMachineIdentity>>, TError,RevokeMachineIdentityMutationVariables, TContext> => {

const mutationKey = getRevokeMachineIdentityMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof revokeMachineIdentity>>, RevokeMachineIdentityMutationVariables> = (props) => {
          const {identityId} = props ?? {};

          return  revokeMachineIdentity(identityId,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RevokeMachineIdentityMutationResult = NonNullable<Awaited<ReturnType<typeof revokeMachineIdentity>>>

    export type RevokeMachineIdentityMutationError = void | HTTPValidationError
    export type RevokeMachineIdentityMutationVariables = {identityId: string}

    /** @summary Post Revoke Machine Identity Route */
export const useRevokeMachineIdentity = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof revokeMachineIdentity>>, TError,RevokeMachineIdentityMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof revokeMachineIdentity>>,
        TError,
        RevokeMachineIdentityMutationVariables,
        TContext
      > => {
      return useMutation(getRevokeMachineIdentityMutationOptions(options), queryClient);
    }

export type reauthenticateOwnerResponse200 = {
  data: AuthSessionDTO
  status: 200
}

export type reauthenticateOwnerResponse401 = {
  data: void
  status: 401
}

export type reauthenticateOwnerResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type reauthenticateOwnerResponse503 = {
  data: void
  status: 503
}

export type reauthenticateOwnerResponseSuccess = (reauthenticateOwnerResponse200) & {
  headers: Headers;
};
export type reauthenticateOwnerResponseError = (reauthenticateOwnerResponse401 | reauthenticateOwnerResponse422 | reauthenticateOwnerResponse503) & {
  headers: Headers;
};

export type reauthenticateOwnerResponse = (reauthenticateOwnerResponseSuccess | reauthenticateOwnerResponseError)

export const getReauthenticateOwnerUrl = () => {




  return `/api/v1/security/reauth`
}

/**
 * @summary Post Reauth Owner Route
 */
export const reauthenticateOwner = async (reauthOwnerRequestDTO: ReauthOwnerRequestDTO, options?: RequestInit): Promise<reauthenticateOwnerResponse> => {

  const res = await fetch(getReauthenticateOwnerUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(reauthOwnerRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: reauthenticateOwnerResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as reauthenticateOwnerResponse
}





export const getReauthenticateOwnerMutationKey = () => ['reauthenticateOwner'] as const;

export const getReauthenticateOwnerMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof reauthenticateOwner>>, TError,ReauthenticateOwnerMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof reauthenticateOwner>>, TError,ReauthenticateOwnerMutationVariables, TContext> => {

const mutationKey = getReauthenticateOwnerMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof reauthenticateOwner>>, ReauthenticateOwnerMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  reauthenticateOwner(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ReauthenticateOwnerMutationResult = NonNullable<Awaited<ReturnType<typeof reauthenticateOwner>>>
    export type ReauthenticateOwnerMutationBody = ReauthOwnerRequestDTO
    export type ReauthenticateOwnerMutationError = void | HTTPValidationError
    export type ReauthenticateOwnerMutationVariables = {data: ReauthOwnerRequestDTO}

    /** @summary Post Reauth Owner Route */
export const useReauthenticateOwner = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof reauthenticateOwner>>, TError,ReauthenticateOwnerMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof reauthenticateOwner>>,
        TError,
        ReauthenticateOwnerMutationVariables,
        TContext
      > => {
      return useMutation(getReauthenticateOwnerMutationOptions(options), queryClient);
    }

export type recoverOwnerAccessResponse200 = {
  data: OwnerAccountStatusDTO
  status: 200
}

export type recoverOwnerAccessResponse401 = {
  data: void
  status: 401
}

export type recoverOwnerAccessResponse422 = {
  data: void
  status: 422
}

export type recoverOwnerAccessResponse503 = {
  data: void
  status: 503
}

export type recoverOwnerAccessResponseSuccess = (recoverOwnerAccessResponse200) & {
  headers: Headers;
};
export type recoverOwnerAccessResponseError = (recoverOwnerAccessResponse401 | recoverOwnerAccessResponse422 | recoverOwnerAccessResponse503) & {
  headers: Headers;
};

export type recoverOwnerAccessResponse = (recoverOwnerAccessResponseSuccess | recoverOwnerAccessResponseError)

export const getRecoverOwnerAccessUrl = () => {




  return `/api/v1/security/recover`
}

/**
 * @summary Post Recover Owner Route
 */
export const recoverOwnerAccess = async (recoverOwnerRequestDTO: RecoverOwnerRequestDTO, options?: RequestInit): Promise<recoverOwnerAccessResponse> => {

  const res = await fetch(getRecoverOwnerAccessUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(recoverOwnerRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: recoverOwnerAccessResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as recoverOwnerAccessResponse
}





export const getRecoverOwnerAccessMutationKey = () => ['recoverOwnerAccess'] as const;

export const getRecoverOwnerAccessMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof recoverOwnerAccess>>, TError,RecoverOwnerAccessMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof recoverOwnerAccess>>, TError,RecoverOwnerAccessMutationVariables, TContext> => {

const mutationKey = getRecoverOwnerAccessMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof recoverOwnerAccess>>, RecoverOwnerAccessMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  recoverOwnerAccess(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RecoverOwnerAccessMutationResult = NonNullable<Awaited<ReturnType<typeof recoverOwnerAccess>>>
    export type RecoverOwnerAccessMutationBody = RecoverOwnerRequestDTO
    export type RecoverOwnerAccessMutationError = void
    export type RecoverOwnerAccessMutationVariables = {data: RecoverOwnerRequestDTO}

    /** @summary Post Recover Owner Route */
export const useRecoverOwnerAccess = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof recoverOwnerAccess>>, TError,RecoverOwnerAccessMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof recoverOwnerAccess>>,
        TError,
        RecoverOwnerAccessMutationVariables,
        TContext
      > => {
      return useMutation(getRecoverOwnerAccessMutationOptions(options), queryClient);
    }

export type listVaultSecretsMetadataResponse200 = {
  data: VaultSecretMetadataDTO[]
  status: 200
}

export type listVaultSecretsMetadataResponse403 = {
  data: void
  status: 403
}

export type listVaultSecretsMetadataResponse503 = {
  data: void
  status: 503
}

export type listVaultSecretsMetadataResponseSuccess = (listVaultSecretsMetadataResponse200) & {
  headers: Headers;
};
export type listVaultSecretsMetadataResponseError = (listVaultSecretsMetadataResponse403 | listVaultSecretsMetadataResponse503) & {
  headers: Headers;
};

export type listVaultSecretsMetadataResponse = (listVaultSecretsMetadataResponseSuccess | listVaultSecretsMetadataResponseError)

export const getListVaultSecretsMetadataUrl = () => {




  return `/api/v1/security/secrets`
}

/**
 * @summary Get Vault Secrets Route
 */
export const listVaultSecretsMetadata = async ( options?: RequestInit): Promise<listVaultSecretsMetadataResponse> => {

  const res = await fetch(getListVaultSecretsMetadataUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listVaultSecretsMetadataResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listVaultSecretsMetadataResponse
}





export const getListVaultSecretsMetadataQueryKey = () => {
    const queryKey = [
    `/api/v1/security/secrets`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listVaultSecretsMetadata>>, void>;
    }


export const getListVaultSecretsMetadataQueryOptions = <TData = Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError = void>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListVaultSecretsMetadataQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listVaultSecretsMetadata>>> = ({ signal }) => listVaultSecretsMetadata({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError> }
}

export type ListVaultSecretsMetadataQueryResult = NonNullable<Awaited<ReturnType<typeof listVaultSecretsMetadata>>>
export type ListVaultSecretsMetadataQueryError = void


/** @summary Get Vault Secrets Route */
export function useListVaultSecretsMetadata<TData = Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError = void>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listVaultSecretsMetadata>>,
          TError,
          Awaited<ReturnType<typeof listVaultSecretsMetadata>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError> }
/** @summary Get Vault Secrets Route */
export function useListVaultSecretsMetadata<TData = Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listVaultSecretsMetadata>>,
          TError,
          Awaited<ReturnType<typeof listVaultSecretsMetadata>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError> }
/** @summary Get Vault Secrets Route */
export function useListVaultSecretsMetadata<TData = Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError> }
/** @summary Get Vault Secrets Route */
export function useListVaultSecretsMetadata<TData = Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError> } {

  const queryOptions = getListVaultSecretsMetadataQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listVaultSecretsMetadata>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type revokeVaultSecretResponse200 = {
  data: VaultSecretMetadataDTO
  status: 200
}

export type revokeVaultSecretResponse403 = {
  data: void
  status: 403
}

export type revokeVaultSecretResponse404 = {
  data: void
  status: 404
}

export type revokeVaultSecretResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type revokeVaultSecretResponse503 = {
  data: void
  status: 503
}

export type revokeVaultSecretResponseSuccess = (revokeVaultSecretResponse200) & {
  headers: Headers;
};
export type revokeVaultSecretResponseError = (revokeVaultSecretResponse403 | revokeVaultSecretResponse404 | revokeVaultSecretResponse422 | revokeVaultSecretResponse503) & {
  headers: Headers;
};

export type revokeVaultSecretResponse = (revokeVaultSecretResponseSuccess | revokeVaultSecretResponseError)

export const getRevokeVaultSecretUrl = (secretId: string,) => {




  return `/api/v1/security/secrets/${secretId}/revoke`
}

/**
 * @summary Post Revoke Vault Secret Route
 */
export const revokeVaultSecret = async (secretId: string, options?: RequestInit): Promise<revokeVaultSecretResponse> => {

  const res = await fetch(getRevokeVaultSecretUrl(secretId),
  {
    ...options,
    method: 'POST'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: revokeVaultSecretResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as revokeVaultSecretResponse
}





export const getRevokeVaultSecretMutationKey = () => ['revokeVaultSecret'] as const;

export const getRevokeVaultSecretMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof revokeVaultSecret>>, TError,RevokeVaultSecretMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof revokeVaultSecret>>, TError,RevokeVaultSecretMutationVariables, TContext> => {

const mutationKey = getRevokeVaultSecretMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof revokeVaultSecret>>, RevokeVaultSecretMutationVariables> = (props) => {
          const {secretId} = props ?? {};

          return  revokeVaultSecret(secretId,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RevokeVaultSecretMutationResult = NonNullable<Awaited<ReturnType<typeof revokeVaultSecret>>>

    export type RevokeVaultSecretMutationError = void | HTTPValidationError
    export type RevokeVaultSecretMutationVariables = {secretId: string}

    /** @summary Post Revoke Vault Secret Route */
export const useRevokeVaultSecret = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof revokeVaultSecret>>, TError,RevokeVaultSecretMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof revokeVaultSecret>>,
        TError,
        RevokeVaultSecretMutationVariables,
        TContext
      > => {
      return useMutation(getRevokeVaultSecretMutationOptions(options), queryClient);
    }

export type rotateVaultSecretResponse200 = {
  data: VaultSecretMetadataDTO
  status: 200
}

export type rotateVaultSecretResponse403 = {
  data: void
  status: 403
}

export type rotateVaultSecretResponse404 = {
  data: void
  status: 404
}

export type rotateVaultSecretResponse422 = {
  data: void
  status: 422
}

export type rotateVaultSecretResponse503 = {
  data: void
  status: 503
}

export type rotateVaultSecretResponseSuccess = (rotateVaultSecretResponse200) & {
  headers: Headers;
};
export type rotateVaultSecretResponseError = (rotateVaultSecretResponse403 | rotateVaultSecretResponse404 | rotateVaultSecretResponse422 | rotateVaultSecretResponse503) & {
  headers: Headers;
};

export type rotateVaultSecretResponse = (rotateVaultSecretResponseSuccess | rotateVaultSecretResponseError)

export const getRotateVaultSecretUrl = (secretId: string,) => {




  return `/api/v1/security/secrets/${secretId}/rotate`
}

/**
 * @summary Post Rotate Vault Secret Route
 */
export const rotateVaultSecret = async (secretId: string,
    rotateSecretRequestDTO: RotateSecretRequestDTO, options?: RequestInit): Promise<rotateVaultSecretResponse> => {

  const res = await fetch(getRotateVaultSecretUrl(secretId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(rotateSecretRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: rotateVaultSecretResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as rotateVaultSecretResponse
}





export const getRotateVaultSecretMutationKey = () => ['rotateVaultSecret'] as const;

export const getRotateVaultSecretMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof rotateVaultSecret>>, TError,RotateVaultSecretMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof rotateVaultSecret>>, TError,RotateVaultSecretMutationVariables, TContext> => {

const mutationKey = getRotateVaultSecretMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof rotateVaultSecret>>, RotateVaultSecretMutationVariables> = (props) => {
          const {secretId,data} = props ?? {};

          return  rotateVaultSecret(secretId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RotateVaultSecretMutationResult = NonNullable<Awaited<ReturnType<typeof rotateVaultSecret>>>
    export type RotateVaultSecretMutationBody = RotateSecretRequestDTO
    export type RotateVaultSecretMutationError = void
    export type RotateVaultSecretMutationVariables = {secretId: string;data: RotateSecretRequestDTO}

    /** @summary Post Rotate Vault Secret Route */
export const useRotateVaultSecret = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof rotateVaultSecret>>, TError,RotateVaultSecretMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof rotateVaultSecret>>,
        TError,
        RotateVaultSecretMutationVariables,
        TContext
      > => {
      return useMutation(getRotateVaultSecretMutationOptions(options), queryClient);
    }

export type listSecuritySessionsResponse200 = {
  data: AuthSessionDTO[]
  status: 200
}

export type listSecuritySessionsResponse403 = {
  data: void
  status: 403
}

export type listSecuritySessionsResponse503 = {
  data: void
  status: 503
}

export type listSecuritySessionsResponseSuccess = (listSecuritySessionsResponse200) & {
  headers: Headers;
};
export type listSecuritySessionsResponseError = (listSecuritySessionsResponse403 | listSecuritySessionsResponse503) & {
  headers: Headers;
};

export type listSecuritySessionsResponse = (listSecuritySessionsResponseSuccess | listSecuritySessionsResponseError)

export const getListSecuritySessionsUrl = () => {




  return `/api/v1/security/sessions`
}

/**
 * @summary Get Security Sessions Route
 */
export const listSecuritySessions = async ( options?: RequestInit): Promise<listSecuritySessionsResponse> => {

  const res = await fetch(getListSecuritySessionsUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listSecuritySessionsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listSecuritySessionsResponse
}





export const getListSecuritySessionsQueryKey = () => {
    const queryKey = [
    `/api/v1/security/sessions`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listSecuritySessions>>, void>;
    }


export const getListSecuritySessionsQueryOptions = <TData = Awaited<ReturnType<typeof listSecuritySessions>>, TError = void>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSecuritySessions>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListSecuritySessionsQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listSecuritySessions>>> = ({ signal }) => listSecuritySessions({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listSecuritySessions>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSecuritySessions>>, TError> }
}

export type ListSecuritySessionsQueryResult = NonNullable<Awaited<ReturnType<typeof listSecuritySessions>>>
export type ListSecuritySessionsQueryError = void


/** @summary Get Security Sessions Route */
export function useListSecuritySessions<TData = Awaited<ReturnType<typeof listSecuritySessions>>, TError = void>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSecuritySessions>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listSecuritySessions>>,
          TError,
          Awaited<ReturnType<typeof listSecuritySessions>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSecuritySessions>>, TError> }
/** @summary Get Security Sessions Route */
export function useListSecuritySessions<TData = Awaited<ReturnType<typeof listSecuritySessions>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSecuritySessions>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listSecuritySessions>>,
          TError,
          Awaited<ReturnType<typeof listSecuritySessions>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSecuritySessions>>, TError> }
/** @summary Get Security Sessions Route */
export function useListSecuritySessions<TData = Awaited<ReturnType<typeof listSecuritySessions>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSecuritySessions>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSecuritySessions>>, TError> }
/** @summary Get Security Sessions Route */
export function useListSecuritySessions<TData = Awaited<ReturnType<typeof listSecuritySessions>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSecuritySessions>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSecuritySessions>>, TError> } {

  const queryOptions = getListSecuritySessionsQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSecuritySessions>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type revokeSecuritySessionResponse200 = {
  data: AuthSessionDTO
  status: 200
}

export type revokeSecuritySessionResponse403 = {
  data: void
  status: 403
}

export type revokeSecuritySessionResponse404 = {
  data: void
  status: 404
}

export type revokeSecuritySessionResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type revokeSecuritySessionResponse503 = {
  data: void
  status: 503
}

export type revokeSecuritySessionResponseSuccess = (revokeSecuritySessionResponse200) & {
  headers: Headers;
};
export type revokeSecuritySessionResponseError = (revokeSecuritySessionResponse403 | revokeSecuritySessionResponse404 | revokeSecuritySessionResponse422 | revokeSecuritySessionResponse503) & {
  headers: Headers;
};

export type revokeSecuritySessionResponse = (revokeSecuritySessionResponseSuccess | revokeSecuritySessionResponseError)

export const getRevokeSecuritySessionUrl = (sessionId: string,) => {




  return `/api/v1/security/sessions/${sessionId}/revoke`
}

/**
 * @summary Post Revoke Security Session Route
 */
export const revokeSecuritySession = async (sessionId: string, options?: RequestInit): Promise<revokeSecuritySessionResponse> => {

  const res = await fetch(getRevokeSecuritySessionUrl(sessionId),
  {
    ...options,
    method: 'POST'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: revokeSecuritySessionResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as revokeSecuritySessionResponse
}





export const getRevokeSecuritySessionMutationKey = () => ['revokeSecuritySession'] as const;

export const getRevokeSecuritySessionMutationOptions = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof revokeSecuritySession>>, TError,RevokeSecuritySessionMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof revokeSecuritySession>>, TError,RevokeSecuritySessionMutationVariables, TContext> => {

const mutationKey = getRevokeSecuritySessionMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof revokeSecuritySession>>, RevokeSecuritySessionMutationVariables> = (props) => {
          const {sessionId} = props ?? {};

          return  revokeSecuritySession(sessionId,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RevokeSecuritySessionMutationResult = NonNullable<Awaited<ReturnType<typeof revokeSecuritySession>>>

    export type RevokeSecuritySessionMutationError = void | HTTPValidationError
    export type RevokeSecuritySessionMutationVariables = {sessionId: string}

    /** @summary Post Revoke Security Session Route */
export const useRevokeSecuritySession = <TError = void | HTTPValidationError,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof revokeSecuritySession>>, TError,RevokeSecuritySessionMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof revokeSecuritySession>>,
        TError,
        RevokeSecuritySessionMutationVariables,
        TContext
      > => {
      return useMutation(getRevokeSecuritySessionMutationOptions(options), queryClient);
    }

export type getSecurityStatusResponse200 = {
  data: SecurityStatusDTO
  status: 200
}

export type getSecurityStatusResponse503 = {
  data: void
  status: 503
}

export type getSecurityStatusResponseSuccess = (getSecurityStatusResponse200) & {
  headers: Headers;
};
export type getSecurityStatusResponseError = (getSecurityStatusResponse503) & {
  headers: Headers;
};

export type getSecurityStatusResponse = (getSecurityStatusResponseSuccess | getSecurityStatusResponseError)

export const getGetSecurityStatusUrl = () => {




  return `/api/v1/security/status`
}

/**
 * @summary Get Security Status Route
 */
export const getSecurityStatus = async ( options?: RequestInit): Promise<getSecurityStatusResponse> => {

  const res = await fetch(getGetSecurityStatusUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getSecurityStatusResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getSecurityStatusResponse
}





export const getGetSecurityStatusQueryKey = () => {
    const queryKey = [
    `/api/v1/security/status`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getSecurityStatus>>, void>;
    }


export const getGetSecurityStatusQueryOptions = <TData = Awaited<ReturnType<typeof getSecurityStatus>>, TError = void>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getSecurityStatus>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetSecurityStatusQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getSecurityStatus>>> = ({ signal }) => getSecurityStatus({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getSecurityStatus>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getSecurityStatus>>, TError> }
}

export type GetSecurityStatusQueryResult = NonNullable<Awaited<ReturnType<typeof getSecurityStatus>>>
export type GetSecurityStatusQueryError = void


/** @summary Get Security Status Route */
export function useGetSecurityStatus<TData = Awaited<ReturnType<typeof getSecurityStatus>>, TError = void>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getSecurityStatus>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getSecurityStatus>>,
          TError,
          Awaited<ReturnType<typeof getSecurityStatus>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getSecurityStatus>>, TError> }
/** @summary Get Security Status Route */
export function useGetSecurityStatus<TData = Awaited<ReturnType<typeof getSecurityStatus>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getSecurityStatus>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getSecurityStatus>>,
          TError,
          Awaited<ReturnType<typeof getSecurityStatus>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getSecurityStatus>>, TError> }
/** @summary Get Security Status Route */
export function useGetSecurityStatus<TData = Awaited<ReturnType<typeof getSecurityStatus>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getSecurityStatus>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getSecurityStatus>>, TError> }
/** @summary Get Security Status Route */
export function useGetSecurityStatus<TData = Awaited<ReturnType<typeof getSecurityStatus>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getSecurityStatus>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getSecurityStatus>>, TError> } {

  const queryOptions = getGetSecurityStatusQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getSecurityStatus>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type initSimulatorAccountResponse200 = {
  data: SimAccountDTO
  status: 200
}

export type initSimulatorAccountResponse422 = {
  data: void
  status: 422
}

export type initSimulatorAccountResponse503 = {
  data: void
  status: 503
}

export type initSimulatorAccountResponseSuccess = (initSimulatorAccountResponse200) & {
  headers: Headers;
};
export type initSimulatorAccountResponseError = (initSimulatorAccountResponse422 | initSimulatorAccountResponse503) & {
  headers: Headers;
};

export type initSimulatorAccountResponse = (initSimulatorAccountResponseSuccess | initSimulatorAccountResponseError)

export const getInitSimulatorAccountUrl = () => {




  return `/api/v1/simulator/accounts`
}

/**
 * @summary Post Simulator Account Route
 */
export const initSimulatorAccount = async (simAccountCreateDTO: SimAccountCreateDTO, options?: RequestInit): Promise<initSimulatorAccountResponse> => {

  const res = await fetch(getInitSimulatorAccountUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(simAccountCreateDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: initSimulatorAccountResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as initSimulatorAccountResponse
}





export const getInitSimulatorAccountMutationKey = () => ['initSimulatorAccount'] as const;

export const getInitSimulatorAccountMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof initSimulatorAccount>>, TError,InitSimulatorAccountMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof initSimulatorAccount>>, TError,InitSimulatorAccountMutationVariables, TContext> => {

const mutationKey = getInitSimulatorAccountMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof initSimulatorAccount>>, InitSimulatorAccountMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  initSimulatorAccount(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type InitSimulatorAccountMutationResult = NonNullable<Awaited<ReturnType<typeof initSimulatorAccount>>>
    export type InitSimulatorAccountMutationBody = SimAccountCreateDTO
    export type InitSimulatorAccountMutationError = void
    export type InitSimulatorAccountMutationVariables = {data: SimAccountCreateDTO}

    /** @summary Post Simulator Account Route */
export const useInitSimulatorAccount = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof initSimulatorAccount>>, TError,InitSimulatorAccountMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof initSimulatorAccount>>,
        TError,
        InitSimulatorAccountMutationVariables,
        TContext
      > => {
      return useMutation(getInitSimulatorAccountMutationOptions(options), queryClient);
    }

export type getSimulatorAccountResponse200 = {
  data: SimAccountDTO
  status: 200
}

export type getSimulatorAccountResponse404 = {
  data: void
  status: 404
}

export type getSimulatorAccountResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type getSimulatorAccountResponse503 = {
  data: void
  status: 503
}

export type getSimulatorAccountResponseSuccess = (getSimulatorAccountResponse200) & {
  headers: Headers;
};
export type getSimulatorAccountResponseError = (getSimulatorAccountResponse404 | getSimulatorAccountResponse422 | getSimulatorAccountResponse503) & {
  headers: Headers;
};

export type getSimulatorAccountResponse = (getSimulatorAccountResponseSuccess | getSimulatorAccountResponseError)

export const getGetSimulatorAccountUrl = (accountId: string,) => {




  return `/api/v1/simulator/accounts/${accountId}`
}

/**
 * @summary Get Simulator Account Route
 */
export const getSimulatorAccount = async (accountId: string, options?: RequestInit): Promise<getSimulatorAccountResponse> => {

  const res = await fetch(getGetSimulatorAccountUrl(accountId),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: getSimulatorAccountResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as getSimulatorAccountResponse
}





export const getGetSimulatorAccountQueryKey = (accountId: string,) => {
    const queryKey = [
    `/api/v1/simulator/accounts/${accountId}`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof getSimulatorAccount>>, void | HTTPValidationError>;
    }


export const getGetSimulatorAccountQueryOptions = <TData = Awaited<ReturnType<typeof getSimulatorAccount>>, TError = void | HTTPValidationError>(accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getSimulatorAccount>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetSimulatorAccountQueryKey(accountId);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof getSimulatorAccount>>> = ({ signal }) => getSimulatorAccount(accountId, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, enabled: accountId !== null && accountId !== undefined, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getSimulatorAccount>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getSimulatorAccount>>, TError> }
}

export type GetSimulatorAccountQueryResult = NonNullable<Awaited<ReturnType<typeof getSimulatorAccount>>>
export type GetSimulatorAccountQueryError = void | HTTPValidationError


/** @summary Get Simulator Account Route */
export function useGetSimulatorAccount<TData = Awaited<ReturnType<typeof getSimulatorAccount>>, TError = void | HTTPValidationError>(
 accountId: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getSimulatorAccount>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getSimulatorAccount>>,
          TError,
          Awaited<ReturnType<typeof getSimulatorAccount>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getSimulatorAccount>>, TError> }
/** @summary Get Simulator Account Route */
export function useGetSimulatorAccount<TData = Awaited<ReturnType<typeof getSimulatorAccount>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getSimulatorAccount>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getSimulatorAccount>>,
          TError,
          Awaited<ReturnType<typeof getSimulatorAccount>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getSimulatorAccount>>, TError> }
/** @summary Get Simulator Account Route */
export function useGetSimulatorAccount<TData = Awaited<ReturnType<typeof getSimulatorAccount>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getSimulatorAccount>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getSimulatorAccount>>, TError> }
/** @summary Get Simulator Account Route */
export function useGetSimulatorAccount<TData = Awaited<ReturnType<typeof getSimulatorAccount>>, TError = void | HTTPValidationError>(
 accountId: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getSimulatorAccount>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getSimulatorAccount>>, TError> } {

  const queryOptions = getGetSimulatorAccountQueryOptions(accountId,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof getSimulatorAccount>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type runSimulatorDstResponse200 = {
  data: SimDstReportDTO
  status: 200
}

export type runSimulatorDstResponse422 = {
  data: void
  status: 422
}

export type runSimulatorDstResponseSuccess = (runSimulatorDstResponse200) & {
  headers: Headers;
};
export type runSimulatorDstResponseError = (runSimulatorDstResponse422) & {
  headers: Headers;
};

export type runSimulatorDstResponse = (runSimulatorDstResponseSuccess | runSimulatorDstResponseError)

export const getRunSimulatorDstUrl = () => {




  return `/api/v1/simulator/dst/run`
}

/**
 * @summary Post Simulator Dst Run Route
 */
export const runSimulatorDst = async (simDstRunRequestDTO: SimDstRunRequestDTO, options?: RequestInit): Promise<runSimulatorDstResponse> => {

  const res = await fetch(getRunSimulatorDstUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(simDstRunRequestDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: runSimulatorDstResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as runSimulatorDstResponse
}





export const getRunSimulatorDstMutationKey = () => ['runSimulatorDst'] as const;

export const getRunSimulatorDstMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof runSimulatorDst>>, TError,RunSimulatorDstMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof runSimulatorDst>>, TError,RunSimulatorDstMutationVariables, TContext> => {

const mutationKey = getRunSimulatorDstMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof runSimulatorDst>>, RunSimulatorDstMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  runSimulatorDst(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type RunSimulatorDstMutationResult = NonNullable<Awaited<ReturnType<typeof runSimulatorDst>>>
    export type RunSimulatorDstMutationBody = SimDstRunRequestDTO
    export type RunSimulatorDstMutationError = void
    export type RunSimulatorDstMutationVariables = {data: SimDstRunRequestDTO}

    /** @summary Post Simulator Dst Run Route */
export const useRunSimulatorDst = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof runSimulatorDst>>, TError,RunSimulatorDstMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof runSimulatorDst>>,
        TError,
        RunSimulatorDstMutationVariables,
        TContext
      > => {
      return useMutation(getRunSimulatorDstMutationOptions(options), queryClient);
    }

export type listSimulatorEventsResponse200 = {
  data: SimEventDTO[]
  status: 200
}

export type listSimulatorEventsResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listSimulatorEventsResponse503 = {
  data: void
  status: 503
}

export type listSimulatorEventsResponseSuccess = (listSimulatorEventsResponse200) & {
  headers: Headers;
};
export type listSimulatorEventsResponseError = (listSimulatorEventsResponse422 | listSimulatorEventsResponse503) & {
  headers: Headers;
};

export type listSimulatorEventsResponse = (listSimulatorEventsResponseSuccess | listSimulatorEventsResponseError)

export const getListSimulatorEventsUrl = (params?: ListSimulatorEventsParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/simulator/events?${stringifiedParams}` : `/api/v1/simulator/events`
}

/**
 * @summary Get Simulator Events Route
 */
export const listSimulatorEvents = async (params?: ListSimulatorEventsParams, options?: RequestInit): Promise<listSimulatorEventsResponse> => {

  const res = await fetch(getListSimulatorEventsUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listSimulatorEventsResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listSimulatorEventsResponse
}





export const getListSimulatorEventsQueryKey = (params?: ListSimulatorEventsParams,) => {
    const queryKey = [
    `/api/v1/simulator/events`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listSimulatorEvents>>, HTTPValidationError | void>;
    }


export const getListSimulatorEventsQueryOptions = <TData = Awaited<ReturnType<typeof listSimulatorEvents>>, TError = HTTPValidationError | void>(params?: ListSimulatorEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorEvents>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListSimulatorEventsQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listSimulatorEvents>>> = ({ signal }) => listSimulatorEvents(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listSimulatorEvents>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorEvents>>, TError> }
}

export type ListSimulatorEventsQueryResult = NonNullable<Awaited<ReturnType<typeof listSimulatorEvents>>>
export type ListSimulatorEventsQueryError = HTTPValidationError | void


/** @summary Get Simulator Events Route */
export function useListSimulatorEvents<TData = Awaited<ReturnType<typeof listSimulatorEvents>>, TError = HTTPValidationError | void>(
 params: undefined |  ListSimulatorEventsParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorEvents>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listSimulatorEvents>>,
          TError,
          Awaited<ReturnType<typeof listSimulatorEvents>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorEvents>>, TError> }
/** @summary Get Simulator Events Route */
export function useListSimulatorEvents<TData = Awaited<ReturnType<typeof listSimulatorEvents>>, TError = HTTPValidationError | void>(
 params?: ListSimulatorEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorEvents>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listSimulatorEvents>>,
          TError,
          Awaited<ReturnType<typeof listSimulatorEvents>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorEvents>>, TError> }
/** @summary Get Simulator Events Route */
export function useListSimulatorEvents<TData = Awaited<ReturnType<typeof listSimulatorEvents>>, TError = HTTPValidationError | void>(
 params?: ListSimulatorEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorEvents>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorEvents>>, TError> }
/** @summary Get Simulator Events Route */
export function useListSimulatorEvents<TData = Awaited<ReturnType<typeof listSimulatorEvents>>, TError = HTTPValidationError | void>(
 params?: ListSimulatorEventsParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorEvents>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorEvents>>, TError> } {

  const queryOptions = getListSimulatorEventsQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorEvents>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type listSimulatorOrdersResponse200 = {
  data: SimOrderDTO[]
  status: 200
}

export type listSimulatorOrdersResponse422 = {
  data: HTTPValidationError
  status: 422
}

export type listSimulatorOrdersResponse503 = {
  data: void
  status: 503
}

export type listSimulatorOrdersResponseSuccess = (listSimulatorOrdersResponse200) & {
  headers: Headers;
};
export type listSimulatorOrdersResponseError = (listSimulatorOrdersResponse422 | listSimulatorOrdersResponse503) & {
  headers: Headers;
};

export type listSimulatorOrdersResponse = (listSimulatorOrdersResponseSuccess | listSimulatorOrdersResponseError)

export const getListSimulatorOrdersUrl = (params?: ListSimulatorOrdersParams,) => {
  const normalizedParams = new URLSearchParams();

  Object.entries(params || {}).forEach(([key, value]) => {

    if (value !== undefined) {
      normalizedParams.append(key, value === null ? 'null' : String(value))
    }
  });

  const stringifiedParams = normalizedParams.toString();

  return stringifiedParams.length > 0 ? `/api/v1/simulator/orders?${stringifiedParams}` : `/api/v1/simulator/orders`
}

/**
 * @summary Get Simulator Orders Route
 */
export const listSimulatorOrders = async (params?: ListSimulatorOrdersParams, options?: RequestInit): Promise<listSimulatorOrdersResponse> => {

  const res = await fetch(getListSimulatorOrdersUrl(params),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listSimulatorOrdersResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listSimulatorOrdersResponse
}





export const getListSimulatorOrdersQueryKey = (params?: ListSimulatorOrdersParams,) => {
    const queryKey = [
    `/api/v1/simulator/orders`, ...(params ? [params] : [])
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listSimulatorOrders>>, HTTPValidationError | void>;
    }


export const getListSimulatorOrdersQueryOptions = <TData = Awaited<ReturnType<typeof listSimulatorOrders>>, TError = HTTPValidationError | void>(params?: ListSimulatorOrdersParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorOrders>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListSimulatorOrdersQueryKey(params);



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listSimulatorOrders>>> = ({ signal }) => listSimulatorOrders(params, { ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listSimulatorOrders>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorOrders>>, TError> }
}

export type ListSimulatorOrdersQueryResult = NonNullable<Awaited<ReturnType<typeof listSimulatorOrders>>>
export type ListSimulatorOrdersQueryError = HTTPValidationError | void


/** @summary Get Simulator Orders Route */
export function useListSimulatorOrders<TData = Awaited<ReturnType<typeof listSimulatorOrders>>, TError = HTTPValidationError | void>(
 params: undefined |  ListSimulatorOrdersParams, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorOrders>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listSimulatorOrders>>,
          TError,
          Awaited<ReturnType<typeof listSimulatorOrders>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorOrders>>, TError> }
/** @summary Get Simulator Orders Route */
export function useListSimulatorOrders<TData = Awaited<ReturnType<typeof listSimulatorOrders>>, TError = HTTPValidationError | void>(
 params?: ListSimulatorOrdersParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorOrders>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listSimulatorOrders>>,
          TError,
          Awaited<ReturnType<typeof listSimulatorOrders>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorOrders>>, TError> }
/** @summary Get Simulator Orders Route */
export function useListSimulatorOrders<TData = Awaited<ReturnType<typeof listSimulatorOrders>>, TError = HTTPValidationError | void>(
 params?: ListSimulatorOrdersParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorOrders>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorOrders>>, TError> }
/** @summary Get Simulator Orders Route */
export function useListSimulatorOrders<TData = Awaited<ReturnType<typeof listSimulatorOrders>>, TError = HTTPValidationError | void>(
 params?: ListSimulatorOrdersParams, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorOrders>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorOrders>>, TError> } {

  const queryOptions = getListSimulatorOrdersQueryOptions(params,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorOrders>>, TError> };

  return withQueryKey(query, queryOptions.queryKey);
}







export type submitSimulatorOrderResponse200 = {
  data: SimOrderDTO
  status: 200
}

export type submitSimulatorOrderResponse404 = {
  data: void
  status: 404
}

export type submitSimulatorOrderResponse409 = {
  data: void
  status: 409
}

export type submitSimulatorOrderResponse422 = {
  data: void
  status: 422
}

export type submitSimulatorOrderResponse503 = {
  data: void
  status: 503
}

export type submitSimulatorOrderResponseSuccess = (submitSimulatorOrderResponse200) & {
  headers: Headers;
};
export type submitSimulatorOrderResponseError = (submitSimulatorOrderResponse404 | submitSimulatorOrderResponse409 | submitSimulatorOrderResponse422 | submitSimulatorOrderResponse503) & {
  headers: Headers;
};

export type submitSimulatorOrderResponse = (submitSimulatorOrderResponseSuccess | submitSimulatorOrderResponseError)

export const getSubmitSimulatorOrderUrl = () => {




  return `/api/v1/simulator/orders`
}

/**
 * @summary Post Simulator Order Route
 */
export const submitSimulatorOrder = async (simOrderSubmitDTO: SimOrderSubmitDTO, options?: RequestInit): Promise<submitSimulatorOrderResponse> => {

  const res = await fetch(getSubmitSimulatorOrderUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(simOrderSubmitDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: submitSimulatorOrderResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as submitSimulatorOrderResponse
}





export const getSubmitSimulatorOrderMutationKey = () => ['submitSimulatorOrder'] as const;

export const getSubmitSimulatorOrderMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof submitSimulatorOrder>>, TError,SubmitSimulatorOrderMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof submitSimulatorOrder>>, TError,SubmitSimulatorOrderMutationVariables, TContext> => {

const mutationKey = getSubmitSimulatorOrderMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof submitSimulatorOrder>>, SubmitSimulatorOrderMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  submitSimulatorOrder(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type SubmitSimulatorOrderMutationResult = NonNullable<Awaited<ReturnType<typeof submitSimulatorOrder>>>
    export type SubmitSimulatorOrderMutationBody = SimOrderSubmitDTO
    export type SubmitSimulatorOrderMutationError = void
    export type SubmitSimulatorOrderMutationVariables = {data: SimOrderSubmitDTO}

    /** @summary Post Simulator Order Route */
export const useSubmitSimulatorOrder = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof submitSimulatorOrder>>, TError,SubmitSimulatorOrderMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof submitSimulatorOrder>>,
        TError,
        SubmitSimulatorOrderMutationVariables,
        TContext
      > => {
      return useMutation(getSubmitSimulatorOrderMutationOptions(options), queryClient);
    }

export type cancelSimulatorOrderResponse200 = {
  data: SimCancelDTO
  status: 200
}

export type cancelSimulatorOrderResponse404 = {
  data: void
  status: 404
}

export type cancelSimulatorOrderResponse409 = {
  data: void
  status: 409
}

export type cancelSimulatorOrderResponse422 = {
  data: void
  status: 422
}

export type cancelSimulatorOrderResponse503 = {
  data: void
  status: 503
}

export type cancelSimulatorOrderResponseSuccess = (cancelSimulatorOrderResponse200) & {
  headers: Headers;
};
export type cancelSimulatorOrderResponseError = (cancelSimulatorOrderResponse404 | cancelSimulatorOrderResponse409 | cancelSimulatorOrderResponse422 | cancelSimulatorOrderResponse503) & {
  headers: Headers;
};

export type cancelSimulatorOrderResponse = (cancelSimulatorOrderResponseSuccess | cancelSimulatorOrderResponseError)

export const getCancelSimulatorOrderUrl = (orderId: string,) => {




  return `/api/v1/simulator/orders/${orderId}/cancel`
}

/**
 * @summary Post Simulator Cancel Route
 */
export const cancelSimulatorOrder = async (orderId: string,
    simCancelInputDTO: SimCancelInputDTO, options?: RequestInit): Promise<cancelSimulatorOrderResponse> => {

  const res = await fetch(getCancelSimulatorOrderUrl(orderId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(simCancelInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: cancelSimulatorOrderResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as cancelSimulatorOrderResponse
}





export const getCancelSimulatorOrderMutationKey = () => ['cancelSimulatorOrder'] as const;

export const getCancelSimulatorOrderMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof cancelSimulatorOrder>>, TError,CancelSimulatorOrderMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof cancelSimulatorOrder>>, TError,CancelSimulatorOrderMutationVariables, TContext> => {

const mutationKey = getCancelSimulatorOrderMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof cancelSimulatorOrder>>, CancelSimulatorOrderMutationVariables> = (props) => {
          const {orderId,data} = props ?? {};

          return  cancelSimulatorOrder(orderId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type CancelSimulatorOrderMutationResult = NonNullable<Awaited<ReturnType<typeof cancelSimulatorOrder>>>
    export type CancelSimulatorOrderMutationBody = SimCancelInputDTO
    export type CancelSimulatorOrderMutationError = void
    export type CancelSimulatorOrderMutationVariables = {orderId: string;data: SimCancelInputDTO}

    /** @summary Post Simulator Cancel Route */
export const useCancelSimulatorOrder = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof cancelSimulatorOrder>>, TError,CancelSimulatorOrderMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof cancelSimulatorOrder>>,
        TError,
        CancelSimulatorOrderMutationVariables,
        TContext
      > => {
      return useMutation(getCancelSimulatorOrderMutationOptions(options), queryClient);
    }

export type fillSimulatorOrderResponse200 = {
  data: SimFillDTO
  status: 200
}

export type fillSimulatorOrderResponse404 = {
  data: void
  status: 404
}

export type fillSimulatorOrderResponse409 = {
  data: void
  status: 409
}

export type fillSimulatorOrderResponse422 = {
  data: void
  status: 422
}

export type fillSimulatorOrderResponse503 = {
  data: void
  status: 503
}

export type fillSimulatorOrderResponseSuccess = (fillSimulatorOrderResponse200) & {
  headers: Headers;
};
export type fillSimulatorOrderResponseError = (fillSimulatorOrderResponse404 | fillSimulatorOrderResponse409 | fillSimulatorOrderResponse422 | fillSimulatorOrderResponse503) & {
  headers: Headers;
};

export type fillSimulatorOrderResponse = (fillSimulatorOrderResponseSuccess | fillSimulatorOrderResponseError)

export const getFillSimulatorOrderUrl = (orderId: string,) => {




  return `/api/v1/simulator/orders/${orderId}/fill`
}

/**
 * @summary Post Simulator Fill Route
 */
export const fillSimulatorOrder = async (orderId: string,
    simFillInputDTO: SimFillInputDTO, options?: RequestInit): Promise<fillSimulatorOrderResponse> => {

  const res = await fetch(getFillSimulatorOrderUrl(orderId),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(simFillInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: fillSimulatorOrderResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as fillSimulatorOrderResponse
}





export const getFillSimulatorOrderMutationKey = () => ['fillSimulatorOrder'] as const;

export const getFillSimulatorOrderMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof fillSimulatorOrder>>, TError,FillSimulatorOrderMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof fillSimulatorOrder>>, TError,FillSimulatorOrderMutationVariables, TContext> => {

const mutationKey = getFillSimulatorOrderMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof fillSimulatorOrder>>, FillSimulatorOrderMutationVariables> = (props) => {
          const {orderId,data} = props ?? {};

          return  fillSimulatorOrder(orderId,data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type FillSimulatorOrderMutationResult = NonNullable<Awaited<ReturnType<typeof fillSimulatorOrder>>>
    export type FillSimulatorOrderMutationBody = SimFillInputDTO
    export type FillSimulatorOrderMutationError = void
    export type FillSimulatorOrderMutationVariables = {orderId: string;data: SimFillInputDTO}

    /** @summary Post Simulator Fill Route */
export const useFillSimulatorOrder = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof fillSimulatorOrder>>, TError,FillSimulatorOrderMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof fillSimulatorOrder>>,
        TError,
        FillSimulatorOrderMutationVariables,
        TContext
      > => {
      return useMutation(getFillSimulatorOrderMutationOptions(options), queryClient);
    }

export type reconcileSimulatorAccountResponse200 = {
  data: SimReconcileResultDTO
  status: 200
}

export type reconcileSimulatorAccountResponse404 = {
  data: void
  status: 404
}

export type reconcileSimulatorAccountResponse422 = {
  data: void
  status: 422
}

export type reconcileSimulatorAccountResponse503 = {
  data: void
  status: 503
}

export type reconcileSimulatorAccountResponseSuccess = (reconcileSimulatorAccountResponse200) & {
  headers: Headers;
};
export type reconcileSimulatorAccountResponseError = (reconcileSimulatorAccountResponse404 | reconcileSimulatorAccountResponse422 | reconcileSimulatorAccountResponse503) & {
  headers: Headers;
};

export type reconcileSimulatorAccountResponse = (reconcileSimulatorAccountResponseSuccess | reconcileSimulatorAccountResponseError)

export const getReconcileSimulatorAccountUrl = () => {




  return `/api/v1/simulator/reconcile`
}

/**
 * @summary Post Simulator Reconcile Route
 */
export const reconcileSimulatorAccount = async (simReconcileInputDTO: SimReconcileInputDTO, options?: RequestInit): Promise<reconcileSimulatorAccountResponse> => {

  const res = await fetch(getReconcileSimulatorAccountUrl(),
  {
    ...options,
    method: 'POST',
    headers: getHeaders({ 'Content-Type': 'application/json' }, options?.headers),
    body: JSON.stringify(simReconcileInputDTO)
  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: reconcileSimulatorAccountResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as reconcileSimulatorAccountResponse
}





export const getReconcileSimulatorAccountMutationKey = () => ['reconcileSimulatorAccount'] as const;

export const getReconcileSimulatorAccountMutationOptions = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof reconcileSimulatorAccount>>, TError,ReconcileSimulatorAccountMutationVariables, TContext>, fetch?: RequestInit}
): UseMutationOptions<Awaited<ReturnType<typeof reconcileSimulatorAccount>>, TError,ReconcileSimulatorAccountMutationVariables, TContext> => {

const mutationKey = getReconcileSimulatorAccountMutationKey();
const {mutation: mutationOptions, fetch: fetchOptions} = options ?
      options.mutation && 'mutationKey' in options.mutation && options.mutation.mutationKey ?
      options
      : {...options, mutation: {...options.mutation, mutationKey}}
      : {mutation: { mutationKey, }, fetch: undefined};




      const mutationFn: MutationFunction<Awaited<ReturnType<typeof reconcileSimulatorAccount>>, ReconcileSimulatorAccountMutationVariables> = (props) => {
          const {data} = props ?? {};

          return  reconcileSimulatorAccount(data,fetchOptions)
        }






  return  { mutationFn, ...mutationOptions }}

    export type ReconcileSimulatorAccountMutationResult = NonNullable<Awaited<ReturnType<typeof reconcileSimulatorAccount>>>
    export type ReconcileSimulatorAccountMutationBody = SimReconcileInputDTO
    export type ReconcileSimulatorAccountMutationError = void
    export type ReconcileSimulatorAccountMutationVariables = {data: SimReconcileInputDTO}

    /** @summary Post Simulator Reconcile Route */
export const useReconcileSimulatorAccount = <TError = void,
    TContext = unknown>(options?: { mutation?:UseMutationOptions<Awaited<ReturnType<typeof reconcileSimulatorAccount>>, TError,ReconcileSimulatorAccountMutationVariables, TContext>, fetch?: RequestInit}
 , queryClient?: QueryClient): UseMutationResult<
        Awaited<ReturnType<typeof reconcileSimulatorAccount>>,
        TError,
        ReconcileSimulatorAccountMutationVariables,
        TContext
      > => {
      return useMutation(getReconcileSimulatorAccountMutationOptions(options), queryClient);
    }

export type listSimulatorTemplatesResponse200 = {
  data: ListSimulatorTemplates200Item[]
  status: 200
}

export type listSimulatorTemplatesResponse503 = {
  data: void
  status: 503
}

export type listSimulatorTemplatesResponseSuccess = (listSimulatorTemplatesResponse200) & {
  headers: Headers;
};
export type listSimulatorTemplatesResponseError = (listSimulatorTemplatesResponse503) & {
  headers: Headers;
};

export type listSimulatorTemplatesResponse = (listSimulatorTemplatesResponseSuccess | listSimulatorTemplatesResponseError)

export const getListSimulatorTemplatesUrl = () => {




  return `/api/v1/simulator/templates`
}

/**
 * @summary Get Simulator Templates Route
 */
export const listSimulatorTemplates = async ( options?: RequestInit): Promise<listSimulatorTemplatesResponse> => {

  const res = await fetch(getListSimulatorTemplatesUrl(),
  {
    ...options,
    method: 'GET'


  }
)


  const body = [204, 205, 304].includes(res.status) ? null : await res.text();

  const data: listSimulatorTemplatesResponse['data'] = body ? JSON.parse(body) : {}
  return { data, status: res.status, headers: res.headers } as listSimulatorTemplatesResponse
}





export const getListSimulatorTemplatesQueryKey = () => {
    const queryKey = [
    `/api/v1/simulator/templates`
    ] as const;
    return queryKey as DataTag<typeof queryKey, Awaited<ReturnType<typeof listSimulatorTemplates>>, void>;
    }


export const getListSimulatorTemplatesQueryOptions = <TData = Awaited<ReturnType<typeof listSimulatorTemplates>>, TError = void>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorTemplates>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getListSimulatorTemplatesQueryKey();



    const queryFn: QueryFunction<Awaited<ReturnType<typeof listSimulatorTemplates>>> = ({ signal }) => listSimulatorTemplates({ ...(signal ? { signal } : {}), ...fetchOptions });





   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof listSimulatorTemplates>>, TError, TData> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorTemplates>>, TError> }
}

export type ListSimulatorTemplatesQueryResult = NonNullable<Awaited<ReturnType<typeof listSimulatorTemplates>>>
export type ListSimulatorTemplatesQueryError = void


/** @summary Get Simulator Templates Route */
export function useListSimulatorTemplates<TData = Awaited<ReturnType<typeof listSimulatorTemplates>>, TError = void>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorTemplates>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof listSimulatorTemplates>>,
          TError,
          Awaited<ReturnType<typeof listSimulatorTemplates>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorTemplates>>, TError> }
/** @summary Get Simulator Templates Route */
export function useListSimulatorTemplates<TData = Awaited<ReturnType<typeof listSimulatorTemplates>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorTemplates>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof listSimulatorTemplates>>,
          TError,
          Awaited<ReturnType<typeof listSimulatorTemplates>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorTemplates>>, TError> }
/** @summary Get Simulator Templates Route */
export function useListSimulatorTemplates<TData = Awaited<ReturnType<typeof listSimulatorTemplates>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorTemplates>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorTemplates>>, TError> }
/** @summary Get Simulator Templates Route */
export function useListSimulatorTemplates<TData = Awaited<ReturnType<typeof listSimulatorTemplates>>, TError = void>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof listSimulatorTemplates>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorTemplates>>, TError> } {

  const queryOptions = getListSimulatorTemplatesQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, Awaited<ReturnType<typeof listSimulatorTemplates>>, TError> };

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
