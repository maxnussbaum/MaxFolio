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
