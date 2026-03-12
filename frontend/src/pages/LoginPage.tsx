import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import SafeIcon from '@/components/common/SafeIcon'
import { useAuth } from '@/contexts/AuthContext'

export default function LoginPage() {
  const { user, loading, signInWithGoogle, setDemoUser } = useAuth()
  const navigate = useNavigate()
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => { if (!loading && user) navigate('/dashboard', { replace: true }) }, [user, loading])

  const handleGoogle = async () => {
    setIsLoading(true); setError(null)
    try {
      await signInWithGoogle()
    } catch (err: unknown) {
      const code = (err as { code?: string })?.code ?? ''
      const msg = (err as { message?: string })?.message ?? String(err)
      console.error('Sign-in error:', code, msg)
      setError(code ? `${code}: ${msg}` : msg)
    } finally {
      setIsLoading(false)
    }
  }

  const handleDemo = () => { setDemoUser(); navigate('/dashboard') }

  const BG = 'https://spark-builder.s3.us-east-1.amazonaws.com/image/2026/3/11/eeb930e0-aa74-40c2-868a-99a07af117cc.png'

  return (
    <div
      className="min-h-screen w-full flex items-center justify-center bg-cover bg-center bg-no-repeat relative"
      style={{ backgroundImage: `url('${BG}')` }}
    >
      {/* Dark overlay */}
      <div className="absolute inset-0 bg-black/40" />

      {/* Card */}
      <div className="relative z-10 w-full max-w-md px-4">
        <div className="bg-background/95 backdrop-blur supports-[backdrop-filter]:bg-background/80 rounded-lg shadow-lg p-8 md:p-10">

          {/* Logo */}
          <div className="flex flex-col items-center mb-8">
            <div className="w-12 h-12 rounded-lg bg-primary flex items-center justify-center mb-4">
              <SafeIcon name="CheckCircle" size={28} color="white" />
            </div>
            <h1 className="text-3xl font-bold text-foreground text-center">Minerva</h1>
            <p className="text-sm text-muted-foreground text-center mt-2">Healthcare AI Co-Pilot</p>
          </div>

          {/* Heading */}
          <div className="mb-8 text-center">
            <h2 className="text-xl font-semibold text-foreground mb-2">Welcome Back</h2>
            <p className="text-sm text-muted-foreground">Sign in with your healthcare credentials to access clinical sessions</p>
          </div>

          {/* Buttons */}
          <div className="space-y-4">
            <Button onClick={handleGoogle} disabled={isLoading || loading} size="lg" className="w-full gap-2" variant="outline">
              <SafeIcon name="Chrome" size={18} />
              {isLoading ? 'Signing in...' : 'Sign in with Google'}
            </Button>

            {error && <div className="p-3 rounded-md bg-destructive/10 border border-destructive/20"><p className="text-sm text-destructive">{error}</p></div>}

            <div className="relative">
              <div className="absolute inset-0 flex items-center"><div className="w-full border-t border-border" /></div>
              <div className="relative flex justify-center text-xs uppercase"><span className="px-2 bg-background/95 text-muted-foreground">Or continue as</span></div>
            </div>

            <Button onClick={handleDemo} disabled={isLoading} size="lg" variant="secondary" className="w-full gap-2">
              <SafeIcon name="User" size={18} />Demo Clinician
            </Button>
            <p className="text-xs text-muted-foreground text-center">Demo credentials: dr_smith@hospital.org</p>
          </div>

          {/* Footer */}
          <div className="mt-8 pt-6 border-t border-border text-center">
            <p className="text-xs text-muted-foreground">This is a secure healthcare application. All activities are logged for compliance.</p>
          </div>
        </div>
      </div>
    </div>
  )
}
