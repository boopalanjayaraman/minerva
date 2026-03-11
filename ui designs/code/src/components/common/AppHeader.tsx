
import { useState } from 'react'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar'
import SafeIcon from '@/components/common/SafeIcon'

interface AppHeaderProps {
  currentPath?: string
  userEmail?: string
  userAvatar?: string
}

export default function AppHeader({
  currentPath = '',
  userEmail = 'clinician@minerva.health',
  userAvatar,
}: AppHeaderProps) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  const navItems = [
    { label: 'Dashboard', href: './dashboard.html', icon: 'LayoutDashboard' },
    { label: 'Live Session', href: './live-session.html', icon: 'Video' },
    { label: 'Audit Trail', href: './audit-trail.html', icon: 'FileText' },
  ]

  const isActive = (href: string) => {
    return currentPath.includes(href.replace('./', '').replace('.html', ''))
  }

  const handleSignOut = () => {
    // In production, this would call POST /api/auth/logout
    window.location.href = './login.html'
  }

  const getUserInitials = (email: string) => {
    return email
      .split('@')[0]
      .split('.')
      .map(part => part.charAt(0).toUpperCase())
      .join('')
      .slice(0, 2)
  }

  return (
    <header className="sticky top-0 z-50 w-full border-b border-border bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/60">
      <div className="container mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex h-16 items-center justify-between">
          {/* Logo & Brand */}
          <a href="./dashboard.html" className="flex items-center gap-2 hover:opacity-80 transition-opacity">
            <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center">
              <SafeIcon name="Stethoscope" size={20} color="white" />
            </div>
            <span className="text-xl font-semibold text-foreground">Minerva</span>
          </a>

          {/* Desktop Navigation */}
          <nav className="hidden md:flex items-center gap-1">
            {navItems.map(item => (
              <a key={item.href} href={item.href}>
                <Button
                  variant={isActive(item.href) ? 'secondary' : 'ghost'}
                  className="gap-2"
                >
                  <SafeIcon name={item.icon} size={16} />
                  {item.label}
                </Button>
              </a>
            ))}
          </nav>

          {/* User Menu */}
          <div className="flex items-center gap-2">
            {/* Mobile Menu Toggle */}
            <Button
              variant="ghost"
              size="icon"
              className="md:hidden"
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              aria-label="Toggle menu"
            >
              <SafeIcon name={mobileMenuOpen ? 'X' : 'Menu'} size={20} />
            </Button>

            {/* User Dropdown */}
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="ghost" className="relative h-10 w-10 rounded-full">
                  <Avatar className="h-10 w-10">
                    <AvatarImage src={userAvatar} alt={userEmail} />
                    <AvatarFallback className="bg-primary text-primary-foreground">
                      {getUserInitials(userEmail)}
                    </AvatarFallback>
                  </Avatar>
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <div className="flex items-center justify-start gap-2 p-2">
                  <div className="flex flex-col space-y-1">
                    <p className="text-sm font-medium leading-none">{userEmail.split('@')[0]}</p>
                    <p className="text-xs leading-none text-muted-foreground">{userEmail}</p>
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

        {/* Mobile Navigation Menu */}
        {mobileMenuOpen && (
          <div className="md:hidden border-t border-border py-4">
            <nav className="flex flex-col gap-2">
              {navItems.map(item => (
                <a key={item.href} href={item.href} className="w-full">
                  <Button
                    variant={isActive(item.href) ? 'secondary' : 'ghost'}
                    className="w-full justify-start gap-2"
                  >
                    <SafeIcon name={item.icon} size={16} />
                    {item.label}
                  </Button>
                </a>
              ))}
            </nav>
          </div>
        )}
      </div>
    </header>
  )
}
