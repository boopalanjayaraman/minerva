import SafeIcon from '@/components/common/SafeIcon'
import { parseSOAPNote } from '@/types/session'

interface Props { soapNote: unknown; recommendedActions: string[] }

const SOAP_CONFIG = [
  {
    key: 'subjective',
    label: 'Subjective',
    icon: 'MessageCircle',
    accent: 'from-blue-500 to-blue-600',
    border: 'border-blue-200 dark:border-blue-800',
    bg: 'bg-blue-50/50 dark:bg-blue-950/30',
    iconBg: 'bg-blue-100 dark:bg-blue-900',
    iconColor: 'text-blue-600 dark:text-blue-400',
    badge: 'bg-blue-100 text-blue-700 dark:bg-blue-900 dark:text-blue-300',
    desc: "Patient's reported symptoms & history",
  },
  {
    key: 'objective',
    label: 'Objective',
    icon: 'Activity',
    accent: 'from-emerald-500 to-emerald-600',
    border: 'border-emerald-200 dark:border-emerald-800',
    bg: 'bg-emerald-50/50 dark:bg-emerald-950/30',
    iconBg: 'bg-emerald-100 dark:bg-emerald-900',
    iconColor: 'text-emerald-600 dark:text-emerald-400',
    badge: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900 dark:text-emerald-300',
    desc: 'Measurable clinical findings',
  },
  {
    key: 'assessment',
    label: 'Assessment',
    icon: 'Stethoscope',
    accent: 'from-amber-500 to-orange-500',
    border: 'border-amber-200 dark:border-amber-800',
    bg: 'bg-amber-50/50 dark:bg-amber-950/30',
    iconBg: 'bg-amber-100 dark:bg-amber-900',
    iconColor: 'text-amber-600 dark:text-amber-400',
    badge: 'bg-amber-100 text-amber-700 dark:bg-amber-900 dark:text-amber-300',
    desc: 'Diagnosis & clinical impression',
  },
  {
    key: 'plan',
    label: 'Plan',
    icon: 'ClipboardList',
    accent: 'from-violet-500 to-purple-600',
    border: 'border-violet-200 dark:border-violet-800',
    bg: 'bg-violet-50/50 dark:bg-violet-950/30',
    iconBg: 'bg-violet-100 dark:bg-violet-900',
    iconColor: 'text-violet-600 dark:text-violet-400',
    badge: 'bg-violet-100 text-violet-700 dark:bg-violet-900 dark:text-violet-300',
    desc: 'Treatment & next steps',
  },
]

export default function SOAPNoteSection({ soapNote, recommendedActions }: Props) {
  const parsed = parseSOAPNote(soapNote)
  const contents: Record<string, string> = {
    subjective: parsed.subjective,
    objective: parsed.objective,
    assessment: parsed.assessment,
    plan: [parsed.plan, recommendedActions.length ? 'Recommended Actions:\n' + recommendedActions.map(a => `• ${a}`).join('\n') : ''].filter(Boolean).join('\n\n'),
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
      {SOAP_CONFIG.map(item => (
        <div key={item.key} className={`rounded-xl border ${item.border} ${item.bg} overflow-hidden shadow-sm`}>
          <div className={`h-1 w-full bg-gradient-to-r ${item.accent}`} />
          <div className="p-5">
            <div className="flex items-center gap-3 mb-4">
              <div className={`w-9 h-9 rounded-lg flex items-center justify-center flex-shrink-0 ${item.iconBg}`}>
                <SafeIcon name={item.icon} size={18} className={item.iconColor} />
              </div>
              <div>
                <span className={`text-xs font-bold uppercase tracking-wider px-2 py-0.5 rounded-full ${item.badge}`}>
                  {item.label}
                </span>
                <p className="text-xs text-muted-foreground mt-1">{item.desc}</p>
              </div>
            </div>
            <div className="transcript-text text-sm text-foreground leading-relaxed whitespace-pre-wrap">
              {contents[item.key] || <span className="italic text-muted-foreground">Not documented</span>}
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}
