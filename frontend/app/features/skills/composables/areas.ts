/** The five fixed skill areas, with labels and colours used everywhere skills appear. */
export type SkillAreaValue = 'technical' | 'creative' | 'communication' | 'business' | 'teamwork'

export const AREAS: { value: SkillAreaValue, label: string, hint: string, tone: string }[] = [
  { value: 'technical', label: 'Technical', hint: 'loops, debugging', tone: 'bg-sky-50 text-sky-800 border-sky-200' },
  { value: 'creative', label: 'Creative', hint: 'design, storytelling', tone: 'bg-fuchsia-50 text-fuchsia-800 border-fuchsia-200' },
  { value: 'communication', label: 'Communication', hint: 'presenting, explaining', tone: 'bg-amber-50 text-amber-900 border-amber-200' },
  { value: 'business', label: 'Business', hint: 'pitching, user interviews, selling', tone: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  { value: 'teamwork', label: 'Teamwork', hint: 'roles, feedback, planning', tone: 'bg-violet-50 text-violet-800 border-violet-200' },
]

export const AREA_BY_VALUE = Object.fromEntries(AREAS.map(a => [a.value, a])) as Record<SkillAreaValue, (typeof AREAS)[number]>

export const KIND_LABEL: Record<'add' | 'edit' | 'merge' | 'retire', string> = {
  add: 'New skill',
  edit: 'Change',
  merge: 'Merge',
  retire: 'Retire',
}
