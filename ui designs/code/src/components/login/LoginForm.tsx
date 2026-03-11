
'use client'

import { useState } from 'react'
import { Button } from '@/components/ui/button'
import SafeIcon from '@/components/common/SafeIcon'

export default function LoginForm() {
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleGoogleSignIn = async () => {
    setIsLoading(true)
    setError(null)

    try {
      // In production, this would integrate with Google Sign-In SDK
      // For now, simulate successful authentication and redirect
      await new Promise(resolve => setTimeout(resolve, 800))

      // Log audit event: USER_LOGIN
      console.log('Audit Event: USER_LOGIN')

      // Redirect to dashboard
      window.location.href = './dashboard.html'
    } catch (err) {
      setError('Failed to sign in. Please try again.')
      setIsLoading(false)
    }
  }

  return (
    <div className="space-y-4">
      <Button
        onClick={handleGoogleSignIn}
        disabled={isLoading}
        size="lg"
        className="w-full gap-2 bg-white text-foreground hover:bg-gray-50 border border-border"
        variant="outline"
      >
        <SafeIcon name="Chrome" size={18} />
        {isLoading ? 'Signing in...' : 'Sign in with Google'}
      </Button>

      {error && (
        <div className="p-3 rounded-md bg-destructive/10 border border-destructive/20">
          <p className="text-sm text-destructive">{error}</p>
        </div>
      )}

      <div className="relative">
        <div className="absolute inset-0 flex items-center">
          <div className="w-full border-t border-border"></div>
        </div>
        <div className="relative flex justify-center text-xs uppercase">
          <span className="px-2 bg-background text-muted-foreground">Or continue as</span>
        </div>
      </div>

      <Button
        onClick={() => {
          // Demo mode: sign in as test clinician
          console.log('Audit Event: USER_LOGIN (Demo)')
          window.location.href = './dashboard.html'
        }}
        disabled={isLoading}
        size="lg"
        variant="secondary"
        className="w-full gap-2"
      >
        <SafeIcon name="User" size={18} />
        Demo Clinician
      </Button>

      <p className="text-xs text-muted-foreground text-center pt-2">
        Demo credentials: dr_smith@hospital.org
      </p>
    </div>
  )
}
