import { Check, Clock, FileCheck, X } from 'lucide-react'

// Each status has a word and an icon as well as a colour, so it never relies on colour alone.
export const STATUS = {
  present: { label: 'Present', Icon: Check, on: 'border-ok bg-ok text-paper', text: 'text-ok' },
  absent: { label: 'Absent', Icon: X, on: 'border-alert bg-alert text-paper', text: 'text-alert' },
  late: { label: 'Late', Icon: Clock, on: 'border-mark bg-mark text-mark-ink', text: 'text-ink' },
  excused: { label: 'Excused', Icon: FileCheck, on: 'border-blue bg-blue text-paper', text: 'text-blue' },
}
export const STATUS_ORDER = ['present', 'absent', 'late', 'excused']
