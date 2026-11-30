import { Info } from 'lucide-react'
import { cn } from '@/lib/utils'

interface MedicalDisclaimerProps {
  className?: string
  /** Shorter wording for tight spaces such as the chat panel. */
  compact?: boolean
}

/** Shown next to every AI-generated health output (risk, suggestions, plans, chat). */
export function MedicalDisclaimer({ className, compact = false }: MedicalDisclaimerProps) {
  return (
    <p
      role="note"
      className={cn(
        'flex items-start gap-2 rounded-md border border-border bg-muted/50 px-3 py-2 text-xs leading-snug text-muted-foreground',
        className,
      )}
    >
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>
        {compact
          ? 'AI guidance, not a medical diagnosis. In an emergency, call emergency services.'
          : 'AI-generated guidance for information only. It is not a medical diagnosis or treatment plan. Talk to your doctor before making health decisions, and call emergency services if you have severe symptoms.'}
      </span>
    </p>
  )
}
