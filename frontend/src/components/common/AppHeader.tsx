import { useState } from 'react'
import { Link, useNavigate, useLocation } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from '@/components/ui/dropdown-menu'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import SafeIcon from './SafeIcon'
import { useAuth } from '@/contexts/AuthContext'
import api from '@/services/api'

export default function AppHeader() {
  const { user, signOut } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  const navItems = [
    { label: 'Dashboard', to: '/dashboard', icon: 'LayoutDashboard' },
    { label: 'Live Session', to: '/live', icon: 'Video' },
    { label: 'Quick Consult', to: '/quick-consult', icon: 'Zap' },
    { label: 'Audit Trail', to: '/audit', icon: 'FileText' },
  ]

  const isActive = (to: string) => location.pathname.startsWith(to)

  const handleSignOut = async () => {
    try { await api.post('/api/auth/logout') } catch { /* ignore */ }
    await signOut()
    navigate('/login')
  }

  const getUserInitials = (email: string) => email.split('@')[0].split('.').map(p => p.charAt(0).toUpperCase()).join('').slice(0, 2)

  const email = user?.email || 'clinician@minerva.health'
  const photo = user?.photoURL || undefined

  return (
    <header className="sticky top-0 z-50 w-full border-b border-border bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
      <div className="container mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex h-16 items-center justify-between">
          <Link to="/dashboard" className="flex items-center gap-2 hover:opacity-80 transition-opacity">
            <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center">
              <SafeIcon name="Stethoscope" size={20} color="white" />
            </div>
            <span className="text-xl font-semibold text-foreground">Minerva</span>
          </Link>

          <nav className="hidden md:flex items-center gap-1">
            {navItems.map(item => (
              <Link key={item.to} to={item.to}>
                <Button variant={isActive(item.to) ? 'secondary' : 'ghost'} className="gap-2">
                  <SafeIcon name={item.icon} size={16} />
                  {item.label}
                </Button>
              </Link>
            ))}
          </nav>

          <div className="flex items-center gap-2">
            <Button variant="ghost" size="icon" className="md:hidden" onClick={() => setMobileMenuOpen(!mobileMenuOpen)} aria-label="Toggle menu">
              <SafeIcon name={mobileMenuOpen ? 'X' : 'Menu'} size={20} />
            </Button>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" className="relative h-10 w-10 rounded-full">
                  <Avatar className="h-10 w-10">
                    <AvatarImage src={photo} alt={email} />
                    <AvatarFallback className="bg-primary text-primary-foreground">{getUserInitials(email)}</AvatarFallback>
                  </Avatar>
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <div className="flex items-center justify-start gap-2 p-2">
                  <div className="flex flex-col space-y-1">
                    <p className="text-sm font-medium">{email.split('@')[0]}</p>
                    <p className="text-xs text-muted-foreground">{email}</p>
                  </div>
                </div>
                <DropdownMenuSeparator />
                <DropdownMenuItem onClick={handleSignOut} className="text-destructive focus:text-destructive cursor-pointer">
                  <SafeIcon name="LogOut" size={16} className="mr-2" />
                  Sign Out
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>

        {mobileMenuOpen && (
          <div className="md:hidden border-t border-border py-4">
            <nav className="flex flex-col gap-2">
              {navItems.map(item => (
                <Link key={item.to} to={item.to} className="w-full" onClick={() => setMobileMenuOpen(false)}>
                  <Button variant={isActive(item.to) ? 'secondary' : 'ghost'} className="w-full justify-start gap-2">
                    <SafeIcon name={item.icon} size={16} />
                    {item.label}
                  </Button>
                </Link>
              ))}
            </nav>
          </div>
        )}
      </div>
    </header>
  )
}
