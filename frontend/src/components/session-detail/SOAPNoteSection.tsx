import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import SafeIcon from '@/components/common/SafeIcon'
import { parseSOAPNote } from '@/types/session'
interface Props { soapNote: string; recommendedActions: string[] }
export default function SOAPNoteSection({ soapNote, recommendedActions }: Props) {
  const parsed = parseSOAPNote(soapNote)
  const items = [
    { key: 'subjective', label: 'Subjective', icon: 'MessageCircle', content: parsed.subjective, color: 'bg-blue-50 border-blue-200 dark:bg-blue-950 dark:border-blue-800' },
    { key: 'objective', label: 'Objective', icon: 'Activity', content: parsed.objective, color: 'bg-green-50 border-green-200 dark:bg-green-950 dark:border-green-800' },
    { key: 'assessment', label: 'Assessment', icon: 'CheckCircle2', content: parsed.assessment, color: 'bg-amber-50 border-amber-200 dark:bg-amber-950 dark:border-amber-800' },
    { key: 'plan', label: 'Plan', icon: 'Clipboard', content: parsed.plan + (recommendedActions.length ? '\n\nRecommended Actions:\n' + recommendedActions.map(a => `• ${a}`).join('\n') : ''), color: 'bg-purple-50 border-purple-200 dark:bg-purple-950 dark:border-purple-800' },
  ]
  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      {items.map(item => (
        <Card key={item.key} className={`border-2 ${item.color}`}>
          <CardHeader className="pb-3"><CardTitle className="flex items-center gap-2 text-lg"><SafeIcon name={item.icon} size={20} />{item.label}</CardTitle></CardHeader>
          <CardContent><p className="transcript-text text-sm text-foreground leading-relaxed whitespace-pre-wrap">{item.content || 'Not documented'}</p></CardContent>
        </Card>
      ))}
    </div>
  )
}
