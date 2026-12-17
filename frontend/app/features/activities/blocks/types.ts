/**
 * Block contract v1 — the same shapes the Python validator accepts
 * (backend/app/modules/activities/domain/blocks.py). Builder editors and player views both use
 * these types, so a block means exactly the same thing when authored and when played.
 */
export type BlockType = 'instruction' | 'resource' | 'question' | 'video' | 'decision' | 'code' | 'project' | 'reflection'

export interface InstructionData { text: string }
export interface ResourceData { title: string, url: string, note?: string }
export interface QuestionOption { id: string, text: string }
export interface QuestionData {
  prompt: string
  kind: 'single_choice' | 'short_answer'
  options: QuestionOption[]
  correct_option_id?: string
  feedback?: string
}
export interface VideoPrompt { at_seconds: number, prompt: string }
export interface VideoData { url: string, prompts: VideoPrompt[] }
export interface DecisionChoice { id: string, label: string, goto: string }
export interface DecisionData { prompt: string, choices: DecisionChoice[] }
export interface CodeData { language: string, starter: string, hints: string[] }
export interface ProjectData { brief: string, milestones: string[], group_work: boolean, rubric_family_id?: string }
export interface ReflectionData { prompts: string[] }

export interface BlockDataMap {
  instruction: InstructionData
  resource: ResourceData
  question: QuestionData
  video: VideoData
  decision: DecisionData
  code: CodeData
  project: ProjectData
  reflection: ReflectionData
}

export interface Block<T extends BlockType = BlockType> {
  id: string
  type: T
  data: BlockDataMap[T]
}

/** Loosely typed block as it arrives from the API (data validated server-side). */
export interface ApiBlock { id: string, type: string, data: Record<string, unknown> }

export function asBlocks(raw: ApiBlock[]): Block[] {
  return raw as unknown as Block[]
}

export function toApiBlocks(blocks: Block[]): ApiBlock[] {
  return blocks as unknown as ApiBlock[]
}

let counter = 0
export function newBlockId(existing: string[]): string {
  for (;;) {
    counter += 1
    const id = `b${Date.now().toString(36).slice(-4)}${counter}`
    if (!existing.includes(id)) return id
  }
}

/** Result of a learner's "check my answers" for one question (for learning; never a score). */
export interface AnswerCheck { correct: boolean, feedback?: string | null }
