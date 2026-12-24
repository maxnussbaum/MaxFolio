import {expect,test} from 'vitest'
import {render,screen,fireEvent} from '@testing-library/react'
import {Shell} from './Shell'
test('no financial controls are enabled',()=>{
 render(<Shell status="Offline"/>)
 const nav = screen.getByRole('navigation')
 expect(nav.querySelectorAll('button:disabled').length).toBe(12)
 expect(screen.getByText('Trading disabled')).toBeTruthy()
 fireEvent.change(screen.getByRole('combobox'),{target:{value:'dark'}})
 expect(document.querySelector('[data-theme="dark"]')).toBeTruthy()
})
