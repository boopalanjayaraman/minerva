
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import SafeIcon from '@/components/common/SafeIcon'

interface ReasoningSectionProps {
  reasoning: string
  isClient: boolean
}

export default function ReasoningSection({ reasoning, isClient }: ReasoningSectionProps) {
  return (
    <Card className={`border-2 border-primary/20 bg-primary/5 transition-opacity duration-300 ${isClient ? 'opacity-100' : 'opacity-95'}`}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <SafeIcon name="Brain" size={20} className="text-primary" />
          Gemini AI Reasoning
        </CardTitle>
      </CardHeader>
      <CardContent>
        <p className="transcript-text text-sm text-foreground leading-relaxed">
          {reasoning}
        </p>
      </CardContent>
    </Card>
  )
}
