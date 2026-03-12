import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import SafeIcon from '@/components/common/SafeIcon'

interface Props {
  reasoning: string
  multimodalInsights?: string
}

export default function ReasoningSection({ reasoning, multimodalInsights }: Props) {
  return (
    <div className="space-y-4">
      {multimodalInsights && (
        <Card className="border-2 border-violet-200 dark:border-violet-800 bg-violet-50/40 dark:bg-violet-950/20">
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-base">
              <span className="flex items-center justify-center w-7 h-7 rounded-md bg-violet-500 text-white flex-shrink-0">
                <SafeIcon name="ImagePlay" size={14} />
              </span>
              <span className="text-violet-900 dark:text-violet-100">Insights from Images &amp; Video</span>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-violet-800 dark:text-violet-200 leading-relaxed">{multimodalInsights}</p>
          </CardContent>
        </Card>
      )}

      <Card className="border-2 border-primary/20 bg-primary/5">
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-base">
            <span className="flex items-center justify-center w-7 h-7 rounded-md bg-primary text-primary-foreground flex-shrink-0">
              <SafeIcon name="Brain" size={14} />
            </span>
            Clinical Reasoning
          </CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-foreground leading-relaxed">{reasoning}</p>
        </CardContent>
      </Card>
    </div>
  )
}
