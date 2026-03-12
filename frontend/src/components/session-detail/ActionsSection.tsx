import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import SafeIcon from '@/components/common/SafeIcon'
import type { ConversationTurn } from '@/types/session'

interface Props { conversation: ConversationTurn[] }

interface ParsedAction {
  tool: string
  recipient?: string
  message?: string
  priority?: string
  query?: string
  result?: string
  timestamp: string
}

const PRIORITY_CONFIG: Record<string, { label: string; color: string; icon: string }> = {
  high:          { label: 'Voice Call', color: 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-300', icon: 'Phone' },
  moderate_high: { label: 'SMS',        color: 'bg-orange-100 text-orange-800 dark:bg-orange-900/30 dark:text-orange-300', icon: 'MessageSquare' },
  medium:        { label: 'WhatsApp',   color: 'bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-300', icon: 'MessageCircle' },
}

const TOOL_LABELS: Record<string, string> = {
  notify_contact: 'Contact Notified',
  send_whatsapp_message: 'WhatsApp Sent',
  lookup_contact: 'Contact Lookup',
}

/** Best-effort parse of Python dict string like "{'key': 'value', ...}" */
function parsePythonDict(s: string): Record<string, string> {
  try {
    // Replace single quotes with double quotes, handle common Python dict formatting
    const json = s
      .replace(/'/g, '"')
      .replace(/True/g, 'true')
      .replace(/False/g, 'false')
      .replace(/None/g, 'null')
    return JSON.parse(json)
  } catch {
    return {}
  }
}

function extractActions(conversation: ConversationTurn[]): ParsedAction[] {
  const actions: ParsedAction[] = []
  for (let i = 0; i < conversation.length; i++) {
    const turn = conversation[i]
    if (turn.type !== 'tool_call') continue
    const args = parsePythonDict(turn.content)
    const tool = Object.keys(TOOL_LABELS).find(t => turn.content.includes(t)) || 'unknown'
    // Try to get result from the next tool_result turn
    const resultTurn = conversation[i + 1]?.type === 'tool_result' ? conversation[i + 1] : null
    const resultArgs = resultTurn ? parsePythonDict(resultTurn.content) : {}
    actions.push({
      tool,
      recipient: args.recipient_name,
      message: args.message,
      priority: args.priority,
      query: args.query,
      result: resultArgs.detail || resultArgs.error || (resultArgs.success === 'false' ? 'Failed' : undefined),
      timestamp: turn.timestamp,
    })
  }
  return actions
}

function formatTs(ts: string) {
  try { return new Date(ts).toLocaleString('en-US', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) } catch { return ts }
}

export default function ActionsSection({ conversation }: Props) {
  const actions = extractActions(conversation)

  return (
    <Card className="border-2 border-teal-200 dark:border-teal-800 bg-teal-50/40 dark:bg-teal-950/20">
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-base">
          <span className="flex items-center justify-center w-7 h-7 rounded-md bg-teal-500 text-white flex-shrink-0">
            <SafeIcon name="Zap" size={14} />
          </span>
          Actions Done
        </CardTitle>
      </CardHeader>
      <CardContent>
        {actions.length === 0 ? (
          <p className="text-sm text-muted-foreground italic">No actions were taken during this session.</p>
        ) : (
          <div className="space-y-3">
            {actions.map((action, i) => {
              const priCfg = action.priority ? PRIORITY_CONFIG[action.priority] : null
              return (
                <div key={i} className="rounded-md border border-teal-200 dark:border-teal-800 bg-background/60 px-3 py-2.5 space-y-1.5">
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div className="flex items-center gap-2">
                      <SafeIcon name="Bell" size={14} className="text-teal-600 dark:text-teal-400 flex-shrink-0" />
                      <span className="text-sm font-medium text-foreground">{TOOL_LABELS[action.tool] ?? action.tool}</span>
                      {priCfg && (
                        <Badge variant="outline" className={`gap-1 text-xs ${priCfg.color}`}>
                          <SafeIcon name={priCfg.icon} size={11} />{priCfg.label}
                        </Badge>
                      )}
                    </div>
                    <span className="text-xs text-muted-foreground font-mono">{formatTs(action.timestamp)}</span>
                  </div>
                  {action.recipient && (
                    <p className="text-xs text-foreground"><span className="text-muted-foreground">To:</span> {action.recipient}</p>
                  )}
                  {action.query && (
                    <p className="text-xs text-foreground"><span className="text-muted-foreground">Query:</span> {action.query}</p>
                  )}
                  {action.message && (
                    <p className="text-xs text-foreground italic border-l-2 border-teal-300 dark:border-teal-700 pl-2">&ldquo;{action.message}&rdquo;</p>
                  )}
                  {action.result && (
                    <p className="text-xs text-muted-foreground"><span className="font-medium">Result:</span> {action.result}</p>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </CardContent>
    </Card>
  )
}
