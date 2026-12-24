import { useState } from 'react'
import './style.css'

const modules = ['Overview','Portfolio','Accounts','Investing','Risk','Taxes','Goals','Research','Markets','Operations','Reports','Settings'] as const

export function Shell({status}: {status: string}) {
 const [theme, setTheme] = useState(localStorage.getItem('theme') ?? 'system')
 return <div className="app" data-theme={theme}>
  <aside>
   <strong><svg width="32" height="32" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="currentColor"/><path d="M6 23V9l10 11L26 9v14" fill="none" stroke="var(--panel)" strokeWidth="3"/></svg>Maxfolio</strong>
   <small>Planned modules</small>
   <nav aria-label="Future workspaces">{modules.map((name,i)=><button key={name} disabled><span>{String(i+1).padStart(2,'0')}</span>{name}</button>)}</nav>
  </aside>
  <main>
   <header>Local workspace
    <select aria-label="Appearance" value={theme} onChange={event=>{
      localStorage.setItem('theme',event.target.value)
      setTheme(event.target.value)
    }}>
     <option value="system">System</option><option value="light">Light</option>
     <option value="dark">Dark</option><option value="contrast">High contrast</option>
    </select>
   </header>
   <section>
    <small>Development foundation</small>
    <h1>Workspace ready for development</h1>
    <p>Portfolio tools are planned. This build has no brokerage connection or financial data.</p>
   </section>
   <footer><span role="status">{status}</span><b>Trading disabled</b></footer>
  </main>
 </div>
}
