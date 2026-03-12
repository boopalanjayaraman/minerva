import { createElement, lazy, Suspense, type ComponentType } from 'react'
import { Circle, type LucideProps } from 'lucide-react'

interface SafeIconProps extends LucideProps { name: string }

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const iconCache = new Map<string, ComponentType<any>>()

export default function SafeIcon({ name, ...props }: SafeIconProps) {
  if (!iconCache.has(name)) {
    const IconComponent = lazy(() =>
      import('lucide-react').then((m) => {
        const icon = (m as unknown as Record<string, ComponentType<LucideProps>>)[name]
        return { default: icon || Circle }
      }).catch(() => ({ default: Circle }))
    )
    iconCache.set(name, IconComponent)
  }
  const IconComponent = iconCache.get(name) || Circle
  return <Suspense fallback={<Circle {...props} />}>{createElement(IconComponent, props)}</Suspense>
}
