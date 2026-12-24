import {createRoot} from 'react-dom/client'
import {QueryClient,QueryClientProvider} from '@tanstack/react-query'
import {createRootRoute, createRouter, RouterProvider} from '@tanstack/react-router'
import {useGetStatus} from './generated/api'
import {Shell} from './Shell'

function Workspace(){
 const {data,isPending}=useGetStatus({query:{retry:1,refetchInterval:60000}})
 const status = isPending ? 'Checking API…' : data?.status === 200 && data.data.execution==='disabled' ? 'API · v'+data.data.version : 'API unavailable'
 return <Shell status={status}/>
}
const router=createRouter({routeTree:createRootRoute({component:Workspace})})
const root=document.getElementById('root')
if(root) createRoot(root).render(<QueryClientProvider client={new QueryClient()}><RouterProvider router={router}/></QueryClientProvider>)
