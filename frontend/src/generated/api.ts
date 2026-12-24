import {
  useQuery
} from '@tanstack/react-query';
import type {
  DataTag,
  DefinedInitialDataOptions,
  DefinedUseQueryResult,
  QueryClient,
  QueryFunction,
  QueryKey,
  UndefinedInitialDataOptions,
  UseQueryOptions,
  UseQueryResult
} from '@tanstack/react-query';

export interface Check {
  created_at: string;
  id: string;
}

export interface HTTPValidationError {
  detail?: ValidationError[];
}

export interface Status {
  execution: 'disabled';
  version: string;
}

export type ValidationErrorCtx = { [key: string]: unknown };

export type ValidationErrorLocItem = string | number;

export interface ValidationError {
  ctx?: ValidationErrorCtx;
  input?: unknown;
  loc: ValidationErrorLocItem[];
  msg: string;
  type: string;
}

/**
 * @summary Verification
 */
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





export const getGetVerificationQueryKey = (key?: string,) => {
    return [
    `/api/v1/checks/${key}`
    ] as const;
    }

    
export const getGetVerificationQueryOptions = <TData = Awaited<ReturnType<typeof getVerification>>, TError = HTTPValidationError>(key: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getVerification>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetVerificationQueryKey(key);

  

    const queryFn: QueryFunction<Awaited<ReturnType<typeof getVerification>>> = ({ signal }) => getVerification(key, { ...(signal ? { signal } : {}), ...fetchOptions });

      

      

   return  { queryKey, queryFn, enabled: !!(key), ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getVerification>>, TError, TData> & { queryKey: DataTag<QueryKey, TData, TError> }
}

export type GetVerificationQueryResult = NonNullable<Awaited<ReturnType<typeof getVerification>>>
export type GetVerificationQueryError = HTTPValidationError


export function useGetVerification<TData = Awaited<ReturnType<typeof getVerification>>, TError = HTTPValidationError>(
 key: string, options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getVerification>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getVerification>>,
          TError,
          Awaited<ReturnType<typeof getVerification>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, TData, TError> }
export function useGetVerification<TData = Awaited<ReturnType<typeof getVerification>>, TError = HTTPValidationError>(
 key: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getVerification>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getVerification>>,
          TError,
          Awaited<ReturnType<typeof getVerification>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, TData, TError> }
export function useGetVerification<TData = Awaited<ReturnType<typeof getVerification>>, TError = HTTPValidationError>(
 key: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getVerification>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, TData, TError> }
/**
 * @summary Verification
 */

export function useGetVerification<TData = Awaited<ReturnType<typeof getVerification>>, TError = HTTPValidationError>(
 key: string, options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getVerification>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient 
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, TData, TError> } {

  const queryOptions = getGetVerificationQueryOptions(key,options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, TData, TError> };

  query.queryKey = queryOptions.queryKey ;

  return query;
}





/**
 * @summary Status
 */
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
    return [
    `/api/v1/status`
    ] as const;
    }

    
export const getGetStatusQueryOptions = <TData = Awaited<ReturnType<typeof getStatus>>, TError = unknown>( options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getStatus>>, TError, TData>>, fetch?: RequestInit}
) => {

const {query: queryOptions, fetch: fetchOptions} = options ?? {};

  const queryKey =  queryOptions?.queryKey ?? getGetStatusQueryKey();

  

    const queryFn: QueryFunction<Awaited<ReturnType<typeof getStatus>>> = ({ signal }) => getStatus({ ...(signal ? { signal } : {}), ...fetchOptions });

      

      

   return  { queryKey, queryFn, ...queryOptions} as UseQueryOptions<Awaited<ReturnType<typeof getStatus>>, TError, TData> & { queryKey: DataTag<QueryKey, TData, TError> }
}

export type GetStatusQueryResult = NonNullable<Awaited<ReturnType<typeof getStatus>>>
export type GetStatusQueryError = unknown


export function useGetStatus<TData = Awaited<ReturnType<typeof getStatus>>, TError = unknown>(
  options: { query:Partial<UseQueryOptions<Awaited<ReturnType<typeof getStatus>>, TError, TData>> & Pick<
        DefinedInitialDataOptions<
          Awaited<ReturnType<typeof getStatus>>,
          TError,
          Awaited<ReturnType<typeof getStatus>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  DefinedUseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, TData, TError> }
export function useGetStatus<TData = Awaited<ReturnType<typeof getStatus>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getStatus>>, TError, TData>> & Pick<
        UndefinedInitialDataOptions<
          Awaited<ReturnType<typeof getStatus>>,
          TError,
          Awaited<ReturnType<typeof getStatus>>
        > , 'initialData'
      >, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, TData, TError> }
export function useGetStatus<TData = Awaited<ReturnType<typeof getStatus>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getStatus>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient
  ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, TData, TError> }
/**
 * @summary Status
 */

export function useGetStatus<TData = Awaited<ReturnType<typeof getStatus>>, TError = unknown>(
  options?: { query?:Partial<UseQueryOptions<Awaited<ReturnType<typeof getStatus>>, TError, TData>>, fetch?: RequestInit}
 , queryClient?: QueryClient 
 ):  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, TData, TError> } {

  const queryOptions = getGetStatusQueryOptions(options)

  const query = useQuery(queryOptions, queryClient) as  UseQueryResult<TData, TError> & { queryKey: DataTag<QueryKey, TData, TError> };

  query.queryKey = queryOptions.queryKey ;

  return query;
}
