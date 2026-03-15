import SafeIcon from '@/components/common/SafeIcon'

const ER_SCRIPT = [
  'Patient is a 45-year-old male, brought in by ambulance after a motorcycle accident on the highway.',
  'GCS is 14, he\'s alert but confused. There\'s a laceration on the left forehead, approximately 4 centimeters.',
  'Vitals — blood pressure 90 over 60, heart rate 120, SpO2 is 94 on room air.',
  'Starting two large bore IVs with normal saline, wide open.',
  'Left pupil is slightly dilated compared to the right. Need a CT head urgently.',
  'Chest is clear bilaterally but he\'s guarding his abdomen, especially the left upper quadrant.',
  'Suspecting splenic injury. Let\'s get a FAST scan and type and cross for 4 units.',
  'Minerva, any comments?',
  'Patient is now on 2 liters nasal cannula, SpO2 improved to 97.',
  'FAST scan is positive for free fluid in Morrison\'s pouch. Calling surgery for consult.',
  'Starting tranexamic acid 1 gram IV over 10 minutes.',
  'Let\'s get a trauma panel — CBC, BMP, coags, lactate, and blood gas.',
]

const FRONTLINE_SCRIPT = [
  'This is a home visit for Mrs. Lakshmi, 68 years old, diabetic and hypertensive.',
  'She says she\'s been feeling dizzy for the past three days, especially when standing up.',
  'Her blood sugar reading today is 280 milligrams per deciliter, fasting.',
  'Blood pressure is 160 over 95, pulse is 88 and regular.',
  'She admits she ran out of metformin a week ago and hasn\'t been taking it.',
  'Minerva, any thoughts on this?',
  'She also mentions swelling in both feet for the past two days.',
  'No chest pain, no breathlessness at rest, but she gets winded climbing stairs.',
  'I\'m checking her feet — there\'s a small blister on the right heel, no signs of infection yet.',
  'She says she\'s been eating more rice than usual because her daughter got married last week.',
  'I\'ll refer her to the PHC for medication refill and foot care follow-up.',
  'Minerva, can you summarize this visit?',
]

interface Props {
  type: 'clinical' | 'quick_consult'
}

export default function SampleScript({ type }: Props) {
  const isClinical = type === 'clinical'
  const title = isClinical ? 'ER Encounter' : 'Frontline Home Visit'
  const lines = isClinical ? ER_SCRIPT : FRONTLINE_SCRIPT

  return (
    <details className="group border border-border rounded-lg bg-muted/30 text-sm">
      <summary className="flex items-center gap-2 px-3 py-2 cursor-pointer select-none list-none [&::-webkit-details-marker]:hidden">
        <SafeIcon name="ChevronRight" size={14} className="text-muted-foreground transition-transform group-open:rotate-90" />
        <SafeIcon name="FileText" size={14} className="text-muted-foreground" />
        <span className="text-xs font-medium text-muted-foreground">Sample Script: {title}</span>
        <span className="text-[10px] text-muted-foreground/60 ml-auto">Read aloud to test</span>
      </summary>
      <div className="px-3 pb-3 pt-1 space-y-1.5 border-t border-border/50 mt-1">
        {lines.map((line, i) => (
          <p key={i} className="text-xs text-muted-foreground leading-relaxed pl-3 border-l-2 border-border/50">
            {line}
          </p>
        ))}
      </div>
    </details>
  )
}
